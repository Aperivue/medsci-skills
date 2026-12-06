# Critic Rubric — Flow Diagrams

Apply this rubric when the generated figure is a flow diagram: STARD,
CONSORT, PRISMA, or pipeline/methods. The Claude session should Read the
rendered PNG plus any available exemplars from
`references/exemplar_diagrams/{stard|consort|prisma|pipeline}/`, then mark
each item below as **PASS / PARTIAL / FAIL** with a one-line justification.

After scoring, produce a concrete list of source edits (D2 code changes,
node label fixes, count corrections) that would resolve every FAIL or
PARTIAL item. Return the scored rubric + edit list to the user.

---

## A. Structural integrity

1. **Box overlap** — No two boxes or text labels overlap. Arrows do not cross
   through node text.
2. **Readable edges** — Every edge has a clear source and target; direction is
   unambiguous; no dangling arrows.
3. **Hierarchy preserved** — Vertical or horizontal flow reads in a single
   dominant direction; upstream nodes appear before downstream ones.
4. **Alignment** — Peer nodes at the same logical level are aligned
   (baseline or center).
5. **Whitespace** — No excessive vertical gap (>2× box height) between
   sequential steps. No cramped collisions at decision points.

## B. Required elements (per figure type)

### STARD flow (diagnostic accuracy)
- Enrollment count (consecutive vs. random, eligible n)
- Included n (with inclusion criteria applied)
- Excluded n with itemized reasons
- Index test performed (n analyzed)
- Reference standard performed (n analyzed)
- Final analysis cohort (n with both tests)

### CONSORT flow (RCT)
- **Enrollment** section: Assessed for eligibility (n), Excluded (n with
  reasons: did not meet criteria, declined, other)
- **Allocation** section: Randomized (n), Allocated to each arm (n received /
  n did not receive intervention)
- **Follow-up** section: Lost to follow-up (n, reasons), Discontinued (n,
  reasons) per arm
- **Analysis** section: Analyzed (n), Excluded from analysis (n, reasons)
  per arm

### PRISMA 2020 flow (systematic review)
- Records identified from databases and from registers (n each; per source where feasible)
- Records removed before screening, n for each of: duplicates, marked ineligible by automation tools, other reasons
- Records screened (n) → Records excluded (n); if automation tools excluded records during
  screening, show human and tool exclusions separately
- Reports sought for retrieval (n) → Reports not retrieved (n)
- Reports assessed for eligibility (n) → Reports excluded with reasons (n, reason categories)
- If other methods were used (websites, organisations, citation searching): a separate branch
  from records identified through reports sought, not retrieved, assessed and excluded,
  joining the main branch only at inclusion. Registers belong with databases, not here.
- Studies included in review (n) / Reports of included studies (n)

### Pipeline / methods
- Input data block clearly named (modality, cohort)
- Preprocessing steps in sequence (resampling, normalization, augmentation)
- Model / algorithm block with name or architecture
- Output / task block (segmentation, classification, regression)
- Evaluation metric block where applicable

## C. Numerical consistency

6. **Arithmetic balance** — At each branching node, `in = out + excluded`.
   Verify every subtraction explicitly. Flag any mismatch.
7. **Column totals consistent** — For parallel arms (CONSORT), arm totals
   sum to the randomized total at every stage.
8. **No duplicate counts** — A participant should not appear in two leaf
   nodes unless the diagram explicitly models this.
9. **Manuscript consistency** — Numbers in the diagram match the
   corresponding text in Methods/Results (apply the [VERIFY-CSV] rule —
   every count should trace to a CSV cell or source query).

## D. Typography and accessibility

10. **Font size ≥ 18pt** at the compact-recipe render dimensions (main boxes
    ≥ 20pt, exclusion boxes ≥ 18pt, italic notes ≥ 17pt). Check against the
    `critic_figure.py` OCR min-height flag.
11. **No truncated text** — No box shows clipped text ("Assessed for eli...").
    OCR coverage check (source_word_coverage ≥ 0.95).
12. **Consistent casing** — Sentence case everywhere, or Title Case
    everywhere — not mixed.
13. **Wong palette or neutral only** — Fill colors drawn from the Wong
    colorblind-safe set plus whites/light grays. No red-green only
    distinctions.
14. **Grayscale-safe** — Conversion to grayscale preserves all distinctions
    between box categories (intent vs. exclusion vs. outcome).

## E. Publication readiness

15. **Vector format available** — Both PNG (for DOCX embedding) and PDF
    (for journal submission) were produced. If PDF missing, flag.
16. **Dimensions match journal spec** — Width matches the target journal's
    single-column or double-column specification (±0.3 in). Place the
    diagram at the venue's actual column width and read the type and the
    connectors there.
17. **DPI meets spec** — ≥600 DPI for line-art submissions, ≥300 DPI for
    halftone.
18. **Policy compliance** — Tool is D2 or a permitted auto-layout engine,
    not matplotlib FancyBboxPatch and not Mermaid. (Mermaid is forbidden
    in papers per the project's figure-toolchain policy.)

## F. Exemplar comparison (if exemplars exist for this type)

19. **Hierarchy depth** matches one of the exemplars within ±1 level.
20. **Typographic weight** — Main step labels are visually heavier
    (bold/larger) than parenthetical / exclusion labels, as in the
    exemplars.
21. **Emphasis placement** — Key cohort counts (final analysis n, primary
    outcome n) are visually emphasized (thicker stroke, larger font, or
    fill distinction), consistent with exemplar conventions.

## G. Communication-first checks (added v1.1.0)

These checks operationalize `references/design_principles.md` (Nature Hum
Behav 2026) and `references/flow_diagram_lessons.md`. Apply when the
diagram will be circulated to senior co-authors or submitted to a peer-
reviewed venue.

22. **Cognitive load** — Each column has ≤7 boxes; each diagram uses ≤3
    distinct shapes (e.g., rectangle / rounded rectangle / note) and ≤3
    fill colors. If the count is exceeded, fold detail into supplementary
    or split into a multi-panel figure.
23. **Key-message visibility** — The analytic cohort (final n included in
    primary analysis) is visually emphasized via thicker stroke
    (`penwidth ≥ 1.8`), distinct fill, or larger font, so the reader's
    eye lands on it within 2 seconds.
24. **Official-template fidelity** (when applicable) — Layout matches the
    canonical PRISMA 2020 / CONSORT 2010 / STARD 2015 / STROBE template
    used by the corresponding statement group. Custom layouts are
    acceptable for exploratory drafts but must be replaced before
    circulation. (See `flow_diagram_lessons.md` Lesson 1.)
25. **Exclusion-box geometry** — Exclusion side-boxes are rectangles (not
    `shape: note` / "dog-ear" style) when the diagram aims to match
    PRISMA / CONSORT canonical look. Bullets within exclusion boxes are
    left-aligned (Graphviz `\l`, not `\n`).
26. **Frozen-version sync** — The figure file path includes the manuscript
    version (`figures/v{N}/figure_1.pdf`) and the value of `v{N}` matches
    the current manuscript version. Edits after circulation must branch
    to `v{N+1}/`, never overwrite `v{N}/`. (See `flow_diagram_lessons.md`
    Lesson 5.)

---

## Scoring output format

```
## Critic report (flow diagram, round T)

| Item | Score | Note |
|------|-------|------|
| A.1 Box overlap | PASS | — |
| A.2 Readable edges | PASS | — |
| ...
| C.6 Arithmetic balance | FAIL | Enrollment 500 ≠ Included 420 + Excluded 85 (off by 5) |
| ...

### Required edits before next render
1. Correct Excluded count in node X from 85 to 80.
2. Increase font-size of "Analysis" subsection header from 18 to 22.
3. ...

### Overall verdict
[ ] PASS — ready for manuscript
[ ] REFINE — items above must be fixed before next round
```

Record `critic_pass: yes | partial | no` and `refine_rounds: N` in the
`_figure_manifest.md` for this figure after the final round.

---

## Credits

The Critic Loop (SKILL.md Step 4b) is inspired by PaperBanana (Zhu et al., *Automating
Academic Illustration for AI Scientists*, arXiv:2601.23265, 2025) and by prior self-refinement
research — Self-Refine (Madaan et al., 2023), Reflexion (Shinn et al., 2023), and Constitutional
AI (Anthropic, 2022). This is a clean-room reconstruction specialized for medical publication
figures (STARD / CONSORT / PRISMA, journal-specific specs, Wong colorblind palette). No code,
prompts, or configurations are derived from PaperBanana's repository.
