"""
Unit tests for parser.py. Run with:  python -m pytest tests -v
Each case is (model response, expected number or None).
"""
import os
import sys

import pytest

# Make the project folder importable when running from tests/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import extract_answer, is_correct, normalize_number  # noqa: E402

CASES = [
    # --- basic formats ---
    ("Final answer: 42", 42),
    ("final answer: 42", 42),
    ("FINAL ANSWER: 42", 42),
    ("Final answer:42", 42),
    ("Final answer is 42", 42),
    # --- commas, dollars, decimals, negatives ---
    ("Final answer: 1,234", 1234),
    ("Final answer: $1,234.50", 1234.5),
    ("Final answer: -7", -7),
    ("Final answer: -$5", -5),
    ("Final answer: 3.75", 3.75),
    ("Final answer: .5", 0.5),
    ("Final answer: 1,000,000", 1000000),
    # --- trailing junk ---
    ("Final answer: 18.", 18),
    ("Final answer: 18 dollars.", 18),
    ("Final answer: 25%", 25),
    ("Final answer: 7, which is the total.", 7),
    # --- markdown / LaTeX ---
    ("**Final answer:** 42", 42),
    ("**Final Answer: 42**", 42),
    ("Final answer: \\boxed{42}", 42),
    ("Final answer:\n42", 42),
    # --- reasoning before, multiple answers ---
    ("Step 1: 3 + 4 = 7\nStep 2: 7 * 2 = 14\nFinal answer: 14", 14),
    ("Final answer: 10\nWait, I made a mistake.\nFinal answer: 12", 12),
    # --- failures should return None ---
    ("The answer is 42", None),          # no "Final answer"
    ("Final answer: <number>", None),     # model copied the template
    ("Final answer: forty-two", None),    # words, not digits
    ("", None),
    (None, None),
]


@pytest.mark.parametrize("response,expected", CASES)
def test_extract_answer(response, expected):
    value, failed = extract_answer(response)
    if expected is None:
        assert value is None and failed is True
    else:
        assert failed is False
        assert value == pytest.approx(expected)


def test_normalize_number():
    assert normalize_number(" 1,200 ") == 1200
    assert normalize_number("$3.50") == 3.5
    assert normalize_number("abc") is None


def test_is_correct():
    assert is_correct(72.0, "72")
    assert is_correct("1,200", "1200")
    assert is_correct(0.1 + 0.2, "0.3")   # floating-point rounding is tolerated
    assert not is_correct(71, "72")
    assert not is_correct(None, "72")
