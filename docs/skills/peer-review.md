<!-- AUTO-GENERATED from skills/peer-review/SKILL.md by scripts/gen_skill_docs.py. Do not edit by hand. -->

# peer-review

> Use when reviewing someone else's manuscript for a journal, such as after a review invitation or for a revised R1/R2 version. Drafts a structured, constructive review in the journal's format. Never for your own manuscript; that is /self-review.

**Invoke:** `/peer-review`

## When to use

`peer-review` activates on requests such as: peer review, manuscript review, review paper, reviewer comments, 리뷰, 논문 리뷰, review invitation, journal review.

## Quality Card

**Purpose** — Draft a structured peer-review for a journal-assigned manuscript following the MedSci peer-review guideline (v2.5), with journal-specific formatting.

**Safety boundaries**

- Reviews assigned external manuscripts only; never edits the user's own manuscript.
- References are not generated from memory.

**Known limitations**

- A review is one reviewer's judgement, not an editorial decision.
- No standalone demo; quality depends on the manuscript supplied.
- The injection scan flags text hidden by colour against the background under the span, size, position, render mode, zero opacity (partial opacity counts as drawn), metadata, or an opaque shape drawn over it (the page render shows too few of its glyphs). The local background is used only where the span's box has one flat colour; over an image or gradient the page background is used, and text covered by an image, a gradient or a shape in the text's own colour still reads as drawn. Text hidden by a clip path on the page is not read. Text outside the page box that carries no other hide signal is informational when it is a figure/table label or when the off-page text of its page has no letter (judged per page), HIGH otherwise. A phrase in visible prose is flagged for a human, not auto-removed.

**Validation**

- `confirm the draft addresses each section against the guideline rubric`
- `python3 scripts/check_domain_probe_sync.py --strict`
- `python3 scripts/scan_pdf_layers.py <manuscript.pdf> | python3 scripts/check_pdf_injection.py - --strict  # hidden-text / prompt-injection guard (extractor needs PyMuPDF)`
- `bash scripts/check_pdf_injection_challenge/verify.sh  # deterministic, network-free, PyMuPDF-free`

**Evidence** — `ci_validator`

## Bundled resources

**References** (`skills/peer-review/references/`):

- `aczel_2021_reviewer2_patterns.md`
- `arithmetic_and_completeness.md`
- `domain-probes/` (23 files)
- `exemplar_reviews/` (10 files)
- `narrative_review_audit.md`
- `review_draft_template.md`
- `reviewer_calibration/` (3 files)
- `reviewer_profiles/` (6 files)

**Scripts** (`skills/peer-review/scripts/`):

- `check_pdf_injection.py`
- `check_pdf_injection_challenge/` (62 files)
- `check_review_boxes.py`
- `check_review_length.py`
- `check_review_request_types.py`
- `check_review_request_types_challenge/` (31 files)
- `check_self_improvement_claims.py`
- `scan_pdf_layers.py`

## Source

Canonical definition: [`skills/peer-review/SKILL.md`](../../skills/peer-review/SKILL.md)

---

*Part of [MedSci Skills](../../README.md) — Claude Code skills for the medical research lifecycle. This page is generated from the skill's `SKILL.md`; edit that file and re-run `scripts/gen_skill_docs.py`.*
