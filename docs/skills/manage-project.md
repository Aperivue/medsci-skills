<!-- AUTO-GENERATED from skills/manage-project/SKILL.md by scripts/gen_skill_docs.py. Do not edit by hand. -->

# manage-project

> Use when setting up, inheriting or managing a manuscript project. Classifies an unfamiliar project folder and lists what is missing, scaffolds the structure, tracks writing progress, maintains project memory files, and generates submission checklists and backwards timelines.

**Invoke:** `/manage-project`

## When to use

`manage-project` activates on requests such as: manage project, project init, project status, submission checklist, project scaffold, create project, new paper project, new project, intake project, project intake, classify project, organize project, what is this project.

## Quality Card

**Purpose** — Classify a new or messy project, then track and scaffold a manuscript project across phases with checklists and timelines from real project state.

**Safety boundaries**

- Reads/writes project state and scaffolding; never edits canonical manuscript artifacts.
- Status and timelines reflect actual project files, not invented progress.
- Intake scaffolds new lightweight files, does not overwrite existing ones, and flags missing inputs rather than inventing them.

**Known limitations**

- Classification is heuristic and may need correction on unusual projects.
- Timelines are planning aids, not commitments; depend on user-maintained state.
- No standalone demo; an orchestration/tracking utility.

**Validation**

- `review the scaffolded files and correct the classification if needed`
- `reconcile reported phase against the project's SSOT/artifacts`

**Evidence** — `manual_workflow`

## Bundled resources

**References** (`skills/manage-project/references/`):

- `init_scaffold.md`
- `intake.md`
- `pre_submission_checklist.md`
- `project_state_template.json`
- `scaffold_templates.md`
- `status_output_format.md`
- `timeline_example.md`

**Scripts** (`skills/manage-project/scripts/`):

- `init_project.py`
- `migrate_project_to_ssot.py`
- `validate_project_contract.py`

**Templates** (`skills/manage-project/templates/`):

- `SSOT.yaml.template`

## Source

Canonical definition: [`skills/manage-project/SKILL.md`](../../skills/manage-project/SKILL.md)

---

*Part of [MedSci Skills](../../README.md) — Claude Code skills for the medical research lifecycle. This page is generated from the skill's `SKILL.md`; edit that file and re-run `scripts/gen_skill_docs.py`.*
