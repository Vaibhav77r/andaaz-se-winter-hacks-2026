"""Timestamp parsing and nearest-neighbor audio-video synchronization helpers."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeVar

T = TypeVar("T")


def parse_timestamp_seconds(raw: float | int | str | None) -> float | None:
    """
    Parse a numeric or formatted timestamp ('12.5s', '00:12', '01:02:03') into seconds.

    Returns None when the value is missing, invalid, or negative.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return round(val, 2) if val >= 0.0 else None

    text = str(raw).strip()
    if not text:
        return None

    if text.lower().endswith("s"):
        try:
            val = float(text[:-1].strip())
            return round(val, 2) if val >= 0.0 else None
        except ValueError:
            return None

    if ":" in text:
        parts = text.split(":")
        try:
            nums = [float(p.strip()) for p in parts]
        except ValueError:
            return None
        if any(n < 0 for n in nums):
            return None
        if len(nums) == 2:
            return round(nums[0] * 60.0 + nums[1], 2)
        if len(nums) == 3:
            return round(nums[0] * 3600.0 + nums[1] * 60.0 + nums[2], 2)
        return None

    try:
        val = float(text)
        return round(val, 2) if val >= 0.0 else None
    except ValueError:
        return None


def format_timestamp_mmss(seconds: float | None) -> str | None:
    """Format seconds into MM:SS (or HH:MM:SS for recordings >= 1 hour)."""
    if seconds is None:
        return None
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def get_segment_bounds(seg: Any) -> tuple[float | None, float | None]:
    """Return (start_seconds, end_seconds) for a TranscriptSegment model or dict."""
    if isinstance(seg, dict):
        s_sec = parse_timestamp_seconds(seg.get("start_seconds"))
        if s_sec is None:
            s_sec = parse_timestamp_seconds(seg.get("start_time"))
        e_sec = parse_timestamp_seconds(seg.get("end_seconds"))
        if e_sec is None:
            e_sec = parse_timestamp_seconds(seg.get("end_time"))
    else:
        s_sec = parse_timestamp_seconds(getattr(seg, "start_seconds", None))
        if s_sec is None:
            s_sec = parse_timestamp_seconds(getattr(seg, "start_time", None))
        e_sec = parse_timestamp_seconds(getattr(seg, "end_seconds", None))
        if e_sec is None:
            e_sec = parse_timestamp_seconds(getattr(seg, "end_time", None))

    if s_sec is not None and e_sec is not None and e_sec < s_sec:
        e_sec = s_sec
    return s_sec, e_sec


def get_segment_text(seg: Any) -> str:
    """Return transcript text from a TranscriptSegment model or dict."""
    if isinstance(seg, dict):
        return str(seg.get("text") or "").strip()
    return str(getattr(seg, "text", "") or "").strip()


def get_segment_midpoint(seg: Any) -> float | None:
    """Return segment midpoint in seconds (or start_seconds if end is missing)."""
    s_sec, e_sec = get_segment_bounds(seg)
    if s_sec is not None and e_sec is not None:
        return round((s_sec + e_sec) / 2.0, 2)
    if s_sec is not None:
        return s_sec
    return e_sec


def _interval_distance_key(
    target_sec: float,
    start_sec: float,
    end_sec: float | None,
) -> tuple[float, float, float]:
    """
    Compute (distance_to_interval, midpoint_distance, start_sec).

    A target falling inside [start_sec, end_sec] has distance 0.0, preventing
    mis-matching to a neighboring shorter segment with a closer midpoint.
    """
    effective_end = end_sec if end_sec is not None else start_sec
    if start_sec <= target_sec <= effective_end:
        interval_dist = 0.0
    elif target_sec < start_sec:
        interval_dist = start_sec - target_sec
    else:
        interval_dist = target_sec - effective_end
    midpoint = (start_sec + effective_end) / 2.0
    return (round(interval_dist, 4), round(abs(target_sec - midpoint), 4), start_sec)


def match_timestamp_to_nearest_segment(
    timestamp_seconds: float | None,
    segments: Sequence[T],
    max_distance_seconds: float | None = None,
) -> tuple[int | None, T | None, float | None]:
    """
    Match a frame timestamp to the nearest transcript segment by actual timestamp.

    Returns (segment_index, segment, interval_delta_seconds). Never falls back to list index.
    """
    if timestamp_seconds is None or not segments:
        return None, None, None

    candidates: list[tuple[tuple[float, float, float], int, T]] = []
    for idx, seg in enumerate(segments):
        s_sec, e_sec = get_segment_bounds(seg)
        if s_sec is None and e_sec is None:
            continue
        start = s_sec if s_sec is not None else (e_sec or 0.0)
        end = e_sec if e_sec is not None else start
        key = _interval_distance_key(timestamp_seconds, start, end)
        candidates.append((key, idx, seg))

    if not candidates:
        return None, None, None

    best_key, best_idx, best_seg = min(candidates, key=lambda item: item[0])
    delta = round(best_key[0], 2)
    if max_distance_seconds is not None and delta > max_distance_seconds:
        return None, None, None
    return best_idx, best_seg, delta


def get_cue_timestamp_seconds(cue: Any) -> float | None:
    """Extract numeric timestamp_seconds from a VisualCueSchema or dict."""
    if isinstance(cue, dict):
        ts = parse_timestamp_seconds(cue.get("timestamp_seconds"))
        if ts is None:
            ts = parse_timestamp_seconds(cue.get("timestamp"))
        return ts
    ts = parse_timestamp_seconds(getattr(cue, "timestamp_seconds", None))
    if ts is None:
        ts = parse_timestamp_seconds(getattr(cue, "timestamp", None))
    return ts


def find_nearest_visual_cue(
    target_sec: float | None,
    cues: Sequence[T],
    max_distance_seconds: float = 15.0,
) -> tuple[T | None, float | None]:
    """
    Find the nearest visual cue by actual timestamp within max_distance_seconds.

    Never falls back to list position when timestamps are missing or out of range.
    """
    if target_sec is None or not cues:
        return None, None

    candidates: list[tuple[float, float, T]] = []
    for cue in cues:
        cue_sec = get_cue_timestamp_seconds(cue)
        if cue_sec is None:
            continue
        dist = abs(cue_sec - target_sec)
        candidates.append((dist, cue_sec, cue))

    if not candidates:
        return None, None

    best_dist, _best_sec, best_cue = min(candidates, key=lambda item: item[0])
    if best_dist > max_distance_seconds:
        return None, None
    return best_cue, round(best_dist, 2)


def find_nearest_visual_cue_for_segment(
    seg_start: float | None,
    seg_end: float | None,
    cues: Sequence[T],
    max_distance_seconds: float = 15.0,
) -> tuple[T | None, float | None]:
    """
    Find the nearest visual cue to a transcript segment [seg_start, seg_end].

    Prefers cues falling inside the segment window (distance 0.0), then closest boundary.
    Never falls back to list index when timestamps are missing or out of range.
    """
    if (seg_start is None and seg_end is None) or not cues:
        return None, None

    start = seg_start if seg_start is not None else (seg_end or 0.0)
    end = seg_end if seg_end is not None else start
    candidates: list[tuple[tuple[float, float, float], T]] = []
    for cue in cues:
        cue_sec = get_cue_timestamp_seconds(cue)
        if cue_sec is None:
            continue
        key = _interval_distance_key(cue_sec, start, end)
        candidates.append((key, cue))

    if not candidates:
        return None, None

    best_key, best_cue = min(candidates, key=lambda item: item[0])
    delta = round(best_key[0], 2)
    if delta > max_distance_seconds:
        return None, None
    return best_cue, delta
