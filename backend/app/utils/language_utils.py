"""Language mapping and validation utilities for transcription and recipe processing."""

from __future__ import annotations

SUPPORTED_LANGUAGES: dict[str, dict[str, str]] = {
    "hindi": {
        "display_name": "Hindi",
        "transcribe_code": "hi-IN",
        "native_label": "हिन्दी",
    },
    "marathi": {
        "display_name": "Marathi",
        "transcribe_code": "mr-IN",
        "native_label": "मराठी",
    },
    "english": {
        "display_name": "English",
        "transcribe_code": "en-IN",
        "native_label": "English",
    },
}


class UnsupportedLanguageError(ValueError):
    """Raised when an unsupported recording language is requested."""


def normalize_language(language: str) -> str:
    """Validate and return canonical display language name."""
    key = (language or "").strip().lower()
    if key not in SUPPORTED_LANGUAGES:
        supported = ", ".join(item["display_name"] for item in SUPPORTED_LANGUAGES.values())
        raise UnsupportedLanguageError(
            f"Unsupported language '{language}'. Supported languages: {supported}."
        )
    return SUPPORTED_LANGUAGES[key]["display_name"]


def get_transcribe_language_code(language: str) -> str:
    """Return Amazon Transcribe language code for a supported language."""
    canonical = normalize_language(language)
    return SUPPORTED_LANGUAGES[canonical.lower()]["transcribe_code"]


def list_supported_languages() -> list[dict[str, str]]:
    """Return supported language metadata for UI and API discovery."""
    return list(SUPPORTED_LANGUAGES.values())


CULTURAL_EXPRESSION_GLOSSARY: list[tuple[str, tuple[str, ...], str]] = [
    ("Andaaz se", ("andaaz se", "अंदाज़ से", "अंदाज से", "अंदाजाने"), "By intuition and experience rather than fixed measuring spoons."),
    ("Thoda sa", ("thoda sa", "thoda", "थोड़ा", "थोडं", "थोडा"), "A small visual amount guided by gesture or spoon pour."),
    ("Mutthi bhar", ("mutthi bhar", "ek mutthi", "मुट्ठी", "मूठभर"), "One handful — varies by the cook's hand size."),
    ("Chutki bhar", ("chutki bhar", "चुटकी", "चिमूटभर", "pinch"), "A small pinch between thumb and fingers."),
    ("Dheemi aanch", ("dheemi aanch", "धीमी आंच", "मंद आचेवर", "low flame"), "Gentle low heat to prevent scorching and coax out natural aroma."),
    ("Achhe se pakao", ("achhe se pakao", "अच्छे से पका", "खरपूस भाजा", "color deepens"), "Cook thoroughly relying on aroma, color shift, and texture cues."),
]


def extract_cultural_expressions(transcript: str) -> list[dict[str, str]]:
    """Detect and preserve culturally meaningful Indian cooking expressions in a transcript."""
    lowered = (transcript or "").lower()
    if not lowered:
        return []
    found: list[dict[str, str]] = []
    for canonical, needles, meaning in CULTURAL_EXPRESSION_GLOSSARY:
        matched = next((n for n in needles if n.lower() in lowered), None)
        if matched:
            found.append(
                {
                    "expression": canonical,
                    "matched_text": matched,
                    "meaning": meaning,
                }
            )
    return found
