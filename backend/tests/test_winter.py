"""Video-specific regressions and a cloud contract test with no network calls."""

import io
import json
from pathlib import Path
from app.agents.local_media import example_data
from app.agents.winter import bounded_segments, ingredients
from app.schemas.processing_schema import TranscriptSegment
from app.services.transcription_service import parse_amazon_transcribe_payload


def test_no_guess_for_thoda_sa_or_nearby_measurement():
    pantry = {
        i.name: i
        for i in ingredients("Thoda sa ghee, half a liter of milk, sugar to taste.")
    }
    assert pantry["Ghee"].quantity is pantry["Sugar"].quantity is None
    assert pantry["Milk"].quantity == "½"
    assert ingredients("थोड़ा घी")[0].quantity is None
    assert ingredients("थोडं तूप")[0].quantity is None
    assert not ingredients("place a bowl on a table")


def test_no_rescaling_or_linking_expired_speech():
    items = [
        TranscriptSegment(start_seconds=12, end_seconds=15, text="later"),
        TranscriptSegment(start_seconds=3, end_seconds=5, text="earlier"),
    ]
    clean = bounded_segments(items, 4.5)
    assert [(s.start_seconds, s.end_seconds, s.text) for s in clean] == [
        (3, 4.5, "earlier")
    ]


def test_caption_fallback_checks_media_bytes(isolated_app_env, tmp_path):
    _, settings, _ = isolated_app_env
    source = Path(settings.demo_fixtures_dir) / "sample_cooking_story.mp4"
    changed = tmp_path / source.name
    changed.write_bytes(source.read_bytes()[:-1] + b"X")
    assert example_data(source, settings.demo_fixtures_dir)
    assert example_data(changed, settings.demo_fixtures_dir) is None


def test_unpunctuated_transcribe_preserves_pauses():
    def word(txt, t):
        return {
            "type": "pronunciation",
            "start_time": str(t),
            "end_time": str(t + 0.4),
            "alternatives": [{"content": txt, "confidence": "0.98"}],
        }

    _, s = parse_amazon_transcribe_payload(
        {"results": {"items": [word("थोड़ा", 0), word("घी", 0.45), word("दूध", 5)]}}
    )
    assert [i.text for i in s] == ["थोड़ा घी", "दूध"]
    assert s[1].start_seconds == 5


def test_cloud_video_contract_without_real_credentials(isolated_app_env, monkeypatch):
    from app.agents import local_media
    import boto3
    from app.config import get_settings

    client, settings, _ = isolated_app_env
    uploads = []
    calls = []

    class FakeAWS:
        def upload_file(self, **kw):
            assert Path(kw["Filename"]).is_file()
            assert kw["ExtraArgs"]["ServerSideEncryption"] == "AES256"
            uploads.append(kw["Key"])

        def start_transcription_job(self, **kw):
            assert kw["Media"]["MediaFileUri"] == "s3://private-test/" + uploads[1]
            assert kw["MediaFormat"] == "wav" and kw["LanguageCode"] == "en-IN"
            calls.append(kw)

        def get_transcription_job(self, **kw):
            assert kw["TranscriptionJobName"] == calls[0]["TranscriptionJobName"]
            return {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}}

        def get_object(self, **kw):
            assert kw == {"Bucket": "private-test", "Key": calls[0]["OutputKey"]}
            data = {
                "results": {
                    "transcripts": [{"transcript": "Add salt"}],
                    "items": [
                        {
                            "type": "pronunciation",
                            "start_time": "30",
                            "end_time": "34",
                            "alternatives": [
                                {"content": "Add salt", "confidence": "0.9"}
                            ],
                        }
                    ],
                }
            }
            return {"Body": io.BytesIO(json.dumps(data).encode())}

    monkeypatch.setattr(boto3, "client", lambda *a, **kw: FakeAWS())
    monkeypatch.setattr(local_media, "weights_ready", lambda: False)
    monkeypatch.setenv("APP_MODE", "live")
    monkeypatch.setenv("S3_BUCKET_NAME", "private-test")
    monkeypatch.setenv("TRANSCRIBE_OUTPUT_BUCKET", "")
    monkeypatch.setenv("USE_BEDROCK_VISION", "false")
    get_settings.cache_clear()
    data = Path(settings.demo_fixtures_dir, "sample_cooking_story.mp4").read_bytes()
    response = client.post(
        "/api/upload",
        data={"recipe_name": "Test", "language": "English"},
        files={"file": ("test.mp4", data, "video/mp4")},
    )
    job = response.json()["job_id"]
    client.post("/api/process/" + job)
    status = client.get("/api/process/" + job + "/status").json()
    assert status["status"] == "completed", status
    r = client.get("/api/recipes/" + job).json()
    assert r["transcript"] == "Add salt" and r["source_mode"] == "live"
    assert r["confidence_summary"]["workflow"]["storage"] == "Amazon S3"
    assert r["confidence_summary"]["audio_clarity"] == "Amazon Transcribe"
    assert r["steps"][0]["gesture_type"] == "uncertain_or_not_visible"
    assert any(key.startswith("frames/") for key in uploads)
    assert calls[0]["OutputBucketName"] == "private-test"
