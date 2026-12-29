# Variable Operationalization — {{PROJECT_SHORT_TITLE}}

- **Research question**: {{ONE_SENTENCE_Q}}
- **Cohort**: {{COHORT_NAME_TYPE}} (e.g., Institutional Health Screening Cohort, retrospective)
- **Author**: {{AUTHOR_NAME}}
- **Last updated**: {{YYYY-MM-DD}}
- **Upstream artifacts**: `design_study.md`, `search_lit_results.md` (if present)

## Operationalization table

| # | Variable | Role | Value source | Dict. sheet & row | Dict. verbatim | Canonical source | Definition | Cutoff | DB vars | Implementation | Ad-hoc? |
|---|----------|------|--------------|-------------------|----------------|------------------|------------|--------|---------|----------------|---------|
| 1 | {{var}} | exposure | registry | `{{sheet}} r{{N}}` | `{{code→meaning verbatim from dictionary}}` | @bibkey | verbatim from guideline | value + units | `col_a, col_b` | `col_a>=X & col_b==Y` | no |
| 2 | {{var}} | outcome | study read (form {{version}}) | n/a (see Value source) | n/a (see Value source) | @bibkey | ... | ... | ... | ... | no |
| 3 | {{var}} | covariate | abstracted ({{document type}}) | n/a (see Value source) | n/a (see Value source) | @bibkey | ... | ... | ... | ... | yes |
| 4 | {{var}} | eligibility | derived (rows {{#}}) | `{{sheet}} r{{N}}` | `{{verbatim}}` | @bibkey | ... | ... | ... | ... | no |

Roles: `exposure` / `outcome` / `covariate` / `eligibility`

Value source: `registry` / `study read (form version)` / `abstracted (document type)` /
`LLM-coded (model version, source document)` / `derived (input rows)`. Rows whose value is not a
database field cite their reading form, document type, model or input rows in `Value source`. Study-read rows: see `/define-variables`, Failure
Mode 5, "Registry value taken for a study value".

**Analysis unit**: {{patient / exam / visit / episode}}. For a timing-dependent variable, name the
field that holds the unit's index date and the key that links events to the unit, and state which
events the estimand uses and the rule for selecting among them.

**Dict. sheet & row / Dict. verbatim (mandatory for DB-backed projects)**:
- Citation format example (categorical): sheet = `{{dictionary_sheet}}`, row = `r{{N}}`, verbatim = `0={{meaning}}, 1={{meaning}}, ...` (copied exactly from the codebook).
- **Mandatory** for observational studies that have a data dictionary (e.g., NHIS, KNHANES, UK Biobank, institutional EMR / health-screening registries) — it cannot be left blank. Record the project-level policy in `DICTIONARY_FIRST_POLICY.md` (or a shared config) in the repo.
- For a code value not specified in the dictionary → hold off filling that row until you have asked the DB owner / data steward and received an answer.
- Self-evident continuous variables such as BMI/SBP may be marked `dict: n/a (continuous)`. The cutoff still requires a canonical source.

## Ad-hoc justifications

For each row flagged `Ad-hoc: yes`, document:

### {{variable_name}}

- **Why no canonical source**: e.g., no guideline for this subgroup; novel combination of existing criteria
- **Chosen rule**: precise cutoff / logic
- **Sensitivity plan**: alternative cutoff to test in sensitivity analysis
- **Reviewer-facing justification**: 1-2 sentences that will appear in Methods

## LLM-coded variables

Only if a row has `Value source = LLM-coded`; otherwise delete this section. What each item needs is in
`/define-variables`, `references/llm_coded_variables.md`.

| Variable | Model ID, access | Run dates | Input | Prompt file | Settings, runs per record | Raw output kept at | Post-processing | Sent / coded / not stated / failed / changed by hand | Check: sample, readers, sensitivity and specificity, or agreement for a numeric value (95% CI) |
|---|---|---|---|---|---|---|---|---|---|
| {{var}} | {{exact ID, API / chat / local}} | {{first to last}} | {{report sections}} | {{path}} | {{temperature; n}} | {{path}} | {{rule; refusals, unreadable}} | {{n / n / n / n / n}} | {{result, or "not checked"}} |

## Mapping gaps

Variables defined in the protocol but NOT directly available in the DB:

| Protocol variable | DB status | Decision |
|-------------------|-----------|----------|
| {{name}} | not available | proxy with `...` / request from DB owner / drop |

## References

```bibtex
@article{rinella2023_aasld_masld,
  author  = {Rinella, Mary E and others},
  title   = {A multisociety {Delphi} consensus statement on new fatty liver disease nomenclature},
  journal = {Hepatology},
  year    = {2023},
  doi     = {10.1097/HEP.0000000000000520}
}

% add one entry per cited canonical source
```

## Verification log

- [ ] Tier 1 lookups documented (guideline year, cutoff quoted)
- [ ] Tier 2 `/search-lit` queries logged (query string + papers retained)
- [ ] Tier 3 `/verify-refs` passed (0 unverified citations)
- [ ] LLM-coded rows, if any: run recorded, and a sample checked by readers who had not seen the model's answer
- [ ] No silent ad-hoc — every deviation flagged and justified
