"""Error analysis: why answers were wrong. Auto tags plus your own hand-written tags."""
import pandas as pd
import streamlit as st

import config
from ui import charts
from ui.data import error_sheet, safe_markdown, save_error_sheet, short_model, tech_label

st.title("Error analysis")
st.caption("A sample of wrong answers from each model. The rule-based **auto tag** is a first guess; "
           "add your own **manual tag** after reading the response, then save.")

errors = error_sheet()
if errors is None:
    st.info("No `results/error_analysis.csv` yet. Run `python analyze.py` to create it, then refresh.",
            icon=":material/hourglass_empty:")
    st.stop()
if errors.empty:
    st.success("No wrong answers to analyse.")
    st.stop()

n_manual = int((errors["manual_tag"].str.strip() != "").sum())
c1, c2, c3 = st.columns(3)
c1.metric("Wrong answers sampled", len(errors), border=True)
c2.metric("Tagged by hand", f"{n_manual} of {len(errors)}", border=True)
c3.metric("Auto tag “unclear”", int((errors["auto_tag"] == "unclear (needs manual)").sum()), border=True)

left, right = st.columns(2, gap="large")
with left:
    st.markdown("**Auto tags**")
    st.plotly_chart(charts.tag_counts(errors, "auto_tag"), width="stretch")
with right:
    st.markdown("**Manual tags**")
    if n_manual:
        st.plotly_chart(charts.tag_counts(errors, "manual_tag"), width="stretch")
    else:
        st.caption("None yet. Tag some rows below.")

# --- Read a response -------------------------------------------------------
st.subheader("Read a wrong answer")
labels = [f"q{r.question_id} · {short_model(r.model)} · {tech_label(r.technique)} · "
          f"expected {r.correct_answer}, got {r.predicted_answer if pd.notna(r.predicted_answer) else '—'}"
          for r in errors.itertuples()]
pick = st.selectbox("Wrong answer", range(len(errors)), format_func=lambda i: labels[i], key="err_pick")
r = errors.iloc[pick]
with st.container(border=True):
    st.markdown(f"**Question:** {safe_markdown(r.question)}")
    st.markdown(f"**Auto tag:** {r.auto_tag}")
    if int(r.question_id) in config.DATASET_NOTES:
        st.warning(config.DATASET_NOTES[int(r.question_id)], icon=":material/report:")
    st.markdown("**Response:**")
    st.markdown(safe_markdown(r.raw_response if pd.notna(r.raw_response) else "_(empty)_"))

# --- Tag -------------------------------------------------------------------
st.subheader("Tag errors")
st.caption("Choose a manual tag for each row, then press Save. Tags are kept when you re-run "
           "`analyze.py`.")
options = list(dict.fromkeys([""] + config.ERROR_TAGS + sorted(set(errors["manual_tag"]) - {""})))
view = errors[["model", "technique", "question_id", "correct_answer", "predicted_answer", "auto_tag",
               "manual_tag"]].copy()
view["model"] = view["model"].map(short_model)
view["technique"] = view["technique"].map(tech_label)
edited = st.data_editor(
    view, hide_index=True, width="stretch", key="err_editor",
    disabled=["model", "technique", "question_id", "correct_answer", "predicted_answer", "auto_tag"],
    column_config={
        "question_id": st.column_config.NumberColumn("q", format="%d"),
        "correct_answer": "Expected", "predicted_answer": "Got", "auto_tag": "Auto tag",
        "manual_tag": st.column_config.SelectboxColumn("Manual tag", options=options, width="medium"),
    })

changed = int((edited["manual_tag"].fillna("") != errors["manual_tag"]).sum())
if st.button(f"Save {changed} change{'s' if changed != 1 else ''}" if changed else "Saved",
             type="primary", disabled=not changed, icon=":material/save:"):
    out = errors.copy()
    out["manual_tag"] = edited["manual_tag"].fillna("").values
    save_error_sheet(out)
    st.session_state.err_saved = changed
    st.rerun()
if st.session_state.pop("err_saved", None):
    st.toast("Manual tags saved to results/error_analysis.csv", icon=":material/check:")
