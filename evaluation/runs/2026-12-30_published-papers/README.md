# Manuscript checks on published articles, December 2026

Two questions about the detectors that read a manuscript alone: how often is an alert right (runs A1 and A2), and
how many planted errors are caught (run B)?

**All labels come from language-model agents. No human adjudicated them.** The figures therefore do not close Arm B of
[`REFRESH_PROTOCOL.md`](../../REFRESH_PROTOCOL.md), which needs independent human adjudicators. They describe the
scripts alone, not a review in which a language model also reads the manuscript.

## Results

| Run | Commit | Articles | Result | 95% CI |
|---|---|---|---|---|
| A1, alerts judged correct | `705d979` (#840) | 120 | 79 of 185 (43%) | 35 to 50% |
| A2, alerts judged correct | `fdf8c3e` | 120 | 72 of 145 (50%) | 41 to 58% |
| B, planted errors caught, types the checks claim to cover | `bbca3d7` | 60 | 28 of 164 (17%) | 11 to 24% |

A1 and A2 used different articles, mostly different journals, and different versions, so the difference between them is not an improvement.
Two earlier runs in the same month, on 80 articles each, gave 26% and 33%; their articles were then used to change the checks.

Run B, the other groups, never pooled with the main figure:

| Group | Caught |
|---|---|
| Types for which a check covers only a narrow form | 0 of 28 |
| Types that no check claims to cover | 0 of 71 |
| Types added by the agent running the study, which had read the checks' descriptions | 14 of 37 |

After #853, which changed four checks, 40 of the same 164 were caught. The rules were written while looking at these
articles, so 40 is a development figure and not an independent estimate.

Per result name and per error type: [`alerts_by_result.csv`](alerts_by_result.csv),
[`planted_errors_by_type.csv`](planted_errors_by_type.csv). Many rows hold very few items.

## Method

- **Articles.** Open-access articles published in 2026, found by PubMed searches for six groups (meta-analysis, prediction model, randomised
  trial, diagnostic accuracy, imaging or clinical AI, observational), in random order with a fixed seed. Articles used
  earlier to develop the checks were left out. They are listed in [`articles.csv`](articles.csv). The text was rendered from the PMC XML.
- **A1 and A2.** Only alerts that make a detector exit 1 under `--strict` count, one per result name and article. Two agents judged each alert
  separately, without being told which version raised it. An alert counts as correct when both said so.
- **B.** An agent that did not look at the checks listed realistic errors. Agents planted up to five per article, one per
  copy (300 in all, plus 60 harmless edits). Other agents confirmed that each was an error. An error is caught when a new alert, absent on
  the untouched copy, points at it according to both of two judges.
- Protocols were fixed before the checks ran on the test articles; later amendments were recorded. Intervals are
  bootstrap percentile intervals over articles (10,000 draws).

## Limits

- Planters, verifiers and judges belong to one model family (Claude), and so does the agent that wrote the checks' code. Shared
  mistakes are possible.
- A planted error is not a natural one. 17% is not the sensitivity for errors in real manuscripts.
- Published, copy-edited articles are not drafts. The share of correct alerts in a draft was not measured.
- Some wrong alerts come from converting XML to text.
- Article-level alerts and judgments are not published here, because they make claims about other authors' work that no human has checked.
  The tables cannot be recomputed from this folder alone, and the two earlier runs and the re-test after #853 are given as totals only.
