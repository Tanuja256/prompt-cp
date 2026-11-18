"""ui/charts.py - interactive Plotly charts used by the app."""
import plotly.graph_objects as go

from ui.data import model_color, short_model, tech_label

SYMBOLS = {"zero_shot": "circle", "few_shot": "square", "cot": "triangle-up",
           "few_shot_cot": "diamond", "self_consistency": "triangle-down"}


def _layout(fig, height=380, **kw):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
        hoverlabel=dict(namelength=-1), **kw)
    return fig


def accuracy_bars(summary, models, techniques, zoom=False):
    """Grouped bars (technique on x, one bar per model) with 95% Wilson CI error bars."""
    fig = go.Figure()
    labels = [tech_label(t) for t in techniques]
    for model in models:
        s = summary[summary["model"] == model].set_index("technique").reindex(techniques)
        fig.add_bar(
            x=labels, y=s["accuracy"], name=short_model(model),
            marker_color=model_color(model, models),
            error_y=dict(type="data", symmetric=False, array=s["ci_high"] - s["accuracy"],
                         arrayminus=s["accuracy"] - s["ci_low"], thickness=1.2, width=4),
            text=[f"{a:.1%}" for a in s["accuracy"]], textposition="inside",
            insidetextanchor="start" if not zoom else "end",
            customdata=s[["ci_low", "ci_high", "correct", "n"]].values,
            hovertemplate=("<b>%{x}</b> · " + short_model(model) + "<br>Accuracy %{y:.1%}"
                           "<br>95% CI %{customdata[0]:.1%} – %{customdata[1]:.1%}"
                           "<br>%{customdata[2]} of %{customdata[3]} correct<extra></extra>"),
        )
    lo = max(0.0, float(summary["ci_low"].min()) - 0.03) if zoom else 0.0
    fig.update_yaxes(range=[lo, 1.0], tickformat=".0%", title="Accuracy")
    fig.update_xaxes(title=None)
    return _layout(fig, barmode="group", bargap=0.25)


def accuracy_vs_tokens(summary, models, techniques):
    """Scatter: avg output tokens (log x) vs accuracy. Colour = model, shape = technique."""
    fig = go.Figure()
    for model in models:
        s = summary[summary["model"] == model].set_index("technique").reindex(techniques).dropna(subset=["accuracy"])
        fig.add_scatter(
            x=s["avg_output_tokens"], y=s["accuracy"], mode="markers", name=short_model(model),
            marker=dict(size=14, color=model_color(model, models),
                        symbol=[SYMBOLS.get(t, "circle") for t in s.index],
                        line=dict(width=1.5, color="white")),
            text=[tech_label(t) for t in s.index],
            customdata=s[["avg_input_tokens", "avg_latency_s"]].values,
            hovertemplate=("<b>%{text}</b> · " + short_model(model) + "<br>Accuracy %{y:.1%}"
                           "<br>Output tokens %{x:.0f}<br>Input tokens %{customdata[0]:.0f}"
                           "<br>Latency %{customdata[1]:.2f}s<extra></extra>"),
        )
    # Legend entries for the shapes (techniques), drawn in grey.
    for t in techniques:
        fig.add_scatter(x=[None], y=[None], mode="markers", name=tech_label(t),
                        marker=dict(size=10, color="#898781", symbol=SYMBOLS.get(t, "circle")))
    fig.update_xaxes(type="log", title="Average output tokens per question (log scale)")
    fig.update_yaxes(tickformat=".0%", title="Accuracy",
                     range=[min(0.85, float(summary["accuracy"].min()) - 0.03), 1.0])
    return _layout(fig, height=420)


def token_breakdown(cards, models, techniques):
    """
    Stacked horizontal bars of tokens per technique for one question.
    cards: {(model, technique): row dict}
    """
    fig = go.Figure()
    y = [f"{short_model(m)} · {tech_label(t)}" for m in models for t in techniques]
    parts = {"Input (prompt)": [], "Hidden reasoning": [], "Visible answer": []}
    for m in models:
        for t in techniques:
            row = cards.get((m, t)) or {}
            inp = row.get("input_tokens") or 0
            out = row.get("output_tokens") or 0
            rea = row.get("reasoning_tokens") or 0
            rea = rea if rea == rea else 0   # NaN -> 0
            parts["Input (prompt)"].append(inp)
            parts["Hidden reasoning"].append(rea)
            parts["Visible answer"].append(max(0, out - rea))
    colors = {"Input (prompt)": "#9ec5f0", "Hidden reasoning": "#8f5bd6", "Visible answer": "#1a9e77"}
    for name, vals in parts.items():
        fig.add_bar(y=y, x=vals, name=name, orientation="h", marker_color=colors[name],
                    hovertemplate="%{y}<br>" + name + ": %{x:,} tokens<extra></extra>")
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(title="Tokens")
    return _layout(fig, height=90 + 34 * len(y), barmode="stack")


def tag_counts(errors, column):
    """Bar chart of error tags per model."""
    counts = (errors[errors[column].astype(str).str.strip() != ""]
              .groupby(["model", column]).size().reset_index(name="count"))
    models = list(dict.fromkeys(errors["model"]))
    fig = go.Figure()
    for model in models:
        c = counts[counts["model"] == model]
        fig.add_bar(y=c[column], x=c["count"], name=short_model(model), orientation="h",
                    marker_color=model_color(model, models),
                    hovertemplate="%{y}: %{x}<extra>" + short_model(model) + "</extra>")
    fig.update_yaxes(title=None, categoryorder="total ascending")
    fig.update_xaxes(title="Wrong answers", dtick=1 if len(counts) and counts["count"].max() < 12 else None)
    return _layout(fig, height=120 + 30 * max(1, counts[column].nunique()), barmode="group")
