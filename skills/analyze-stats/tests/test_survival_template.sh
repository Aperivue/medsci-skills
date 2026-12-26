#!/usr/bin/env bash
# Test the survival_analysis.py template hardening (A1):
#   - median survival reported WITH a 95% CI (not a bare point estimate)
#   - Cox events-per-variable (EPV) gate
#   - cluster-robust (sandwich) SE for nested observation units
# Static assertions always run (CI-safe, no heavy deps). A runtime smoke runs
# only when lifelines is importable; otherwise it SKIPs (never fails CI).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TPL="$HERE/../references/templates/survival_analysis.py"
PASS=0
FAIL=0
ok()  { echo "  PASS: $1"; PASS=$((PASS+1)); }
bad() { echo "  FAIL: $1"; FAIL=$((FAIL+1)); }

# --- static: the template must compile + contain the hardened code paths ---
python3 -m py_compile "$TPL" 2>/dev/null && ok "template compiles" || bad "template syntax error"

grep -q "def median_with_ci" "$TPL" && ok "median_with_ci helper present" || bad "no median_with_ci helper"
grep -q "median_survival_times" "$TPL" && ok "imports median CI util" || bad "median CI util not imported"
# no bare median print left behind (the old `Median survival = {med:.1f}` form)
grep -qE 'Median survival[^\n]*median_survival_time_' "$TPL" && bad "bare median print still present" || ok "no bare median print"
grep -q "cluster_col" "$TPL" && ok "Cox cluster_col (robust SE) param" || bad "no cluster_col param"
grep -q -- "--cluster" "$TPL" && ok "--cluster CLI arg" || bad "no --cluster CLI arg"
grep -qiE "EPV =|EPV <" "$TPL" && ok "Cox EPV gate present" || bad "no Cox EPV gate"
# ST-8: the Cox fit must not be ridge-penalised by default (it shrank HR 2.05 -> 1.86)
grep -q "CoxPHFitter(penalizer=0.1)" "$TPL" && bad "Cox fit penalised by default" || ok "Cox fit unpenalised by default"
grep -q -- "--penalizer" "$TPL" && ok "penalisation is an explicit opt-in (--penalizer)" || bad "no --penalizer opt-in"
# ST-34: number at risk is #{T >= t}, not the event table's previous risk set
grep -q 'event_table\["at_risk"\]' "$TPL" && bad "at-risk read from the event table" || ok "at-risk counted from durations"

# --- runtime smoke (optional, lifelines required) ---
if python3 -c "import lifelines" 2>/dev/null; then
  WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
  python3 - "$WORK" <<'PY'
import csv, os, sys, random
random.seed(0)
work = sys.argv[1]
rows = [("t", "e", "g", "age", "pid")]
for i in range(120):
    rows.append((round(random.expovariate(1/12), 2), int(random.random() < 0.6),
                 "A" if i % 2 else "B", round(40 + random.gauss(0, 10), 1), i // 2))
with open(os.path.join(work, "s.csv"), "w", newline="") as f:
    csv.writer(f).writerows(rows)
PY
  OUT="$(python3 "$TPL" --input "$WORK/s.csv" --time t --event e --group g \
        --covariates age --cluster pid --output "$WORK/o" 2>&1)"
  echo "$OUT" | grep -q "95% CI" && ok "runtime: median prints 95% CI" || bad "runtime: median CI missing"
  echo "$OUT" | grep -q "EPV =" && ok "runtime: EPV line printed" || bad "runtime: EPV missing"
  echo "$OUT" | grep -q "cluster-sandwich" && ok "runtime: cluster SE applied" || bad "runtime: cluster SE missing"
  OUT2="$(python3 "$TPL" --input "$WORK/s.csv" --time t --event e --group g \
        --covariates age --rmst-t 10 --output "$WORK/p" 2>&1)"
  echo "$OUT2" | grep -qE "RMST difference .*95% CI" && ok "runtime: RMST difference with CI" || bad "runtime: RMST difference missing"
  python3 - "$TPL" "$WORK" <<'PY' && ok "runtime: default HR = unpenalised MLE; RMST SE matches survival::survfit" || bad "runtime: HR penalised or RMST SE wrong"
import importlib.util, sys
import pandas as pd
from lifelines import CoxPHFitter
tpl, work = sys.argv[1], sys.argv[2]
saved = pd.read_csv(f"{work}/p_cox_results.csv", index_col=0)
d = pd.read_csv(f"{work}/s.csv")[["t", "e", "age"]]
mle = CoxPHFitter().fit(d, "t", "e").params_["age"]
assert abs(saved.loc["age", "coef"] - mle) < 1e-8, (saved.loc["age", "coef"], mle)
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("surv", tpl)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
# R: summary(survfit(Surv(c(1,2,3,4), c(1,1,0,1)) ~ 1), rmean = 3.5) -> 2.5, se 0.53033
r, se = m.rmst_with_se([1, 2, 3, 4], [1, 1, 0, 1], 3.5)
assert abs(r - 2.5) < 1e-9 and abs(se - 0.5303301) < 1e-6, (r, se)
PY
  python3 - "$TPL" "$WORK" <<'PY' && ok "runtime: numbers at risk sit under their ticks, no overlapping labels" || bad "runtime: at-risk table misplaced"
import importlib.util, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
tpl, work = sys.argv[1], sys.argv[2]
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("surv", tpl)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
rng = np.random.RandomState(1)
plt.close = lambda *a, **k: None            # keep the figure for inspection
# 1, 2 and 5 groups; 3000 rows give four-digit counts in the first column
# (scale, decimals): months; whole days, where many times equal a labelled time; fractions of a year
for groups, scale, digits in ((None, 20, 6), (["Control", "AI-assisted reading"], 600, 0),
                              (["I", "II", "III", "IV", "Unknown stage"], 0.3, 2)):
    d = pd.DataFrame({"t": (rng.exponential(scale, 3000).clip(scale / 200, 2.97 * scale)).round(digits),
                      "e": rng.binomial(1, 0.6, 3000)})
    if groups:
        d["g"] = rng.choice(groups, 3000)
    m.km_analysis(d, "t", "e", "g" if groups else None, "Months", f"{work}/geom")
    fig = plt.gcf(); fig.canvas.draw()
    km, risk = fig.axes
    ticks = km.get_xticks()
    assert len(ticks) >= 4, ticks
    printed = [float(t.get_text()) for t in km.get_xticklabels()]   # what the reader sees
    names = sorted(groups) if groups else ["All"]
    counts = [t for t in risk.texts if t.get_text().isdigit()]
    assert len(counts) == len(names) * len(ticks), (len(counts), names)
    box = lambda t: t.get_window_extent()
    for k, name in enumerate(names):
        times = d["t"] if groups is None else d.loc[d["g"] == name, "t"]
        row = next(t for t in risk.texts if t.get_text() == (name if groups else "All"))
        for j, x in enumerate(ticks):
            text = counts[k * len(ticks) + j]
            assert int(text.get_text()) == int((times >= printed[j]).sum()), (name, printed[j], text.get_text())
            assert abs(box(text).y0 + box(text).y1 - box(row).y0 - box(row).y1) < 6, (name, "wrong row")
            drawn = (box(text).x0 + box(text).x1) / 2
            assert abs(drawn - km.transData.transform((x, 0))[0]) < 1.5, (name, x, drawn)
    labels = [t for t in list(risk.texts) + km.get_xticklabels() + [km.xaxis.label] if t.get_text()]
    for a in range(len(labels)):
        for b in range(a):
            assert not box(labels[a]).overlaps(box(labels[b])), (labels[a].get_text(), labels[b].get_text())
PY
  python3 - "$TPL" "$WORK" <<'PY' && ok "runtime: rows without a group leave the KM figure and log-rank P unchanged" || bad "runtime: rows without a group change the KM analysis"
import importlib.util, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
tpl, work = sys.argv[1], sys.argv[2]
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("surv", tpl)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
plt.close = lambda *a, **k: None            # keep the figure for inspection
rng = np.random.RandomState(0)
for names in (["A", "B"], ["A", "B", "C"]):
    full = pd.DataFrame({"t": rng.uniform(1, 24, 90), "e": rng.binomial(1, 0.6, 90),
                         "g": rng.choice(names, 90)})
    late = pd.DataFrame({"t": [60.0] * 6, "e": [1] * 6, "g": [None] * 6})
    seen = []
    for d in (full, pd.concat([full, late], ignore_index=True)):
        m.km_analysis(d, "t", "e", "g", "Months", f"{work}/nogroup")
        km, risk = plt.gcf().axes
        seen.append((km.get_xlim(), [t.get_text() for t in [*km.texts, *risk.texts]]))
    assert seen[0] == seen[1], seen
# one group: nothing to compare, so no P value is printed
m.km_analysis(full[full["g"] == "A"], "t", "e", "g", "Months", f"{work}/nogroup")
assert not any("Log-rank" in t.get_text() for t in plt.gcf().axes[0].texts)
# a wholly empty group column falls back to one curve for everyone
m.km_analysis(full.assign(g=None), "t", "e", "g", "Months", f"{work}/nogroup")
assert "All" in [t.get_text() for t in plt.gcf().axes[1].texts]
PY
else
  echo "  SKIP: lifelines not installed (static checks only)"
fi

echo ""
echo "test_survival_template: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
