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
only_citl = r.calibration_plot(d["pred_mean"], d["obs_freq"], slope=d["slope"], citl=d["citl"])
r.assert_structure(only_citl)
assert not fits(only_citl), "fitted curve drawn from calibration-in-the-large"
PY

echo "PASS: 10 core figures render + structurally verify; the gate fails on a non-monotonic KM curve, a non-square confusion matrix, and a calibration fit drawn as a straight line on the probability scale."
