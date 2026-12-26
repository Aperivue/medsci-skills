# npj Digital Medicine

## Journal Identity

- **Full name**: npj Digital Medicine
- **Abbreviation**: npj Digit. Med.
- **Publisher**: Nature Portfolio (Springer Nature)
- **ISSN**: 2398-6352 (online)
- **Frequency**: Continuous (online only)
- **Impact Factor**: High-impact digital health journal
- **Open Access**: Yes (CC BY 4.0 or CC BY-NC-ND 4.0)
- **APC**: ~EUR 2,490 (check current rates)

## Manuscript Types and Word Limits

| Type | Abstract | Manuscript Body | References | Notes |
|------|----------|----------------|------------|-------|
| Article | Unstructured, ≤ 150 words | No strict limit (concise recommended) | ~60 (not strictly enforced) | Primary research; systematic reviews, scoping reviews and meta-analyses are submitted as Articles |
| Review | Unstructured, ≤ 70 words | ~3,000-4,000 | ~60 (not strictly enforced) | Narrative reviews |
| Brief Communication | Unstructured, ≤ 70 words | 1,000-1,500 (excluding abstract, Methods, references, legends) | ~20 | |
| Perspective | Unstructured, ≤ 70 words | ≤ 3,000 | ~70 (not strictly enforced) | |
| Comment | Unstructured, ≤ 70 words | ~1,000-2,000 | ≤ 25 | |
| Matters Arising | Unstructured, ≤ 70 words | ≤ 1,200 | 15 | No APC; on npj Digit. Med. papers only |

## Abstract Format

Unstructured: a single paragraph with no subheadings, up to 150 words for an Article (70 words for other content types).

## Keywords

Not explicitly required in guidelines.

## Required Sections

Nature-style order (Methods after Discussion):
1. **Introduction**
2. **Results**
3. **Discussion**
4. **Methods** (placed after Discussion)
5. **Data Availability Statement**
6. **Code Availability Statement** (if custom code used)
7. **Acknowledgements** (including funding)
8. **Author Contributions** (CRediT recommended)
9. **Competing Interests** (mandatory, even if none)
10. **References**
11. **Figure Legends** (after References)
12. **Tables** (at end)

## Citation Style

- Nature referencing style (numbered, square brackets)
- Numbered sequentially in order of appearance
- More than 5 authors: first author only, then "et al."
- Journal names: italicized, abbreviated with full stops
- Volume numbers: **bold**
- URLs: cited parenthetically in text, not in reference list
- Example: `Schott, D. H., Collins, R. N. & Bretscher, A. Secretory vesicle transport velocity... *J. Cell Biol.* **156**, 35-39 (2002).`

## Reporting Guidelines

| Study Type | Required Checklist |
|------------|-------------------|
| Randomized trials | CONSORT |
| Systematic reviews | PRISMA |
| Observational studies | STROBE |
| Diagnostic/prognostic | STARD, TRIPOD |
| AI diagnostic accuracy | STARD-AI |
| AI intervention trial | CONSORT-AI |
| AI prediction model | TRIPOD+AI |
| Qualitative research | COREQ or SRQR |
| Case reports | CARE |

Nature Portfolio Reporting Summary required with revised manuscript.

## Portal Mechanics

Facts about the submission system itself, recorded at first submission. These are not author
guidelines — they are what the portal does, and several of them are stated only on the
submission form. Read by `/sync-submission` `check_portal_mirror.py`.

- **Submission system**: SNAPP (Springer Nature Article Processing Platform)
- **Fields that REPLACE the manuscript**: Author Contributions · Competing Interests · Data Availability · Acknowledgements

  The form says so at each of them: *"This replaces any statement written within the manuscript
  and is the one that we will publish."* The manuscript file is the copy reviewers read; the
  portal box is the copy the world gets. Paste the manuscript section verbatim — do not
  re-compose it, which is how a co-first-authorship sentence and a "the funder had no role"
  sentence each came one click from vanishing.
- **No equal-contribution checkbox**: co-first authorship survives only if it is typed into the
  Author Contributions box. A † footnote on the title page does not reach the published record.
- **Code Availability has no dedicated field**: append it to the Data Availability text, so that
  the portal answer matches the separate Data Availability and Code Availability statements in
  the manuscript (see Technical-check returns). `check_portal_mirror.py` compares only the
  fields declared on the line above, so it passes when the portal Data Availability box lacks
  the code statement; confirm by hand that the code statement is in that portal field.
- **Research funding is structured** (funder + grant ID) with nowhere for a role disclaimer, so
  "The funder had no role in study design…" must live in the Acknowledgements box.
- **Accepted figure formats**: `.jpeg`, `.tiff`, `.eps` — **`.png` is not offered**. Line art and
  text-bearing figures should go as TIFF + LZW, flattened onto white (a surviving alpha channel
  prints black). `.eps` is offered, but a vector figure file has been returned because it did not
  open; a raster TIFF or JPEG that opens at the stated resolution is the safer upload.
- **Cover letter is a file upload** (PDF), not a paste field.
- **Figure embedding**: figures are uploaded separately; embedding them in the manuscript file
  as well produces a compiled review PDF with every figure twice.
- **Known auto-extraction losses**: title and abstract come through exactly, but the affiliation
  parser silently drops intermediate levels (e.g. a college inside a university). Check author
  affiliations against the manuscript one by one; do not trust the extracted values.

### Technical-check returns

Items the editorial office returned at the technical check before review. Each line names the
stage it applies to: an item marked revision (the response letter, the marked-up file) is not
asked of an initial submission. Each line was seen in an editorial-office message and is not yet
traced to the journal's own pages, so each carries `[TODO: verify at journal site]` until it is.
The year of each return is not recorded.

- Response letter: holds the point-by-point replies to the reviewers and nothing else (revision; editorial-office message) [TODO: verify at journal site]
- Revised files: a clean manuscript with no coloured or highlighted text, plus a separate marked-up file (revision; editorial-office message) [TODO: verify at journal site]
- Affiliations: numbered in author order, each with city and country; no job titles or degrees (both; editorial-office message) [TODO: verify at journal site]
- Title: within the journal's title length limit, without punctuation, and identical to the title entered in the submission system (both; editorial-office message) [TODO: verify at journal site]
- Headings: only primary-level headings; secondary subheadings become bold run-in labels at the start of the paragraph (both; editorial-office message) [TODO: verify at journal site]
- Statements: the journal's standard competing-interests wording and a statement that all authors approved the manuscript (both; editorial-office message) [TODO: verify at journal site]
- Ethics: the ethics approval number stated in Methods (both; editorial-office message) [TODO: verify at journal site]
- No "Title page" heading in the manuscript file (both; editorial-office message) [TODO: verify at journal site]
- Figure files: no embedded figure titles or panel captions; legends stay in the manuscript after References (both; editorial-office message) [TODO: verify at journal site]
- Figures: originality, or permission for reused material, stated in the cover letter (both; editorial-office message) [TODO: verify at journal site]
- Boxes: up to 300 words, each with a short title (both; editorial-office message) [TODO: verify at journal site]
- Availability: Data Availability and Code Availability as separate statements whose content matches the answer given in the portal (both; editorial-office message) [TODO: verify at journal site]
- Raster figure files must open at the resolution stated for them (both; editorial-office message) [TODO: verify at journal site]
- Generated images that are the study material: name the generator and its version. This does not lift the Springer Nature ban on AI-generated images as illustrations (both; editorial-office message) [TODO: verify at journal site]
- Funding: two returns gave opposite instructions on whether funding goes in a separate Funding section or in Acknowledgements; which of the two is later is not recorded; confirm with the editorial office for the current round (both; editorial-office messages) [TODO: verify at journal site]

## Special Notes

- **Initial submission formatting is relaxed** in the guidelines, but the technical check before review still returns the items listed under Technical-check returns; before each upload, meet the items whose stage covers it (an initial submission needs only the items marked both).
- **Methods section after Discussion** (Nature family convention, not standard IMRAD).
- **No Supplementary Methods allowed**: all methods must be in main manuscript.
- **Single-blind peer review**; typical first decision ~4-6 weeks; desk reject rate ~50%+.
- **ORCID required** for corresponding author before final submission.
- **Data Availability and Code Availability** statements mandatory, as two separate statements (see Technical-check returns).
- **LLM/AI policy**: LLMs cannot be authors; document use in Methods section.
- **Figures**: 300 dpi minimum; panel labels lowercase bold (a, b, c); colorblind-accessible palettes required (avoid red/green).
- **Supplementary Information**: single merged PDF; large tables as separate "Supplementary Data" files.
- **Preprints** encouraged and do not compromise novelty.
- **Manuscript transfer service**: rejected papers can transfer to other Nature Portfolio journals with referee reports.
- **Statistics section mandatory**: must include test name, n, alpha level, one-tailed vs two-tailed, exact P values.

- **AI-use disclosure placement**: Methods
  <!-- machine-read by /self-review check_classical_style.py --profile; source: the profile's own AI policy line: "document use in Methods section" -->
