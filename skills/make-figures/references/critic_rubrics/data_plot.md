# Critic Rubric — Data Plots

Apply this rubric when the generated figure is a data visualization (not a
flow diagram): ROC, forest, KM, calibration, Bland-Altman, confusion matrix,
Manhattan/volcano, box/violin, bar, heatmap. The Claude session should Read the rendered PNG
plus any available exemplars from `references/exemplar_diagrams/{type}/`,
then mark each item below as **PASS / PARTIAL / FAIL** with a one-line
justification.

After scoring, produce a list of concrete matplotlib/seaborn edits that
would resolve every FAIL or PARTIAL item. Return the scored rubric + edit
list to the user.

---

## A. Axes, labels, units

1. **X-axis label** present with units where applicable.
2. **Y-axis label** present with units where applicable.
3. **Axis tick labels** readable (no overlap, sensible density, no scientific
   notation where plain numbers fit).
4. **Axis limits** sensible — no wasted whitespace (e.g., ROC axes should
   be 0–1 exactly, forest plot x-axis should frame all CIs without
   clipping).
5. **Tick direction inward**, tick marks minor/major where needed. No
   chart-spine clutter.

## B. Legend / caption

6. **Legend present** when ≥2 series are shown; placed where it does not
   obscure data.
7. **Legend labels** are descriptive (not "Series 1"); include N or group
   size where relevant.
8. **Legend ordering** matches visual order of series (top to bottom).
9. **Caption-ready** — plot does not rely on external notes the caption
   cannot repeat concisely.

## C. Figure-type–specific requirements

### ROC curve
- AUC and 95% CI displayed on plot or in legend
- Diagonal reference line (chance) shown
- Sensitivity on Y-axis (0–1), 1−Specificity on X-axis (0–1)
- Multiple models distinguished by color AND line style (grayscale-safe)

### Forest plot
- Effect estimates aligned to a vertical reference line (null effect)
- In a non-inferiority or equivalence comparison, the pre-specified margin (both limits for equivalence) drawn and labelled beside the null line (`render_core_figures.py` draws only the null line; add the margin to the returned figure with `ax.axvline`)
- CIs drawn as horizontal bars with appropriate caps
- Box size proportional to study weight
- Diamond summary at the bottom; pooled estimate and CI printed
- Left column: study labels; right column: effect (95% CI) numeric
- Heterogeneity statistics (I², τ², Q p-value) reported in caption or plot

### KM curve
- Number at risk table below the plot
- Median survival and its CI shown or reported in caption
- Log-rank p-value or Cox HR reported
- Curves distinguishable in grayscale (line style + color)
- Censoring marks visible

### Calibration plot
- Ideal diagonal line (y=x) shown
- Flexible (loess or spline) calibration curve with its 95% band; grouped observed vs. predicted points are optional
- Calibration slope and calibration-in-the-large reported, with the Brier score where available; not a
  Hosmer-Lemeshow P value
- Histogram of predicted probabilities overlaid or beside the plot

### Bland-Altman
- Mean difference line
- ±1.96 SD limits of agreement
- LoA values printed
- Scatter points not clipped at plot edges

### Confusion matrix
- Cells annotated with counts AND percentages
- Axis labels "Predicted" / "Actual" (or "Reference")
- Diagonal emphasized (darker color or heavier stroke) if useful

### Manhattan / volcano (agnostic many-exposure scan: ExWAS / EWAS / MWAS)
- Significance threshold line drawn AND its basis stated (FWER/Bonferroni or FDR), with the **number of tests** in the caption
- Y-axis is −log10(p) (Manhattan) or −log10(p) vs effect size (volcano) — a volcano must show effect size, not significance alone
- Hits labeled sparingly (top/threshold-crossing only); the full tested set is in a supplement, not crowded onto the plot
- Direction of effect distinguishable (volcano: up/down; Manhattan: a sign/colour track if signed)
- Caption states whether hits are **replicated** (discovery-only scans are exploratory)

## D. Typography and accessibility

10. **Font size ≥ 8pt at final dimensions** (most journals require 6–7pt min
    for axis numerics, 8pt for labels). At 300 DPI in a 3.5×3.5 inch
    figure, this corresponds to roughly ≥25 px — use `critic_figure.py`
    OCR min-height flag as a proxy.
11. **Single font family** throughout (typically sans-serif). No mixed
    Arial/Helvetica/Times.
12. **Colors from Wong palette** or equivalent colorblind-safe scheme.
    `critic_figure.py` flags out-of-palette fractions >15%.
13. **Grayscale-safe** — every series is distinguishable in grayscale
    conversion, either through line style, marker shape, or luminosity
    differences.

## E. Publication readiness

14. **Vector PDF produced** in addition to PNG.
15. **Dimensions match journal spec** — width per figure_specs.md for the
    target journal (single column ≈3.5 in, double ≈7.0 in).
16. **DPI ≥ 300 (halftone) or ≥ 600 (line art)**.
17. **No duplicate data encoding** (e.g., color + shape + size all mapped
    to the same variable adds clutter without information).
18. **Statistical annotations** — where significance markers are used
    (`*`, `**`, `***`), the caption defines thresholds. Prefer actual
    p-values for publication.

## F. Exemplar comparison (if exemplars exist for this type)

For non-flow types, the worked anatomy models live in `../exemplar_plots/` (e.g.,
`forest_plot.md`) — read the matching one and confirm the draft has every element it lists.

19. **Visual density** comparable to exemplars — not significantly sparser
    or more cluttered.
20. **Annotation style** — placement of summary statistics, N labels,
    p-values consistent with exemplars.

## G. Medical AI / prediction-model checks (added v1.1.0)

Apply when the figure supports a prediction-model or medical-AI claim
(TRIPOD+AI, CLAIM 2024, STARD-AI, CONSORT-AI). Source:
`reporting_guideline_figure_map.md` "AI-specific figures most often
missing."

21. **Calibration plot accompanies discrimination** — when the manuscript
    reports AUC/c-statistic, a calibration plot is also presented (or the
    figure is paired with one). TRIPOD+AI mandates calibration; AUC alone
    is insufficient evidence of model fitness.
22. **Subgroup / fairness panel** — when the deployment claim covers
    multiple demographic groups, sites, or scanner vendors, performance
    is shown stratified by at least one such axis. CLAIM 2024 §C and
    TRIPOD+AI both require this.
23. **Colorblind-safe + redundant encoding** — color carrying diagnostic
    meaning is paired with at least one non-color cue (line style, marker
    shape, or direct label) so the figure survives deuteranopia
    simulation and grayscale conversion. (Crameri 2024.) Stronger than
    the existing item D.13.
24. **Dataset-flow visible** — for AI papers reporting performance on a
    test set, the manuscript also includes a dataset-flow diagram with
    counts at training / tuning / internal-test / external-test splits.
    Required by STARD-AI, CLAIM 2024, TRIPOD+AI. If the figure under
    review is not the dataset-flow itself, confirm one exists elsewhere
    in the manuscript.
25. **Decision-curve analysis (when claiming clinical utility)** — papers
    that argue "this model would change clinical management" must
    accompany discrimination/calibration with a decision-curve plot
    (Vickers & Elkin, *Med Decis Making* 2006). Recommended by TRIPOD+AI.

---

## Scoring output format

```
## Critic report (data plot, round T)

| Item | Score | Note |
|------|-------|------|
| A.1 X-axis label | PASS | — |
| A.2 Y-axis label | FAIL | Missing units ("Sensitivity" should be unitless OK; but "Time" needs "(months)") |
| ...

### Required edits before next render
1. Add unit "(months)" to Y-axis label.
2. Increase legend font from 6pt to 8pt.
3. ...

### Overall verdict
[ ] PASS — ready for manuscript
[ ] REFINE — items above must be fixed before next round
```

Record `critic_pass: yes | partial | no` and `refine_rounds: N` in the
`_figure_manifest.md` for this figure after the final round.
