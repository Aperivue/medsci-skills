# Challenge card — review-request-type gate (peer-review)

## Problem

Every detector in this repository audits the **manuscript**. None audits the
**review**. That is the gap this card closes.

Sort every reviewer request into two kinds:

- **Disclosure** — *"show what the study already knows and has not printed."*
  The analysis unit; the subset's characteristics; a CI already computed; the n
  per stratum; the reading order. It costs the authors nothing and **surfaces**
  errors.

- **Computation** — *"produce a number that does not yet exist."*
  Test this difference; bootstrap a CI; propagate these rates. It creates a
  **new, unreviewed error surface**, produced under revision deadline by authors
  who will not re-check it, and accepted next round by a reviewer who reads its
  *existence* as compliance.

This is not hypothetical. The new defects in a revision can be **manufactured by
the reviewer's own computation requests**, while a defect that has been on the
page since the first submission survives each round because nobody asked to see it.

## Why a script and not a sentence

The rule already exists. `/peer-review` Phase 3 states it in prose; Phase 6 lists
it as a checkbox. **Prose does not bind.** A draft dominated by computation
requests, including one that needs a second reader, **passes every neighbouring
gate**: word count, em-dash density, forbidden recommendation words, attitude
markers, hedging ratio.

Those gates held because they are scripts. This one failed because it was a
sentence. The difference was not importance — request-type is the most important
of them — it was **executability**.

## What the gate does

`check_review_request_types.py` reads the reviewer's draft, treats every bullet
and numbered item as an ask, and classifies it:

| verdict | fires when |
|---|---|
| `COMPUTATION_UNJUSTIFIED` | a computation request states no reason the manuscript's existing tables cannot answer it (Phase 3 requires that justification) |
| `COMPUTATION_HEAVY` | more than `--max-computation` (default 2) computation, new-data and reread requests |
| `NEW_DATA_REQUESTED` | the ask needs data that does not exist — a second reader, re-segmentation, a new cohort. Strictly worse: it cannot be satisfied in a revision at all |
| `REREAD_SCOPE` (MINOR) | the ask wants another reading of cases it says the authors already hold (*"Please re-read the same 120 cases"*), and nothing more. That is additional work on existing material, so one such ask does not block; it still counts toward `--max-computation`. State the readers, the cases and whether it fits the revision |
| `NESTED_P_REQUESTED` | the ask requests a P value between an analysed subset and the parent cohort containing it. Never *request* the table `check_nested_group_comparison.py` exists to flag |
| `ESTIMATOR_UNNAMED` | an effect size or interval is requested without naming the estimator; the authors adopt the loose phrase verbatim |

## Precision over recall, deliberately

The gate cannot know whether a number already exists in the manuscript, so it
gates on the **request's own verbs** and errs toward silence:

- **Negation is honoured.** *"I am not asking you to repeat the validation"* and
  *"a single reader **without** adjudication"* are not requests for new data.
  *"…**without** a significance test — the groups are nested"* is a reviewer doing
  the right thing, and is not flagged.
- **A negator about the reader is not a refusal.** *"have a reader who has **not** seen the
  AI output re-read the same cases"* and *"have a reader blinded to the AI output re-read
  the same cases"* get the same verdict. `REREAD_SCOPE` is given only when the
  whole ask has one of a few plain shapes, at most followed by *"and report agreement"*;
  any other wording keeps its earlier verdict. Known limit: outside those shapes the
  first wording is still read as declining and passes.
- **Description is not request.** *"bootstrap intervals are reported for the median
  only"* states a fact. Only an ask carrying a request cue (a leading imperative,
  or *please / should / consider / I would suggest*) is classified at all.
- **Feasibility is not justification.** *"this is a text filter on data you already
  hold"* says the work is cheap, not that the existing tables cannot answer the
  question. Phase 3 asks for the second, and so does the gate.

A detector that never falsely accuses a disclosure request is worth more than one
that catches every computation.

## The recommendation tier

`NEW_DATA_REQUESTED` says new data "cannot be satisfied within a revision". That
is the reason a reject-and-resubmit decision exists: the authors are invited back
with a new submission, and a reviewer recommending it should list the new data the
resubmission needs. Flagging those asks there is a false alarm, and a gate that
cries wolf on every resubmission-tier draft teaches reviewers to ignore it.

The gate does not work out the tier. Journals word their decision options in too
many ways for a script to read them safely, so the person or agent running the
check decides and says so: `--recommendation reject-and-resubmit`, passed only when
the journal's decision option being chosen invites a new submission (for any other
wording, or if unsure, omit the flag). The value is one of five fixed choices
(`reject-and-resubmit`, `reject`, `major-revision`, `minor-revision`, `accept`);
anything else is a usage error. The draft's own Recommendation line is not read.

`REREAD_SCOPE` is not used under `reject-and-resubmit`: output there is what it was before
that finding type existed.

Under `reject-and-resubmit`, exactly two finding types change, both to `INFO`
under `exempted`: `NEW_DATA_REQUESTED`, and `COMPUTATION_HEAVY`, whose budget
exists because of a revision deadline that a new submission does not have (the
request counts are still shown). `COMPUTATION_UNJUSTIFIED`, `NESTED_P_REQUESTED`
and `ESTIMATOR_UNNAMED` are raised exactly as without the flag (a nested P value
on the same line as an exempted new-data request stays MAJOR). The flag must be spelled in full
(`--rec` is refused, as it was an unknown option before). Every other choice, and
no flag, gives audit output (text, JSON, exit code) byte-identical to the gate
before the tier existed; `--help` text is not covered by that guarantee.

## Fixtures

Synthetic. No real review, no manuscript, no PII — only the *shape*.

- `fixture/undisciplined.md` — propagate, bootstrap, a second reader, a
  subset-vs-parent P value, and modelling, none of them justified.
- `fixture/disciplined.md` — the same review rewritten: disclosure asks, one
  computation carrying an explicit *"the present tables cannot answer this"*, and
  a subset table requested **without** a significance test.
- `fixture/resubmit_mixed.md` — two new-data asks (exempted under the tier), a
  nested P value (still MAJOR), and a header declaring "Reject & resubmit", which
  the gate must ignore.
- `fixture/canonical_header.md` — the header spells the tier exactly as the flag
  does ("reject-and-resubmit"); without the flag it must still be ignored.
- `fixture/new_data_only.md` — new-data asks, and the budget they exceed, are its
  only violations: `--strict` exits 1 without the tier and 0 with it.
- `fixture/same_line_nested.md` — one ask carries both a new-data request and a
  nested P value; under the tier the first becomes INFO and the second stays MAJOR.
- `fixture/reread_same_cases.md`, `reread_noun.md`, `reread_new_data.md`,
  `reread_declined.md` — a reading of the same cases in four wordings (MINOR); asks that
  need new cases, recruitment, a new visit, segmentation or a computation, or do not say
  which cases (MAJOR); and asks that decline the reading or ask what was done (clean).
- `expected/tier_blind/` — text, JSON and `--strict` exit codes of the gate as it
  was before the tier existed, one row per fixture; every run without the exempt
  tier must match them byte for byte, with empty stderr.

## Verify

```bash
./verify.sh
```

Exit 0 and `PASS` when the undisciplined draft is flagged (exit 1 under `--strict`)
and the disciplined draft is clean (exit 0).
