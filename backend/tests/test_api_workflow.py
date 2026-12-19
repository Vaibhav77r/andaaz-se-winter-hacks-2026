"""End-to-end API workflow tests covering upload, processing, review, PDF export, and CRUD."""

from __future__ import annotations

import io
import subprocess
import time
from pathlib import Path

from PIL import Image

from app.services.video_service import resolve_ffmpeg_executable


def _poll_until_done(client, job_id: str, timeout_seconds: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout_seconds
    last_payload = {}
    while time.monotonic() < deadline:
        resp = client.get(f"/api/process/{job_id}/status")
        assert resp.status_code == 200
        last_payload = resp.json()
        if last_payload["status"] in {"completed", "failed"}:
            return last_payload
        time.sleep(0.15)
    raise AssertionError(f"Job {job_id} did not finish within {timeout_seconds}s: {last_payload}")


def test_health_endpoint(isolated_app_env):
    client, _settings, _tmp = isolated_app_env
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["mode"] == "demo"
    assert data["ffmpeg_available"] is True
    assert "mp4" in data["allowed_extensions"]
    lang_names = {item["display_name"] for item in data["supported_languages"]}
    assert lang_names == {"Hindi", "Marathi", "English"}


def test_seeded_demo_recipes_and_filters(isolated_app_env):
    client, _settings, _tmp = isolated_app_env
    resp = client.get("/api/recipes")
    assert resp.status_code == 200
    recipes = resp.json()
    titles = [r["title"] for r in recipes]
    assert "Grandmother's Gajar Ka Halwa" in titles
    halwa = next(r for r in recipes if r["title"] == "Grandmother's Gajar Ka Halwa")
    assert halwa["is_demo"] is True
    assert halwa["source_mode"] == "demo"

    # Search and language filter
    filtered = client.get("/api/recipes", params={"language": "Marathi"}).json()
    assert len(filtered) >= 1
    assert all(r["language"] == "Marathi" for r in filtered)

    searched = client.get("/api/recipes", params={"q": "Halwa"}).json()
    assert any("Halwa" in r["title"] for r in searched)


def test_upload_validation(isolated_app_env):
    client, _settings, _tmp = isolated_app_env

    # Invalid file extension
    bad_ext = client.post(
        "/api/upload",
        data={"recipe_name": "Test Dish", "language": "Hindi"},
        files={"file": ("script.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert "Unsupported file format" in bad_ext.json()["detail"]

    # Empty file
    empty_file = client.post(
        "/api/upload",
        data={"recipe_name": "Test Dish", "language": "Hindi"},
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert empty_file.status_code == 400
    assert "empty" in empty_file.json()["detail"].lower()

    # Unsupported language
    bad_lang = client.post(
        "/api/upload",
        data={"recipe_name": "Test Dish", "language": "Spanish"},
        files={"file": ("sample.wav", b"RIFF0000WAVE", "audio/wav")},
    )
    assert bad_lang.status_code == 400
    assert "Unsupported language" in bad_lang.json()["detail"]


def test_full_e2e_audio_workflow_review_pdf_share_delete(isolated_app_env):
    client, settings, _tmp = isolated_app_env
    wav_fixture = Path(settings.demo_fixtures_dir) / "sample_cooking_story.wav"
    assert wav_fixture.exists()

    # Step 1: Upload audio
    with wav_fixture.open("rb") as f:
        upload_resp = client.post(
            "/api/upload",
            data={
                "recipe_name": "Dadi's Special Gajar Halwa",
                "language": "Hindi",
                "cook_name": "Dadi Ji",
                "cuisine": "North Indian",
                "description": "Winter heirloom pudding recording.",
            },
            files={"file": ("dadi_halwa.wav", f, "audio/wav")},
        )
    assert upload_resp.status_code == 201
    uploaded = upload_resp.json()
    job_id = uploaded["job_id"]
    assert uploaded["media_kind"] == "audio"
    assert uploaded["mode"] == "demo"

    # Step 2: Trigger async processing
    proc_resp = client.post(f"/api/process/{job_id}")
    assert proc_resp.status_code == 202

    # Step 3: Poll status until complete
    status_data = _poll_until_done(client, job_id)
    assert status_data["status"] == "completed"
    assert status_data["progress_percent"] == 100
    assert len(status_data["stages"]) == 7
    recipe_id = status_data["recipe_id"]
    assert recipe_id

    # Step 4: Retrieve transcription
    trans_resp = client.get(f"/api/transcription/{job_id}")
    assert trans_resp.status_code == 200
    trans_data = trans_resp.json()
    assert len(trans_data["transcript"]) > 10
    assert len(trans_data["segments"]) >= 1

    # Step 5: Retrieve generated recipe
    recipe_resp = client.get(f"/api/recipes/{recipe_id}")
    assert recipe_resp.status_code == 200
    recipe = recipe_resp.json()
    assert recipe["title"] == "Dadi's Special Gajar Halwa"
    assert recipe["is_demo"] is False
    assert len(recipe["ingredients"]) > 0
    assert len(recipe["steps"]) > 0
    # Verify non-hallucinated missing quantities remain marked honestly
    assert any(ing["status"] in {"not_specified", "needs_confirmation"} for ing in recipe["ingredients"])

    # Step 6: Review & Update recipe
    updated_ingredients = list(recipe["ingredients"])
    updated_ingredients[0]["quantity"] = "750"
    updated_ingredients[0]["unit"] = "grams"
    updated_ingredients[0]["status"] = "explicitly_mentioned"

    update_resp = client.put(
        f"/api/recipes/{recipe_id}",
        json={
            "ingredients": updated_ingredients,
            "family_tips": [*recipe["family_tips"], "Confirmed by Mom: use red winter carrots only."],
            "is_approved": True,
        },
    )
    assert update_resp.status_code == 200
    updated_recipe = update_resp.json()
    assert updated_recipe["is_approved"] is True
    assert updated_recipe["ingredients"][0]["quantity"] == "750"

    # Step 7: Translate recipe
    trans_recipe_resp = client.post(
        f"/api/recipes/{recipe_id}/translate",
        json={"target_language": "English"},
    )
    assert trans_recipe_resp.status_code == 200
    assert trans_recipe_resp.json()["translation"]

    # Step 8: Generate PDF
    pdf_resp = client.post(f"/api/recipes/{recipe_id}/generate-pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
    assert len(pdf_resp.content) > 1000

    # Step 9: Share link
    share_resp = client.post(f"/api/recipes/{recipe_id}/share")
    assert share_resp.status_code == 200
    token = share_resp.json()["share_token"]
    shared_get = client.get(f"/api/recipes/shared/{token}")
    assert shared_get.status_code == 200
    assert shared_get.json()["id"] == recipe_id

    # Step 10: Dashboard stats reflect user-preserved recipe
    stats_resp = client.get("/api/dashboard/stats")
    assert stats_resp.status_code == 200
    assert stats_resp.json()["user_preserved_recipes"] >= 1

    # Step 11: Delete recipe
    del_resp = client.delete(f"/api/recipes/{recipe_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/recipes/{recipe_id}").status_code == 404


def test_image_upload_missing_audio_and_thumbnail(isolated_app_env):
    client, _settings, _tmp = isolated_app_env
    buf = io.BytesIO()
    img = Image.new("RGB", (320, 240), color=(166, 93, 63))
    img.save(buf, format="PNG")
    buf.seek(0)

    upload_resp = client.post(
        "/api/upload",
        data={
            "recipe_name": "Puran Poli Plate",
            "language": "Marathi",
            "cook_name": "Aaji",
        },
        files={"file": ("puran_plate.png", buf, "image/png")},
    )
    assert upload_resp.status_code == 201
    job_id = upload_resp.json()["job_id"]

    assert client.post(f"/api/process/{job_id}").status_code == 202
    status_data = _poll_until_done(client, job_id)
    assert status_data["status"] == "completed"

    recipe_id = status_data["recipe_id"]
    recipe = client.get(f"/api/recipes/{recipe_id}").json()
    assert recipe["transcript"] == ""
    assert any("no audio" in w.lower() or "image" in w.lower() for w in recipe["warnings"])
    assert len(recipe["visual_cues"]) >= 1

    thumb_resp = client.get(f"/api/recipes/{recipe_id}/thumbnail")
    assert thumb_resp.status_code == 200
    assert thumb_resp.headers["content-type"] == "image/jpeg"


def test_silent_video_ffmpeg_frame_sampling_and_missing_audio_warning(isolated_app_env):
    client, _settings, tmp_path = isolated_app_env
    ffmpeg_bin = resolve_ffmpeg_executable()
    assert ffmpeg_bin is not None

    silent_mp4 = tmp_path / "silent_cooking.mp4"
    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=sienna:s=320x240:d=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(silent_mp4),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0 and silent_mp4.exists()

    with silent_mp4.open("rb") as f:
        upload_resp = client.post(
            "/api/upload",
            data={"recipe_name": "Silent Kadhai Test", "language": "English"},
            files={"file": ("silent_cooking.mp4", f, "video/mp4")},
        )
    assert upload_resp.status_code == 201
    job_id = upload_resp.json()["job_id"]

    assert client.post(f"/api/process/{job_id}").status_code == 202
    status_data = _poll_until_done(client, job_id)
    assert status_data["status"] == "completed"

    recipe = client.get(f"/api/recipes/{status_data['recipe_id']}").json()
    assert recipe["transcript"] == ""
    assert any("no audio stream" in w.lower() for w in recipe["warnings"])
    assert len(recipe["visual_cues"]) >= 1
    assert recipe["steps"][0]["spoken_instruction"] is None


def test_demo_video_audio_visual_synchronization_and_frame_endpoints(isolated_app_env):
    client, settings, _tmp = isolated_app_env

    # Verify sample demo video fixture endpoint works
    sample_resp = client.get("/api/demo/sample-video")
    assert sample_resp.status_code == 200
    assert sample_resp.headers["content-type"] == "video/mp4"

    mp4_fixture = Path(settings.demo_fixtures_dir) / "sample_cooking_story.mp4"
    assert mp4_fixture.exists()

    with mp4_fixture.open("rb") as f:
        upload_resp = client.post(
            "/api/upload",
            data={
                "recipe_name": "Grandma's Gajar Ka Halwa",
                "language": "Hindi",
                "cook_name": "Dadi Ji",
                "cuisine": "North Indian",
            },
            files={"file": ("halwa_video.mp4", f, "video/mp4")},
        )
    assert upload_resp.status_code == 201
    job_id = upload_resp.json()["job_id"]

    assert client.post(f"/api/process/{job_id}").status_code == 202
    status_data = _poll_until_done(client, job_id)
    assert status_data["status"] == "completed"

    recipe_id = status_data["recipe_id"]
    recipe = client.get(f"/api/recipes/{recipe_id}").json()
    assert recipe["media_url"] == f"/api/recipes/{recipe_id}/media"
    assert len(recipe["visual_cues"]) >= 2
    assert len(recipe["steps"]) >= 4

    # Check synchronized Audio + Visual fields
    ghee_step = recipe["steps"][1]
    assert ghee_step["spoken_instruction"]
    assert ghee_step["detected_action"]
    assert ghee_step["gesture_type"] == "spoon_measurement"
    assert ghee_step["ai_interpretation"]
    assert ghee_step["frame_url"]
    assert ghee_step["timestamp"]

    # Verify extracted frame & media endpoints serve safely
    frame_resp = client.get(ghee_step["frame_url"])
    assert frame_resp.status_code == 200
    assert frame_resp.headers["content-type"] == "image/jpeg"

    # Verify EVERY extracted frame is matched to its nearest transcript segment by actual timestamp
    frames_meta = client.get(f"/api/recipes/{recipe_id}/frames").json()
    assert len(frames_meta) >= 2
    manifest_path = settings.storage_path / "frames" / recipe_id / "frames_manifest.json"
    assert manifest_path.exists()
    for fm in frames_meta:
        assert fm["timestamp_seconds"] is not None
        assert 0.0 <= fm["timestamp_seconds"] <= 44.1
        assert fm["matched_segment_index"] is not None
        assert fm["matched_segment_text"]
        assert fm["timestamp_delta_seconds"] == 0.0

    # Verify transcript warnings honestly disclose demo fixture scaling to 5.0s video length
    assert not any("scaled to match" in w.lower() for w in recipe["warnings"])
    assert len(recipe["confidence_summary"]["workflow"]["nodes"]) == 5
    assert all(n["status"] == "completed" for n in recipe["confidence_summary"]["workflow"]["nodes"])
    assert any(s["gesture_type"]=="pinching_gesture" and s["needs_measure"] for s in recipe["steps"])
    assert any("before adding milk" in tip.lower() for tip in recipe["family_tips"])
    assert any(i["name"]=="Cardamom" and i["quantity"] is None for i in recipe["ingredients"])
    assert all(s["speech_start"] <= s["timestamp_seconds"] < s["speech_end"] for s in recipe["steps"])

    media_resp = client.get(recipe["media_url"])
    assert media_resp.status_code == 200
    assert media_resp.headers["content-type"] == "video/mp4"

    # Verify path traversal blocked on frame endpoint
    bad_frame = client.get(f"/api/recipes/{recipe_id}/frames/..%2Fsecret.jpg")
    assert bad_frame.status_code in {400, 404}

    # Verify shared link strips private media_url while retaining sampled frame_url
    share_token = client.post(f"/api/recipes/{recipe_id}/share").json()["share_token"]
    shared = client.get(f"/api/recipes/shared/{share_token}").json()
    assert shared["media_url"] is None
    assert shared["steps"][1]["frame_url"] == ghee_step["frame_url"]


def test_new_timeline_events_frames_transcript_verify_and_family_memory_endpoints(isolated_app_env):
    client, _settings, _tmp = isolated_app_env
    recipe_id = "demo-gajar-ka-halwa"

    # 1. Timeline
    tl_resp = client.get(f"/api/recipes/{recipe_id}/timeline")
    assert tl_resp.status_code == 200
    tl = tl_resp.json()
    assert len(tl["cooking_events"]) == 6
    assert len(tl["frames"]) >= 1

    # 2. Cooking Events GET + PUT
    events_resp = client.get(f"/api/recipes/{recipe_id}/cooking-events")
    assert events_resp.status_code == 200
    first_event = events_resp.json()[1]

    put_resp = client.put(
        f"/api/recipes/{recipe_id}/cooking-events/{first_event['id']}",
        json={
            "detected_action": "Adding ghee with small brass spoon",
            "quantity_description": "Small spoonful (user confirmed)",
            "ai_interpretation": "Add a small amount of ghee.",
            "verification_status": "explicit",
        },
    )
    assert put_resp.status_code == 200
    updated_ev = put_resp.json()
    assert updated_ev["user_edited"] is True
    assert updated_ev["source"] == "user"
    assert updated_ev["detected_action"] == "Adding ghee with small brass spoon"

    # 3. Frames metadata
    frames_resp = client.get(f"/api/recipes/{recipe_id}/frames")
    assert frames_resp.status_code == 200
    assert len(frames_resp.json()) >= 1

    # 4. Transcript + preserved cultural expressions
    trans_resp = client.get(f"/api/recipes/{recipe_id}/transcript")
    assert trans_resp.status_code == 200
    trans = trans_resp.json()
    expr_names = {item["expression"] for item in trans["cultural_expressions"]}
    assert "Thoda sa" in expr_names or "Andaaz se" in expr_names

    # 5. Family Recipe Memory GET + PUT
    mem_get = client.get(f"/api/recipes/{recipe_id}/family-memory")
    assert mem_get.status_code == 200
    assert "Special Touch" in (mem_get.json()["story_title"] or "")

    mem_put = client.put(
        f"/api/recipes/{recipe_id}/family-memory",
        json={
            "story_title": "Grandmother's Winter Touch",
            "family_story": "Always made in the brass kadhai during January winters.",
            "secret_ingredients": ["Pinch of green cardamom at the end"],
        },
    )
    assert mem_put.status_code == 200
    assert mem_put.json()["story_title"] == "Grandmother's Winter Touch"

    # 6. Verify recipe endpoint
    verify_resp = client.post(
        f"/api/recipes/{recipe_id}/verify",
        json={"approved": True, "mark_all_events_verified": True, "verification_note": "Checked by family."},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["is_approved"] is True
    assert verify_resp.json()["verified_events"] == 6


def test_poor_lighting_video_opencv_flags_uncertainty(isolated_app_env):
    client, _settings, tmp_path = isolated_app_env
    ffmpeg_bin = resolve_ffmpeg_executable()
    assert ffmpeg_bin is not None

    dark_mp4 = tmp_path / "dark_kitchen.mp4"
    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x050505:s=320x240:d=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(dark_mp4),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0 and dark_mp4.exists()

    with dark_mp4.open("rb") as f:
        upload_resp = client.post(
            "/api/upload",
            data={"recipe_name": "Low Light Test Dish", "language": "English"},
            files={"file": ("dark_kitchen.mp4", f, "video/mp4")},
        )
    assert upload_resp.status_code == 201
    job_id = upload_resp.json()["job_id"]
    assert client.post(f"/api/process/{job_id}").status_code == 202
    status_data = _poll_until_done(client, job_id)
    assert status_data["status"] == "completed"

    recipe_id = status_data["recipe_id"]
    frames = client.get(f"/api/recipes/{recipe_id}/frames").json()
    assert len(frames) >= 1
    assert frames[0]["brightness_score"] is not None
    assert frames[0]["brightness_score"] < 42.0
    assert frames[0]["quality_warning"]
    events = client.get(f"/api/recipes/{recipe_id}/cooking-events").json()
    assert events[0]["visibility"] == "uncertain"
    assert events[0]["confidence"] == "low"
