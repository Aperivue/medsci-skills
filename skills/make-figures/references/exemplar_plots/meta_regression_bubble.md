# Exemplar anatomy — meta-regression bubble plot

A worked **anatomy model** for the bubble plot of a random-effects meta-regression: one bubble per
study, the study's effect against a study-level covariate (mean age, dose, year, risk of bias,
follow-up length), with the fitted line and its uncertainty. Synthetic — describes what each element
must show; not an image to copy. Pairs `forest_plot.md` (the pooled estimate and heterogeneity this
plot tries to explain) and `funnel_plot.md` (the same axes idea, with precision as the covariate).

## Elements
- **Y-axis = the effect on the analysis scale** (log OR, log RR, log HR, SMD, mean difference), with
  the measure named in the axis label. Ratio measures are plotted on a log axis, or on the log scale
  with the back-transformed values as tick labels; the caption says which.
- **X-axis = the study-level covariate with its unit and its level of aggregation** — "Mean age of
  the study sample, years", not "Age". Categorical covariates belong in a subgroup forest plot, not
  here; a binary covariate shown as two bubble columns loses the information a forest would show.
- **One bubble per study, area proportional to its weight in the meta-regression model.** State
  in the caption that size = random-effects weight (1 / (vᵢ + τ²)), not sample size, because the two
  can rank studies differently. Scale area, not radius, so a study with twice the weight does not
  look four times as large. Bubbles are semi-transparent so overlaps stay visible.
- **Null reference line** (0 on a difference or log scale) drawn faintly across the plot, so readers
  can see where along the covariate the predicted effect crosses no effect.
- **Fitted regression line over the observed covariate range only**, with a **95% confidence band**
  for the mean predicted effect. Where the plot is used to discuss single new studies, add the
  prediction band as well and label the two so they are not confused.
- **Model and estimates in the caption or an inset**: random-effects meta-regression, the τ²
  estimator (REML is the usual default), the CI method (Knapp–Hartung, as in `analyze-stats`
  `templates/meta_analysis.R`), the **slope with its 95% CI** per unit of the covariate, the
  **residual τ²** next to the τ² of the model with no covariate, and the number of studies **k**.
  An R²-type "proportion of heterogeneity explained" is optional and, with few studies, unstable;
  if shown, say so.
- **Studies labelled only when k is small** (roughly ≤ 15) or for the few named in the text, so the
  figure can be matched to the forest plot. Studies left out because the covariate was not reported
  are counted in the caption ("k = 14 of 19 studies reported mean age").

## Discipline (what the figure must not do)
- **Do not read a study-level slope as a patient-level effect modifier.** A trend in *mean* age
  across trials does not show that older patients benefit less; that needs individual-participant
  data or within-study subgroup estimates. The caption or text should name this ecological limit.
- **Do not fit a meta-regression with too few studies.** With fewer than about 10 studies per
  covariate the slope is unreliable and the plot invites over-reading; show the forest plot and
  describe the pattern instead. The covariate should be pre-specified in the protocol; a covariate
  picked after looking at the forest plot is exploratory and labelled as such.
- **Do not extend the line past the observed covariate range**, and do not read the predicted
  effect at a covariate value no study had.
- **Do not present several single-covariate plots as if each were independent evidence.** Study
  covariates are often correlated (year with dose, dose with risk of bias); say which covariates were
  tested, and for several tests use a permutation test or a joint model and report how many were run.
- **Do not plot the baseline (control-arm) risk on the x-axis with an ordinary meta-regression.** It
  shares error with the effect and gives a spurious slope (regression to the mean); it needs a
  method built for that relationship, and the caption should name it.

## Common omission
- The **weight definition behind the bubble size**, the **95% band on the fitted line**, the
  **residual τ² and k**, and the **ecological caveat** — what this figure most often drops. A line
  through a cloud of bubbles with a significant slope and none of these looks like effect
  modification while showing only an association across studies. Cross-reference
  `critic_rubrics/data_plot.md` §C (forest plot items), `analyze-stats`
  `references/analysis_guides/meta_analysis.md`, and `meta-analysis` `SKILL.md` § Small Study
  Considerations, which advises against meta-regression below 10 studies.
