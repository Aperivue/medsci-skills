# Exemplar anatomy — alluvial (Sankey) plot of treatment sequencing

A worked **anatomy model** for the alluvial plot that shows how one cohort moves through lines of
therapy (or through treatment states at fixed time points) in a routine-data or registry study.
Where `swimmer_plot.md` shows *how long* each patient stays on treatment, this one shows *where the
cohort goes next*. Synthetic — describes what each element must show, not an image to copy.

## Elements
- **Axes = one ordering, stated.** Either **lines of therapy** (1L, 2L, 3L: event-anchored) or
  **fixed time points** (index, 6, 12, 24 months: time-anchored). Name which in the axis titles and
  the caption; the two answer different questions and must not share one figure.
- **Strata = mutually exclusive states at each axis**, including the states that end a path:
  **treatment-free**, **died**, **lost to follow-up** and **still on the current line at data
  cut-off**. With these shown, every axis adds up to the index cohort, so the reader can see where
  patients went. Keep the last two apart on a line-of-therapy axis: one is missing information,
  the other is ongoing treatment, and they mean different things to a reader.
- **Ribbon width proportional to the number of patients**, on one scale across the whole figure.
  Print **n (and %) on each stratum** and the **axis total** under each axis.
- **Percentages with a named denominator.** State whether a percentage is of the **index cohort**
  or of **patients alive and observed at that axis**; the two diverge quickly after 2L.
- **The line-of-therapy algorithm in the caption** — what starts a new line (switch, add-on,
  restart after a gap of N days), what does not (dose change, short interruption), and the index
  date. Sequencing figures are only comparable when this rule is stated.
- **Cohort and data provenance** — data source, eligibility, enrolment window, data cut-off and
  minimum possible follow-up, so a short-follow-up patient's empty later axes are not read as
  "no further treatment".
- **Stable stratum order and colour** across axes (absorbing states at the bottom), and say whether
  ribbons are coloured by **origin state** or by **destination state**.
- **Rare regimens grouped into "Other"**, with the grouping and any small-cell suppression threshold
  stated and the full transition table in a supplement.

## Discipline (what the figure must not do)
- **Do not drop patients who die, are censored or stop treatment.** If those ribbons just end,
  later axes look like the whole cohort and the plot shows only survivors (a survivorship view
  presented as a cohort view).
- **Do not read a pathway as a treatment effect.** Who receives 2L drug B after 1L drug A reflects
  prognosis, response, tolerance, guidelines and access (confounding by indication). The figure
  is descriptive; comparative claims need a separate design and analysis.
- **Do not imply timing.** Ribbon length carries no time, and patients reach 2L at very different
  times. Pair with time to next treatment (`km_curve.md`, or `cumulative_incidence.md` with death
  as the competing event) or a `swimmer_plot.md` when duration matters.
- **Do not overload an axis.** Beyond roughly six to eight strata the ribbons become unreadable;
  group regimens by class and move detail to the supplement rather than shrinking labels.
- **Do not draw transitions that skip axes or hide re-treatment.** Ribbons join adjacent axes only;
  a return to an earlier regimen gets its own stratum (for example "1L re-challenge") or a footnote.
- **Do not print percentages without counts**, and do not show cells small enough to identify
  patients when the data agreement forbids it.

## Common omission
- The **end states (died, lost to follow-up, still on treatment at data cut-off) and the per-axis
  denominators** — without them an alluvial plot cannot be checked against the cohort, and attrition reads as a
  treatment choice. Cross-reference `critic_rubrics/data_plot.md` §C, `swimmer_plot.md`,
  `cumulative_incidence.md`, and the RECORD extension of STROBE for routinely collected data.
