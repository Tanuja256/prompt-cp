"""Compare: one question through every technique, side by side (saved or live)."""
import random

import streamlit as st

import config
from llm_client import has_api_key
from parser import normalize_number
from ui import charts
from ui.components import card_grid, dataset_note, replay_rows, run_live, takeaway
from ui.data import MAIN_TECHNIQUES, few_shot_examples, models, questions, results, short_model

st.title("Compare techniques")
st.caption("Send one question through all four prompting techniques and see the answers, "
           "correctness and token cost side by side.")

df = results()
qs = questions()
examples = few_shot_examples()
key_ok = has_api_key()
all_models = models(df) if df is not None else list(config.MODELS)

SAVED, LIVE = "Saved benchmark run", "Run live now"
BENCH, OWN = "Benchmark question", "Your own question"

# --- Question --------------------------------------------------------------
sources = [BENCH, OWN] if qs is not None else [OWN]
source = st.segmented_control("Question", sources, default=sources[0], key="cmp_source") or sources[0]

question_id, question, correct = None, "", None
if source == BENCH:
    ids = qs["question_id"].tolist()
    if "cmp_qid" not in st.session_state or st.session_state.cmp_qid not in ids:
        st.session_state.cmp_qid = ids[0]
    text_by_id = dict(zip(qs["question_id"], qs["question"]))

    def _random_question():
        st.session_state.cmp_qid = random.choice(ids)

    pick, rnd = st.columns([6, 1], vertical_alignment="bottom")
    pick.selectbox("Pick a question", ids, key="cmp_qid",
                   format_func=lambda i: f"q{i} · {text_by_id[i][:90]}{'…' if len(text_by_id[i]) > 90 else ''}")
    rnd.button("Random", icon=":material/casino:", on_click=_random_question, width="stretch")
    row = qs[qs["question_id"] == st.session_state.cmp_qid].iloc[0]
    question_id, question, correct = int(row["question_id"]), row["question"], str(row["correct_answer"])
else:
    question = st.text_area("Your math word problem", key="cmp_own_q", height=100, placeholder=(
        "A baker makes 24 muffins and sells them in boxes of 4. Each box costs $3. "
        "How much money does she make if she sells every box?"))
    correct_in = st.text_input("Correct answer (optional)", key="cmp_own_a",
                               help="If you give it, each card shows whether the answer was right.")
    correct = correct_in.strip() if correct_in.strip() and normalize_number(correct_in) is not None else None
    if correct_in.strip() and correct is None:
        st.warning("The correct answer should be a number.")

# --- Settings --------------------------------------------------------------
modes = [SAVED, LIVE] if source == BENCH else [LIVE]
c1, c2, c3 = st.columns([2, 3, 2])
with c1:
    mode = st.segmented_control("Answers from", modes, default=modes[0], key=f"cmp_mode_{source}") or modes[0]
with c2:
    chosen = st.pills("Models", all_models, default=all_models, selection_mode="multi",
                      format_func=short_model, key="cmp_models") or []
with c3:
    if mode == LIVE:
        efforts = ["low", "medium", "high"]
        effort = st.segmented_control(
            "Reasoning effort", efforts, key="cmp_effort",
            default=config.REASONING_EFFORT if config.REASONING_EFFORT in efforts else "low",
            help="How much the model thinks privately before answering. The benchmark used "
                 f"“{config.REASONING_EFFORT}”. Raise it and watch the hidden-token count grow.") or "low"
    else:
        effort = config.REASONING_EFFORT
        st.caption(f"Reasoning effort: **{effort}** (as in the benchmark run)")

chosen = [m for m in all_models if m in chosen]
if not chosen:
    st.info("Pick at least one model.")
    st.stop()

if question_id is not None:
    with st.container(border=True):
        st.markdown(f"**q{question_id}** · Correct answer: **{correct}**")
        st.markdown(question.replace("$", r"\$"))
    dataset_note(question_id)

# --- Get answers -----------------------------------------------------------
cards, ready = {}, False
if mode == SAVED:
    cards = replay_rows(question_id, chosen, MAIN_TECHNIQUES, examples)
    ready = True
    if examples is None:
        st.caption("Prompts can't be shown: few-shot examples couldn't be loaded.")
else:
    needs_examples = examples is None
    if not key_ok:
        st.warning(f"Live mode needs an API key. Add `{config.API_KEY_ENV_VAR}=...` to the `.env` file "
                   "in the project folder and restart the app.", icon=":material/key_off:")
    elif needs_examples:
        st.warning("Few-shot examples couldn't be loaded (no internet and no cache), so live runs are "
                   "unavailable.", icon=":material/cloud_off:")
    n_calls = len(chosen) * len(MAIN_TECHNIQUES)
    run_key = (question.strip(), correct, tuple(chosen), effort)
    clicked = st.button(f"Run {n_calls} calls", type="primary", icon=":material/play_arrow:",
                        disabled=not key_ok or needs_examples or not question.strip())
    if clicked:
        with st.spinner(f"Asking {', '.join(short_model(m) for m in chosen)} with 4 techniques in parallel…"):
            st.session_state.cmp_live = {"key": run_key,
                                         "cards": run_live(chosen, MAIN_TECHNIQUES, question.strip(),
                                                           correct, examples, effort)}
    saved = st.session_state.get("cmp_live")
    if saved and saved["key"] == run_key:
        cards, ready = saved["cards"], True
    elif not clicked:
        st.caption("Results appear here after you press Run. Repeat runs of the same question and "
                   "settings are served from memory, so they cost nothing.")

# --- Show ------------------------------------------------------------------
if ready:
    if not cards:
        st.info("No saved results for this question and model selection.")
        st.stop()
    answer_known = correct is not None
    takeaway(cards, chosen, MAIN_TECHNIQUES, answer_known)
    card_grid(cards, chosen, MAIN_TECHNIQUES, answer_known)
    ok = {k: v for k, v in cards.items() if v and not v.get("error")}
    if ok:
        st.subheader("Where the tokens go")
        st.caption("Input = the prompt you send. Hidden reasoning = the model's private thinking "
                   "(billed as output). Visible answer = the text you see.")
        st.plotly_chart(charts.token_breakdown(ok, chosen, MAIN_TECHNIQUES), width="stretch")
