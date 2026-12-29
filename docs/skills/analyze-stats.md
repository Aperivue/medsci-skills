<!-- AUTO-GENERATED from skills/analyze-stats/SKILL.md by scripts/gen_skill_docs.py. Do not edit by hand. -->

# analyze-stats

> Use when data needs statistical analysis. Runs reproducible Python/R code for Table 1, diagnostic accuracy, agreement, regression, survival, propensity score, survey-weighted and repeated-measures models, with publication tables. Sample size is /calc-sample-size; pooling studies is /meta-analysis.

**Invoke:** `/analyze-stats`

## When to use

`analyze-stats` activates on requests such as: statistics, statistical analysis, analyze data, run stats, table 1, demographics table, ROC curve, reader study, MRMC, agreement analysis, ICC, kappa, survival analysis, Kaplan-Meier, group comparison, logistic regression, linear regression, regression, propensity score, PSM, IPTW, SIPTW, overlap weighting, repeated measures, mixed model, GEE, longitudinal, survey weighted, KNHANES, NHANES, NHIS cohort, complex survey, wOR, weighted odds ratio, claims-based, ICD-10, multiverse analysis, specification curve, vibration of effects.

## Quality Card

**Purpose** — Produce reproducible statistical code and publication-ready output for a specified design (DTA, agreement, survival, regression, survey, etc.).

**Safety boundaries**

- All numbers come from executed code on the supplied data; never hand-typed (seed-fixed transforms).
- Primary estimates report 95% CIs; planned hypothesis tests also report effect sizes and exact p-values.

**Known limitations**

- Correctness depends on a correct analysis plan and clean data (use design-study / clean-data first).
- Does not adjudicate clinical validity of the chosen test.
- The bound binary workflow requires declared independent units and fixed 0/1 predictions; hashes do not establish design validity or data rights.

**Validation**

- `python3 tests/test_analysis_run.py`
- `python3 scripts/demo_analysis_run.py --out demo-project`
- `re-run the emitted script and diff results`
- `/self-review`

**Evidence** — `demo`

## Bundled resources

**References** (`skills/analyze-stats/references/`):

- `analysis_guides/` (21 files)
- `analysis_run_workflow.md`
- `style/` (2 files)
- `table-standards/` (17 files)
- `templates/` (16 files)

**Scripts** (`skills/analyze-stats/scripts/`):

- `analysis_run_challenge/` (2 files)
- `check_generated_code.py`
- `check_separation.py`
- `demo_analysis_run.py`
- `rating_monotonicity.py`
- `run_analysis.py`

## Source

Canonical definition: [`skills/analyze-stats/SKILL.md`](../../skills/analyze-stats/SKILL.md)

---

*Part of [MedSci Skills](../../README.md) — Claude Code skills for the medical research lifecycle. This page is generated from the skill's `SKILL.md`; edit that file and re-run `scripts/gen_skill_docs.py`.*
