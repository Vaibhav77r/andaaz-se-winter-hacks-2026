"""Unit tests for Transcribe JSON parsing, anti-hallucination schema validation, and LIVE mode integrity."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from app.agents.tools import validate_recipe
from app.models.processing_job import ProcessingJob
from app.schemas.recipe_schema import IngredientSchema
from app.services.recipe_service import build_initial_stage_details, execute_processing_job
from app.services.transcription_service import parse_amazon_transcribe_payload
from app.utils.rate_limiter import SlidingWindowRateLimiter


def test_amazon_transcribe_payload_parsing():
    sample_payload = {
        "results": {
            "transcripts": [
                {"transcript": "Gajar ko kaddukas karein. Aadha litre doodh daalein."}
            ],
            "items": [
                {
                    "start_time": "0.10",
                    "end_time": "0.50",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.97", "content": "Gajar"}],
                },
                {
                    "start_time": "0.51",
                    "end_time": "0.70",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.95", "content": "ko"}],
                },
                {
                    "start_time": "0.71",
                    "end_time": "1.20",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.92", "content": "kaddukas"}],
                },
                {
                    "start_time": "1.21",
                    "end_time": "1.60",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.94", "content": "karein"}],
                },
                {"type": "punctuation", "alternatives": [{"confidence": "0.0", "content": "."}]},
                {
                    "start_time": "2.00",
                    "end_time": "2.40",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.98", "content": "Aadha"}],
                },
                {
                    "start_time": "2.41",
                    "end_time": "2.80",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.96", "content": "litre"}],
                },
                {
                    "start_time": "2.81",
                    "end_time": "3.10",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.99", "content": "doodh"}],
                },
                {
                    "start_time": "3.11",
                    "end_time": "3.50",
                    "type": "pronunciation",
                    "alternatives": [{"confidence": "0.91", "content": "daalein"}],
                },
                {"type": "punctuation", "alternatives": [{"confidence": "0.0", "content": "."}]},
            ],
        }
    }

    text, segments = parse_amazon_transcribe_payload(sample_payload)
    assert text == "Gajar ko kaddukas karein. Aadha litre doodh daalein."
    assert len(segments) == 2
    assert segments[0].text == "Gajar ko kaddukas karein."
    assert segments[0].start_time == "0.1s"
    assert segments[1].text == "Aadha litre doodh daalein."


def test_ai_schema_prevents_fabricated_explicit_quantity_status():
    ing = IngredientSchema(
        name="Cardamom",
        quantity=None,
        unit=None,
        confidence="medium",
        source="audio",
        status="explicitly_mentioned",
    )
    assert ing.status == "not_specified"

    raw_payload = {
        "title": "Test Recipe",
        "language": "Hindi",
        "ingredients": [
            {
                "name": "Sugar",
                "quantity": None,
                "unit": None,
                "confidence": "low",
                "source": "audio",
                "status": "explicitly_mentioned",
            }
        ],
        "steps": [
            {
                "step_number": 1,
                "instruction": "Mix well.",
                "confidence": "medium",
            }
        ],
        "transcript": "",
    }
    validated = validate_recipe(recipe_json=json.dumps(raw_payload))
    assert validated["ingredients"][0]["status"] == "not_specified"
    assert any("Sugar" in note for note in validated["uncertainties"])
    assert any("transcript" in warn.lower() for warn in validated["warnings"])


def test_live_mode_never_falls_back_to_demo_on_aws_failure(isolated_app_env, monkeypatch):
    _client, _demo_settings, tmp_path = isolated_app_env

    # Enable live mode with failing S3/Transcribe credentials
    monkeypatch.setenv("APP_MODE", "live")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "invalid_test_key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "invalid_test_secret")

    from app.config import get_settings
    import app.database.connection as db_conn
    import app.services.s3_service as s3_mod
    import app.services.transcription_service as trans_mod

    get_settings.cache_clear()
    live_settings = get_settings()

    def raise_transcribe_error(*_args, **_kwargs):
        raise trans_mod.TranscriptionServiceError("Simulated AWS Transcribe access denied.")

    monkeypatch.setattr(trans_mod.TranscriptionService, "_live_amazon_transcribe", raise_transcribe_error)
    monkeypatch.setattr(s3_mod.StorageService, "upload_file", lambda self, p, k, content_type=None: k)

    # Stage a real audio file in storage
    wav_fixture = Path(live_settings.demo_fixtures_dir) / "sample_cooking_story.wav"
    storage = s3_mod.StorageService(live_settings)
    job_id = str(uuid.uuid4())
    media_key = f"uploads/{job_id}/sample.wav"
    storage.save_local_file(wav_fixture, media_key)

    db = db_conn.SessionLocal()
    try:
        job = ProcessingJob(
            id=job_id,
            filename="sample.wav",
            original_filename="sample.wav",
            media_kind="audio",
            file_size_bytes=wav_fixture.stat().st_size,
            media_key=media_key,
            recipe_title="Live Mode Failure Test",
            language="Hindi",
            mode="live",
            status="processing",
            current_stage="uploading_media",
            stage_details_json=json.dumps(build_initial_stage_details()),
        )
        db.add(job)
        db.commit()
    finally:
        db.close()

    execute_processing_job(job_id, live_settings)

    db = db_conn.SessionLocal()
    try:
        updated = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        assert updated is not None
        assert updated.status == "failed"
        assert updated.recipe_id is None
        assert "Simulated AWS Transcribe access denied" in (updated.error_message or "")
    finally:
        db.close()
        get_settings.cache_clear()


def test_rate_limiter_enforces_limit():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow_request("127.0.0.1") == (True, 0)
    assert limiter.allow_request("127.0.0.1") == (True, 0)
    allowed, retry = limiter.allow_request("127.0.0.1")
    assert allowed is False
    assert retry >= 1


def test_bedrock_ai_provider_converse_parsing_and_model_config(isolated_app_env, monkeypatch):
    _client, _demo_settings, tmp_path = isolated_app_env
    monkeypatch.setenv("APP_MODE", "live")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "amazon.nova-pro-v1:0")

    from app.config import get_settings
    from app.services.ai_provider import BedrockAIProvider, get_ai_provider

    get_settings.cache_clear()
    settings = get_settings()
    provider = get_ai_provider(settings)
    assert isinstance(provider, BedrockAIProvider)

    captured_models = []

    class FakeBedrockClient:
        def converse(self, **kwargs):
            captured_models.append(kwargs["modelId"])
            return {
                "output": {
                    "message": {
                        "content": [
                            {
                                "text": json.dumps(
                                    {
                                        "title": "Kanda Poha",
                                        "cook_name": "Aai",
                                        "language": "Marathi",
                                        "cuisine": "Maharashtrian",
                                        "ingredients": [
                                            {
                                                "name": "Thick Poha",
                                                "quantity": None,
                                                "unit": None,
                                                "confidence": "high",
                                                "source": "audio",
                                                "status": "explicitly_mentioned",
                                            }
                                        ],
                                        "steps": [
                                            {
                                                "step_number": 1,
                                                "instruction": "Rinse poha gently.",
                                                "confidence": "high",
                                            }
                                        ],
                                        "family_tips": ["Do not oversoak thin poha."],
                                        "uncertainties": [],
                                        "warnings": [],
                                        "transcript": "Poha dhuvun ghya.",
                                    }
                                )
                            }
                        ]
                    }
                }
            }

    provider._client = FakeBedrockClient()
    result = provider.generate_structured_recipe(
        recipe_title="Kanda Poha",
        cook_name="Aai",
        language="Marathi",
        cuisine="Maharashtrian",
        description=None,
        transcript="Poha dhuvun ghya.",
        visual_cues=[],
        warnings=[],
    )
    assert captured_models == ["amazon.nova-pro-v1:0"]
    assert result.title == "Kanda Poha"
    assert result.ingredients[0].status == "not_specified"
    assert result.confidence_summary.source_mode == "live"
    get_settings.cache_clear()


def test_synchronize_speech_and_actions_and_gesture_honesty():
    from app.agents.tools import synchronize_speech_and_actions

    segments = [
        {
            "start_time": "10.0s",
            "end_time": "14.0s",
            "start_seconds": 10.0,
            "end_seconds": 14.0,
            "text": "Ab thoda sa ghee daalo.",
            "confidence": 0.95,
        },
        {
            "start_time": "40.0s",
            "end_time": "45.0s",
            "start_seconds": 40.0,
            "end_seconds": 45.0,
            "text": "Elaichi chhidak do.",
            "confidence": 0.91,
        },
    ]
    visual_cues = [
        {
            "timestamp": "00:12",
            "timestamp_seconds": 12.0,
            "stage": "Ghee Pouring",
            "cooking_stage_code": "heating",
            "gesture_type": "pouring",
            "observation": "Observed: cook pours ghee from a small spoon into the pan.",
            "ai_interpretation": "Matches spoken 'thoda sa ghee'.",
            "visibility": "clearly_visible",
            "frame_url": "/api/recipes/abc/frames/frame_001.jpg",
            "confidence": "high",
        }
    ]
    sync = synchronize_speech_and_actions(
        segments_json=json.dumps(segments),
        visual_cues_json=json.dumps(visual_cues),
    )
    events = sync["synchronized_events"]
    assert len(events) == 2
    assert events[0]["spoken_instruction"] == "Ab thoda sa ghee daalo."
    assert events[0]["gesture_type"] == "pouring"
    assert events[0]["visibility"] == "clearly_visible"
    # Second segment at 42.5s has no nearby frame -> must be labeled not_visible with explanation
    assert events[1]["visibility"] == "not_visible"
    assert events[1]["gesture_type"] == "uncertain_or_not_visible"
    assert "uncertainty_explanation" in events[1] and events[1]["uncertainty_explanation"]

    # Validate rule: invisible gesture cannot retain high visual confidence
    validated = validate_recipe(
        recipe_json=json.dumps(
            {
                "title": "Gesture Honesty Check",
                "language": "Hindi",
                "ingredients": [],
                "steps": [
                    {
                        "step_number": 1,
                        "instruction": "Add cardamom pinch.",
                        "visibility": "uncertain",
                        "confidence": "high",
                    }
                ],
                "transcript": "Elaichi daalo.",
            }
        )
    )
    assert validated["steps"][0]["confidence"] == "medium"
    assert validated["steps"][0]["uncertainty_explanation"]


def test_bedrock_invalid_json_retries_and_rejects_bad_output(isolated_app_env, monkeypatch):
    _client, _demo_settings, _tmp = isolated_app_env
    monkeypatch.setenv("APP_MODE", "live")
    from app.config import get_settings
    from app.services.ai_provider import AIProviderError, BedrockAIProvider

    get_settings.cache_clear()
    provider = BedrockAIProvider(get_settings())
    calls = {"count": 0}

    class BrokenBedrockClient:
        def converse(self, **_kwargs):
            calls["count"] += 1
            return {"output": {"message": {"content": [{"text": "not valid json at all"}]}}}

    provider._client = BrokenBedrockClient()
    with pytest.raises(AIProviderError, match="invalid structured JSON after retries"):
        provider.generate_structured_recipe(
            recipe_title="Bad JSON Test",
            cook_name="Dadi",
            language="Hindi",
            cuisine=None,
            description=None,
            transcript="Test transcript.",
            visual_cues=[],
            warnings=[],
        )
    assert calls["count"] == 2
    get_settings.cache_clear()


def test_frame_to_nearest_segment_uses_actual_timestamps_not_list_index():
    from app.agents.tools import extract_cooking_steps, synchronize_speech_and_actions
    from app.utils.sync_utils import match_timestamp_to_nearest_segment

    segments = [
        {
            "start_time": "0.0s",
            "end_time": "10.5s",
            "start_seconds": 0.0,
            "end_seconds": 10.5,
            "text": "Carrots grated.",
        },
        {
            "start_time": "10.6s",
            "end_time": "12.0s",
            "start_seconds": 10.6,
            "end_seconds": 12.0,
            "text": "Add ghee.",
        },
        {
            "start_time": "40.0s",
            "end_time": "46.0s",
            "start_seconds": 40.0,
            "end_seconds": 46.0,
            "text": "Add cardamom pinch.",
        },
    ]

    # 9.8s falls strictly inside segment 0 ([0.0, 10.5]) even though segment 1 midpoint (11.3s) is closer
    idx, seg, delta = match_timestamp_to_nearest_segment(9.8, segments)
    assert idx == 0
    assert seg["text"] == "Carrots grated."
    assert delta == 0.0

    # Missing timestamp must never guess by list position
    assert match_timestamp_to_nearest_segment(None, segments) == (None, None, None)

    # 2 nearby cues + 1 far segment -> far segment MUST NOT fall back to cues[1]
    cues = [
        {
            "timestamp": "00:11",
            "timestamp_seconds": 11.1,
            "stage": "Ghee Heating",
            "cooking_stage_code": "heating",
            "gesture_type": "spoon_measurement",
            "observation": "Observed: ghee poured from spoon.",
            "visibility": "clearly_visible",
            "frame_url": "/api/recipes/x/frames/frame_001.jpg",
            "confidence": "high",
        },
        {
            "timestamp": "00:04",
            "timestamp_seconds": 4.2,
            "stage": "Raw Ingredients",
            "cooking_stage_code": "raw_ingredients",
            "gesture_type": "handful_gesture",
            "observation": "Observed: grated carrots in bowl.",
            "visibility": "clearly_visible",
            "frame_url": "/api/recipes/x/frames/frame_002.jpg",
            "confidence": "high",
        },
    ]
    sync = synchronize_speech_and_actions(
        segments_json=json.dumps(segments),
        visual_cues_json=json.dumps(cues),
    )
    events = sync["synchronized_events"]
    assert events[0]["frame_url"] == "/api/recipes/x/frames/frame_002.jpg"
    assert events[0]["timestamp"] == "00:04"
    assert events[1]["frame_url"] == "/api/recipes/x/frames/frame_001.jpg"
    assert events[1]["timestamp"] == "00:11"
    # Far segment at 40-46s must remain unlinked (not_visible), NEVER falling back to cues[1]
    assert events[2]["frame_url"] is None
    assert events[2]["visibility"] == "not_visible"

    # Every extracted frame (even unsorted) must match its nearest segment by actual timestamp
    f_matches = sync["frame_to_segment_matches"]
    assert len(f_matches) == 2
    assert f_matches[0]["frame_url"] == "/api/recipes/x/frames/frame_001.jpg"
    assert f_matches[0]["matched_segment_index"] == 1
    assert f_matches[0]["matched_segment_text"] == "Add ghee."
    assert f_matches[0]["timestamp_delta_seconds"] == 0.0
    assert f_matches[1]["frame_url"] == "/api/recipes/x/frames/frame_002.jpg"
    assert f_matches[1]["matched_segment_index"] == 0
    assert f_matches[1]["matched_segment_text"] == "Carrots grated."

    # Missing segment timestamps in extract_cooking_steps must skip frame pairing (never index fallback)
    untimed_steps = extract_cooking_steps(
        transcript="Grate carrots. Add ghee.",
        visual_cues_json=json.dumps(cues),
        segments_json="[]",
    )["steps"]
    assert untimed_steps[0]["frame_url"] is None
    assert untimed_steps[0]["visibility"] == "not_visible"


def test_bedrock_vision_locks_timestamps_retries_json_and_enforces_quality(isolated_app_env, monkeypatch):
    _client, _demo_settings, tmp_path = isolated_app_env
    monkeypatch.setenv("APP_MODE", "live")
    from PIL import Image

    from app.config import get_settings
    from app.services.ai_provider import BedrockAIProvider, FrameObservationInput

    get_settings.cache_clear()
    provider = BedrockAIProvider(get_settings())
    frame_img = tmp_path / "dark_frame.jpg"
    Image.new("RGB", (64, 64), color=(5, 5, 5)).save(frame_img, format="JPEG")

    calls = {"count": 0}
    captured_text = []

    class FakeVisionClient:
        def converse(self, **kwargs):
            calls["count"] += 1
            for block in kwargs["messages"][0]["content"]:
                if "text" in block:
                    captured_text.append(block["text"])
            if calls["count"] == 1:
                return {"output": {"message": {"content": [{"text": "not json"}]}}}
            return {
                "output": {
                    "message": {
                        "content": [
                            {
                                "text": json.dumps(
                                    {
                                        "visual_cues": [
                                            {
                                                "timestamp": "99:99",
                                                "timestamp_seconds": 999.0,
                                                "stage": "Ghee Heating",
                                                "cooking_stage_code": "heating",
                                                "gesture_type": "spoon_measurement",
                                                "observation": "Claimed spoon pour",
                                                "approximate_quantity_cue": "15g ghee",
                                                "visibility": "clearly_visible",
                                                "confidence": "high",
                                            }
                                        ]
                                    }
                                )
                            }
                        ]
                    }
                }
            }

    provider._client = FakeVisionClient()
    cues = provider.analyze_visual_frames(
        frame_paths=[
            FrameObservationInput(
                timestamp_label="00:12",
                timestamp_seconds=12.4,
                path=frame_img,
                frame_url="/api/recipes/r1/frames/frame_001.jpg",
                spoken_context="Ab thoda sa ghee daalo.",
                brightness_score=5.0,
                blur_score=3.2,
                quality_warning="poor lighting detected (brightness 5.0/255)",
            )
        ],
        recipe_title="Grandma's Gajar Ka Halwa",
        language="Hindi",
    )
    assert calls["count"] == 2
    assert any("poor lighting detected" in txt for txt in captured_text)
    assert any("pinching_gesture" in txt and "raw grated carrots" in txt for txt in captured_text)
    assert len(cues) == 1
    # Actual timestamp & URL locked (never overridden by model's 99:99 / 999.0)
    assert cues[0].timestamp == "00:12"
    assert cues[0].timestamp_seconds == 12.4
    assert cues[0].frame_url == "/api/recipes/r1/frames/frame_001.jpg"
    # OpenCV quality warning downgraded visibility, confidence, stage, gesture, and stripped unsupported quantity
    assert cues[0].visibility == "uncertain"
    assert cues[0].confidence == "low"
    assert cues[0].cooking_stage_code == "uncertain"
    assert cues[0].gesture_type == "uncertain_or_not_visible"
    assert cues[0].approximate_quantity_cue is None
    assert "OpenCV quality check flagged" in (cues[0].uncertainty_explanation or "")
    get_settings.cache_clear()


def test_storage_upload_file_handles_same_local_path_without_error(isolated_app_env, monkeypatch):
    _client, settings, tmp_path = isolated_app_env
    from app.services.s3_service import StorageService

    monkeypatch.setenv("APP_MODE", "live")
    from app.config import get_settings

    get_settings.cache_clear()
    live_settings = get_settings()
    storage = StorageService(live_settings)
    uploaded_keys = []

    class FakeS3:
        def upload_file(self, Filename, Bucket, Key, ExtraArgs):
            uploaded_keys.append((Key, ExtraArgs))

    storage._s3_client = FakeS3()
    src = tmp_path / "frame.jpg"
    src.write_bytes(b"fakejpeg")
    saved = storage.save_local_file(src, "frames/job1/frame_001.jpg")
    # Calling upload_file on already-saved local path must NOT raise shutil.SameFileError
    storage.upload_file(saved, "frames/job1/frame_001.jpg", content_type="image/jpeg")
    assert len(uploaded_keys) == 1
    assert uploaded_keys[0][0] == "frames/job1/frame_001.jpg"
    assert uploaded_keys[0][1]["ServerSideEncryption"] == "AES256"
    get_settings.cache_clear()


def test_transcribe_live_omits_output_bucket_when_blank(isolated_app_env, monkeypatch):
    _client, _settings, _tmp = isolated_app_env
    monkeypatch.setenv("APP_MODE", "live")
    monkeypatch.setenv("TRANSCRIBE_OUTPUT_BUCKET", "")
    from app.config import get_settings
    from app.services.transcription_service import TranscriptionService

    get_settings.cache_clear()
    svc = TranscriptionService(get_settings())
    captured = {}

    class FakeTranscribe:
        def start_transcription_job(self, **kwargs):
            captured["start"] = kwargs

        def get_transcription_job(self, **_kwargs):
            return {
                "TranscriptionJob": {
                    "TranscriptionJobStatus": "COMPLETED",
                    "Transcript": {"TranscriptFileUri": "https://example.invalid/t.json"},
                }
            }

    svc._transcribe = FakeTranscribe()
    monkeypatch.setattr(
        svc,
        "_fetch_transcribe_output_json",
        lambda **_kw: {"results": {"transcripts": [{"transcript": "Thoda ghee daalo."}], "items": []}},
    )
    res = svc._live_amazon_transcribe(
        job_id="job-xyz",
        s3_key="uploads/job-xyz/audio.wav",
        media_format="wav",
        language="Hindi",
    )
    assert "OutputBucketName" not in captured["start"]
    assert captured["start"]["LanguageCode"] == "hi-IN"
    assert res.transcript == "Thoda ghee daalo."
    get_settings.cache_clear()
