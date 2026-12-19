"""Speech-to-text transcription service backed by Amazon Transcribe (live) and demo fixtures (demo)."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.schemas.processing_schema import TranscriptSegment
from app.utils.cooking_cues import timed_cue
from app.utils.language_utils import get_transcribe_language_code, normalize_language

logger = logging.getLogger(__name__)


class TranscriptionServiceError(RuntimeError):
    """Raised when Amazon Transcribe fails or times out in live mode."""


@dataclass
class TranscriptionResult:
    """Normalized transcription output with segments and quality warnings."""

    transcript: str
    segments: list[TranscriptSegment] = field(default_factory=list)
    transcription_job_name: str | None = None
    warnings: list[str] = field(default_factory=list)


def parse_amazon_transcribe_payload(
    payload: dict,
) -> tuple[str, list[TranscriptSegment]]:
    """
    Parse Amazon Transcribe JSON output into full transcript text and word/phrase segments.
    """
    results = payload.get("results", {})
    transcripts = results.get("transcripts", [])
    full_text = " ".join(
        t.get("transcript", "").strip() for t in transcripts if t.get("transcript")
    ).strip()

    items = results.get("items", [])
    segments: list[TranscriptSegment] = []
    current_words: list[str] = []
    seg_start: str | None = None
    seg_end: str | None = None
    seg_start_sec: float | None = None
    seg_end_sec: float | None = None
    confidences: list[float] = []
    timings: list[tuple[str, float, float]] = []

    for item in items:
        item_type = item.get("type")
        alts = item.get("alternatives", [])
        token = alts[0].get("content", "") if alts else ""
        if not token:
            continue

        if item_type == "punctuation":
            if current_words:
                current_words[-1] = f"{current_words[-1]}{token}"
            if token in {".", "।", "?", "!"} and current_words:
                avg_conf = (
                    round(sum(confidences) / len(confidences), 3)
                    if confidences
                    else None
                )
                segments.append(
                    TranscriptSegment(
                        start_time=seg_start,
                        end_time=seg_end,
                        start_seconds=seg_start_sec,
                        end_seconds=seg_end_sec,
                        text=" ".join(current_words),
                        cue_seconds=timed_cue(timings),
                        confidence=avg_conf,
                    )
                )
                current_words = []
                timings.clear()
                seg_start = None
                seg_end = None
                seg_start_sec = None
                seg_end_sec = None
                confidences = []
            continue

        start_sec = item.get("start_time")
        end_sec = item.get("end_time")
        if (
            current_words
            and start_sec is not None
            and seg_start_sec is not None
            and (
                float(start_sec) - seg_start_sec >= 8
                or (seg_end_sec is not None and float(start_sec) - seg_end_sec > 1.25)
            )
        ):
            segments.append(
                TranscriptSegment(
                    start_time=seg_start,
                    end_time=seg_end,
                    start_seconds=seg_start_sec,
                    end_seconds=seg_end_sec,
                    text=" ".join(current_words),
                    cue_seconds=timed_cue(timings),
                    confidence=round(sum(confidences) / len(confidences), 3)
                    if confidences
                    else None,
                )
            )
            current_words, confidences = [], []
            timings.clear()
            seg_start = seg_end = seg_start_sec = seg_end_sec = None
        if seg_start is None and start_sec is not None:
            seg_start_sec = round(float(start_sec), 2)
            seg_start = f"{seg_start_sec:.1f}s"
        if end_sec is not None:
            seg_end_sec = round(float(end_sec), 2)
            seg_end = f"{seg_end_sec:.1f}s"
        if alts and alts[0].get("confidence") is not None:
            try:
                confidences.append(float(alts[0]["confidence"]))
            except (TypeError, ValueError):
                pass
        if start_sec is not None and end_sec is not None:
            timings.append((token, float(start_sec), float(end_sec)))
        current_words.append(token)

    if current_words:
        avg_conf = (
            round(sum(confidences) / len(confidences), 3) if confidences else None
        )
        segments.append(
            TranscriptSegment(
                start_time=seg_start,
                end_time=seg_end,
                start_seconds=seg_start_sec,
                end_seconds=seg_end_sec,
                text=" ".join(current_words),
                cue_seconds=timed_cue(timings),
                confidence=avg_conf,
            )
        )

    return full_text, segments


class TranscriptionService:
    """Coordinates speech transcription across live Amazon Transcribe and demo mode."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._transcribe = None
        self._s3 = None

    @property
    def transcribe_client(self):
        if self._transcribe is None:
            self._transcribe = boto3.client(
                "transcribe", region_name=self.settings.aws_region
            )
        return self._transcribe

    @property
    def s3_client(self):
        if self._s3 is None:
            self._s3 = boto3.client("s3", region_name=self.settings.aws_region)
        return self._s3

    def transcribe_media(
        self,
        *,
        job_id: str,
        s3_key: str,
        media_format: str,
        language: str,
        recipe_title: str,
        has_audio: bool = True,
        media_duration_seconds: float | None = None,
    ) -> TranscriptionResult:
        """Transcribe uploaded or extracted audio."""
        canonical_language = normalize_language(language)
        if not has_audio:
            return TranscriptionResult(
                transcript="",
                segments=[],
                warnings=[
                    "No audio stream was available to transcribe; recipe extraction relied on visual input and metadata."
                ],
            )

        if not self.settings.is_live_mode:
            return self._demo_transcribe(
                language=canonical_language,
                recipe_title=recipe_title,
                filename=s3_key,
                media_duration_seconds=media_duration_seconds,
            )

        return self._live_amazon_transcribe(
            job_id=job_id,
            s3_key=s3_key,
            media_format=media_format,
            language=canonical_language,
        )

    def _live_amazon_transcribe(
        self,
        *,
        job_id: str,
        s3_key: str,
        media_format: str,
        language: str,
    ) -> TranscriptionResult:
        lang_code = get_transcribe_language_code(language)
        supported_transcribe_formats = {
            "mp3",
            "mp4",
            "wav",
            "flac",
            "ogg",
            "amr",
            "webm",
            "m4a",
        }
        fmt = media_format.lower().lstrip(".")
        if fmt not in supported_transcribe_formats:
            raise TranscriptionServiceError(
                f"Media format '.{fmt}' must be converted to WAV/MP4 before Amazon Transcribe."
            )

        transcribe_job_name = f"andaaz-se-{job_id[:8]}-{uuid.uuid4().hex[:6]}"
        media_uri = f"s3://{self.settings.s3_bucket_name}/{s3_key}"
        output_bucket = (
            self.settings.transcribe_output_bucket or self.settings.s3_bucket_name
        ).strip()
        output_key = f"transcripts/{job_id}/{transcribe_job_name}.json"

        start_kwargs: dict = {
            "TranscriptionJobName": transcribe_job_name,
            "LanguageCode": lang_code,
            "MediaFormat": fmt,
            "Media": {"MediaFileUri": media_uri},
        }
        if output_bucket:
            start_kwargs["OutputBucketName"] = output_bucket
            start_kwargs["OutputKey"] = output_key

        try:
            self.transcribe_client.start_transcription_job(**start_kwargs)
        except (BotoCoreError, ClientError) as exc:
            raise TranscriptionServiceError(
                f"Failed starting Amazon Transcribe job: {exc}"
            ) from exc

        deadline = time.monotonic() + self.settings.transcribe_timeout_seconds
        job_payload: dict | None = None

        while time.monotonic() < deadline:
            try:
                resp = self.transcribe_client.get_transcription_job(
                    TranscriptionJobName=transcribe_job_name
                )
            except (BotoCoreError, ClientError) as exc:
                raise TranscriptionServiceError(
                    f"Failed polling Amazon Transcribe job: {exc}"
                ) from exc

            job_info = resp.get("TranscriptionJob", {})
            status = job_info.get("TranscriptionJobStatus")
            if status == "COMPLETED":
                job_payload = job_info
                break
            if status == "FAILED":
                reason = job_info.get(
                    "FailureReason", "Unknown Amazon Transcribe error."
                )
                raise TranscriptionServiceError(
                    f"Amazon Transcribe job failed: {reason}"
                )
            time.sleep(self.settings.transcribe_poll_interval_seconds)

        if job_payload is None:
            raise TranscriptionServiceError(
                f"Amazon Transcribe timed out after {self.settings.transcribe_timeout_seconds}s."
            )

        raw_transcript_json = self._fetch_transcribe_output_json(
            output_bucket=output_bucket,
            output_key=output_key,
            transcript_uri=job_payload.get("Transcript", {}).get("TranscriptFileUri"),
        )
        full_text, segments = parse_amazon_transcribe_payload(raw_transcript_json)
        warnings: list[str] = []
        if not full_text:
            warnings.append(
                "Amazon Transcribe completed, but no clear speech was detected in the recording."
            )

        return TranscriptionResult(
            transcript=full_text,
            segments=segments,
            transcription_job_name=transcribe_job_name,
            warnings=warnings,
        )

    def _fetch_transcribe_output_json(
        self,
        *,
        output_bucket: str,
        output_key: str,
        transcript_uri: str | None,
    ) -> dict:
        if output_bucket and output_key:
            try:
                obj = self.s3_client.get_object(Bucket=output_bucket, Key=output_key)
                return json.loads(obj["Body"].read().decode("utf-8"))
            except (BotoCoreError, ClientError) as exc:
                logger.warning(
                    "Private S3 transcript read failed, attempting URI fallback: %s",
                    exc,
                )

        if transcript_uri:
            resp = httpx.get(transcript_uri, timeout=30.0)
            resp.raise_for_status()
            return resp.json()

        raise TranscriptionServiceError(
            "Amazon Transcribe finished without an accessible transcript output."
        )

    def _demo_transcribe(
        self,
        *,
        language: str,
        recipe_title: str,
        filename: str,
        media_duration_seconds: float | None = None,
    ) -> TranscriptionResult:
        fixture_path = (
            Path(self.settings.demo_fixtures_dir)
            / "grandmas_gajar_halwa_transcript.json"
        )
        lowered = f"{recipe_title} {filename}".lower()

        if (
            "halwa" in lowered or "gajar" in lowered or "demo" in lowered
        ) and fixture_path.exists():
            data = json.loads(fixture_path.read_text(encoding="utf-8"))
            selected = data.get(language.lower(), data.get("hindi", {}))
            segments = []
            for raw_seg in selected.get("segments", []):
                seg = dict(raw_seg)
                if seg.get("start_seconds") is None and seg.get("start_time"):
                    try:
                        seg["start_seconds"] = float(str(seg["start_time"]).rstrip("s"))
                    except ValueError:
                        pass
                if seg.get("end_seconds") is None and seg.get("end_time"):
                    try:
                        seg["end_seconds"] = float(str(seg["end_time"]).rstrip("s"))
                    except ValueError:
                        pass
                segments.append(TranscriptSegment.model_validate(seg))
            warnings = [
                "DEMO MODE TRANSCRIPT: Simulated speech transcript fixture (Amazon Transcribe was not called)."
            ]
            max_end = (
                max((s.end_seconds or s.start_seconds or 0.0) for s in segments)
                if segments
                else 0.0
            )
            if (
                media_duration_seconds is not None
                and media_duration_seconds > 0.5
                and max_end > media_duration_seconds
            ):
                ratio = media_duration_seconds / max_end
                scaled_segments: list[TranscriptSegment] = []
                for s in segments:
                    ns = round((s.start_seconds or 0.0) * ratio, 2)
                    ne = round(
                        max(ns, (s.end_seconds or s.start_seconds or 0.0) * ratio), 2
                    )
                    scaled_segments.append(
                        s.model_copy(
                            update={
                                "start_seconds": ns,
                                "end_seconds": ne,
                                "start_time": f"{ns:.1f}s",
                                "end_time": f"{ne:.1f}s",
                            }
                        )
                    )
                segments = scaled_segments
                warnings.append(
                    f"DEMO MODE: Sample transcript fixture timestamps ({max_end:.1f}s) were scaled to match "
                    f"the uploaded demo video duration ({media_duration_seconds:.1f}s)."
                )
            return TranscriptionResult(
                transcript=selected.get("transcript", ""),
                segments=segments,
                transcription_job_name="demo-fixture-gajar-halwa",
                warnings=warnings,
            )

        if language == "Marathi":
            transcript = (
                f"[DEMO MODE - Marathi] आज आपण '{recipe_title}' बनवतोय. कढई गरम करून थोडं तूप घाला, "
                "रंग बदलेपर्यंत आणि छान सुगंध येईपर्यंत मंद आचेवर परतून घ्या. अंदाजाने साहित्य वापरून "
                "मिश्रण एकजीव होऊ द्या."
            )
        elif language == "English":
            transcript = (
                f"[DEMO MODE - English] Today we are making {recipe_title}. Warm ghee gently in a heavy "
                "pan, cook slowly until the aroma deepens and the texture changes, and adjust sweetness "
                "or seasoning by taste—andaaz se—just like our family makes it."
            )
        else:
            transcript = (
                f"[DEMO MODE - Hindi] आज हम '{recipe_title}' बना रहे हैं। भारी कड़ाही में थोड़ा घी गरम कीजिए, "
                "रंग बदलने और खुशबू आने तक धीमी आंच पर पकाइए, और स्वाद के अनुसार अंदाज़ से सामग्री मिलाइए।"
            )

        segments = [
            TranscriptSegment(
                start_time="0.0s",
                end_time="8.5s",
                start_seconds=0.0,
                end_seconds=8.5,
                text=transcript,
                confidence=0.92,
            )
        ]
        return TranscriptionResult(
            transcript=transcript,
            segments=segments,
            transcription_job_name=f"demo-transcribe-{uuid.uuid4().hex[:8]}",
            warnings=[
                "DEMO MODE TRANSCRIPT: Simulated transcript generated locally. Switch to LIVE mode for real Amazon Transcribe."
            ],
        )
