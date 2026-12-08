"""Offline regression tests for the actual LL-04 count-based runtime.

No hosted API, student records, or database connection is required.
"""

import pytest

from app.api.language_prediction import (
    END,
    conditional_counts,
    distribution,
    load,
    words,
)


@pytest.mark.parametrize("book_id", list(load("content/prediction_policy.json")["seeds"]))
def test_all_reference_probabilities_and_repeatability(book_id):
    policy = load("content/prediction_policy.json")
    seed = policy["seeds"][book_id]
    actual = distribution(book_id, seed, 1)
    expected = load("reference/expected_predictions.json")[book_id]
    assert actual == distribution(book_id, seed, 1)
    assert sum(row["count"] for row in actual) == expected["total"]
    assert sum(row["probability"] for row in actual) == pytest.approx(1.0)
    assert [
        {key: row[key] for key in ("word", "count", "probability")}
        for row in actual
    ] == expected["candidates"]
    assert all(len(row["sentenceIds"]) == row["count"] for row in actual)


def test_adding_examples_changes_the_top_continuation():
    before = [("a", "نجم الفريق"), ("b", "نجم الفريق"), ("c", "نجم بعيد")]
    after = before + [("d", "نجم بعيد"), ("e", "نجم بعيد")]
    original = conditional_counts(before, "نجم", 1)
    changed = conditional_counts(after, "نجم", 1)
    assert original[0]["word"] == "الفريق"
    assert original[0]["probability"] == pytest.approx(2 / 3)
    assert changed[0]["word"] == "بعيد"
    assert changed[0]["probability"] == pytest.approx(3 / 5)
    assert changed[0]["sentenceIds"] == ["c", "d", "e"]
    assert conditional_counts(before, "نجم", 1) == original


@pytest.mark.parametrize(
    ("history", "order", "expected"),
    [
        ("سجل نجم", 2, "الفريق"),
        ("ظهر نجم", 2, "بعيد"),
        ("نجم", 1, "الفريق"),
        ("غير معروف", 2, None),
        ("سجل نجم الفريق", 3, None),
        ("سجل نجم الفريق", 2, None),
    ],
)
def test_context_order_and_explicit_no_match(history, order, expected):
    rows = [
        ("a", "سجل نجم الفريق"),
        ("b", "سجل نجم الفريق هدفا"),
        ("c", "ظهر نجم بعيد"),
    ]
    result = conditional_counts(rows, history, order)
    if expected is None:
        assert result == []
    else:
        assert result[0]["word"] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("نجم، الفريق! 123", ["نجم", "الفريق"]),
        ("ا\u0654رنب", ["أرنب"]),
        ("أرنب ارنب", ["أرنب", "ارنب"]),
        ("123 !", []),
        ("نَجم", ["ن", "جم"]),
    ],
)
def test_pinned_surface_word_policy(text, expected):
    # The current curated-corpus policy uses NFC and letter runs.
    # Diacritized free text is not supported; a policy change needs new fixtures.
    assert words(text) == expected


def test_sentence_boundaries_and_end_marker():
    rows = [("a", "تعيش مخلوقات"), ("b", "كثيرة في البحر")]
    assert conditional_counts(rows, "مخلوقات كثيرة", 2) == []
    result = conditional_counts(rows, "تعيش مخلوقات", 2)
    assert result == [
        {"word": END, "count": 1, "probability": 1.0, "sentenceIds": ["a"]}
    ]


def test_actual_reply_trace_is_deterministic_and_bounded():
    cfg = load("content/simple_experience.json")["reply_demo"]
    tokens = words(cfg["initial_fragment"])
    trace = []
    for _ in range(cfg["limit_new_words"]):
        history = " ".join(tokens[-cfg["order"]:])
        rows = distribution(cfg["book_id"], history, cfg["order"])
        assert rows
        chosen = rows[0]
        trace.append(chosen["word"])
        assert chosen["sentenceIds"] == ["ll02-ocean-s11"]
        if chosen["word"] == END:
            break
        tokens.append(chosen["word"])
    assert trace == ["كثيرة", "في", "البحر", END]
    assert " ".join(tokens) == "تعيش مخلوقات كثيرة في البحر"
