#!/usr/bin/env python3
"""Render ten high-yield clinical figures as tested, deterministic generators.

This is the *render* layer for the canonical figure anatomies described in prose under
``references/exemplar_plots/`` (km_curve / roc_pr / calibration_plot / decision_curve).
It turns those anatomy models into RUNNABLE code so a regression in a publication figure
is caught by a test, not by a reviewer — the gap that left make-figures with no
deterministic render check for any data plot.

Separation of concerns (do not duplicate the analysis SoT):
  - ``/analyze-stats`` *computes* the estimates (KM via lifelines, AUC, calibration
    slope/intercept, net benefit). Those numbers are the single source of truth.
  - this module *renders* already-computed inputs into the canonical anatomy, and
    asserts the load-bearing elements are present. It never recomputes a statistic and
    never invents a number.

Each renderer returns a matplotlib ``Figure`` so a verifier can introspect the actual
artists (lines, texts, collections) rather than pixel-diffing a PNG. ``assert_structure``
encodes the load-bearing-element invariants for each figure type.

Matplotlib (Agg, headless) + numpy only — no seaborn, no network, no RNG at import.
CLI:  render_core_figures.py --inputs fixture/synthetic_inputs.json --out-dir OUT
      (renders every figure as PDF, EPS and PNG, runs every structural assertion;
      exit 1 on any failure).
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # headless, deterministic
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402
from matplotlib.ticker import EngFormatter  # noqa: E402

# Figures are drawn at the size they are printed, so a journal does not have to shrink them.
# The narrowest columns in references/figure_specs.md (83 and 173.5 mm), so they fit every
# journal there without shrinking.
SINGLE_COLUMN, DOUBLE_COLUMN = 3.27, 6.83                               # inches
TEXT_PT, LABEL_PT, TITLE_PT = 7, 8, 9
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
    "font.size": TEXT_PT, "axes.labelsize": LABEL_PT, "axes.titlesize": TITLE_PT,
    "xtick.labelsize": TEXT_PT, "ytick.labelsize": TEXT_PT, "legend.fontsize": TEXT_PT,
    "lines.linewidth": 1.2, "lines.markersize": 4, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "pdf.fonttype": 42, "ps.fonttype": 42,                            # embedded, editable text
})


def _figure_width(width: float) -> float:
    """Refuse a width no journal page has, such as millimetres given as inches."""
    if not isinstance(width, (int, float)) or not 3 <= width <= 7.5:
        raise AssertionError(f"width_in = {width!r}: a printed figure is 3 to 7.5 inches wide")
    return float(width)


def _ratio_ticks(low: float, high: float) -> list[float]:
    """Ticks for a log axis that read as plain numbers (0.5, 1, 2), few enough to stay apart."""
    decades = range(int(np.floor(np.log10(low))), int(np.ceil(np.log10(high))) + 1)
    for steps in ((1, 2, 5), (1, 3), (1,)):
        ticks = [float(f"{m}e{d}") for d in decades for m in steps if low <= m * 10.0 ** d <= high]
        if len(ticks) <= 6:
            break
    ticks = ticks[::len(ticks) // 7 + 1]
    if len(ticks) >= 3:
        return ticks
    # a narrow range: multiples of the widest round step that gives three, so 1 stays among them
    for step in (float(f"{m}e{d}") for d in range(5, -8, -1) for m in (5, 2, 1)):
        ticks = [float(f"{k * step:.10g}")
                 for k in range(int(np.ceil(low / step)), int(np.floor(high / step)) + 1)]
        if len(ticks) >= 3:
            break
    return ticks


def _chars(inches: float, points: float) -> int:
    """Characters that fit in a line, for a sans-serif font as wide as DejaVu Sans."""
    return max(8, int(inches * 72 / (0.6 * points)))


# ----------------------------------------------------------------------- layout
def _plot_side(width: float) -> float:
    """Side of the square plot area in a figure of this width, in inches."""
    return min(width - 0.7, 4.5)


def _legend_chars(width: float) -> int:
    return _chars(width - 1.0, TEXT_PT)                              # minus margins and handle


def _legend_below(fig: plt.Figure, ax: plt.Axes, handles: list, title: str, width: float, *,
                  text_lines: int = 0, strip: plt.Axes | None = None) -> None:
    """Fixed plot size in inches, with the legend under it, where it cannot cover the data.
    The figure grows with the title, ``text_lines`` printed above the axes, an optional
    ``strip`` axes under the plot, and the measured legend."""
    plot, gap = _plot_side(width), 0.45
    left = max(0.55, (width - plot) / 2)
    strip_h, strip_gap = (0.5, 0.14) if strip else (0.0, 0.0)
    line = 1.25 * TEXT_PT                                             # points
    title = _wrapped(title, _chars(plot, TITLE_PT))
    ax.set_title(title, pad=5 + line * text_lines)
    top = 0.15 + 0.16 * (title.count("\n") + 1) + line / 72 * text_lines
    lowest, lowest_h = (strip, strip_h) if strip else (ax, plot)
    # placed first, so that the legend is measured at the final width
    fig.set_size_inches(width, plot + 3)
    lowest.set_position([left / width, 0.5, plot / width, lowest_h / (plot + 3)])
    legend = lowest.legend(handles=handles, frameon=False, loc="upper left",
                           bbox_to_anchor=(0, -gap / lowest_h), borderaxespad=0)
    fig.canvas.draw()
    below = gap + legend.get_window_extent().height / fig.dpi + 0.08
    height = top + plot + strip_gap + strip_h + below
    fig.set_size_inches(width, height)
    ax.set_position([left / width, (below + strip_h + strip_gap) / height,
                     plot / width, plot / height])
    if strip:
        strip.set_position([left / width, below / height, plot / width, strip_h / height])


def _legend_row(fig: plt.Figure, ax: plt.Axes, width: float) -> None:
    """Legend along the bottom edge, in as many columns as fit, and the axes above it.
    Inside the axes it would cover data. The figure grows by the height of the legend."""
    handles, labels = ax.get_legend_handles_labels()
    labels = [_wrapped(label, _chars(width - 0.6, TEXT_PT)) for label in labels]
    for ncol in range(len(labels), 0, -1):
        legend = ax.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0),
                           bbox_transform=fig.transFigure, ncol=ncol, frameon=False,
                           columnspacing=1.0, handlelength=1.8)
        box = legend.get_window_extent(fig.canvas.get_renderer())
        if box.width <= fig.bbox.width:
            break
    legend.set_in_layout(False)
    legend_h, height = box.height / fig.dpi, fig.get_figheight()
    fig.set_figheight(height + legend_h)
    fig.tight_layout(rect=(0, legend_h / (height + legend_h), 1, 1))


# --------------------------------------------------------------------------- KM
def _wrapped(name: str, width: int) -> str:
    """Break a long group name (between words, or inside one that is too long itself), so the legend and the table stay in the figure.
    A line with mathtext is left alone: a break inside $...$ would print the raw markup."""
    return "\n".join(line if line.count("$") > 1 else textwrap.fill(line, width, break_on_hyphens=False)
                     for line in str(name).split("\n"))


def _time_label(t: float) -> str:
    """The time as given, not rounded: a count at 1095.75 must not be labelled "1096"."""
    return np.format_float_positional(round(t, 10), trim="-")


def _label_ticks_that_fit(fig: plt.Figure, ax: plt.Axes, times: list[float]) -> None:
    """Keep a mark at every time, but drop a label that would touch the one before it."""
    fig.canvas.draw()
    labelled, right = [], -np.inf
    for t, label in zip(times, ax.get_xticklabels()):
        box = label.get_window_extent()
        if box.x0 > right + 4:
            labelled.append(t)
            right = box.x1
    ax.set_xticks(labelled, labels=[_time_label(t) for t in labelled])
    ax.set_xticks([t for t in times if t not in labelled], minor=True)
    ax.tick_params(axis="x", which="minor", length=plt.rcParams["xtick.major.size"],
                   width=plt.rcParams["xtick.major.width"])


def km_curve(groups: list[dict], max_follow_up: float, *, time_unit: str | None = None,
             title: str = "", width: float | None = None) -> plt.Figure:
    """Kaplan–Meier step curve(s) with a number-at-risk table and censor marks.

    groups: [{name, time:[...], surv:[0..1], censor_times:[...],
              at_risk:{time:[...], n:[...]}}]  — already-computed step coordinates.
    The x-axis is clipped to ``max_follow_up`` so the curve is never extrapolated past
    observed follow-up (a recurrent KM error the exemplar anatomy warns against).
    At-risk entries past ``max_follow_up`` are not drawn, for the same reason.
    ``time_unit`` (e.g. "months") goes in the x-axis label. Without it the axis reads
    "Time": the unit is never guessed.
    Without ``width`` the figure takes one column, or two when the counts would touch in one.
    """
    given, width = width, _figure_width(SINGLE_COLUMN if width is None else width)
    # table; the legend has more room
    names = [_wrapped(g["name"], min(24, _chars(0.34 * width, TEXT_PT))) for g in groups]
    name_lines = max(name.count("\n") + 1 for name in names)
    # inches: one table row per group + header
    curve_h, risk_h = min(0.8 * width, 4.2), 0.16 * name_lines * (len(groups) + 1)
    fig, (ax, ax_risk) = plt.subplots(
        2, 1, figsize=(width, curve_h + risk_h), gridspec_kw={"height_ratios": [curve_h, risk_h]}
    )
    for g in groups:
        t = np.asarray(g["time"], float)
        s = np.asarray(g["surv"], float)
        line, = ax.step(t, s, where="post", label=_wrapped(g["name"], _chars(0.45 * width, TEXT_PT)))
        # censor tick marks on the step curve
        for ct in g.get("censor_times", []):
            idx = np.searchsorted(t, ct, side="right") - 1
            idx = max(0, min(idx, len(s) - 1))
            ax.plot([ct], [s[idx]], marker="|", markersize=5, color=line.get_color())
    ax.set_xlim(0, max_follow_up)          # no extrapolation past follow-up
    ax.set_ylim(0, 1.02)
    ax.set_xlabel(f"Time ({time_unit})" if time_unit else "Time")
    # every time the table reports gets a tick, so each count can be traced to the axis
    times = sorted({float(tt) for g in groups for tt in g["at_risk"]["time"]
                    if 0 <= tt <= max_follow_up})
    if times:
        times = sorted({*times, float(max_follow_up)})
        ax.set_xticks(times, labels=[_time_label(t) for t in times])
    ax.set_ylabel("Survival probability")
    ax.set_title(_wrapped(title or "Kaplan–Meier survival", _chars(0.65 * width, TITLE_PT)))
    ax.legend(loc="best", frameon=False)   # where it covers the least of the curves

    # number-at-risk table on the lower axes
    ax_risk.axis("off")
    ax_risk.set_xlim(0, max_follow_up)
    ax_risk.set_ylim(0, len(groups) + 1)
    # names end left of the axis, clear of the count centred on time 0
    left = dict(xytext=(-14, 0), textcoords="offset points", ha="right", va="center",
                xycoords=ax_risk.get_yaxis_transform())
    ax_risk.annotate("No. at risk", (0, len(groups) + 0.5), fontweight="bold", **left)
    counts = []
    for row, g in enumerate(groups):
        risk = g["at_risk"]
        y = len(groups) - row - 0.5
        for tt, nn in zip(risk["time"], risk["n"]):
            if 0 <= tt <= max_follow_up:
                counts.append(ax_risk.text(tt, y, str(int(nn)), ha="center", va="center"))
        ax_risk.annotate(names[row], (0, y), **left)
    fig.tight_layout()
    if times:
        _label_ticks_that_fit(fig, ax, times)
    rows: dict[float, list] = {}
    for cell in counts:
        rows.setdefault(cell.get_position()[1], []).append(cell.get_window_extent(fig.canvas.get_renderer()))
    for row in rows.values():
        row.sort(key=lambda box: box.x0)
    if any(a.x1 + 2 > b.x0 for row in rows.values() for a, b in zip(row, row[1:])):
        if given is None:
            plt.close(fig)
            return km_curve(groups, max_follow_up, time_unit=time_unit, title=title, width=DOUBLE_COLUMN)
        warnings.warn("KM: the numbers at risk touch each other; give fewer times or a larger width_in")
    fig._mf_kind = "km"  # tag for assert_structure
    fig._mf_max_follow_up = max_follow_up
    return fig


# -------------------------------------------------------------------------- ROC
# Colour and line style both change between models, so they stay apart in greyscale print.
ROC_COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]
ROC_STYLES = ["-", (0, (5, 2)), "-.", ":", (0, (3, 1, 1, 1, 1, 1))]
ROC_MARKERS = ["o", "s", "^", "D", "v", "P"]


def _interval(low, high, value, what: str) -> tuple[float, float]:
    """A confidence interval as given, refused if it cannot belong to its estimate."""
    low, high = float(low), float(high)
    if not low <= value <= high:
        raise AssertionError(f"ROC: the 95% CI {low}, {high} does not contain {what} ({value})")
    return low, high


def _signed(x: float) -> str:
    """Three decimals with a true minus sign; more only where rounding would print 0."""
    digits = 3
    while abs(x) > 1e-6 and round(x, digits) == 0:  # a limit of 0.0004 does not touch 0
        digits += 1
    return f"{round(x, digits) + 0.0:.{digits}f}".replace("-", "−")


def _p_text(p: float) -> str:
    if not 0 <= p <= 1:
        raise AssertionError(f"ROC: P = {p} is not a probability")
    if p < 0.001:
        return "P < 0.001"
    if p > 0.99:
        return "P > 0.99"
    digits = 3
    while p != 0.05 and round(p, digits) == 0.05 and digits < 6:  # 0.0496 is not "0.050"
        digits += 1
    return f"P = {p:.{digits}f}"


def roc_models(models: list[dict], *, comparisons: list[dict] | None = None,
               title: str = "", width: float = SINGLE_COLUMN) -> plt.Figure:
    """ROC curves of one or more models on the same cases, from already-computed estimates.

    models:      [{name, fpr, tpr, auc, auc_ci: [low, high]?, operating_point: {fpr, tpr, label}?}]
                 auc_ci is the 95% CI (DeLong, or a cluster bootstrap when patients contribute
                 several rows). At least one model needs an operating_point:
                 ``assert_structure`` refuses a ROC figure without one.
    comparisons: [{diff, ci: [low, high]?, p?, label?, test?}]: each paired test of an AUC
                 difference. Two CIs that do or do not overlap are not that test.
    The legend sits below the axes, where it cannot cover a curve.
    """
    if not models:
        raise AssertionError("ROC: no model given")
    if comparisons and len(models) < 2:
        raise AssertionError("ROC: comparisons need at least two models")
    width = _figure_width(width)
    fig, ax = plt.subplots()
    handles = []                                                      # in legend order
    for i, m in enumerate(models):
        auc = float(m["auc"])
        if not 0 <= auc <= 1:
            raise AssertionError(f"ROC: AUC = {auc} for {m['name']} is not between 0 and 1")
        text = f"{m['name']}: AUC = {auc:.3f}"
        if m.get("auc_ci") is not None:
            low, high = _interval(*m["auc_ci"], auc, f"the AUC of {m['name']}")
            text += f" (95% CI {low:.3f}–{high:.3f})"
        color = ROC_COLORS[i % len(ROC_COLORS)]
        handles += ax.plot(np.asarray(m["fpr"], float), np.asarray(m["tpr"], float), color=color,
                           linestyle=ROC_STYLES[i % len(ROC_STYLES)], label=_wrapped(text, _legend_chars(width)))
        op = m.get("operating_point")
        if op:
            text = op.get("label", "Operating point")
            if len(models) > 1:
                text = f"{m['name']}: {text}"
            handles.append(ax.scatter(
                [op["fpr"]], [op["tpr"]], color=color, edgecolor="black", zorder=5, s=20, linewidth=0.6,
                marker=ROC_MARKERS[i % len(ROC_MARKERS)], label=_wrapped(text, _legend_chars(width))))
    handles += ax.plot([0, 1], [0, 1], linestyle="--", color="0.6", linewidth=1,
                       label="Chance")                                # diagonal
    for comparison in comparisons or []:
        diff = float(comparison["diff"])
        if not -1 <= diff <= 1:
            raise AssertionError(f"ROC: an AUC difference of {diff} is not possible")
        text = f"{comparison.get('label', 'AUC difference')}: {_signed(diff)}"
        if comparison.get("ci") is not None:
            low, high = _interval(*comparison["ci"], diff, "the AUC difference")
            text += f" (95% CI {_signed(low)} to {_signed(high)})"
        if comparison.get("p") is not None:
            text += f", {_p_text(float(comparison['p']))}"
        if comparison.get("test"):
            text += f" ({comparison['test']})"
        handles += ax.plot([], [], " ", label=_wrapped(text, _legend_chars(width)))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("1 − specificity (false-positive rate)")
    ax.set_ylabel("Sensitivity (true-positive rate)")
    _legend_below(fig, ax, handles, title or "Receiver operating characteristic", width)
    fig._mf_kind = "roc"
    return fig


def roc_curve(fpr, tpr, auc: float, *, auc_ci=None, name: str = "Model",
              operating_point: dict | None = None, title: str = "",
              width: float = SINGLE_COLUMN) -> plt.Figure:
    """ROC curve of one model; see ``roc_models``."""
    return roc_models([{"name": name, "fpr": fpr, "tpr": tpr, "auc": auc, "auc_ci": auc_ci,
                        "operating_point": operating_point}], title=title, width=width)


# ------------------------------------------------------------------ calibration
CALIBRATION_FIT_LABEL = "Logistic calibration fit"
# Papers often use "calibration intercept" for the slope-fixed-at-1 estimate, so say which it is.
JOINT_INTERCEPT_LABEL = "intercept (fitted with slope)"


def logistic_recalibration(p, slope: float, intercept: float) -> np.ndarray:
    """Observed risk implied by logit(y) = intercept + slope * logit(p), for 0 < p < 1."""
    p = np.asarray(p, float)
    lp = np.log(p / (1 - p))
    with np.errstate(over="ignore"):  # extreme coefficients: exp -> inf, risk -> 0
        return 1 / (1 + np.exp(-(intercept + slope * lp)))


def _draw_flexible(ax: plt.Axes, curve: dict, predicted: np.ndarray | None) -> list:
    """Draw the flexible curve and its band as given; return the legend handles."""
    x, y = (np.asarray(curve[k], float) for k in ("pred", "obs"))
    if x.size < 2 or x.shape != y.shape or not np.all(np.diff(x) > 0) \
            or not (np.all(np.isfinite(y)) and x[0] >= 0 and x[-1] <= 1):
        raise AssertionError("calibration: flexible needs pred increasing within 0 to 1 and one "
                             "finite obs for each")
    # A smoother may stray a little past 0 or 1, and a bootstrap band may miss its curve at a
    # few points; most of the curve doing so means a wrong scale or another model's band.
    if np.mean((y >= 0) & (y <= 1)) < 0.5:
        raise AssertionError("calibration: the flexible curve is not on the 0 to 1 scale")
    if predicted is not None and (x[0] < predicted.min() - 1e-9 or x[-1] > predicted.max() + 1e-9):
        raise AssertionError("calibration: the flexible curve runs past the predicted values")
    if (curve.get("ci_low") is None) != (curve.get("ci_high") is None):
        raise AssertionError("calibration: the flexible band needs both ci_low and ci_high")
    if curve.get("ci_low") is not None:
        low, high = (np.asarray(curve[k], float) for k in ("ci_low", "ci_high"))
        if not (np.all(np.isfinite(low)) and np.all(np.isfinite(high))):
            raise AssertionError("calibration: the flexible band has missing or infinite values")
        if low.shape != x.shape or high.shape != x.shape or not np.all(low <= high) \
                or np.mean((low <= y) & (y <= high)) < 0.5:
            raise AssertionError("calibration: the flexible band does not match its curve")
        # solid grey: EPS has no transparency
        band = ax.fill_between(x, low, high, color="0.85", linewidth=0)
    line, = ax.plot(x, y, color="black", linewidth=1.5, label="Flexible curve")
    if curve.get("ci_low") is None:
        return [line]
    band.set_label("Flexible curve, 95% confidence band")
    return [line, band]


def calibration_plot(pred_mean, obs_freq, *, slope: float, intercept: float | None = None,
                     citl: float | None = None,
                     ci_low=None, ci_high=None, flexible: dict | None = None,
                     predicted=None, title: str = "",
                     width: float = SINGLE_COLUMN) -> plt.Figure:
    """Calibration plot: binned observed-vs-predicted, the y=x identity line, and the
    calibration slope/intercept annotation (the load-bearing calibration metrics).

    All three estimates are on the logit scale (see the /analyze-stats calibration guide):
      slope, intercept: the two coefficients of ONE model, logit(y) ~ a + b*logit(p).
                        They define the fitted curve, which is not a straight line on the
                        probability axes unless a = 0 and b = 1.
      citl:             calibration-in-the-large (slope fixed at 1). Annotated only: it does
                        not belong to the fitted curve. Do not pass it as ``intercept``.
    Without ``intercept`` no fitted curve is drawn. The curve spans the observed points
    (``pred_mean``) only: beyond them it would be extrapolation.

    flexible:   {pred, obs, ci_low?, ci_high?} — the flexible calibration curve (loess or
                spline) on increasing predicted values, with its 95% band, already computed.
    predicted:  every predicted probability, shown as a histogram under the plot, so the
                reader sees where the curve rests on patients.
    """
    if intercept is None and citl is None:
        raise AssertionError("calibration: pass intercept (joint model) and/or citl")
    for name, value in (("slope", slope), ("intercept", intercept), ("citl", citl)):
        if value is not None and not np.isfinite(value):
            raise AssertionError(f"calibration: {name} is not finite")
    width = _figure_width(width)
    pred_mean = np.asarray(pred_mean, float)
    obs_freq = np.asarray(obs_freq, float)
    fig, ax = plt.subplots()
    handles = ax.plot([0, 1], [0, 1], linestyle="--", color="0.5", label="Ideal (y = x)")  # identity
    if ci_low is not None and ci_high is not None:
        yerr = np.vstack([obs_freq - np.asarray(ci_low, float),
                          np.asarray(ci_high, float) - obs_freq])
        handles.append(ax.errorbar(pred_mean, obs_freq, yerr=yerr, fmt="o", capsize=2,
                                   color="#0072B2", label="Observed, grouped (95% CI)"))
    else:
        handles += ax.plot(pred_mean, obs_freq, "o" if flexible else "o-", color="#0072B2",
                           label="Observed, grouped")
    if predicted is not None:
        predicted = np.asarray(predicted, float)
        if predicted.size == 0 or not np.all((predicted >= 0) & (predicted <= 1)):
            raise AssertionError("calibration: predicted must be probabilities between 0 and 1")
    if flexible:
        handles += _draw_flexible(ax, flexible, predicted)
    # fitted logistic recalibration curve (logit-scale coefficients, probability axes)
    if intercept is not None:
        if not np.nanmin(pred_mean) < np.nanmax(pred_mean):
            raise AssertionError("calibration: a fitted curve needs at least two different "
                                 "predicted values; pass more bins, or citl without intercept")
        lo, hi = np.clip([np.nanmin(pred_mean), np.nanmax(pred_mean)], 1e-6, 1 - 1e-6)
        xs = np.linspace(lo, hi, 400)
        handles += ax.plot(xs, logistic_recalibration(xs, slope, intercept), color="crimson",
                           linestyle="-.", label=CALIBRATION_FIT_LABEL)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Observed frequency")
    strip = None
    if predicted is not None:
        strip = fig.add_axes([0, 0, 1, 1], sharex=ax)                 # placed by _legend_below
        strip.hist(predicted, bins=np.linspace(0, 1, 51), color="0.6")
        strip.set_ylabel("Count")
        strip.yaxis.set_major_formatter(EngFormatter(sep=""))         # 400k, not 400000
        strip.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", labelbottom=False)
    (strip or ax).set_xlabel("Predicted probability")
    stats = [f"slope = {slope:.2f}"]
    if intercept is not None:
        stats.append(f"{JOINT_INTERCEPT_LABEL} = {intercept:.2f}")
    if citl is not None:
        stats.append(f"calibration-in-the-large = {citl:.2f}")
    # Above the axes: a box inside them can cover observed points.
    ax.text(0, 1.015, "\n".join(stats), va="bottom", transform=ax.transAxes)
    _legend_below(fig, ax, handles, title or "Calibration", width, text_lines=len(stats), strip=strip)
    fig._mf_kind = "calibration"
    fig._mf_calibration = (slope, intercept, citl)
    return fig


# --------------------------------------------------------------- decision curve
def decision_curve(thresholds, net_benefit_model, prevalence: float, *,
                   model_label: str = "Model", title: str = "",
                   width: float = SINGLE_COLUMN) -> plt.Figure:
    """Decision-curve (net-benefit) plot with the treat-all and treat-none reference
    strategies — the two references without which a DCA is uninterpretable."""
    pt = np.asarray(thresholds, float)
    nb_model = np.asarray(net_benefit_model, float)
    # treat-all net benefit = prev - (1-prev) * pt/(1-pt); treat-none = 0
    with np.errstate(divide="ignore", invalid="ignore"):
        nb_all = prevalence - (1 - prevalence) * pt / (1 - pt)
    fig, ax = plt.subplots(figsize=(_figure_width(width), 0.8 * width))
    ax.plot(pt, nb_model, label=model_label, color="crimson")
    ax.plot(pt, nb_all, label="Treat all", color="0.4", linestyle="-.")
    ax.plot(pt, np.zeros_like(pt), label="Treat none", color="0.0", linestyle=":")
    ax.set_xlim(pt.min(), pt.max())
    lo = float(min(0.0, np.nanmin(nb_model)))
    ax.set_ylim(lo - 0.02, float(np.nanmax(nb_model)) + 0.05)
    ax.set_xlabel("Threshold probability")
    ax.set_ylabel("Net benefit")
    ax.set_title(_wrapped(title or "Decision-curve analysis", _chars(0.7 * width, TITLE_PT)))
    _legend_row(fig, ax, width)
    fig._mf_kind = "dca"
    return fig


# ------------------------------------------------------------------- forest
def forest_plot(studies: list[dict], pooled: dict, *, null_value: float = 1.0,
                effect_label: str = "Effect (95% CI)", title: str = "",
                log_x: bool = True, width: float = SINGLE_COLUMN) -> plt.Figure:
    """Meta-analysis forest plot from already-computed per-study estimates.

    studies: [{name, est, lo, hi, weight?}] — each study's point estimate + CI.
    pooled:  {est, lo, hi, label}          — the pooled estimate + CI + model name.
    Draws a weight-scaled marker + CI whisker per study, the null reference line, and a
    pooled diamond; the pooled row is always last. For a ratio measure keep log_x=True and
    null_value=1.0; for a mean difference pass log_x=False, null_value=0.0."""
    n = len(studies)
    width = _figure_width(width)
    labels = [_wrapped(name, _chars(0.42 * width, TEXT_PT))
              for name in [s["name"] for s in studies] + [pooled.get("label", "Pooled")]]
    # y is in inches: each row is as high as its own label
    rows = np.asarray([0.12 + 0.12 * (label.count("\n") + 1) for label in labels])
    fig, ax = plt.subplots(figsize=(width, rows.sum() + 1.0))
    *ys, yd = (rows.sum() - np.cumsum(rows) + rows / 2).tolist()      # top study first, pooled last
    weights = np.asarray([s.get("weight", 1.0) for s in studies], float)
    wnorm = weights / weights.max() if weights.max() > 0 else np.ones(n)
    for y, s, w in zip(ys, studies, wnorm):
        ax.plot([s["lo"], s["hi"]], [y, y], color="0.3")             # CI whisker
        ax.scatter([s["est"]], [y], s=8 + 32 * w, marker="s",
                   color="steelblue", zorder=4)                       # weight-scaled box
    ax.axvline(null_value, linestyle="--", color="0.5")               # null reference
    # pooled diamond on a row below the studies
    d = pooled
    ax.add_patch(Polygon([[d["lo"], yd], [d["est"], yd + 0.09],
                          [d["hi"], yd], [d["est"], yd - 0.09]],
                         closed=True, facecolor="crimson", edgecolor="black", zorder=5))
    ax.set_yticks(ys + [yd])
    ax.set_yticklabels(labels)
    ax.set_ylim(-0.08, rows.sum() + 0.08)
    if log_x:
        ax.set_xscale("log")
        ticks = _ratio_ticks(*ax.get_xlim())
        ax.set_xticks(ticks, labels=[np.format_float_positional(t, trim="-") for t in ticks])
        ax.set_xticks([], minor=True)
    ax.set_xlabel(_wrapped(effect_label, _chars(0.55 * width, LABEL_PT)))
    ax.set_title(_wrapped(title or "Meta-analysis forest plot", _chars(0.7 * width, TITLE_PT)))
    fig.tight_layout()
    fig._mf_kind = "forest"
    fig._mf_n_studies = n
    fig._mf_null = null_value
    return fig


# -------------------------------------------------------------- Bland–Altman
def bland_altman(mean_vals, diff_vals, *, bias: float, sd_diff: float,
                 title: str = "", width: float = SINGLE_COLUMN) -> plt.Figure:
    """Bland–Altman agreement plot: difference vs mean, with the bias line and the
    95% limits of agreement (bias ± 1.96·SD) — the load-bearing agreement elements."""
    mean_vals = np.asarray(mean_vals, float)
    diff_vals = np.asarray(diff_vals, float)
    loa_hi, loa_lo = bias + 1.96 * sd_diff, bias - 1.96 * sd_diff
    fig, ax = plt.subplots(figsize=(_figure_width(width), 0.83 * width))
    ax.scatter(mean_vals, diff_vals, s=10, color="steelblue", edgecolor="white", linewidth=0.3)
    ax.axhline(bias, color="crimson", label=f"Bias {bias:.2f}".replace("-", "−"))
    ax.axhline(loa_hi, linestyle="--", color="0.4", label=f"+1.96 SD {loa_hi:.2f}".replace("-", "−"))
    ax.axhline(loa_lo, linestyle="--", color="0.4", label=f"−1.96 SD {loa_lo:.2f}".replace("-", "−"))
    ax.set_xlabel("Mean of the two measurements")
    ax.set_ylabel("Difference between measurements")
    ax.set_title(_wrapped(title or "Bland–Altman agreement", _chars(0.7 * width, TITLE_PT)))
    _legend_row(fig, ax, width)
    fig._mf_kind = "bland_altman"
    fig._mf_loa = (loa_lo, loa_hi)
    return fig


# ---------------------------------------------------------- confusion matrix
def confusion_matrix(matrix, labels, *, title: str = "",
                     width: float = SINGLE_COLUMN) -> plt.Figure:
    """Confusion matrix from an already-computed count grid. Rows = actual, cols =
    predicted; every cell is annotated with its count (for a 2×2, TN/FP/FN/TP)."""
    m = np.asarray(matrix, float)
    k = m.shape[0]
    if m.shape[0] != m.shape[1] or k != len(labels):
        raise AssertionError("confusion matrix must be square and match the label count")
    fig, ax = plt.subplots(figsize=(_figure_width(width), width))
    ax.imshow(m, cmap="Blues", interpolation="none", vmin=0)                 # else EPS holds a huge resampled image
    thresh = m.max() / 2.0 if m.max() else 0.5
    for i in range(k):
        for j in range(k):
            ax.text(j, i, str(int(m[i, j])), ha="center", va="center",
                    color="white" if m[i, j] > thresh else "black")
    labels = [_wrapped(label, _chars(0.3 * width, TEXT_PT)) for label in labels]
    ax.set_xticks(range(k), labels=labels)
    ax.set_yticks(range(k)); ax.set_yticklabels(labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(_wrapped(title or "Confusion matrix", _chars(0.7 * width, TITLE_PT)))
    fig.tight_layout()
    boxes = [t.get_window_extent(fig.canvas.get_renderer()) for t in ax.get_xticklabels()]
    if any(left.x1 + 3 > right.x0 for left, right in zip(boxes, boxes[1:])):
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")
        fig.tight_layout()
    fig._mf_kind = "confusion"
    fig._mf_k = k
    return fig


# ------------------------------------------------------------------ MRMC ROC
def mrmc_roc(readers: list[dict], averaged: dict, *, delta_auc: dict | None = None,
             title: str = "", width: float = SINGLE_COLUMN) -> plt.Figure:
    """Multi-reader multi-case ROC: each reader's ROC curve plus the reader-averaged
    curve and the chance diagonal (the load-bearing MRMC-reader-study elements).

    readers:  [{name, fpr, tpr, auc}]  — per-reader ROC coordinates.
    averaged: {fpr, tpr, auc, label}   — the reader-averaged curve.
    delta_auc (optional): {value, margin} — a ΔAUC-vs-margin annotation."""
    fig, ax = plt.subplots(figsize=(_figure_width(width), width))
    for r in readers:
        ax.plot(np.asarray(r["fpr"], float), np.asarray(r["tpr"], float),
                color="0.7", linewidth=0.7)                              # thin per-reader
    a = averaged
    ax.plot(np.asarray(a["fpr"], float), np.asarray(a["tpr"], float),
            color="crimson", linewidth=1.8,
            label=f"{a.get('label', 'Reader-averaged')} (AUC = {a['auc']:.3f})")
    ax.plot([0, 1], [0, 1], linestyle="--", color="0.5", label="Chance")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
    ax.set_xlabel("1 − specificity (false-positive rate)")
    ax.set_ylabel("Sensitivity (true-positive rate)")
    ax.set_title(_wrapped(title or "Multi-reader multi-case ROC", _chars(0.7 * width, TITLE_PT)))
    if delta_auc:  # a legend row, so it cannot collide with the legend
        ax.plot([], [], " ", label=f"ΔAUC = {delta_auc['value']:.3f} "
                                   f"(margin {delta_auc['margin']:.3f})")
    _legend_row(fig, ax, width)
    fig._mf_kind = "mrmc_roc"
    fig._mf_n_readers = len(readers)
    return fig


# ------------------------------------------------------------------ Manhattan
def manhattan(x, neglogp, threshold: float, *, labels=None,
              ylabel: str = "−log10(p)", xlabel: str = "Exposure / position",
              title: str = "", width: float = DOUBLE_COLUMN) -> plt.Figure:
    """Manhattan / *-wide-scan plot: −log10(p) vs position with the significance
    threshold line (the two load-bearing elements of an agnostic many-test scan)."""
    x = np.asarray(x, float)
    y = np.asarray(neglogp, float)
    fig, ax = plt.subplots(figsize=(_figure_width(width), 0.55 * width))
    ax.scatter(x, y, s=7, color="steelblue")
    ax.axhline(threshold, color="crimson", linestyle="--",
               label=f"significance threshold (−log10 = {threshold:.2f})")
    if labels:  # sparse labelling of hits above the threshold
        for xi, yi, lab in zip(x, y, labels):
            if lab and yi >= threshold:
                ax.annotate(lab, (xi, yi),
                            xytext=(0, 4), textcoords="offset points",
                            ha="left" if xi < x.min() + 0.2 * np.ptp(x) else
                               "right" if xi > x.max() - 0.2 * np.ptp(x) else "center")
    ax.set_ylim(top=1.12 * max(y.max(), threshold))                   # room for a label on the top hit
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(_wrapped(title or "Manhattan plot", _chars(0.7 * width, TITLE_PT)))
    _legend_row(fig, ax, width)
    fig._mf_kind = "manhattan"
    fig._mf_threshold = threshold
    return fig


# --------------------------------------------------------- clinical timeline
def clinical_timeline(events: list[dict], *, time_unit: str = "days from admission",
                      title: str = "", width: float = DOUBLE_COLUMN) -> plt.Figure:
    """Case-report clinical timeline: an event marker + label at each time on a single
    time axis (the load-bearing elements of a longitudinal case figure)."""
    events = sorted(events, key=lambda e: float(e["time"]))
    times = [float(e["time"]) for e in events]
    fig, ax = plt.subplots(figsize=(_figure_width(width), 3))
    lo, hi = (min(times), max(times)) if times else (0, 1)
    pad = max(1.0, (hi - lo) * 0.08)
    margin, inner = 0.15, width - 0.3                                 # inches
    ax.set_position([margin / width, 0.2, inner / width, 0.6])
    ax.set_xlim(lo - pad, hi + pad)
    ax.axhline(0, color="0.4")                                        # the timeline
    # Labels alternate above and below. The y axis is in points from the timeline, so a label
    # that would touch another on its side is moved out until it is clear of all of them.
    room = _chars(2 * inner / max(2, len(events)), TEXT_PT)
    renderer, per_px = fig.canvas.get_renderer(), 72 / fig.dpi
    placed: dict[int, list[tuple]] = {1: [], -1: []}                  # (x0, x1, near, far)
    for i, e in enumerate(events):
        t, up = times[i], 1 if i % 2 == 0 else -1
        word = max((len(w) for w in str(e["label"]).split()), default=1)
        text = ax.text(t, 0, _wrapped(e["label"], min(max(room, word), _chars(inner, TEXT_PT))), ha="center", zorder=3,
                       va="bottom" if up > 0 else "top",
                       bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
        box = text.get_window_extent(renderer)
        half, tall = box.width * per_px / 2, box.height * per_px
        at = (t - lo + pad) / (hi - lo + 2 * pad) * inner * 72        # points from the left
        centre = min(max(at, half), inner * 72 - half)                # stay inside the figure
        near = 20.0
        for x0, x1, other_near, other_far in sorted(placed[up], key=lambda b: b[2]):
            if centre - half < x1 + 4 and centre + half > x0 - 4 \
                    and near < other_far + 4 and near + tall > other_near - 4:
                near = other_far + 4
        placed[up].append((centre - half, centre + half, near, near + tall))
        text.set_position((lo - pad + centre / (inner * 72) * (hi - lo + 2 * pad), up * near))
        ax.plot([t, t], [0, up * near], color="0.6", zorder=1)        # stem
        ax.scatter([t], [0], s=20, color="crimson", zorder=5)         # event marker
    above, below = (max([b[3] for b in placed[side]], default=20) + 6 for side in (1, -1))
    ax.set_ylim(-below, above)
    ax.get_yaxis().set_visible(False)
    for spine in ("left", "right", "top"):
        ax.spines[spine].set_visible(False)
    ax.set_xlabel(f"Time ({time_unit})")
    title = _wrapped(title or "Clinical timeline", _chars(0.8 * width, TITLE_PT))
    ax.set_title(title)
    axes_h, bottom = (above + below) / 72, 0.42
    height = bottom + axes_h + 0.2 + 0.16 * (title.count("\n") + 1)
    fig.set_figheight(height)
    ax.set_position([margin / width, bottom / height, inner / width, axes_h / height])
    fig._mf_kind = "timeline"
    fig._mf_n_events = len(events)
    return fig


# ----------------------------------------------------- structural invariants
def assert_structure(fig: plt.Figure) -> list[str]:
    """Assert the load-bearing elements for the figure's kind. Returns the list of
    checks that PASSED; raises AssertionError on the first violated invariant."""
    kind = getattr(fig, "_mf_kind", None)
    passed: list[str] = []

    def has_text(ax, needle: str) -> bool:
        n = needle.lower()
        return any(n in t.get_text().lower() for t in ax.texts) \
            or (ax.get_legend() and any(n in t.get_text().lower()
                                        for t in ax.get_legend().get_texts()))

    if kind == "km":
        ax, ax_risk = fig.axes[0], fig.axes[1]
        steps = [ln for ln in ax.lines if len(ln.get_xdata()) > 2]
        assert steps, "KM: no step curve drawn"
        passed.append("KM step curve present")
        # no extrapolation past follow-up
        muf = getattr(fig, "_mf_max_follow_up")
        assert abs(ax.get_xlim()[1] - muf) < 1e-9, "KM: x-axis extends past follow-up"
        passed.append("KM x-axis clipped to follow-up (no extrapolation)")
        # monotonic non-increasing survival on each step curve
        for ln in steps:
            y = np.asarray(ln.get_ydata(), float)
            assert np.all(np.diff(y) <= 1e-9), "KM: survival curve is not non-increasing"
        passed.append("KM survival monotonic non-increasing")
        assert any(t.get_text().lower().startswith("no. at risk") or "at risk"
                   in t.get_text().lower() for t in ax_risk.texts), \
            "KM: number-at-risk table missing"
        passed.append("KM number-at-risk table present")
        assert "survival" in ax.get_ylabel().lower(), "KM: y-label not survival"
        passed.append("KM survival y-label")

    elif kind == "roc":
        ax = fig.axes[0]
        diag = [ln for ln in ax.lines
                if len(ln.get_xdata()) == 2
                and np.allclose(ln.get_xdata(), [0, 1])
                and np.allclose(ln.get_ydata(), [0, 1])]
        assert diag, "ROC: chance diagonal (0,0)-(1,1) missing"
        passed.append("ROC chance diagonal present")
        assert has_text(ax, "auc"), "ROC: AUC annotation missing"
        passed.append("ROC AUC annotation present")
        assert ax.collections, "ROC: operating-point marker missing"
        passed.append("ROC operating point present")
        assert "sensitiv" in ax.get_ylabel().lower(), "ROC: y-label not sensitivity"
        passed.append("ROC sensitivity y-label")

    elif kind == "calibration":
        ax = fig.axes[0]
        identity = [ln for ln in ax.lines
                    if len(ln.get_xdata()) == 2
                    and np.allclose(ln.get_xdata(), [0, 1])
                    and np.allclose(ln.get_ydata(), [0, 1])]
        assert identity, "Calibration: identity y=x line missing"
        passed.append("Calibration identity line present")
        slope, intercept, citl = getattr(fig, "_mf_calibration")
        printed = [("slope", slope), (JOINT_INTERCEPT_LABEL, intercept),
                   ("calibration-in-the-large", citl)]
        printed = [(name, value) for name, value in printed if value is not None]
        for name, value in printed:
            assert has_text(ax, f"{name} = {value:.2f}"), \
                f"Calibration: {name} annotation missing"
        passed.append(f"Calibration annotation present ({', '.join(n for n, _ in printed)})")
        fits = [ln for ln in ax.lines if ln.get_label() == CALIBRATION_FIT_LABEL]
        if intercept is None:
            assert not fits, "Calibration: fitted curve drawn without a joint-model intercept"
            passed.append("Calibration has no fitted curve (no joint-model intercept)")
        else:
            assert len(fits) == 1, "Calibration: fitted curve missing"
            x = np.asarray(fits[0].get_xdata(), float)
            y = np.asarray(fits[0].get_ydata(), float)
            assert np.all((x > 0) & (x < 1)) and np.all((y >= 0) & (y <= 1)), \
                "Calibration: fitted curve leaves the probability range"
            # Recomputed here, not by calling the function that drew the curve; logaddexp
            # stays finite for extreme coefficients.
            z = intercept + slope * (np.log(x) - np.log1p(-x))
            assert np.allclose(y, np.exp(-np.logaddexp(0, -z)), atol=1e-6), \
                "Calibration: fitted curve is not the logit-scale slope/intercept model"
            passed.append("Calibration fitted curve follows the logit-scale model")
        # the x label is on the lowest axes: the histogram when there is one
        assert "predicted" in fig.axes[-1].get_xlabel().lower(), "Calibration: x not predicted"
        assert "observed" in ax.get_ylabel().lower(), "Calibration: y not observed"
        passed.append("Calibration predicted-vs-observed axes")

    elif kind == "dca":
        ax = fig.axes[0]
        assert len(ax.lines) >= 3, "DCA: fewer than 3 strategies (model/all/none) drawn"
        passed.append("DCA has model + treat-all + treat-none")
        treat_none = [ln for ln in ax.lines if np.allclose(ln.get_ydata(), 0.0)]
        assert treat_none, "DCA: treat-none (net benefit = 0) reference missing"
        passed.append("DCA treat-none reference present")
        assert "net benefit" in ax.get_ylabel().lower(), "DCA: y-label not net benefit"
        passed.append("DCA net-benefit y-label")
        assert has_text(ax, "treat all") and has_text(ax, "treat none"), \
            "DCA: treat-all / treat-none not labelled"
        passed.append("DCA reference strategies labelled")

    elif kind == "forest":
        ax = fig.axes[0]
        n = getattr(fig, "_mf_n_studies")
        # one horizontal CI whisker (2-point line, equal y) per study
        whiskers = [ln for ln in ax.lines
                    if len(ln.get_xdata()) == 2 and np.allclose(np.diff(ln.get_ydata()), 0.0)]
        assert len(whiskers) >= n, "forest: missing per-study CI whiskers"
        passed.append(f"forest per-study CI rows present ({n})")
        null = getattr(fig, "_mf_null")
        assert any(len(ln.get_xdata()) == 2 and np.allclose(ln.get_xdata(), [null, null])
                   for ln in ax.lines), "forest: null reference line missing"
        passed.append("forest null reference line present")
        assert any(isinstance(p, Polygon) and len(p.get_xy()) >= 4 for p in ax.patches), \
            "forest: pooled diamond missing"
        passed.append("forest pooled diamond present")
        assert len(ax.get_yticklabels()) >= n + 1, "forest: study/pooled row labels missing"
        passed.append("forest study + pooled row labels present")

    elif kind == "bland_altman":
        ax = fig.axes[0]
        assert ax.collections, "Bland–Altman: scatter of differences missing"
        passed.append("Bland–Altman difference scatter present")
        hlines = [ln for ln in ax.lines if np.allclose(np.diff(ln.get_ydata()), 0.0)]
        assert len(hlines) >= 3, "Bland–Altman: need bias + two limits-of-agreement lines"
        passed.append("Bland–Altman bias + 2 LoA lines present")
        loa_lo, loa_hi = getattr(fig, "_mf_loa")
        yvals = [float(ln.get_ydata()[0]) for ln in hlines]
        assert any(abs(y - loa_hi) < 1e-6 for y in yvals) and any(abs(y - loa_lo) < 1e-6 for y in yvals), \
            "Bland–Altman: LoA lines not at bias ± 1.96·SD"
        passed.append("Bland–Altman LoA at bias ± 1.96·SD")
        assert "difference" in ax.get_ylabel().lower() and "mean" in ax.get_xlabel().lower(), \
            "Bland–Altman: axes not difference-vs-mean"
        passed.append("Bland–Altman difference-vs-mean axes")

    elif kind == "confusion":
        ax = fig.axes[0]
        k = getattr(fig, "_mf_k")
        assert ax.images, "confusion: matrix image missing"
        passed.append("confusion matrix image present")
        cells = [t for t in ax.texts if t.get_text().strip().lstrip("-").isdigit()]
        assert len(cells) >= k * k, f"confusion: expected {k * k} annotated cells"
        passed.append(f"confusion all {k}×{k} cells annotated")
        assert "predicted" in ax.get_xlabel().lower() and "actual" in ax.get_ylabel().lower(), \
            "confusion: axes not Predicted/Actual"
        passed.append("confusion Predicted/Actual axes")

    elif kind == "mrmc_roc":
        ax = fig.axes[0]
        n = getattr(fig, "_mf_n_readers")
        curves = [ln for ln in ax.lines
                  if len(ln.get_xdata()) > 2]                          # multi-point ROC curves
        assert len(curves) >= n + 1, "MRMC-ROC: fewer curves than readers + averaged"
        passed.append(f"MRMC-ROC per-reader + averaged curves present ({n}+1)")
        diag = [ln for ln in ax.lines
                if len(ln.get_xdata()) == 2 and np.allclose(ln.get_xdata(), [0, 1])
                and np.allclose(ln.get_ydata(), [0, 1])]
        assert diag, "MRMC-ROC: chance diagonal missing"
        passed.append("MRMC-ROC chance diagonal present")
        assert has_text(ax, "auc"), "MRMC-ROC: averaged-AUC annotation missing"
        passed.append("MRMC-ROC averaged-AUC annotation present")
        assert "sensitiv" in ax.get_ylabel().lower(), "MRMC-ROC: y-label not sensitivity"
        passed.append("MRMC-ROC sensitivity y-label")

    elif kind == "manhattan":
        ax = fig.axes[0]
        assert ax.collections, "Manhattan: point scatter missing"
        passed.append("Manhattan scatter present")
        thr = getattr(fig, "_mf_threshold")
        assert any(np.allclose(ln.get_ydata(), thr) for ln in ax.lines
                   if np.allclose(np.diff(ln.get_ydata()), 0.0)), \
            "Manhattan: significance threshold line missing"
        passed.append("Manhattan significance threshold line present")
        yl = ax.get_ylabel().lower()
        assert "log" in yl and ("10" in yl or "log10" in yl or "−log" in yl or "-log" in yl), \
            "Manhattan: y-label not −log10(p)"
        passed.append("Manhattan −log10(p) y-label")

    elif kind == "timeline":
        ax = fig.axes[0]
        ne = getattr(fig, "_mf_n_events")
        assert any(np.allclose(ln.get_ydata(), 0.0) for ln in ax.lines), \
            "timeline: baseline axis missing"
        passed.append("timeline baseline present")
        assert ax.collections, "timeline: event markers missing"
        passed.append("timeline event markers present")
        assert len([t for t in ax.texts if t.get_text().strip()]) >= ne, \
            "timeline: an event label is missing"
        passed.append(f"timeline all {ne} event labels present")
        assert "time" in ax.get_xlabel().lower(), "timeline: x-axis not a time axis"
        passed.append("timeline time x-axis")

    else:
        raise AssertionError(f"unknown figure kind: {kind!r}")
    return passed


# ----------------------------------------------------------------- driver
def save_figure(fig: plt.Figure, stem: Path, dpi: int = 600) -> None:
    """Write PDF and EPS (vector: what journals ask for in graphs) and a PNG at ``dpi``, all at
    the figure's own size. No bbox_inches="tight": it would change the width."""
    for suffix in (".pdf", ".eps", ".png"):
        path = stem.with_name(stem.name + suffix)
        fig.savefig(path, dpi=dpi)
        assert path.stat().st_size > 2000, f"{path.name}: not written"


def render_all(inputs: dict, out_dir: Path, dpi: int = 600) -> dict:
    """Render each figure kind present in ``inputs``, save PDF, EPS and PNG, and assert structure.
    A kind may carry ``width_in`` (inches) to replace its default column width.
    Returns {kind: [passed checks]}. Raises on any structural violation."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, list[str]] = {}
    builders = {
        "km": lambda d, **kw: km_curve(d["groups"], d["max_follow_up"],
                                 time_unit=d.get("time_unit"), title=d.get("title", ""), **kw),
        # one model may be given flat, without the "models" list
        "roc": lambda d, **kw: roc_models(d.get("models") or [{"name": "Model", **d}],
                                    comparisons=d.get("comparisons"), title=d.get("title", ""), **kw),
        "calibration": lambda d, **kw: calibration_plot(
            d["pred_mean"], d["obs_freq"], slope=d["slope"], intercept=d.get("intercept"),
            citl=d.get("citl"),
            ci_low=d.get("ci_low"), ci_high=d.get("ci_high"),
            flexible=d.get("flexible"), predicted=d.get("predicted"), title=d.get("title", ""), **kw),
        "dca": lambda d, **kw: decision_curve(d["thresholds"], d["net_benefit_model"],
                                        d["prevalence"], **kw),
        "forest": lambda d, **kw: forest_plot(d["studies"], d["pooled"],
                                        null_value=d.get("null_value", 1.0),
                                        effect_label=d.get("effect_label", "Effect (95% CI)"),
                                        log_x=d.get("log_x", True), **kw),
        "bland_altman": lambda d, **kw: bland_altman(d["mean_vals"], d["diff_vals"],
                                               bias=d["bias"], sd_diff=d["sd_diff"], **kw),
        "confusion": lambda d, **kw: confusion_matrix(d["matrix"], d["labels"], **kw),
        "mrmc_roc": lambda d, **kw: mrmc_roc(d["readers"], d["averaged"],
                                       delta_auc=d.get("delta_auc"), **kw),
        "manhattan": lambda d, **kw: manhattan(d["x"], d["neglogp"], d["threshold"],
                                         labels=d.get("labels"),
                                         xlabel=d.get("xlabel", "Exposure / position"), **kw),
        "timeline": lambda d, **kw: clinical_timeline(d["events"],
                                                time_unit=d.get("time_unit", "days from admission"), **kw),
    }
    for kind, build in builders.items():
        if kind not in inputs:
            continue
        size = {"width": inputs[kind]["width_in"]} if inputs[kind].get("width_in") is not None else {}
        fig = build(inputs[kind], **size)
        results[kind] = assert_structure(fig)
        save_figure(fig, out_dir / kind, dpi)
        plt.close(fig)
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Render + structurally verify core clinical figures.")
    ap.add_argument("--inputs", required=True, help="JSON with one entry per figure (km, roc, calibration, "
                    "...); width_in in an entry sets its width in inches")
    ap.add_argument("--out-dir", required=True, help="directory for the PDF, EPS and PNG files")
    ap.add_argument("--dpi", type=int, default=600, help="PNG resolution (default 600). For a journal "
                    "that wants a 1200-dpi TIFF, use 1200 and convert with export_portal_tiff.py")
    args = ap.parse_args(argv)
    inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))
    try:
        results = render_all(inputs, Path(args.out_dir), args.dpi)
    except AssertionError as e:
        print(f"RENDER-FAIL: {e}", file=sys.stderr)
        return 1
    for kind, checks in results.items():
        print(f"OK [{kind}] {len(checks)} structural invariants: {'; '.join(checks)}")
    print(f"PASS: {len(results)} figure(s) rendered + structurally verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
