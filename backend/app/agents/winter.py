"""Video workflow. Strands controls ordering, the join and per-node results.
The nodes implement AgentBase without a remote language model or arbitrary tools.
"""

from __future__ import annotations

import json
import re
from importlib.metadata import version

from strands.agent.agent_result import AgentResult
from strands.multiagent import GraphBuilder
from strands.multiagent.base import Status
from strands.telemetry.metrics import EventLoopMetrics

from app.agents import local_media
from app.agents.tools import synchronize_speech_and_actions, validate_recipe
from app.schemas.processing_schema import TranscriptSegment
from app.schemas.recipe_schema import (
    ConfidenceSummarySchema,
    CookingStepSchema,
    IngredientSchema,
    StructuredRecipePayload,
)
from app.services.transcription_service import TranscriptionService
from app.utils.cooking_cues import CARROT, MILK, VAGUE, anchor, pre_milk_cue
from app.utils.sync_utils import get_segment_bounds

# Use ingredient-specific spans. A number next to milk cannot become an amount of sugar.
FOODS = {
    "Carrots": CARROT,
    "Ghee": r"\b(?:ghee|toop|tup|clarified butter)\b|घी|तूप",
    "Milk": MILK,
    "Sugar": r"\b(?:sugar|cheeni|chini|sakhar)\b|चीनी|साखर",
    "Cardamom": r"\b(?:cardamom|elaichi|ilaichi|velchi)\b|इलायची|वेलची",
    "Almonds": r"\b(?:almonds?|badam)\b|बादाम",
    "Pistachios": r"\b(?:pistachios?|pista)\b|पिस्ता",
    "Cashews": r"\b(?:cashews?|kaju)\b|काजू",
    "Raisins": r"\braisins?\b|किशमिश",
    "Salt": r"\bsalt\b|नमक|मीठ(?![ाीे])",
    "Oil": r"\boil\b|तेल",
    "Water": r"\bwater\b|पानी|पाणी",
    "Flour": r"\bflour\b|आटा|पीठ",
    "Rice": r"\brice\b|चावल|तांदूळ",
    "Cumin": r"\bcumin\b|जीरा",
    "Butter": r"(?<!clarified )\bbutter\b|मक्खन",
    "Tomatoes": r"\btomato(?:es)?\b|टमाटर",
    "Onions": r"\bonions?\b|प्याज|कांदा",
}
QTY = re.compile(
    r"(?<![\w./\-–—])"
    r"(\d+(?:[./]\d+)?|½|half(?: a)?|one|two|three|आध[ाीे]|अर्ध[ाीे]|aadh[ai]|ardh[ai]|एक|दो|दोन|तीन)"
    r"\s*(?:big |large )?"
    r"(cups?|bowls?|tablespoons?|teaspoons?|spoons?|lit(?:er|re)s?|tsp|tbsp|kg|ml|grams?|लीटर|लिटर|चम्मच|चमचे?|वाटी|वाट्या|कटोरा|कप|किलो|ग्राम|ग्रॅम)"
    r"(?:\s+of)?\s+(?:full[- ]cream\s+|whole\s+|grated\s+|किसा हुआ\s+|किसलेले\s+)?$",
    re.IGNORECASE,
)
# Never take just the upper bound of a range or the fraction of a mixed number.
_PARTIAL = re.compile(
    r"(?:[-–—/]|\d+|\b(?:to|or|one|two|three|से|ते|या|किंवा|एक|दो|दोन|तीन))\s*$",
    re.IGNORECASE,
)


def ingredients(text):
    result = []
    for name, pattern in FOODS.items():
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        if not matches:
            continue
        quantities = []
        for match in matches:
            q = QTY.search(text[: match.start()])
            if q and not _PARTIAL.search(text[: q.start()]):
                amount = q.group(1).casefold()
                if re.fullmatch(
                    r"half(?: a)?|आध[ाीे]|अर्ध[ाीे]|aadh[ai]|ardh[ai]", amount
                ):
                    amount = "½"
                quantities.append((amount, q.group(2).casefold()))
        quantity, unit = quantities[0] if len(set(quantities)) == 1 else (None, None)
        result.append(
            IngredientSchema(
                name=name,
                quantity=quantity,
                unit=unit,
                source="audio",
                status="explicitly_mentioned" if quantity else "needs_confirmation",
                confidence="medium" if quantity else "low",
            )
        )
    return result


def instruction(text, language):
    """Small, inspectable templates for the winter dish, gated on words actually present."""
    t = text.lower()
    if language == "English":
        if "carrot" in t and "grate" in t and "peel" in t and "wash" in t:
            return "Wash and peel the carrots, then grate them into a bowl."
        if ("clarified butter" in t or "ghee" in t) and "pan" in t and "low heat" in t:
            return (
                "Warm the ghee in a heavy pan over low heat."
                if "heavy" in t
                else "Warm the ghee in a pan over low heat."
            )
        if "carrot" in t and "glossy" in t and "soft" in t and "red" in t:
            return "Stir the carrots until they look glossy and deeper red. Check that they feel soft before moving on."
        if "pour" in t and t.count("milk") >= 2 and "gone" in t and "stir" in t:
            return "Pour in the milk. Keep stirring until almost no liquid remains."
        if "sugar" in t and "to taste" in t and "little cardamom" in t:
            return "Sweeten to taste, then add a little cardamom. Check the gesture for the amount."
        if (
            "holds together" in t
            and "almonds" in t
            and "pistachios" in t
            and "warm" in t
        ):
            return (
                "Once it holds together, top with almonds and pistachios. Serve warm."
            )
    return text[:1000]


def bounded_segments(segments, duration):
    clean = []
    for s in segments:
        a, b = get_segment_bounds(s)
        if a is None or a >= duration or not s.text.strip():
            continue
        b = min(b if b is not None else a + 0.5, duration)
        if b > a:
            clean.append(
                s.model_copy(
                    update={
                        "start_seconds": a,
                        "end_seconds": b,
                        "start_time": f"{a}s",
                        "end_time": f"{b}s",
                        "text": s.text.strip()[:1000],
                        "cue_seconds": s.cue_seconds
                        if s.cue_seconds is not None and a <= s.cue_seconds < b
                        else None,
                    }
                )
            )
    return sorted(clean, key=lambda s: s.start_seconds)


def make_step(i, event, language):
    speech = event["spoken_instruction"] or ""
    vague = bool(VAGUE.search(speech))
    hint = None
    if vague:
        hint = "Check the amount with the cook. A gesture alone cannot establish an exact measure."
    visual = event["detected_action"] if event["frame_url"] else None
    tip = visual
    if (
        "peel" in speech.lower()
        and "grate" in speech.lower()
        and "carrot" in speech.lower()
    ):
        tip = "Look for thin shreds of carrot before cooking."
    return CookingStepSchema(
        step_number=i,
        instruction=instruction(speech, language)
        if speech
        else "Review this moment and add the missing instruction.",
        spoken_instruction=speech or None,
        stage=event["cooking_stage"],
        cooking_stage_code=event["cooking_stage_code"],
        detected_action=visual,
        gesture_type=event["gesture_type"],
        ai_interpretation=event["ai_interpretation"],
        visual_cue=tip,
        timestamp=event["timestamp"],
        timestamp_seconds=event["timestamp_seconds"],
        frame_url=event["frame_url"],
        confidence="low" if not event["frame_url"] else event["confidence"],
        visibility=event["visibility"],
        uncertainty_explanation=hint or event["uncertainty_explanation"],
        speech_start=event["segment_start_seconds"],
        speech_end=event["segment_end_seconds"],
        needs_measure=vague,
    )


class Stage:
    """Deterministic Strands AgentBase adapter. Each run owns its data and callbacks."""

    def __init__(self, fn):
        self.fn = fn

    def __call__(self, prompt=None, **kwargs):
        message = self.fn()
        return AgentResult(
            stop_reason="end_turn",
            message={"role": "assistant", "content": [{"text": message}]},
            metrics=EventLoopMetrics(),
            state={},
        )

    async def invoke_async(self, prompt=None, **kwargs):
        return self(prompt, **kwargs)

    async def stream_async(self, prompt=None, **kwargs):
        yield {"result": await self.invoke_async(prompt, **kwargs)}


def run_video(
    *, settings, job, source, wav, audio_key, duration, sampler, warnings, notify
):
    if not duration or duration <= 0:
        raise ValueError(
            "No playable video duration. Export the recording as an MP4 and try again."
        )
    if duration > 600:
        raise ValueError("Trim the clip to ten minutes or less before processing.")
    live = settings.is_live_mode
    sample = local_media.example_data(source, settings.demo_fixtures_dir)
    prepared = not live and sample and not local_media.weights_ready()
    if sample:
        warnings.append(
            "Illustrated example with synthetic narration. No real family footage."
        )
        job.language = "English"
    state = {
        "segments": [],
        "job_name": None,
        "speech": "No audio",
        "vision": "No frames",
    }

    def speech():
        notify(
            "transcribing_conversation",
            "in_progress",
            "Reading the cook’s words and time ranges…",
        )
        if wav and live:
            r = TranscriptionService(settings).transcribe_media(
                job_id=job.id,
                s3_key=audio_key,
                media_format="wav",
                language=job.language,
                recipe_title=job.recipe_title,
            )
            state.update(
                segments=r.segments,
                job_name=r.transcription_job_name,
                speech="Amazon Transcribe",
            )
            warnings.extend(r.warnings)
        elif wav and prepared:
            state.update(
                segments=[
                    TranscriptSegment(
                        start_seconds=s["start"], end_seconds=s["end"], text=s["text"]
                    )
                    for s in sample
                ],
                speech="Storyboard captions",
            )
        elif wav and local_media.weights_ready():
            state.update(
                segments=local_media.transcribe(wav, job.language),
                speech="Whisper tiny · CPU",
            )
        elif wav:
            raise ValueError(
                "Run Install-Models.bat or python model_setup.py in backend and restart to transcribe your recording."
            )
        state["segments"] = bounded_segments(state["segments"], duration)
        if not state["segments"]:
            warnings.append(
                "No timed speech was found. Review the frames and add instructions manually."
            )
        state["text"] = " ".join(s.text for s in state["segments"])
        if len(state["segments"]) > settings.max_sampled_frames:
            warnings.append(
                "This clip has more speech segments than the frame budget. Some instructions will be speech-only."
            )
        message = f"{len(state['segments'])} spoken moments"
        notify("transcribing_conversation", "completed", message)
        return message

    def frames():
        notify(
            "analyzing_cooking_visuals",
            "in_progress",
            "Extracting time-matched frames and checking visible actions…",
        )
        pictures, notes = sampler(state["segments"])
        warnings.extend(notes)
        if not pictures:
            raise ValueError(
                "The video could not be decoded. Try an MP4 with H.264 video."
            )
        if live and settings.use_bedrock_vision:
            from app.services.ai_provider import BedrockAIProvider

            cues = BedrockAIProvider(settings).analyze_visual_frames(
                pictures, job.recipe_title, job.language
            )
            state["vision"] = "Amazon Bedrock"
        else:
            cues = local_media.local_cues(pictures, sample if prepared else None)
            state["vision"] = (
                "Storyboard labels"
                if prepared
                else (
                    "CLIP · CPU"
                    if local_media.weights_ready()
                    else "Manual frame review"
                )
            )
        state["cues"] = cues
        message = f"{len(cues)} frames checked"
        notify("analyzing_cooking_visuals", "completed", message)
        return message

    def pantry():
        notify("extracting_ingredients", "in_progress", "Checking spoken quantities…")
        state["ingredients"] = ingredients(state["text"])
        message = f"{len(state['ingredients'])} ingredients"
        notify("extracting_ingredients", "completed", message)
        return message

    def align():
        notify(
            "generating_recipe",
            "in_progress",
            "Pairing speech and gestures by timestamp…",
        )
        # Make the choice per interval, even when adjacent utterances overlap.
        events = []
        for s in state["segments"] or [None]:
            candidates = state["cues"]
            if s is not None:
                within = [
                    c
                    for c in candidates
                    if s.start_seconds <= c.timestamp_seconds < s.end_seconds
                ]
                target = anchor(s)
                vague = bool(VAGUE.search(s.text))

                def priority(c, vague=vague, target=target):
                    measure = c.gesture_type in (
                        "pinching_gesture",
                        "spoon_measurement",
                        "handful_gesture",
                        "pouring",
                    )
                    return (
                        c.visibility not in ("uncertain", "not_visible"),
                        vague and measure,
                        -abs(c.timestamp_seconds - target),
                    )

                candidates = [max(within, key=priority)] if within else []
            result = synchronize_speech_and_actions(
                segments_json=json.dumps([s.model_dump()] if s else []),
                visual_cues_json=json.dumps([c.model_dump() for c in candidates]),
                max_alignment_gap_seconds=0,
            )
            events.extend(result["synchronized_events"])
        state["steps"] = [
            make_step(i, e, job.language) for i, e in enumerate(events, 1)
        ]
        if not state["steps"]:
            raise ValueError("No usable cooking moments found.")
        message = f"{sum(bool(e['frame_url']) for e in events)} linked frames"
        notify("generating_recipe", "completed", message)
        return message

    def review():
        notify(
            "preparing_final_recipe",
            "in_progress",
            "Checking recipe and flagging missing amounts…",
        )
        tips = []
        steps = state["steps"]
        for n, step in enumerate(steps):
            following = steps[n + 1].spoken_instruction if n + 1 < len(steps) else ""
            tip = pre_milk_cue(
                step.spoken_instruction or "", following or "", job.language
            )
            if tip:
                step.visual_cue = tip
                if tip not in tips:
                    tips.append(tip)
        summary = ConfidenceSummarySchema(
            source_mode=settings.app_mode,
            audio_clarity=state["speech"],
            visual_clarity=state["vision"],
            notes="Strands video workflow",
            overall_confidence="medium" if state["text"] else "low",
        )
        payload = StructuredRecipePayload(
            title=job.recipe_title,
            language=job.language,
            cook_name=job.cook_name,
            cuisine=job.cuisine,
            category="Winter kitchen",
            description=(job.description or "")[:1000],
            ingredients=state["ingredients"],
            steps=state["steps"],
            visual_cues=state["cues"],
            transcript=state["text"],
            family_tips=tips,
            warnings=warnings,
            confidence_summary=summary,
        )
        state["recipe"] = StructuredRecipePayload.model_validate(
            validate_recipe(recipe_json=payload.model_dump_json())
        )
        message = (
            f"{sum(i.quantity is None for i in state['ingredients'])} amounts to check"
        )
        notify("preparing_final_recipe", "completed", message)
        return message

    graph = GraphBuilder()
    for name, func in [
        ("Speech", speech),
        ("Frames", frames),
        ("Ingredients", pantry),
        ("Alignment", align),
        ("Review", review),
    ]:
        graph.add_node(Stage(func), name)
    for a, b in [
        ("Speech", "Frames"),
        ("Speech", "Ingredients"),
        ("Frames", "Alignment"),
        ("Ingredients", "Alignment"),
        ("Alignment", "Review"),
    ]:
        graph.add_edge(a, b)
    graph.set_entry_point("Speech")
    graph.set_execution_timeout(900)
    graph.set_node_timeout(650)
    result = graph.build()("Build a time-aligned cooking draft")
    if result.status != Status.COMPLETED or "recipe" not in state:
        problem = next(
            (
                str(n.result)
                for n in result.results.values()
                if n.status == Status.FAILED
            ),
            "Check the input and model setup.",
        )
        raise ValueError("Strands workflow failed. " + problem[:350])
    summary = state["recipe"].confidence_summary
    summary.workflow = {
        "sdk": version("strands-agents"),
        "sample": bool(sample),
        "storage": "Amazon S3"
        if live
        else ("EC2 disk" if settings.ec2_hosted else "Local disk"),
        "nodes": [
            {
                "name": name,
                "ms": node.execution_time,
                "status": node.status.value,
                "result": str(node.result).strip(),
            }
            for name, node in result.results.items()
        ],
    }
    return state["recipe"], state["text"], state["segments"], state["job_name"]
