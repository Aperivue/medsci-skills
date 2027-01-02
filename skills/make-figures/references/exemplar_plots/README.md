# Exemplar plots — non-flow figure anatomy models

`make-figures` carries flow-diagram exemplars (`exemplar_diagrams/{consort,prisma,stard,strobe}/`)
and a non-flow **checklist** (`critic_rubrics/data_plot.md` §C: ROC, forest, KM, calibration,
Bland–Altman, confusion matrix). What it lacked is a worked **anatomy model** for the non-flow
figures — what a complete, publication-grade plot of each type contains, element by element.
This directory fills the gap that `data_plot.md` §F ("Exemplar comparison, if exemplars exist")
anticipates.

These are **authored from scratch as teaching models**, not extracted from any published
figure. Use them to compose a figure that has every load-bearing element, then score the draft
against `critic_rubrics/data_plot.md`; do not copy an image.

## Runnable render layer (tested)

Ten of the highest-yield clinical figures — **Kaplan–Meier, ROC, calibration,
decision-curve, forest, Bland–Altman, confusion matrix, multi-reader ROC (MRMC),
Manhattan, and clinical timeline** — have a matching **runnable, deterministic generator**
in `../../scripts/render_core_figures.py`. It renders already-computed inputs
(the statistical estimation stays in `/analyze-stats`; the render layer never recomputes a
number) into the canonical anatomy and asserts each figure's load-bearing elements
(number-at-risk table, chance diagonal, identity line, treat-all/treat-none references,
no extrapolation past follow-up; forest per-study CI rows + null line + pooled diamond;
Bland–Altman bias + 95% limits of agreement; confusion Predicted/Actual axes + annotated
cells; MRMC per-reader + averaged curves; Manhattan significance-threshold line; timeline
baseline + event markers). A network-free render-regression challenge
(`scripts/render_core_figures_challenge/`, wired into `skill.yml` validation) renders all
ten from a synthetic fixture and confirms the structural gate fails on a malformed figure.

`imaging_panel.md` stays a **prose-only** exemplar by design: it composes real medical
images with panel labels, scale bars, and arrows — an image-arrangement task, not a plot of
computed numbers — so a synthetic generator would only draw placeholder boxes. Use the
prose model to compose it against real images.
The generator draws each figure at its printed width (one 3.27 in column; Manhattan and timeline
6.83 in; `width_in` in the input sets another) and writes PDF, EPS and a 600-dpi PNG.
Use the generator to produce these ten directly; use the prose models below to compose
the figure types that do not yet have a generator.

## Contents

- `prisma_flow.md` — PRISMA 2020 study-selection flow (the one flow diagram here, pairing with
  `exemplar_diagrams/prisma/`): what each box counts (records, reports, studies) and how each
  transition reconciles against the search, screening, retrieval and eligibility logs.
- `forest_plot.md` — meta-analysis forest plot: per-study square-by-weight + CI, pooled diamond
  with the model named, prediction interval, I²/τ²/Q, no-pool discipline under extreme
  heterogeneity, subgroup-difference test, funnel/Egger only at k ≥ 10.
- `funnel_plot.md` — meta-analysis funnel plot for small-study effects: effect on the analysis scale
  against inverted SE, pooled-estimate line with the model named, pseudo 95% limits, **contour
  shading for significance**, an asymmetry test matched to the measure (Harbord/Peters/Pustejovsky/
  Egger) only at k ≥ 10 and, for OR/RR, only with 2×2 counts, trim-and-fill as sensitivity only;
  asymmetry is small-study effects, not proof of publication bias. Deeks' funnel for DTA;
  descriptive only for pooled proportions. Pairs `forest_plot.md`.
- `external_validation_comparison.md` — performance across cohorts (internal vs external / by
  site·scanner·vendor·sequence) with the **honest drop**: forest/dumbbell, internal as reference,
  per-cohort N + bootstrap-BCa CI, Δ-from-internal annotation, subgroup/structure faceting, failed
  cohorts marked; a suspiciously flat external result is the leakage signature. The visual of the
  #1 acceptance lever; pairs `/model-assessment` and `calc-sample-size` segmentation-metric sizing.
- `model_comparison_leaderboard.md` — model-vs-model leaderboard (**across models, one cohort** — the
  mirror of `external_validation_comparison.md`): one row per model with a bootstrap-Dice / DeLong
  CI, the **paired Δ vs a strong fairly-tuned reference baseline** with its CI/significance, ranking
  honesty (the paired Δ decides, not marginal-CI overlap; critical-difference / seed-stability), per-structure faceting, and a
  **matched-budget caption**; no "bold-our-row" cherry-pick. Pairs `design-study` multi-model-comparison
  design + `calc-sample-size` Test 16 + the `analyze-stats` model_comparison table-type.
- `segmentation_failure_panel.md` — segmentation usability (**across cases, one model** — the third
  axis beside the two above): every case plotted rather than a bar of means, the **acceptability
  threshold drawn with the fraction below it labelled**, failures coloured by the pre-specified class
  (boundary drift / missed / hallucinated / catastrophic), stratification that explains the tail, and
  a **qualitative panel of the actual worst cases** — an anatomically impossible output is invisible
  in every summary statistic. Pairs `design-study` segmentation-usability design + `calc-sample-size`
  Test 17.
- `km_curve.md` — Kaplan–Meier survival curve: number-at-risk table, censoring marks, CI band,
  median/log-rank/HR annotation, no extrapolation past the thin-risk-set tail, CIF for competing
  risks. Pairs the survival table-type.
- `roc_pr.md` — ROC + precision–recall: fixed 0–1 axes, AUC CI / curve band, marked operating
  point, DeLong for AUC differences, PR + AUPRC (baseline = prevalence) under imbalance.
- `calibration_plot.md` — calibration: predicted-vs-observed with 45° line, flexible curve,
  slope/intercept, predicted-risk distribution, external set, not HL-test-alone; pairs roc_pr.
- `decision_curve.md` — decision curve (net-benefit/DCA): threshold-probability vs net benefit,
  treat-all/treat-none references, justified threshold range, calibrated model curve, proposed
  operating threshold; the clinical-utility counterpart to roc_pr/calibration. Pairs the
  `analyze-stats` incremental_value table-type.
- `nomogram.md` — prognostic nomogram (logistic, Cox, or competing-risks): top Points axis, per-predictor
  axes with units and explicit spline/interaction encoding, Total Points, named estimand and
  horizon(s), worked synthetic walkthrough, and model provenance (N, events, shrinkage); never
  standalone proof of performance — pairs `calibration_plot.md`, `decision_curve.md`,
  `cumulative_incidence.md`, and `survival_prognostic.md` probes S1/S3/S5–S8/T2/T4.
- `mrmc_roc.md` — multi-reader multi-case (MRMC) reader-study ROC: per-reader curves + bold
  reader-averaged curve, MRMC (reader+case) AUC CI, ΔAUC with margin, per-patient/per-lesion unit,
  fully-crossed/washout note. Pairs the analyze-stats reader-study table-type.
- `ai_assistance_effect.md` — AI-assistance effect (reader-level paired improvement): one line per
  reader **unaided → aided** on the same cases, stratified by experience/specialty, reader-averaged
  ΔAUC/Δaccuracy with paired MRMC CI, **harmed readers marked** (automation bias), reading-time
  companion, crossover/washout. The within-reader-change counterpart to `mrmc_roc.md` (ROC space);
  pairs the analyze-stats reader-study table-type and `calc-sample-size` Test 14.
- `bland_altman.md` — Bland–Altman agreement: difference vs mean-of-the-two-methods, bias line +
  CI, ±1.96·SD limits of agreement with CIs on each limit, proportional-bias check, % within LoA,
  pre-defined clinical-acceptability band, not a correlation plot, repeated-measures handling.
  Pairs the analyze-stats agreement table-type.
- `confusion_matrix.md` — confusion matrix: TP/FP/FN/TN with explicit Predicted/Actual axes, raw
  counts AND row-normalized (recall) / column-normalized (precision) views, class-imbalance caveat,
  stated operating threshold, per-class metrics, multi-class macro-average. Pairs roc_pr.
- `raincloud_plot.md` — continuous-outcome comparison: common-scale half-violins, every participant
  point, median/IQR boxes, per-group denominators, and a design-aware contrast with its CI; density
  is not sample size, and smoothing must not invent distributional features. Pairs `/analyze-stats`.
- `dose_response_spline.md` — adjusted dose-response / restricted cubic spline: log-ratio axis,
  null at 1, named reference with a zero-width CI, pre-specified knots, and exposure distribution
  explaining sparse-tail uncertainty; overall-association and non-linearity tests, adjustment set,
  and survey-design caveat in the caption. No extrapolation or data-mined threshold claims.
  Pairs `analyze-stats` `analysis_guides/survey_weighted.md` and review probe O12.
- `interrupted_time_series.md` — interrupted time series (segmented regression): observed points by
  calendar interval, the intervention line and any transition period, fitted pre- and post-intervention
  segments with the projected counterfactual, level and slope change with CIs, autocorrelation and
  seasonality handling in the caption, a control series where one exists; no single line or
  before-after means, no data-chosen break point, co-interventions named.
- `love_plot.md` — covariate balance after propensity-score matching or weighting: one row per
  covariate, absolute SMD before and after adjustment with a pre-stated threshold, the SMD denominator
  held fixed, estimand and method named, after-adjustment N or effective sample size; no balance
  p-values, no claim that balance rules out unmeasured confounding. Pairs review probe O1.
- `clinical_timeline.md` — CARE case-report timeline: relative time axis, symptoms/tests/treatment/
  outcome lanes, index presentation marker, final follow-up endpoint, de-identification discipline,
  and annotated imaging-panel pairing when imaging is the teaching point. Pairs `write-paper`
  `exemplar_case_report.md`.
- `imaging_panel.md` — annotated multimodality/multi-sequence imaging panel for a radiology case
  report or series: lettered sub-panels per modality/sequence/timepoint, arrow to the key finding in
  each, quantitative labels (size/SUVmax/category), same-lesion correspondence for discordance or
  treatment response, and de-identification discipline. Pairs `clinical_timeline.md` (chronology) and
  `write-paper` `exemplar_case_report.md`.
- `manhattan_plot.md` — Manhattan / volcano figure for an agnostic many-exposure scan (ExWAS / EWAS /
  MWAS / proteome-/nutrient-wide): named significance-threshold line + the number of tests, effect-size
  channel (volcano axis or Manhattan direction track), sparse hit labelling with the full set in a
  supplement, domain banding, and replication encoding. Pairs `analyze-stats` `multiplicity.md` and
  review probe O17.
- `waterfall_plot.md` — waterfall plot of best tumor response: one bar per evaluable patient sorted by
  magnitude, -30% / +20% threshold lines, bar fill = confirmed best overall response, markers for
  new-lesion / non-target progression, evaluable-of-treated denominator, ORR with an exact CI in the
  caption; no silent truncation, no sorting by arm, no time. The depth-of-response view; pairs the
  response table the user builds with `/analyze-stats` and the two companions below.
- `swimmer_plot.md` — swimmer plot of time on treatment and response duration: one lane per patient
  from a single time origin, in-response segment, event markers (response onset, confirmation,
  progression, discontinuation, death), **ongoing-status arrows**, data cut-off, group lane fill,
  median duration of response with CI in the caption; never an arm comparison. The durability view.
- `spider_plot.md` — spider plot of per-patient tumor-burden trajectory: lines from (0, 0%) through
  every assessment at actual scan times, threshold lines, **terminal event markers**, faceting by
  group under overplotting, no interpolation across missing scans, no unqualified mean trajectory.
  The kinetics view; completes the waterfall / swimmer / spider trio.
- `cumulative_incidence.md` — cumulative incidence function under competing risks: Aalen-Johansen
  estimator named, one curve per event type (or a stacked display), Gray's test and the
  subdistribution vs cause-specific HR each labelled, number-at-risk table, CI band or fixed-time
  estimates with CIs, the competing event never omitted, never a relabelled 1 - KM. The
  competing-risks counterpart of `km_curve.md`; pairs the survival table-type and
  `analysis_guides/survival.md`.
- `shap_beeswarm.md` — SHAP summary (beeswarm) feature-attribution plot: features ordered by mean
  |SHAP| with the **ordering stated** (the ordering is the claim), zero line with the **explained
  output and class named**, colour = the feature's own value with its **clipping range in the
  caption**, **every explained instance plotted** so spread rather than a mean is visible, and the
  **explainer, background + n stated**; never causal, and with correlated predictors the credit split
  is explainer-dependent, so the ranking is model-conditional. Fills the `data_plot.md` §G gap.
- `alluvial_treatment_sequence.md` — alluvial (Sankey) plot of treatment sequencing: axes = lines of
  therapy *or* fixed time points (stated, never mixed), mutually exclusive strata with **died /
  censored / treatment-free kept as states** so each axis sums to the index cohort, ribbon width on one
  scale with n and % per stratum, the **line-of-therapy algorithm** and follow-up in the caption; never
  a treatment-effect claim and never a timing view. Pairs `swimmer_plot.md` and `cumulative_incidence.md`.
- `upset_plot.md` — UpSet plot of set intersections (co-occurring conditions, shared variants or
  failure cases): membership matrix with the "no set" bucket, intersection bars sorted by size on
  an explicit unit, **marginal set-size bars on the same scale**, the denominator the study N
  reconciles to, the truncation cut and dropped tail stated, set ascertainment (window/source),
  and — if overlap is called beyond chance — the expected-under-independence comparison with its
  multiplicity correction. Never a disguised bar chart for one mutually exclusive variable.
  Pairs `confusion_matrix.md` (two-set case) and the contingency table-type.

## Curator guidelines (for adding more)

- **Synthetic only.** Describe the anatomy with placeholder specifics; never paste or trace a
  real figure, use no real citations, no PII, English only.
- **One figure type per file**, element by element, each line stating *what the element must
  show* — plus a "Discipline" block of what the figure must not do and the type's most common
  omission.
- **Complement, do not duplicate, `critic_rubrics/data_plot.md` §C** — the rubric scores; the
  exemplar composes. Cross-reference the rubric and the relevant `analyze-stats` template
  (e.g., `forest_plot.py` / `meta_analysis.R` for the forest) rather than restating them.
- Keep each file ~40–60 lines. Future candidates (see `reverse_engineer/gap_register.md`):
  `visual_abstract` anatomy.
