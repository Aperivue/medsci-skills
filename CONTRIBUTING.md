# Contributing to MedSci Skills

Thank you for helping make medical research workflows more reproducible and less brittle. Contributions are welcome through GitHub issues and pull requests.

## Quickstart: your first PR (5 minutes)

Most contributions are **one small, self-contained file** (a CSL style, a de-identification locale, a figure exemplar, a journal profile, a README translation). You do **not** need to read the rest of this document, understand the whole pipeline, or run the full validator suite locally for one of these.

### You do not need git

Most of the people who use this toolkit are clinicians, and the single most common reason a good
contribution never arrives is that step one used to be *"fork the repo and clone your fork."* For a
one-file contribution, **you can do the whole thing in your browser** — no git, no clone, no terminal:

1. Open the folder the issue points to (e.g. [`skills/manage-refs/citation_styles/`](skills/manage-refs/citation_styles/)).
2. Click **Add file → Create new file** (or open an existing file and click the **pencil** to edit it).
   Open the nearest existing file in another tab and copy its shape.
3. Write the file, then click **Propose changes** at the bottom. GitHub forks the repository for you,
   makes the branch, and offers to open the pull request. Click **Create pull request**.
4. That is the whole thing. **CI runs for you.** If something needs fixing, a maintainer will say so in
   plain language on that page — you will not be asked to rebase anything.

If you would rather work locally, the git path is: fork → clone → `git checkout -b add-<thing>` → add
the file → push → open a PR. Either way, you do **not** need the worktree discipline, the release
process, or any catalog-count bump. The catalog-consistency check auto-derives journal-profile counts
from disk, so adding a profile will not flag you; a maintainer handles the bookkeeping in review.

**One check may go red, and it is not your fault.** If your change *adds* a file that ships to users
(a journal profile, a reference doc), the `Distribution manifests in sync` check fails: we keep a
hashed list of every shipped file so the self-updater can verify a download, and your new file is not
in it yet. If you are working locally, refresh it with `python3 scripts/gen_distribution_manifest.py`
and commit the `metadata/` files it writes. **If you contributed through the browser, you cannot run
that — and you are not expected to.** Leave it red, say so in the PR, and a maintainer will refresh
the manifest before merging. A red mark on that one check is bookkeeping, not a rejection.

### Already changed something on your own machine?

If you have adapted an installed skill — added your journal, fixed something that was wrong for your
specialty — run **`/contribute`**. It finds what you changed, **scans it for patient data, hospital
names, IRB numbers and manuscript IDs** (that scan blocks), shows you every line, and opens the pull
request for you. You never type a git command.

**Claiming an issue:** you don't need to. **No assignment is required — just open a PR.** The first PR that passes CI and review wins. If you want to signal intent, comment on the issue; that soft-claim lapses after **7 days** so an issue never sits blocked on someone who moved on.

The heavier **Pull Request Checklist**, **Skill Addition Workflow**, and validator steps below apply to **maintainers and larger PRs** (new skills, detectors, or anything touching a medical/research claim) — not to a one-file drive-by contribution.

## What to Contribute

- New skills for recurring medical research workflows.
- Improvements to existing skill routing, anti-hallucination checks, or quality gates.
- Deterministic scripts for checks that should not rely on language-model judgment. New detectors are paused until the current ones have been through their first measurement, Arm A (see [`ROADMAP.md`](ROADMAP.md)); proposals are recorded and wait, and fixes to existing detectors are welcome.
- Public demo improvements using open or synthetic datasets.
- Documentation that helps clinicians install, test, or safely adapt the skills.

The bundled reporting checklists under `skills/check-reporting/references/checklists/` treat **the
table as the only source of their counts**. Prose above a table may summarise it, but every number
that prose states must name its denominator and reconcile against the rows, because the two obvious
denominators are not the same number: a guideline's numbered items and the rows they render as
diverge as soon as items carry sub-items. STARD-AI's header read "Of the 40 items, 22 are UNCHANGED
from STARD 2015, 4 are MODIFIED, and 14 are NEW" — that 22 is `40 - 4 - 14`, the item denominator
applied to a 48-row split, where the table itself says 30 (#529). Nothing in the repository reads
that sentence, so the cheapest version of this rule is to not restate in prose a split the table
already carries; when a summary is worth writing anyway, give both denominators.

Per-skill documentation under `docs/skills/` is **generated** from each `skills/<skill-name>/SKILL.md` by `scripts/gen_skill_docs.py` — do not hand-edit those pages (a parallel copy drifts). Improve the `SKILL.md` itself, then run `python3 scripts/gen_skill_docs.py` and commit the regenerated `docs/skills/`. CI runs `gen_skill_docs.py --check` and fails the build if the pages are out of sync.

## Skill Addition Workflow

1. Open an issue describing the workflow, target users, expected artifacts, and safety boundaries.
2. Add a skill under `skills/<skill-name>/` with a `SKILL.md` file, starting from [`docs/SKILL_TEMPLATE.md`](docs/SKILL_TEMPLATE.md).
3. Include `skill.yml`; every skill must ship one ([schema](docs/skill_yml_schema_v2.md)).
4. Keep examples public and anonymized. Use synthetic or public datasets whenever possible.
5. Add focused tests or validation scripts for deterministic behavior.
6. Run the repository validators before opening a pull request.

### Registry consistency (`capabilities.yml` ⇄ `skill.yml`)

`capabilities.yml` adjudicates the *overlapping* domains (each with an `owner`
and `overlaps` list); every skill's `skill.yml` declares its `owner_domain`.
`scripts/validate_capabilities.py --strict` (CI-enforced) asserts four
invariants — run it after adding or moving a skill:

1. **Valid contract** — every `skills/*/skill.yml` is valid YAML with `name`
   equal to its directory and a non-empty `owner_domain`.
2. **Owner agreement** — each declared domain's `owner` is a real skill whose
   `owner_domain` is that domain.
3. **No silent claimant** — a skill whose `owner_domain` is a *declared* domain
   must be that domain's owner or listed in its `overlaps`.
4. **Resolvable references** — every `overlaps` entry and every umbrella member
   resolves to an existing skill / declared domain.

A single-skill domain that needs no adjudication is *not* declared in
`capabilities.yml` — that is intentional, not drift.

## Running the tests

MedSci Skills is guarded by a deterministic test suite that runs in CI on every
push and pull request. The authoritative list of every check is
[`.github/workflows/validate.yml`](.github/workflows/validate.yml); the whole
suite uses synthetic fixtures and needs no private data or network access.

**CI is the gate.** It runs every check on your pull request in about seven minutes, and `main`
accepts a change only after CI has passed on it combined with the latest `main` (a repository
ruleset; repository admins can bypass it). Before you push, run what your change touches:

```bash
pip install -r .github/requirements-ci.txt   # the versions CI pins (Python 3.11)
# Also install pandoc, exiftool and poppler with your OS package manager.
# Render regression tests generate LaTeX with pandoc; CI does not install TeX.

# the tests of the skill you changed (search validate.yml for its name), then:
bash scripts/validate_skills.sh --only <skill-name>
python3 scripts/check_phase_budget.py --strict
python3 scripts/gen_distribution_manifest.py --check   # if you added or edited a shipped file
```

That short list is a convenience, not a gate: if it misses something, CI catches it before the
merge. Copy flags from the workflow, not from memory — several gates exit 0 without `--strict`.

To reproduce the whole CI job locally, for instance to debug a failure the log does not explain,
run the mirror. It parses the step list from validate.yml itself, flags included, so it cannot
drift from a hand-copied subset (`--list` shows the gates, `--only SUBSTR` runs one, `--fail-fast`
stops at the first failure). Expect 15–40 minutes on a laptop.

```bash
scripts/run_ci_mirror.sh
```

Deterministic work additionally ships a self-contained `<feature>_challenge/`
directory — a positive case, a negative control, and a `verify.sh` — so it can be
exercised offline in isolation:

```bash
bash skills/self-review/scripts/check_reported_p_from_counts_challenge/verify.sh
```

New deterministic scripts are expected to add one. Coverage of what already exists
is **partial, and deliberately stated rather than implied**: 57 challenge directories
exist against 93 detectors, and they are named after the feature under test — which
is not always one script — so 34 detectors have a directory bearing their own name.
A pull request that adds a challenge directory for a detector that lacks one is a
welcome contribution on its own. To see which those are:

```bash
for d in skills/*/scripts/{check_,detect_,derive_,verify_refs}*.py; do
  s=$(basename "$d" .py)
  find skills -type d -name "${s}_challenge" | grep -q . || echo "$s"
done
```

A new detector reports its result by the shared convention in
[`docs/detector-conventions.md`](docs/detector-conventions.md), so that a check that could not
run never reads as a clean one. CI (`scripts/check_detector_envelopes.py`) enforces the part that
can be read from source: the `"detector"` key, and `summary.verdict` in `OK` / `MAJOR_CANDIDATE` /
`NOT_ASSESSED`, with existing exceptions grandfathered by name. The summary counts, final-line
wording and exit codes there are the target for new or modified detectors; many existing ones
still differ.

Three ways a detector, or its challenge card, stays green without checking anything. A passing
test does not show that a gate gates: put the defect back and watch the gate fail.

- **An exit-code assertion on a detector that only emits Minor claims.** Under the convention above,
  `--strict` exits 1 only for a Major claim, so such a detector exits 0 whether it fires or not. Its
  `verify.sh` asserts the findings themselves: the claim is present on the positive case and absent
  on the negative control, read from the JSON output or a golden stdout. An exit-code assertion
  tests something only when the positive case produces a Major claim. Keep one defect per fixture
  and assert the named case and the value it carries, not "at least one error".
- **A pattern that matches a name the field already uses.** A short stem chosen for a method or a
  design feature can also be the name of a public dataset, a challenge or a vendor, or sit inside a
  longer everyday word, and a sentence about that other thing then satisfies the criterion. Before
  shipping a pattern, ask what else the token names in the target literature; where it collides,
  require a functional context near it (the verb or noun that makes it the thing you mean) and put
  the colliding sentence in the negative control. Check too that each pattern can fire at all: in a
  raw string `\\b` is a literal backslash followed by `b`, not a word boundary, so a rule written
  that way does not match the text it was meant for and raises no error.
- **A summary that reports coverage the loop did not perform.** A gate that looks each item up in a
  curated map and moves on when there is no entry checks less every time the document gains an
  item, and running it on a package the map already covers never shows this. Print the items no
  rule covered, by name, and never report a skipped item as a pass: each one is its own
  `<CHECK>_NOT_ASSESSED` claim, while a Major from the items that were checked keeps exit 1, and a
  run that assessed nothing reports `NOT_ASSESSED` (exit 2 under `--strict`; see the exit-code table
  in [`docs/detector-conventions.md`](docs/detector-conventions.md)). Build the summary line from
  the loop's own counters, not from a separate count of what the document contains. Where a gate
  depends on a fact about the environment, assert that fact directly, and gate the artifact the
  producer wrote rather than the source it should have used. A failure path never takes the gate's
  pass value.

A green run of `.github/workflows/validate.yml` is required before any release is
cut.

## Pull Request Checklist

- [ ] `bash scripts/validate_skills.sh`
- [ ] `python3 scripts/validate_skill_contracts.py`
- [ ] `python3 scripts/validate_capabilities.py --strict` (skill-registry consistency)
- [ ] `python3 scripts/check_locale_inventory.py` (any new non-English text is justified in `docs/locale_inventory.md`).
- [ ] No private project identifiers, manuscript IDs, collaborator names, patient-level examples, or institution-specific hidden context.
- [ ] No personal absolute paths.
- [ ] New scripts have a short usage example and deterministic expected behavior.
- [ ] Documentation states when the skill should not be used.
- [ ] Public-facing copy is suitable for an open-source repository.
- [ ] **Does this PR change a medical/research claim?** If yes, it needs founder / Clinical-Lead review (see [`MAINTAINERS.md`](MAINTAINERS.md)). Only make such claims **more** cautious, accurate, or clearly scoped — never broader.
- [ ] **Status declared** — is this an *official* (founder-approved, documented, tested), *experimental* (useful but not fully tested), or *community* (external, not founder-validated) contribution?

## PII and Publication Hygiene

MedSci Skills is public. Do not include:

- Private manuscript IDs or study-folder names.
- Unpublished project codes.
- Real collaborator names in examples.
- Patient-level clinical vignettes.
- Screenshots or document metadata with hidden author names.
- Private emails, home-directory paths, or local institution-only paths.

The validator blocklist is intentionally conservative. If it catches a false positive, explain the case in the pull request rather than bypassing the check silently.

**The list above is all literals, and that is its limit.** A 2026-08 audit found the surviving
leaks in prose that contained none of them — the sentence that grounds a rule in a real case,
written specifically enough that a reader could identify the case. Rules here are supposed to be
grounded in things that actually happened, so the fix is never to stop grounding them:

> Keep the grounding, drop the identification.

Read [`docs/grounding_without_identifying.md`](docs/grounding_without_identifying.md) before writing
a block that opens with *Precedent*, *Why this is here*, *Source*, *Motivation*, or *verified
&lt;date&gt;*. Its four questions take under a minute, and the third and fourth ("does the number need
that many digits?", "does the date need the day?") resolve most cases on their own.

Two things it will tell you that are easy to get wrong: a peer review is confidential in **three**
directions — the manuscript, any co-reviewer's report, and the editor's decision — and an author's
own submission history, especially a cascade after a decline elsewhere, is not public either.

CI refuses three things outright, because nothing legitimate here does them: describing a
co-reviewer's report or an editor's decision, a submission ID, or quoted assessment language.
Everything else is *routed*, not judged — `scripts/check_provenance_blocks.py` narrows the repo to
the paragraphs worth a second read and stops there. Deciding on those is a person's job.

### Ship the mechanism, keep the coordinates out

A gate here is expected to say which failure it exists for — a detector validated only against
fixtures authored beside it has no severity, and naming the failure is what gives it any. That is
worth keeping. What does not belong in a public file is the arithmetic identifying **which paper**
the failure happened to.

The blocklist cannot help you here: it matches tokens — names, IDs, paths, emails — and a sentence
naming a word count and a round count contains none of them. It is still the most identifying line
on the page, because that pair of numbers occurs in exactly one manuscript. (Note what this
paragraph does not do: quote one. A rule that illustrates itself with a real example publishes the
example.)

So write the precedent as a **failure pattern**, in the present tense, with the mechanism intact
and the coordinates removed:

| Keep | Drop |
|---|---|
| What goes wrong, and why the obvious check misses it | Word counts, version labels (`v18`, `v2.0.38`), before/after count pairs |
| The study type, when it changes the failure | Effect sizes, p-values, E-values, κ, AUC from a real analysis |
| Which artifacts disagree with which | Round numbers, reviewer counts, dates, journal names |
| The detection move that finds it | An outcome — accepted, rejected, withdrawn, desk-rejected |

Two more places the coordinates travel to, both easy to miss:

- **Test fixtures.** A fixture that reuses a real effect-size pair publishes it. Renumber it — but
  preserve the property the fixture exists to test (a planted arithmetic error must stay wrong),
  and re-run the owning test afterwards to prove the detector still fires.
- **Commit messages and PR bodies.** These are separate storage from the file. A commit that
  removes a line and then quotes it in its own message has published it, and neither is
  editable afterwards. Describe the class, never the string.

## Language Policy

MedSci Skills is **English-canonical**. Write skill mechanics and prose in English so that any
international reader or contributor can understand and adapt them:

- `SKILL.md` body prose, `skill.yml`, code comments, and general reference/template files: **English**.
- Default user-facing prompts and default output templates: **English**, with Korean (or any other
  language) offered as an opt-in `*_ko` variant or via a "communicate in the user's preferred
  language" instruction — not hardcoded as the default.

Non-English text is allowed **only** when it is functional, and then it must be **labeled and
justified**. Permitted categories:

- **Locale data / features** — e.g. the Korean PHI pack in `deidentify`, KNHANES variable labels,
  Korean-PDF rendering references, Korean PII-detection patterns.
- **Locale-jurisdiction modes** — e.g. `grant-builder`'s "Korean Government Grant Mode", where the
  prose is English but real Korean program/artifact terms are preserved.
- **Bilingual `triggers:`** — additive recognition aliases in SKILL.md frontmatter (`metadata.triggers`).
- **Opt-in `*_ko` variants** — a Korean sibling of an English-default file.

Every file containing non-English text must appear in
[`docs/locale_inventory.md`](docs/locale_inventory.md) with a one-line reason. The deterministic
gate `python3 scripts/check_locale_inventory.py` (run in CI) fails if a Korean-bearing file under
`skills/` is missing from that inventory. Note that `validate_skills.sh`'s Korean-prose check is
WARN-only and scans only SKILL.md (skipping code blocks, tables, and blockquotes), so the inventory
— not that warning — is the authoritative allowlist.

## Code Style

- Prefer small, reviewable changes.
- Use deterministic scripts for count checks, citation checks, file manifests, and package audits.
- Keep skill prose procedural and testable.
- Avoid adding broad orchestration behavior when a narrow skill-level check is enough.

## Review Process

Maintainers may ask for:

- A smaller PR split.
- More explicit safety boundaries.
- A public demo or synthetic test case.
- Stronger validator coverage before merge.

For JOSS readiness, contributions should strengthen open-source practice signals: public issues, pull requests, tests, CI, documentation, release notes, and clear contribution pathways.

## Releasing (maintainers)

Before tagging, regenerate the distribution manifest and confirm CI passed on the exact commit you tag.
The release workflow builds the selected tag, compares the actual ZIP/npm payloads to that
checkout and runs the existing privacy scanners on the packaged bytes. npm publication uses
the verified `.tgz`; do not replace it with a fresh directory-based `npm publish`.
After upload, downloaded ZIP bytes and npm file contents/executable modes must match the
verified artifacts. Inspect the `release-verification-vX.Y.Z` workflow artifact for hashes and
coverage; absence of a successful report is not a pass. npm is published through trusted
publishing (no stored token), and skipped npm steps leave that channel unverified. See [SECURITY.md](SECURITY.md#release-integrity--revocation)
for inspection limits and recovery behavior.

**A release is an event, not a commit.** Merge to `main` continuously — that is what `main` is for —
and let the work accumulate into something a person would actually want to read about.

The rule is enforced by `scripts/check_release_cadence.py` (CI):

- **No minimum gap is enforced.** The 14-day wait was removed in 6.1.0; `--min-days N` restores
  one, and the hotfix and pinned-reference notes below then waive it.
- **The release must carry something a user would notice.** Docs, CI and internal changes are fine
  to merge and a poor reason to make a hundred people update; they ride along with the next release
  that has a reason of its own.
- **Exception — a hotfix.** Something already shipped is broken: it will not install, it loses data,
  it is a security problem, or it produced a wrong result that a user may have believed. Those go out
  immediately. Say so, and the gate stands aside:

  ```markdown
  ## [5.20.1] - 2026-07-11

  **Hotfix:** `/orchestrate --e2e` halted at step 3 requiring a DOCX only rendered at step 7,
  so an end-to-end run could not complete.
  ```

- **Exception — a pinned reference.** An external artifact has to cite an exact version: a paper
  reporting a measurement taken against this toolkit, for instance. A git SHA is a worse coordinate
  for a reader trying to reproduce that number than a release is, so waiting would not serve the
  thing the waiting period protects. Name the artifact — the gate prints it, so an unjustified use
  is visible in the CI log of the release that used it — and note that this waives the **wait**, not
  the **substance**: a version worth citing is a version worth updating to.

  ```markdown
  **Pinned reference:** the held-out validation study must report the exact version it measured.
  ```

### Why this is a gate and not a preference

In the 37 days to 2026-07-13 this repository cut **42 releases** — a median gap of **zero days**,
three of them on one afternoon. That was not merely untidy:

1. **The release stopped meaning anything.** Someone who sees forty-nine releases does not read a
   changelog; they wonder whether the project is stable. A version number that changes daily is a
   commit log with extra ceremony, and it stops being usable as a coordinate — *"which version were
   you on?"* has no answer when there were four that week.

2. **It destroyed our own adoption signal.** Every release attracts a handful of automated asset
   downloads (mirrors, scanners, crawlers), so `release_downloads` grows with the number of
   **releases**, not the number of **users**. Across that window the cumulative total doubled while
   per-release downloads collapsed from **32 to 5** — and the cumulative total was about to be cited
   as evidence of adoption. **Cadence is a measurement decision, not only a shipping one.**

## Code of Conduct

This project follows its [Code of Conduct](CODE_OF_CONDUCT.md), which adopts the Contributor Covenant. By participating, you agree to uphold it.
