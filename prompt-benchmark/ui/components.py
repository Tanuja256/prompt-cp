"""ui/components.py - reusable pieces: answer cards, live runner, replay lookup, sidebar."""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import streamlit as st

import config
from llm_client import friendly_error, has_api_key
from prompts import build_prompt
from run_experiment import run_one
from ui.data import (cost_usd, fmt_answer, fmt_int, fmt_usd, results, safe_markdown,
                     short_model, tech_label)


def _num(value):
    """None/NaN -> None, else float."""
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


# ---------------------------------------------------------------------------
# Getting answers: saved (replay) or live
# ---------------------------------------------------------------------------
def replay_rows(question_id, models, techniques, examples):
    """Saved benchmark rows for one question -> {(model, technique): row dict}."""
    df = results()
    out = {}
    if df is None:
        return out
    sub = df[(df["question_id"] == question_id) & df["model"].isin(models) & df["technique"].isin(techniques)]
    for _, r in sub.iterrows():
        row = r.to_dict()
        row["source"] = "saved"
        if examples is not None:
            row["prompt"] = build_prompt(r["technique"], r["question"], examples)
        out[(r["model"], r["technique"])] = row
    return out


@st.cache_resource
def _live_cache():
    """Answers already fetched live, shared across reruns: saves API calls on repeat clicks."""
    return {}


def run_live(models, techniques, question, correct_answer, examples, reasoning_effort):
    """
    Call every (model, technique) in parallel. Returns {(model, technique): row dict};
    a failed call gives {"error": "<friendly message>"} instead of a row.
    """
    q = {"question_id": -1, "question": question, "correct_answer": correct_answer}
    cache = _live_cache()
    out, todo = {}, []
    for m in models:
        for t in techniques:
            key = (m, t, question, correct_answer, reasoning_effort, config.TEMPERATURE, config.MAX_TOKENS)
            if key in cache:
                out[(m, t)] = cache[key]
            else:
                todo.append((m, t, key))
    if todo:
        with ThreadPoolExecutor(max_workers=min(8, len(todo))) as pool:
            futures = [(m, t, key, pool.submit(run_one, m, t, q, examples, reasoning_effort))
                       for m, t, key in todo]
            for m, t, key, fut in futures:
                try:
                    row = fut.result()
                    row["source"] = "live"
                    cache[key] = row
                    out[(m, t)] = row
                except Exception as e:   # shown on the card; not cached, so "Run" retries it
                    out[(m, t)] = {"error": friendly_error(e)}
    return out


# ---------------------------------------------------------------------------
# Answer card
# ---------------------------------------------------------------------------
def answer_card(model, technique, row, answer_known=True):
    """One bordered card showing a technique's answer, verdict, cost and details."""
    with st.container(border=True):
        st.markdown(f"**{tech_label(technique)}**")
        if not row:
            st.caption("No saved result for this combination.")
            return
        if row.get("error"):
            st.error(row["error"], icon=":material/error:")
            return

        st.markdown(f"<div style='font-size:2rem;font-weight:700;line-height:1.2'>"
                    f"{fmt_answer(_num(row.get('predicted_answer')))}</div>", unsafe_allow_html=True)

        if row.get("parse_failed"):
            st.badge("No “Final answer” line", icon=":material/warning:", color="orange")
        elif not answer_known:
            st.badge("No answer key", icon=":material/help:", color="gray")
        elif bool(row.get("is_correct")):
            st.badge("Correct", icon=":material/check:", color="green")
        else:
            st.badge(f"Wrong · expected {row.get('correct_answer')}", icon=":material/close:", color="red")

        inp, out, rea = _num(row.get("input_tokens")), _num(row.get("output_tokens")), _num(row.get("reasoning_tokens"))
        visible = None if out is None else max(0, out - (rea or 0))
        cost = cost_usd(model, inp, out) if inp is not None and out is not None else None
        st.caption(
            f"{fmt_int(inp)} in · {fmt_int(visible)} out · {fmt_int(rea)} hidden  \n"
            f"{(_num(row.get('latency')) or 0):.1f}s · {fmt_usd(cost)}"
            + (" · ⚠️ cut off" if str(row.get("finish_reason")) == "length" else "")
        )

        if row.get("prompt"):
            with st.expander("Prompt"):
                st.code(row["prompt"], language="text", wrap_lines=True)
        with st.expander("Response"):
            st.markdown(safe_markdown(row.get("raw_response") or "_(empty)_"))
        reasoning = row.get("reasoning_text")
        if isinstance(reasoning, str) and reasoning.strip():
            with st.expander(f"Hidden reasoning ({fmt_int(rea)} tokens)"):
                st.markdown(safe_markdown(reasoning))


def card_grid(cards, models, techniques, answer_known=True):
    """A row of answer cards per model."""
    for model in models:
        st.markdown(f"##### {short_model(model)}")
        cols = st.columns(len(techniques))
        for col, t in zip(cols, techniques):
            with col:
                answer_card(model, t, cards.get((model, t)), answer_known)


def takeaway(cards, models, techniques, answer_known=True):
    """One plain-English sentence per model summarising the cards."""
    lines = []
    for m in models:
        rows = {t: cards.get((m, t)) for t in techniques}
        rows = {t: r for t, r in rows.items() if r and not r.get("error")}
        if not rows:
            continue
        totals = {t: (_num(r.get("input_tokens")) or 0) + (_num(r.get("output_tokens")) or 0) for t, r in rows.items()}
        cheap, dear = min(totals, key=totals.get), max(totals, key=totals.get)
        ratio = totals[dear] / totals[cheap] if totals[cheap] else 0
        if answer_known:
            right = sum(bool(r.get("is_correct")) for r in rows.values())
            head = f"**{short_model(m)}**: {right} of {len(rows)} correct."
        else:
            answers = {fmt_answer(_num(r.get("predicted_answer"))) for r in rows.values()}
            head = (f"**{short_model(m)}**: all techniques agree ({answers.pop()})." if len(answers) == 1
                    else f"**{short_model(m)}**: techniques disagree ({', '.join(sorted(answers))}).")
        lines.append(f"{head} {tech_label(dear)} used **{ratio:.1f}×** the tokens of {tech_label(cheap)}.")
    if lines:
        st.info("  \n".join(lines), icon=":material/lightbulb:")


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
def sidebar():
    with st.sidebar:
        st.markdown("### Prompt Technique Benchmark")
        st.caption("Does *how you ask* change an LLM's accuracy on math word problems, "
                   "and is it worth the extra tokens?")
        df = results()
        if df is None:
            st.warning("No benchmark results yet. Run `python run_experiment.py`.", icon=":material/info:")
        else:
            st.markdown(
                f"**Data:** {len(df):,} saved answers  \n"
                f"{df['question_id'].nunique()} questions · {df['model'].nunique()} models · "
                f"{df['technique'].nunique()} techniques")
        if has_api_key():
            st.success("Live API: key found", icon=":material/key:")
        else:
            st.info(f"Live API: no key. Saved results still work. "
                    f"Add `{config.API_KEY_ENV_VAR}` to `.env` to run live.", icon=":material/key_off:")
        st.caption("Full write-up: `PROJECT_EXPLAINED.md`")


def empty_state():
    st.info("No benchmark results found in `results/raw_results.csv`.\n\n"
            "Run `python run_experiment.py` and then `python analyze.py`, then refresh this page. "
            "You can still try your own question on the **Compare** page.",
            icon=":material/hourglass_empty:")


def dataset_note(question_id):
    note = config.DATASET_NOTES.get(int(question_id)) if question_id is not None and not pd.isna(question_id) else None
    if note:
        st.warning(f"**Dataset problem:** {note}", icon=":material/report:")
