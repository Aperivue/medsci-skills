<!-- AUTO-GENERATED from skills/self-review/SKILL.md by scripts/gen_skill_docs.py. Do not edit by hand. -->

# self-review

> Use when checking your own manuscript before submission from a reviewer's perspective. Returns anticipated Major/Minor comments with fixes, including numerical, citation and leakage checks, with an optional multi-reviewer panel. Someone else's paper is /peer-review.

**Invoke:** `/self-review`

## When to use

`self-review` activates on requests such as: self-review, pre-submission check, check my paper, reviewer perspective, manuscript self-check.

## Quality Card

**Purpose** — Pre-submission self-review of the user's own manuscript from a reviewer's perspective across 10 categories, with severity-framed anticipated comments.

**Safety boundaries**

- Reviews the user's own manuscript only; not for reviewing external (journal-assigned) manuscripts.
- Does not silently fix non-AI-fixable issues; it flags them for the author.

**Known limitations**

- Anticipates likely reviewer comments; cannot predict a specific reviewer's focus.
- Advisory; produces recommendations, not manuscript edits.

**Validation**

- `bash scripts/disclosure_placement_challenge/verify.sh`
- `bash scripts/cohort_arith_binding_challenge/verify.sh`
- `bash scripts/confounding_findings_challenge/verify.sh`
- `python3 scripts/check_reviewer_team_consistency.py`
- `python3 scripts/check_domain_probe_sync.py --strict`
- `bash tests/test_panel_mode.sh`
- `bash tests/test_reference_adequacy.sh`
- `bash tests/test_editorial_impression.sh`
- `bash tests/test_rounded_delta.sh`
- `bash tests/test_figure_citation.sh`
- `bash tests/test_emphasis_density.sh`
- `bash tests/test_cv_leakage.sh`
- `python3 scripts/check_table_percentages.py --manuscript <manuscript.md> --strict  # recompute n (%) cells vs column denominator`
- `bash scripts/check_table_percentages_challenge/verify.sh  # deterministic, network-free`
- `bash scripts/check_nested_group_comparison_challenge/verify.sh  # subset-vs-parent P-value comparison`
- `bash scripts/check_reported_p_from_counts_challenge/verify.sh  # recompute row P from 2x2 counts`
- `python3 scripts/check_reported_p_from_counts.py --manuscript manuscript.md --tests p_tests.json --strict  # declared tests: alpha-crossing check`
- `bash tests/test_p_tests_declared.sh  # --tests: declared test per row, alpha crossing at printed precision`
- `bash scripts/check_test_statistic_p_challenge/verify.sh  # recompute P from t / F / chi2 / z and df`
- `bash tests/test_test_statistic_p.sh  # statistic and P rounding intervals, sidedness, declared GRIM`
- `bash tests/test_evalues_declared.sh  # --evalues: declared E-values recomputed over printed precision`
- `bash scripts/check_dta_denominators_challenge/verify.sh  # sens/spec denominators vs reference-standard counts`
- `bash scripts/check_paired_difference_estimator_challenge/verify.sh  # median parity / degenerate CI / unnamed estimator`
- `bash scripts/check_effect_stability_challenge/verify.sh  # CI upper/lower ratio > 10x + events-per-variable < 10`
- `bash scripts/check_incorporation_bias_challenge/verify.sh  # trajectory reference standard + trajectory predictor`
- `bash scripts/check_figure_citation_challenge/verify.sh  # panel-suffixed citation (Figure 3a) regression + real orphan`
- `bash scripts/refinement_stop_challenge/verify.sh  # terminal-state loop controller: zero-edit PASS / stop signal from qc/*.json`
- `bash scripts/check_baseline_drift_challenge/verify.sh  # framing drift (strength/significance/scope/hedge) vs the last human-approved baseline`
- `bash scripts/refinement_regression_challenge/verify.sh  # regression axis: fixed vs broke across runs (ledger); Mirror-Loop churn`
- `bash scripts/check_review_coverage_challenge/verify.sh  # coverage ledger: PASS over a not_assessed category / probe is Major; legacy JSON without a ledger is Minor`
- `bash tests/test_review_coverage.sh  # coverage-ledger input validation (exit 2 names the field), BOM, legacy --strict`
- `bash scripts/check_perspective_structure_challenge/verify.sh  # IMRAD headings + flat abstract in a Perspective (genre-gated, Minor)`
- `feed R0-numbered output into /revise`

**Evidence** — `demo`

## Bundled resources

**References** (`skills/self-review/references/`):

- `domain-probes/` (23 files)
- `evalues_schema.md`
- `exemplar_findings/` (8 files)
- `p_tests_schema.md`
- `panel_review_template.md`
- `phases/` (11 files)

**Scripts** (`skills/self-review/scripts/`):

- `_frontmatter.py`
- `_prose.py`
- `_qc_findings.py`
- `check_analysis_definitions.py`
- `check_analysis_definitions_challenge/` (8 files)
- `check_aphorism_density.py`
- `check_artifact_coverage.py`
- `check_baseline_drift.py`
- `check_baseline_drift_challenge/` (10 files)
- `check_binning_consistency.py`
- `check_citation_order.py`
- `check_claim_artifact.py`
- `check_classical_style.py`
- `check_cohort_arithmetic.py`
- `check_confounding_completeness.py`
- `check_cv_leakage.py`
- `check_dta_denominators.py`
- `check_dta_denominators_challenge/` (24 files)
- `check_editorial_impression.py`
- `check_effect_stability.py`
- `check_effect_stability_challenge/` (6 files)
- `check_emphasis_density.py`
- `check_figure_citation.py`
- `check_figure_citation_challenge/` (4 files)
- `check_incorporation_bias.py`
- `check_incorporation_bias_challenge/` (6 files)
- `check_nested_group_comparison.py`
- `check_nested_group_comparison_challenge/` (6 files)
- `check_null_calibration.py`
- `check_paired_difference_estimator.py`
- `check_paired_difference_estimator_challenge/` (6 files)
- `check_panel_diversity.py`
- `check_paren_spans.py`
- `check_perspective_structure.py`
- `check_perspective_structure_challenge/` (10 files)
- `check_reference_adequacy.py`
- `check_reported_p_from_counts.py`
- `check_reported_p_from_counts_challenge/` (6 files)
- `check_review_coverage.py`
- `check_review_coverage_challenge/` (10 files)
- `check_reviewer_team_consistency.py`
- `check_rhetorical_density.py`
- `check_rounded_delta.py`
- `check_scope_coherence.py`
- `check_supplement_hygiene.py`
- `check_table_percentages.py`
- `check_table_percentages_challenge/` (14 files)
- `check_test_statistic_p.py`
- `check_test_statistic_p_challenge/` (6 files)
- `cohort_arith_binding_challenge/` (4 files)
- `confounding_findings_challenge/` (4 files)
- `disclosure_placement_challenge/` (3 files)
- `refinement_regression.py`
- `refinement_regression_challenge/` (20 files)
- `refinement_stop.py`
- `refinement_stop_challenge/` (28 files)

**Templates** (`skills/self-review/templates/`):

- `evalues.json`
- `p_tests.json`

## Source

Canonical definition: [`skills/self-review/SKILL.md`](../../skills/self-review/SKILL.md)

---

*Part of [MedSci Skills](../../README.md) — Claude Code skills for the medical research lifecycle. This page is generated from the skill's `SKILL.md`; edit that file and re-run `scripts/gen_skill_docs.py`.*
