"""
ui/data.py - load and cache everything the app shows.

Caches are keyed by the file's modification time, so after you run
run_experiment.py / analyze.py again the app picks up the new files on refresh.
"""
import os

import pandas as pd
import streamlit as st

import analyze
import config

TECH_LABELS = {
    "zero_shot": "Zero-shot",
    "few_shot": "Few-shot",
    "cot": "Chain-of-thought",
    "few_shot_cot": "Few-shot CoT",
    "self_consistency": "Self-consistency",
}
TECH_SHORT = {
    "zero_shot": "Zero", "few_shot": "Few", "cot": "CoT",
    "few_shot_cot": "Few+CoT", "self_consistency": "SC",
}
TECH_BLURB = {
    "zero_shot": "Just the question. No examples, no working shown.",
    "few_shot": "5 solved examples (question + answer only), then the question.",
    "cot": "The question, plus “let's think step by step”.",
    "few_shot_cot": "5 examples with full step-by-step working, then the question.",
    "self_consistency": "CoT 5 times at temperature 0.7, then a majority vote.",
}
MAIN_TECHNIQUES = ["zero_shot", "few_shot", "cot", "few_shot_cot"]
MODEL_COLORS = ["#2a78d6", "#eb6834", "#1a9e77", "#8f5bd6"]


def short_model(model):
    """'openai/gpt-oss-120b' -> 'gpt-oss-120b'."""
    return str(model).split("/")[-1]


def tech_label(technique):
    return TECH_LABELS.get(technique, technique)


def model_color(model, models):
    i = list(models).index(model) if model in list(models) else 0
    return MODEL_COLORS[i % len(MODEL_COLORS)]


def _mtime(path):
    return os.path.getmtime(path) if os.path.exists(path) else 0.0


# ---------------------------------------------------------------------------
# Benchmark results
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading benchmark results…")
def _load_results(path, mtime):
    df = pd.read_csv(path)
    df["is_correct"] = df["is_correct"].astype(bool)
    df["parse_failed"] = df["parse_failed"].astype(bool)
    df["question_id"] = df["question_id"].astype(int)
    for col in ("raw_response", "reasoning_text", "finish_reason"):
        if col not in df:
            df[col] = None
    return analyze.add_lenient(df)


def results():
    """All benchmark rows as a DataFrame, or None if no run has been saved yet."""
    path = config.RESULTS_CSV
    if not os.path.exists(path):
        return None
    df = _load_results(path, _mtime(path))
    return df if len(df) else None


def models(df):
    return analyze.ordered(df, "model", config.MODELS)


def techniques(df):
    return analyze.ordered(df, "technique", config.TECHNIQUES + ["self_consistency"])


@st.cache_data(show_spinner=False)
def _summary(path, mtime):
    return analyze.summary_table(_load_results(path, mtime))


def summary():
    path = config.RESULTS_CSV
    return _summary(path, _mtime(path)) if os.path.exists(path) else None


@st.cache_data(show_spinner=False)
def _significance(path, mtime):
    df = _load_results(path, mtime)
    return analyze.significance_tests(df, models(df), techniques(df))


def significance():
    path = config.RESULTS_CSV
    return _significance(path, _mtime(path)) if os.path.exists(path) else None


@st.cache_data(show_spinner=False)
def _questions(path, mtime):
    df = _load_results(path, mtime)
    return (df[["question_id", "question", "correct_answer"]]
            .drop_duplicates("question_id").sort_values("question_id").reset_index(drop=True))


def questions():
    """One row per benchmark question: question_id, question, correct_answer."""
    path = config.RESULTS_CSV
    return _questions(path, _mtime(path)) if os.path.exists(path) else None


# ---------------------------------------------------------------------------
# Few-shot examples (needed to rebuild prompts)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading few-shot examples…")
def few_shot_examples():
    """The 5 few-shot examples, or None if they can't be loaded (e.g. offline, no cache)."""
    from data_loader import load_few_shot_pool_cached
    try:
        return load_few_shot_pool_cached()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Error analysis sheet
# ---------------------------------------------------------------------------
def error_sheet():
    path = config.ERROR_ANALYSIS_CSV
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    df["manual_tag"] = df["manual_tag"].fillna("").astype(str)
    return df


def save_error_sheet(df):
    df.to_csv(config.ERROR_ANALYSIS_CSV, index=False)


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def fmt_answer(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    return f"{float(value):,.6g}"


def fmt_int(value):
    if value is None or pd.isna(value):
        return "—"
    return f"{int(round(float(value))):,}"


def fmt_usd(value, digits=5):
    if value is None or pd.isna(value):
        return "—"
    return f"${value:.{digits}f}"


def cost_usd(model, input_tokens, output_tokens):
    return analyze.avg_cost_usd(model, input_tokens, output_tokens)


def safe_markdown(text):
    """Escape $ so currency like '$5 and $10' is not rendered as maths."""
    return str(text).replace("$", r"\$")
