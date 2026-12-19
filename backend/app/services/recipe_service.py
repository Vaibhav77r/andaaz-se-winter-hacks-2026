"""Core recipe CRUD, seeding, dashboard metrics, and asynchronous job execution service."""

from __future__ import annotations

import json
import logging
import secrets
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.agents.recipe_agent import RecipePreservationAgent
from app.config import Settings
from app.database.connection import SessionLocal
from app.models.cooking_event import CookingEvent
from app.models.family_memory import FamilyMemory
from app.models.processing_job import ProcessingJob
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.processing_schema import (
    PROCESSING_STAGES,
    ProcessingStatusResponse,
    StageStatusItem,
    TranscriptionResponse,
    TranscriptSegment,
)
from app.schemas.recipe_schema import (
    ConfidenceSummarySchema,
    CookingStepSchema,
    IngredientSchema,
    RecipeResponse,
    RecipeUpdateRequest,
    VisualCueSchema,
)
from app.services.ai_provider import FrameObservationInput, get_ai_provider
from app.services.evidence_service import (
    ensure_family_memory,
    sync_cooking_events_from_recipe,
)
from app.services.s3_service import StorageService
from app.services.video_service import (
    assess_frame_quality,
    create_thumbnail,
    extract_audio_from_video,
    probe_media_duration,
    resolve_ffmpeg_executable,
    sample_frames_around_timestamps,
)
from app.utils.cooking_cues import sampling_times
from app.utils.sync_utils import (
    get_segment_bounds,
    get_segment_text,
    match_timestamp_to_nearest_segment,
)

logger = logging.getLogger(__name__)


def recipe_to_response(recipe: Recipe) -> RecipeResponse:
    """Convert a SQLAlchemy Recipe ORM model into a Pydantic RecipeResponse."""
    ingredients = [
        IngredientSchema.model_validate(i)
        for i in json.loads(recipe.ingredients_json or "[]")
    ]
    steps = [
        CookingStepSchema.model_validate(s)
        for s in json.loads(recipe.instructions_json or "[]")
    ]
    visual_cues = [
        VisualCueSchema.model_validate(v)
        for v in json.loads(recipe.visual_cues_json or "[]")
    ]
    family_tips = json.loads(recipe.family_tips_json or "[]")
    uncertainties = json.loads(recipe.uncertainties_json or "[]")
    warnings = json.loads(recipe.warnings_json or "[]")
    conf_raw = json.loads(recipe.confidence_summary_json or "{}")
    confidence_summary = (
        ConfidenceSummarySchema.model_validate(conf_raw)
        if conf_raw
        else ConfidenceSummarySchema(
            source_mode="live" if recipe.source_mode == "live" else "demo"
        )
    )

    return RecipeResponse(
        id=recipe.id,
        title=recipe.title,
        cook_name=recipe.cook_name,
        language=recipe.language,
        cuisine=recipe.cuisine,
        category=recipe.category,
        description=recipe.description,
        prep_time=recipe.prep_time,
        cook_time=recipe.cook_time,
        servings=recipe.servings,
        media_url=recipe.media_url,
        cover_image_url=recipe.cover_image_url,
        transcript=recipe.transcript,
        translation=recipe.translation,
        ingredients=ingredients,
        steps=steps,
        visual_cues=visual_cues,
        family_tips=family_tips,
        uncertainties=uncertainties,
        warnings=warnings,
        confidence_summary=confidence_summary,
        source_mode="live" if recipe.source_mode == "live" else "demo",
        is_demo=recipe.is_demo,
        is_approved=recipe.is_approved,
        share_token=recipe.share_token,
        created_at=recipe.created_at,
        updated_at=recipe.updated_at,
    )


def build_initial_stage_details() -> list[dict[str, Any]]:
    """Build initial 7-stage progress list for a newly uploaded job."""
    now_iso = datetime.now(UTC).isoformat()
    items = []
    for idx, (key, label) in enumerate(PROCESSING_STAGES):
        items.append(
            {
                "key": key,
                "label": label,
                "status": "completed" if idx == 0 else "pending",
                "message": "Media validated and stored privately."
                if idx == 0
                else None,
                "updated_at": now_iso if idx == 0 else None,
            }
        )
    return items


def job_to_status_response(job: ProcessingJob) -> ProcessingStatusResponse:
    """Convert ProcessingJob ORM record to ProcessingStatusResponse."""
    raw_stages = json.loads(job.stage_details_json or "[]")
    if not raw_stages:
        raw_stages = build_initial_stage_details()

    stages = [StageStatusItem.model_validate(item) for item in raw_stages]
    completed_count = sum(1 for s in stages if s.status in {"completed", "skipped"})
    in_progress_count = sum(1 for s in stages if s.status == "in_progress")
    total = max(1, len(stages))
    if job.status == "completed":
        progress = 100
    else:
        progress = min(
            98, int(((completed_count + 0.5 * in_progress_count) / total) * 100)
        )

    active_stage = next((s for s in stages if s.status == "in_progress"), None)
    last_done = next(
        (s for s in reversed(stages) if s.status in {"completed", "failed"}), None
    )
    status_message = (
        job.error_message
        if job.status == "failed" and job.error_message
        else (active_stage.message if active_stage and active_stage.message else None)
        or (last_done.message if last_done and last_done.message else None)
        or "Awaiting processing start."
    )

    return ProcessingStatusResponse(
        job_id=job.id,
        filename=job.filename,
        original_filename=job.original_filename,
        media_kind=job.media_kind,  # type: ignore[arg-type]
        recipe_title=job.recipe_title,
        cook_name=job.cook_name,
        language=job.language,
        mode="live" if job.mode == "live" else "demo",
        status=job.status,  # type: ignore[arg-type]
        current_stage=job.current_stage,
        progress_percent=progress,
        status_message=status_message,
        stages=stages,
        error_message=job.error_message,
        recipe_id=job.recipe_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def seed_demo_data(db: Session, settings: Settings) -> None:
    """Seed single-user MVP profile and clearly labeled demonstration recipes on first run."""
    demo_user = db.query(User).filter(User.email == "family@andaazse.local").first()
    if not demo_user:
        demo_user = User(
            id="demo-user-family-archivist",
            name="Rane Family Kitchen",
            email="family@andaazse.local",
        )
        db.add(demo_user)
        db.commit()

    existing_count = db.query(Recipe).count()
    if existing_count > 0 or settings.is_live_mode:
        return

    fixture_path = (
        Path(settings.demo_fixtures_dir) / "grandmas_gajar_halwa_transcript.json"
    )
    halwa_transcript = ""
    if fixture_path.exists():
        fixture_json = json.loads(fixture_path.read_text(encoding="utf-8"))
        halwa_transcript = fixture_json.get("hindi", {}).get("transcript", "")

    demo_recipes = [
        Recipe(
            id="demo-gajar-ka-halwa",
            title="Grandmother's Gajar Ka Halwa",
            cook_name="Dadi (Kamla Devi)",
            language="Hindi",
            cuisine="North Indian",
            category="Traditional Dessert",
            description=(
                "Demonstration sample recipe showing how verbal heirloom instructions, "
                "visual cooking cues, and unmeasured quantities ('andaaz se') are preserved honestly."
            ),
            prep_time="Needs confirmation",
            cook_time="Needs confirmation (visual thickening cue)",
            servings="Not specified",
            media_url=None,
            cover_image_url="/images/gajar-halwa.jpg",
            transcript=halwa_transcript,
            translation=(
                "Wash, peel, and finely grate a big bowlful of fresh winter red carrots. Warm 2-3 "
                "spoonfuls of pure ghee in a heavy kadhai and roast the carrots on low heat until "
                "the color deepens and raw aroma disappears. Pour in 1/2 litre full-cream milk and "
                "simmer slowly until thick. Add sugar to taste only after the milk reduces so the "
                "carrots stay tender, then finish with crushed green cardamom and almonds-pistachios."
            ),
            ingredients_json=json.dumps(
                [
                    {
                        "name": "Fresh Red Carrots (Gajar)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Washed, peeled, and hand-grated ('ek bada katora')",
                        "confidence": "high",
                        "source": "both",
                        "status": "not_specified",
                    },
                    {
                        "name": "Pure Ghee",
                        "quantity": "2-3",
                        "unit": "spoonfuls",
                        "preparation_note": "Added by eye ('andaaz se') into heavy kadhai",
                        "confidence": "medium",
                        "source": "audio",
                        "status": "ai_estimated",
                    },
                    {
                        "name": "Full-Cream Milk",
                        "quantity": "1/2",
                        "unit": "litre",
                        "preparation_note": "Added once carrots soften",
                        "confidence": "high",
                        "source": "audio",
                        "status": "explicitly_mentioned",
                    },
                    {
                        "name": "Sugar (Cheeni)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Added to taste after milk reduces",
                        "confidence": "medium",
                        "source": "audio",
                        "status": "needs_confirmation",
                    },
                    {
                        "name": "Green Cardamom (Elaichi)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Freshly crushed pods",
                        "confidence": "high",
                        "source": "audio",
                        "status": "not_specified",
                    },
                    {
                        "name": "Almonds & Pistachios",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Slivered garnish",
                        "confidence": "medium",
                        "source": "both",
                        "status": "not_specified",
                    },
                ],
                ensure_ascii=False,
            ),
            instructions_json=json.dumps(
                [
                    {
                        "step_number": 1,
                        "instruction": "Wash, peel, and hand-grate a large bowlful of fresh red winter carrots.",
                        "spoken_instruction": "सबसे पहले ताज़े लाल गाजर धोकर छील लीजिए और कद्दूकस कर लीजिए, एक बड़ा कटोरा भर के।",
                        "stage": "Raw Ingredients",
                        "cooking_stage_code": "raw_ingredients",
                        "detected_action": "Observed: freshly grated bright red carrots heaped in a ceramic bowl next to the brass kadhai.",
                        "gesture_type": "handful_gesture",
                        "ai_interpretation": "Connects spoken 'ek bada katora' with the visible bowlful without inventing gram weight.",
                        "visual_cue": "Bright red-orange finely grated strands in a ceramic bowl",
                        "approximate_quantity": "1 large bowlful (approximate visual volume)",
                        "timestamp": "00:00",
                        "timestamp_seconds": 0.2,
                        "frame_url": "/images/hero-kitchen.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 2,
                        "instruction": "Add a small amount of pure ghee to the heavy kadhai on gentle heat.",
                        "spoken_instruction": "भारी कड़ाही में थोड़ा शुद्ध घी गरम कीजिए, दो-तीन चम्मच अंदाज़ से।",
                        "stage": "Ingredients Heated",
                        "cooking_stage_code": "heating",
                        "detected_action": "Observed: golden ghee poured from a small spoon into the heated brass kadhai.",
                        "gesture_type": "spoon_measurement",
                        "ai_interpretation": "Matches 'thoda shuddh ghee / do-teen chammach andaaz se' with the visible small spoon pour.",
                        "visual_cue": "Ghee melts into a gentle golden sheen without smoking",
                        "approximate_quantity": "2-3 small spoonfuls (visual pour)",
                        "timestamp": "00:01",
                        "timestamp_seconds": 1.4,
                        "frame_url": "/images/hero-kitchen.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 3,
                        "instruction": "Sauté the grated carrots slowly until the color deepens and raw smell disappears.",
                        "spoken_instruction": "गाजर डालिए और धीमी आंच पर भूनिए जब तक रंग थोड़ा गहरा न हो जाए।",
                        "stage": "Color & Texture Change",
                        "cooking_stage_code": "texture_change",
                        "detected_action": "Observed: wooden ladle stirring grated carrots until strands turn glossy and compact.",
                        "gesture_type": "stirring",
                        "ai_interpretation": "Visual sheen confirms carrots have softened sufficiently before adding milk.",
                        "visual_cue": "Carrots become glossy and shrink slightly in volume",
                        "approximate_quantity": None,
                        "timestamp": "00:02",
                        "timestamp_seconds": 2.1,
                        "frame_url": "/images/hero-kitchen.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": "Until color shifts",
                        "duration_status": "needs_confirmation",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 4,
                        "instruction": "Pour in 1/2 litre full-cream milk and simmer gently until thickened.",
                        "spoken_instruction": "जब गाजर नरम होने लगें, तब आधा लीटर फुल क्रीम दूध डालिए और गाढ़ा होने तक चलाते रहिए।",
                        "stage": "Liquid Reduction",
                        "cooking_stage_code": "liquid_reduction",
                        "detected_action": "Observed: milk poured over softened carrots and simmered with gentle bubbling.",
                        "gesture_type": "pouring",
                        "ai_interpretation": "Links explicit spoken 'aadha litre doodh' with slow milk reduction bubbles.",
                        "visual_cue": "Soft simmering bubbles while milk gradually absorbs into carrots",
                        "approximate_quantity": "1/2 litre (explicitly mentioned)",
                        "timestamp": "00:03",
                        "timestamp_seconds": 3.0,
                        "frame_url": "/images/gajar-halwa.jpg",
                        "visibility": "partially_visible",
                        "duration_note": "Until milk reduces",
                        "duration_status": "not_specified",
                        "confidence": "medium",
                        "uncertainty_explanation": "Steam partly softens fine surface bubbles; rely on thickened pan edges.",
                    },
                    {
                        "step_number": 5,
                        "instruction": "Stir in sugar to taste only after the milk thickens; cook until glossy.",
                        "spoken_instruction": "जब दूध लगभग सूख जाए, तब स्वादानुसार चीनी डालिए—पहले चीनी मत डालना वरना गाजर नरम नहीं होंगे।",
                        "stage": "Ingredient Mixing",
                        "cooking_stage_code": "mixing",
                        "detected_action": "Observed: sugar folded into reduced halwa mixture as surface turns glossy.",
                        "gesture_type": "ingredient_addition",
                        "ai_interpretation": "Captures critical family timing rule: add sugar only post-milk-reduction.",
                        "visual_cue": "Halwa pulls away cleanly from the kadhai edges",
                        "approximate_quantity": None,
                        "timestamp": "00:04",
                        "timestamp_seconds": 3.8,
                        "frame_url": "/images/gajar-halwa.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "medium",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 6,
                        "instruction": "Finish with a pinch of crushed cardamom and a handful of slivered dry fruits.",
                        "spoken_instruction": "आखिर में कुटी हुई हरी इलायची और बादाम-पिस्ता डालकर गरमा-गरम परोसिए।",
                        "stage": "Final Preparation",
                        "cooking_stage_code": "final_preparation",
                        "detected_action": "Observed: pinching crushed cardamom and scattering slivered pistachios and cashews on top.",
                        "gesture_type": "pinching_gesture",
                        "ai_interpretation": "Pinch & handful garnish observed visually without claiming exact gram weight.",
                        "visual_cue": "Deep crimson-amber pudding speckled with green pistachios",
                        "approximate_quantity": "Pinch & handful garnish (approximate)",
                        "timestamp": "00:05",
                        "timestamp_seconds": 4.6,
                        "frame_url": "/images/gajar-halwa.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                ],
                ensure_ascii=False,
            ),
            visual_cues_json=json.dumps(
                [
                    {
                        "timestamp": "00:00",
                        "timestamp_seconds": 0.2,
                        "stage": "Preparation",
                        "observation": "Hand-grated red winter carrots prepared beside brass kadhai.",
                        "confidence": "high",
                        "linked_step": 1,
                    },
                    {
                        "timestamp": "00:03",
                        "timestamp_seconds": 3.0,
                        "stage": "Slow Simmering",
                        "observation": "Gentle steam and milky reduction coating softened carrot strands.",
                        "confidence": "high",
                        "linked_step": 4,
                    },
                    {
                        "timestamp": "00:05",
                        "timestamp_seconds": 4.6,
                        "stage": "Finishing",
                        "observation": "Glossy halwa garnished with pistachios, cashews, and saffron.",
                        "confidence": "high",
                        "linked_step": 6,
                    },
                ],
                ensure_ascii=False,
            ),
            family_tips_json=json.dumps(
                [
                    "Do not add sugar before the milk reduces, otherwise the carrots harden instead of melting softly.",
                    "Hand-grating red winter carrots keeps heirloom texture far better than a food processor.",
                    "A heavy kadhai prevents scorching during the final slow caramelization.",
                ],
                ensure_ascii=False,
            ),
            uncertainties_json=json.dumps(
                [
                    "Carrot quantity was spoken as 'ek bada katora' (one large bowlful) rather than grams.",
                    "Sugar sweetness was adjusted by taste ('andaaz se'); confirm your family's preference.",
                ],
                ensure_ascii=False,
            ),
            warnings_json=json.dumps(
                [
                    "DEMONSTRATION SAMPLE: Pre-loaded sample recipe for exploring Andaaz Se before configuring AWS credentials."
                ],
                ensure_ascii=False,
            ),
            confidence_summary_json=json.dumps(
                {
                    "overall_confidence": "high",
                    "audio_clarity": "Clear demonstration Hindi transcript",
                    "visual_clarity": "High-clarity cooking stages",
                    "source_mode": "demo",
                    "notes": "Labeled demonstration sample",
                }
            ),
            source_mode="demo",
            is_demo=True,
            is_approved=True,
            user_id=demo_user.id,
        ),
        Recipe(
            id="demo-puran-poli",
            title="Aaji's Festive Puran Poli",
            cook_name="Aaji (Sunanda Joshi)",
            language="Marathi",
            cuisine="Maharashtrian",
            category="Festive Flatbread",
            description=(
                "Demonstration sample Marathi heirloom recipe capturing tactile dough cues and the "
                "traditional 'spoon standing upright' puran consistency test."
            ),
            prep_time="Needs confirmation",
            cook_time="Not specified",
            servings="Not specified",
            cover_image_url="/images/puran-poli.jpg",
            transcript=(
                "सणासुदीला पुरणपोळी बनवताना हरभरा डाळ मऊ शिजवून घ्या, पाणी पूर्ण निथळून काढा. "
                "डाळ गरम असतानाच किसलेला गूळ घालून मंद आचेवर परता—पुरणात चमचा उभा राहिला की पुरण तयार. "
                "वेलची आणि जायफळ पूड घालून मऊ कणकेच्या उंड्यात भरून तूप लावून खरपूस भाजा."
            ),
            translation=(
                "When making festive Puran Poli, boil chana dal until tender and drain the water completely. "
                "While the dal is warm, mix in grated jaggery over low flame—when a spoon stands upright in the "
                "mixture, the puran is ready. Perfume with cardamom and nutmeg, stuff into soft rested wheat "
                "dough, roll gently, and roast with ghee until golden."
            ),
            ingredients_json=json.dumps(
                [
                    {
                        "name": "Chana Dal (Split Bengal Gram)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Soaked and boiled until soft between fingers",
                        "confidence": "high",
                        "source": "audio",
                        "status": "not_specified",
                    },
                    {
                        "name": "Kolhapuri Jaggery (Gul)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Finely grated; equal proportion by eye ('andaaz se')",
                        "confidence": "medium",
                        "source": "audio",
                        "status": "needs_confirmation",
                    },
                    {
                        "name": "Green Cardamom & Nutmeg (Velchi-Jaiphal)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Freshly powdered",
                        "confidence": "high",
                        "source": "audio",
                        "status": "not_specified",
                    },
                    {
                        "name": "Whole Wheat Flour & Sajuk Tup (Ghee)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Soft, pliable dough rested with oil/ghee",
                        "confidence": "high",
                        "source": "audio",
                        "status": "not_specified",
                    },
                ],
                ensure_ascii=False,
            ),
            instructions_json=json.dumps(
                [
                    {
                        "step_number": 1,
                        "instruction": "Boil soaked chana dal until soft enough to mash cleanly, then drain excess water thoroughly.",
                        "spoken_instruction": "सणासुदीला पुरणपोळी बनवताना हरभरा डाळ मऊ शिजवून घ्या, पाणी पूर्ण निथळून काढा.",
                        "stage": "Texture Change",
                        "cooking_stage_code": "texture_change",
                        "detected_action": "Observed: cook tests boiled chana dal grain between thumb and index finger.",
                        "gesture_type": "pinching_gesture",
                        "ai_interpretation": "Finger-mash test confirms dal is soft inside without turning waterlogged.",
                        "visual_cue": "Dal grains hold shape yet mash smoothly between thumb and finger",
                        "approximate_quantity": None,
                        "timestamp": "00:05",
                        "timestamp_seconds": 5.0,
                        "frame_url": "/images/puran-poli.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 2,
                        "instruction": "Cook warm mashed dal with grated jaggery on low flame until thickened enough to hold a spoon upright.",
                        "spoken_instruction": "डाळ गरम असतानाच किसलेला गूळ घालून मंद आचेवर परता—पुरणात चमचा उभा राहिला की पुरण तयार.",
                        "stage": "Liquid Reduction",
                        "cooking_stage_code": "liquid_reduction",
                        "detected_action": "Observed: thick golden lentil-jaggery mixture stirred until a spoon stands upright in the center.",
                        "gesture_type": "stirring",
                        "ai_interpretation": "Upright-spoon test directly confirms puran moisture reduction is complete.",
                        "visual_cue": "Wooden spoon stands steady in the center of the golden puran",
                        "approximate_quantity": None,
                        "timestamp": "00:20",
                        "timestamp_seconds": 20.0,
                        "frame_url": "/images/puran-poli.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": "Until spoon test passes",
                        "duration_status": "needs_confirmation",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                    {
                        "step_number": 3,
                        "instruction": "Fold in cardamom and nutmeg powder, stuff into soft wheat dough, roll gently, and roast on a tawa brushed with ghee.",
                        "spoken_instruction": "वेलची आणि जायफळ पूड घालून मऊ कणकेच्या उंड्यात भरून तूप लावून खरपूस भाजा.",
                        "stage": "Final Preparation",
                        "cooking_stage_code": "final_preparation",
                        "detected_action": "Observed: golden-spotted flatbread brushed lightly with melted ghee from a brass katori.",
                        "gesture_type": "pouring",
                        "ai_interpretation": "Ghee brush and gentle puffing verify heat and dough elasticity.",
                        "visual_cue": "Poli puffs gently with golden-brown spots",
                        "approximate_quantity": "Light ghee brush (approximate)",
                        "timestamp": "00:40",
                        "timestamp_seconds": 40.0,
                        "frame_url": "/images/puran-poli.jpg",
                        "visibility": "clearly_visible",
                        "duration_note": None,
                        "duration_status": "not_specified",
                        "confidence": "high",
                        "uncertainty_explanation": None,
                    },
                ],
                ensure_ascii=False,
            ),
            visual_cues_json=json.dumps(
                [
                    {
                        "timestamp": "00:20",
                        "stage": "Puran Thickening",
                        "observation": "Golden lentil-jaggery filling thickened to pass the upright spoon test.",
                        "confidence": "high",
                        "linked_step": 2,
                    }
                ],
                ensure_ascii=False,
            ),
            family_tips_json=json.dumps(
                [
                    "Use the upright spoon test in the warm puran so the stuffing never oozes while rolling.",
                    "Rest the wheat dough longer than usual with a coat of oil so it stretches paper-thin.",
                ],
                ensure_ascii=False,
            ),
            uncertainties_json=json.dumps(
                [
                    "Dal-to-jaggery ratio was described verbally without exact cup/gram measurements."
                ],
                ensure_ascii=False,
            ),
            warnings_json=json.dumps(
                [
                    "DEMONSTRATION SAMPLE: Pre-loaded Marathi sample recipe for exploring language filters."
                ],
                ensure_ascii=False,
            ),
            confidence_summary_json=json.dumps(
                {
                    "overall_confidence": "high",
                    "audio_clarity": "Clear demonstration Marathi transcript",
                    "visual_clarity": "Sampled kitchen cues",
                    "source_mode": "demo",
                    "notes": "Labeled demonstration sample",
                }
            ),
            source_mode="demo",
            is_demo=True,
            is_approved=True,
            user_id=demo_user.id,
        ),
        Recipe(
            id="demo-roasted-jeera-dal",
            title="Mom's Homestyle Tadka Dal",
            cook_name="Ma (Meera Kulkarni)",
            language="English",
            cuisine="Pan-Indian Home Kitchen",
            category="Everyday Comfort",
            description=(
                "Demonstration sample English recording showcasing audio-guided tempering cues: "
                "listening for mustard crackle and smelling roasted hing before pouring."
            ),
            prep_time="10 mins (Explicitly mentioned)",
            cook_time="Needs confirmation",
            servings="3-4 (AI-estimated)",
            cover_image_url="/images/tadka-dal.jpg",
            transcript=(
                "Soak toor dal for ten minutes while chopping one onion and two ripe tomatoes. "
                "Pressure cook the dal with turmeric and a pinch of salt until creamy. For the tadka, "
                "warm ghee in a small ladle, let cumin and mustard seeds pop completely, add crushed "
                "garlic and hing, and pour immediately while sizzling."
            ),
            translation=None,
            ingredients_json=json.dumps(
                [
                    {
                        "name": "Toor Dal (Split Pigeon Peas)",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Rinsed and soaked 10 minutes",
                        "confidence": "high",
                        "source": "audio",
                        "status": "not_specified",
                    },
                    {
                        "name": "Onion",
                        "quantity": "1",
                        "unit": "medium",
                        "preparation_note": "Finely chopped",
                        "confidence": "high",
                        "source": "audio",
                        "status": "explicitly_mentioned",
                    },
                    {
                        "name": "Ripe Tomatoes",
                        "quantity": "2",
                        "unit": "whole",
                        "preparation_note": "Chopped",
                        "confidence": "high",
                        "source": "audio",
                        "status": "explicitly_mentioned",
                    },
                    {
                        "name": "Ghee, Cumin, Mustard Seeds, Garlic & Hing",
                        "quantity": None,
                        "unit": None,
                        "preparation_note": "Tempered in ladle until sizzling",
                        "confidence": "medium",
                        "source": "audio",
                        "status": "needs_confirmation",
                    },
                ],
                ensure_ascii=False,
            ),
            instructions_json=json.dumps(
                [
                    {
                        "step_number": 1,
                        "instruction": "Rinse and soak toor dal for 10 minutes, then pressure cook with turmeric and salt until creamy.",
                        "spoken_instruction": "Soak toor dal for ten minutes while chopping one onion and two ripe tomatoes. Pressure cook the dal with turmeric and a pinch of salt until creamy.",
                        "stage": "Simmering",
                        "cooking_stage_code": "texture_change",
                        "detected_action": "Audio-only recording; hand pinch of salt and soaking vessel not visible on camera.",
                        "gesture_type": "uncertain_or_not_visible",
                        "ai_interpretation": "Spoken instruction explicitly gives 10 min soak and pinch of salt; visual confirmation unavailable.",
                        "visual_cue": "Smooth golden dal consistency (spoken cue)",
                        "approximate_quantity": "10 mins soak (explicitly spoken)",
                        "timestamp": "00:05",
                        "timestamp_seconds": 5.0,
                        "frame_url": None,
                        "visibility": "not_visible",
                        "duration_note": "10 mins soak",
                        "duration_status": "explicitly_mentioned",
                        "confidence": "medium",
                        "uncertainty_explanation": "Audio-only sample: no video frames were captured to verify dal texture or salt pinch.",
                    },
                    {
                        "step_number": 2,
                        "instruction": "Heat ghee in a small tadka ladle, crackle cumin and mustard seeds, then bloom garlic and hing.",
                        "spoken_instruction": "For the tadka, warm ghee in a small ladle, let cumin and mustard seeds pop completely, add crushed garlic and hing, and pour immediately while sizzling.",
                        "stage": "Tempering & Pouring",
                        "cooking_stage_code": "heating",
                        "detected_action": "Audio-only recording; tempering pour and seed crackle inferred from speech only.",
                        "gesture_type": "uncertain_or_not_visible",
                        "ai_interpretation": "Auditory cues ('pop completely', 'while sizzling') guide tempering finish without video frames.",
                        "visual_cue": "Golden garlic edges and fragrant sizzling froth (spoken cue)",
                        "approximate_quantity": None,
                        "timestamp": "00:25",
                        "timestamp_seconds": 25.0,
                        "frame_url": None,
                        "visibility": "not_visible",
                        "duration_note": "Until seeds pop",
                        "duration_status": "needs_confirmation",
                        "confidence": "medium",
                        "uncertainty_explanation": "Audio-only sample: pouring speed and garlic browning level cannot be visually confirmed.",
                    },
                ],
                ensure_ascii=False,
            ),
            visual_cues_json=json.dumps([], ensure_ascii=False),
            family_tips_json=json.dumps(
                [
                    "Add hing only right before pouring the tadka over the dal so it blooms without turning bitter."
                ],
                ensure_ascii=False,
            ),
            uncertainties_json=json.dumps(
                [
                    "Exact cup quantity of toor dal was not spoken; confirm desired portion size."
                ],
                ensure_ascii=False,
            ),
            warnings_json=json.dumps(
                [
                    "DEMONSTRATION SAMPLE: Pre-loaded English sample recipe for search and filter verification."
                ],
                ensure_ascii=False,
            ),
            confidence_summary_json=json.dumps(
                {
                    "overall_confidence": "high",
                    "audio_clarity": "Clear conversational English audio",
                    "visual_clarity": "Audio-only sample",
                    "source_mode": "demo",
                    "notes": "Labeled demonstration sample",
                }
            ),
            source_mode="demo",
            is_demo=True,
            is_approved=True,
            user_id=demo_user.id,
        ),
    ]

    db.add_all(demo_recipes)
    db.commit()
    for demo_r in demo_recipes:
        sync_cooking_events_from_recipe(db, demo_r, replace=False)
        ensure_family_memory(db, demo_r)


def list_recipes(
    db: Session,
    *,
    q: str | None = None,
    language: str | None = None,
    cuisine: str | None = None,
    category: str | None = None,
    only_user_saved: bool = False,
) -> list[RecipeResponse]:
    """Search and filter saved and demo recipes."""
    query = db.query(Recipe)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Recipe.title.ilike(pattern),
                Recipe.cook_name.ilike(pattern),
                Recipe.cuisine.ilike(pattern),
                Recipe.description.ilike(pattern),
                Recipe.ingredients_json.ilike(pattern),
            )
        )

    if language and language.strip().lower() != "all":
        query = query.filter(Recipe.language.ilike(language.strip()))

    if cuisine and cuisine.strip().lower() != "all":
        query = query.filter(Recipe.cuisine.ilike(f"%{cuisine.strip()}%"))

    if category and category.strip().lower() != "all":
        query = query.filter(Recipe.category.ilike(f"%{category.strip()}%"))

    if only_user_saved:
        query = query.filter(Recipe.is_demo.is_(False))

    items = query.order_by(desc(Recipe.updated_at)).all()
    return [recipe_to_response(item) for item in items]


def get_recipe_by_id(db: Session, recipe_id: str) -> Recipe | None:
    return db.query(Recipe).filter(Recipe.id == recipe_id).first()


def get_recipe_by_share_token(db: Session, share_token: str) -> Recipe | None:
    return db.query(Recipe).filter(Recipe.share_token == share_token).first()


def update_recipe_record(
    db: Session, recipe: Recipe, payload: RecipeUpdateRequest
) -> RecipeResponse:
    """Apply user edits from recipe review or cookbook edit form."""
    data = payload.model_dump(exclude_unset=True)
    simple_fields = (
        "title",
        "cook_name",
        "language",
        "cuisine",
        "category",
        "description",
        "prep_time",
        "cook_time",
        "servings",
        "transcript",
        "translation",
        "is_approved",
    )
    for field in simple_fields:
        if field in data:
            setattr(recipe, field, data[field])

    if "ingredients" in data and data["ingredients"] is not None:
        recipe.ingredients_json = json.dumps(data["ingredients"], ensure_ascii=False)
    if "steps" in data and data["steps"] is not None:
        recipe.instructions_json = json.dumps(data["steps"], ensure_ascii=False)
    if "visual_cues" in data and data["visual_cues"] is not None:
        recipe.visual_cues_json = json.dumps(data["visual_cues"], ensure_ascii=False)
    if "family_tips" in data and data["family_tips"] is not None:
        recipe.family_tips_json = json.dumps(data["family_tips"], ensure_ascii=False)
    if "uncertainties" in data and data["uncertainties"] is not None:
        recipe.uncertainties_json = json.dumps(
            data["uncertainties"], ensure_ascii=False
        )
    if "warnings" in data and data["warnings"] is not None:
        recipe.warnings_json = json.dumps(data["warnings"], ensure_ascii=False)

    recipe.updated_at = datetime.now(UTC)
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    if "steps" in data and data["steps"] is not None:
        sync_cooking_events_from_recipe(db, recipe, replace=True)
    if "family_tips" in data and data["family_tips"] is not None:
        mem = ensure_family_memory(db, recipe)
        mem.personal_tips_json = recipe.family_tips_json
        db.add(mem)
        db.commit()
    return recipe_to_response(recipe)


def delete_recipe_record(db: Session, recipe: Recipe, settings: Settings) -> None:
    """Delete a recipe and safely clean up any private media artifacts linked only to it."""
    storage = StorageService(settings)
    media_key = recipe.media_key
    job = db.query(ProcessingJob).filter(ProcessingJob.recipe_id == recipe.id).first()
    if job:
        if job.mode != settings.app_mode:
            from fastapi import HTTPException

            raise HTTPException(
                409,
                "Switch back to the original processing mode before removing this recording.",
            )
        if settings.is_live_mode and job.transcription_job_name:
            try:
                storage.s3_client.delete_object(
                    Bucket=settings.transcribe_output_bucket or settings.s3_bucket_name,
                    Key=f"transcripts/{job.id}/{job.transcription_job_name}.json",
                )
            except (BotoCoreError, ClientError):
                logger.warning(
                    "Cloud transcript cleanup incomplete. Check the bucket lifecycle."
                )
        if job.thumbnail_key:
            storage.delete_object(job.thumbnail_key)
        storage.delete_object(f"artifacts/{job.id}/extracted_audio.wav")
        for f in (settings.storage_path / "frames" / recipe.id).glob("*.jpg"):
            storage.delete_object(f"frames/{recipe.id}/{f.name}")
        db.delete(job)
        db.flush()
    db.query(CookingEvent).filter(CookingEvent.recipe_id == recipe.id).delete()
    db.query(FamilyMemory).filter(FamilyMemory.recipe_id == recipe.id).delete()
    db.query(ProcessingJob).filter(ProcessingJob.recipe_id == recipe.id).update(
        {ProcessingJob.recipe_id: None}
    )
    db.delete(recipe)
    db.commit()
    if media_key:
        storage.delete_object(media_key)
    frames_dir = settings.storage_path / "frames" / recipe.id
    if frames_dir.exists():
        shutil.rmtree(frames_dir, ignore_errors=True)
    thumbs_dir = settings.storage_path / "thumbnails" / recipe.id
    if thumbs_dir.exists():
        shutil.rmtree(thumbs_dir, ignore_errors=True)


def ensure_share_token(db: Session, recipe: Recipe) -> str:
    """Generate and persist a secure unguessable share token for a recipe."""
    if not recipe.share_token:
        recipe.share_token = secrets.token_urlsafe(24)
        recipe.updated_at = datetime.now(UTC)
        db.add(recipe)
        db.commit()
        db.refresh(recipe)
    return recipe.share_token


def translate_recipe_record(
    db: Session,
    recipe: Recipe,
    target_language: str,
    settings: Settings,
) -> RecipeResponse:
    """Translate a recipe's transcript and instructions using the configured AI provider."""
    if (
        json.loads(recipe.confidence_summary_json or "{}").get("workflow")
        and not settings.is_live_mode
    ):
        if recipe.language.lower() == "english":
            recipe.translation = recipe.transcript
            db.commit()
            return recipe_to_response(recipe)
        from fastapi import HTTPException

        raise HTTPException(
            409, "Keep the original transcript or configure a live translation model."
        )
    provider = get_ai_provider(settings)
    steps = [
        CookingStepSchema.model_validate(s)
        for s in json.loads(recipe.instructions_json or "[]")
    ]
    translated = provider.translate_recipe_content(
        title=recipe.title,
        transcript=recipe.transcript,
        steps=steps,
        source_language=recipe.language,
        target_language=target_language,
    )
    recipe.translation = translated
    recipe.updated_at = datetime.now(UTC)
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return recipe_to_response(recipe)


def get_dashboard_stats(db: Session, settings: Settings) -> dict[str, Any]:
    """Compute dashboard summary metrics, language/cuisine charts, and recent activity."""
    recipes = db.query(Recipe).order_by(desc(Recipe.updated_at)).all()
    jobs = (
        db.query(ProcessingJob).order_by(desc(ProcessingJob.updated_at)).limit(8).all()
    )

    lang_counts: dict[str, int] = {}
    cuisine_counts: dict[str, int] = {}
    approved_count = 0
    demo_count = 0
    user_preserved_count = 0

    for r in recipes:
        lang_counts[r.language] = lang_counts.get(r.language, 0) + 1
        c_name = r.cuisine or "Traditional Home"
        cuisine_counts[c_name] = cuisine_counts.get(c_name, 0) + 1
        if r.is_approved:
            approved_count += 1
        if r.is_demo:
            demo_count += 1
        else:
            user_preserved_count += 1

    return {
        "mode": settings.app_mode,
        "aws_configured": settings.has_aws_credentials(),
        "total_recipes": len(recipes),
        "user_preserved_recipes": user_preserved_count,
        "demo_recipes": demo_count,
        "approved_recipes": approved_count,
        "active_jobs": sum(1 for j in jobs if j.status in {"uploaded", "processing"}),
        "language_breakdown": [{"name": k, "value": v} for k, v in lang_counts.items()],
        "cuisine_breakdown": [
            {"name": k, "value": v} for k, v in cuisine_counts.items()
        ],
        "recent_recipes": [recipe_to_response(r).model_dump() for r in recipes[:5]],
        "recent_jobs": [job_to_status_response(j).model_dump() for j in jobs[:5]],
    }


def _update_job_stage(
    db: Session,
    job: ProcessingJob,
    stage_key: str,
    stage_status: str,
    message: str,
) -> None:
    """Persist stage transition to the database so status polling shows genuine backend progress."""
    raw_stages = json.loads(job.stage_details_json or "[]")
    if not raw_stages:
        raw_stages = build_initial_stage_details()

    now_iso = datetime.now(UTC).isoformat()
    for item in raw_stages:
        if item["key"] == stage_key:
            item["status"] = stage_status
            item["message"] = message
            item["updated_at"] = now_iso
            break

    job.current_stage = stage_key
    job.stage_details_json = json.dumps(raw_stages)
    job.updated_at = datetime.now(UTC)
    db.add(job)
    db.commit()


def execute_processing_job(job_id: str, settings: Settings) -> None:
    """
    Asynchronous background worker that executes the complete media-to-recipe pipeline.

    Uses a dedicated SQLAlchemy session and safely cleans up temporary processing files.
    Never silently falls back from LIVE AWS mode to fake mock output.
    """
    db = SessionLocal()
    job_tmp_dir = settings.temp_path / job_id
    job_tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not job:
            logger.error("ProcessingJob %s not found.", job_id)
            return

        job.status = "processing"
        job.error_message = None
        job.updated_at = datetime.now(UTC)
        db.add(job)
        db.commit()

        storage = StorageService(settings)
        local_media_path = storage.get_local_path(job.media_key or "")
        if not local_media_path.exists():
            raise FileNotFoundError(
                "Uploaded media file could not be found in private storage."
            )

        media_ext = local_media_path.suffix.lower().lstrip(".")
        pre_warnings: list[str] = []
        static_frames: list[FrameObservationInput] = []
        audio_storage_key = job.media_key or ""
        audio_format = media_ext
        has_audio = False
        thumbnail_key: str | None = None

        # Stage 2: Extract audio from video (frames will be sampled around speech timestamps in Stage 4)
        video_duration_seconds: float | None = None
        if job.media_kind == "video":
            ffmpeg_bin = resolve_ffmpeg_executable()
            if ffmpeg_bin:
                video_duration_seconds = probe_media_duration(
                    ffmpeg_bin, local_media_path
                )
            _update_job_stage(
                db,
                job,
                "extracting_audio",
                "in_progress",
                "Extracting audio track with FFmpeg before speech-aligned frame sampling...",
            )
            extracted_wav = job_tmp_dir / "extracted_audio.wav"
            audio_res = extract_audio_from_video(local_media_path, extracted_wav)
            if audio_res.has_audio and audio_res.audio_path:
                has_audio = True
                audio_format = "wav"
                extracted_key = f"artifacts/{job.id}/extracted_audio.wav"
                storage.upload_file(
                    audio_res.audio_path, extracted_key, content_type="audio/wav"
                )
                audio_storage_key = extracted_key
            elif audio_res.warning:
                pre_warnings.append(audio_res.warning)

            _update_job_stage(
                db,
                job,
                "extracting_audio",
                "completed",
                f"Audio extraction complete ({'audio track found' if has_audio else 'no audio stream detected'}).",
            )
        elif job.media_kind == "audio":
            has_audio = True
            _update_job_stage(
                db,
                job,
                "extracting_audio",
                "skipped",
                "Direct audio upload detected; skipping video audio extraction.",
            )
        else:
            # Image upload
            has_audio = False
            pre_warnings.append(
                "Uploaded image contains no audio track; spoken quantities and step timings need confirmation."
            )
            frame_storage_key = f"frames/{job.id}/frame_001.jpg"
            saved_frame_path = storage.save_local_file(
                local_media_path, frame_storage_key
            )
            thumb_path = job_tmp_dir / "cover_thumb.jpg"
            created = create_thumbnail(local_media_path, thumb_path)
            if created:
                thumbnail_key = f"thumbnails/{job.id}/cover.jpg"
                storage.save_local_file(created, thumbnail_key)
                storage.save_local_file(created, frame_storage_key)
            bright, sharp, _low_l, _blur, q_warn = assess_frame_quality(
                saved_frame_path
            )
            if q_warn:
                pre_warnings.append(f"Uploaded image quality warning: {q_warn}.")
            static_frames = [
                FrameObservationInput(
                    timestamp_label=None,
                    path=saved_frame_path,
                    timestamp_seconds=None,
                    frame_url=f"/api/recipes/{job.id}/frames/frame_001.jpg",
                    brightness_score=bright,
                    blur_score=sharp,
                    quality_warning=q_warn,
                )
            ]
            _update_job_stage(
                db,
                job,
                "extracting_audio",
                "skipped",
                "Image upload detected; skipping audio extraction.",
            )

        if thumbnail_key:
            job.thumbnail_key = thumbnail_key
            db.add(job)
            db.commit()

        def speech_aligned_frame_sampler(
            transcript_segments: list[TranscriptSegment],
        ) -> tuple[list[FrameObservationInput], list[str]]:
            if job.media_kind != "video":
                return [], []
            target_ts = sampling_times(transcript_segments, settings.max_sampled_frames)
            frames_dir = job_tmp_dir / "frames"
            frames, _duration, frame_warnings = sample_frames_around_timestamps(
                local_media_path,
                frames_dir,
                target_timestamps=target_ts,
                max_frames=settings.max_sampled_frames,
                fallback_interval_seconds=settings.frame_sample_interval_seconds,
            )

            nonlocal thumbnail_key
            if frames and not thumbnail_key:
                thumb_path = job_tmp_dir / "cover_thumb.jpg"
                created = create_thumbnail(frames[0].frame_path, thumb_path)
                if created:
                    thumbnail_key = f"thumbnails/{job.id}/cover.jpg"
                    storage.upload_file(
                        created, thumbnail_key, content_type="image/jpeg"
                    )
                    job.thumbnail_key = thumbnail_key
                    db.add(job)
                    db.commit()

            frame_inputs: list[FrameObservationInput] = []
            manifest_entries: list[dict[str, Any]] = []
            for sampled in frames:
                key = f"frames/{job.id}/{sampled.frame_path.name}"
                # upload_file persists a local copy safely and uploads to private S3 in LIVE mode
                storage.upload_file(sampled.frame_path, key, content_type="image/jpeg")
                persisted_path = storage.get_local_path(key)

                # Match every extracted frame to the nearest transcript segment by actual timestamp
                seg_idx, nearest_seg, delta_sec = match_timestamp_to_nearest_segment(
                    sampled.timestamp_seconds,
                    transcript_segments,
                )
                spoken_ctx = (
                    get_segment_text(nearest_seg) if nearest_seg is not None else None
                )
                seg_start, seg_end = (
                    get_segment_bounds(nearest_seg)
                    if nearest_seg is not None
                    else (None, None)
                )

                frame_url = f"/api/recipes/{job.id}/frames/{sampled.frame_path.name}"
                frame_inputs.append(
                    FrameObservationInput(
                        timestamp_label=sampled.timestamp_label,
                        path=persisted_path,
                        timestamp_seconds=sampled.timestamp_seconds,
                        frame_url=frame_url,
                        spoken_context=spoken_ctx,
                        brightness_score=sampled.brightness_score,
                        blur_score=sampled.blur_score,
                        quality_warning=sampled.quality_warning,
                    )
                )
                manifest_entries.append(
                    {
                        "frame_name": sampled.frame_path.name,
                        "frame_url": frame_url,
                        "timestamp_label": sampled.timestamp_label,
                        "timestamp_seconds": sampled.timestamp_seconds,
                        "brightness_score": sampled.brightness_score,
                        "blur_score": sampled.blur_score,
                        "quality_warning": sampled.quality_warning,
                        "matched_segment_index": seg_idx,
                        "matched_segment_text": spoken_ctx,
                        "matched_segment_start_seconds": seg_start,
                        "matched_segment_end_seconds": seg_end,
                        "timestamp_delta_seconds": delta_sec,
                    }
                )

            if manifest_entries:
                manifest_key = f"frames/{job.id}/frames_manifest.json"
                storage.save_bytes_local(
                    json.dumps(manifest_entries, ensure_ascii=False, indent=2).encode(
                        "utf-8"
                    ),
                    manifest_key,
                )
            return frame_inputs, frame_warnings

        # Run Strands Audio-Visual Recipe Agent (Stages 3 -> 7)
        def stage_hook(stage_key: str, status: str, message: str) -> None:
            _update_job_stage(db, job, stage_key, status, message)

        if job.media_kind == "video":
            from app.agents.winter import run_video

            payload, transcript_text, segments, transcribe_job_name = run_video(
                settings=settings,
                job=job,
                source=local_media_path,
                wav=extracted_wav if has_audio else None,
                audio_key=audio_storage_key,
                duration=video_duration_seconds,
                sampler=speech_aligned_frame_sampler,
                warnings=pre_warnings,
                notify=stage_hook,
            )
        else:
            agent = RecipePreservationAgent(settings)
            payload, transcript_text, segments, transcribe_job_name = agent.run(
                job_id=job.id,
                storage_key=audio_storage_key,
                media_format=audio_format,
                media_kind=job.media_kind,
                recipe_title=job.recipe_title,
                cook_name=job.cook_name,
                language=job.language,
                cuisine=job.cuisine,
                description=job.description,
                has_audio=has_audio,
                media_duration_seconds=video_duration_seconds,
                sampled_frames=static_frames,
                frame_sampler=speech_aligned_frame_sampler
                if job.media_kind == "video"
                else None,
                pre_warnings=pre_warnings,
                on_stage=stage_hook,
            )

        # Persist generated recipe record
        cover_url = (
            f"/api/recipes/{job.id}/thumbnail"
            if thumbnail_key
            else "/images/hero-kitchen.jpg"
        )
        media_playback_url = (
            f"/api/recipes/{job.id}/media"
            if job.media_kind in {"video", "audio"}
            else None
        )
        recipe = Recipe(
            id=job.id,
            title=payload.title,
            cook_name=payload.cook_name,
            language=payload.language,
            cuisine=payload.cuisine,
            category=payload.category,
            description=payload.description,
            prep_time=payload.prep_time,
            cook_time=payload.cook_time,
            servings=payload.servings,
            media_key=job.media_key,
            media_url=media_playback_url,
            cover_image_url=cover_url,
            transcript=transcript_text,
            translation=payload.translation,
            ingredients_json=json.dumps(
                [i.model_dump() for i in payload.ingredients], ensure_ascii=False
            ),
            instructions_json=json.dumps(
                [s.model_dump() for s in payload.steps], ensure_ascii=False
            ),
            visual_cues_json=json.dumps(
                [v.model_dump() for v in payload.visual_cues], ensure_ascii=False
            ),
            family_tips_json=json.dumps(payload.family_tips, ensure_ascii=False),
            uncertainties_json=json.dumps(payload.uncertainties, ensure_ascii=False),
            warnings_json=json.dumps(payload.warnings, ensure_ascii=False),
            confidence_summary_json=json.dumps(
                payload.confidence_summary.model_dump(), ensure_ascii=False
            ),
            source_mode=settings.app_mode,
            is_demo=False,
            is_approved=False,
        )
        # Keep existing recipe updated if retrying job
        existing_recipe = db.query(Recipe).filter(Recipe.id == job.id).first()
        if existing_recipe:
            existing_recipe.title = recipe.title
            existing_recipe.cook_name = recipe.cook_name
            existing_recipe.language = recipe.language
            existing_recipe.cuisine = recipe.cuisine
            existing_recipe.category = recipe.category
            existing_recipe.description = recipe.description
            existing_recipe.prep_time = recipe.prep_time
            existing_recipe.cook_time = recipe.cook_time
            existing_recipe.servings = recipe.servings
            existing_recipe.media_url = recipe.media_url
            existing_recipe.cover_image_url = recipe.cover_image_url
            existing_recipe.transcript = recipe.transcript
            existing_recipe.translation = recipe.translation
            existing_recipe.ingredients_json = recipe.ingredients_json
            existing_recipe.instructions_json = recipe.instructions_json
            existing_recipe.visual_cues_json = recipe.visual_cues_json
            existing_recipe.family_tips_json = recipe.family_tips_json
            existing_recipe.uncertainties_json = recipe.uncertainties_json
            existing_recipe.warnings_json = recipe.warnings_json
            existing_recipe.confidence_summary_json = recipe.confidence_summary_json
            existing_recipe.source_mode = settings.app_mode
            existing_recipe.updated_at = datetime.now(UTC)
            db.add(existing_recipe)
        else:
            db.add(recipe)

        job.transcript = transcript_text
        job.transcript_segments_json = json.dumps(
            [s.model_dump() for s in segments], ensure_ascii=False
        )
        job.transcription_job_name = transcribe_job_name
        job.recipe_id = job.id
        job.status = "completed"
        job.current_stage = "completed"
        job.updated_at = datetime.now(UTC)
        db.add(job)
        db.commit()

        saved_recipe = db.query(Recipe).filter(Recipe.id == job.id).first()
        if saved_recipe:
            sync_cooking_events_from_recipe(db, saved_recipe, replace=True)
            ensure_family_memory(db, saved_recipe)

    except Exception as exc:
        db.rollback()
        logger.exception("ProcessingJob %s failed", job_id)
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if job:
            failed_stage = (
                job.current_stage
                if job.current_stage not in {"completed", "failed"}
                else "generating_recipe"
            )
            _update_job_stage(db, job, failed_stage, "failed", str(exc))
            job.status = "failed"
            job.current_stage = failed_stage
            job.error_message = str(exc)
            job.updated_at = datetime.now(UTC)
            db.add(job)
            db.commit()
    finally:
        db.close()
        if job_tmp_dir.exists():
            shutil.rmtree(job_tmp_dir, ignore_errors=True)


def get_job_transcription(db: Session, job: ProcessingJob) -> TranscriptionResponse:
    """Return stored transcription and segments for a job."""
    segments = [
        TranscriptSegment.model_validate(item)
        for item in json.loads(job.transcript_segments_json or "[]")
    ]
    warnings: list[str] = []
    if job.mode == "demo" and job.media_kind != "video":
        warnings.append("DEMO MODE: Sample/simulated transcript fixture.")
    if not (job.transcript or "").strip():
        warnings.append("No spoken transcript available for this upload.")
    return TranscriptionResponse(
        job_id=job.id,
        recipe_title=job.recipe_title,
        language=job.language,
        mode="live" if job.mode == "live" else "demo",
        transcript=job.transcript or "",
        segments=segments,
        transcription_job_name=job.transcription_job_name,
        warnings=warnings,
    )
