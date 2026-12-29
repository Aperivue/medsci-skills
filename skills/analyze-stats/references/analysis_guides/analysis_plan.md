# Analysis Plan Guide: From the Question to the Primary Analysis

Read this in Phase 2, before choosing a test. The other guides say how to run a method correctly. This one says
which number the study needs, and which further analyses earn their place.

The data table does not determine the analysis. The question does. "Two groups, continuous outcome, so a t-test"
produces a correct answer to a question that nobody may have asked.

---

## 1. Write the target number first

Fill this in before looking at outcomes by group. Use the protocol, the registered plan, the
project's `ANALYSIS_PLAN.md` or `references/prior_work_brief.md` if there is one, in that order; otherwise ask the user.

| Part | Question to answer | Synthetic example |
|---|---|---|
| **Population** | To whom does the number apply? | Adults with a 6-8 mm incidental nodule |
| **Comparison** | Against what? Prefer what is done now | AI-selected vs guideline-selected follow-up |
| **Outcome and time** | What is measured, and when? | Cancer confirmed within 2 years |
| **Summary measure** | In what unit does the reader decide? | Cancers found per 100 cancers, at the same number of CT examinations |
| **What happens to deviations** | Deaths, crossover, missing or unreadable tests: how do they count? | Unreadable scans count as not selected, so their cancers count as missed |

A measure must not reward the worse option. "Cancers per 100 examinations" alone favours a tool that picks a few obvious
cases and misses the rest: fix one side (same number of examinations, same sensitivity) or report both. When both are
reported, say what the second one is: a **companion**, always given with its interval beside the primary but with no claim
of its own, or a **co-primary** (section 2). A companion still limits the primary claim: if its interval includes a loss
that could matter, the claim sentence says so. A claim that one option is better overall needs co-primaries that must both
succeed, or one side fixed.

Then write one sentence: "The primary analysis estimates [measure] of [outcome] at [time], comparing [A] with [B] in
[population]."

- The last row is where analyses most often drift from the question. In a trial, "all randomised, whatever they took"
  and "those who kept to treatment" are different questions. In a diagnostic study, dropping unreadable tests answers
  "how accurate is it when it works".
- Choose the summary measure for the decision, and keep the conventional one beside it: risk difference beside odds
  ratio, sensitivity at a fixed false-positive rate beside AUC, difference against the minimal important difference
  beside the P value. An absolute risk or a rate per 1,000 needs a sample that represents the target population; in a
  case-control or enriched sample, calculate it for a stated prevalence and label it as modelled.
- State, before the analysis, how large a result would change the decision: the margin, the minimal important
  difference, or the threshold range. Say where the number comes from. If the user has no value, say that the result
  will be reported with its interval and without a claim about importance; do not invent one.

---

## 2. Choose the simplest method that answers it

Start with the plainest analysis that estimates the target number, and move to a more complex one only for a named
reason.

| Reason that justifies complexity | Usual step up |
|---|---|
| Several observations per patient (lesions, visits), many patients | Mixed model, GEE, or cluster-robust intervals |
| Readers who all read the same cases | Multi-reader multi-case analysis, with reader and case variance (`diagnostic_accuracy.md`). A model that clusters on the patient alone, GEE included, leaves out the variation between readers |
| Fewer than about 30-40 clusters (`repeated_measures.md`), as with most multi-site studies | GEE and robust intervals are too narrow: small-sample correction, site as a fixed term, or a biostatistician |
| Confounding in an observational comparison | Adjustment or weighting from a stated set of confounders |
| Censoring, or a competing event | Survival methods; cumulative incidence |
| Missing data that could bias the result | As `missing_data.md` directs, often multiple imputation, with its assumption stated |
| A relation that is not linear | Splines, with the shape shown |
| Exposure or confounders that change over time | Time-varying methods, with a biostatistician |

- Name the reason in the plan: "mixed model because patients have up to four lesions". "More robust" and "state of the
  art" are not reasons.
- Simple does not mean unadjusted or naive. Ignoring pairing, clustering or a competing event gives a wrong interval
  or a wrong estimate, however simple it looks.
- Show the plain summary (counts, medians, crude difference) beside the modelled result, so that a reader can see what
  the model did. If the two disagree, explain why before going on.
- One primary analysis. If two methods estimate the **same** target number and are equally defensible, choose one now, for
  a stated reason, and make the other a sensitivity analysis. If they estimate different numbers (matching on the
  treated against weighting to the whole population; subdistribution against cause-specific hazard), they answer
  different questions: choose by the question, and do not read a difference between them as a failure.
- A design may need co-primary analyses (sensitivity and specificity against their own targets; all randomised and
  per protocol in a non-inferiority trial). State in the plan whether all or any must succeed. If **all** must, test each
  at the full alpha and size the study for the joint power. If **any** is enough, control the error rate across them
  (Holm, Bonferroni or a fixed order).
- Take cutoffs from outside the study data (published, or fixed in the plan). A cutoff chosen on the same outcomes makes
  the comparison optimistic, and choosing it to reach a target does not hold that target in the next sample.

---

## 3. Give each sensitivity analysis one doubt

List the reasons a careful reader would doubt the primary result, then choose one analysis for each. An analysis that
answers no doubt is left out; a doubt no analysis can answer goes to the Limitations.

| Doubt | Analysis that addresses it | What would change the conclusion |
|---|---|---|
| Early disease changed the exposure | Exclude events in the first years, or lag the exposure | The association disappears |
| Patients with missing outcomes differ | An assumption worse than missing at random (delta adjustment) | The interval crosses the margin at a plausible delta |
| The outcome definition is too loose | Repeat with the strict definition | The direction or the size changes materially |
| One site drives the result | Leave one site out in turn | The result depends on one site |
| An unmeasured confounder explains it | E-value, negative-control outcome | A confounder of plausible strength is enough |

- Fill the third column **before** running it. Otherwise every result will look reassuring.
- A sensitivity analysis aims at the same target number under another assumption. A stricter definition, an excluded early
  period or a left-out site belongs here when it serves that aim. An analysis that changes the target number itself is
  secondary, or exploratory if it was not planned.
- One result rarely names its cause. An association that disappears after an exclusion may have lost its events, not its
  bias: say what else would produce the same change.
- Agreement does not remove a bias that all the analyses share. Five models that omit smoking agree about nothing
  concerning smoking.
- A less precise analysis can cross the null without contradicting the primary one. Compare estimates and intervals, not
  whether P is below .05.
- Two to five well-chosen analyses usually cover the real doubts. Report all that were planned, including those that
  disagree; those go in the main text.
- If three or more choices were close to arbitrary and the doubt is about their combinations, `multiverse.md` says when
  running all of them is worth it. It comes on top of the primary analysis and never replaces it.

**Subgroups.** Plan one only where there is a reason to expect a different effect, or where a decision differs by
subgroup. State the expected direction, test the interaction, and report every subgroup examined. A subgroup found
after the results are seen is exploratory and is labelled so.

---

## 4. The plan to show the user

```text
Question: ...
Primary analysis estimates: [the sentence from section 1]
Size that would change the decision: ... (source: ...) or "none stated"
Method: ... because ...
Second measure: [name], companion / co-primary (all must succeed, or any one) / none
Shown beside it: [plain summary]
Doubts and their analyses: 1. ... 2. ...
Doubts no analysis can answer: ...
Subgroups: [reason, expected direction] or none
Status: pre-specified in [document, date] / decided now, before results / decided after results were seen / timing unknown / reanalysis of published data (say what had been read)
Looked at before the plan was fixed: [for example the separation check, and any choice it changed] or nothing
```

- The Status line is a fact, not a formality. Ask the user which one is true, and never write `pre-specified` without a
  dated document.
- **Reanalysis of data whose results are already published.** The person planning may know the answer. Ask what has been
  read, and write it in the Status line: "decided before this analysis was run; the source results were public, and [the
  Methods only / the Abstract or Results too] had been read". The abstract counts, because it holds the main result. Say in the paper that the source results were public, and call the plan
  pre-specified only if a dated document fixed it before anyone planning had read them. If they had been read, treat the
  plan like `decided after results were seen`.
- `Timing unknown` is treated like `decided after results were seen`.
- After results have been seen, a change of primary analysis is reported with the original beside it. If `/write-paper`
  is next, its `section_guides/argument.md` section 5 says where.
- Save the approved plan, dated, with its Status line, in the project's `ANALYSIS_PLAN.md`. If that file is a blank
  scaffold, fill it in; if it holds a plan, add a dated amendment; if there is none, create it in the project or analysis
  folder. Never save it inside a `run_analysis.py` output directory: the run refuses an existing directory, and the
  audit reports an extra file as drift.
- The date on the file does not make a plan pre-specified. Only a Status fixed before the results does.

---

## 5. Keep a record of the analyses that were run

The plan says what was intended and the output files show what was kept. Neither shows what was tried and set aside. A
reviewer may ask "what else did you try?", and the answer cannot be rebuilt from memory.

Start `ANALYSIS_LOG.md` beside `ANALYSIS_PLAN.md` when the first analysis that uses the outcome is run. Add one row for
each analysis as it is run, whether or not its result was kept:

```markdown
| Date | Script (version) | Outcome | Analysis: model, covariates, cutoff | Sample (n, events) | Planned? | Status | Why |
|---|---|---|---|---|---|---|---|
| 2026-03-02 | cox.R (a1b2c3d) | Death, 2 y | Cox, age + sex + stage | All eligible (412, 96) | primary | kept | as planned |
| 2026-03-02 | cox.R (a1b2c3d) | Death, 2 y | Same, plus smoking | Smoking known (371, 88) | no | set aside | smoking missing in 10% |
| 2026-03-03 | cox.R (d4e5f6a) | Death, 2 y | Cox, stage as a trend | All eligible (412, 96) | no | failed | did not converge |
```

- **What gets a row**: any run that changed the outcome, the sample, the exposure or its cutoff, the covariates, the
  model or the handling of missing data, and that produced or tried to produce a result. Rerunning the same analysis
  after fixing a typing or path error does not. Fixing an error that changed the numbers does.
- **Many runs of one kind** (bootstrap resamples, tuning, a planned grid of specifications) take one row that gives the
  number of runs and where their results are.
- `Planned?` is `primary`, `secondary`, `sensitivity`, `subgroup` or `no`, checked against the saved plan. An analysis
  counts as planned only if the plan or amendment that contains it was fixed before results were seen (section 4).
  Otherwise add that to the entry, for example `primary (plan after results)` or `primary (timing unknown)`.
- `Status` is `kept`, `set aside`, `failed`, or `undecided` when the choice has not been made yet. `Why` is the real
  reason. "Not significant" is an honest entry and tells the reader that the choice followed the result.
- Do not edit or delete earlier rows. To correct a mistake or change a status, add a new dated row that names the earlier
  one and gives the reason. The latest row counts.
- **If the log starts late**, say so on its first line with the date, and list earlier analyses only as far as saved
  scripts or output show them. Do not fill it in from memory.
- Leave patient identifiers and small counts out if the log will leave the project.

Before writing the Results, read the log against the plan:

- Every planned analysis is reported, or its absence is explained.
- No row is still `undecided`.
- A result kept from a row marked `no` is called exploratory or post hoc in the paper. For a row marked `plan after
  results` or `timing unknown`, the paper says so and does not call the analysis pre-specified.
- If several unplanned versions of one analysis were run before one was kept, say how many and why that one was chosen, and
  give the others in the supplement when they change the size or direction of the result.
- A planned analysis is not moved to the supplement because it disagrees: it stays in the main text (section 3). If the
  primary analysis was changed after results were seen, the original is reported beside it (section 4).

The log shows only what was entered. It does not prove that nothing else was run, so do not cite it as proof.
