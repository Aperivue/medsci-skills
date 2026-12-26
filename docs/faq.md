# Frequently asked questions

Plain answers for researchers deciding whether MedSci Skills fits their work.
Korean: [자주 묻는 질문](../README.ko.md#자주-묻는-질문).

## What is MedSci Skills?

MedSci Skills is an open-source Agent Skills collection (Claude Code, Codex, Cursor, GitHub Copilot) for **clinical
manuscript preparation**. It helps physician-researchers and biomedical
investigators move from literature search, study design, statistics, and figures to
reporting-guideline checks, reference checks, numerical-consistency
checks, and responses to reviewers. The agent drafts; separate scripts recompute or
look up the things that can be checked that way.

## Who should use it?

Physician-researchers, biomedical investigators, and research teams writing
clinical, diagnostic-accuracy, observational, or systematic-review/meta-analysis
manuscripts — especially in radiology and medical AI, where the bundled reporting
guidelines and journal profiles are deepest.

## Is MedSci Skills a "medical writing AI"? Does it replace human authors?

No. It is workflow tooling with deterministic checks, not an autonomous author. It
**does not replace** authors, statisticians, reviewers, IRBs, or journal
requirements, and every output **requires human-expert verification**. Its goal is
to make manuscripts more auditable and reproducible and to reduce common
preparation errors — not to write the paper for you.

## Is it clinically validated? Is it a clinical/diagnostic tool?

No. MedSci Skills is **not** a clinical-decision-support or diagnostic tool and
makes no clinical-validation claim about itself. It supports manuscript and research
**workflow** only (see [`SECURITY.md`](../SECURITY.md) for the scope boundary).

## How do I check a manuscript against STROBE, CONSORT, PRISMA or STARD?

Run `/check-reporting` and give it the manuscript. It bundles a set of EQUATOR-network reporting checklists and risk-of-bias /
appraisal tools (STROBE, CONSORT and CONSORT-AI, STARD and STARD-AI, PRISMA and
PRISMA-DTA, TRIPOD and TRIPOD+AI, QUADAS-2, RoB 2, ROBINS-I, AMSTAR 2, and more) and
audits a manuscript item by item, marking each PRESENT, PARTIAL, MISSING or N/A. The
result is a working audit, not the official checklist you upload to the journal. The authoritative current count is in
[`metadata/catalog_counts.json`](../metadata/catalog_counts.json); the full list is on the
[`check-reporting` reference page](skills/check-reporting.md).

## How do I check whether references written by ChatGPT or another AI are real?

Run `/verify-refs` on the manuscript or bibliography (`.md`, `.docx`, `.bib`, `.txt` or
`.tsv`). It looks each reference up in PubMed, CrossRef and OpenAlex, compares the authors,
and marks it OK, MISMATCH, UNVERIFIED or FABRICATED. UNVERIFIED means the lookup could
not confirm it, not that it is fake, so check those by hand. An OK shows that the paper exists, not that it
supports your sentence. The skill reports and never edits your references.

## Can it find numbers in a manuscript that do not add up?

Yes. Deterministic detectors check numerical and cohort arithmetic, pooled-estimate
consistency, and cross-artifact drift across the manuscript, tables, figures, and
submission package. These are part of the **MedSci-Audit** detector layer
(see [`MEDSCI_AUDIT.md`](../MEDSCI_AUDIT.md)).

## Can I trust what the checks report?

Not without looking. Some alerts are false alarms, and a clean run means only that these
checks found nothing. In the [NHANES demo](../demo/03_nhanes_obesity/qc/self_review.md) one
alert was a real error and others were dismissed as false alarms. Which detectors have been
formally evaluated is listed in [`MEDSCI_AUDIT.md`](../MEDSCI_AUDIT.md).

## Is it free, and do I need to program?

The skills are free and open source under the MIT licence (see [`LICENSE`](../LICENSE)). Some
bundled guideline templates, citation styles and checklist summaries keep their own terms,
including CC BY-NC, which restricts commercial use;
[`THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md) lists them. The agent that runs them, such as Claude Code or
Codex, has its own pricing. A [double-click installer](install.md#classroom-installer-no-terminal)
needs no terminal, and you can ask in plain language. Statistics run as Python or R code, so
someone able to judge the analysis should review it.

## How is it different from a general AI writing assistant?

A general assistant drafts prose. MedSci Skills adds the clinical-submission layer a
generic tool lacks: reporting-guideline audits, reference verification, numerical /
cross-artifact consistency gates, journal-specific profiles, and ICMJE/IRB form
support — deterministic checks that run before a reviewer sees the manuscript.

## How is it different from a general "AI scientist" agent?

It is intentionally narrow. It does not span chemistry, drug discovery, or bench
biology, and it is not an autonomous research agent. It is one physician-researcher's
clinical-manuscript pipeline with integrity gates (see
[`ROADMAP.md`](../ROADMAP.md) for the scope boundary).

## Why is my slash command `/medsci-analysis:analyze-stats` instead of `/analyze-stats`?

Because the install path decides the name. Skills installed **as a plugin** are prefixed
with their plugin's name; skills installed into the **skills folder** (`npx medsci-skills
install`, `gh skill install`, the classroom installer, or `installers/install.py`) are
invoked bare. Both run the same skill. See
[common setup issues](setup/common-issues.md#11-a-skills-slash-command-is-longer-than-the-docs-show-or-a-plain-prompt-starts-no-skill)
for how to switch, and what to do when a plain-language request starts no skill at all.

## How widely adopted is it?

It has **early community adoption signals** (stars, forks, and preprints that cite the methods paper) for
a niche biomedical-workflow repository — not widespread adoption. The honest,
continuously updated record is in [`IMPACT.md`](../IMPACT.md).

## How do I cite MedSci Skills?

Use [`CITATION.cff`](../CITATION.cff) or the archived Zenodo DOI listed in the
[README](../README.md), with the version you used. The design is described in the preprint
[arXiv:2606.09500](https://arxiv.org/abs/2606.09500).
