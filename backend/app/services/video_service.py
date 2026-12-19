"""Video and audio media processing powered by FFmpeg and Pillow."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class AudioExtractionResult:
    """Result from extracting an audio track from a video file."""

    has_audio: bool
    audio_path: Path | None = None
    warning: str | None = None


@dataclass
class SampledFrame:
    """A single video frame sampled at a specific timestamp with optional OpenCV quality metrics."""

    index: int
    timestamp_seconds: float
    timestamp_label: str
    frame_path: Path
    brightness_score: float | None = None
    blur_score: float | None = None
    is_low_light: bool = False
    is_blurry: bool = False
    quality_warning: str | None = None


@dataclass
class VideoProcessingSummary:
    """Summary of audio extraction and frame sampling outputs."""

    duration_seconds: float | None = None
    audio: AudioExtractionResult = field(
        default_factory=lambda: AudioExtractionResult(has_audio=False)
    )
    frames: list[SampledFrame] = field(default_factory=list)
    thumbnail_path: Path | None = None
    warnings: list[str] = field(default_factory=list)


def resolve_ffmpeg_executable() -> str | None:
    """Find ffmpeg in PATH or bundled via imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS label."""
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def probe_media_duration(ffmpeg_bin: str, media_path: Path) -> float | None:
    """Inspect media duration in seconds using ffmpeg stderr metadata."""
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-i", str(media_path)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
        if not match:
            return None
        hours, mins, secs = (
            int(match.group(1)),
            int(match.group(2)),
            float(match.group(3)),
        )
        return hours * 3600 + mins * 60 + secs
    except Exception as exc:
        logger.warning("Failed probing media duration: %s", exc)
        return None


def detect_audio_stream(ffmpeg_bin: str, media_path: Path) -> bool:
    """Return True if FFmpeg detects at least one audio stream in the media file."""
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-i", str(media_path)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return bool(re.search(r"Stream\s+#\d+:\d+.*:\s*Audio:", proc.stderr or ""))
    except Exception as exc:
        logger.warning("Failed probing audio stream: %s", exc)
        return False


def extract_audio_from_video(
    video_path: Path,
    output_audio_path: Path,
    ffmpeg_bin: str | None = None,
) -> AudioExtractionResult:
    """Extract a 16kHz mono WAV track from video using FFmpeg."""
    ffmpeg = ffmpeg_bin or resolve_ffmpeg_executable()
    if not ffmpeg:
        return AudioExtractionResult(
            has_audio=False,
            warning="FFmpeg binary unavailable; audio track could not be extracted from video.",
        )

    if not detect_audio_stream(ffmpeg, video_path):
        return AudioExtractionResult(
            has_audio=False,
            warning="No audio stream found in the uploaded video. Recipe generation will rely on visual cues only.",
        )

    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_audio_path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, check=False
        )
        if (
            proc.returncode != 0
            or not output_audio_path.exists()
            or output_audio_path.stat().st_size == 0
        ):
            return AudioExtractionResult(
                has_audio=False,
                warning="Audio extraction failed or produced an empty audio track.",
            )
        return AudioExtractionResult(has_audio=True, audio_path=output_audio_path)
    except subprocess.TimeoutExpired:
        return AudioExtractionResult(
            has_audio=False,
            warning="Audio extraction timed out while processing the uploaded video.",
        )


def sample_video_frames(
    video_path: Path,
    frames_dir: Path,
    interval_seconds: int = 10,
    max_frames: int = 6,
    ffmpeg_bin: str | None = None,
) -> tuple[list[SampledFrame], float | None, list[str]]:
    """
    Sample key frames from a video at adaptive intervals without sending every frame to the vision model.
    """
    warnings: list[str] = []
    ffmpeg = ffmpeg_bin or resolve_ffmpeg_executable()
    if not ffmpeg:
        warnings.append("FFmpeg unavailable; visual frame sampling was skipped.")
        return [], None, warnings

    frames_dir.mkdir(parents=True, exist_ok=True)
    duration = probe_media_duration(ffmpeg, video_path)

    effective_interval = max(1, interval_seconds)
    if duration and duration > 0:
        if duration < effective_interval:
            effective_interval = max(1, int(duration // 2) or 1)
        elif duration / effective_interval > max_frames:
            effective_interval = max(1, int(duration // max_frames))
            warnings.append(
                f"Video duration (~{int(duration)}s) exceeded single-interval window; "
                f"sampled up to {max_frames} representative frames every ~{effective_interval}s."
            )

    pattern = str(frames_dir / "frame_%03d.jpg")
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vf",
        f"fps=1/{effective_interval}:start_time=0,scale='min(960,iw)':-2",
        "-frames:v",
        str(max_frames),
        "-q:v",
        "3",
        pattern,
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, check=False
        )
        if proc.returncode != 0:
            warnings.append(
                "Video frame sampling encountered an FFmpeg decoding error."
            )
            return [], duration, warnings
    except subprocess.TimeoutExpired:
        warnings.append("Video frame sampling timed out.")
        return [], duration, warnings

    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    if not frame_files:
        # Fallback for very short clips (< 1s): grab first keyframe directly
        fallback_frame = frames_dir / "frame_001.jpg"
        fallback_cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vf",
            "scale='min(960,iw)':-2",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(fallback_frame),
        ]
        subprocess.run(
            fallback_cmd, capture_output=True, text=True, timeout=30, check=False
        )
        frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    sampled: list[SampledFrame] = []
    for idx, frame_file in enumerate(frame_files[:max_frames], start=1):
        ts = (idx - 1) * float(effective_interval)
        bright, sharp, low_light, blurry, q_warn = assess_frame_quality(frame_file)
        if q_warn:
            warnings.append(
                f"Frame near {format_timestamp(ts)}: {q_warn}. Visual gesture marked uncertain."
            )
        sampled.append(
            SampledFrame(
                index=idx,
                timestamp_seconds=ts,
                timestamp_label=format_timestamp(ts),
                frame_path=frame_file,
                brightness_score=bright,
                blur_score=sharp,
                is_low_light=low_light,
                is_blurry=blurry,
                quality_warning=q_warn,
            )
        )

    if not sampled:
        warnings.append("No clear video frames could be sampled from the recording.")

    return sampled, duration, warnings


def sample_frames_around_timestamps(
    video_path: Path,
    frames_dir: Path,
    target_timestamps: list[float],
    max_frames: int = 6,
    fallback_interval_seconds: int = 10,
    ffmpeg_bin: str | None = None,
) -> tuple[list[SampledFrame], float | None, list[str]]:
    """
    Extract representative video frames aligned around spoken transcript timestamps.

    Falls back to uniform interval sampling when no speech timestamps exist.
    """
    clean_targets = sorted({round(max(0.0, float(t)), 2) for t in target_timestamps})
    if not clean_targets:
        return sample_video_frames(
            video_path=video_path,
            frames_dir=frames_dir,
            interval_seconds=fallback_interval_seconds,
            max_frames=max_frames,
            ffmpeg_bin=ffmpeg_bin,
        )

    ffmpeg = ffmpeg_bin or resolve_ffmpeg_executable()
    if not ffmpeg:
        return (
            [],
            None,
            ["FFmpeg unavailable; speech-aligned frame sampling was skipped."],
        )

    warnings: list[str] = []
    frames_dir.mkdir(parents=True, exist_ok=True)
    duration = probe_media_duration(ffmpeg, video_path)

    # Evenly pick up to max_frames representative speech timestamps
    if len(clean_targets) > max_frames:
        step = len(clean_targets) / max_frames
        selected_targets = [clean_targets[int(i * step)] for i in range(max_frames)]
        warnings.append(
            f"Sampled {max_frames} representative frames from {len(clean_targets)} speech segments."
        )
    else:
        selected_targets = clean_targets

    sampled: list[SampledFrame] = []
    max_target = max(selected_targets) if selected_targets else 0.0
    scale_to_duration = bool(duration and duration > 0.4 and max_target > duration)
    if scale_to_duration:
        warnings.append(
            f"Transcript timestamps extend to ~{max_target:.1f}s while video duration is ~{duration:.1f}s; "
            "frame sampling positions were mapped proportionally across the actual video timeline."
        )

    seen_actual_ts: set[float] = set()
    for idx, raw_ts in enumerate(selected_targets, start=1):
        ts = raw_ts
        if duration and duration > 0.2:
            if scale_to_duration and max_target > 0:
                ts = (raw_ts / max_target) * max(0.1, duration - 0.2)
            else:
                ts = min(raw_ts, max(0.0, duration - 0.15))
        ts_rounded = round(max(0.0, ts), 2)
        if round(ts_rounded, 1) in seen_actual_ts:
            continue
        seen_actual_ts.add(round(ts_rounded, 1))
        out_path = frames_dir / f"frame_{len(sampled) + 1:03d}.jpg"
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            f"{ts_rounded:.2f}",
            "-i",
            str(video_path),
            "-vf",
            "scale='min(960,iw)':-2",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(out_path),
        ]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30, check=False
            )
            extracted = (
                proc.returncode == 0
                and out_path.exists()
                and out_path.stat().st_size > 0
            )
            if not extracted:
                extracted = extract_frame_opencv_fallback(
                    video_path, ts_rounded, out_path
                )
            if extracted:
                bright, sharp, low_light, blurry, q_warn = assess_frame_quality(
                    out_path
                )
                if q_warn:
                    warnings.append(
                        f"Frame near {format_timestamp(ts_rounded)}: {q_warn}. Visual gesture marked uncertain."
                    )
                sampled.append(
                    SampledFrame(
                        index=len(sampled) + 1,
                        timestamp_seconds=ts_rounded,
                        timestamp_label=format_timestamp(ts_rounded),
                        frame_path=out_path,
                        brightness_score=bright,
                        blur_score=sharp,
                        is_low_light=low_light,
                        is_blurry=blurry,
                        quality_warning=q_warn,
                    )
                )
        except subprocess.TimeoutExpired:
            warnings.append(
                f"Frame extraction timed out near {format_timestamp(ts_rounded)}."
            )

    if not sampled:
        return sample_video_frames(
            video_path=video_path,
            frames_dir=frames_dir,
            interval_seconds=fallback_interval_seconds,
            max_frames=max_frames,
            ffmpeg_bin=ffmpeg,
        )

    return sampled, duration, warnings


def assess_frame_quality(
    image_path: Path,
) -> tuple[float | None, float | None, bool, bool, str | None]:
    """
    Use OpenCV to measure grayscale brightness and Laplacian variance sharpness.

    Returns (brightness_score, blur_score, is_low_light, is_blurry, quality_warning).
    """
    try:
        import cv2

        frame = cv2.imread(str(image_path))
        if frame is None:
            return (
                None,
                None,
                False,
                False,
                "Frame could not be decoded for lighting analysis.",
            )
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        brightness = round(float(gray.mean()), 1)
        sharpness = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)
        is_low_light = brightness < 42.0
        is_blurry = sharpness < 25.0
        notes: list[str] = []
        if is_low_light:
            notes.append(f"poor lighting detected (brightness {brightness}/255)")
        if is_blurry:
            notes.append(f"low sharpness/motion blur detected (variance {sharpness})")
        warning = "; ".join(notes) if notes else None
        return brightness, sharpness, is_low_light, is_blurry, warning
    except Exception as exc:
        logger.debug("OpenCV quality assessment skipped for %s: %s", image_path, exc)
        return None, None, False, False, None


def extract_frame_opencv_fallback(
    video_path: Path, timestamp_seconds: float, output_path: Path
) -> bool:
    """Attempt extracting a single video frame using OpenCV VideoCapture as FFmpeg fallback."""
    try:
        import cv2

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return False
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, timestamp_seconds) * 1000.0)
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        return bool(cv2.imwrite(str(output_path), frame))
    except Exception as exc:
        logger.debug("OpenCV frame fallback failed for %s: %s", video_path, exc)
        return False


def create_thumbnail(
    image_path: Path, output_path: Path, max_size: tuple[int, int] = (800, 600)
) -> Path | None:
    """Create a JPEG cover thumbnail from an image or extracted video frame."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(image_path) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail(max_size)
            rgb.save(output_path, format="JPEG", quality=86)
        return output_path
    except Exception as exc:
        logger.warning("Failed creating thumbnail from %s: %s", image_path, exc)
        return None


def normalize_recording(ffmpeg: str, source: Path, output: Path) -> bool:
    """Make a seekable MP4 from a browser WebM or phone MOV without relying on container duration."""
    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-t",
                "601",
                "-vf",
                "scale='min(1280,iw)':-2,scale=trunc(iw/2)*2:trunc(ih/2)*2",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(output),
            ],
            capture_output=True,
            timeout=240,
        )
        return proc.returncode == 0 and output.is_file()
    except subprocess.TimeoutExpired:
        return False
