"""Tests for the statistics, LaTeX arithmetic check, lenient parser, manual-tag merge and resume logic."""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyze  # noqa: E402
import run_experiment as rx  # noqa: E402
from parser import extract_answer_lenient  # noqa: E402


# --- statistics -------------------------------------------------------------
def test_wilson_interval_contains_p_and_stays_in_range():
    lo, hi = analyze.wilson_interval(145, 150)
    assert 0 <= lo < 145 / 150 < hi <= 1
    assert analyze.wilson_interval(0, 0) == (0.0, 0.0)
    lo, hi = analyze.wilson_interval(150, 150)
    assert hi == pytest.approx(1.0) and lo > 0.9


def test_mcnemar_exact():
    assert analyze.mcnemar_exact(0, 0) == 1.0
    assert analyze.mcnemar_exact(3, 0) == pytest.approx(0.25)     # 2 * (1/8)
    assert analyze.mcnemar_exact(10, 0) == pytest.approx(2 / 1024)
    assert analyze.mcnemar_exact(4, 5) == 1.0
    assert analyze.mcnemar_exact(2, 7) == analyze.mcnemar_exact(7, 2)


def test_significance_tests_counts_disagreements():
    rows = []
    for q in range(10):
        rows.append({"model": "m", "technique": "a", "question_id": q, "is_correct": True})
        rows.append({"model": "m", "technique": "b", "question_id": q, "is_correct": q < 7})
    sig = analyze.significance_tests(pd.DataFrame(rows), ["m"], ["a", "b"])
    r = sig.iloc[0]
    assert (r.only_a_correct, r.only_b_correct, r.n) == (3, 0, 10)
    assert r.p_value == pytest.approx(0.25) and not r.significant


# --- arithmetic checker -----------------------------------------------------
@pytest.mark.parametrize("text, wrong", [
    (r"\(2 \times 3 = 7\)", True),
    (r"\(2 \times 3 = 6\)", False),
    (r"\(\frac{1}{2}\times 2 = 1\)", False),
    (r"\(\dfrac{10}{4} = 3\)", True),
    (r"\(3 \cdot 4 = 12\)", False),
    (r"\(12 \div 4 = 4\)", True),
    (r"\(1{,}200 + 300 = 1{,}500\)", False),
])
def test_latex_arithmetic(text, wrong):
    assert analyze.has_arithmetic_error(text) is wrong


# --- lenient parser ---------------------------------------------------------
@pytest.mark.parametrize("text, expected", [
    ("Final answer: 42", 42),
    ("42", 42),
    ("The total is $1,250.", 1250),
    ("First 3, then 7", 7),
    ("no numbers here", None),
    ("", None),
])
def test_extract_answer_lenient(text, expected):
    assert extract_answer_lenient(text) == expected


# --- manual tags survive re-analysis ----------------------------------------
def _wrong_rows(n):
    return pd.DataFrame({
        "model": ["m"] * n, "technique": ["cot"] * n, "question_id": list(range(n)),
        "question": ["q"] * n, "correct_answer": ["1"] * n, "predicted_answer": [2.0] * n,
        "raw_response": ["Final answer: 2"] * n, "is_correct": [False] * n,
        "parse_failed": [False] * n, "output_tokens": [10] * n,
    })


def test_manual_tags_are_kept(tmp_path):
    df = _wrong_rows(30)
    first = analyze.error_analysis(df, ["m"], n_per_model=5)
    tagged_q = int(first.iloc[0]["question_id"])
    first.loc[first.index[0], "manual_tag"] = "calculation mistake"
    path = tmp_path / "errors.csv"
    first.to_csv(path, index=False)

    again = analyze.error_analysis(df, ["m"], n_per_model=5, manual_tags=analyze.load_manual_tags(str(path)))
    row = again[again["question_id"] == tagged_q]
    assert row["manual_tag"].tolist() == ["calculation mistake"]


def test_tagged_rows_kept_even_if_not_resampled(tmp_path):
    df = _wrong_rows(30)
    sample = set(analyze.error_analysis(df, ["m"], n_per_model=5)["question_id"])
    outside = next(q for q in range(30) if q not in sample)
    tags = {("m", "cot", outside): "other"}
    again = analyze.error_analysis(df, ["m"], n_per_model=5, manual_tags=tags)
    assert outside in set(again["question_id"])
    assert len(again) == 6


# --- resume / settings fingerprint ------------------------------------------
def test_settings_hash_changes_with_prompt_and_effort():
    h = rx.settings_hash("p", "cot", "low")
    assert h == rx.settings_hash("p", "cot", "low")
    assert h != rx.settings_hash("p2", "cot", "low")
    assert h != rx.settings_hash("p", "cot", "high")


def test_plan_jobs_skips_done_and_flags_stale():
    examples = [{"question": "Q", "answer": "1", "reasoning": "R\nFinal answer: 1"}]
    qs = [{"question_id": i, "question": f"question {i}", "correct_answer": "1"} for i in range(3)]
    prompt0 = rx.build_prompt("cot", "question 0", examples)
    done = {
        ("m", "cot", 0): rx.settings_hash(prompt0, "cot"),   # same settings -> skip
        ("m", "cot", 1): None,                                 # legacy row -> skip
        ("m", "cot", 2): "different",                          # stale
    }
    jobs, stale = rx.plan_jobs(["m"], ["cot"], qs, examples, done)
    assert stale == [("m", "cot", 2)]
    assert [j[2]["question_id"] for j in jobs] == [2]


def test_ensure_schema_upgrades_old_csv(tmp_path):
    old_cols = rx.COLUMNS[:13]
    path = tmp_path / "r.csv"
    pd.DataFrame([dict.fromkeys(old_cols, 1)]).to_csv(path, index=False)
    rx.ensure_schema(str(path))
    assert pd.read_csv(path, nrows=0).columns.tolist() == rx.COLUMNS
    assert os.path.exists(str(path) + ".bak")
    rx.append_rows([dict.fromkeys(rx.COLUMNS, 2)], str(path))
    assert len(pd.read_csv(path)) == 2
