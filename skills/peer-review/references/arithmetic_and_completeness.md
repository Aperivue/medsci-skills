# Arithmetic closure, acquisition completeness and attached data (original articles)

Supporting material for [`../SKILL.md`](../SKILL.md) Phase 2, steps 4 and 5. SR/MA manuscripts have
their own gate ([`domain-probes/sr_ma.md`](domain-probes/sr_ma.md) P0).

## 1. Arithmetic closure

Step 4 checks the manuscript's own numbers against each other before any criticism is drafted;
Phase 4 item 15 verifies a discrepancy before it becomes a comment. Start with the main PDF and
follow the supporting material it cites; an input you cannot find is unverified, not missing.

- **(a) Flow.** At each stage, the unique exclusions reconcile the count entering with the count
  leaving, down to the analytic N.
- **(b) Partitions.** Mutually exclusive, exhaustive categories on the same unit, including any
  unknown category, sum to their parent.
- **(c) Validation or audit samples.** When a sample's prevalence is compared with the full set,
  ask how the sample was drawn and whether the comparison accounts for that design.
- **(d) 2×2 tables.** For a single unweighted table at one threshold, cells sum to the margins, and sensitivity, specificity, PPV and NPV
  re-derive from the cells. When only metrics are printed, ask whether one table of non-negative
  whole-number cells at the stated margins reproduces all of them within rounding; if none does, ask the
  authors which denominator or averaging each metric used.
- **(e) Percentages and headline numbers.** Unweighted Table 1 percentages match their counts
  (averaged or weighted statistics follow their stated computation), and each Abstract number traces to the analysis, unit and denominator it came from.

`/self-review`'s `check_cohort_arithmetic.py` and `check_table_percentages.py` help with the
count and percentage checks in tables; tracing the Abstract is done by hand.

Record the result even when everything closes. A mismatch is a lead until Phase 4 item 15 has
tested it, and its severity follows its effect on the conclusions.

## 2. Acquisition parameters

Re-derivation never reaches a variable that was not reported. For an imaging study, check the
Methods, supplement and tables for the acquisition variables that plausibly affect the claim (MR:
vendor, field strength, sequences; CT: reconstruction kernel, slice thickness, contrast phase,
cone-beam versus multidetector), and ask whether performance differs across them where the strata
are large enough to say something. When a variable coincides with another (one scanner per site),
results by combination can still be described, but a separate effect cannot be attributed to
either.

## 3. Recomputing from attached data

Use this when participant- or measurement-level data come with the submission or sit at a link it
gives. Section 1 compares the manuscript's numbers with each other; this section compares them with
the data they are said to summarize. Work on a local copy. The permission step in `../SKILL.md`
Phase 1 covers the data files too: do not put them in an AI tool or an online service the journal
has not allowed. If opening a link would show the authors who you are (a login, an access request),
ask the editor for a copy instead.

- **(a) Printed summaries.** On the stated analysis set, recompute n, the mean and SD (or median and
  IQR) and the primary P value for the results that carry the main claim, with the analysis method
  the manuscript reports, allowing for rounding and for simulation error in bootstrap, permutation
  or imputed results. If the file lacks an input the method needs, record the result as not
  checkable, not as a mismatch. When a checkable result does not reproduce, ask which file version,
  exclusions, weights or transformation were used. A group mean and SD that the file does not give
  deserve this question even when every number in the manuscript agrees with every other. In a
  December 2026 list of 500 papers whose data matched random-number-generator output
  (https://blacklight.science/posts/papers-report-rng-data/), several entries describe printed means
  and SDs that were the settings used to generate the values, not the statistics of the file.
- **(b) Repeats and precision.** Look for runs of values that recur across participants, groups or
  variables measured independently, replicates that differ from each other by the same amounts in
  several conditions, and more decimals than the instrument records. Exported, averaged or converted
  values can carry extra decimals legitimately.
- **(c) Relations between columns.** Recompute derived variables (BMI from height and weight, change
  from baseline and follow-up, a total from its parts). Where two measurements are known to go
  together, see whether they do; a small or selected sample can hide a real correlation, so its
  absence alone is not a finding.
- **(d) Ordinary explanations first.** Read the Methods, the supplement and the data file's notes for
  simulation, imputation, plotting jitter, normalization, or values altered for de-identification.
- **(e) Generator matching, only if the journal asks for it.** `rngdetect`
  (https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector) compares
  columns and vector figures with the output of common generators at common seeds. It is a separate
  tool, not part of this skill and not needed for (a) to (d). A few values, or heavily rounded ones,
  can match by chance, and the absence of a match says nothing about other seeds or generators. A
  match shows where numbers could have come from, not why they are in the file.

**Where to write it.** A summary that does not reproduce is an ordinary comment to the authors: give
the table, the column and both values, and ask for the explanation. When the pattern suggests that
values were not measured, put it in the Confidential Comments instead, with the file, columns, rows
and calculation so that the editor can repeat it, and ask how the journal wants it handled. Stop
there: do not investigate further unless the journal asks. Describe what the data show; do not write
that they were fabricated, and do not contact the authors. ICMJE places the procedure for integrity
concerns with the editor (Recommendations, section III.B).
