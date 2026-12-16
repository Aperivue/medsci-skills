<!-- peer-review only. Not a domain probe: this is about the journal RECOMMENDATION,
     which /self-review does not produce. Do not vendor it into self-review. -->

# Recommendation Calibration for AI/Method and Review Papers

Before finalizing **Major Revision** (or a journal's reconsider tier) for an original AI, LLM,
or methodology paper **— or for a Review / narrative / primer article —** explicitly run this calibration
gate. It prevents a valid issue list from under-weighting contribution and priority.

1. **Design/validity flaw**: Is there a central design, leakage, reference-standard, baseline, or workflow
   mismatch that threatens the main claim?
2. **Speculative value**: Is the clinical or research-use pathway weak, with no clear decision-impact,
   workflow-change, downstream-validation, or actionability argument?
3. **Weak novelty**: Is the work hard to distinguish from close prior AI/LLM extraction or validation
   papers, or does it omit the baseline needed to show that the proposed adaptation adds value?

Judge 2 and 3 separately and record an answer for each; a strong answer to one does not cancel a weak
answer to the other. For each one that holds, ask two things:

- Does it leave the paper without enough reason to be published in this journal, judged against the
  journal's stated criteria?
- Is it beyond what this revision can repair (the fixability levels below)?

If both answers are yes, move toward the journal's stronger option (for example, reject/resubmission where
that tier exists), even when the other condition does not hold, and say in the confidential comments that
the manuscript has a contribution problem in addition to any fixable technical issues. Weak value or weak
novelty on its own is not a Reject: if the rest of the contribution still meets the journal's criteria, or
the gap can be closed in this revision, Major Revision remains appropriate. When both conditions hold, do
not default to Major Revision simply because the review is constructive.

Condition 1 is decided on its own, whatever the answers to 2 and 3. A flaw this revision can repair stays in
the revision tier. One it cannot repair, and that undercuts the main claim, calls for the stronger option
unless a narrower contribution still meets the journal's criteria.

## The three questions take evidence, not opinions

Answering "no" to 2 or 3 is a claim about the literature and about the artifact. Answered from the
manuscript's own framing, it is the manuscript grading itself — and it fails in one direction only,
toward the revision tier.

**Condition 3 ("weak novelty") may not be answered *no* without naming what was checked.** At minimum:

- **Per component.** A study assembling two or more established parts — an off-the-shelf model, a
  standard pipeline, a published score — must be assessed component by component. *Composition of
  individually validated components is engineering, not a finding*, unless the composition itself
  yields something neither component gives. Where every component is separately established, the
  burden shifts: the manuscript must show what the combination produces that its parts do not.
- **Existing products.** Name the tools or commercial systems already delivering the claimed output,
  or state that a search for them found none. "I am not aware of one" is not that search.

**Condition 2 ("speculative value") may not be answered *no* by asserting the clinical need.** That the
problem matters is a fact about the world; condition 2 asks about *this artifact's* pathway to a
decision, a workflow change, or a downstream validation. A strong need with no pathway is exactly the
case the condition exists to catch.

**Wiring: a task-formulation mismatch feeds condition 3.** If the task-formulation audit found that the
*claimed* task and the *measured* task differ, then the contribution as claimed has not been
demonstrated — so **condition 3 defaults to YES (weak novelty) unless separately evidenced against the
prior art.** Without this, an audit finding and a "the contribution is real" answer sit in the same QC
log four lines apart and nothing notices.

**Why this is here.** This is a lived failure, not a hypothetical. A QC log recorded, four lines
apart, a task-formulation audit finding that the claimed task and the measured task differed — and,
below it, condition 3 answered *no* on the grounds that the contribution was real. Condition 3 had
been answered by citing the very claim the audit had just invalidated; condition 2 from the clinical
need rather than the artifact. Neither answer cited anything. The review was strong on execution,
and its recommendation was still more lenient than the findings in the same log supported, because
the gate that was supposed to price contribution accepted an unsourced answer.

*(Only the gate's failure is described here. See `docs/grounding_without_identifying.md` in the
repository.)*

**Fixable vs unfixable tier-domination**: separate defects that a revision can repair (extraction errors,
missing supplementary, a mislabeled table, an over-claiming sentence) from defects that cannot be repaired
within the current submission (poolability of incommensurable studies, a broken construct, an invalid
evaluation instrument). When both classes are present, the **unfixable** class governs the recommendation —
do not let a long list of fixable items reframe an unfixable core as "addressable in revision."
Grade fixability in three levels, and state the scope of any work you ask for. (1) **Fixable with the data
the authors already hold**: re-analysis, disclosure, rewording, an added table. (2) **Fixable with additional
work on the existing material**: added readers re-reading the same cases, reference-standard adjudication
from existing records; whether this fits a revision depends on its scope, access and the journal, so say
which and how much. (3) **Not fixable in this submission**: a repair that requires a new study or data collection that is
infeasible within this revision, such as a different design or a reference standard that cannot be
obtained for this cohort. Adding an accessible cohort or completing recruitment is judged by scope,
access and timing like level (2). Seeing how a defect could be fixed is not the same as the
authors being able to fix it in a revision; when feasibility is unknown, say "unclear" rather than default
to (1) or (2).

**Check the data a proposed re-analysis would run on.** When the recommendation is softened because an
analysis of data the authors already hold would repair a defect (level 1), first identify what that
analysis requires and check those prerequisites in the Methods and supplement (for example, whether
eligibility for the groups compared is conditioned on events after baseline, and whether the outcome's
operational definition matches the standard the manuscript names, when they bear on the estimand). If a
necessary prerequisite is undocumented, record that remedy's fixability as unclear and put the question
to the authors rather than counting it as level (1). The grading weighs only the defects the review has
already found, so a problem in data the review has not examined does not lower it.

**Salvage-reframe that shrinks the contribution is NOT a fixable major revision.** When your proposed fix
for a construct/validity flaw is to *narrow the claim* (a clinical claim reframed as a weaker technical
signal, a full study reframed as a proof-of-concept), check whether that narrower framing survives
the novelty/importance bar. If novelty/importance is ALREADY weak — your own scorecard, or a second
opinion, puts Originality or Reader-interest at or below mid — then the reframe can *reduce* the
contribution further and make the importance problem worse, not better. A contribution shrunk to survive a
validity flaw can be a **Reject-leaning** outcome (the contribution is the product, not
addressable-in-revision); whether it is depends on the reassessment below, not on the narrowing itself. Trigger the self-audit on the comments
you have written, not on the recommendation you lean towards (a trigger that requires a Reject-leaning
recommendation never fires on the lenient draft it exists to catch): fire it whenever a proposed
remedy materially narrows the claim the paper can support. Then write the narrowed claim out in full
and decide the recommendation again against the journal's stated criteria, whatever the draft says;
a narrower claim that still meets them is not by itself grounds for Reject.
If your scorecard ratings and the recommendation pull in different directions, explain why in the
confidential note, or change the one whose rationale does not hold.

**Review/narrative/primer escalation** *(the contribution IS the product)*: for a review article there is no
data to re-analyze; the distinct contribution — novelty, integrative synthesis, domain-specificity — is the
deliverable itself. Therefore **weak novelty / no distinct contribution / not domain-specific is
unfixable-in-current-form**: "add a distinct contribution" asks for a substantially different paper, so each
gap looking individually "addressable in revision" is a trap. When RV1 (novelty) is a Major in a saturated
space and no distinct contribution exists, escalate the recommendation one tier toward Reject (e.g.,
Reconsider → Reject) rather than defaulting to the revision tier.

**Confidential-note Reject-grade self-grep**: before committing the recommendation, re-read your own
Confidential Comments to the Editor. If they contain Reject-grade language — "hard to distinguish from work
it already cites," "cannot be resolved by minor editing," or **deferring the value/priority judgment to the
editorial board** ("whether the incremental value clears the bar is a scope judgment I leave to the
board") — that deferral is itself a Reject-grade tell, not a neutral hand-off. Re-examine plain Reject so the
confidential note and the recommendation are consistent.

## Revised manuscripts (any type)

Start from whether the earlier essential comments are resolved in the revised body, not from the
first-round default of Major Revision. If you have verified that they are, and no problem that affects the
main claim remains, new or missed earlier, Accept is the starting point, or Minor Revision where small corrections remain or the
journal's guidance asks for it. Do not hold the paper for points that could have been raised in an earlier
round and do not affect its conclusions. A serious flaw missed earlier is still raised, and the
recommendation reflects it; say that it was missed. If you cannot verify that a comment was resolved (a
missing file, for example), say so instead of counting it as resolved.
