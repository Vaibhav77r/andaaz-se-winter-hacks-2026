"""CPU-only speech transcription and visual retrieval. No network access during inference."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from app.agents.vision_labels import LABELS
from app.schemas.processing_schema import TranscriptSegment
from app.schemas.recipe_schema import VisualCueSchema
from app.utils.cooking_cues import timed_cue
from model_setup import FILES, ROOT, valid


@lru_cache(maxsize=1)
def weights_ready():
    return all(valid(ROOT / k, info[1]) for k, info in FILES.items())


def example_data(path: Path, fixtures: str):
    # Only allow the supplied recording to use the storyboard annotations.
    notes = json.loads((Path(fixtures) / "storyboard.json").read_text(encoding="utf-8"))
    if path.stat().st_size == notes["bytes"]:
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == notes["sha256"]:
                return notes["scenes"]
    return None


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(ROOT / "whisper"),
        device="cpu",
        compute_type="int8",
        cpu_threads=3,
        local_files_only=True,
    )


def transcribe(path, language):
    code = {"English": "en", "Hindi": "hi", "Marathi": "mr"}[language]
    items, _ = speech_model().transcribe(
        str(path),
        language=code,
        word_timestamps=True,
        condition_on_previous_text=False,
        beam_size=5,
        no_speech_threshold=0.55,
    )
    return [
        TranscriptSegment(
            start_seconds=round(i.start, 2),
            end_seconds=round(i.end, 2),
            start_time=f"{i.start:.2f}s",
            end_time=f"{i.end:.2f}s",
            text=i.text.strip(),
            cue_seconds=timed_cue((w.word, w.start, w.end) for w in (i.words or [])),
        )
        for i in items
        if i.text.strip() and i.end > i.start
    ]


@lru_cache(maxsize=1)
def vision_model():
    import onnxruntime as ort

    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 3
    model = ort.InferenceSession(
        str(ROOT / "vision.onnx"), sess_options=opt, providers=["CPUExecutionProvider"]
    )
    prompts = np.load(Path(__file__).with_name("prompts.npy"), allow_pickle=False)
    return model, prompts


def visual_scores(frames):
    # CLIP preprocessing matches the model's published 224 px center crop.
    model, prompts = vision_model()
    scores = []
    for offset in range(0, len(frames), 6):
        batch = []
        for frame in frames[offset : offset + 6]:
            with Image.open(frame.path) as image:
                crop = ImageOps.fit(
                    image.convert("RGB"), (224, 224), method=Image.Resampling.BICUBIC
                )
                data = (
                    np.asarray(crop) / 255 - [0.48145466, 0.4578275, 0.40821073]
                ) / [0.26862954, 0.26130258, 0.27577711]
                batch.append(data.transpose(2, 0, 1))
        vectors = model.run(
            None, {"pixel_values": np.asarray(batch, dtype=np.float32)}
        )[0]
        scores.extend(
            (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)) @ prompts.T
        )
    return scores


def local_cues(frames, annotations=None):
    scores = visual_scores(frames) if weights_ready() and frames else []
    result = []
    for index, f in enumerate(frames):
        label = 10
        source = "No confident match. Check the recording."
        if annotations is not None:
            label = next(
                (
                    s["label"]
                    for s in annotations
                    if s["start"] <= f.timestamp_seconds < s["end"]
                ),
                10,
            )
            source = "Storyboard annotation for this example."
        elif len(scores):
            ranked = np.argsort(-scores[index])
            top, second = ranked[:2]
            value = float(scores[index][top])
            margin = value - float(scores[index][second])
            if value >= 0.242 and margin >= 0.006:
                label = int(top)
                source = f"CLIP image match (cosine {value:.3f}). Check the frame before accepting."
        stage, code, gesture, _, action = LABELS[label]
        uncertain = bool(f.quality_warning) or code == "uncertain"
        result.append(
            VisualCueSchema(
                timestamp=f.timestamp_label,
                timestamp_seconds=f.timestamp_seconds,
                frame_url=f.frame_url,
                stage="Check frame" if uncertain else stage,
                cooking_stage_code="uncertain" if uncertain else code,
                gesture_type="uncertain_or_not_visible" if uncertain else gesture,
                observation="Review this frame manually." if uncertain else action,
                ai_interpretation=source,
                visibility="uncertain" if uncertain else "partially_visible",
                confidence="low" if uncertain else "medium",
                uncertainty_explanation=(f.quality_warning or source)
                if uncertain
                else None,
            )
        )
    return result
