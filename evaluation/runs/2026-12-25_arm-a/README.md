# Arm A run, 2026-12-25: triggering coverage of 93 detectors

**Every result name appeared on a test case in style and review and in data preparation. One name in
reporting compliance, one in confounding, scope and estimand, two in citation and reference and three in
numerical and cohort never appeared. For 90 of the 93 detectors the recordings or the tests also show a
run on a whole input that drew no result.** This is triggering coverage on controlled test cases, not
accuracy: it does not say how often an alert on a real manuscript is right, nor how many real errors are
missed.

Pinned at commit `ca29a33e7592f73ccceb9b9f715bbd4e299e73ef`. Rules:
[`REFRESH_PROTOCOL.md`](../../REFRESH_PROTOCOL.md), Arm A.

| Family | Detectors | Result names | Fired |
|---|---|---|---|
| Style and review | 28 | 115 | 115 |
| Data preparation | 17 | 100 | 100 |
| Reporting compliance | 17 | 85 | 84 |
| Citation and reference | 11 | 50 | 48 |
| Numerical and cohort | 13 | 44 | 41 |
| Confounding, scope, estimand | 7 | 29 | 28 |

## Not covered

Seven result names were not seen at the pinned commit:

| Detector | Result name | Now |
|---|---|---|
| `check_pool_consistency` | a per-list count that disagrees with its list | test added |
| `check_pool_consistency` | a UID repeated in one list | test added |
| `check_pool_consistency` | a UID in two lists | test added |
| `check_analysis_definitions` | `SECTIONS_NOT_FOUND` | test added |
| `check_summary_box` | `unknown_format` (only with a custom specs file) | test added |
| `verify_refs` | `duplicate_pmid` | function-level test added |
| `check_xref` | `NOT_CITED_NO_BODY` | cannot occur: every label comes from a citation, the body or the DOCX |

The pull request that added this record also added the six tests. They count in the next run, not in
this one.

## How it was measured

- The detector-related test commands of the CI workflow (`as_run/ci_test_commands.txt`, 174 commands) ran
  with a recorder that kept each detector's arguments, output and executed lines.
- A result name is a value that a detector gives to one finding. Overall statuses, severities, marks on
  items that are not flagged, and field or location labels are not counted; `excluded_names.csv` lists
  them for the 86 detectors whose names were extracted by script. Informational findings are counted, so 423 is not a count of distinct errors.
- A name counts as fired when it appears in the output (not as a zero count or a `false` field) and a
  line holding it was executed. For names built at run time or read from a table (16) the output alone
  decides. `REVIEW_MISLABEL` in `check_structural_zero` is printed as the mark `△ Review` and is
  counted from that mark in the recording. The column `how_counted` in `per_verdict.csv` says which rule applied.
- Seven detectors report without names, or with names that the script could not match. Their 32 kinds of
  result were counted by hand from the recordings.
- **Correction.** The first count, reported to the maintainer and never committed, was 423 of 426. A review found labels counted as results
  and results left out, so the names were checked against the source again. The recordings did not change.

## Limits

- **Appeared does not mean that a test checks it.** Eleven of the names that appeared are not named in any
  test, so renaming them would not fail CI: `THIN_PANEL`, `CITE_MISSING`, `AUTHOR_CONTRIB_FIGURE_REF`,
  `data_availability_hollow`, `below_article_type_target`, `REVIEW_MISLABEL`, `verify_marker`,
  `box_present`, `bullet_count`, `subblock_present` and `word_band`.
- Several patterns can sit behind one result name, and they are not counted separately. Some never
  matched in these runs, for example `dob` and `phone` in `check_contribution_safety` and
  `non_authoritative` in `check_checklist_dump_leak`.
- The raw recordings (5,962 files) are not in the repository, so the counts cannot be recomputed from
  this folder alone.
- `silent_runs.csv` gives the evidence for silence per detector. For 87 there is a run with a visible
  report and no result name. For three the run was made with `--quiet` and the test asserts a clean exit.
  `check_doi_record_match` and `verify_refs` were silent only on single items, not on a whole clean input.
  `check_analysis_definitions` always prints a context note, `ANALYSIS_LOAD`, on a readable paper.
- Whether a silent input is a near-miss, as the protocol asks, is not recorded here, neither per detector
  nor per result name.
- Of the 174 commands, 170 passed, three skipped themselves and one failed. `test_csl_render.sh` failed
  because it needs `www.zotero.org`, which this environment blocks; the same tree passed it in CI. Two PDF
  tests of `/peer-review` skipped their end-to-end part because PyMuPDF was not installed, and
  `test_phase1c_hooks.sh` tests a hook that is not installed.
- `verify_refs` ran mostly against simulated database answers, and its duplicate check was tested as
  a function. Live PubMed and CrossRef behaviour was not measured.
- The recording and the hand count were done by one Claude session, not by an independent party.
- `_corpus/` was absent from the clone. Nothing in it was read or run.

## Files

- `manifest.json`: commit, detector lists per family, environment, hash of every test file, counts.
- `per_verdict.csv`: one row per result name, how it was counted, and whether it fired.
- `excluded_names.csv`: names found in the source that are not results, with the reason.
- `silent_runs.csv`: for each detector, the evidence that it can stay silent.
- `as_run/`: the recorder and counting scripts as they ran, kept as text. They use fixed paths under
  `/tmp/inv` and are a record, not a maintained tool.
