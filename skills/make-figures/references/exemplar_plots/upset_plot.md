# Exemplar anatomy — UpSet plot (set intersections)

A worked **anatomy model** for an UpSet plot — the figure for *which combinations of sets occur,
and how often*: co-occurring conditions (multimorbidity), overlap of diagnostic criteria, shared
variants or shared failure cases. It complements `critic_rubrics/data_plot.md` §A/§B/§D/§F
("exemplar comparison, if exemplars exist"). Synthetic — describes what each element must show,
not an image to copy. Pairs `confusion_matrix.md` (two-way special case) and the `analyze-stats`
contingency table-type.

## Elements
- **The membership matrix** — one row per set, one column per intersection; a filled dot marks
  membership, a vertical connector joins the dots of a multi-set intersection, and an **empty
  column of dots** is the "in no set" bucket when it exists. Set rows are labelled with the set
  definition (and N) on the left, never only a code or an abbreviation.
- **Top bar panel = intersection cardinality**, sorted **descending by size** in the matrix order,
  one bar per intersection; the bar axis carries the unit (patients / individuals / cases) and the
  ordering rule is stated in the caption rather than implying biological rank.
- **Left bar panel = marginal set size**, one horizontal bar per set on the same count scale as the
  intersection bars — without these, a reader cannot see that a large intersection is simply a
  large set (a two-way overlap is bounded by its smallest margin).
- **Denominator and universe stated** — the number of distinct individuals in the analysis, how
  many belong to at least one set, how many to none, and **what percentage base** the reported
  percentages use (of the universe, or of set membership). Percentages appear on or beside the
  bars as n (% of stated base).
- **Truncation stated** — the minimum intersection size or top-k cut, the number of intersections
  shown out of the total, and the total count in the dropped tail; the tail is not silently
  discarded.
- **Set ascertainment stated** — the time window, code/diagnostic source or assay per set, whether
  a set is cumulative or point-prevalent, and whether sets may overlap by construction (one
  mutually exclusive category plotted as an UpSet is a disguised bar chart).
- **Co-occurrence is a claim, and it needs an expectation** — if the panel asserts overlap beyond
  chance, add the comparison against expected under independence (observed/expected ratio, or
  log-odds with CI, or a permutation/exact test) with the **test and multiplicity correction
  named**; a raw UpSet is description only.
- **Colour and encoding** — colour carries at most one pre-specified attribute, applied
  consistently across the matrix and both bar panels, with set identity on the row label so the
  figure survives greyscale print and colour-vision deficiency.

## Discipline (what the figure must not do)
- **Do not read a large overlap as co-occurrence beyond chance.** With common conditions, the
  largest intersection is usually the largest-margins product; prevalence alone generates most of
  what the bars show. Without an expectation model the panel supports description, not association.
- **Do not compare bar heights across cohorts of different N** — counts are not comparable; plot
  proportions against a stated base or show both cohorts as parallel panels with their own N.
- **Do not truncate intersections silently** (top-10 with no note hides that the omitted tail
  carries the majority of individuals) and **do not drop the "no set" / unknown-status group** —
  the universe must reconcile to the study N.
- **Do not use it for one categorical variable** whose levels are mutually exclusive; a single
  ordered bar chart is the honest figure and the UpSet implies combinations that cannot exist.
- **Do not mix the unit** — visits or events per patient are not patients; state the unit and
  never let a weighted count borrow the patient denominator.
- **Do not claim a set is "absent"** where ascertainment was incomplete — an unnotated code or
  missing assay is indistinguishable from a true absence in the matrix.

## Common omission
- The **marginal set-size bars** and the **denominator/reconciliation to the study N**, the
  **truncation note**, and — where overlap is interpreted — the **expected-under-independence
  comparison with its multiplicity correction**. Dropped, the figure becomes a decorative mosaic
  whose largest bar invites a comorbidity claim the data cannot support. Cross-reference
  `critic_rubrics/data_plot.md` §A–§F, `confusion_matrix.md` for the two-set special case, and the
  `analyze-stats` contingency table-type.
