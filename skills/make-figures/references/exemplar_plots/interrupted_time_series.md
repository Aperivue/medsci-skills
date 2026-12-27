# Exemplar anatomy — interrupted time series plot (segmented regression)

A worked **anatomy model** for the main figure of an interrupted time series (ITS) study: an
outcome measured at regular intervals before and after an intervention or policy that started at a
known time, with the fitted pre-intervention trend, the post-intervention trend and the
counterfactual line the pre-period trend projects. Synthetic — describes what each element must
show; not an image to copy.

## Elements
- **X-axis = calendar time** at the analysis interval (week, month, quarter), labelled with real
  dates rather than "time point 1, 2, 3", and spanning the full pre- and post-intervention windows
  that entered the model.
- **Y-axis = the outcome as modelled**, with units and the denominator for rates (for example
  "Admissions per 100 000 population per month"). If the model ran on a transformed scale (log
  rate, logit), say so and plot on the scale the effect is reported on.
- **Observed values as points**, one per interval, so the reader sees the noise, the seasonality and
  any outliers. A line joining them is optional; the points must stay visible under the fitted
  lines.
- **Intervention time drawn as a vertical line**, labelled with the intervention and its start date.
  Where the change was phased in or announced before it began, mark the **transition period** as a
  shaded band and state in the caption whether those intervals were excluded or modelled.
- **Fitted pre-intervention segment** and **fitted post-intervention segment** as solid lines from
  the segmented model, drawn only over the intervals each segment covers.
- **Counterfactual line**: the pre-intervention trend projected into the post-intervention period,
  drawn dashed and labelled (for example "Expected without the intervention"), so the gap between
  it and the post-intervention fit is the visual effect. Its confidence band, if shown, widens with
  distance from the intervention.
- **Effect estimates in the caption or on the panel**: the **level change** (immediate step at the
  intervention) and the **slope change** (difference in trend after versus before), each with its
  95% CI, on the reported scale; or an absolute or relative difference between observed and
  counterfactual at a stated time after the intervention, with its CI.
- **Model in the caption**: segmented regression (or ARIMA, or a generalized linear model for counts
  with a stated offset), the number of pre- and post-intervention points, how **autocorrelation**
  was checked and handled (for example residual autocorrelation function, Durbin–Watson, Newey–West
  standard errors, or an AR term), how **seasonality** was handled (Fourier terms, month indicators,
  seasonal ARIMA), and how overdispersion was handled for counts.
- **A control series where one exists** (a comparable population, region or outcome not exposed to
  the intervention) drawn in the same panel or a facet on the same y-axis, with its own fit, so a
  change that also appears in the control is not read as an effect of the intervention.

## Discipline (what the figure must not do)
- **Do not draw a single line through the whole series** or fit only the post-period. The figure
  shows the pre-trend, the post-trend and the counterfactual; without the counterfactual the reader
  cannot tell the effect from the trend that was already there.
- **Do not compare one pre-period mean with one post-period mean** and call it an ITS. A before-after
  bar chart ignores the secular trend and is not this design.
- **Do not hide too few points or a short pre-period.** State the number of points per segment;
  very short series give unstable trend estimates, and a pre-period that does not cover a full
  seasonal cycle cannot separate seasonality from trend.
- **Do not choose the break point from the data.** The intervention time, any lag and any transition
  period are set before looking at the series; a break placed where the curve visibly bends is a
  data-driven claim and must be labelled exploratory.
- **Do not ignore co-interventions and changes in measurement.** Another policy at the same time,
  a change in coding, case definition or data source, or a change in the population covered can
  produce a step on its own; name them in the caption or a footnote, and mark known ones on the
  time axis.
- **Do not extend the counterfactual far past the data that supports it.** Projection uncertainty
  grows with distance from the intervention; stop the post-period where the assumption that the
  pre-trend would have continued is no longer defensible, and say why.

## Common omission
- The **counterfactual line** and the **autocorrelation and seasonality handling** — without them
  the figure cannot show what the effect is measured against, and the CIs on the level and slope
  change may be too narrow. Score with `critic_rubrics/data_plot.md`; compare the
  no-extrapolation discipline in `km_curve.md` and `dose_response_spline.md`.
