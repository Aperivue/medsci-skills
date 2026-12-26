#!/usr/bin/env bash
# Deterministic verifier for the core-figure render challenge (make-figures).
# Network-free. Renders the ten canonical clinical figures from a synthetic fixture and
# asserts each figure's load-bearing elements; then confirms the structural gate FAILS on
# mutated inputs (so the assertions are proven to bite). Exit 0 = all expectations hold.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
GEN="$HERE/../render_core_figures.py"
FIX="$HERE/fixture/synthetic_inputs.json"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

[ -f "$GEN" ] || { echo "ENV-ERR: render_core_figures.py missing" >&2; exit 2; }
python3 -c "import matplotlib, numpy" 2>/dev/null \
  || { echo "SKIP: matplotlib/numpy unavailable on this host"; exit 0; }

# (1) Positive: all ten figures render + every structural invariant holds.
python3 "$GEN" --inputs "$FIX" --out-dir "$TMP/out" >"$TMP/log" 2>&1 \
  || { echo "FAIL: valid fixture did not render/verify" >&2; cat "$TMP/log" >&2; exit 1; }
for k in km roc calibration dca forest bland_altman confusion mrmc_roc manhattan timeline; do
  [ -s "$TMP/out/$k.png" ] || { echo "FAIL: $k.png not written" >&2; exit 1; }
done
# printed size: one journal column (or two), 600 dpi, and vector copies with embedded fonts
python3 - "$(dirname "$GEN")" "$FIX" "$TMP" <<'PY' || { echo "FAIL: print size, resolution or format" >&2; exit 1; }
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import render_core_figures as r
inputs, tmp = json.load(open(sys.argv[2])), Path(sys.argv[3])
inputs = {k: v for k, v in inputs.items() if isinstance(v, dict)}
def pixels(path):  # width and height from the PNG header
    head = path.read_bytes()[16:24]
    return int.from_bytes(head[:4], "big"), int.from_bytes(head[4:], "big")
for kind in inputs:
    width, height = pixels(tmp / "out" / f"{kind}.png")
    assert width in (1962, 4098) and height <= 9.1 * 600, (kind, width, height)
    pdf = (tmp / "out" / f"{kind}.pdf").read_bytes()
    assert b"/FontFile2" in pdf and b"/Type3" not in pdf, f"{kind}: PDF fonts not embedded as TrueType"
    eps = tmp / "out" / f"{kind}.eps"
    assert eps.read_bytes().startswith(b"%!PS-Adobe") and eps.stat().st_size < 1e6, f"{kind}: EPS"
r.render_all({k: dict(v, width_in=5.0) for k, v in inputs.items()}, tmp / "wide", dpi=100)
for kind in inputs:
    assert pixels(tmp / "wide" / f"{kind}.png")[0] == 500, f"{kind}: width_in ignored"
    # no text below 6 pt at the printed size, none cut off, at any width a journal uses
    for size in (3.0, 3.27, 6.83):
        fig = {}
        keep, r.save_figure = r.save_figure, lambda f, *_: fig.update(f=f)
        close, r.plt.close = r.plt.close, lambda *_: None
        r.render_all({kind: dict(inputs[kind], width_in=size)}, tmp / "any")
        r.save_figure, r.plt.close = keep, close
        fig["f"].canvas.draw()
        drawn = fig["f"].get_tightbbox()                              # inches; everything visible
        assert drawn.x0 >= -0.01 and drawn.x1 <= size + 0.01 and drawn.y0 >= -0.01 \
            and drawn.y1 <= fig["f"].get_figheight() + 0.01, f"{kind} is cut off at {size} in: {drawn}"
        small = [t.get_text() for t in fig["f"].findobj(r.matplotlib.text.Text)
                 if t.get_text().strip() and t.get_fontsize() < 6]
        assert not small, (kind, small)
        close("all")
for wrong in (0, 89, "3.5"):                                          # 89: millimetres
    for kind in inputs:
        try:
            r.render_all({kind: dict(inputs[kind], width_in=wrong)}, tmp / "wrong")
        except AssertionError as e:
            assert "inches" in str(e), e
        else:
            sys.exit(f"{kind}: width {wrong!r} was NOT caught")
# odds-ratio axes: plain numbers that do not run into each other
for lo, hi in ((0.2, 5), (0.3, 3), (0.85, 1.2), (0.01, 90), (1e-4, 1e5), (1.1, 1.9), (0.8, 2.2), (0.97, 1.02)):
    est = (lo * hi) ** 0.5
    fig = r.forest_plot([dict(name="Study", est=est, lo=lo, hi=hi)], dict(est=est, lo=lo, hi=hi), width=3.0)
    fig.canvas.draw()
    labels = fig.axes[0].get_xticklabels()
    assert 3 <= len(labels) <= 7 and all(float(t.get_text()) for t in labels), (lo, hi, labels)
    assert not lo < 1 < hi or "1" in [t.get_text() for t in labels], ("forest: no tick at 1", lo, hi)
    boxes = [t.get_window_extent() for t in labels]
    assert not any(a.overlaps(b) for a, b in zip(boxes, boxes[1:])), ("forest ticks collide", lo, hi)
    r.plt.close(fig)
for names, slanted in ((["Normal", "Pneumonia", "Tuberculosis", "Nodule", "Effusion"], True),
                       ([f"Class {i}" for i in range(10)], True), (["Benign", "Malignant"], False),
                       (["No", "Contrast-enhanced magnetic resonance imaging"], False)):
    fig = r.confusion_matrix([[9] * len(names)] * len(names), names)
    fig.canvas.draw()
    ax = fig.axes[0]
    labels = ax.get_xticklabels()
    boxes = [t.get_window_extent() for t in labels]
    assert (labels[0].get_rotation() == 45) == slanted, names
    assert slanted or not any(a.overlaps(b) for a, b in zip(boxes, boxes[1:])), "confusion: names collide"
    assert ax.get_window_extent().width > 0.4 * fig.bbox.width, "confusion: labels squeeze the matrix"
many = [dict(name=f"Hernandez et al. 20{i:02d}a", est=1.2, lo=0.8, hi=1.9) for i in range(30)]
assert r.forest_plot(many, dict(est=1.2, lo=1.0, hi=1.4)).get_figheight() < 9, "forest: taller than a page"
r.plt.close("all")
# numbers at risk that would touch in one column take two; a fixed width is kept, with a warning
import warnings
times = list(range(0, 37, 3))
dense = [dict(name=n, time=[0, 12, 36], surv=[1, .8, .6], at_risk=dict(time=times, n=[4200 - 140 * i for i in range(13)]))
         for n in ("Arm A", "Arm B")]
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    fig = r.km_curve(dense, 36)
    assert not caught and abs(fig.get_figwidth() - r.DOUBLE_COLUMN) < 1e-9, "KM: dense table left in one column"
    fig.canvas.draw()
    cells = [t.get_window_extent() for t in fig.axes[1].texts if t.get_text().isdigit()]
    assert len(cells) == 26 and not any(a.overlaps(b) for i, a in enumerate(cells) for b in cells[i + 1:])
    assert abs(r.km_curve(dense, 36, width=3.27).get_figwidth() - 3.27) < 1e-9
    assert any("numbers at risk" in str(w.message) for w in caught), "KM: touching counts without a warning"
# near-equal counts stay readable: dark cell under white text, and the reverse
fig = r.confusion_matrix([[45, 40], [42, 48]], ["No", "Yes"])
image = fig.axes[0].images[0]
for t in fig.axes[0].texts:
    x, y = t.get_position()
    shade = sum(image.to_rgba([[image.get_array()[int(y), int(x)]]])[0, 0, :3]) / 3
    assert (t.get_color() == "white") == (shade < 0.7), "confusion: count hidden by its cell"
# a long label on the top hit stays below the title; a wide ROC plot is centred
fig = r.manhattan(range(1, 21), [1] * 19 + [8], 3, labels=[""] * 19 + ["Perfluorooctanoic acid"], width=3.27)
fig.canvas.draw()
assert not any(t.get_window_extent().overlaps(fig.axes[0].title.get_window_extent()) for t in fig.axes[0].texts)
roc = inputs["roc"]
fig = r.roc_curve(roc["fpr"], roc["tpr"], roc["auc"], operating_point=roc["operating_point"], width=7.5)
box = fig.axes[0].get_position()
assert abs(box.x0 + box.x1 - 1) < 0.01, "ROC: plot off-centre in a wide figure"
r.plt.close("all")
# long names: nothing cut off, and the legend stays off the data
ba, dca, scan = (inputs[k] for k in ("bland_altman", "dca", "manhattan"))
long_name = "Clinical, radiomics and deep learning combined model"
study = dict(est=1.3, lo=0.9, hi=1.9)
for width in (3.0, 3.27, 6.83):
    figs = [r.bland_altman(ba["mean_vals"], ba["diff_vals"], bias=-1234.5, sd_diff=400, width=width),
            r.decision_curve(dca["thresholds"], dca["net_benefit_model"], dca["prevalence"],
                             model_label=long_name, width=width),
            r.manhattan(scan["x"], scan["neglogp"], scan["threshold"], labels=scan.get("labels"), width=width),
            r.forest_plot([dict(study, name="Hernández-Rodríguez et al. 2019 (validation)"),
                           dict(study, name="Smith 2020")],
                          dict(study, label="Random-effects (REML, I2 = 32%)"),
                          effect_label="Odds ratio for in-hospital mortality (95% CI)", width=width)]
    for fig in figs:
        fig.canvas.draw()
        drawn, legend = fig.get_tightbbox(), fig.axes[0].get_legend()
        assert drawn.x0 >= -0.01 and drawn.x1 <= width + 0.01 and drawn.y0 >= -0.01, (fig._mf_kind, width, drawn)
        assert not legend or not legend.get_window_extent().overlaps(fig.axes[0].get_window_extent()), \
            (fig._mf_kind, "legend covers data")
        ticks = [t.get_window_extent() for t in fig.axes[0].get_xticklabels()]
        assert not any(a.overlaps(b) for a, b in zip(ticks, ticks[1:])), (fig._mf_kind, "x labels collide")
        rows = [t.get_window_extent() for t in fig.axes[0].get_yticklabels()]
        assert not any(a.overlaps(b) for i, a in enumerate(rows) for b in rows[i + 1:]), fig._mf_kind
    # events close together: every label readable and inside the figure
    events = [dict(time=t, label=l) for t, l in (
        (0, "Admission with fever and dyspnoea"), (1, "Chest CT"), (2, "Intubation and transfer to ICU"),
        (3, "Methylprednisolone started"), (5, "Bronchoscopy with lavage"), (6, "Extubation"),
        (60, "Discharge"))]
    fig = r.clinical_timeline(events, width=width)
    r.assert_structure(fig)
    fig.canvas.draw()
    boxes = [t.get_window_extent() for t in fig.axes[0].texts]
    assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1:]), "timeline: labels overlap"
    assert all(b.x0 >= 0 and b.x1 <= fig.bbox.x1 for b in boxes), "timeline: label cut off"
    assert any("Methylprednisolone" in t.get_text() for t in fig.axes[0].texts), "timeline: word broken"
    r.plt.close("all")
PY
grep -q "PASS: 10 figure" "$TMP/log" || { echo "FAIL: not all ten figures verified" >&2; cat "$TMP/log" >&2; exit 1; }

# (2) Negative — the assertions must actually fire on malformed inputs.
# (2a) a KM survival curve mutated to be non-monotonic.
python3 - "$FIX" "$TMP/bad_km.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
d["km"]["groups"][0]["surv"] = [1.0, 0.92, 0.95, 0.74, 0.68]  # 0.81 -> 0.95 (increasing)
json.dump(d, open(sys.argv[2], "w"))
PY
if python3 "$GEN" --inputs "$TMP/bad_km.json" --out-dir "$TMP/bk" >/dev/null 2>&1; then
  echo "FAIL: a non-monotonic KM survival curve was NOT caught" >&2; exit 1
fi
# (2b) a non-square confusion matrix (label/shape mismatch).
python3 - "$FIX" "$TMP/bad_cm.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
d["confusion"]["matrix"] = [[85, 15, 0], [10, 90, 0]]  # 2x3, not square
json.dump(d, open(sys.argv[2], "w"))
PY
if python3 "$GEN" --inputs "$TMP/bad_cm.json" --out-dir "$TMP/bc" >/dev/null 2>&1; then
  echo "FAIL: a non-square confusion matrix was NOT caught" >&2; exit 1
fi

# (2c) calibration: a straight intercept + slope*p line on the probability axes must fail,
#      and calibration-in-the-large alone must not produce a fitted curve.
python3 - "$(dirname "$GEN")" "$FIX" <<'PY' || { echo "FAIL: calibration curve checks" >&2; exit 1; }
import json, sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import render_core_figures as r
d = json.load(open(sys.argv[2]))["calibration"]

def fits(fig):
    return [ln for ln in fig.axes[0].lines if ln.get_label() == r.CALIBRATION_FIT_LABEL]

fig = r.calibration_plot(d["pred_mean"], d["obs_freq"], slope=d["slope"],
                         intercept=d["intercept"], citl=d["citl"])
r.assert_structure(fig)
line = fits(fig)[0]
# no extrapolation: the curve ends at the first and last observed points
span = [line.get_xdata()[0], line.get_xdata()[-1]]
assert r.np.allclose(span, [min(d["pred_mean"]), max(d["pred_mean"])]), span
# hand-computed: p = 0.5 has logit 0, so the curve passes through expit(intercept) there
import math
at_half = float(r.np.interp(0.5, line.get_xdata(), line.get_ydata()))
assert abs(at_half - 1 / (1 + math.exp(-d["intercept"]))) < 1e-4, at_half
# a line kept inside the axes, so that only the scale check can reject it
mild = r.calibration_plot(d["pred_mean"], d["obs_freq"], slope=0.8, intercept=0.1)
r.assert_structure(mild)
bad = fits(mild)[0]
bad.set_ydata(0.1 + 0.8 * bad.get_xdata())
try:
    r.assert_structure(mild)
except AssertionError as e:
    assert "logit-scale" in str(e), e
else:
    sys.exit("a straight line on the probability scale was NOT caught")
# a steep curve rounds to exactly 1.0 near p = 1 and is still valid
for steep in (5.5, 110.0):
    r.assert_structure(r.calibration_plot(d["pred_mean"], d["obs_freq"], slope=steep, intercept=0.0))
# the printed statistics stay outside the axes, so they cannot cover an observed point
fig.canvas.draw()
assert fig.axes[0].texts[0].get_window_extent().y0 >= fig.axes[0].get_window_extent().y1
# a dropped value must be noticed, not only a dropped word
box = fig.axes[0].texts[0]
box.set_text(box.get_text().replace(f"{d['citl']:.2f}", ""))
try:
    r.assert_structure(fig)
except AssertionError as e:
    assert "annotation missing" in str(e), e
else:
    sys.exit("a missing calibration-in-the-large value was NOT caught")
# flexible curve, band and histogram: drawn exactly as given, nothing covered or cut off
np = r.np
preds = np.linspace(0.02, 0.9, 200) ** 2
grid = np.linspace(0.01, 0.8, 50)
flex = {"pred": grid, "obs": grid ** 0.7, "ci_low": grid ** 0.7 - 0.05, "ci_high": grid ** 0.7 + 0.05}
args = dict(slope=d["slope"], intercept=d["intercept"], citl=d["citl"], ci_low=d["ci_low"],
            ci_high=d["ci_high"])
fig = r.calibration_plot(d["pred_mean"], d["obs_freq"], **args, flexible=flex, predicted=preds,
                         title="Calibration of the malignancy model in the external validation cohort")
r.assert_structure(fig)
fig.canvas.draw()
ax, strip = fig.axes
curve = next(ln for ln in ax.lines if ln.get_label() == "Flexible curve")
assert np.array_equal(curve.get_ydata(), flex["obs"]), "flexible curve altered"
band = next(c for c in ax.collections if "band" in str(c.get_label())).get_paths()[0].vertices
assert np.isclose(band[:, 1].max(), flex["ci_high"].max()) and np.isclose(band[:, 1].min(), flex["ci_low"].min())
assert sum(p.get_height() for p in strip.patches) == len(preds), "histogram lost predictions"
assert strip.get_xlim() == ax.get_xlim() and abs(strip.get_window_extent().x0 - ax.get_window_extent().x0) < 0.5
boxes = [t.get_window_extent() for t in [ax.title, ax.texts[0], strip.xaxis.label, *strip.get_legend().get_texts()]]
for a, b in zip(boxes, boxes[1:]):
    assert b.y1 <= a.y0 + 0.5, "calibration: labels overlap"
assert all(b.x0 >= 0 and b.x1 <= fig.bbox.x1 and b.y0 >= 0 and b.y1 <= fig.bbox.y1 for b in boxes), "cut off"
assert len(strip.get_legend().get_texts()) == 5
for bad, why in ((dict(flexible=dict(flex, pred=grid[::-1])), "increasing"),
                 (dict(flexible=dict(flex, pred=np.linspace(0.01, 0.95, 50)), predicted=preds), "past"),
                 (dict(flexible=dict(flex, ci_high=None)), "both"),
                 (dict(flexible={k: v * 100 if k != "pred" else v for k, v in flex.items()}), "scale"),
                 (dict(flexible=dict(flex, ci_low=flex["obs"] + 0.1, ci_high=flex["obs"] + 0.2)), "match"),
                 (dict(flexible=dict(flex, ci_low=flex["ci_low"] * float("nan"))), "missing"),
                 (dict(predicted=[0.2, 1.4]), "between 0 and 1")):
    try:
        r.calibration_plot(d["pred_mean"], d["obs_freq"], **args, **bad)
    except AssertionError as e:
        assert why in str(e), e
    else:
        sys.exit(f"bad calibration input was NOT caught ({why})")
big = r.calibration_plot(d["pred_mean"], d["obs_freq"], **args, predicted=np.full(400000, 0.01))
big.canvas.draw()
assert big.axes[1].yaxis.label.get_window_extent().x0 >= 0, "histogram label cut off"
r.plt.close(big)
# one observed point gives the curve no range to span
try:
    r.calibration_plot([0.3], [0.4], slope=0.9, intercept=0.1)
except AssertionError as e:
    assert "two different" in str(e), e
else:
    sys.exit("a fitted curve with no visible extent was NOT caught")
only_citl = r.calibration_plot(d["pred_mean"], d["obs_freq"], slope=d["slope"], citl=d["citl"])
r.assert_structure(only_citl)
assert not fits(only_citl), "fitted curve drawn from calibration-in-the-large"
PY

# (2d) layout: the KM time axis is visible, each count sits under its own labelled time, and
#      axis labels, row names and legend entries stay apart; the ROC statistics are printed once, clear of the legend.
python3 - "$(dirname "$GEN")" "$FIX" <<'PY' || { echo "FAIL: KM/ROC layout checks" >&2; exit 1; }
import copy, json, sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import render_core_figures as r
d = json.load(open(sys.argv[2]))

def shown(ax, artists):
    return [(a.get_text(), a.get_window_extent()) for a in artists if ax.axison and a.get_text()]

def no_overlap(boxes):
    for i, (a, box) in enumerate(boxes):
        for b, other in boxes[i + 1:]:
            assert not box.overlaps(other), f"labels overlap: {a!r} and {b!r}"

base = d["km"]["groups"]
for n in (1, 2, 5):
    groups = [dict(copy.deepcopy(base[i % 2]), name=f"Treatment group {i}") for i in range(n)]
    for unit, label in (("days", "Time (days)"), (None, "Time")):
        fig = r.km_curve(groups, d["km"]["max_follow_up"], time_unit=unit)
        r.assert_structure(fig)
        fig.canvas.draw()
        ax, table = fig.axes
        assert label in [text for text, _ in shown(ax, [ax.xaxis.label])], "KM: no time axis label"
        ticks = {t.get_text(): t.get_window_extent() for t in ax.get_xticklabels()}
        assert list(ticks) == [str(t) for t in groups[0]["at_risk"]["time"]], ticks
        cells = [(t.get_text(), t.get_window_extent()) for t in table.texts]
        for g in groups:  # each count is in its own group's row, below its own time
            row = next(box for text, box in cells if text == g["name"])
            for time, count in zip(*g["at_risk"].values()):
                tick = ticks[str(time)]
                mid = (tick.x0 + tick.x1) / 2
                assert any(text == str(count) and abs((box.x0 + box.x1) / 2 - mid) < 1.5
                           and abs((box.y0 + box.y1) / 2 - (row.y0 + row.y1) / 2) < 3
                           for text, box in cells), f"KM: {g['name']} {count} is not under {time}"
        no_overlap(cells + list(ticks.items()) + shown(ax, [ax.xaxis.label]))
        r.plt.close(fig)

def km_labels(*at_risk_times, end=24):
    fig = r.km_curve([dict(copy.deepcopy(g), at_risk={"time": t, "n": [9] * len(t)},
                           name=g["name"] + "\n(treated)")
                      for g, t in zip(base, at_risk_times)], end)
    fig.canvas.draw()
    ax, table = fig.axes
    labels = shown(ax, ax.get_xticklabels())
    no_overlap(labels)
    # row names only: counts are never dropped, so in a table this dense they may touch
    no_overlap([(t.get_text(), t.get_window_extent()) for t in table.texts if t.get_text() != "9"])
    marks = {*ax.get_xticks(), *ax.get_xticks(minor=True)}
    assert marks >= {t for ts in at_risk_times for t in ts}, "KM: a reported time has no tick"
    return [text for text, _ in labels]

assert km_labels([0, 6, 12], [0, 6, 12]) == ["0", "6", "12", "24"], "end of follow-up not labelled"
assert km_labels([0, 6, 12, 18, 24], [0, 6, 12, 18]) == ["0", "6", "12", "18", "24"]
assert len(km_labels([0, 6, 12], [0, 6.1, 12.2])) == 4
assert len(km_labels([], [])) >= 3, "KM: axis lost its numbers"
quarters = list(range(0, 1801, 90))
assert len(km_labels(quarters, quarters, end=1825)) >= 5
late = [0, 1, 3, 6, 12, 24, 36, 48, 59]
assert km_labels(late, late, end=60)[-1] == "59"
# a label is the exact time, never a rounded one
years = [0, 365.25, 730.5, 1095.75]
assert km_labels(years, years, end=1095.75) == ["0", "365.25", "730.5", "1095.75"]

# long group names wrap instead of running off the figure
long_names = [dict(g, name=f"{g['name']} neoadjuvant chemoradiotherapy plus surgery") for g in base]
fig = r.km_curve(long_names, 24, time_unit="months")
fig.canvas.draw()
ax, table = fig.axes
rows = [(t.get_text(), t.get_window_extent()) for t in table.texts]
no_overlap(rows)
for box in [ax.get_legend().get_window_extent(), *(b for _, b in rows)]:
    assert box.x0 >= 0 and box.x1 <= fig.bbox.x1, "KM: a group name runs off the figure"
assert ax.get_legend().get_window_extent().x1 <= ax.get_window_extent().x1, "KM: legend leaves the axes"
r.plt.close(fig)
math = r"Tumour SUV $\mathrm{max} \geq 10$ group"
fig = r.km_curve([dict(base[0], name=math)], 24)
assert fig.axes[0].get_legend().get_texts()[0].get_text() == math, "KM: mathtext broken over lines"
r.plt.close(fig)

m = d["mrmc_roc"]
for fig, auc in (
    (r.roc_curve(d["roc"]["fpr"], d["roc"]["tpr"], d["roc"]["auc"],
                 operating_point=d["roc"]["operating_point"]), d["roc"]["auc"]),
    (r.mrmc_roc(m["readers"], m["averaged"], delta_auc={"value": 0.06, "margin": 0.05}),
     m["averaged"]["auc"]),
):
    r.assert_structure(fig)
    fig.canvas.draw()
    ax = fig.axes[0]
    legend = ax.get_legend().get_texts()
    assert sum(f"AUC = {auc:.3f}" in t.get_text() for t in [*legend, *ax.texts]) == 1, "AUC not printed once"
    no_overlap(shown(ax, [*legend, *ax.texts]))
def roc_legend(fig):
    """Legend rows, after checking that they fit in the figure below the axis label."""
    r.assert_structure(fig)
    fig.canvas.draw()
    ax = fig.axes[0]
    texts = ax.get_legend().get_texts()
    no_overlap(shown(ax, [ax.xaxis.label, *texts]))
    for t in texts:
        box = t.get_window_extent()
        assert box.x1 <= fig.bbox.x1 and box.y0 >= 0, f"ROC: legend row cut off: {t.get_text()!r}"
        assert box.x0 >= 0
        assert box.y1 <= ax.xaxis.label.get_window_extent().y0, "ROC: legend reaches the plot"
    return [t.get_text().replace("\n", " ") for t in texts]

roc = d["roc"]
arm = dict(fpr=roc["fpr"], tpr=roc["tpr"], operating_point=roc["operating_point"])
trio = [dict(arm, name=n, auc=a, auc_ci=ci) for n, a, ci in (
    ("Deep learning model", 0.862, [0.821, 0.903]), ("Radiomics model", 0.79, [0.741, 0.839]),
    ("Clinical model with age, sex and laboratory findings", 0.7, [0.64, 0.76]))]
tests = [{"label": "Deep learning − radiomics", "diff": 0.072, "ci": [0.02, 0.124], "p": 0.0068,
          "test": "DeLong"}, {"diff": 0.162, "p": 0.00001}]
fig = r.roc_models(trio, comparisons=tests)
rows = roc_legend(fig)
for expected in ("Deep learning model: AUC = 0.862 (95% CI 0.821–0.903)",
                 "Radiomics model: AUC = 0.790 (95% CI 0.741–0.839)",
                 "Radiomics model: Youden point",
                 "Deep learning − radiomics: 0.072 (95% CI 0.020 to 0.124), P = 0.007 (DeLong)",
                 "AUC difference: 0.162, P < 0.001"):
    assert expected in rows, (expected, rows)
curves = [ln for ln in fig.axes[0].lines if len(ln.get_xdata()) > 2]
assert len({str(ln._unscaled_dash_pattern) for ln in curves}) == len({ln.get_color() for ln in curves}) == 3, \
    "ROC: models differ by colour only"
assert roc_legend(r.roc_curve(roc["fpr"], roc["tpr"], 0.862, auc_ci=[0.821, 0.903],
                              operating_point=roc["operating_point"]))[0] \
    == "Model: AUC = 0.862 (95% CI 0.821–0.903)"
# many rows and a long title still fit; signs and P values are printed as an editor expects
many = [dict(trio[i % 3], name=f"Model {i}") for i in range(6)]
for n, pairs in ((6, []), (6, tests * 3), (2, tests)):
    fig = r.roc_models(many[:n], comparisons=pairs,
                       title="External validation of three models for malignant nodule detection on chest CT")
    roc_legend(fig)
    box = fig.axes[0].title.get_window_extent()
    assert box.x0 >= 0 and box.x1 <= fig.bbox.x1 and box.y1 <= fig.bbox.y1, "ROC: title cut off"
    r.plt.close(fig)
rows = roc_legend(r.roc_models(trio, comparisons=[
    {"diff": -0.05, "ci": [-0.1, 0.0], "p": 0.0496}, {"diff": 0.07, "ci": [0.0004, 0.14], "p": 0.9999}]))
assert rows[-2:] == ["AUC difference: −0.050 (95% CI −0.100 to 0.000), P = 0.0496",
                     "AUC difference: 0.070 (95% CI 0.0004 to 0.140), P > 0.99"], rows
for bad in (lambda: r.roc_models([dict(trio[0], auc=float("nan"), auc_ci=None)]),
            lambda: r.roc_models(trio, comparisons=[{"diff": 0.1, "p": 5}]),
            lambda: r.roc_models(trio, comparisons=[{"diff": float("nan")}]),
            lambda: r.roc_models(trio[:1], comparisons=tests)):
    try:
        bad()
    except AssertionError:
        pass
    else:
        sys.exit("an impossible AUC, difference, P value or comparison was NOT caught")
for bad in (lambda: r.roc_models([dict(trio[0], auc_ci=[0.7, 0.8])]),
            lambda: r.roc_models(trio, comparisons=[{"diff": 0.1, "ci": [0.2, 0.3]}])):
    try:
        bad()
    except AssertionError as e:
        assert "does not contain" in str(e), e
    else:
        sys.exit("a confidence interval that excludes its estimate was NOT caught")
assert any("0.060 (margin 0.050)" in t.get_text() for t in legend), "ΔAUC missing"
PY

echo "PASS: 10 core figures render + structurally verify; the gate fails on a non-monotonic KM curve, a non-square confusion matrix, and a calibration fit drawn as a straight line on the probability scale."
