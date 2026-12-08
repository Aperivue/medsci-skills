# Radiology: Artificial Intelligence (RYAI)

## Journal Identity

- **Full name**: Radiology: Artificial Intelligence
- **Abbreviation**: Radiol Artif Intell
- **Publisher**: Radiological Society of North America (RSNA)
- **ISSN**: 2638-6100
- **Frequency**: Bimonthly
- **Impact Factor**: ~8.1 (2024)

## Manuscript Types and Word Limits

| Type | Abstract | Manuscript Body | Figures | Tables | References |
|------|----------|----------------|---------|--------|------------|
| Original Research | Structured, ≤ 250 | 3,000 | 6 | 4 | 35 |
| Technical Developments | Structured, ≤ 250 | 2,000 | 6 | 2 | 25 |
| AI in Brief | Unstructured, ≤ 200 | 1,500 | 4 figures and tables in total | — | 20 |
| Review Article | Unstructured, ≤ 200 | 3,000 | 6 | 4 | 50 |
| Letter to the Editor | none | 350 | 0 | 0 | 5 |

Word counts run from the Introduction to the Discussion (Conclusion for Reviews).

## Abstract Format

Structured with four headings:
1. **Purpose**
2. **Materials and Methods**
3. **Results**
4. **Conclusion**

Maximum 250 words. Must be self-contained.

## Citation Style

- Vancouver (numbered) style.
- Numbered sequentially in order of first appearance in text.
- Use superscript numbers in the manuscript body.
- Format: Author(s). Title. Journal Abbreviation. Year;Vol(Issue):Pages.
- List all authors if 6 or fewer; if 7+, list first 3 followed by "et al."

## Keywords

- 3-5 keywords required.
- MeSH terms preferred.
- Listed alphabetically.

## Required Elements

### For All Manuscripts
- **Title page**: title, short title (50 chars), authors with affiliations, corresponding author, word count, number of figures/tables/references.
- **Key Points**: No AJR-style Key Points list, but a one-sentence summary statement has been required at the technical check (see Portal Mechanics, Technical-check returns).
- **Data Availability Statement**: Required. Must specify whether data and code are available and under what conditions.
- **Author Contributions**: CRediT taxonomy required.
- **Conflict of Interest Disclosures**: Required for all authors.
- **Funding**: Grant numbers and funding sources.

### For AI Studies (Mandatory)
- **CLAIM Checklist**: Must be completed and submitted as supplemental material for any study involving AI/ML in medical imaging.
- **AI Disclosure in Methods**: Must describe any use of AI tools in the research process (data collection, analysis, writing assistance). Specific tools and versions must be named.
- **AI Disclosure in Acknowledgments**: Must acknowledge AI writing assistance if used, specifying the tool and its role.
- **Code Availability**: Strongly encouraged. GitHub repository or equivalent.
- **Model Card**: Encouraged for studies introducing new AI models.

## Reporting Guidelines

Match study type to required checklist:

| Study Type | Required Checklist |
|------------|-------------------|
| Diagnostic accuracy (AI) | STARD-AI |
| Prediction model | TRIPOD+AI |
| Any AI study in imaging | CLAIM 2024 |
| Randomized trial with AI | CONSORT-AI |
| Systematic review of AI | PRISMA 2020 |

Multiple checklists may apply (e.g., CLAIM + STARD-AI for a diagnostic AI study).

## Supplemental Materials

- Strongly encouraged.
- Can include additional tables, figures, methods details, code.
- Supplemental material is peer-reviewed.
- Common supplements: expanded methods, additional performance metrics, subgroup analyses, CLAIM checklist.

## Formatting Notes

- Double-spaced, 12-point font.
- Line numbers required on the manuscript.
- Pages numbered consecutively.
- Abbreviations defined at first use in both abstract and body (independently).
- SI units preferred; conventional units acceptable with SI in parentheses.

## Statistical Reporting

- Report exact p-values (e.g., P = .034); use P < .001 only when value is below that threshold. Never report only "P < .05".
- 95% CI required for all primary performance metrics (AUC, sensitivity, specificity, accuracy).
- For AI model comparisons: use DeLong test for AUC comparison; McNemar test for paired sensitivity/specificity.
- Calibration must accompany discrimination for prediction models: calibration plot + Hosmer-Lemeshow or calibration slope/intercept.
- Subgroup performance metrics required for fairness assessment (CLAIM requirement).
- Effect sizes with units; avoid "significant" without accompanying statistics.
- Statistical software and version must be named in Methods.
- Statistical review for all accepted manuscripts.

## Review Process

- Double-anonymized peer review, as the reviewer profile in this repository records from the Instructions for Authors [TODO: verify at journal site].
- Typical first decision: 4-6 weeks.
- Revisions usually due within 60 days.

## Special Considerations for AI and LLM Studies

- Emphasis on reproducibility: pipeline code, prompt templates, and evaluation criteria should be described in detail or provided as supplements.
- For LLM/MLLM studies: model version, API date, temperature settings, prompt text (or reference to supplement) must be reported in Methods.

---

## AI Writing Disclosure Policy
- **Requirement level:** Required
- **Permitted scope:** Language editing only — AI/LLM tools may assist with language editing and manuscript preparation but cannot be listed as authors; must not generate scientific content, interpret data, or draw conclusions
- **Disclosure location:** Methods + Acknowledgments — must describe the AI tool name, version, and specific role in both the Methods section (under "AI Disclosure in Methods") and Acknowledgments (under "AI Disclosure in Acknowledgments"); this is distinct from AI used as the research subject
- **AI-generated images:** Banned — AI-generated or AI-manipulated images in figures are not permitted; AI models studied as research subjects must follow CLAIM checklist reporting
- **Policy URL:** https://pubs.rsna.org/page/ai-policy

- **AI-use disclosure placement**: Methods
  <!-- machine-read by /self-review check_classical_style.py --profile; source: this profile's own "AI Disclosure in Methods: Must describe any use of AI tools in the research process" -->

---

## Portal Mechanics

### Technical-check returns

Items returned at the technical check, seen in editorial-office messages and not yet traced to
the journal's own pages (the RSNA instructions page refused automated access in 2026-12). The
year of each return is not recorded.

- Summary statement: one sentence summarizing the study (both; editorial-office message) [TODO: verify at journal site]
- Title: within the journal's title length limit; the limit itself is not recorded here (both; editorial-office message) [TODO: verify at journal site]
- Industry support and data control: when industry supported the work, a statement of that support and of which authors had control of the data, at the start of Methods (both; editorial-office message) [TODO: verify at journal site]
- Acknowledgments: written permission from every person named (both; editorial-office message) [TODO: verify at journal site]
- Percentages: every percentage that reports an observed proportion, in text, tables and figures, carries its numerator and denominator, e.g. 45% (18 of 40); this does not apply to a confidence level such as 95% CI (both; editorial-office message) [TODO: verify at journal site]
- Revision scope: change only what the reviewers requested; mark any unavoidable extra edit as an author change (revision; editorial-office message) [TODO: verify at journal site]
- Upload limits: the portal refuses very large figure files and archive (.zip) files; upload each file individually within the portal's size limit, which is not recorded here (both; editorial-office message) [TODO: verify at journal site]
