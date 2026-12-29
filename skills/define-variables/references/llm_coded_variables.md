# Variables Coded by a Language Model

Read this when a study variable (an exposure, outcome, covariate or eligibility flag) comes from a large language
model (LLM) that read reports, notes or images: for example, "pulmonary nodule present" taken from CT report text.

The LLM is a measuring instrument here. Its errors become errors in the variable, and the regression that follows does
not show them. A reader needs to know what was run, and how often it was wrong in this study's own records.

If the study asks **how accurate the LLM is**, that is an evaluation study: use `/mllm-eval`. If AI only helped write
code or prose, no variable was coded by it: follow the journal's AI policy.

---

## 1. Before coding all records

- **Permission.** Do not send identifiable reports or images to an outside service unless the ethics approval and the
  data agreement allow it. Otherwise use a model that runs inside the institution. `/deidentify` can help, but
  de-identified data may still be covered by the agreement.
- **Definition first.** Write the rule the model must apply as you would for a human abstractor: what counts as yes,
  as no, and as "not stated". Keep "not stated" as its own value; silence in a report is not a "no" unless the
  definition says so.
- **Separate records for the prompt.** Develop the prompt on records that are not in the check sample (section 3). Any
  change to the prompt, the model or the post-processing after the check needs a new check sample.

## 2. What to record

Record this at the time of the run. Much of it cannot be recovered later: a hosted model can change or be withdrawn
under the same name.

| Item | What to write |
|---|---|
| Model | Exact model ID or snapshot, provider, and how it was accessed (API, chat interface, local copy) |
| Dates | First and last date of the run |
| Input | Which text or images were given, and which sections were removed |
| Prompt | The full text, including system prompt and examples, in a file |
| Settings | Temperature and other settings, or "not adjustable"; runs per record, and how repeats were combined |
| Raw output | Where the unedited responses are kept, linked to the record ID |
| Post-processing | How a response became a value; what happened to refusals, empty and unreadable responses |
| Counts | Records sent, coded, "not stated", failed, and changed by hand |
| Check | Section 3: sample, readers, result |

Use one model version for all records. If it changed midway, recode everything with one version, or report the two
parts separately with a check of each. Raw responses can repeat patient details, so store them like the source records.

## 3. Check a sample against people

- **Who.** At least one qualified reader applies the same written definition to the source record without seeing the
  model's answer. For a variable in the primary analysis, plan two independent readers, with a rule for disagreements,
  and report their agreement. If one reader checked, say so.
- **Which records.** Draw them at random from the records in the analysis. If the finding is rare, a simple random
  sample holds too few positives, so sample more of the model-positive records; then weight by the sampling fractions
  before calculating sensitivity, specificity or prevalence. Checking only the model-positive records cannot show what
  it missed.
- **How many.** Choose the number from the interval you can accept for sensitivity and for specificity
  (`/calc-sample-size`), not from a fixed percentage of records.
- **What to report.** The 2 x 2 table (or full cross-table) against the readers, with sensitivity, specificity and
  their 95% CIs. Overall agreement alone can look high when the finding is rare and most cases were missed.
- **Where it errs.** Compare the errors between the groups the study compares, and across sites, report styles and
  periods. Errors that differ between groups can push the association in either direction. Errors that are the same in
  both groups often pull it toward no difference, but not always.
- **What the check covers.** The readers used the same record as the model. The check shows whether the record was coded
  correctly, not whether the record is true or complete (Failure Mode 7 in `SKILL.md`).

If the check is not good enough for the variable's role, revise the prompt and check a new sample, have people code the
variable, or drop it. Correcting only the errors found in the sample leaves the same errors in every unchecked record.

## 4. Carry it into the analysis and the paper

- Give `/analyze-stats` the sensitivity and specificity with their intervals. When the variable is in the primary
  analysis, plan a sensitivity analysis that asks how far this much error could move the result.
- In Methods, state the model and version, the dates, the definition, the check sample and its result. Put the full
  prompt in the supplement. In Limitations, state the direction of the error if the check shows it.
- A checklist for LLM accuracy studies such as MI-CLEAR-LLM is not required when the LLM is only a tool in the
  pipeline, but its items on model, prompt and settings are a useful guide to what to disclose.
