# Exemplar anatomy — Love plot (covariate balance after matching or weighting)

A worked **anatomy model** for the covariate-balance figure of a propensity-score analysis: one
row per covariate, the absolute standardized mean difference (SMD) before and after matching or
weighting, against a pre-stated balance threshold. Synthetic — describes what each element must
show; not an image to copy. Pairs `peer-review` `references/domain-probes/observational_confounding.md`
(probe O1, the SMD > 0.1 imbalance signal) and the exposure-stratified baseline table.

## Elements
- **Y-axis = covariates**, one row per covariate that entered the propensity model, with readable
  labels and units where they help (for example "Age, per 10 years", "eGFR < 60"). Each level of a
  categorical covariate with more than two levels gets its own row, or the caption states how the
  levels were summarized.
- **X-axis = absolute SMD** on a linear scale starting at 0, labelled "Absolute standardized mean
  difference". State whether the axis shows absolute or signed values; use one convention for the
  whole figure.
- **Two markers per row**, one for the unadjusted sample and one for the matched or weighted
  sample, told apart by shape and fill as well as colour, with a legend naming both. A thin
  segment joining the pair is optional and helps the eye.
- **Balance threshold drawn as a vertical line**, with its value in the legend or caption. 0.1 is a
  common convention, not a universal rule; state the threshold that was pre-specified in the
  protocol or analysis plan, and a zero reference line where signed SMDs are used.
- **SMD formula in the caption**: the difference in means (or proportions) divided by a stated
  denominator. Name the denominator (pooled SD of both groups, or SD of the treated group for an
  ATT estimand) and use the **same unadjusted denominator** before and after adjustment, so that a
  change in the SMD reflects a change in the means, not a change in the spread.
- **Estimand and method in the caption**: matching (ratio, caliper on the logit of the propensity
  score, with or without replacement) or weighting (IPTW for ATE, ATT weights, overlap weights),
  with the target estimand named. For weighting, the SMDs after adjustment use **weighted** means
  over the same unadjusted SD; weighted variances belong in the variance ratio. Software differs
  here (the R package cobalt keeps the unadjusted SD for ATE and ATT but by default uses a weighted
  SD, the same before and after, for overlap weights; tableone uses the weighted SD), which is one
  more reason for the caption to name the denominator.
- **Sample sizes in the caption**: N per group before adjustment, N per group after matching (and
  the number of unmatched units dropped), or the effective sample size per group after weighting.
- **Row order that helps the reader**: sorted by the unadjusted SMD (largest at top) or grouped by
  domain (demographics, comorbidities, laboratory values, medications); state which.
- **Variance balance where it matters**: for continuous covariates, the variance ratio (treated /
  control, ideally near 1, often read against 0.5–2) in a side panel or the supplement, because
  equal means can hide unequal spread. Interactions or squared terms that entered the model get
  their own rows when they were part of the balance check.

## Discipline (what the figure must not do)
- **Do not plot p-values or test results for balance.** Balance is a property of the sample, not a
  hypothesis about a population; p-values shrink with sample size and grow when matching discards
  units. The SMD is the measure.
- **Do not change the SMD denominator after adjustment**, and do not omit covariates whose balance
  stayed poor. Every covariate in the propensity model appears, adjusted and unadjusted.
- **Do not treat good balance as proof of no confounding.** The plot covers only measured
  covariates; unmeasured confounding, and covariates that are mediators or colliders, are outside
  what it can show (probe O1 and the over-adjustment discussion in `observational_confounding.md`).
- **Do not hide extreme weights or poor overlap.** A weighted Love plot that looks balanced can rest
  on a few units with very large weights; pair it with the propensity-score distribution by group
  (overlaid densities or mirrored histograms) and report weight truncation or trimming, if used,
  in the caption.
- **Do not let the threshold carry the inference by itself.** A covariate just under 0.1 that is a
  strong prognostic factor may still need adjustment in the outcome model; say so rather than
  colour it "balanced".

## Common omission
- The **SMD denominator and the estimand**, and the **after-adjustment N or effective sample
  size** — without them a reader cannot tell whether the balance was achieved on the target
  population or on a small, unrepresentative remainder. Score with `critic_rubrics/data_plot.md`;
  compare the sample-size-in-caption discipline in `forest_plot.md` and `km_curve.md`. The analysis
  side of the balance check is in `analyze-stats` `references/analysis_guides/propensity_score.md`.
