# Exemplar reviewer comments — anchoring + phrasing models

The skill teaches *what* to look for (signature checks + domain probes) and *what tone*
to use (`aczel_2021_reviewer2_patterns.md`), but until now carried no worked examples of
how an experienced reviewer turns a finding into a comment. This directory fills that gap.

Each file models one recurring finding for medical-AI / clinical papers and shows the
same four moves a strong review makes:

1. **Anchor** — name the exact location (section, figure/table, page) the concern sits in.
2. **State the gap** — what is claimed vs what the evidence supports, concretely.
3. **Phrase it as a partner** — hedged, first-person, critique-the-work-not-the-author
   (Watling-compliant: "I'd suggest…", "it would help to…", never "the authors fail to…").
4. **Calibrate severity** — when the finding is design-level it becomes Major #1; when it
   is fixable-as-reported it stays a Minor; the example says which and why.

## How these are used

The reviewer (or `/self-review`) reads the relevant exemplar before drafting Phase 3
comments, to model the anchoring + phrasing — not to copy text. They are **teaching
models, authored from scratch**, not extracted from any published review.

## Contents

- `ai_overclaiming.md` — generalizability / "outperforms" / "can replace" claims that
  outrun single-center or single-reader evidence.
- `reference_standard_validity.md` — an imprecise, unblinded, or mistimed reference
  standard in a diagnostic-accuracy study.
- `data_leakage.md` — patient-level split violations and label-bearing input features.
- `calibration_missing.md` — discrimination (AUC) reported for a clinical prediction
  model with no calibration assessment.
- `optimistic_validation_reporting.md` — best-fold metrics quoted with no cross-fold
  CI/SD, an unstated decision threshold, and accuracy emphasized under undisclosed
  class rebalancing.
- `selective_outcome_reporting.md` — a reported trial primary outcome that differs from
  the registered/protocol primary, or outcomes dropped/added without a disclosed amendment.
- `multiplicity_unaddressed.md` — headline trial efficacy claims based on unadjusted
  secondary and subgroup tests after a non-significant primary result.
- `comparator_adequacy.md` — an added-value claim whose comparator is absent, trivial,
  outdated, or answering a different question, so the reported gain is uninterpretable.
- `immortal_time_bias.md` — future treatment defines exposure while follow-up starts earlier,
  crediting users with pre-treatment survival time and distorting a protective-effect claim.
- `outcome_assessment_unblinded.md` — a subjective trial primary outcome scored by people who
  knew the allocation when blinded assessment was feasible.
- `complete_case_missing_data.md` — an adjusted estimate from a complete-case analysis that drops a
  large share of the cohort, with no per-variable missingness, no included vs excluded comparison and
  no stated missing-data assumption.

## Curator guidelines (for adding more)

- **Synthetic only.** Author the example; never paste a real reviewer's words or a real
  manuscript's text. Use placeholder study details ("a single-center retrospective
  cohort", "Figure 3").
- **One finding per file**, showing the four moves above end to end.
- **Show both the weak and the strong phrasing** so the contrast is teachable.
- **Tie severity to the fatal-flaw hierarchy** the skill already uses (design-level →
  Major #1; reporting-level → Minor).
- Keep each file ~40–80 lines. Cross-reference the relevant domain probe or signature
  check by name, not by copying it.
