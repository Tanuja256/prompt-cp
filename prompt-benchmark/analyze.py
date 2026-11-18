"""
analyze.py - turn raw_results.csv into tables, charts and error analysis.

Usage:
    python analyze.py            # analyse the full run
    python analyze.py --quick    # analyse the quick-test CSV
Outputs go to results/ (CSV + PNG files).
"""
import argparse
import itertools
import math
import os
import re

import matplotlib
matplotlib.use("Agg")   # draw to files, no window needed (works in Colab and servers)
import matplotlib.pyplot as plt
import pandas as pd

import config
from parser import extract_answer_lenient, is_correct

# Chart styling: colorblind-safe blue/orange for the two models, quiet grey axes.
MODEL_COLORS = ["#2a78d6", "#eb6834"]
INK, MUTED, GRID = "#0b0b0b", "#898781", "#e1e0d9"
plt.rcParams.update({
    "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "font.size": 10, "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
})


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def wilson_interval(correct, total, z=1.96):
    """
    95% Wilson confidence interval for a proportion (accuracy).
    Better than the simple p +/- 1.96*sqrt(p(1-p)/n) when p is near 0 or 1.
    Returns (low, high).
    """
    if total == 0:
        return (0.0, 0.0)
    p = correct / total
    denom = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denom
    return (centre - half, centre + half)


def mcnemar_exact(only_a, only_b):
    """
    Exact McNemar test (two-sided) for two techniques answering the SAME questions.
    only_a = questions only technique A got right; only_b = only B got right.
    Questions both got right (or both wrong) carry no information about which is better.
    Returns the p-value: small (< 0.05) means the difference is unlikely to be luck.
    """
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, p)


def significance_tests(df, models, techniques):
    """Paired McNemar test for every pair of techniques, separately for each model."""
    rows = []
    for model in models:
        wide = df[df["model"] == model].pivot_table(
            index="question_id", columns="technique", values="is_correct", aggfunc="first")
        present = [t for t in techniques if t in wide.columns]
        for a, b in itertools.combinations(present, 2):
            pair = wide[[a, b]].dropna().astype(bool)
            only_a = int((pair[a] & ~pair[b]).sum())
            only_b = int((~pair[a] & pair[b]).sum())
            p = mcnemar_exact(only_a, only_b)
            rows.append({
                "model": model, "technique_a": a, "technique_b": b, "n": len(pair),
                "accuracy_a": pair[a].mean(), "accuracy_b": pair[b].mean(),
                "only_a_correct": only_a, "only_b_correct": only_b,
                "p_value": p, "significant": p < 0.05,
            })
    return pd.DataFrame(rows, columns=[
        "model", "technique_a", "technique_b", "n", "accuracy_a", "accuracy_b",
        "only_a_correct", "only_b_correct", "p_value", "significant"])


def add_lenient(df):
    """
    Add `is_correct_lenient`: like is_correct, but when there is no
    "Final answer:" line, the last number in the response is used instead.
    """
    df = df.copy()
    predicted = df["raw_response"].apply(extract_answer_lenient)
    df["is_correct_lenient"] = [is_correct(p, c) for p, c in zip(predicted, df["correct_answer"])]
    return df


def avg_cost_usd(model, avg_input_tokens, avg_output_tokens):
    """Estimated US$ per question from config.PRICES_PER_MILLION (None if no price)."""
    price = config.PRICES_PER_MILLION.get(model)
    if not price or pd.isna(avg_input_tokens) or pd.isna(avg_output_tokens):
        return None
    return (avg_input_tokens * price[0] + avg_output_tokens * price[1]) / 1_000_000


def ordered(df, col, order):
    """Keep the order from config (e.g. techniques) instead of alphabetical."""
    present = [x for x in order if x in df[col].unique()]
    return present + sorted(set(df[col].unique()) - set(present))


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
def summary_table(df):
    """One row per (model, technique) with every metric we report."""
    if "is_correct_lenient" not in df:
        df = add_lenient(df)
    rows = []
    for (model, tech), g in df.groupby(["model", "technique"]):
        n, k = len(g), int(g["is_correct"].sum())
        lo, hi = wilson_interval(k, n)
        avg_in, avg_out = g["input_tokens"].mean(), g["output_tokens"].mean()
        rows.append({
            "model": model, "technique": tech, "n": n, "correct": k,
            "accuracy": k / n, "ci_low": lo, "ci_high": hi,
            "lenient_accuracy": g["is_correct_lenient"].mean(),
            "parse_fail_rate": g["parse_failed"].mean(),
            "avg_input_tokens": avg_in,
            "avg_output_tokens": avg_out,
            "avg_reasoning_tokens": g["reasoning_tokens"].mean() if "reasoning_tokens" in g else None,
            "avg_latency_s": g["latency"].mean(),
            "avg_cost_usd": avg_cost_usd(model, avg_in, avg_out),
        })
    return pd.DataFrame(rows)


def pivot(summary, value, techniques, models):
    return summary.pivot(index="technique", columns="model", values=value).reindex(
        index=techniques, columns=models)


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def plot_accuracy_bars(summary, techniques, models, path):
    """Grouped bars: technique on x, one bar per model, 95% CI error bars."""
    fig, ax = plt.subplots(figsize=(9, 5))
    width = 0.8 / len(models)
    for i, model in enumerate(models):
        s = summary[summary["model"] == model].set_index("technique").reindex(techniques)
        xs = [t + (i - (len(models) - 1) / 2) * width for t in range(len(techniques))]
        err = [s["accuracy"] - s["ci_low"], s["ci_high"] - s["accuracy"]]
        bars = ax.bar(xs, s["accuracy"], width * 0.92, label=model,
                      color=MODEL_COLORS[i % len(MODEL_COLORS)], yerr=err,
                      error_kw={"ecolor": "#52514e", "elinewidth": 1, "capsize": 3})
        for bar, acc in zip(bars, s["accuracy"]):
            ax.text(bar.get_x() + bar.get_width() / 2, 0.015, f"{acc:.0%}",
                    ha="center", va="bottom", color="white", fontsize=9, fontweight="bold")
    ax.set_xticks(range(len(techniques)), techniques)
    ax.set_ylim(0, 1.0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel("Prompt technique")
    ax.set_ylabel("Accuracy on GSM8K sample")
    ax.set_title("Accuracy by prompt technique (error bars = 95% Wilson CI)", color=INK, loc="left", pad=28)
    # Legend in one row above the plot so it never covers a bar.
    ax.legend(frameon=False, ncol=len(models), loc="lower left", bbox_to_anchor=(0, 1.0), borderaxespad=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_accuracy_vs_tokens(summary, models, path):
    """Scatter: average output tokens (cost) vs accuracy, labelled by technique."""
    # Color = model, marker shape = technique. (Text labels collided when points overlap.)
    from matplotlib.lines import Line2D
    markers = {"zero_shot": "o", "few_shot": "s", "cot": "^", "few_shot_cot": "D", "self_consistency": "v"}
    fig, ax = plt.subplots(figsize=(8, 5))
    techniques = [t for t in markers if t in set(summary["technique"])]
    for i, model in enumerate(models):
        color = MODEL_COLORS[i % len(MODEL_COLORS)]
        for _, r in summary[summary["model"] == model].iterrows():
            ax.scatter(r["avg_output_tokens"], r["accuracy"], s=80, marker=markers.get(r["technique"], "o"),
                       color=color, edgecolor="#fcfcfb", linewidth=1.5, zorder=3)
    # Two small legends: one for colors (models), one for shapes (techniques).
    model_handles = [Line2D([], [], marker="o", ls="", color=MODEL_COLORS[i % len(MODEL_COLORS)], label=m)
                     for i, m in enumerate(models)]
    tech_handles = [Line2D([], [], marker=markers[t], ls="", color=MUTED, label=t) for t in techniques]
    leg = ax.legend(handles=model_handles, title="Model", frameon=False, loc="lower left")
    ax.add_artist(leg)
    ax.legend(handles=tech_handles, title="Technique", frameon=False, loc="lower right")
    ax.set_xscale("log")   # zero-shot answers are tiny, CoT ones long
    ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(subs=(1, 2, 5)))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    # Fixed, honest y-range: auto-zoom would make a 2-point gap look huge.
    ax.set_ylim(min(0.8, summary["accuracy"].min() - 0.05), 1.0)
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.05))
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.grid(color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel("Average output tokens per question (log scale)")
    ax.set_ylabel("Accuracy")
    ax.set_title("Accuracy vs cost: more reasoning tokens, more accuracy?", color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Error analysis
# ---------------------------------------------------------------------------
NUM = r"\$?\d[\d,]*(?:\.\d+)?"
# A whole chain like "$750 + $430 + 300 * 2 = 1780" (left side, then the result).
ARITH_RE = re.compile(rf"({NUM}(?:\s*[+\-*/x×]\s*{NUM})+)\s*=\s*({NUM})")


def normalize_math(text):
    """
    Rewrite LaTeX maths as plain arithmetic so the checker can read it:
      \\frac{1}{2}\\times 2 = 1   ->   1/2* 2 = 1
    """
    t = str(text)
    t = re.sub(r"\\d?frac\{\s*([\d.,]+)\s*\}\{\s*([\d.,]+)\s*\}", r"\1/\2", t)
    t = re.sub(r"\\(times|cdot|ast)\b", "*", t)
    t = re.sub(r"\\div\b", "/", t)
    t = t.replace("÷", "/").replace("\\$", "$").replace("\\,", "").replace("{,}", ",")
    return t


def has_arithmetic_error(text):
    """True if the response contains a step like '12 * 4 = 46' that is wrong."""
    for left, result in ARITH_RE.findall(normalize_math(text)):
        expr = left.replace("$", "").replace(",", "").replace("×", "*").replace("x", "*")
        try:
            # expr now holds only digits, dots, spaces and + - * /, so eval is safe here.
            true = eval(expr, {"__builtins__": {}})
            claimed = float(result.replace("$", "").replace(",", ""))
        except (SyntaxError, ZeroDivisionError, ValueError):
            continue
        if abs(true - claimed) > 0.01 * max(1, abs(true)):
            return True
    return False


def auto_tag(row):
    """Rule-based first guess at WHY an answer was wrong."""
    text = str(row["raw_response"]) if pd.notna(row["raw_response"]) else ""
    if row["parse_failed"]:
        truncated = pd.notna(row["output_tokens"]) and row["output_tokens"] >= config.MAX_TOKENS
        if not re.search(r"\d", text) or truncated:
            return "no answer"
        return "format/parse failure"
    if has_arithmetic_error(text):
        return "calculation mistake"
    return "unclear (needs manual)"   # usually "misunderstood question": label by hand


ERROR_KEY = ["model", "technique", "question_id"]


def load_manual_tags(path):
    """Read hand-written tags from an existing error_analysis.csv -> {(model, technique, qid): tag}."""
    if not os.path.exists(path):
        return {}
    old = pd.read_csv(path)
    if "manual_tag" not in old:
        return {}
    old["manual_tag"] = old["manual_tag"].fillna("").astype(str).str.strip()
    old = old[old["manual_tag"] != ""]
    return {(m, t, int(q)): tag for m, t, q, tag in
            zip(old["model"], old["technique"], old["question_id"], old["manual_tag"])}


def error_analysis(df, models, n_per_model=20, manual_tags=None):
    """
    Sample wrong answers per model and auto-tag them. `manual_tags` (from
    load_manual_tags) are copied back in, and any wrong answer that already has
    a manual tag is always kept, so re-running analyze.py never loses your labels.
    """
    manual_tags = manual_tags or {}
    wrong = df[~df["is_correct"]]
    keys = list(zip(wrong["model"], wrong["technique"], wrong["question_id"].astype(int)))
    tagged = wrong[[k in manual_tags for k in keys]]
    samples = []
    for model in models:
        w = wrong[wrong["model"] == model]
        samples.append(w.sample(min(n_per_model, len(w)), random_state=config.SEED))
    out = pd.concat(samples + [tagged]) if samples else tagged
    out = out.drop_duplicates(subset=ERROR_KEY).copy()
    out["auto_tag"] = out.apply(auto_tag, axis=1)
    out["manual_tag"] = [manual_tags.get((m, t, int(q)), "") for m, t, q in
                         zip(out["model"], out["technique"], out["question_id"])]
    cols = ["model", "technique", "question_id", "question", "correct_answer",
            "predicted_answer", "auto_tag", "manual_tag", "raw_response"]
    return out[cols]


# ---------------------------------------------------------------------------
# Text summary
# ---------------------------------------------------------------------------
def print_summary(summary, models, sig=None):
    print("\n" + "=" * 60 + "\nSUMMARY\n" + "=" * 60)
    for model in models:
        s = summary[summary["model"] == model].set_index("technique")
        best_acc = s["accuracy"].max()
        best = [t for t in s.index if abs(s.loc[t, "accuracy"] - best_acc) < 1e-9]   # ties allowed
        b = best[0]
        print(f"\n{model}")
        print(f"  Best technique{'s (tied)' if len(best) > 1 else ''}: {', '.join(best)} "
              f"({best_acc:.1%}, 95% CI {s.loc[b, 'ci_low']:.1%}-{s.loc[b, 'ci_high']:.1%})")
        if "zero_shot" in s.index:
            base = s.loc["zero_shot"]
            gains = (s["accuracy"] - base["accuracy"]).drop("zero_shot")
            if len(gains):
                top = gains.idxmax()
                if gains[top] <= 0:
                    print(f"  No technique beat zero-shot (best change: {top}, "
                          f"{gains[top] * 100:+.1f} percentage points)")
                else:
                    verdict = ""
                    if sig is not None and len(sig):
                        m = sig[(sig["model"] == model) & (
                            ((sig["technique_a"] == "zero_shot") & (sig["technique_b"] == top)) |
                            ((sig["technique_a"] == top) & (sig["technique_b"] == "zero_shot")))]
                        if len(m):
                            p = m.iloc[0]["p_value"]
                            verdict = f"; McNemar p = {p:.3f} -> " + (
                                "likely a real gain" if p < 0.05 else "could be noise")
                    print(f"  Biggest gain over zero-shot: {top} "
                          f"({gains[top] * 100:+.1f} percentage points{verdict})")
        if sig is not None and len(sig):
            ms = sig[sig["model"] == model]
            print(f"  Significant technique differences (McNemar p < 0.05): "
                  f"{int(ms['significant'].sum())} of {len(ms)} pairs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="analyse the quick-test CSV")
    args = ap.parse_args()
    csv_path = config.QUICK_RESULTS_CSV if args.quick else config.RESULTS_CSV
    prefix = "quick_" if args.quick else ""
    out = lambda name: os.path.join(config.RESULTS_DIR, prefix + name)

    df = pd.read_csv(csv_path)
    df["is_correct"] = df["is_correct"].astype(bool)
    df["parse_failed"] = df["parse_failed"].astype(bool)
    techniques = ordered(df, "technique", config.TECHNIQUES + ["self_consistency"])
    models = ordered(df, "model", config.MODELS)

    df = add_lenient(df)
    summary = summary_table(df)
    summary.to_csv(out("summary_all_metrics.csv"), index=False)

    acc = pivot(summary, "accuracy", techniques, models)
    acc.to_csv(out("accuracy_table.csv"))
    print("\nACCURACY (rows = technique, columns = model)")
    print((acc * 100).round(1).astype(str).add("%").to_string())

    ci = summary.assign(ci=lambda d: d.apply(
        lambda r: f"{r.accuracy:.1%} [{r.ci_low:.1%}, {r.ci_high:.1%}]", axis=1))
    ci_table = pivot(ci, "ci", techniques, models)
    ci_table.to_csv(out("accuracy_with_ci.csv"))
    print("\nACCURACY WITH 95% WILSON CI")
    print(ci_table.to_string())

    lenient = pivot(summary, "lenient_accuracy", techniques, models)
    print("\nLENIENT ACCURACY (bare numbers accepted when 'Final answer:' is missing)")
    print((lenient * 100).round(1).astype(str).add("%").to_string())

    sig = significance_tests(df, models, techniques)
    sig.to_csv(out("significance_tests.csv"), index=False)
    print("\nPAIRED SIGNIFICANCE TESTS (exact McNemar, same questions)")
    print(sig[["model", "technique_a", "technique_b", "only_a_correct", "only_b_correct", "p_value"]]
          .round({"p_value": 3}).to_string(index=False))

    cost = summary.set_index(["technique", "model"])[
        ["avg_input_tokens", "avg_output_tokens", "avg_reasoning_tokens", "avg_latency_s"]].round(2)
    cost["avg_cost_usd"] = summary.set_index(["technique", "model"])["avg_cost_usd"].round(6)
    cost.to_csv(out("cost_length_table.csv"))
    print("\nCOST / LENGTH (averages per question)")
    print(cost.to_string())

    pf = pivot(summary, "parse_fail_rate", techniques, models)
    pf.to_csv(out("parse_failure_rate.csv"))
    print("\nPARSE FAILURE RATE")
    print((pf * 100).round(1).astype(str).add("%").to_string())

    plot_accuracy_bars(summary, techniques, models, out("accuracy_bar_chart.png"))
    plot_accuracy_vs_tokens(summary, models, out("accuracy_vs_tokens.png"))

    errors_path = out("error_analysis.csv")
    manual = load_manual_tags(errors_path)   # keep labels written by hand earlier
    errors = error_analysis(df, models, manual_tags=manual)
    errors.to_csv(errors_path, index=False)
    print(f"\nERROR ANALYSIS: {len(errors)} wrong answers sampled "
          f"({int((errors['manual_tag'] != '').sum())} with manual tags kept); auto-tag counts:")
    print(errors.groupby(["model", "auto_tag"]).size().to_string())

    print_summary(summary, models, sig)
    print(f"\nAll files saved in {config.RESULTS_DIR}")


if __name__ == "__main__":
    main()
