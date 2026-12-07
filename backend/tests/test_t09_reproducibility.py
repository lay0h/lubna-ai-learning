"""T09 offline regression checks against existing educational artifacts.

Run with the pinned SentencePiece runtime from the tokenizer manifest.
No hosted model, student records, or API credentials are required.
"""

import pytest

from app.api.language_lab import encode, load
from app.api.language_library import words


@pytest.mark.parametrize(
    "vector",
    load("tokenizer/test_vectors.json"),
    ids=lambda vector: vector["text_ar"],
)
def test_pinned_tokenizer_vectors(vector):
    result = encode(vector["text_ar"])
    assert result["ids"] == vector["ids"]
    assert result["pieces"] == vector["pieces"]
    assert result["decoded"] == vector["decoded_ar"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("نَجْمٌ، نَجْم!", ["نجم", "نجم"]),
        ("كـتاب", ["كتاب"]),
        ("أ\u0654رنب", ["أرنب"]),
        ("كتاب 123، نجم!", ["كتاب", "نجم"]),
        ("أرنب ارنب", ["أرنب", "ارنب"]),
        ("123 !", []),
    ],
)
def test_library_normalization_preserves_existing_policy(text, expected):
    assert words(text) == expected
