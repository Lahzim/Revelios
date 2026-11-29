import pytest

import llm
from engine import comfort


@pytest.mark.parametrize(("before", "reaction", "after"), [
    (3, "considerate_delivery", 4),
    (3, "acknowledged_concern", 5),
    (3, "explained_or_reassured", 5),
    (3, "strong_support", 6),
    (3, "routine_exchange", 3),
    (3, "rating_unavailable", 3),
    (7, "direct_abuse", 5),
    (2, "direct_abuse", 1),
    (9, "strong_support", 10),
])
def test_comfort_change_matches_the_impact_of_the_turn(before, reaction, after):
    assert comfort.next_value(before, reaction) == after


@pytest.mark.parametrize(("reaction", "cue", "expected"), [
    ("dismissive_delivery", None, "routine_exchange"),
    ("dismissive_delivery", "warm", "routine_exchange"),
    ("dismissive_delivery", "dismissive", "dismissive_delivery"),
    ("considerate_delivery", None, "routine_exchange"),
    ("considerate_delivery", "warm", "considerate_delivery"),
    ("strong_support", "dismissive", "strong_support"),
    ("direct_abuse", "warm", "direct_abuse"),
])
def test_delivery_only_ratings_require_the_matching_audio_cue(monkeypatch, reaction, cue, expected):
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": reaction})

    assert comfort.rate(3, {}, [], "I understand.", "test", vocal_delivery=cue) == expected
