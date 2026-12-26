# Roadmap

MedSci Skills is a physician-built, submission-grade clinical-manuscript workflow
toolkit with deterministic integrity gates. This roadmap states what the project
prioritizes and — just as important — what it deliberately will **not** become. It
is a direction document, not a delivery commitment; priorities shift with real
manuscript, review, and submission experience.

See also [`docs/competitive_positioning.md`](docs/competitive_positioning.md) for
where the toolkit sits relative to broad agent-skill catalogs and what it does not do
([§ What MedSci Skills does not do](docs/competitive_positioning.md#what-medsci-skills-does-not-do)).

## Near-term priorities

Scripted reference and number checks, reporting-guideline audits and publication
figures are now common in comparable agent-skill repositories. What is missing here is
a measurement of how the current version's checks behave as a suite. The near-term
priority is to produce that evidence, to add new depth in one place (imaging and
diagnostic AI papers), and to help authors ask better questions and argue them clearly.

### 1. Measured checks

The published seeded-defect benchmark covers an earlier release and a small part of
today's detector catalog. [`evaluation/REFRESH_PROTOCOL.md`](evaluation/REFRESH_PROTOCOL.md)
is the pre-registered plan for closing that gap, and it sets what each result may claim.

- **Triggering coverage (Arm A)**: for every verdict of every detector in the catalog,
  whether it fires on the defect it exists to catch, and whether the detector stays
  silent on a near-miss. The maintainer can complete this alone. It is reported as
  triggering coverage, not as accuracy, and untested verdicts are named.
- **Alert burden on clean manuscripts (Arm B)**: how much noise a sound manuscript
  draws. This needs two independent adjudicators, a third for disagreements, and at
  least one from outside the project; it does not run to completion without them.
- **Act on the results**: fix, tighten or downgrade checks according to the
  consequences the protocol fixed in advance. Pruning is considered only
  after Arm B, and only for checks with no recorded real-world use.

### 2. Imaging and diagnostic AI papers

One connected path for a clinician-researcher: study design, external validation,
reader studies, analysis, core figures, reporting (CLAIM, STARD / STARD-AI, TRIPOD+AI)
and pre-submission checks, shown end to end on public data.

- Build on the existing model-engineering lane
  ([`docs/method_coverage_map.md`](docs/method_coverage_map.md),
  [`docs/roadmap_model_engineering_depth.md`](docs/roadmap_model_engineering_depth.md)).
  MONAI and nnU-Net are integrated, never reimplemented.
- Executable analysis guides and design-time help (sample size, adjustment sets, target
  trial emulation) are deepened first where this path needs them.

### 3. From question to argument

Help a clinician-researcher ask a question whose answer changes a decision, set up a fair
comparison, report the result in units that decision uses, and state one claim as strongly
as the evidence allows, and no more strongly. This work revises guidance in existing skills.
It adds no detectors.

### 4. Reachable installation

- Make the skills usable from claude.ai, including alongside Claude Science, and state
  what works there only after it has been tried. Some `SKILL.md` files still carry
  fields that a claude.ai skill upload rejects (see
  [`docs/host_compatibility.md`](docs/host_compatibility.md)).
- Keep a small number of clear starting points rather than asking a new user to choose
  among all the skills.

### Sustaining

Kept correct and current, not expanded for their own sake:

- **Reference and citation integrity**: verification against PubMed / CrossRef /
  OpenAlex before a reference is trusted; no references written from model memory.
- **Numerical, cohort and cross-artifact consistency** across the manuscript lifecycle.
- **Reporting-guideline compliance**: bundled EQUATOR and risk-of-bias checklists kept
  current and correctly versioned. New guideline lanes are added on demonstrated demand.
- **Statistics and meta-analysis**: corrections and method updates.
- **Core clinical figures**: Kaplan–Meier with number at risk, ROC with operating point,
  calibration with slope and intercept, and the other figures the toolkit already
  renders. The goal is that they are correct and match the analysis, backed by render
  tests. A wider gallery of chart types and styles is not a goal.
- **Release stability, documentation and governance**: honest versioning, a batched
  [release cadence](docs/maintainer_workflow.md#release-cadence), reproducible public
  demos, and a contributor process that does not dilute clinical scope (see
  [`MAINTAINERS.md`](MAINTAINERS.md)).
- **Adoption evidence**: a cautious record of real use (see [`IMPACT.md`](IMPACT.md)).

### Paused

Bug fixes continue; new features wait:

- **New detectors**, until the Arm A run is complete. This is a project choice, so that the
  result describes the version users have. Existing detectors may still be fixed.
- **Presentation and generic writing features** (slides, language polishing, drafting
  unrelated to a clinical study). Argument-level writing for clinical papers is active work;
  see "From question to argument".

One-file community contributions (journal profiles, citation styles, locale packs,
figure exemplars, translations) remain welcome.

## Under consideration (not committed)

Candidate directions that depend on demand and on staying within scope:

- Deeper structured-summary-box and disclosure/availability checks as journals
  formalize their requirements (after the Arm A run).
- Fairness / equity / subgroup-performance review depth as standards stabilize.
- Broader journal-profile coverage for medical-AI venues.
- Two skill merges, which would both land in v7 if adopted: `intake-project` into
  `manage-project`, and `replicate-study`, `cross-national` and `batch-cohort` into one
  cohort-reanalysis skill. The old names would stay as aliases for one major version. Until
  then all of these skills keep their names.

## Not planned / explicitly out of scope

MedSci Skills is **narrow on purpose**. It will not become:

- a clinical **diagnosis** or decision-support tool, or anything that gives
  patient-specific medical advice;
- an **autonomous manuscript generator** that replaces human authors,
  statisticians, reviewers, IRBs, or journal requirements;
- a broad **general AI-scientist** platform spanning chemistry / drug discovery /
  bench biology, or one that runs experiments autonomously;
- a source of **unsupported guideline interpretation** or **clinical-validation**
  claims about the toolkit itself.

**In scope (as of v5.0):** *clinical AI model research engineering* — choosing a
paper-grounded architecture, scaffolding a reproducible training repo, and
validating, documenting, and evaluating a medical-imaging or LLM/MLLM model so the
work reaches a manuscript. This is the model-engineering lane; it **integrates**
MONAI / nnU-Net and never reimplements them, and it never trains or claims results
autonomously — a human expert runs and verifies everything. That is different from a
general autonomous AI-scientist, which remains out of scope.

These boundaries are a feature: the value comes from doing clinical research
workflow — manuscript and model alike — well, with human experts in the loop, not
from breadth.

## How priorities are set

Priorities come from real manuscript cycles — what actually caused a revision
round, a desk reject, or a reviewer concern — promoted into a reusable detector,
probe, checklist, or doc. While new detectors are paused, a candidate detector is
recorded and waits. Proposals are welcome via the issue templates; the
founder approves anything touching clinical/research scope or medical claims
(see [`MAINTAINERS.md`](MAINTAINERS.md)).
