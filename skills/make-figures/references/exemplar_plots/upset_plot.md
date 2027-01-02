# Exemplar anatomy — UpSet plot (set intersections)

A worked **anatomy model** for the UpSet plot: how many units fall in each combination of several
binary sets — co-occurring conditions in a multimorbidity cohort, which of several tests or readers
flagged a case, which data sources hold a record. It replaces a Venn diagram once there are more than
three sets. Synthetic — describes what each element must show; not an image to copy. Pairs the
descriptive table of the same cohort and, for a linkage or screening flow, `prisma_flow.md` or the
flow diagram of the study.

## Elements
- **Intersection-size bar chart on top**, one bar per combination, with the count printed above
  each bar. The caption states that the bars are **exclusive** intersections (units in exactly these
  sets and no other) — the default, and the only reading under which the bars add up to the
  cohort — or says plainly if inclusive counts are shown instead.
- **Combination matrix below the bars**: one row per set, one column per combination, a filled dot
  for each set in the combination joined by a vertical line, and empty grey dots for sets not in it.
  Rows and bars share one column grid so each bar sits directly above its dot pattern.
- **Set-size bars beside the matrix**, one per set, showing each set's total (all units in that set,
  whatever else they have), with n and % of the denominator.
- **Denominator stated**: the counting unit (patients, episodes, lesions) and N in the caption, with
  the count of units in **none** of the sets shown as its own bar or stated, so the plot accounts
  for the whole cohort.
- **Ordering stated**: combinations sorted by size, or grouped by degree (number of sets) and then by
  size; sets ordered by size or by a clinical logic. The ordering is part of the reading, so the
  caption names it.
- **Display threshold stated** when small combinations are hidden: "combinations with fewer than 10
  patients (n = 212 in total across 31 combinations) not shown". The hidden total is given so the
  visible bars do not look like the whole cohort.
- **Optional attribute panel** (a box plot or bar of outcome rate per combination) goes under the
  matrix on the same column grid, with its own axis label and n per column, when the text makes a
  claim about a combination.

## Discipline (what the figure must not do)
- **Do not use a Venn or Euler diagram for four or more sets.** Areas are not proportional to counts
  and some combinations cannot be drawn; the UpSet layout exists to fix this.
- **Do not count a missing value as absence from the set.** Units whose membership is unknown for a
  set (the test was not done, the source was not linked) are excluded with their number given, or
  shown as a separate state; otherwise the "none" and single-set bars are inflated.
- **Do not mix counting units** — a patient with two episodes counted twice in one set and once in
  another breaks the arithmetic; define the unit and the time window in which membership is
  assessed (ever, at baseline, within 12 months).
- **Do not read co-occurrence as cause, cluster or sequence.** The plot shows overlap at one time
  point; it is not a disease trajectory, and a large combination may only reflect common sets.
  Where the claim is that two sets co-occur more than chance, report the expected count or an
  association measure alongside.
- **Do not show small cells that the data provider's disclosure rules forbid.** State the
  suppression threshold (for example, counts below 5 or 10) and show suppressed cells as "<5"
  rather than dropping them without a note.

## Common omission
- The **exclusive-vs-inclusive definition of the bars**, the **"none" count and denominator**, and
  the **total hidden below the display threshold** — what this figure most often drops, and what
  lets the reader check that the combinations add up to the cohort. Cross-reference
  `critic_rubrics/data_plot.md` §A–B (axes, labels, legend and caption) and the Table 1 type in
  `analyze-stats` `references/table-standards/table-types/table1_demographics.md`.
