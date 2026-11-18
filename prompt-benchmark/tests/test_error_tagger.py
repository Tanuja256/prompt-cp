"""Tests for the arithmetic check used by the error tagger in analyze.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analyze import has_arithmetic_error  # noqa: E402


def test_correct_steps_are_not_flagged():
    assert not has_arithmetic_error("750 + 430 + 300 + 700 = 2180.")   # chained sum
    assert not has_arithmetic_error("$430 + $320 = $750")
    assert not has_arithmetic_error("1,200 / 4 = 300 and 3 x 5 = 15")
    assert not has_arithmetic_error("2 + 3 * 4 = 14")                  # precedence


def test_wrong_steps_are_flagged():
    assert has_arithmetic_error("12 * 4 = 46")
    assert has_arithmetic_error("100 + 50 + 25 = 165")


def test_no_arithmetic():
    assert not has_arithmetic_error("Final answer: 42")
