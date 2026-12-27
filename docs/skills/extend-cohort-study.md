<!-- AUTO-GENERATED from skills/extend-cohort-study/SKILL.md by scripts/gen_skill_docs.py. Do not edit by hand. -->

# extend-cohort-study

> Use when carrying a cohort or survey analysis over to other data or variables. Replicates a published study in a different database, compares an association across countries (KNHANES, NHANES, CHNS), or repeats one validated analysis over many exposure-outcome pairs.

**Invoke:** `/extend-cohort-study` · **Model:** opus

## When to use

`extend-cohort-study` activates on requests such as: extend cohort study, replicate study, replicate paper, 논문 복제, 방법론 복제, reproduce study, replication, 다른 DB로, swap database, 데이터 교체, cross-national, 한미 비교, Korea US comparison, KNHANES NHANES, 양국 비교, binational, cross-country, 비교연구, 3국 비교, CHNS, 한미중, batch cohort, batch analysis, 대량 분석, 변수 교체, variable swap, mass production, 80명 팀, batch generate, 일괄 코드 생성, exposure outcome matrix, combinatorial analysis.

## Quality Card

**Purpose** — Re-run a fixed cohort method on a new database, in parallel national surveys, or across many variable pairs, and report exactly where the data forced a deviation.

**Safety boundaries**

- Method deviations forced by the target data are documented in a difference report or an explicit mapping, not hidden.
- Survey weights are always applied where the survey has them; data are never pooled across countries.
- The method is held constant across a batch; only exposure, outcome and covariates change.
- Results come from executed code on the target data; no results are pre-filled.

**Known limitations**

- Perfect replication is rarely possible; residual method differences remain and are disclosed.
- Cross-survey comparability is limited by instrument differences; residual non-comparability remains.
- A batch inherits the source template's assumptions; a flawed template propagates.
- No standalone demo; depends on a faithful variable mapping.

**Validation**

- `execute the generated code and review the difference report`
- `re-run weighted analysis per country and reconcile`
- `execute each generated script and reconcile the summary matrix`
- `/self-review`

**Evidence** — `manual_workflow`

## Bundled resources

**References** (`skills/extend-cohort-study/references/`):

- `additional_variables.md`
- `batch.md`
- `chns_coding.md`
- `cross_national.md`
- `harmonization_3country.csv`
- `harmonization_knhanes_nhanes.csv`
- `methodology_extraction_template.md`
- `replicate.md`

## Source

Canonical definition: [`skills/extend-cohort-study/SKILL.md`](../../skills/extend-cohort-study/SKILL.md)

---

*Part of [MedSci Skills](../../README.md) — Claude Code skills for the medical research lifecycle. This page is generated from the skill's `SKILL.md`; edit that file and re-run `scripts/gen_skill_docs.py`.*
