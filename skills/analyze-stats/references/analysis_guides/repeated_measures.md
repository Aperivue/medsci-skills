# Repeated Measures / Mixed Models Guide

Analysis methods for longitudinal data where the same subjects are measured at multiple time points.

---

## When to Use

- Same subjects measured at 2+ time points
- Key research question: does change over time differ between groups? (Time x Group interaction)
- Examples: treatment response over weeks, serial imaging measurements, before/after/follow-up

---

## Method Selection

| Condition | Recommended method |
|-----------|-------------------|
| No missing data + few time points + sphericity met | RM ANOVA |
| Missing data (MAR) + continuous outcome | **LMM (preferred)** |
| Missing data + binary/count outcome | GEE (or GLMM) |
| Individual trajectory estimation needed | LMM (random slope) |
| Population-averaged effect only | GEE |
| Non-normal outcome | GLMM or GEE |

**Default recommendation: LMM** — handles missing data, does not require sphericity, allows unequal time spacing.

---

## Data Format

All methods (LMM, GEE) require **long format**:

| id | time | group | outcome |
|----|------|-------|---------|
| 1 | 0 | A | 45.2 |
| 1 | 1 | A | 42.8 |
| 1 | 2 | A | 38.1 |

Convert from wide format before analysis.

---

## 1. RM ANOVA

### Sphericity Check (Mandatory)
- **Mauchly's test**: H0 = sphericity holds
  - P >= 0.05 → use standard F-test
  - P < 0.05 → apply correction

### Corrections for Sphericity Violation
1. **Greenhouse-Geisser (G-G)**: conservative, recommended
2. **Huynh-Feldt**: slightly liberal
3. **Multivariate test** (Pillai's trace): no sphericity assumption needed

### Limitations
- Complete cases only — any missing time point drops the entire subject
- Difficult to add covariates
- Equal time spacing required

### Key Results to Report
- Mauchly's test result (W statistic, P-value, epsilon)
- Correction method used (if sphericity violated)
- Within-subject effect: Time (F, df, P)
- Between-subject effect: Group (F, df, P)
- **Interaction: Time x Group** (most important)

---

## 2. Linear Mixed Model (LMM)

### Structure
```
Y = Xβ (fixed effects) + Zb (random effects) + ε
```

### Random Effects Selection
- **Random intercept + slope** (default with three or more visits): subjects differ in both
  baseline and rate of change
- **Random intercept only**: subjects differ in baseline but all change at the same rate, so two
  visits are equally correlated however far apart they are. This rarely holds for serial
  clinical measurements ([Harrell](https://www.fharrell.com/post/re/)). When subjects do change at
  different rates it gives CIs that are too narrow for time and time × group (Schielzeth &
  Forstmeier 2009, doi:10.1093/beheco/arn145). In 400 simulated studies with no true difference (60
  subjects, 4 visits, residual SD 2) the time × group test was positive in 12% of studies with a
  slope SD of 1 and 21% with a slope SD of 2; with a random slope it was 6-7%.
- With **two visits** a slope variance cannot be separated from the residual: use the random
  intercept.
- **Rescale time to about 0-1 for the random slope** (`repeated_measures.py` does). With days or
  months, statsmodels can report convergence at a wrong solution with SEs many times too large.
- Near a zero variance, statsmodels' own `MixedLM` SEs are unstable even when the estimates are right.
  The template computes them from the fitted covariance, as lme4 does; do the same in custom code.
- If the random-slope model still does not converge, try another optimizer before simplifying. If you simplify, report it and check time × group against GEE with robust SEs.

### Covariance Structure Selection
| Structure | Property | When to use |
|-----------|----------|-------------|
| **CS** (Compound Symmetry) | Equal correlation between all time pairs | Equivalent to RM ANOVA |
| **AR(1)** | Correlation decays with time lag | Equally spaced measurements |
| **UN** (Unstructured) | Free correlation for each pair | Few time points only (many parameters) |

Compare structures using **AIC/BIC** (lower = better). statsmodels gives them only for ML fits (`reml=False`).

### Advantages over RM ANOVA
- Handles missing data under MAR assumption
- No sphericity requirement
- Allows unequal time intervals
- Easy covariate adjustment
- Estimates individual trajectories

---

## 3. GEE (Generalized Estimating Equations)

### Key Properties
- Estimates **population-averaged (marginal) effects** — not individual-level
- Specify working correlation: exchangeable, AR(1), unstructured
- Works for non-normal outcomes (binary, count)
- Requires **MCAR** assumption for missing data (or use weighted GEE for MAR)
- Needs sufficient clusters: subjects >= 30-40

### LMM vs GEE Decision
| Question | LMM | GEE |
|----------|-----|-----|
| "How does each patient change?" | Yes | No |
| "How does the group average change?" | Yes | Yes |
| Binary/count outcome without GLMM | No | Yes |
| MAR missing data tolerance | Yes | No (MCAR only) |

---

## Required Outputs

1. **Spaghetti plot**: individual trajectories by group
2. **Model summary table**: fixed effects (β, 95% CI, P), random effects variance
3. **Time x Group interaction** result prominently reported
4. Model fit: AIC/BIC for covariance structure comparison
5. Missing data description (n per time point, mechanism assumed)

---

## Reporting Templates

**RM ANOVA**: "Repeated-measures ANOVA was performed with the Greenhouse-Geisser correction (ε = [X.XX]). For the time × group interaction, F([df1], [df2]) = [X.XX], P = [exact]."

**LMM**: "A linear mixed-effects model with [random intercepts / random intercepts and slopes] for subjects was fitted, with time as [a continuous variable in [units] / a categorical variable]. The time × group interaction was β = [X.XX] (95% CI [X.XX to X.XX]; P = [exact])." Say that the rate of change differed between groups only if the interval supports it; with categorical time, report the per-visit contrasts.

**GEE**: "GEE with exchangeable correlation structure was used to estimate population-averaged effects. The time × group interaction was ..."

---

## Common Reviewer Flags

1. Sphericity test not reported (for RM ANOVA)
2. Covariance structure selection rationale not stated (for LMM)
3. Time × Group interaction not interpreted
4. Missing data handling not described
5. Using RM ANOVA with substantial missing data (should use LMM)
6. Not reporting individual trajectories (spaghetti plot)

---

## Python Packages
- `pingouin` — RM ANOVA with G-G correction
- `statsmodels.formula.api.mixedlm` — LMM
- `statsmodels.genmod.generalized_estimating_equations.GEE` — GEE

## R Packages
- `lme4` + `lmerTest` — LMM (standard)
- `nlme` — LMM with correlation structures (CS, AR1, UN)
- `geepack` — GEE
- Base R `aov()` with `Error()` — RM ANOVA
