#!/usr/bin/env bash
# Regression tests for references/templates/multiverse_analysis.py (synthetic data only).
# Known answers are closed forms or a second, independent calculation, not stored output.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$HERE/../references/templates/multiverse_analysis.py"
if ! python3 -c "import numpy, pandas, scipy, matplotlib, statsmodels, patsy" 2>/dev/null; then
  echo "SKIPPED: numpy/pandas/scipy/matplotlib/statsmodels missing; nothing was checked"
  exit 0
fi
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
python3 - "$T" "$WORK" <<'PY'
import contextlib, copy, importlib.util, io, json, os, shutil, sys, warnings
import numpy as np, pandas as pd

T, WORK = sys.argv[1:]
spec = importlib.util.spec_from_file_location("mv", T)
mv = importlib.util.module_from_spec(spec); spec.loader.exec_module(mv)
failures = 0

def check(ok, message):
    global failures
    failures += not ok
    print(("  PASS: " if ok else "  FAIL: ") + message)

def cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mv.main(list(args))
    return code, out.getvalue() + err.getvalue()

def close(a, b, tol=1e-7):
    return bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) < tol))

def se(r):
    return (r["ci_upper"] - r["ci_lower"]) / 2 / mv.Z

def raises(fn, text):
    try:
        fn()
    except Exception as e:
        return text in str(e)
    return False

print("--- risk_difference ---")
rng = np.random.default_rng(1)
n = 1200
d = pd.DataFrame({"z": rng.binomial(1, 0.4, n)})
d["t"] = rng.binomial(1, 0.3 + 0.3 * d.z)
d["y"] = rng.binomial(1, 0.1 + 0.2 * d.z + 0.05 * d.t)
rd = lambda data, cov, method, target, **k: mv.risk_difference(data, outcome="y", treatment="t", covariates=cov, method=method, target=target, **k)
p1, p0, n1, n0 = d.y[d.t == 1].mean(), d.y[d.t == 0].mean(), (d.t == 1).sum(), (d.t == 0).sum()
wald = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
for method in ("standardise", "weight"):
    r = rd(d, [], method, "all")
    check(close([r["estimate"], se(r)], [p1 - p0, wald]), f"{method}, no covariates: difference in proportions and its Wald SE")
risks = d.groupby(["z", "t"]).y.mean().unstack()
for target, share in (("all", d.z.value_counts(normalize=True)), ("treated", d.z[d.t == 1].value_counts(normalize=True))):
    r = rd(d, ["z"], "weight", target)
    check(close(r["estimate"], ((risks[1] - risks[0]) * share).sum()), f"weight, {target}: equals direct standardisation over the strata")
big = pd.concat([d.assign(id=range(n))] * 2)
for method in ("standardise", "weight"):
    a, b = rd(d, ["z"], method, "all"), rd(big, ["z"], method, "all", cluster="id")
    check(close([a["estimate"], se(a)], [b["estimate"], se(b)], 1e-4), f"{method}: every patient entered twice, clustered, gives the same SE")
boot = np.random.default_rng(2)
for method, target in (("standardise", "all"), ("weight", "all"), ("weight", "treated")):
    reps = [rd(d.iloc[boot.integers(0, n, n)], ["z"], method, target)["estimate"] for _ in range(400)]
    ratio = se(rd(d, ["z"], method, target)) / np.std(reps)
    check(0.88 < ratio < 1.12, f"{method}, {target}: SE agrees with a bootstrap (ratio {ratio:.2f})")
sep = d.assign(rare=0); sep.loc[sep.index[(sep.t == 0)][:8], "rare"] = 1
check(raises(lambda: rd(sep, ["rare"], "weight", "all"), "separation"), "a group in which nobody was treated is an error, not an estimate")
check(raises(lambda: rd(d.assign(z2=d.z), ["z", "z2"], "standardise", "all"), "collinear"), "collinear covariates are an error")

check(raises(lambda: rd(d, ["z"], "weight", "all", truncate=0.99), "percentile"), "truncate = 0.99 is refused: it would cap almost every weight")
null = []
for i in range(300):
    g = np.repeat(np.arange(10), 40)
    c = pd.DataFrame({"g": g, "t": g % 2, "y": boot.binomial(1, np.clip(0.3 + boot.normal(0, 0.1, 10), 0.02, 0.98)[g])})
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = rd(c, [], "standardise", "all", cluster="g")
    null.append(r["ci_lower"] < 0 < r["ci_upper"])
check(np.mean(null) > 0.90, f"10 clusters, no effect: 95% CI covers in {np.mean(null):.0%}")
check(any("only 10 clusters" in str(w.message) for w in caught), "few clusters give a warning")

capped = []
for _ in range(500):
    x = boot.normal(size=400); treat = boot.binomial(1, 1 / (1 + np.exp(-1.3 * x)))
    s = pd.DataFrame({"x": x, "t": treat, "y": boot.binomial(1, 1 / (1 + np.exp(1.2 - 0.6 * x)))})
    r = rd(s, ["x"], "weight", "all", truncate=95)
    capped.append((r["estimate"], se(r)))
ratio = np.mean([c[1] for c in capped]) / np.std([c[0] for c in capped])
check(0.9 < ratio < 1.1, f"capped weights: SE agrees with the spread over new samples (ratio {ratio:.2f})")
few = d.assign(y=np.where(d.t == 1, 0, d.y))
check(all(raises(lambda: rd(few, ["z"], method, "all"), "nobody in the treated group") for method in ("standardise", "weight")),
      "no event in one group is an error: the interval would leave that group out")

print("--- auc_difference ---")
m = 90
y = np.r_[np.ones(m // 3), np.zeros(m - m // 3)]
a = pd.DataFrame({"y": y, "s1": (rng.normal(0, 1, m) + y).round(1), "s2": (rng.normal(0, 1, m) + 0.3 * y).round(1)})
def delong(data):
    S = []
    for s in ("s1", "s2"):
        P, N = data[s][data.y == 1].to_numpy()[:, None], data[s][data.y == 0].to_numpy()[None, :]
        S.append((P > N) + 0.5 * (P == N))
    D = S[0] - S[1]
    return D.mean(), np.sqrt(D.mean(1).var(ddof=1) / D.shape[0] + D.mean(0).var(ddof=1) / D.shape[1])
auc = lambda data, **k: mv.auc_difference(data, outcome="y", score="s1", comparator="s2", **k)
r = auc(a)
check(close([r["estimate"], se(r)], delong(a)), "paired AUC difference and SE equal DeLong computed over all pairs, with ties")
gap = a.copy(); gap.loc[[0, 1, 50], "s1"] = np.nan
check(close(auc(gap)["estimate"], delong(gap.dropna())[0]), "unreadable = exclude drops the pair")
check(close(auc(gap, unreadable="lowest")["estimate"], delong(gap.fillna(-99))[0]), "unreadable = lowest ranks it last")

print("--- plan and run ---")
code, _ = cli("demo", "--kind", "cohort", "--out", f"{WORK}/c")
cfg = f"{WORK}/c/multiverse.json"
code, text = cli("run", "--config", cfg)
check(code == 2 and "run `plan` first" in text, "run refuses without a plan file")
code, text = cli("plan", "--config", cfg)
check(code == 0 and "48 analyses" in text and not os.path.exists(f"{WORK}/c/multiverse_output"), "plan lists 48 analyses and writes no result")
check(cli("plan", "--config", cfg)[0] == 2, "plan does not overwrite an existing plan")
code, text = cli("run", "--config", cfg)
res = pd.read_csv(f"{WORK}/c/multiverse_output/multiverse_results.csv")
check(code == 0 and len(res) == 48 and (res.status == "failed").sum() == 16 and res[res.status == "failed"].detail.str.contains("separation").all(),
      "all 48 analyses are in the CSV, 16 failed with the reason")
check("48 planned, 32 estimated, 16 failed" in text and "Changes since the plan file.** None" in text, "summary counts the failures")
check(text.count("## Target ") == 4 and "%" not in text.replace("95% CI", ""), "four targets apart; no percentage of analyses anywhere")
check(all(os.path.getsize(f"{WORK}/c/multiverse_output/multiverse_target{i}.{e}") > 5000 for i in range(1, 5) for e in ("png", "pdf")), "one figure per target")
main = res[(res["AKI definition"] == "strict") & (res["Patients the number applies to"] == "all scanned")]
ok = main[main.status == "estimated"]
moves = {x["Choice"]: x for x in mv.drivers(main, ["Kidney function", "Comorbidity", "Adjustment"], False)}
by_hand = max(g.estimate.max() - g.estimate.min() for _, g in ok.groupby(["Comorbidity", "Adjustment"]) if len(g) > 1)
check(close(moves["Kidney function"]["Largest move"], by_hand) and moves["Kidney function"]["Comparisons"] == "6 planned; 4 complete, 0 missing an option, 2 impossible",
      "movement by choice matches a direct calculation and counts the comparisons lost to failures")

conf = json.load(open(cfg))
def variant(name, edit, plan=False):
    c = copy.deepcopy(conf); edit(c)
    shutil.copytree(f"{WORK}/c", f"{WORK}/{name}", ignore=shutil.ignore_patterns("multiverse_output", *(["multiverse_plan.json"] if plan else [])))
    json.dump(c, open(f"{WORK}/{name}/multiverse.json", "w"))
    return f"{WORK}/{name}/multiverse.json"
def drop(c):
    del c["choices"][4]["options"]["weighting, capped at 99th percentile"]; c["weakens_if"] = "something easier"
code, text = cli("run", "--config", variant("changed", drop))
check(code == 0 and "option removed: weighting, capped" in text and "weakens_if changed; it was:" in text
      and "(from the plan file).** Claim: contrast" in text and "now:** something easier" in text, "options and rules changed after the plan are reported")
code, text = cli("run", "--config", variant("primary", lambda c: c["primary"].update(Comorbidity="separate diagnoses")))
check(code == 1 and "PRIMARY analysis failed" in text, "a failed primary analysis exits 1 and is not replaced")
bad = {
    "changes_target must be": lambda c: c["choices"][0].pop("changes_target"),
    "say in 'why'": lambda c: c["choices"][0].update(why=""),
    "needs a decision_source": lambda c: c.pop("decision_source"),
    "given twice": lambda c: c["base"].update(method="weight"),
    "are the same analysis": lambda c: c["choices"][3]["options"].update(copy=c["choices"][3]["options"]["score"]),
    "unexpected keyword": lambda c: c["base"].update(covariate=["age"]),
    "no column 'aki'": lambda c: c["choices"][0]["options"]["strict"].update(outcome="aki"),
    "name 'egrf' is not defined": lambda c: c["choices"][2]["options"].update({"eGFR, linear": {"covariates": ["egrf"]}}),
    "reserved for a result column": lambda c: c["choices"][0].update(name="n"),
    "status must start": lambda c: c.update(status="planned"),
}
for i, (message, edit) in enumerate(bad.items()):
    code, text = cli("plan", "--config", variant(f"bad{i}", edit, plan=True))
    check(code == 2 and message in text, f"config error is caught: {message}")

print("--- custom fit on a ratio scale ---")
os.makedirs(f"{WORK}/r")
pd.DataFrame({"x": [1.0, 2.0]}).to_csv(f"{WORK}/r/d.csv", index=False)
open(f"{WORK}/r/fit.py", "w").write("def hr(df, a, b):\n    e = a * b\n    if e == 9: raise RuntimeError('no convergence')\n"
                                    "    return dict(estimate=e, ci_lower=e / 1.5, ci_upper=e * 1.5, n=len(df))\n")
choice = lambda name, key, values: {"name": name, "changes_target": "no", "why": "test", "options": {str(v): {key: v} for v in values}}
json.dump({"question": "q", "status": "decided after results were seen", "weakens_if": "w", "data": "d.csv", "scale": "ratio", "fit": "fit.py:hr",
           "decision_value": 0.8, "decision_source": "test", "choices": [choice("A", "a", [0.5, 1, 3]), choice("B", "b", [1, 3])],
           "primary": {"A": "0.5", "B": "1"}}, open(f"{WORK}/r/multiverse.json", "w"))
cli("plan", "--config", f"{WORK}/r/multiverse.json")
code, text = cli("run", "--config", f"{WORK}/r/multiverse.json")
check(code == 0 and "| B | 3.000 | 3.000 | 3 planned; 2 complete, 0" in text and "| A | 4.000 | 6.000 | 2 planned; 1 complete, 1 missing" in text, "moves on a ratio scale are ratios")
check("Estimate on the other side of the size that matters (0.8): **4**" in text and "no convergence" in text, "a protective decision value is read downwards; the failure is listed")
check("report this analysis as exploratory" in text, "a list made after the results is called exploratory")

open(f"{WORK}/r/fit.py", "a").write("import warnings\n_hr = hr\ndef hr(df, a, b):\n    warnings.warn('did not converge')\n    return _hr(df, a, b)\n")
open(f"{WORK}/r/multiverse_output/multiverse_target7.png", "w").close()
code, text = cli("run", "--config", f"{WORK}/r/multiverse.json")
check("5 estimated with a warning" in text and "the code of the fit function changed" in text, "warnings and a changed fit file are in the summary")
check(not os.path.exists(f"{WORK}/r/multiverse_output/multiverse_target7.png"), "figures of an earlier run are removed")

b = pd.DataFrame({"y": d.y, "t": d.t, "a": rng.normal(size=n), "b": rng.normal(size=n)})
b.loc[:99, "a"] = np.nan; b.loc[n - 100:, "b"] = np.nan
ra, rb = (rd(b, [v], "standardise", "all") for v in "ab")
check(ra["n"] == rb["n"] and ra["rows"] != rb["rows"], "same n but different patients is told apart")
mv.set_digits(pd.DataFrame({"ci_lower": [-0.0003], "ci_upper": [0.0005]})); shown = mv.fmt(0.00042); mv.fmt.digits = 3
check(shown == "0.00042", "small effects keep enough decimals")

print("--- reading data ---")
open(f"{WORK}/na.csv", "w").write("smoking,lab,x\nNone,1.5,NA\nFormer,None,2\n,3,\n")
f = mv.read_data(f"{WORK}/na.csv")
check(f.smoking.isna().sum() == 1 and f.smoking[0] == "None" and close(f.lab.sum(), 4.5) and f.x.isna().sum() == 2,
      "a category called None is kept; None among numbers, NA and blanks are missing")

code, _ = cli("demo", "--kind", "imaging", "--out", f"{WORK}/i")
cli("plan", "--config", f"{WORK}/i/multiverse.json")
code, text = cli("run", "--config", f"{WORK}/i/multiverse.json")
check(code == 0 and "24 planned, 24 estimated, 0 failed" in text, "imaging example runs")
print(f"test_multiverse_template: {failures} failed")
sys.exit(failures > 0)
PY
