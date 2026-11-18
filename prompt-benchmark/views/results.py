"""Results: interactive charts and every table from the analysis."""
import pandas as pd
import streamlit as st

import config
from ui import charts
from ui.components import empty_state
from ui.data import (fmt_usd, models, results, short_model, significance, summary, tech_label,
                     techniques)

st.title("Results")

df = results()
if df is None:
    empty_state()
    st.stop()

s, sig = summary(), significance()
all_models, ts = models(df), techniques(df)
chosen = st.pills("Models", all_models, default=all_models, selection_mode="multi",
                  format_func=short_model, key="res_models") or all_models
chosen = [m for m in all_models if m in chosen]
s = s[s["model"].isin(chosen)]
st.caption(f"{df['question_id'].nunique()} questions per model × technique · temperature "
           f"{config.TEMPERATURE} · reasoning effort “{config.REASONING_EFFORT}”")


def by_technique(value, fmt):
    """Rows = technique, columns = model, formatted as text."""
    t = s.pivot(index="technique", columns="model", values=value).reindex(index=ts, columns=chosen)
    t.index = [tech_label(i) for i in t.index]
    t.columns = [short_model(c) for c in t.columns]
    return t.apply(lambda col: col.map(lambda v: "—" if pd.isna(v) else fmt(v)))


tab_acc, tab_cost, tab_sig, tab_parse, tab_dl = st.tabs(
    ["Accuracy", "Cost & speed", "Significance", "Parse failures", "Download"])

# --- Accuracy --------------------------------------------------------------
with tab_acc:
    zoom = st.toggle("Zoom in on the top of the scale", value=False,
                     help="Off: the honest 0–100% axis. On: makes small gaps visible (and look bigger).")
    st.plotly_chart(charts.accuracy_bars(s, chosen, ts, zoom=zoom), width="stretch")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Accuracy with 95% confidence interval**")
        ci = s.assign(txt=s.apply(lambda r: f"{r.accuracy:.1%}  [{r.ci_low:.1%} – {r.ci_high:.1%}]", axis=1))
        t = ci.pivot(index="technique", columns="model", values="txt").reindex(index=ts, columns=chosen)
        t.index = [tech_label(i) for i in t.index]
        t.columns = [short_model(c) for c in t.columns]
        st.dataframe(t, width="stretch")
        st.caption("If two intervals overlap a lot, the difference may just be luck.")
    with right:
        st.markdown("**Strict vs lenient accuracy**")
        rows = []
        for _, r in s.iterrows():
            rows.append({"Technique": tech_label(r.technique), "Model": short_model(r.model),
                         "Strict": f"{r.accuracy:.1%}", "Lenient": f"{r.lenient_accuracy:.1%}",
                         "Difference": f"{(r.lenient_accuracy - r.accuracy) * 100:+.1f} pts"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Lenient accepts the last number in the reply when the model forgot the "
                   "“Final answer:” line. A gap means formatting slips, not maths mistakes.")

# --- Cost ------------------------------------------------------------------
with tab_cost:
    st.plotly_chart(charts.accuracy_vs_tokens(s, chosen, ts), width="stretch")
    st.caption("Further right = more output tokens (slower, pricier). Higher = more accurate. "
               "If extra tokens bought accuracy, points would climb to the right.")
    cost = s.copy()
    cost["Technique"] = cost["technique"].map(tech_label)
    cost["Model"] = cost["model"].map(short_model)
    cost["$ per 1,000 questions"] = cost["avg_cost_usd"] * 1000
    show = cost[["Technique", "Model", "avg_input_tokens", "avg_output_tokens", "avg_reasoning_tokens",
                 "avg_latency_s", "avg_cost_usd", "$ per 1,000 questions"]]
    st.dataframe(
        show, hide_index=True, width="stretch",
        column_config={
            "avg_input_tokens": st.column_config.NumberColumn("Input tokens", format="%.0f"),
            "avg_output_tokens": st.column_config.NumberColumn("Output tokens", format="%.0f",
                                                               help="Includes hidden reasoning."),
            "avg_reasoning_tokens": st.column_config.NumberColumn("Hidden reasoning", format="%.0f"),
            "avg_latency_s": st.column_config.NumberColumn("Latency (s)", format="%.2f"),
            "avg_cost_usd": st.column_config.NumberColumn("$ per question", format="$%.6f"),
            "$ per 1,000 questions": st.column_config.NumberColumn(format="$%.3f"),
        })
    st.caption("Averages per question. Costs are estimates from `PRICES_PER_MILLION` in config.py; "
               "check current Groq prices before quoting them.")

# --- Significance ----------------------------------------------------------
with tab_sig:
    st.markdown(
        "Every technique answered **the same questions**, so we can compare them pair by pair. "
        "The **exact McNemar test** only looks at questions where the two techniques *disagreed*: "
        "if one technique wins most of those, the difference is probably real. "
        "**p < 0.05** is the usual bar for “probably not luck”.")
    sg = sig[sig["model"].isin(chosen)].copy()
    n_sig = int(sg["significant"].sum())
    (st.success if n_sig == 0 else st.warning)(
        f"{n_sig} of {len(sg)} technique pairs differ significantly (p < 0.05).",
        icon=":material/functions:")
    sg["Model"] = sg["model"].map(short_model)
    sg["Pair"] = sg["technique_a"].map(tech_label) + "  vs  " + sg["technique_b"].map(tech_label)
    st.dataframe(
        sg[["Model", "Pair", "accuracy_a", "accuracy_b", "only_a_correct", "only_b_correct", "p_value",
            "significant"]],
        hide_index=True, width="stretch",
        column_config={
            "accuracy_a": st.column_config.NumberColumn("Accuracy A", format="percent"),
            "accuracy_b": st.column_config.NumberColumn("Accuracy B", format="percent"),
            "only_a_correct": st.column_config.NumberColumn("Only A right"),
            "only_b_correct": st.column_config.NumberColumn("Only B right"),
            "p_value": st.column_config.NumberColumn("p-value", format="%.3f"),
            "significant": st.column_config.CheckboxColumn("p < 0.05"),
        })
    st.caption(f"{len(sg)} tests without correction for multiple comparisons, so a single p just "
               "under 0.05 should be treated with caution.")

# --- Parse failures --------------------------------------------------------
with tab_parse:
    st.markdown("How often the reply had no readable “Final answer: <number>” line.")
    st.dataframe(by_technique("parse_fail_rate", lambda v: f"{v:.1%}"), width="stretch")
    fails = df[df["parse_failed"] & df["model"].isin(chosen)]
    if len(fails):
        st.markdown(f"**The {len(fails)} failed replies**")
        for _, r in fails.iterrows():
            with st.expander(f"q{r.question_id} · {short_model(r.model)} · {tech_label(r.technique)} · "
                             f"correct answer {r.correct_answer}"):
                st.code(str(r.raw_response), language="text", wrap_lines=True)
    else:
        st.success("No parse failures.")

# --- Download --------------------------------------------------------------
with tab_dl:
    st.markdown("Download the data behind this page.")
    st.download_button("All answers (raw_results.csv)", df.drop(columns=["is_correct_lenient"]).to_csv(index=False),
                       file_name="raw_results.csv", mime="text/csv", icon=":material/download:")
    st.download_button("Summary table", summary().to_csv(index=False), file_name="summary_all_metrics.csv",
                       mime="text/csv", icon=":material/download:")
    st.download_button("Significance tests", sig.to_csv(index=False), file_name="significance_tests.csv",
                       mime="text/csv", icon=":material/download:")
    st.caption(f"Average cost note: {fmt_usd(summary()['avg_cost_usd'].mean(), 6)} per question across all "
               "settings (estimate).")
