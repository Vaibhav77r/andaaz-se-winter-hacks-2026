"""Pick frames near spoken measurements and preserve supported halwa cues."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence

from app.schemas.processing_schema import TranscriptSegment

# Prefer the gesture word to generic cues like "to taste" in the same sentence.
_PATTERNS = (
    r"\b(?:pinch(?:es)?|handfuls?|chutki|chimoot|chimut|mutthi)\b|चुटकी|चिमूट|मुट्ठी|मूठ",
    r"\b(?:thod(?:a|i|e|asa|isi|ese|eese|asaach)|little|andaaz|andaz)\b|थो[डड़]़?|अंदा[जज़]",
    r"\b(?:bit of|some|like this|to taste|as needed)\b|स्वादानुसार|चवीनुसार",
)
VAGUE = re.compile("|".join(_PATTERNS), re.IGNORECASE)
CARROT = r"\b(?:carrots?|gajar)\b|गाजर"
MILK = r"\b(?:milk|doodh|dudh)\b|दूध"


def timed_cue(words: Iterable[tuple[str, float, float]]) -> float | None:
    """Map the strongest cue to its first word, keeping no raw word stream."""
    text = []
    offsets = []
    length = 0
    for word, start, end in words:
        word = word.strip()
        if (
            not word
            or start is None
            or end is None
            or not (0 <= start < end < math.inf)
        ):
            continue
        text.append(word)
        offsets.append((length, length + len(word), (start + end) / 2))
        length += len(word) + 1
    phrase = " ".join(text)
    for pattern in _PATTERNS:
        hit = re.search(pattern, phrase, re.IGNORECASE)
        if hit:
            return next(round(t, 3) for a, b, t in offsets if a <= hit.start() < b)
    return None


def anchor(segment: TranscriptSegment) -> float:
    """Called only for validated, bounded segments."""
    a, b, cue = segment.start_seconds, segment.end_seconds, segment.cue_seconds
    if cue is not None and a <= cue < b and VAGUE.search(segment.text):
        return cue
    return (a + b) / 2


def _spread(values: list[float], budget: int) -> list[float]:
    if budget <= 0 or not values:
        return []
    if len(values) <= budget:
        return values
    if budget == 1:
        return [values[len(values) // 2]]
    return [values[round(i * (len(values) - 1) / (budget - 1))] for i in range(budget)]


def sampling_times(segments: Sequence[TranscriptSegment], budget: int) -> list[float]:
    """Cover ambiguous amounts first, remaining speech second, then nearby frames."""
    priority, ordinary, before, after = [], [], [], []
    for s in segments:
        a, b = s.start_seconds, s.end_seconds
        if a is None or b is None or b <= a:
            continue
        center = anchor(s)
        # FFmpeg seeks to hundredths. Keep the chosen instant inside [a,b).
        center = min(round(center, 2), round(b - 0.01, 2))
        if not VAGUE.search(s.text):
            ordinary.append(center)
            continue
        priority.append(center)
        if b - a <= 1:
            continue
        if s.cue_seconds is not None and a <= s.cue_seconds < b:
            left, right = max(a, center - 0.8), min(b - 0.05, center + 0.8)
        else:
            left, right = a + 0.2 * (b - a), a + 0.8 * (b - a)
        if center - left >= 0.15:
            before.append(round(left, 2))
        if right - center >= 0.15:
            after.append(round(right, 2))
    picks = set()
    for candidates in (priority, ordinary, before, after):
        picks.update(_spread(sorted(set(candidates) - picks), budget - len(picks)))
    return sorted(picks)


_NEGATIVE = re.compile(
    r"\b(?:no|not|never|without|don['’]t|isn['’]t|mat|nahi|nako)\b|नहीं|नही|मत\s|नका|नको|नाही|बिना",
    re.IGNORECASE,
)


def pre_milk_cue(text: str, following: str, language: str) -> str | None:
    """A conservative reminder from the cook's own words, never from CLIP alone."""
    if not re.search(CARROT, text, re.IGNORECASE) or _NEGATIVE.search(text):
        return None
    milk = re.search(MILK, text, re.IGNORECASE)
    if milk:
        # "Milk makes the carrots soft" is not a pre-milk checkpoint.
        before = text[: milk.start()]
    elif re.search(MILK, following, re.IGNORECASE) and not _NEGATIVE.search(following):
        before = text
    else:
        return None
    if not re.search(CARROT, before, re.IGNORECASE):
        return None
    labels = {
        "English": (
            "Before adding milk, check the carrots for ",
            "gloss",
            "softness",
            "a deeper colour",
            " and ",
            ".",
        ),
        "Hindi": ("दूध डालने से पहले गाजर में ", "चमक", "नरमी", "गहरा रंग", " और ", " देखें।"),
        "Marathi": (
            "दूध घालण्यापूर्वी गाजराचा ",
            "चकाकणारा पृष्ठभाग",
            "मऊपणा",
            "गडद रंग",
            " आणि ",
            " तपासा.",
        ),
    }
    intro, shine, soft, colour, joiner, ending = labels.get(language, labels["English"])
    checks = []
    if re.search(
        r"\b(?:glossy|shiny|glistening|chamak\w*)\b|चमक|चकाक", before, re.IGNORECASE
    ):
        checks.append(shine)
    if re.search(
        r"\b(?:soft|soften(?:ed)?|tender|naram|mulayam|mau)\b|नरम|नर्म|मुलायम|मऊ",
        before,
        re.IGNORECASE,
    ):
        checks.append(soft)
    if re.search(
        r"deeper red|colou?r deepens|गडद|गहरा|gehra|gadad", before, re.IGNORECASE
    ):
        checks.append(colour)
    if not checks:
        return None
    if len(checks) > 2:
        checks = [", ".join(checks[:-1]), checks[-1]]
    return intro + joiner.join(checks) + ending
