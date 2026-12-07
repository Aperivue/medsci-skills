# Write-paper journal profile — canonical template

Load-on-demand companion to `/add-journal` Step 3.2, which keeps the canonical 12-section order
(the twelfth, Portal Mechanics, is optional) and the fill rules. Copy this template and keep its
section order exactly — `/write-paper` Phase 7 and `/find-journal` both read these files
positionally.

```markdown
# Journal Profile: {Full Name}

## Journal Identity

- **Full name**: {name}
- **Abbreviation**: {abbrev}
- **Publisher**: {publisher}
- **ISSN**: {print} (print), {online} (online)
- **Frequency**: {frequency}
- **Impact Factor**: ~{IF} (JCR {year})
- **Open Access**: {OA model}
- **Acceptance rate**: ~{rate}
- **Peer review**: {type}

## Manuscript Types and Word Limits

| Type | Body Word Limit | Abstract | References | Figures/Tables |
|------|----------------|----------|------------|----------------|
| Original Article | {limit} | {limit} | {limit} | {limit} |
| ... | ... | ... | ... | ... |

---

## Abstract Requirements

{Structured or unstructured. Show format as code block if structured.}

---

## Required Sections (Original Article)

1. **Introduction**
2. **Methods**
   - {subsections}
3. **Results**
4. **Discussion**
5. **{Other required sections if any}**

---

## Statistical Reporting

- {p-value format}
- {CI requirements}
- {Effect size requirements}
- {Software identification requirement}
- {Journal-specific statistical requirements}

---

## Figures

- **Maximum**: {N figures/tables}
- **Resolution**: {DPI} minimum
- **Format**: {accepted formats}
- **Color**: {policy}

---

## Common Rejection Reasons

1. {reason}
2. {reason}
3. {reason}
4. {reason}
5. {reason}

---

## Cover Letter

Should include:
- {requirements}

---

## AI Writing Disclosure Policy

- **Requirement level:** {Required / Recommended / Not specified — follows ICMJE recommendations}
- **Permitted scope:** {Language editing only / All tasks / describe specific policy}
- **Disclosure location:** {Methods / Acknowledgments / Cover letter / Submission form}
- **AI-generated images:** {Banned / Must be declared / Not specified}
- **Policy URL:** {URL to journal's AI policy page, or author guidelines URL if no dedicated page}

<!-- Use WebFetch to check the journal's Author Guidelines for AI policy.
     If no specific AI policy found, use ICMJE default:
     - Requirement level: Not specified — follows ICMJE recommendations
     - Permitted scope: Not specified — ICMJE requires disclosure but does not limit use
     - Disclosure location: Acknowledgments for writing assistance; Methods for use in data
       collection, analysis or figures; cover letter for either (ICMJE II.A.4)
     - AI-generated images: Not specified
     - Policy URL: [author guidelines URL] (no dedicated AI policy page)
     Mark any uncertain field [TODO: verify at journal site]. -->

---

## Author Guidelines URL

{URL}

---

## Positioning

{When to submit here. When NOT to submit here.}

| Dimension | {This Journal} | {Competitor 1} | {Competitor 2} |
|-----------|---------------|----------------|----------------|
| Society | ... | ... | ... |
| Scope | ... | ... | ... |
| Impact factor | ... | ... | ... |
| Emphasis | ... | ... | ... |

## Portal Mechanics

<!-- OPTIONAL, last section. Keep the heading text exactly as written: check_portal_mirror.py
     reads this block and its "Fields that REPLACE the manuscript" line below. Record what
     the submission system does that the guidelines do not say. A line not yet traced to the
     journal's own pages stays in the private profile or carries [TODO: verify at journal site]. -->

- **Submission system**: {name}
- **Fields that REPLACE the manuscript**: {Field A · Field B, or "None observed"}
- **Accepted file formats, size or pixel limits, archives refused**: {...}

### Technical-check returns

<!-- One line per item the editorial office returned before review: the item, the round, the
     source class (journal page or editorial-office message) and the month. When two returns
     contradict each other, record both and say which is later. -->

- {Item} ({round}; {journal page | editorial-office message}, {Month YYYY})
```
