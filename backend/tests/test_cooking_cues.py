"""Regression examples for word-level alignment and evidence-preserving recipes."""

from types import SimpleNamespace

import pytest

from app.agents import local_media
from app.agents.winter import bounded_segments, ingredients
from app.schemas.processing_schema import TranscriptSegment
from app.services.transcription_service import parse_amazon_transcribe_payload
from app.utils.cooking_cues import VAGUE, pre_milk_cue, sampling_times, timed_cue


@pytest.mark.parametrize("word", ["थोड़ा", "थोडं", "चिमूट", "चुटकी", "thoda", "pinch"])
def test_cue_timestamp_in_three_languages(word):
    assert VAGUE.search(word)
    assert timed_cue([("add", 1.0, 1.4), (word, 2.2, 2.6)]) == 2.4


def test_word_time_from_whisper_is_preferred_to_the_sentence_midpoint(
    monkeypatch, tmp_path
):
    def recognize(_path, **kwargs):
        assert kwargs["word_timestamps"] is True
        assert kwargs["language"] == "mr"
        return [
            SimpleNamespace(
                text="आता चिमूट वेलची घाला आणि पुन्हा नीट ढवळा",
                start=1,
                end=9,
                words=[
                    SimpleNamespace(word=" आता", start=1, end=1.1),
                    SimpleNamespace(word=" चिमूट", start=1.2, end=1.6),
                ],
            )
        ], None

    monkeypatch.setattr(
        local_media, "speech_model", lambda: SimpleNamespace(transcribe=recognize)
    )
    parsed = local_media.transcribe(tmp_path / "test.wav", "Marathi")
    assert parsed[0].cue_seconds == 1.4
    assert sampling_times(parsed, 1) == [1.4]
    assert sampling_times(parsed, 3) == [1, 1.4, 2.2]


def test_transcribe_word_timing_resets_on_punctuation_and_pause():
    def spoken(token, start):
        return {
            "type": "pronunciation",
            "start_time": str(start),
            "end_time": str(start + 0.4),
            "alternatives": [{"content": token}],
        }

    items = [
        spoken("थोड़ा", 0),
        spoken("घी", 0.6),
        {"type": "punctuation", "alternatives": [{"content": "।"}]},
        spoken("गाजर", 1.6),
        spoken("चुटकी", 4),
        spoken("इलायची", 4.5),
        spoken("दूध", 7),
    ]
    _, segments = parse_amazon_transcribe_payload({"results": {"items": items}})
    assert [s.cue_seconds for s in segments] == [0.2, None, 4.2, None]
    assert sampling_times(segments, 2) == [0.2, 4.2]


def test_prefer_measurement_to_generic_words_and_ignore_missing_timings():
    words = [("to", 1, 1.3), ("taste", 1.4, 1.6), ("a", 2, 2.1), ("little", 2.2, 2.4)]
    assert timed_cue(words) == 2.3
    assert timed_cue([("pinch", None, 3), ("some", 4, 4)]) is None
    assert timed_cue([("to", 1, 1.2), ("taste", 1.3, 1.5)]) == 1.1
    assert timed_cue([("something", 0, 1)]) is None


def test_frame_budget_preserves_late_gesture_and_spreads_other_frames():
    segments = [
        TranscriptSegment(text="Stir", start_seconds=i, end_seconds=i + 1)
        for i in range(35)
    ]
    segments[31].text = "just a pinch"
    segments[31].cue_seconds = 31.75
    assert sampling_times(segments, 3) == [0.5, 31.75, 34.5]
    assert sampling_times(segments, 0) == []
    assert sampling_times([], 18) == []


def test_clipped_word_falls_back_without_attaching_a_later_frame():
    raw = TranscriptSegment(
        text="a little ghee", start_seconds=0, end_seconds=10, cue_seconds=8.5
    )
    bounded = bounded_segments([raw], 5)
    assert bounded[0].cue_seconds is None
    assert sampling_times(bounded, 3) == [1, 2.5, 4]
    edge = TranscriptSegment(
        text="a pinch", start_seconds=0, end_seconds=4, cue_seconds=3.999
    )
    assert all(0 <= t < 4 for t in sampling_times([edge], 3))


@pytest.mark.parametrize(
    "text",
    [
        "थोड़ा सा घी और आधा लीटर दूध",
        "थोडं तूप आणि अर्धा लिटर दूध",
        "Thoda sa ghee and aadha litre dudh",
        "a little ghee and half a litre of full-cream milk",
    ],
)
def test_half_litre_keeps_ghee_unmeasured(text):
    amounts = {i.name: i.quantity for i in ingredients(text)}
    assert amounts == {"Ghee": None, "Milk": "½"}


def test_regional_quantity_mappings_and_ranges():
    amounts = {
        i.name: i.quantity
        for i in ingredients("एक वाटी गाजर, २ चमचे साखर आणि चिमूट वेलची")
    }
    assert amounts == {"Carrots": "एक", "Sugar": "२", "Cardamom": None}
    for phrase in ("2–3 spoons", "two to three spoons", "1 1/2 cups", "2 - 3 tsp"):
        assert ingredients(phrase + " ghee")[0].quantity is None
    assert ingredients("½ litre of milk")[0].quantity == "½"
    assert ingredients("1 cup sugar, 2 cups sugar")[0].quantity is None


def test_gate_reminder_on_the_cooks_own_words():
    assert "नरमी" in pre_milk_cue("गाजर नरम हो जाए तब दूध डालो।", "", "Hindi")
    assert "मऊपणा" in pre_milk_cue("गाजर मऊ झाले की", "दूध घाला.", "Marathi")
    assert "gloss" in pre_milk_cue("Gajar chamak raha hai", "Ab dudh daalo", "English")
    assert "soft" not in pre_milk_cue(
        "Stir until the carrots are glossy.", "Pour in milk.", "English"
    )
    assert (
        pre_milk_cue("The onions are soft and glossy.", "Add milk.", "English") is None
    )
    assert pre_milk_cue("Carrots are soft.", "Do not add milk.", "English") is None
    assert pre_milk_cue("Milk makes the carrots soft.", "", "English") is None
    assert pre_milk_cue("गाजर नरम नहीं है।", "दूध डालो।", "Hindi") is None
