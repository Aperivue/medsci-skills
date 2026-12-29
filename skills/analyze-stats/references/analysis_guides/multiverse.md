# Multiverse Guide: How Far Does the Answer Move With the Analysis?

Also called specification-curve analysis or vibration of effects. Read `analysis_plan.md` first: this guide adds to a
finished plan and does not replace its primary analysis.

---

## 1. When it earns its place

The default is still two to five sensitivity analyses, one doubt each (`analysis_plan.md` section 3). They change one
thing at a time from the primary analysis. A multiverse runs the **combinations**, so it answers a different doubt: "you
could have made several of these arbitrary choices the other way together."

| Use it when | Do not use it when |
|---|---|
| Three or more choices were close to arbitrary, and each has at least two options you would defend | One or two doubts matter: run those analyses and name them |
| The estimate is near no effect or near the size that would change practice | A trial or a confirmatory test has a registered analysis: that analysis answers the question |
| Published studies of the question disagree, and their methods differ | You are looking for the analysis that works. Listing many options to find one is the problem this method exposes |
| Reviewers or co-authors dispute the choices | The main threat is one no option can fix, such as an unmeasured confounder: use an E-value or a negative control |

It describes how much a result depends on the choices. It does not make the result more likely to be true.

---

## 2. List the choices before any result

For each point where a careful analyst could have decided otherwise, write the options and why **each** is defensible. An
option that you would not accept as the primary analysis of someone else's paper stays out: a bad option widens the
picture for no reason, and a harmless near-copy pads the number of analyses that agree.

Then answer one question for each choice: **does it change what is being estimated?**

| Answer | Examples | What happens |
|---|---|---|
| **no**: another way to the same number | Outcome model or weighting for the same patients; eGFR as a line or in stages; reader 1 or reader 2 for the diameter | Compared together |
| **yes**: another number | Outcome at 1 or at 3 years; all patients or only those like the treated; unreadable scans excluded or counted as negative; per lesion or per patient | Shown in a separate panel, never pooled |
| **unsure** | Indeterminate reference standard excluded or counted as disease | Treated as yes |

Three traps:

- **Covariates are not a free choice.** Whether a variable is a confounder, a mediator or a consequence of the outcome is
  a claim about cause, not a preference. Settle it first (SKILL.md, *Over-adjustment*). Do not run every subset of the
  covariates: most subsets leave out a known confounder. If two causal views are both serious, they are two targets.
- **Odds ratios and hazard ratios move with the covariates even without confounding.** Two adjustment sets then
  estimate different numbers. Compare risk differences or risk ratios averaged over the same patients. The bundled
  `risk_difference` does this.
- **Options that apply to one method only** (a cap on the weights) belong inside that method's option list. As a separate
  choice they would repeat the other method unchanged. A cap also leaves some confounding in place. In a simulation with
  strong confounding, a cap at the 99th percentile moved a true risk difference of 0.050 to 0.063, and one at the 95th to
  0.081, with intervals that did not show it. Keep caps high, and do not read a capped result that differs as fragility.

Aim for some tens of analyses, not thousands. The number is the product of the options, and a reader must be able to
follow the list.

**Imaging AI.** Freeze the model first. Choices about how the frozen output is evaluated (reader, reconstruction, handling
of unreadable scans) can form a multiverse on the test set. Choices that build the model (architecture, preprocessing,
features, threshold) are compared on development data only. Running them on the test set and keeping the best makes the
test set part of training. If such a grid is reported as a study in itself, report all of it and claim no best model.

---

## 3. Write down what would weaken the claim

Before the run, finish this sentence and get the user's agreement: "The claim is weakened if ..." Use the size of the
estimate, not the number of significant results. For example: "if any analysis of the primary target reaches 3 percentage
points" or "if changing the reader alone moves the AUC difference by more than 0.03". Use the decision size from
`analysis_plan.md` section 1; if none is stated, do not invent one.

State the status in the words of `analysis_plan.md` section 4. If results have already been seen, the list is no longer
independent of them: say so, and call the analysis exploratory.

---

## 4. Run it

```bash
T="${CLAUDE_SKILL_DIR}/references/templates/multiverse_analysis.py"
python3 "$T" demo --kind cohort --out demo      # or --kind imaging: SYNTHETIC data and a complete config to copy
python3 "$T" plan --config multiverse.json      # prints and saves the list; runs nothing
python3 "$T" run  --config multiverse.json
```

Show the user the printed plan and wait for approval before `run`. Do not delete `multiverse_plan.json` to clear a
change: `run` lists what changed since the plan, and that list belongs in the report.

- Bundled analyses: `risk_difference` (binary treatment and outcome, adjusted by an outcome model or by weighting) and
  `auc_difference` (two scores on the same patients). Both take a `cluster` column for several rows per patient.
- For another model (Cox, mixed, survey-weighted), write a function `fit(df, **settings)` as the template header describes
  and set `scale` to `ratio` if no effect is 1. Check it against the primary analysis's own output first.
- Missing values: each analysis uses the rows complete for its own variables. If the summary says that the analyses do not use the
  same patients, part of the movement comes from who was included. Put `"filter": "lab.notna() and bmi.notna()"` in `base` to hold the rows fixed.
- The summary gives n for the primary analysis against the rows in the file. Explain any gap before going on.
- A bootstrap or another random step inside a custom fit must set its own seed, the same in every analysis. Otherwise random
  noise is counted as an effect of the choices.
- `auc_difference` needs scores where higher means more suspicious. `"unreadable": "lowest"` counts an unreadable scan as
  negative: it costs the score a patient with cancer, but credits it for a patient without. It is not a worst case.
- Analyses that ran with a warning are listed in the summary. One that did not converge has no result: make the custom fit
  raise an error, so that it is counted as failed.
- With fewer than about 40 clusters the intervals may be too narrow, and the summary says so (`analysis_plan.md` section 2).

**Failed analyses stay in the count.** Read each reason. A model that fails because nobody in a subgroup was treated is
telling you something about the data, and an outcome model that did run is extrapolating into that same subgroup. If the
primary analysis fails, go back to the plan with the user; do not promote one that worked. With no event in one group
both bundled methods stop: a Wald interval would be far too narrow. Report the counts with an exact interval instead.

---

## 5. Read and report it

Read in this order:

1. The primary estimate and its interval. It stays primary.
2. The smallest and largest estimate **for the same target**, and the choices behind them.
3. Which choice moves the estimate, and by how much compared with the primary interval. This is the useful finding: "the
   result holds except when the diameter comes from reader 2".
4. How many analyses failed, and why.
5. The sentence from section 3: is the claim weakened or not? Answer it as written.

Rules:

- **Never report "x% of the analyses were significant" as support.** The analyses use the same patients and mostly differ by
  one choice, so they agree largely by construction, and the percentage changes with how many near-copies are listed. A test over the
  whole curve needs a null distribution made by resampling (Simonsohn 2020); the template does not do it.
- Do not average the estimates, and do not present the middle one as the best answer.
- Do not move the abstract or the conclusion to a more favourable analysis. If the primary analysis is at the favourable end
  of its own range, say so.
- An interval that reaches no effect because it is wider does not contradict the primary result. Compare the estimates.
- Agreement does not remove a bias shared by all the analyses.
- Results for another target number are reported as answers to another question.

Text to adapt, every number taken from the output:

> **Methods.** We listed [k] analytic choices with [options] before [running them / seeing any result] and ran all [N]
> combinations. [Choice] changes the quantity being estimated, so its results are reported separately. We considered in
> advance that the finding would be weakened if [rule].
>
> **Results.** Of [N] analyses, [F] could not be estimated ([reason]). For the primary target, estimates ranged from [low] to
> [high] (primary analysis [estimate], 95% CI [interval]). [Choice] moved the estimate most, by up to [size]. By the rule
> set in advance, the finding [was / was not] weakened.

The figure and the full list (`multiverse_results.csv`) go in the supplement; the range, the choice that moves it, and the
failures go in the main text.

---

## Sources

- Steegen S, et al. Increasing transparency through a multiverse analysis. *Perspect Psychol Sci* 2016;11:702-712.
  doi:10.1177/1745691616658637
- Simonsohn U, Simmons JP, Nelson LD. Specification curve analysis. *Nat Hum Behav* 2020;4:1208-1214.
  doi:10.1038/s41562-020-0912-z (correction: doi:10.1038/s41562-020-00974-w)
- Del Giudice M, Gangestad SW. A traveler's guide to the multiverse. *Adv Methods Pract Psychol Sci* 2021;4(1).
  doi:10.1177/2515245920954925. Source of the rule that only equivalent options belong in one multiverse.
- Patel CJ, Burford B, Ioannidis JPA. Vibration of effects. *J Clin Epidemiol* 2015;68:1046-1058.
  doi:10.1016/j.jclinepi.2015.05.029. For 31% of 417 variables, the 1st and 99th percentile of the association with
  mortality had opposite directions. It ran every subset of 13 covariates, which section 2 advises against for a causal question.
- Klau S, et al. Model, measurement and sampling uncertainty in one framework. *Int J Epidemiol* 2021;50:266-278.
  doi:10.1093/ije/dyaa164
- Zimmerman S, et al. Specification curve analysis of the TEDDY study. *Nat Commun* 2025;16:9526.
  doi:10.1038/s41467-025-64497-6. A prediction example: 11,189 specifications, best AUC 0.78, while 72.5% of the
  microbiome-only models had an AUC of 0.5.
- The idea of listing choices, separating those that change the estimand and keeping failed runs also appears in the
  `challenge` skill of P. H. C. Sant'Anna's `claude-code-my-workflow` (MIT). No text or code is taken from it.
