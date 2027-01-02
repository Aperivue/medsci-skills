# Exemplar — two-gate (case-control) sampling in a diagnostic accuracy study

**Finding class:** sensitivity and specificity are estimated on confirmed cases and healthy
controls sampled separately, and then presented as the test's accuracy in the clinical
population where it would be used.
**Typical severity:** **Major #1** when the headline claims accuracy for an intended use (triage,
rule-out, screening) in routine practice. **Minor** when the study is framed as an early-phase
proof of concept, the design is named as a limitation, and the conclusions stay within it.

## What the reviewer noticed

In this synthetic retrospective study, an AI model reads chest radiographs for a target lung
disease. Methods (Participants) describes two sources: 400 patients with the disease confirmed by
CT and specialist review, drawn from a disease registry, and 400 controls from a health-check
programme with a normal radiograph report. Table [X] gives sensitivity 0.94 and specificity 0.96.
The Abstract and Discussion conclude that the model "can be used to triage radiographs in the
emergency department". No patients with other conditions that look similar on a radiograph are
included, Table [Y] gives no distribution of disease severity, and the study prevalence of 50%
is used to report PPV and NPV.

## Weak phrasing (avoid)

> The sample is biased, so the results are not valid.

(The comment does not say which bias, where it sits, or what would fix it.)

## Strong phrasing (model this)

> Methods (Participants) describes cases taken from a disease registry and controls from a
> health-check programme with normal radiographs. As I read it, this is a two-gate, case-control
> sampling design rather than a consecutive or random series of patients in whom the disease is
> suspected. In that design the cases tend to be clearer and the controls healthier than in
> practice, so the sensitivity and specificity in Table [X] may be higher than the model would
> achieve in the emergency department population named in the conclusion.
>
> I'd suggest stating the sampling design plainly in the Abstract and Methods, and reporting the
> distribution of disease severity in the cases and the alternative diagnoses among the controls.
> Since the controls have no competing findings, it would help to know how the model performs on
> radiographs with conditions that can mimic the target disease, if such images are available.
>
> The PPV and NPV in Table [X] use the study's 50% prevalence, which is set by the design. I'd
> suggest removing them, or recalculating them for a stated range of prevalence with that range
> justified.
>
> If no consecutive cohort is available, I'd suggest describing the study as an early-phase
> evaluation and moving the triage claim to future work, ideally a single-gate study in patients
> presenting with the relevant symptoms, with the reference standard applied to all of them.

## Severity calibration

This is **Major #1** when the conclusion or Abstract claims accuracy for a clinical role, because
the design can inflate both sensitivity and specificity and the claim depends on those numbers.
It is **Minor** when the paper presents itself as a first evaluation, names the design as a
limitation, and draws no conclusion about use in practice; the remaining asks are reporting ones
(severity spectrum, alternative diagnoses, no design-driven PPV and NPV).

## What this is not

`reference_standard_validity.md` concerns how the disease status itself was established; here
the reference standard may be sound and the problem is who was sampled. `ai_overclaiming.md`
concerns generalisation beyond the study sites or readers; a two-gate study can overstate accuracy
even at its own site. A case-control design is a reasonable first step for a new test, and the
finding is about the distance between that design and the claim, not the design alone.

## Related checks

D2 (Spectrum and sampling design) in `domain-probes/diagnostic_accuracy.md`. QUADAS-2 Domain 1
(Patient selection), including whether a case-control design was avoided (`/check-reporting`
`QUADAS2.md`). `STARD.md` items 3 (intended use and clinical role), 5 (prospective or
retrospective), 8 and 9 (where and when participants were identified; consecutive, random or
convenience series), 21a and 21b (severity of disease; alternative diagnoses), 26 (limitations)
and 27 (implications for practice, including intended use). For AI index tests, see also
`STARD_AI.md`.
