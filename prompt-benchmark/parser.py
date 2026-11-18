"""
parser.py - pull the final numeric answer out of a model response.

We look for "Final answer:" followed by a number. The regex tolerates:
  - any capitalisation               "FINAL ANSWER: 5"
  - markdown bold                    "**Final answer:** 5"
  - the word "is" instead of ":"     "Final answer is 5"
  - LaTeX boxes                      "Final answer: \\boxed{5}"
  - $ signs, commas, decimals        "Final answer: $1,234.50"
  - negatives                        "Final answer: -7"
  - trailing periods / units         "Final answer: 18 dollars."
If the model writes "Final answer" several times, we take the LAST one.
"""
import re

import config

ANSWER_RE = re.compile(
    r"final\s+answer"           # the words "final answer"
    r"[\s*_]*"                  # optional markdown (** or __) and spaces
    r"(?:is)?"                  # optional "is"
    r"\s*[:=]?"                 # optional ":" or "="
    r"[\s*_]*"                  # more optional markdown / spaces / newlines
    r"(?:\\boxed\{)?\s*"        # optional LaTeX \boxed{
    r"(-?\s*\$?\s*-?[\d,]*\.?\d+)",  # THE NUMBER (captured)
    re.IGNORECASE,
)


def normalize_number(text):
    """
    Convert a number string to float. Removes $, commas and spaces.
    Returns None if it isn't a valid number.
      "$1,234.50" -> 1234.5     "-$5" -> -5.0     "abc" -> None
    """
    if text is None:
        return None
    cleaned = str(text).replace("$", "").replace(",", "").replace(" ", "").strip()
    cleaned = cleaned.rstrip(".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_answer(response):
    """
    Return (predicted_answer_as_float_or_None, parse_failed_bool).
    """
    if not response:
        return None, True
    matches = ANSWER_RE.findall(response)
    if not matches:
        return None, True
    value = normalize_number(matches[-1])   # last occurrence wins
    return value, value is None


# Any number in free text, e.g. "-7", "$1,234.50", "18".
NUMBER_RE = re.compile(r"-?\$?\d[\d,]*(?:\.\d+)?")


def extract_answer_lenient(response):
    """
    Like extract_answer, but if there is no "Final answer:" line, fall back to
    the LAST number in the response. Used only for the secondary "lenient
    accuracy" metric, which separates formatting slips from maths mistakes.
    Returns the number as a float, or None.
    """
    value, failed = extract_answer(response)
    if not failed:
        return value
    if not response:
        return None
    numbers = NUMBER_RE.findall(str(response))
    return normalize_number(numbers[-1]) if numbers else None


def is_correct(predicted, correct, tol=config.TOLERANCE):
    """Compare two answers as floats with a small tolerance."""
    p, c = normalize_number(predicted), normalize_number(correct)
    if p is None or c is None:
        return False
    return abs(p - c) < tol
