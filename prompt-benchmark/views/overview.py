"""Overview: the headline result, findings and how the experiment works."""
import streamlit as st

import config
from ui import charts
from ui.components import empty_state
from ui.data import (MAIN_TECHNIQUES, TECH_BLURB, models, results, short_model, significance,
                     summary, tech_label, techniques)

st.title("Does the way you ask change the answer?")
st.markdown(
    "We gave the same **GSM8K grade-school math problems** to two AI models using **four prompting "
    "techniques**, and measured accuracy, cost in tokens and speed. The surprise: with these models, "
    "the simplest prompt was as good as any of the clever ones, and much cheaper."
)

df = results()
if df is None:
    empty_state()
    st.stop()

s, sig = summary(), significance()
ms, ts = models(df), techniques(df)

# --- Headline numbers ------------------------------------------------------
best = s.loc[s["accuracy"].idxmax()]
spread = (s["accuracy"].max() - s["accuracy"].min()) * 100
zs = s[s["technique"] == "zero_shot"]["avg_input_tokens"].mean()
fsc = s[s["technique"] == "few_shot_cot"]["avg_input_tokens"].mean()
n_sig, n_pairs = int(sig["significant"].sum()), len(sig)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Best accuracy", f"{best['accuracy']:.1%}", help="Highest accuracy of any model × technique.",
          border=True)
c2.metric("Gap, best to worst", f"{spread:.1f} pts", help="Across all models and techniques.", border=True)
if zs == zs and fsc == fsc and zs:
    c3.metric("Prompt size, few-shot CoT", f"{fsc / zs:.1f}×", help="Average input tokens vs zero-shot.",
              border=True)
else:
    c3.metric("Questions", f"{df['question_id'].nunique()}", border=True)
c4.metric("Significant differences", f"{n_sig} of {n_pairs}",
          help="Technique pairs whose accuracy differs at p < 0.05 (exact McNemar test, per model).",
          border=True)

# --- Chart + findings ------------------------------------------------------
left, right = st.columns([3, 2], gap="large")
with left:
    st.plotly_chart(charts.accuracy_bars(s, ms, ts, zoom=True), width="stretch")
    st.caption("Error bars are 95% confidence intervals. They all overlap: the differences are within noise.")
with right:
    st.subheader("What we found")
    zero = s[s["technique"] == "zero_shot"].set_index("model")["accuracy"]
    beaten = [m for m in ms if (s[(s["model"] == m) & (s["technique"] != "zero_shot")]["accuracy"]
                                > zero.get(m, 1)).any()]
    st.markdown(
        f"1. **{'No technique beat zero-shot.' if not beaten else 'Gains over zero-shot were tiny.'}** "
        f"All results are within {spread:.1f} points, and {n_sig} of {n_pairs} technique pairs differ "
        "significantly.\n"
        f"2. **Fancier prompts cost more.** Few-shot CoT sends about {fsc / zs:.1f}× the input tokens "
        "of zero-shot, for equal or lower accuracy.\n"
        "3. **Why:** these are *reasoning models*. They think privately before answering "
        f"(~{s['avg_reasoning_tokens'].mean():.0f} hidden tokens per question), so even a zero-shot "
        "prompt already gets “step by step” thinking for free.\n"
        "4. **The small model sometimes ignores the answer format.** Counting bare numbers as answers "
        "closes most of its gap (see *Results → Accuracy*).\n"
        "5. **Some errors are the dataset's fault.** Two questions have a wrong or ambiguous answer key "
        "(see *Questions → Wrong everywhere*)."
    )

st.divider()

# --- How it works ----------------------------------------------------------
st.subheader("How the experiment works")
steps = [
    (":material/database:", "Load data", f"{df['question_id'].nunique()} test questions from GSM8K, "
     f"plus {config.N_FEW_SHOT} solved examples from the separate training set."),
    (":material/edit_note:", "Build prompts", "Each technique wraps the question differently. All end "
     "with “Final answer: <number>”."),
    (":material/cloud:", "Ask the models", f"{', '.join(short_model(m) for m in ms)} on Groq, "
     "temperature 0."),
    (":material/rule:", "Grade", "Pull the number after “Final answer:” and compare it with the answer key."),
    (":material/analytics:", "Analyse", "Accuracy with confidence intervals, paired significance tests, "
     "token cost, error types."),
]
for col, (icon, title, text) in zip(st.columns(len(steps)), steps):
    with col.container(border=True):
        st.markdown(f"{icon} **{title}**")
        st.caption(text)

st.subheader("The four techniques")
for col, t in zip(st.columns(4), MAIN_TECHNIQUES):
    with col.container(border=True):
        st.markdown(f"**{tech_label(t)}**")
        st.caption(TECH_BLURB[t])

st.page_link("views/compare.py", label="Try it: compare all four on one question",
             icon=":material/arrow_forward:")
