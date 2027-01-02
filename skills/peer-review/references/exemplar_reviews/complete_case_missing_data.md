# Exemplar — complete-case analysis with substantial missing data

**Finding class:** a multivariable model is fitted only to participants with every covariate
recorded, a large share of the cohort drops out of the analysis as a result, and the adjusted
estimate is reported as if it described the whole cohort.
**Typical severity:** **Major #1** when the headline adjusted estimate rests on a complete-case
analysis that loses a substantial part of the cohort and the included and excluded participants
plausibly differ in ways related to the outcome. **Minor** when missingness is small, the approach
is justified, and only its reporting is incomplete.

## What the reviewer noticed

In this synthetic retrospective cohort from routinely collected records, the exposure is a
long-term medication and the outcome is hospital admission within five years. The flow diagram
in Figure [X] ends at 24,000 eligible patients. Table [Y], the adjusted model, is based on 14,900:
body mass index, smoking status and an eGFR value are missing for about 38% of patients, and
Methods (Statistical analysis) says only that "patients with missing data were excluded". The
baseline table describes all 24,000, so the reader cannot see who was excluded. The Abstract
reports the adjusted hazard ratio from Table [Y] as the main finding.

## Weak phrasing (avoid)

> Complete-case analysis is biased. Please use multiple imputation.

(The comment asserts bias without a reason and prescribes one method without the assumptions.)

## Strong phrasing (model this)

> Table [Y] is based on 14,900 of the 24,000 eligible patients in Figure [X], because patients
> missing body mass index, smoking status or eGFR were excluded. That is about 38% of the cohort.
> In routine records these values are often missing for reasons linked to health and contact with
> care, which can also be linked to admission. If so, the adjusted hazard ratio may not describe
> the full cohort, and it may be biased.
>
> It would help to report the number and percentage missing for each variable, to extend the flow
> diagram to the analysed sample, and to add a column comparing the included and excluded
> patients, including their crude admission rates.
>
> I'd suggest stating which missing-data mechanism the analysis assumes and why it is plausible
> here. If missing at random is reasonable given the recorded variables, multiple imputation would
> let the analysis use the full cohort. Please describe the imputation model, including whether
> the outcome and the exposure were in it, the number of imputations, and how the estimates were
> combined, and show the complete-case result beside it.
>
> If the two analyses differ, I'd suggest adding a sensitivity analysis that explores departures
> from missing at random for the variable with the most missing data, and discussing this in the
> Limitations.

## Severity calibration

This is **Major #1** when a large share of the cohort is lost, the excluded patients plausibly
differ in prognosis, and the headline estimate comes only from the complete cases. It is
**Minor** when missingness is a few percent, or the authors justify the complete-case approach
and show it agrees with a principled alternative, and the asks are reporting ones (counts per
variable, flow to the analysed sample, included vs excluded comparison).

## What this is not

Complete-case analysis is not always biased. For a regression model, it can give unbiased
estimates when missingness in the covariates does not depend on the outcome, given the variables
in the model; the finding is the unexamined assumption and the unreported loss, not the method
itself. Missing outcome data and loss to follow-up in a trial are a separate finding. Imputing a
missing value as "normal" or using a missing-indicator category is a different, usually worse,
shortcut and should be named as such.

## Related checks

O5 (Missing-data mechanism and complete-case collapse) in `domain-probes/observational_confounding.md`.
`/analyze-stats` `references/analysis_guides/missing_data.md` for the analysis itself.
`/check-reporting` `STROBE.md` items 12c (how missing data were addressed), 13a and 13b (numbers
and reasons at each stage), 14b (number with missing data for each variable) and 19 (limitations).
