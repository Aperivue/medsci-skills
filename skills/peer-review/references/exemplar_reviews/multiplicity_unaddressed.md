# Exemplar — multiplicity not addressed (trials)

**Finding class:** nominally significant results across secondary endpoints, time points,
or subgroups are presented as confirmatory evidence without a prespecified procedure to
control the error rate for those claims.
**Typical severity:** **Major #1** when these results carry the headline efficacy claim
after a non-significant primary result. **Minor** when the primary is positive, secondary
analyses are labelled exploratory, and only reporting of the multiplicity strategy is unclear.

## What the reviewer noticed

In this synthetic two-arm phase III trial, participants were randomly assigned to an oral
study drug or matching placebo. Table [X] reports the prespecified primary endpoint, change
in symptom score at week 12. The treatment difference is −0.3 points (95% CI −0.7 to 0.1).
The Abstract and opening of the Discussion lead with “significant” improvements on several
of eight secondary endpoints assessed at weeks 4, 8, and 12 and in post-hoc subgroups shown
in Figure [Y]. Methods (Statistical analysis) uses a nominal threshold of p < 0.05 for
each test and reports no gatekeeping, p-value adjustment, or false discovery rate procedure.
The registration and statistical analysis plan (SAP) name the primary endpoint but give
no secondary testing hierarchy or designation of which other tests were confirmatory.

## Weak phrasing (avoid)

> There are too many p-values. Please correct for multiple comparisons.

(The comment leaves the authors guessing which claims and tests need attention.)

## Strong phrasing (model this)

> In Table [X], the prespecified week-12 symptom score comparison did not reach statistical
> significance. The Abstract and opening of the Discussion emphasise favourable secondary
> results across visits and post-hoc subgroup results in Figure [Y]. Using p < 0.05 for
> each test can increase the chance of at least one false positive across the set of tests.
>
> I'd suggest identifying which endpoints and time points were designated confirmatory
> in the protocol or SAP and pointing readers to the relevant version and section. If a
> multiplicity procedure was prespecified, it would help to apply it as written and report
> which hypotheses were eligible for formal testing and which met the criteria. For example,
> if a fixed sequence or gatekeeping procedure required success on the primary, the testing
> sequence stops there. If the plan used a graphical procedure or Holm adjustment, please
> show the prespecified hypothesis families and how the procedure was applied.
>
> If there was no prespecified multiplicity strategy, I'd suggest labelling the secondary
> and subgroup analyses exploratory and leading with the effect estimates and confidence
> intervals across the analyses. Please identify any unadjusted intervals as nominal.
> For subgroup claims, it would help to report treatment-by-subgroup interaction tests
> and the estimated differences in treatment effect with confidence intervals. The
> interaction addresses whether the treatment effect varies across subgroup levels.
>
> I'd suggest leading the Abstract and Discussion with the primary estimate and its
> uncertainty, and stating that the trial did not establish efficacy on the prespecified
> primary endpoint. Any secondary or subgroup p-values adjusted using a strategy chosen
> after seeing the results would still be exploratory and leave the primary conclusion
> unchanged.

## Severity calibration

This is **Major #1** when unadjusted secondary or subgroup tests carry the headline
efficacy claim after a non-significant primary. The evidence supporting that claim needs
reassessment. It is **Minor** when the primary result is positive, the secondary analyses
are already labelled exploratory, and the only issue is unclear reporting of the
multiplicity strategy.

## What this is not

`selective_outcome_reporting.md` concerns undisclosed switching or omission of outcomes.
Here the registered primary stays primary and is reported. An ICEMAN-type subgroup
credibility assessment asks whether a proposed effect modification is believable on the
available evidence. P-hacking via analytic flexibility concerns choices such as changing
models or cutoffs after inspecting results. Multiplicity can arise even when all models
and cutoffs are fixed, because the interpretation draws on many tests.

## Related checks

Phase 2H RCT / Intervention-Trial in `SKILL.md` and RC4 (Multiplicity & outcome hierarchy)
in `rct_trial.md`. `/check-reporting` `CONSORT.md` items 3 (Protocol and SAP), 14 (Outcomes),
21a (Statistical methods), 21d (Additional analyses), 26 (Outcomes and estimation),
28 (Ancillary analyses), and 30 (Limitations). For the protocol, see `SPIRIT.md` items
5 (Protocol and SAP), 16 (Outcomes), 27a (Statistical methods), and 27d (Additional analyses).
