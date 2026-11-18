"""Questions: browse every benchmark question and see where the techniques disagree."""
import pandas as pd
import streamlit as st

import config
from ui.components import card_grid, dataset_note, empty_state, replay_rows
from ui.data import TECH_SHORT, few_shot_examples, models, results, short_model, techniques

st.title("Questions")
st.caption("Every benchmark question with a ✅/❌ for each model × technique. "
           "Click a row to read all the answers.")

df = results()
if df is None:
    empty_state()
    st.stop()

ms, ts = models(df), techniques(df)
cols = [(m, t) for m in ms for t in ts]

# One row per question, one ✅/❌ column per (model, technique).
wide = df.pivot_table(index="question_id", columns=["model", "technique"], values="is_correct", aggfunc="first")
pf = df.pivot_table(index="question_id", columns=["model", "technique"], values="parse_failed", aggfunc="first")
wide = wide.reindex(columns=pd.MultiIndex.from_tuples(cols))
qinfo = df.drop_duplicates("question_id").set_index("question_id")[["question", "correct_answer"]]

table = pd.DataFrame(index=wide.index)
table["q"] = [f"q{i}" for i in wide.index]
table["Question"] = qinfo.loc[wide.index, "question"].values
table["Answer"] = qinfo.loc[wide.index, "correct_answer"].astype(str).values
score = wide.sum(axis=1).astype(int)
total = wide.notna().sum(axis=1)
table["Score"] = [f"{s}/{n}" for s, n in zip(score, total)]
for m, t in cols:
    col = wide[(m, t)]
    table[f"{short_model(m).replace('gpt-oss-', '')} {TECH_SHORT.get(t, t)}"] = [
        "" if pd.isna(v) else ("✅" if v else "❌") for v in col]
table["Note"] = ["⚠️ " + config.DATASET_NOTES[i].split(":")[0] if i in config.DATASET_NOTES else ""
                 for i in wide.index]

# --- Filters ---------------------------------------------------------------
ALL, DISAGREE, WRONG_ALL, SOME_WRONG, PARSE = (
    "All", "Techniques disagree", "Wrong everywhere", "Any wrong", "Parse failures")
f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
with f1:
    view = st.segmented_control("Show", [ALL, DISAGREE, SOME_WRONG, WRONG_ALL, PARSE], default=ALL,
                                key="q_filter") or ALL
with f2:
    search = st.text_input("Search question text", key="q_search", placeholder="e.g. apples")

mask = pd.Series(True, index=table.index)
if view == DISAGREE:
    mask = (score > 0) & (score < total)
elif view == WRONG_ALL:
    mask = score == 0
elif view == SOME_WRONG:
    mask = score < total
elif view == PARSE:
    mask = pf.reindex(index=table.index).fillna(False).astype(bool).any(axis=1)
if search.strip():
    mask &= table["Question"].str.contains(search.strip(), case=False, regex=False)
shown = table[mask]

st.caption(f"{len(shown)} of {len(table)} questions")
event = st.dataframe(
    shown, hide_index=True, width="stretch", height=420, on_select="rerun", selection_mode="single-row",
    key="q_table",
    column_config={"Question": st.column_config.TextColumn(width="large"),
                   "q": st.column_config.TextColumn(width="small")})

# --- Detail ----------------------------------------------------------------
selected = event.selection.rows if event and event.selection else []
if not selected:
    st.info("Select a row (click the box at its left edge) to see every answer for that question.",
            icon=":material/touch_app:")
    st.stop()

qid = int(shown.index[selected[0]])
st.divider()
st.subheader(f"q{qid}")
with st.container(border=True):
    st.markdown(qinfo.loc[qid, "question"].replace("$", r"\$"))
    st.markdown(f"**Correct answer (answer key):** {qinfo.loc[qid, 'correct_answer']}")
dataset_note(qid)
cards = replay_rows(qid, ms, ts, few_shot_examples())
card_grid(cards, ms, ts)
if st.button("Open this question on the Compare page", icon=":material/compare_arrows:"):
    st.session_state.cmp_qid = qid
    st.session_state.cmp_source = "Benchmark question"
    st.switch_page("views/compare.py")
