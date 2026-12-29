# From Prior Work to a Follow-up Question

Reference for `/search-lit` Mode: Build on Prior Work. Use it when the topic is set and the question is not. It
turns a search into a short brief that says what the key studies established, what they left open and why, and
which follow-up question is worth asking. `/design-study` and `/write-paper` read the brief.

**Use all of it only before the analysis.** Once results have been seen, use sections 1-2 to describe prior work, keep
the original question, and list any new one as exploratory or for a later study. A question chosen after the results
must not be presented as the one the study set out to answer.

A gap is not a reason to do a study. "Nobody has done this in our hospital" is a gap; "the guideline recommends
this score and nobody has measured whether it predicts the outcome" is a question whose answer someone needs.

---

## 1. Choose the key studies (3-7)

Choose by the job a study does in the argument, not by citation count, journal or recency. Look for one or two of
each kind; a kind that does not exist is itself a finding.

| Kind | How to find it |
|---|---|
| **Basis of current practice**: the study or guideline that current care rests on | Guideline reference lists; the trial that reviews cite first |
| **Closest study**: the nearest in population, comparison and outcome | The search, then `similar` and `forward` in Phase 2.5 |
| **Conflict**: good studies that disagree | Reviews that report heterogeneity; studies citing both |
| **Best current synthesis**: the latest systematic review | PubMed `systematic[sb]`; check its search date |
| **Method the field relies on**: the score, model or reference standard in use | Methods sections of the closest studies |

- Say in one line why each study was chosen and what it is evidence for.
- Include the strongest study that weakens the case for doing the project. If the search found none, say so.
- Look for a paper that has already answered the question: search PubMed by date with the question's own terms, and use
  Phase 2.5 `forward` from the closest studies. For a landmark study with thousands of citations the forward list will
  end `TRUNCATED`; use it as a partial aid, write "forward search incomplete" in the brief, and rely on the dated
  search.
- Check each key study for retraction, correction or an expression of concern: on its PubMed record (`"Retracted
  Publication"[pt]` and the linked notices) and on the journal page. `/verify-refs` confirms that a reference exists;
  it does not check this. If you could not check, say so.
- The default ten-year limit does not apply to the basis of current practice or to the method in use.

---

## 2. Read them, then write what is established and what is open

Read the full text, including the Discussion and the supplement. An abstract cannot show that something was not
done. If only the abstract was available, mark every "open" entry that rests on it `[UNVERIFIED - abstract only]`.

| Study (DOI/PMID) | Read | Data source, sites, enrolment dates (overlap group) | Established (result, population) | Left open | Why it is still open |
|---|---|---|---|---|---|
| | full text / abstract | | with its number and CI | | |

"Why it is still open" decides what the next study has to do differently:

| Why it is open | Synthetic example | What the follow-up needs |
|---|---|---|
| **The design could not answer it** | Short follow-up, so early disease may have changed the exposure | A design that removes that explanation: longer follow-up, a lag, a randomised comparison |
| **The comparison was the wrong one** | A tool compared with no tool, when the choice is between two tools | The comparator the decision uses, head to head |
| **In use, but not evaluated** | A guideline recommends a score based on expert opinion | A test of that score where it is used, on the outcome it claims to predict |
| **Shown only in selected data** | Accuracy in an enriched, single-site set | Consecutive patients, the real workflow, other sites |
| **Studies disagree** | Two cohorts, opposite conclusions | A design that separates the possible reasons, such as exposure type or dose |
| **Practice has moved** | Evidence predates the current treatment | The same question, asked of current practice |
| **Too imprecise** | The interval includes both benefit and harm | Enough events, or a pooled analysis |
| **Nobody needed it** | No decision depends on it | Usually no study |

"Different population" is a reason only if there is cause to expect a different answer there, or a decision that
waits for local evidence. State that cause.

**Count sources of evidence, not papers.** Several papers can describe the same patients: one public dataset
(such as MIMIC-CXR), one cycle of a national survey, or one registry or hospital over overlapping years. Papers in
agreement that share their patients are not separate confirmations.

- For each key study, note the data source, sites and enrolment period from the Methods. Put studies that share patients
  in one group. The same dataset, registry or site over overlapping dates is likely overlap; the same authors alone is only
  a reason to look. If the papers do not settle it, write "overlap unclear".
- Different cycles of a repeated cross-sectional survey (NHANES, KNHANES) have different participants. Count them
  separately, and note that they share a design and measurements.
- A systematic review and the studies it pools are not separate sources.
- In the brief, give both numbers: "five papers, from two independent sources". When overlap is unclear, give the range.
- Different analyses of one dataset can still answer different questions. Keep them, but do not count them as
  replication. A model trained and tested on the same public dataset in several papers has not been externally validated
  by any of them.
- Papers that agree may also share a method or a reference standard with the same bias. If so, say that too.
- For the finding your question rests on most, search once for null or opposite results and failed replications, and
  record the query. If none was found, write that with the query and the date; it does not mean that none exists.

**Say only what the search showed.** Record the databases, the date and the query. Write "we found no study that
..., searching [databases] to [date]", not "no study has". The Phase 6 check on the closest studies' Discussions
applies before any such statement.

---

## 3. Write two or three follow-up questions

Each one keeps something from the prior work and changes something, on purpose.

- **Keep** what makes the new result comparable: the outcome definition, the time point, the reference standard, or
  the analysis of the key study. Where possible, plan to repeat its result as the first pre-specified analysis and
  then extend it. Do not run it before the question and the plan are fixed.
- **Change** the one or two things that kept the question open. Changing everything at once gives a result nobody
  can set beside the old one.
- Name the change in one line: "Same outcome and method as [study]; adds [change], because [why it was open]."

Compare them on the answer, not on novelty:

| | Question A | Question B |
|---|---|---|
| Who decides what with the answer | | |
| If the answer is yes, what changes | | |
| If the answer is no, what changes | | |
| What it keeps from prior work, and what it changes | | |
| Can the available data and design answer it (sample, events, follow-up, bias) | yes / no / unknown | |
| Already answered or under way (papers, registries) | | |

- Prefer the question that is **useful whichever way it comes out**. If only one direction is worth publishing, the
  question is not ready.
- Say before the analysis how large a result would have to be to change the decision. "High" or "useful" is not a
  threshold, and a non-significant result is not by itself a "no".
- For "already answered or under way", run the Crowding Check on each question and search the registries
  (ClinicalTrials.gov, WHO ICTRP; PROSPERO for reviews). If a registry could not be searched, write "not checked".
- A question the data cannot answer is dropped or changed, however important it is. "Unknown" goes to
  `/design-study` and `/calc-sample-size` before anyone commits.
- A confirmation, a head-to-head comparison or a well-made negative study can rank above a new idea.
- Do not turn an open point into a promise. The study may close it, narrow it or leave it open.

**Gate:** show the user the key studies, the established/open table and the questions with a recommendation and its
reason. The user chooses. Do not go on to design with a question the user has not chosen. In autonomous mode, take the
recommended question and mark it `chosen by default, not by the user`.

---

## 4. The brief

Save as `references/prior_work_brief.md`:

```markdown
# Prior work brief: [topic]
Search: [databases], [date], [query or path to search_results.tsv]
Chosen question: [one sentence] (chosen by the user / by default, not by the user)
## Key studies
[table from section 2, with the reason each was chosen]
## What is established
[2-4 sentences, each with its citation; for a finding with several papers, how many independent data sources; null or
opposite results, or the query that found none]
## What is open, and why
[1-3 sentences; unverified points marked]
## What this study keeps and changes
[one or two lines]
## Who uses the answer
[decision; what changes if yes; what changes if no]
## Size of result that would change the decision
[value and its source, or "none stated"]
## Already answered or under way
[papers; registries searched, with date, or "not checked"]
## Questions considered and not chosen
[one line each, with the reason]
```

Where it goes next:

- `/design-study` starts from the chosen question and checks that the design removes the reason it was open.
- If `/design-study` or the protocol changes the population, comparator or outcome before results are seen,
  update the brief. Afterwards leave its question unchanged and add a dated note marked `post hoc`. **The protocol or
  analysis plan always takes precedence over the brief.**
- `/write-paper` uses it for the parts of the claim sentence that the plan does not state, the Introduction's gap from "What is
  open", and the Discussion's anchor papers from "Key studies".
- Before submission, search again from the recorded date. If a new study has answered the question, add it to
  the brief's key studies and revise the Introduction and the Discussion; the study's question stays as it was.
