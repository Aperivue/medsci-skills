# Exemplar — prediction model developed on too few outcome events

**Finding class:** a clinical prediction model is built from many candidate predictors on a
dataset with few outcome events, and its apparent performance on the same data is reported as
the model's expected performance in practice.
**Typical severity:** **Major #1** when the headline discrimination or calibration is the apparent
(development-data) performance of a model whose sample size was not justified. **Minor** when
internal validation corrected for optimism and only the sample-size reporting is incomplete.

## What the reviewer noticed

In this synthetic single-centre retrospective study, a logistic regression model predicts
30-day readmission after a surgical procedure. Methods (Statistical analysis) lists 24 candidate
variables, 31 parameters once category levels are counted, and describes backward stepwise selection at p < 0.10, which kept
seven. The cohort has 410 patients and, in Table [X], 58 readmissions. Results report an AUC of
0.86 with a calibration plot in Figure [Y]; both are computed on the 410 patients used to build
the model. No internal validation, shrinkage, or sample-size calculation is described. The
Conclusion says the model is "ready for clinical implementation".

## Weak phrasing (avoid)

> The sample size is too small. Please collect more data.

(The comment gives no threshold or reasoning, and asks for something the authors may not be able
to do.)

## Strong phrasing (model this)

> The model in Table [X] was selected from 24 candidate variables using 58 outcome events.
> Counting every candidate parameter, including each category level and the variables removed
> during selection, that is 31 parameters, or fewer than two events per candidate parameter. With this ratio and stepwise selection, the model is likely to be overfitted, and
> the AUC of 0.86 and the calibration in Figure [Y], both computed on the development data, are
> likely to be optimistic.
>
> I'd suggest reporting the number of candidate parameters and events, and a sample-size
> justification for model development based on the number of candidate parameters, the outcome
> proportion and the expected model performance, rather than a fixed events-per-variable rule.
>
> It would help to add internal validation by bootstrapping that repeats every modelling step,
> including variable selection, in each resample, and to report the optimism-corrected AUC and
> calibration slope. If the slope is well below 1, a penalised or shrunken model would be more
> honest than the stepwise one. Reducing the candidate set in advance using clinical knowledge or
> earlier studies would also help.
>
> Given the sample, I'd suggest describing the model as a development study that needs external
> validation, and removing "ready for clinical implementation" from the Conclusion.

## Severity calibration

This is **Major #1** when the paper's performance claim is the apparent performance of a model
built on too few events, because the reported numbers are likely to overstate what a new patient
would see. It is **Minor** when the authors already report optimism-corrected performance and a
calibration slope from proper internal validation and the ask is to state the sample-size
reasoning and event counts.

## What this is not

`calibration_missing.md` concerns a model reported with discrimination only; here calibration is
shown but on the development data. `optimistic_validation_reporting.md` concerns how
cross-validation results are summarised and thresholds chosen; here there is no validation at
all. Events per variable is a rough screen, not a pass mark: a model can be underpowered above
ten events per variable, and penalisation reduces overfitting without making a small sample
sufficient.

## Related checks

CP3 (Events per variable per nested model) in `domain-probes/clinical_prediction_model.md`, and
the test-set event count in `domain-probes/model_development.md`. `/calc-sample-size` test 12
(prediction-model development) for the sample-size calculation. `/check-reporting` `TRIPOD_AI.md` items 10 (sample size),
12c (model-building steps and internal validation), 21 (participants and outcome events in each
analysis) and 26 (limitations, including sample size and overfitting).
