# Diagnostic Accuracy & Reader-Study Guide

Estimating how well an index test (or an AI model / reader) separates disease from
no-disease against a reference standard. The point estimates are easy to compute; the
ways these analyses fail review are (1) reporting AUC / sensitivity / specificity **without
CIs or on the wrong analysis unit**, (2) a **confidence-weighted / rating** score whose
novelty is never tested against the simpler **unweighted** baseline, and (3) comparing two
AUCs with a **fixed-reader** test when the claim is meant to **generalise to readers**.

---

## When to Use

- **Single index test** vs a reference standard → sensitivity, specificity, PPV, NPV, accuracy
  (each with a 95% CI), and AUC (with a DeLong or bootstrap CI).
- **Two tests / models on the same cases** → a **paired** AUC comparison (DeLong `roc.test`,
  `paired = TRUE`) — never two independent CIs eyeballed for overlap.
- **Multi-reader multi-case (MRMC)** reader study (AI-vs-reader, modality comparison) → an
  MRMC method (Obuchowski–Rockette / DBM) that carries **reader + case** variance; see
  `table-standards/table-types/reader_study.md` and `make-figures` `exemplar_plots/mrmc_roc.md`.
- NOT for: pooling accuracy across studies (that is a DTA meta-analysis — bivariate / HSROC via
  `mada`; see the `/meta-analysis` DTA path); not for rater **agreement** (that is
  `analysis_guides/agreement_reliability.md`).

---

## Every metric with a CI, on a stated analysis unit (the floor)

A bare AUC / sensitivity / specificity is not reportable. Compute the CI, and state the unit
(**per-patient vs per-lesion** — multiple lesions per patient are clustered, exactly as in
`agreement_reliability.md`; a per-lesion count inflates *n*).

```python
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from statsmodels.stats.proportion import proportion_confint

df = pd.read_csv("reader_calls.csv")   # truth (0/1), call (0/1), confidence (1..K), stratum

# sensitivity / specificity / PPV / NPV at the operating point, each with a Wilson CI
tp = int(((df.truth == 1) & (df.call == 1)).sum()); fn = int(((df.truth == 1) & (df.call == 0)).sum())
tn = int(((df.truth == 0) & (df.call == 0)).sum()); fp = int(((df.truth == 0) & (df.call == 1)).sum())
for name, num, den in [("sensitivity", tp, tp+fn), ("specificity", tn, tn+fp),
                       ("PPV", tp, tp+fp), ("NPV", tn, tn+fn)]:
    lo, hi = proportion_confint(num, den, method="wilson")
    print(f"{name} = {num/den:.3f} (95% CI {lo:.3f}-{hi:.3f}), n={den}")
```

PPV and NPV are **prevalence-dependent** — do not transport them to a population with a
different base rate; report sensitivity/specificity plus the study prevalence, and recompute
predictive values at the target prevalence with Bayes' rule. Sensitivity and specificity do not
depend on prevalence arithmetically, but they often differ between populations with different
prevalence because the patients differ (Leeflang et al., *CMAJ* 2013, doi:10.1503/cmaj.121286), so
the recomputed value also assumes similar diseased and non-diseased patients. Say so.

---

## The confidence-weighted trap comes first (this, not the AUC, is the issue)

When the novelty is a **confidence-weighted / rating-collapsed** score used as the ROC
predictor, you must (a) confirm the (call × confidence) encoding is **strictly monotone** — a
folded encoding silently collides the most-confident-positive with a negative call — and
(b) report the **unweighted binary-call AUC** beside the weighted one, so the weighting earns
its place. This is the produce-side of self-review / peer-review probe **D9**.

```python
K = int(df.confidence.max())

# intended strictly-monotone composite: negative calls rank below positive calls, and within
# a call higher confidence pushes further from the decision boundary.
def composite(call, conf, K):
    return np.where(call == 1, K + conf, K + 1 - conf)   # neg: 1..K, pos: K+1..2K

# (1) MONOTONIC-ENCODING CHECK — every distinct (call, confidence) must map to a distinct,
#     correctly-ordered score. A collision is the folded-score bug (e.g. real/1 == ai/1).
combos = df[["call", "confidence"]].drop_duplicates().copy()
combos["score"] = composite(combos.call.values, combos.confidence.values, K)
if combos.score.nunique() != len(combos):
    raise ValueError("ENCODING COLLISION — the confidence weighting is not strictly monotone "
                     "(folded-score bug); fix the encoding before computing AUC.")

# (2) UNWEIGHTED BASELINE beside the weighted primary
df["score"] = composite(df.call.values, df.confidence.values, K)
print(f"AUC (confidence-weighted) = {roc_auc_score(df.truth, df.score):.3f}")
print(f"AUC (unweighted binary call) = {roc_auc_score(df.truth, df.call):.3f}")
```

If the weighted AUC materially exceeds the unweighted one, the weighting must be justified;
if it does not, report the simpler estimator as primary. A weighted score that changed a
hypothesis's direction versus its unweighted baseline is a **post-lock change to disclose**,
not a silent primary.

---

## AUC confidence intervals and comparing two AUCs

DeLong is the field-standard analytic AUC CI and paired comparison; `pROC` (R) is canonical.

```r
library(pROC)
d  <- read.csv("reader_calls.csv")
rw <- roc(d$truth, d$score, quiet = TRUE)
ci.auc(rw)                                   # DeLong 95% CI for the weighted AUC
ru <- roc(d$truth, d$call,  quiet = TRUE)
roc.test(rw, ru, method = "delong", paired = TRUE)   # paired, SAME cases (fixed-reader)
```

A portable Python bootstrap CI (use when a DeLong implementation is unavailable). DeLong,
Wilson and a row bootstrap all assume **one independent unit per row**. With several lesions
per patient, pass `groups=` (patient IDs) so the bootstrap resamples patients with all their
rows (Genders et al. 2012, doi:10.1148/radiol.12120509; Obuchowski 1997,
doi:10.2307/2533958); `diagnostic_accuracy.py` does this for every metric when `CLUSTER_COL`
is set.

```python
def auc_ci_bootstrap(y, s, n_boot=2000, seed=42, groups=None):
    rng = np.random.default_rng(seed); y = np.asarray(y); s = np.asarray(s)
    if groups is None:                               # independent rows
        units = [np.array([i]) for i in range(len(y))]
    else:                                            # resample patients, keep their rows
        groups = np.asarray(groups)
        units = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    boots = []
    for _ in range(n_boot):
        i = np.concatenate([units[k] for k in rng.integers(0, len(units), len(units))])
        if len(np.unique(y[i])) == 2:
            boots.append(roc_auc_score(y[i], s[i]))
    if len(boots) < n_boot:                          # one-class resamples have no AUC: report it
        print(f"{len(boots)} of {n_boot} bootstrap resamples usable")
    return tuple(np.percentile(boots, [2.5, 97.5]))
```

**An AUC, sensitivity or specificity of exactly 1 (or 0) still needs a real interval.** The DeLong
variance is zero there and every bootstrap resample repeats the value, so both print 1.000-1.000
however few the cases. That is a failure of the method, not certainty. Use a score-type interval:
Wilson for proportions, Newcombe's method 5 for the AUC (Newcombe 2006, doi:10.1002/sim.2324). With 10
positives and 12 negatives perfectly separated it gives 0.816-1.000. `diagnostic_accuracy.py`
switches to it automatically and says so.

**Fixed-reader vs MRMC.** A paired DeLong test treats the readers/cases as fixed. If the claim
is that the result **generalises to readers** (a reader sample), a fixed-reader CI understates
uncertainty — use an MRMC method (Obuchowski–Rockette / DBM) that carries reader + case
variance, report per-reader and reader-averaged AUC, and state the unit (per-patient vs
per-lesion) and the superiority/non-inferiority margin. This is probe D9's MRMC lead.

---

## Per-stratum admissibility: produce the table the claim is checked against (D10)

A blanket "no subgroup met AUC ≥ 0.75 with lower bound ≥ 0.70" is falsified by a single tabled
stratum that meets it. Produce the per-stratum AUC + CI and test each row against the rule
rather than asserting a global negative.

```python
from diagnostic_accuracy import newcombe_auc_ci     # references/templates/diagnostic_accuracy.py
rule = lambda auc, lo: (auc >= 0.75) and (lo >= 0.70)
for name, g in df.groupby("stratum"):
    if g.truth.nunique() < 2:                       # single-class stratum: not estimable
        print(f"{name}: not estimable (one class)"); continue
    auc = roc_auc_score(g.truth, g.score); lo, hi = auc_ci_bootstrap(g.truth, g.score)
    if auc in (0, 1):                               # zero-width bootstrap CI: see above
        lo, hi = newcombe_auc_ci(auc, (g.truth == 1).sum(), (g.truth == 0).sum())
    print(f"{name}: AUC {auc:.3f} (95% CI {lo:.3f}-{hi:.3f}) "
          f"{'QUALIFIES' if rule(auc, lo) else 'below'}")
```

With *k* strata some crossings are expected — frame qualifying strata as hypothesis-generating
(note the multiplicity), but do **not** deny a row the paper's own table satisfies.

---

## A fixed threshold at several sites

For external validation of an AI score, apply the **development threshold unchanged** at each site and
keep the cases with no AI output in the table. A pooled row alone hides a site where the threshold
fails. When to add a locally set threshold, and how to read the pattern, is in `/model-assessment`
`references/validation_design.md` §2c.

```python
import numpy as np, pandas as pd
from statsmodels.stats.proportion import proportion_confint

THRESHOLD = 0.42        # fixed on development data, before the external cases were opened
TARGET_PREV = 0.02      # prevalence in the intended-use population, with its source
df = pd.read_csv("external_scores.csv")     # one row per patient: site, truth (0/1), score (NaN = no output)
if df[["site", "truth"]].isna().any().any() or not set(df.truth.unique()) <= {0, 1}:
    raise ValueError("Every row needs a site and a reference standard coded 0/1.")
rng = np.random.default_rng(42)

def wilson(x, n):
    if n == 0:
        return "not estimable"
    lo, hi = proportion_confint(x, n, method="wilson")
    return f"{x}/{n} = {x/n:.3f} ({lo:.3f}-{hi:.3f})"

def predictive_values(tp, npos, tn, nneg, prev, draws=100_000):
    """PPV and NPV at a fixed prevalence. Intervals: Jeffreys draws for sensitivity and specificity,
    with the upper limit set to 1 when no false positive (PPV) or no false negative (NPV) was seen,
    and the lower limit to 0 when no true positive (PPV) or no true negative (NPV) was seen."""
    se = np.r_[tp / npos, rng.beta(tp + .5, npos - tp + .5, draws)]
    sp = np.r_[tn / nneg, rng.beta(tn + .5, nneg - tn + .5, draws)]
    with np.errstate(invalid="ignore"):
        ppv = se * prev / (se * prev + (1 - sp) * (1 - prev))
        npv = sp * (1 - prev) / (sp * (1 - prev) + (1 - se) * prev)
    res = {}
    for name, v, none_right, none_wrong in (("PPV", ppv, tp == 0, tn == nneg), ("NPV", npv, tn == 0, tp == npos)):
        lo, hi = np.quantile(v[1:], [.025, .975])
        res[name] = ("not estimable" if np.isnan(v[0])          # nothing flagged, or everything flagged
                     else f"{v[0]:.3f} ({0 if none_right else lo:.3f}-{1 if none_wrong else hi:.3f})")
    return res

for site, g in df.groupby("site"):
    out, flag = g.score.notna(), g.score >= THRESHOLD
    pos, neg = g.truth == 1, g.truth == 0
    print(f"\n{site}: {len(g)} patients, {pos.sum()} positive; no output "
          f"{(~out & pos).sum()} positive, {(~out & neg).sum()} negative")
    print("  flag rate   ", wilson((flag & out).sum(), out.sum()))
    print("  sensitivity ", wilson((flag & pos).sum(), (out & pos).sum()))
    print("  specificity ", wilson((out & ~flag & neg).sum(), (out & neg).sum()))
    for rule, call in (("positive", flag | ~out), ("negative", flag)):      # no-output cases counted as ...
        if (~out).any():
            print(f"  no output = {rule}: sensitivity {wilson((call & pos).sum(), pos.sum())}, "
                  f"specificity {wilson((~call & neg).sum(), neg.sum())}")
    npos, nneg = (out & pos).sum(), (out & neg).sum()
    if npos and nneg:
        pv = predictive_values((flag & pos).sum(), npos, (out & ~flag & neg).sum(), nneg, TARGET_PREV)
        print("  at the target prevalence:",
              ", ".join(f"{k} {v}" for k, v in pv.items()))
```

The first three lines use only cases with an output; the headline follows the rule written in the
protocol. The AUROC also needs cases with an output and both classes: `h = g[out]`, then
`roc_auc_score(h.truth, h.score)` with `auc_ci_bootstrap(h.truth, h.score)` from above, or Newcombe's method when it is
exactly 1. The predictive values also use only cases with an output, treat the target prevalence as known, and are for
one row per patient: with several rows per patient, resample patients instead. With **case-control or
enriched sampling**, never report the PPV, NPV, accuracy or flag rate of the sample as if it were the clinic's.

---

## One scale per comparison (D11)

Two values sharing a comparison column (or a row-wise "A vs B") must be computed under the
**same normalisation / definition** — e.g. both volume errors as a standard relative error, not
one relative and one range-normalised. If they are not identical, recompute on a common scale
before any superiority/comparability claim, or footnote "not on the same scale".

---

## Reporting

- Sensitivity, specificity, PPV, NPV, accuracy, and AUC each **with a 95% CI**; the operating
  point and how it was chosen (Youden vs a prespecified clinical threshold — a threshold picked
  on the same data is optimistic and needs a held-out or cross-validated estimate).
- The **analysis unit** (per-patient vs per-lesion) and clustering handling; study prevalence.
- For a weighted-score primary: the **unweighted-baseline AUC** beside it (D9).
- AUC alone is insufficient for a clinical claim — pair discrimination with **calibration** and a
  **decision-curve / net-benefit** pass at the relevant threshold (see the incremental-value
  table type and the `make-figures` decision-curve exemplar).

---

## Common failures (flag at review)

- **AUC / sensitivity / specificity with no CI**, or a per-lesion count reported as if per-patient.
- **Confidence-weighted AUC with no unweighted baseline** and no monotonic-encoding check (D9) —
  the weighting may have created the result or hidden a folded-score bug.
- **Two AUCs compared by CI overlap** instead of a paired DeLong test; a **fixed-reader** CI used
  for a claim that generalises to readers (needs MRMC).
- **"No stratum met the rule" contradicted by the per-stratum table** (D10).
- **Mixed-normalisation head-to-head** in one column (D11).
- **PPV/NPV transported** across a prevalence change.

---

## Anti-Hallucination

- Never hand-type an AUC, sensitivity/specificity, or CI — compute it from the calls CSV with a
  seeded script; carry each estimate together with its CI (never a bare AUC).
- Do not report a weighted-score AUC without the unweighted baseline the code produced.
- Do not quote a DeLong comparison p-value that a paired test on the same cases did not produce.
