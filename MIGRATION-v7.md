# Upgrading from v6 to v7

For people who already use MedSci Skills v6: what changed, and what to do. Coming from v5, read
[MIGRATION-v6.md](MIGRATION-v6.md) as well. Every change is listed in [CHANGELOG.md](CHANGELOG.md).

v7 tidies the skill list and adds no new capability. 54 skills become 51.

## Renamed skills

Four skills moved into two. Each keeps its steps, tables, output files and checks.

| v6 name | v7 name | Where it is now |
|---|---|---|
| `intake-project` | `manage-project` | `/manage-project intake` |
| `replicate-study` | `extend-cohort-study` | Replicate mode |
| `cross-national` | `extend-cohort-study` | Cross-national mode |
| `batch-cohort` | `extend-cohort-study` | Batch mode |

**These four old names keep working until v8, as name-only aliases.** `/cross-national` still runs:
it hands the same arguments to `/extend-cohort-study` and names the mode to use. In Claude Code (and
Cursor and Copilot in VS Code) the model never picks an alias on its own, so a plain-language request
goes to the new skill. Codex does not read the setting that hides them, so it lists the four aliases
to its model; one it picks redirects to the new skill. With the plugin install this works the same
way under the plugin's namespace (`/medsci-analysis:cross-national` →
`/medsci-analysis:extend-cohort-study`).

**File paths change now, not in v8.** An alias folder holds a single `SKILL.md`. If you point at a
file by its path, change the folder:

| v6 path | v7 path |
|---|---|
| `replicate-study/references/harmonization_knhanes_nhanes.csv` | `extend-cohort-study/references/harmonization_knhanes_nhanes.csv` |
| `replicate-study/references/harmonization_3country.csv` | `extend-cohort-study/references/harmonization_3country.csv` |
| `replicate-study/references/methodology_extraction_template.md` | `extend-cohort-study/references/methodology_extraction_template.md` |
| `cross-national/references/chns_coding.md` | `extend-cohort-study/references/chns_coding.md` |
| `cross-national/references/additional_variables.md` | `extend-cohort-study/references/additional_variables.md` |
| `intake-project/references/memory_templates.md` | `manage-project/references/scaffold_templates.md` (the same two templates were already there) |

## Removed names

The eight names that v6 kept as aliases are gone. Use the new name:

| Removed | Use |
|---|---|
| `architecture-zoo`, `model-sourcing` | `model-selection` |
| `profile-imaging`, `preprocess-imaging` | `imaging-data` |
| `model-validation`, `model-evaluation`, `uncertainty-imaging`, `explainability` | `model-assessment` |

## What to do

1. Update through the channel you installed with (next section).
2. Replace the twelve old names wherever you wrote them down: notes, saved prompts, scripts, and any
   `CLAUDE.md` or `AGENTS.md` that names a skill.
3. If you had edited one of the renamed or removed skills, the installer keeps your version in a
   backup (next section); with `gh skill` or a hand copy, save it yourself before updating. Carry the
   change over to the new skill by hand, or offer it back with `/contribute`.

## Updating, by install channel

The MedSci Skills installer (`installers/install.py`) runs behind npx, the classroom ZIP and its
one-click updater, and can be run from a clone. It replaces each skill folder whole and removes the
folders of the eight removed names. Before it replaces or removes a folder you changed, it copies
that folder to `~/.medsci-skills/backups/<time>/<target>/`; backups are never deleted automatically.
Skills you wrote yourself are left alone. Running it again changes nothing.

- **npx:** `npx medsci-skills@latest install`, with the `--target` you used before, if any.
- **Classroom ZIP:** double-click the **Update MedSci Skills** icon on your Desktop. No icon?
  Download the latest classroom ZIP once and double-click its installer. See
  [Updating](docs/install.md#updating).
- **Claude Code plugin marketplace:** the marketplace follows the repository's `main` branch.
  Auto-update for third-party marketplaces is off by default, so turn it on or run a manual plugin
  update from `/plugin`. No backup is made. To stay on one release, see
  [the plugin section](docs/install.md#claude-code-plugin-marketplace).
- **GitHub CLI (`gh skill`, a preview feature):** `gh skill update --all` updates the skills you
  already have. The new skill is not among them, so install it by name with the same `--agent` and
  `--scope` as before, e.g. `gh skill install Aperivue/medsci-skills extend-cohort-study`. `gh skill`
  makes no backup, so copy any skill you edited first. Afterwards delete the eight removed folders
  yourself; each of the four renamed folders should hold only `SKILL.md`.
- **git clone:** `git pull`, then run `python3 installers/install.py` from the clone for the backup
  and clean replacement described above. If you copy by hand instead, `cp -r` adds files but never
  removes them: first move the twelve old folders out of `~/.claude/skills/` (and
  `~/.agents/skills/` if you use Codex), then copy `skills/*` again. See
  [git clone](docs/install.md#git-clone).

## In v8

The four aliases are removed and those old names stop working, so update anything that still uses
them before then.
