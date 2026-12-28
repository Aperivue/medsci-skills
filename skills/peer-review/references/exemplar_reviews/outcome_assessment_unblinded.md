# Exemplar — outcome assessment not blinded (trials)

**Finding class:** in a trial where participants and treating staff know the allocation, a
subjective primary outcome is scored by people who also know it, and the manuscript neither
blinds the assessment nor shows it is robust to that knowledge.
**Typical severity:** **Major #1** when an unblinded, judgement-based assessment carries the
primary efficacy claim and blinded assessment was feasible. **Minor** when assessors were
blinded, or the outcome is objective, and only the reporting of who was blinded is unclear.

## What the reviewer noticed

In this synthetic two-arm randomised trial, adults with chronic low back pain were assigned
to a twelve-week supervised exercise programme or to usual care. Methods (Interventions)
says the trial was open-label because the programme cannot be masked. Methods (Outcomes)
names the primary outcome as a clinician-rated functional mobility score at week 12, and
Methods (Procedures) says the score was recorded by each participant's treating
physiotherapist during the final session. Table [X] reports a between-group difference of
4.1 points (95% CI 1.2 to 7.0) on the clinician-rated score. The patient-reported disability
questionnaire in Table [Y] shows a difference of 1.0 point (95% CI −1.5 to 3.5). The Abstract
concludes that the programme "improves function". The manuscript does not say whether
anyone outside the treating team scored the outcome, or whether assessors were asked to
guess the allocation.

## Weak phrasing (avoid)

> This is an unblinded trial, so the results are biased and not reliable.

(The comment treats an unavoidable feature of the design as the flaw. It does not say which
outcome is affected or what the authors could do about it.)

## Strong phrasing (model this)

> I appreciate that the exercise programme cannot be masked from participants or the treating
> physiotherapists (Methods, Interventions). My concern is narrower: per Methods (Procedures),
> the week-12 clinician-rated mobility score that carries the primary result in Table [X] was
> recorded by each participant's own physiotherapist, who knew the allocation and had
> delivered the programme. A judgement-based score recorded by someone with that knowledge
> can drift in the expected direction without anyone intending it.
>
> It would help to state in Methods who recorded the primary outcome, whether they had any
> role in delivering the intervention, and whether they knew the allocation. If any
> assessments were made by a blinded assessor, or if sessions were video-recorded, I'd suggest
> re-scoring a sample blind to arm and reporting agreement with the original scores. If
> assessors recorded a guess of the allocation, reporting it would show how well blinding held.
>
> The patient-reported disability result in Table [Y] points the same way but is smaller and
> its interval includes no difference. It is also rated by someone who knew the allocation,
> the participant, so it is not an independent check on the clinician-rated score. I'd suggest
> presenting the two outcomes side by side in the Abstract and Discussion, and qualifying the conclusion that the programme improves
> function until a blinded or objective measure supports it.

## Severity calibration

This is **Major #1** when the primary efficacy claim rests on a subjective outcome scored by
people who knew the allocation, blinded assessment was feasible, and no blinded or objective
outcome supports the same claim. The reported effect may be partly an assessment effect. It
is **Minor** when an independent assessor was blinded, or the primary outcome is objective
(for example a laboratory value or all-cause death), and the manuscript only fails to say who
was blinded.

## What this is not

`reference_standard_validity.md` concerns an unblinded or imprecise reference standard in a
diagnostic-accuracy study, not the outcome of a trial. Functional unblinding (RC2) concerns a
trial described as blinded whose arms are easy to tell apart. Here the trial is openly
unblinded and the gap is the choice of assessor. Lack of participant blinding in an
exercise or surgical trial is not by itself a flaw to raise. The comment is about the
assessment that could have been blinded.

## Related checks

RC2 (Blinding & functional unblinding) in `domain-probes/rct_trial.md`. `/check-reporting`
`CONSORT.md` items 14 (Outcomes), 20a (Blinding — who), 20b (Blinding — how), 26 (Outcomes
and estimation), and 30 (Limitations). For the protocol, see `SPIRIT.md` items 24a and 24b.
For risk of bias, RoB 2 Domain 4 (Bias in measurement of the outcome).
