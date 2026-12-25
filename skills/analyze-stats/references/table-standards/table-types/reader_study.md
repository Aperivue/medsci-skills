# Table: Multi-Reader Multi-Case (MRMC) Reader-Study Results

The table standard for a **reader study** — multiple readers interpreting the same cases under one
or more conditions (e.g., unaided vs AI-aided, or modality A vs B). The headline is a
**reader-averaged** performance with a confidence interval that accounts for **both reader and case
variability**, with **per-reader** results shown so a single average cannot hide a weak reader.

## Reporting Guidelines
- **STARD / STARD-AI**: diagnostic accuracy reporting (index test, reference standard, flow)
- **CLAIM**: AI in medical imaging (reader study is a common CLAIM design)
- MRMC analysis convention: Obuchowski–Rockette (OR) / Dorfman–Berbaum–Metz (DBM) for reader+case variance

## Standard Structure

```
Table 3. Reader Performance, Unaided vs AI-aided (MRMC, fully crossed; N readers, M cases; per-patient)

Reader            Unaided AUC (95% CI)     AI-aided AUC (95% CI)     ΔAUC (95% CI)
Reader 1          0.82 (0.76-0.88)         0.88 (0.83-0.93)          +0.06 (0.01-0.11)
Reader 2          0.79 (0.72-0.86)         0.86 (0.80-0.92)          +0.07 (0.02-0.12)
...               ...                      ...                       ...
Reader N          0.85 (0.79-0.90)         0.89 (0.84-0.94)          +0.04 (-0.01-0.09)
Reader-averaged   0.82 (0.77-0.87)*        0.88 (0.84-0.92)*         +0.06 (0.02-0.10)*

* Reader-averaged AUC and ΔAUC with MRMC 95% CIs (Obuchowski-Rockette), accounting for
  reader and case variance. N readers (random), M cases. Fully crossed. Unit: per-patient.
  Non-inferiority margin (if applicable): ΔAUC > -0.05, pre-specified.
```

## Rules
- **Reader-averaged headline + per-reader rows**: report the reader-averaged estimate (the inferential
  target) *and* each reader, so reader spread is visible. A single averaged AUC alone is insufficient.
- **MRMC CI, not fixed-reader CI**: the reader-averaged CI and any ΔAUC CI must come from an MRMC method
  (OR/DBM) that accounts for **reader + case** variance. Do **not** report a DeLong CI (case-only) for a
  generalising reader claim — it understates uncertainty.
- **State the design**: fully crossed vs split-plot; number of readers (and that they are a random
  sample of the reader population for generalisation); number of cases / prevalence.
- **Unit of analysis**: per-patient vs per-lesion (clustered) — state it; do not analyse clustered
  lesion data as independent.
- **Reading order / washout**: for a within-reader condition comparison, state order randomisation and
  the washout interval (footnote) — it is part of the design's validity.
- **Estimand**: superiority vs non-inferiority; for non-inferiority, pre-specify and report the margin.
  Report ΔAUC (or Δsensitivity/Δspecificity at a fixed operating point) with its MRMC CI.
- **Operating-point metrics**: if sensitivity/specificity are reported, fix and state the operating
  point (reader-declared threshold), and apply the same MRMC variance treatment.

## Common pitfalls (flag in review)
- Reader-averaged AUC only, no per-reader rows (hides a weak reader).
- DeLong / fixed-reader CI used for a claim that generalises to readers (ignores reader variance).
- Clustered per-lesion data analysed as independent.
- Non-inferiority asserted with no pre-specified margin.

## Code

`references/templates/mrmc_analysis.R` produces this table, with sensitivity and specificity in the same
layout, for a **fully crossed** study with two or more conditions. It uses the Obuchowski-Rockette
analysis with random readers and random cases, Hillis degrees of freedom and jackknife covariances
(Hillis et al. 2008, doi:10.1016/j.acra.2007.12.015), fitted by the R package `MRMCaov` (Smith & Hillis
2020, doi:10.1117/12.2549075; GPL-3, `install.packages("MRMCaov")`).

```bash
Rscript "${CLAUDE_SKILL_DIR}/references/templates/mrmc_analysis.R" \
  --input reads.csv --reference "Without AI" --output-dir results --margin-spec 0.05
```

| Column | Content |
|---|---|
| `reader`, `case`, `condition` | one row for every reader x case x condition |
| `truth` | reference standard, 1 = diseased, 0 = non-diseased |
| `rating` | number, **higher = more suspicious**; gives AUC |
| `call` | the reader's own positive (1) / negative (0) decision; gives sensitivity and specificity |
| `patient` | optional; the script stops if a patient contributes more than one case |

- Give `rating`, `call` or both. Do not make `call` from `rating` with a cut-off chosen on the study data.
- Every difference is condition minus `--reference`. Give a `--margin-*` only if it was prespecified; the
  verdict compares it with the lower limit of the two-sided 95% CI (one-sided alpha 0.025).
- `mrmc_table.md` is the table; the CSV files hold unrounded values, the variance components (needed to
  size the next study with `/calc-sample-size`) and P values. With three or more conditions, use the
  Holm-adjusted P values for the comparisons with the reference; the intervals and non-inferiority
  verdicts are not adjusted.
- Report the reader-average rows as the result. The single-reader rows treat the reader as fixed.
- "Not estimable" means the estimated standard error is zero: every reader called every diseased case
  positive, for example, or all readers changed by exactly the same amount. Report the counts; do not
  write P = 1 or P < 0.001.
- Read the notes under the table. A `CAUTION` line marks a result to resolve before reporting: an
  interval clearly narrower (standard error more than 10% smaller) than case sampling alone would give, which is common with few readers and
  makes a false positive more likely; identical calls from every reader; or a reader whose AUC is below 0.5, which usually means a reversed scale.
- Near 0 or 1 the t interval is approximate, and the script says when it had to cut one at the limit.
- The analysis cannot see reading order, washout or how readers were recruited. State them.

**Not covered.** The template stops on missing or repeated reads; it cannot recognise every one of these
designs, so check first:

| Design | Use instead |
|---|---|
| Split-plot, or each case read by only some readers | `iMRMC` (arbitrary designs), or `MRMCaov` directly for its nested designs (Obuchowski et al. 2012, doi:10.1016/j.acra.2012.09.012) |
| Lesion localisation (FROC, LROC) | `RJafroc` |
| Standalone AI against the average reader | `RJafroc` `StSignificanceTestingCadVsRad` |
| Several lesions or images per patient as separate cases | one unit per patient, or a method for clustered data with a biostatistician |
| Only one reader | paired DeLong or McNemar test, with no claim about readers in general |

Pair the table with `make-figures` `exemplar_plots/mrmc_roc.md` (per-reader and reader-averaged curves).
