# Journal Profile Policy

This document defines what a profile must satisfy to live in the public profile library
(`skills/find-journal/references/journal_profiles/` and the matching `write-paper`
directory) versus the user-local private library (`$HOME/.claude/private-journal-profiles/`).

## Why two tiers

The public library ships with the skill and is consumed by every user. A profile that
misrepresents a journal's author guidelines — wrong ISSN, wrong article types, wrong AI
policy wording — propagates that error to every downstream researcher. The private tier
exists so a single user can keep working notes and personal-use profiles without polluting
the shared library.

## The verification bar (public library)

Every public profile must meet **all** of the following. No exceptions. A default appears
only where the journal states nothing, and only under a `[TODO: verify at journal site]`
marker (item 3 below). Item 4 is the one carve-out, for Portal Mechanics lines.

### Source discipline

1. The journal's homepage was opened directly (not inferred from a sibling journal).
2. The journal's Author Guidelines page was opened directly, or equivalent authoritative
   sections were pasted into the session by the maintainer.
3. Every line of the profile cites or is traceable to content on (1) or (2). Plausible
   inference from adjacent journals is not acceptable, even when the journals are in the
   same publisher family. The one exception is a value (1) and (2) do not state: it is
   either left out or marked `[TODO: verify at journal site]`, including the
   statistical-reporting defaults `/add-journal` supplies, so it is never read as a
   journal requirement.
4. Carve-out for the optional `## Portal Mechanics` section of a write-paper profile and its
   `### Technical-check returns` list: these lines record what the submission system or the
   editorial office actually did, so they come from an actual submission, each with its
   source class (journal page or editorial-office message). A Technical-check return also
   names the stage it applies to (initial submission, revision, or both) and the year when
   known; it is dated to the year, not to the `YYYY-MM` used for a profile's verification date
   below, because only its age class matters. A line not yet traced to the journal's own
   pages stays in the private profile or carries the literal marker
   `[TODO: verify at journal site]`. The `Fields that REPLACE the manuscript:` line holds bare
   field names only (a script parses it); its source note goes on a separate line.

### Field-level checks

- `Publisher` — transcribed from the journal's own masthead / about page.
- `ISSN (print/online)` — transcribed from the journal's own masthead or ISSN Portal
  (portal.issn.org) entry for that exact journal.
- `Homepage` and `Author guidelines` URLs — both return 200 OK when the profile is
  written. If the guidelines page is 403/login-gated, either paste the accessible
  sections or defer to the private tier.
- `Article Types Accepted` — listed in the journal's own submission/instructions page.
  No "typical for this publisher family" article types.
- `AI policy` sentence — transcribed from the journal's or publisher's AI policy page.
  Family-level defaults (e.g., "follows AHA policy aligned with ICMJE") are only
  acceptable if the journal's own page links to or repeats that family policy; they are
  not a substitute for checking.
- `Special Notes` — any "Choose X over Y" decision rule must be defensible from what the
  two journals' own scope statements say, not from general reputation.
- `Acceptance Signals` (optional block) — every line (selectivity band, desk-reject
  triggers, design expectations, study-type tolerance, review process, cascade/transfer)
  must be **generic and traceable to the journal's own public guidance**. Editor-decision
  patterns learned from confidential peer review (COPE) are **not permitted in a public
  profile**; abstracted editor-bar notes belong only in the user-local private overlay
  (`$HOME/.claude/private-journal-profiles/find-journal/`). Selectivity is expressed as a
  qualitative band, never a fabricated acceptance percentage.

### Claims of absence

Writing "the journal does not state X", or asking for a value to be removed because the
cited page lacks it, needs more evidence than confirming a value that is there. An empty
search means no match in the searchable text.

1. For a numeric value, search the digits (`40`) and the number words (`forty`).
2. For any value, search the noun (`references`, `figures`, `AI`) and read the body, tables,
   footnotes and linked instructions for that article type.

Record the result as "not found in <the documents and sections checked>", never "not
stated"; tables that are images, collapsed sections and unopened attachments are recorded
as not checked. Compare a sentence a contributor quotes against the page yourself.

### Proof of verification

Profile authors or maintainers should keep a brief evidence note — either a 1-line
comment at the bottom of the profile, a PR description, or a commit message — stating
which pages were opened and on what date. This lets future audits check whether a profile
has drifted. Inside the profile text, give that date at month precision (`YYYY-MM`); the
exact date, URL and section checked go in the PR description.

## Single entry point for profile creation

Profiles are added and edited through the `/add-journal` skill. Ad-hoc profile creation
(spawning a research agent, writing freehand, copying from another profile) is not
permitted for the public library because it bypasses the skill's built-in 403 handling,
TODO-marking, and anti-hallucination rules.

For one-off personal profiles a user is welcome to write freehand into the private tier,
but the same source-discipline principles apply — infer less, verify more.

## Promotion checklist (private → public)

Before moving a profile from your local private profiles directory (outside this
repo) into `skills/*/references/journal_profiles/`, confirm each item:

- [ ] Journal homepage fetched successfully today and opened manually.
- [ ] Author guidelines page fetched successfully today and opened manually.
- [ ] ISSN cross-checked against portal.issn.org entry for the exact journal name.
- [ ] Publisher name transcribed from the journal's masthead, not inferred.
- [ ] Article types list present on the journal's own page — no family inference.
- [ ] AI policy sentence transcribed from the journal's or publisher's policy page — no
      sibling-journal copy-paste.
- [ ] "Choose X over Y" decision rule defensible from each journal's own scope text.
- [ ] Any `Acceptance Signals` lines are generic and traceable to the journal's own public
      guidance — no confidential editor-corpus content, no fabricated acceptance %.
- [ ] Every remaining `[TODO: verify at journal site]` marks a value the journal's public
      pages do not state (for example an Impact Factor, or a statistical-reporting rule).
      A value the pages do state is transcribed, not left as a TODO. Defaults that
      `/add-journal` supplies where the journal is silent stay marked, so they are never
      read as journal requirements. An untraced Portal Mechanics or Technical-check line
      that carries its source class may keep the marker (item 4).
- [ ] Commit message records which pages were opened and on what date.

Only after all items pass does `git mv` from private to public become appropriate.

## Demotion (public → private)

If an existing public profile is found to fail this bar, either:

1. Fix it in place and commit the correction with evidence, or
2. Demote it back to the private tier with `git mv` and a commit message recording why.

Silently leaving a questionable profile in the public library is not an option.
