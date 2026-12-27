---
name: extend-cohort-study
description: Use when carrying a cohort or survey analysis over to other data or variables. Replicates a published study in a different database, compares an association across countries (KNHANES, NHANES, CHNS), or repeats one validated analysis over many exposure-outcome pairs.
model: opus
metadata:
  triggers: "extend cohort study, replicate study, replicate paper, 논문 복제, 방법론 복제, reproduce study, replication, 다른 DB로, swap database, 데이터 교체, cross-national, 한미 비교, Korea US comparison, KNHANES NHANES, 양국 비교, binational, cross-country, 비교연구, 3국 비교, CHNS, 한미중, batch cohort, batch analysis, 대량 분석, 변수 교체, variable swap, mass production, 80명 팀, batch generate, 일괄 코드 생성, exposure outcome matrix, combinatorial analysis"
---

# Extend-Cohort-Study Skill

Take a cohort or survey analysis whose method is already fixed and run it somewhere else. What
changes decides the mode:

| What changes | Mode | Read before starting |
|---|---|---|
| The database: a published study's method applied to another cohort | **Replicate** | `${CLAUDE_SKILL_DIR}/references/replicate.md` |
| The country: one exposure → outcome question in parallel national surveys | **Cross-national** | `${CLAUDE_SKILL_DIR}/references/cross_national.md` |
| The variables: one validated analysis over many exposure/outcome pairs | **Batch** | `${CLAUDE_SKILL_DIR}/references/batch.md` |

Each file holds that mode's inputs, phases, checks and output files. Read the file for the mode you
run and follow its phases in order. A batch across countries (`cross_national: true`) needs both
`batch.md` and `cross_national.md`. If the request fits more than one mode, say which one you chose
and why.

Elsewhere: one fresh analysis of one dataset → `/analyze-stats`; finding a question a cohort can
answer → `/find-cohort-gap`; justifying a variable definition or cutoff → `/define-variables`;
pooling published studies → `/meta-analysis`.

## Reference files

Load on demand, all in `${CLAUDE_SKILL_DIR}/references/`:

- `methodology_extraction_template.md`: checklist for extracting a source paper's design
- `harmonization_knhanes_nhanes.csv`: KNHANES↔NHANES variable mapping (67 rows)
- `harmonization_3country.csv`: KNHANES + NHANES + CHNS mapping (46 rows)
- `chns_coding.md`: CHNS files, merge keys, coding and warnings, for any design that includes China
- `additional_variables.md`: asthma, sleep, physical activity, diet, treatment and
  non-HDL-cholesterol coding, plus composite-score (LE8) warnings

## Rules for every mode

1. **Never guess a variable.** If a name, column or coding is uncertain, write
   `[VERIFY: variable_name]` and ask the user to confirm it against the data dictionary.
2. **Keep the survey design.** KNHANES and NHANES analyses are always weighted. Declare the design
   on the full file, then restrict it with `subset()`; deleting rows first gives wrong standard
   errors. CHNS, NHIS and other claims databases have no sampling weights.
3. **Never pool data across surveys or countries.** Each is analysed with its own design.
4. **Match cutoffs to the population**: obesity is BMI ≥25 for Korean data, ≥28 for Chinese data
   and ≥30 for US data.
5. **Report every deviation**: each recoded, proxied or missing variable and each forced change of
   method is written down, never presented as identical to the source.
6. **Numbers come only from executed code.** Never fill in an estimate, interval, P value or sample
   size by hand.
7. **Citations come from `/search-lit`** (confirmed DOI/PMID); mark any other
   `[UNVERIFIED - NEEDS MANUAL CHECK]`.
8. **Ask for approval** of the extracted design, the variable mapping or the combination matrix
   before generating code.
