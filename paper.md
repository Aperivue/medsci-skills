---
title: "MedSci Skills: Deterministic Integrity Gates and an Agent-Skill Toolkit for the Medical Research Lifecycle"
tags:
  - medical research
  - research integrity
  - large language models
  - reporting guidelines
  - systematic review
  - reproducibility
  - research software
authors:
  - name: Yoojin Nam
    orcid: 0000-0001-8565-1360
    affiliation: 1
affiliations:
  - name: "Department of Radiology and Research Institute of Radiology, University of Ulsan College of Medicine, Asan Medical Center, Seoul, Republic of Korea"
    index: 1
date: 30 December 2026
bibliography: paper.bib
---

# Summary

Preparing a medical research paper involves hundreds of small facts that must agree with each other: a percentage with its count, a citation with a real publication, a participant flow with its totals, and the text with the checklist that journals require. Large language models (LLMs) now help researchers write such papers, but fluent text can hide errors of exactly this kind.

MedSci Skills is an open-source toolkit that helps clinical researchers plan, analyse, write and check medical studies with an AI coding assistant. It has two layers. The first is 51 task-bounded skills: written procedures, with reference material and scripts, that an assistant loads when a task calls for them. They cover literature search, study design, sample size, data cleaning, statistical analysis, figures, drafting, peer review, revision, and the development and validation of medical-imaging AI models. The second is a suite of 93 deterministic detectors: ordinary programs, almost all using only the Python standard library, that recompute or look up what a manuscript claims instead of asking a language model to judge it. Reporting audits draw on 49 vendored checklists, including STROBE, PRISMA, STARD and TRIPOD+AI.

The skills install into Claude Code [@anthropic_claude_code], Codex, Cursor and GitHub Copilot. Five worked demonstrations on public data show complete outputs, including failures.

# Statement of Need

LLM assistance moves the difficulty of manuscript preparation from writing to verification. References drift from the records they cite, percentages disagree with their denominators, and reporting checklists are applied after the analysis is frozen. A language model asked to review its own draft may share the blind spots that produced the error.

MedSci Skills addresses this with one rule: where a question can be settled by recomputation or lookup, a script settles it, and the language model is used for synthesis, drafting and coordination. The output is a trail that a co-author can re-run, rather than an assurance from an assistant.

The intended users are clinician-researchers, research assistants, medical-AI teams and methods collaborators who keep analysis and writing in local files. The detectors assist human checking and do not replace it; the measurements below show why.

# State of the Field

**Statistical and manuscript checkers.** `statcheck` recomputes *P* values from test statistics reported in psychology papers [@nuijten2016statcheck], and the GRIM test asks whether a reported mean is possible for its sample size [@brown2017grim]. `metacheck` [@metacheck] is the closest related tool: a modular R package that screens manuscripts and repositories, runs `statcheck`, and checks references, preregistrations, transparency statements and data sharing. MedSci Skills differs in what it checks and when. Its detectors target the conventions of clinical papers, such as counts with percentages, participant flow, diagnostic-accuracy denominators and item-level reporting guidelines [@equator_network; @page2021prisma; @bossuyt2015stard; @vonelm2007strobe; @collins2024tripodai; @mongan2020claim], and they run while a study is being analysed and drafted, on working files as well as the finished text.

**Agent-skill libraries.** Scientific Agent Skills [@kassis2026scientific] offers a broad library of procedures across the sciences, and its paper reports no task-level evaluation. MedSci Skills is narrower, covering clinical and medical-imaging research, and couples its procedures to executable checks that can halt a workflow.

**Build versus contribute.** The contribution here is the coupling of procedure and check. The checks must run inside an assistant's session, on a clinician's computer, with Python alone in most cases, and must return a result that the surrounding skill can act on. Neither an R package for finished manuscripts nor a general skill library provides that combination. Where good tools exist, the toolkit calls them instead of replacing them: for example `metafor` for meta-analysis, and MONAI and nnU-Net for imaging models.

# Software Design

- **Scripts decide, the model explains.** A deterministic check is narrow, since it reads only the wording and layouts it was written for. In exchange, its result is repeatable, costs no model calls and shows the numbers behind it. The toolkit accepts lower coverage for that property and leaves interpretive questions to a separate, model-led review.
- **Alerts have consequences only on request.** Detectors print named findings with a severity. By default most only report; with `--strict` they return a non-zero exit code, so the same check can advise during drafting and halt a submission step. Several finding types that proved mostly wrong on published papers were narrowed or lowered in severity; others remain.
- **Silence must be interpretable.** "OK" should mean that something was checked. Testing exposed four checks that reported "OK" for text they could not parse; they were changed to say so. This distinction is not yet uniform across the suite.
- **Bounded skills rather than one agent.** Each skill states when it should and should not be used. This duplicates some context, but lets a user adopt one step without the whole pipeline. Orchestrating skills only sequence the others.
- **Plain files rather than a framework.** Skills are text files and scripts, which makes them portable across assistants and readable by clinicians who do not program. The cost is that following a procedure still depends on the host model.
- **Tests for the checks.** Synthetic positive cases and negative controls run in continuous integration for each change. Coverage by self-contained challenge cards is partial, and the contributing guide shows how to list the gaps.

For example, given a synthetic table with the row `Diabetes | 31 (28.5%)` under the column `Treated (n = 120)`, `check_table_percentages.py` reports (abridged):

```
[MAJOR] PERCENT_MISMATCH  printed 28.5% but 31/120 (header n=) = 25.8% (Δ2.7pp)
```

# Research Impact Statement

**Benchmarks.** A companion study of an earlier release (v3.8.0), available as a preprint, injected 27 defects into three public-data manuscripts and matched fixtures. The deterministic checks detected all 27, with no false positives on the matched clean fixtures; a single-prompt LLM reviewer detected 11 [@nam2026gates]. Those defects were of kinds the checks were built to find.

Tests of three December 2026 development versions on published open-access articles gave a much less favourable picture. In 120 articles not used to develop the checks, 72 of 145 alerts at the level that halts a workflow were judged correct (50%, 95% CI 41--58%); an earlier run on 120 others gave 79 of 185 (43%, 35--50%). In 60 further articles, 300 realistic errors were planted, one per copy. The manuscript checks caught 28 of the 164 errors of types they claim to cover (17%, 11--24%), and none of the 99 of types they cover only narrowly or not at all. After fixes they caught 40 of the same 164, but those articles had guided the fixes, so this is not an independent estimate. Errors were planted, and all alerts judged, by LLM agents without human adjudication. The figures describe the scripts alone, not a full review with the toolkit. The method, counts and limitations are [in the repository](https://github.com/Aperivue/medsci-skills/tree/main/evaluation/runs/2026-12-30_published-papers). In practice, an alert is a prompt to look, and a clean result is not evidence that a manuscript is free of errors.

**Community use and contribution.** The repository has been public since April 2026, with 69 tagged releases. By 30 December 2026, 36 pull requests from 11 contributors other than the author had been merged, including journal profiles, citation styles, figure guides and a translation. Reports from other users led to corrections: a TRIPOD+AI checklist that did not match the published statement, a flaw in merging separately de-identified batches, and errors in journal profiles. The [Evidence Synthesis Tools](https://evidencesynthesis-tools.github.io/) directory lists the toolkit, after a pull request reviewed by its maintainers.

**Scholarly uptake.** Three independent preprints cite the companion paper when discussing deterministic checks around LLM output [@chen2026recursive; @girda2026review; @chejarla2026anchor]. They cite the design; none reports using the software. The repository keeps a public ledger that separates citation, interest and confirmed use.

**Reproducible materials.** The demonstrations cover diagnostic accuracy, meta-analysis, survey epidemiology, an imaging classifier and external validation of a segmentation model, with content-hash manifests. Releases are archived on Zenodo [@medsci_zenodo].

# AI Usage Disclosure

Generative AI was used throughout this project: to write and refactor code, tests and documentation, to review changes, and to draft and revise this paper. The main tool was Claude Code. Commit records name Claude Opus 4.6, 4.7, 4.8, 5, 5.5 and 5.6, Claude Sonnet 4.6, and Claude Fable 5 and 5.2. OpenAI Codex was used for code review. LLM agents also planted the errors and judged the alerts in the tests on published articles described above. AI-assisted changes were checked with the automated test suite and repository validators. The author made the core design decisions, reviewed all AI-assisted output, ran the repository validation suite, and is responsible for the accuracy, originality, licensing, and research-integrity compliance of the work.

# Competing Interests

The author is the founder of Aperivue (Incheon, Republic of Korea), which hosts the MedSci Skills repository. The software is released under the MIT license and is freely available. The author reports no other competing interests.

# Acknowledgements

The author thanks Jinhoon Jeong and Namkug Kim for their collaboration on the companion evaluation of this architecture [@nam2026gates], and the public reporting-guideline communities and open-source manuscript-production ecosystems on whose work this toolkit builds. No specific external funding supported the development of this software.

# References
