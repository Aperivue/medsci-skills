# Argument Guide: One Claim, Stated at the Strength of Its Evidence

Reference for write-paper Phases 0, 1 and 3-7. Load it when setting the claim sentence and before drafting
Methods (sections 3 and 5), Results, Discussion, Introduction or Abstract.

The other section guides say what each section must contain. This one says what the paper is arguing,
and how strongly it may say so. A paper can satisfy every checklist and still leave the reader
unable to repeat what it found.

---

## 1. The claim sentence

One sentence that a reader should be able to repeat after reading only the abstract. It names:

1. **Population or material**: who or what was studied.
2. **Comparison**: against what, preferably what is done now.
3. **Answer**: the primary result, with its number and unit.
4. **Boundary**: the condition the answer depends on, when a reader would otherwise assume too much.

Synthetic example:

> In adults with an incidental lung nodule, the model identified more cancers than the current guideline for the
> same number of follow-up CT examinations (172 vs 152 of 200; difference, 10 percentage points; 95% CI, 5 to 15).

**Setting it**

- Take it from the research question and the **pre-specified primary analysis**, never from the largest
  or most favourable number.
- A plan counts only if it was fixed before the results: read its Status line, not the date on the file. If it has no
  Status line, ask the user. For a reanalysis of
  published data, "before the results" means before anyone planning had read the source results; such a dated plan counts, and
  the paper still says the source results were public. If there is no protocol, registration or such a plan, ask the user which question the study was set up
  to answer and use the analysis that answers it. Never call that analysis pre-specified, in the claim or in the
  Methods, and say in the paper what is true: "no analysis plan was recorded", "the plan was made after the results
  were known", "the source results were already public when this reanalysis was planned, and we {had / had not}
  read them" (if they had been read, say also that the plan was made after the results were known), or "we could not
  document that the plan was fixed before the results". In autonomous mode, take the question the user gave
  as input and log the choice as unverified.
- Before the results exist, write it with the answer blank: "For the same number of follow-up CT
  examinations, the model identified [n] vs [n] of [N] cancers." Do not fill in the hoped-for direction.
- When the results exist, fill the blank with what was found. If the primary result is null, negative or
  imprecise, that is the claim.
- If the plan names a companion measure and its interval includes a loss that could matter, say so in the claim.
- If two sentences are needed, decide which question is primary.
- Use a comparison and a primary analysis only where the design has them. A prevalence study claims what was
  measured, a methods paper what the method makes possible and how that was shown, a case report or series what
  the cases show.

**Carrying it through.** The Title may describe rather than declare, but the Abstract conclusion, the
first Discussion paragraph and the final conclusion make the same claim: same population, same
comparison, same direction, same strength. Each Results subsection and Discussion paragraph should
support, bound or explain it. Material that does none of these, and that no reporting guideline or journal
requires, is a candidate for the supplement or for deletion.

---

## 2. Strength: neither above nor below the evidence

Overclaiming and underclaiming are both errors. An underclaimed result misinforms the reader
about what the study showed. Set the wording from the design, the estimate and its confidence interval, not
from the P value. **Work down the table and stop at the first row that applies**; the later rows never remove a
caveat that an earlier one requires.

| What the sentence says | Wording |
|---|---|
| Something not measured: patient outcome, adoption, cost, another setting | Do not claim it. Say once that it was not measured, where it limits use of the result |
| An explanation or mechanism the study did not test | One hedge, marked as explanation: "This may reflect..." |
| An exploratory or post hoc finding | Label it once ("In an exploratory analysis, ...") and give the estimate with its CI, then continue down the table for the verb |
| A result whose CI still admits a different answer, associations included | Give the estimate and say what remains open: "The difference was 1.2 points (95% CI, -0.8 to 3.2); the 95% CI cannot exclude a loss of up to 0.8 points." |
| An association whose CI excludes no association, from a design that does not support a causal reading | "was associated with". That verb is already the limit; do not add "may" to it |
| A result measured directly, whose CI settles the question asked | Plain past tense, no modal verb: "The model identified more cancers." |

- **A plain statement still names what was measured.** "The model identified more cancers in this test set"
  is plain. "The model improves cancer care" is a different claim that needs different evidence.
- **When the CI settles the question.** Every value in it must give the same answer, judged against the
  pre-specified margin or the minimal important difference where one exists. Excluding zero settles only the
  direction: a difference of 1 point (95% CI, 0.1 to 2) with an important difference of 5 is a small effect, and the
  sentence should say so.
- **Bias is not in the CI.** A narrow interval from a design with a serious uncorrected bias does not settle
  the question. Say what the bias could do to the estimate.
- **In a systematic review, the certainty of the evidence sets the wording as well as the CI**: "probably" for
  moderate certainty, "may" for low, and for very low say that the evidence is very uncertain.
- **A decision sentence is a claim too.** Say what the result means for the decision only as far as the result
  settles it. An inconclusive primary result does not tell clinicians what to do or stop doing: say what it leaves
  open. Do not advise an action the study did not test, such as monitoring or a change of practice.
- **Non-inferiority on one outcome is a claim about that outcome.** Name it and the margin; it does not show
  that one option can replace the other.
- **A retrospective comparison of detection or selection strategies shows which cases each strategy picked**, not what would have happened had
  one been used, unless the study emulated that trial. Report the difference; leave out "would have detected".
- **An explanation stays an explanation.** "Was not explained by..." and "therefore reflects..." need an analysis
  that tested them. "At most" and "no more than" read as non-inferiority; give the interval instead.
- **One uncertainty, one hedge**, on the finding it affects. Uncertainty about a subgroup does not weaken the
  primary result, and a general caveat ("should be interpreted with caution") tells the reader nothing. Say what
  could be wrong and in which direction.
- These rules never license a stronger verb than the design supports. Causal wording from a design that does not
  support it, equivalence without a pre-specified margin, and clinical benefit from accuracy data stay out (see `discussion.md`, Common
  Mistakes 4 and 9). A randomised comparison does support it: "reduced", not "was associated with".

---

## 3. Results in the order of the answer

After the study population, order Results by the question: the primary answer first, then what
explains or bounds it, then secondary and exploratory findings. When a study asks what a change does (a new
criterion, a replaced reader), show what changed before the performance summary if the reader needs it to
interpret the numbers. Keep the same order in the Methods, so that each result has a method the reader
has already met.

Report the primary result in the unit in which the decision is made, beside the conventional metric: events
per 1,000 people, absolute difference, observed risk in each risk group, or the difference set against a
known minimal important difference. Rates per 1,000 and absolute risks need a sample that represents the target
population. In a case-control or enriched sample they follow the sampling ratio: keep to sensitivity and
specificity, or calculate the rate for a stated prevalence and label it as modelled.

---

## 4. Main text or supplement

- **Main text**: what the reader needs to believe and use the claim. That means the primary analysis, the
  main secondary results, harms, any result that changes how the claim is read, and whatever the journal or
  reporting guideline requires there.
- **Supplement**: evidence that the answer holds, such as sensitivity analyses that agree with the primary
  result, full model specifications, additional subgroups and search strings. Give each group one sentence in
  the main text with its result and a pointer.
- **A sensitivity analysis that disagrees with the primary result belongs in the main text**, with its number. It disagrees if the
  direction changes, the CI supports a different conclusion, or the size changes enough to matter to the decision.
- **In a meta-analysis**, leave-one-out and low-risk-of-bias analyses stay in the main text even when they agree.

---

## 5. Changes from the plan

State a change where the reader meets the affected analysis: what was planned, what was done instead, why, and
whether the change was made before the results were known. If that timing is unknown, ask the user; do not
supply it. List pre-specified outcomes that are not reported here. One plain sentence for each is usually
enough for a minor change.

A changed primary outcome or primary analysis needs more, and the timing decides what:

- **Changed by a dated amendment before the results were known**: the amended primary is the primary, and the claim
  sentence uses it. State the change, its date and its reason.
- **Changed after the results were known, or timing not shown**: report the planned and the revised result with
  equal prominence, disclose the change in the Abstract and the Limitations, and do not let the claim sentence rest
  on the revised result alone. If the planned analysis could not be run, say so there.

Step 7.3b can stop the paper even when the change is disclosed honestly. The user then confirms the change against
the registration or protocol; do not reword the disclosure to get past it.

Do not defend a change at length, and do not leave it for a reviewer to discover.

---

## 6. What this study adds

Before writing the Introduction, answer three questions in one or two sentences each:

1. **Evidence before this study**: what was known, and how it was looked for (use the `/search-lit` record).
2. **Added value**: what is known now that was not known before.
3. **Implications together**: what the whole body of evidence, this study included, supports doing or asking next.

The first gives the Introduction its gap, the second should match the claim sentence, and the third gives the
Discussion its implication. Use them directly where the journal prints such a panel (for example
"Research in context" or "What this study adds").

---

## Self-check

- [ ] The claim sentence contains the result of the primary analysis, and calls it pre-specified only if a
      protocol, registration or plan fixed before the results shows that.
- [ ] Abstract conclusion, first Discussion paragraph and final conclusion agree in population, comparison,
      direction and strength.
- [ ] No sentence is stronger than its evidence.
- [ ] No sentence is weaker than its evidence: no hedge on a directly measured result, no stacked hedges, no
      general caveat in place of a specific one.
- [ ] Every sensitivity analysis that disagrees with the primary result is in the main text.
- [ ] Every change from the plan is stated where it matters; a changed primary is also in the Abstract and
      Limitations, with both results.
