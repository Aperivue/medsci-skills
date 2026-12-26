# AI Writing Pattern Reference for Medical/Radiology Manuscripts

Detailed reference for the 27 AI writing patterns, with expanded examples and suggested
rewrites specifically tailored for medical imaging and radiology research. Patterns 1-18 are
the general set; 19-21 are senior-MA-reviewer red flags; 25-27 are style/structure tells that
apply to any prose — typographic (25), rhythmic (26), and syntactic (27); 22-24 are
response-to-reviewers (R2R) letter patterns.

Sources (grounding differs by pattern — treat accordingly):
- Patterns 1-18: matsuikentaro1/humanizer_academic (English 18 patterns) + Wikipedia,
  "Signs of AI writing". Inherited lists — the thresholds they carry (em-dash per 1000 words,
  overall density) are conventional, not measured on a medical-manuscript corpus.
- Patterns 19-21, 22-24: observed in this user's own circulation and rebuttal rounds
  (senior-MA-reviewer comments; machine-drafted response letters).
- Pattern 25: observed in a co-author's track-changed edits of AI-drafted prose.
- Patterns 26-27: a prose-rhythm (26) and a prose-structure (27) tell, found when a
  native-fluent reader flagged AI-drafted argumentative prose that had already cleared the
  lexical and typographic sweeps. Pattern 27's antithesis rewrite test (M2) is adapted from
  the SNL-UCSB paper-writing skill's `gate_mechanical.md` (MIT-licensed).
- Adapted for radiology/medical imaging context

**How to read the GOOD columns.** A GOOD rewrite only removes or rephrases what the BAD text
already says (SKILL.md Fix rules 1, 2 and 5). It never adds a number, a citation, a study name or
a claim. Text in square brackets, such as `[metric and value from Results]` or `[CITE NEEDED]`,
is a slot that only the author can fill from their own data or reference list. A humanize pass
leaves the slot in place and flags it for the user. It never fills the slot itself.

---

## Content Patterns

### Pattern 1: Significance Inflation

AI inflates importance with vague claims about "broader impact" instead of stating specific
clinical or scientific significance.

**Watch words:** pivotal, evolving landscape, underscores, highlights its importance, setting
the stage for, deeply rooted, focal point, indelible mark, paradigm shift, unprecedented

| # | BAD (AI-generated) | GOOD (Human-written) |
|---|-------------------|---------------------|
| 1 | "CT plays a pivotal role in the evolving landscape of oncologic imaging" | "CT is used in oncologic imaging [specific role, with its citation, from the manuscript]" |
| 2 | "This underscores the critical importance of early detection in improving patient outcomes" | "Early detection improves patient outcomes [effect and citation from the manuscript]" |
| 3 | "AI represents a paradigm shift in radiology practice" | (delete) |
| 4 | "Deep learning has made an indelible mark on medical image analysis" | "Deep learning has been applied to medical image analysis" |
| 5 | "Setting the stage for transformative advances in precision radiology" | (delete) |

**Radiology-specific note:** Radiology papers are particularly susceptible to this pattern
in introductions discussing AI/deep learning. Delete the inflation. Where a specific metric or
outcome belongs, take it from the manuscript's own Results or cited sources; if none is there,
leave a bracketed slot for the author.

---

### Pattern 2: Notability Claims

AI labels studies, institutions, or researchers with unearned superlatives.

**Watch words:** landmark, renowned, prestigious, groundbreaking, impressive, seminal,
pioneering, state-of-the-art

| # | BAD | GOOD |
|---|-----|------|
| 1 | "This groundbreaking study from a prestigious institution" | "This study" (keep the citation the sentence already carries) |
| 2 | "The landmark NLST trial" | "The National Lung Screening Trial (NLST)" |
| 3 | "Using a state-of-the-art deep learning architecture" | "Using a [architecture named in Methods] model" |
| 4 | "These impressive results demonstrate" | "These results show" |

**Radiology-specific note:** "State-of-the-art" is especially overused in AI radiology papers.
Name the architecture and training approach that Methods already states.

---

### Pattern 3: Superficial -ing Analyses

AI appends "-ing" participial phrases to sentences, creating fake analytical depth without
adding information.

**Watch words (at end of sentence):** highlighting, underscoring, emphasizing, showcasing,
fostering, reflecting, contributing to, demonstrating, suggesting, indicating

| # | BAD | GOOD |
|---|-----|------|
| 1 | "The AUC was 0.93 (95% CI: 0.90-0.96), highlighting the strong diagnostic performance of the model" | "The AUC was 0.93 (95% CI: 0.90-0.96)." |
| 2 | "Sensitivity improved from 78% to 91%, underscoring the value of AI-assisted detection" | "Sensitivity improved from 78% to 91%." |
| 3 | "Inter-reader agreement was excellent (ICC = 0.92), demonstrating the reproducibility of the measurement technique" | "Inter-reader agreement was excellent (ICC = 0.92)." |
| 4 | "Processing time decreased by 40%, showcasing the efficiency gains" | "Processing time decreased by 40%." |
| 5 | "The false-positive rate decreased to 3.2%, reflecting improved specificity" | "The false-positive rate decreased to 3.2%." |

**Fix strategy:** End the sentence at the data. Keep an interpretation only if the manuscript
already makes it, as its own sentence; never derive a new figure from the numbers.

---

### Pattern 4: Promotional Language

AI uses adjectives and adverbs that promote rather than describe.

**Watch words:** remarkable, dramatic, stunning, profound, extraordinary, exceptional,
breathtaking, robust (unless describing a statistical method), comprehensive, innovative,
novel (overused)

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Our model achieved remarkable diagnostic accuracy" | "Our model's diagnostic accuracy was [metric and value from Results]" |
| 2 | "A dramatic reduction in false-positive rates was observed" | "The false-positive rate decreased [values from Results]" |
| 3 | "This comprehensive framework provides a robust solution" | (delete, or state what the framework does as Methods describes it) |
| 4 | "The novel deep learning approach demonstrated exceptional performance" | "The proposed approach outperformed the baseline [difference and P value from Results]" |
| 5 | "A robust and comprehensive evaluation was conducted" | "We evaluated the model [on the datasets named in Methods]" |

**Radiology-specific note:** "Robust" is acceptable when describing a statistical method
(e.g., "robust standard errors") but not as a general-purpose adjective for frameworks,
pipelines, or results.

---

### Pattern 5: Vague Attributions

AI attributes claims to unnamed sources instead of citing specific studies.

**Watch words:** Studies have shown, Experts argue, Some researchers, It is widely accepted,
Several publications, The literature suggests, It has been reported, Research indicates

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Studies have shown that AI can improve diagnostic accuracy" | "AI can improve diagnostic accuracy [CITE NEEDED]" |
| 2 | "It is widely accepted that MRI is superior for soft tissue contrast" | "MRI provides superior soft tissue contrast compared with CT [CITE NEEDED]" |
| 3 | "Several studies have demonstrated the utility of radiomics [@ref]" | "[First author of @ref] et al. demonstrated the utility of radiomics [@ref]" |
| 4 | "Research indicates that prompt engineering affects LLM output quality" | "Prompt engineering affects LLM output quality [CITE NEEDED]" |
| 5 | "It has been reported that CAD systems reduce reading time" | "CAD systems reduce reading time [CITE NEEDED]" |

**Fix strategy:** Name the specific study only when the sentence already carries its citation;
a humanize pass never adds a citation. If the attribution has no citation, flag it for the user
to fill in with `[CITE NEEDED]`.

---

### Pattern 6: Formulaic Challenges Sections

AI produces template limitation/future-work sections that could apply to any paper.

**Watch words:** Despite these limitations, Future outlook, Continues to provide valuable
insights, Further research is warranted, More studies are needed

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Despite these limitations, our study provides valuable insights into AI-assisted diagnosis" | (delete) |
| 2 | "Further research is warranted to validate these findings" | "These findings require validation [design — author to supply]" |
| 3 | "More studies are needed to fully understand the potential of this approach" | (delete, or flag: [specific next study — author to supply]) |
| 4 | "Despite challenges, the future of AI in radiology is promising" | (delete) |

**Fix strategy:** Delete the formula. A specific limitation, its consequence and the study design
that would address it come from the author. If the manuscript does not already state them, leave
a bracketed slot and flag it for the user. Never write one.

---

## Language Patterns

### Pattern 7: AI Vocabulary Words

Words whose frequency increased markedly in post-2023 AI-generated text. Their presence
at high density signals AI authorship.

**High-signal words to eliminate or replace:**

| AI Word | Replacement |
|---------|-------------|
| Additionally | (delete, or use "In addition," sparingly) |
| Furthermore | (delete, or restructure the sentence) |
| Moreover | (delete) |
| Crucial | Important (or delete) |
| Delve | Examine, analyze, investigate |
| Enhance | Improve |
| Fostering | Promoting, supporting (or delete) |
| Garner | Receive, attract |
| Highlight (verb) | Show, demonstrate (or delete) |
| Interplay | Interaction, relationship |
| Intricate | Complex (or delete if unnecessary) |
| Key (adjective, overused) | Important, main, primary |
| Landscape (abstract) | Field, domain (or delete) |
| Leverage | Use, apply |
| Multifaceted | (delete; describe the specific facets) |
| Pivotal | Important, central |
| Showcase | Show, demonstrate |
| Tapestry | (delete entirely) |
| Testament | Evidence, indication |
| Underscore (verb) | (delete; state the point directly) |
| Utilize | Use |
| Valuable | Useful (or delete) |

**Radiology examples:**

| BAD | GOOD |
|-----|------|
| "Additionally, we utilized a novel architecture to enhance detection" | "We used a ResNet-50 to improve detection" |
| "This crucial finding underscores the pivotal role of AI" | "This finding supports the use of AI" |
| "We delved into the intricate interplay between image quality and model performance" | "We examined how image quality affected model performance" |

**Rule:** If more than 3 of these words appear in a single page, the section needs revision.

---

### Pattern 8: Copula Avoidance (Avoiding "is")

AI substitutes elaborate verb constructions for simple "is/are."

**Watch words:** serves as, stands as, marks, represents [a], boasts, features, offers [a],
constitutes, functions as

| # | BAD | GOOD |
|---|-----|------|
| 1 | "CT serves as the primary imaging modality for lung cancer screening" | "CT is the primary imaging modality for lung cancer screening" |
| 2 | "This metric represents a significant improvement" | "This metric is a significant improvement" |
| 3 | "The dataset features 12,000 annotated images" | "The dataset contains 12,000 annotated images" |
| 4 | "DWI stands as the most sensitive sequence for acute stroke detection" | "DWI is the most sensitive sequence for acute stroke detection" |
| 5 | "This architecture constitutes a major advance" | "This architecture is a major advance" |

---

### Pattern 9: Negative Parallelisms

AI overuses "Not only X but also Y" constructions.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "The model not only improved sensitivity but also reduced false positives" | "The model improved sensitivity and reduced false positives" |
| 2 | "This approach not only streamlines workflow but also enhances diagnostic confidence" | "This approach streamlines the workflow and enhances diagnostic confidence" |
| 3 | "AI not only assists in detection but also aids in characterization" | "AI assists in both detection and characterization" |

**Threshold:** More than 1 per section is a red flag.

---

### Pattern 10: Rule of Three Overuse

AI forces ideas into groups of exactly three.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "accuracy, efficiency, and reproducibility" (repeated across 4 paragraphs) | Vary: sometimes mention two, sometimes four, as the content demands |
| 2 | "detection, segmentation, and classification" | "detection and segmentation" (if classification is not relevant to the point) |
| 3 | "clinical, technical, and educational implications" | Group naturally: state the specific implications rather than labeling categories |
| 4 | "sensitivity, specificity, and accuracy" repeated 5 times | Report each metric where relevant; do not always bundle all three |

**Detection method:** Search for the pattern `X, Y, and Z` -- if it appears more than 3 times
in a section, the author (or AI) is forcing triples.

---

### Pattern 11: Synonym Cycling (Elegant Variation)

AI avoids repeating the same word by cycling through synonyms, which creates inconsistency
in medical writing where precision matters.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "patients... participants... subjects... individuals" | "patients" (consistent throughout, matching IRB language) |
| 2 | "lesions... abnormalities... findings... pathology" | "lesions" (if referring to the same thing) |
| 3 | "radiologists... readers... interpreters... physicians" | "radiologists" or "readers" (pick one per context) |
| 4 | "images... scans... examinations... studies" | "examinations" for the procedure, "images" for the pictures |
| 5 | "model... algorithm... system... tool... framework" | "model" (if it is a model) |

**Radiology-specific note:** Inconsistent terminology is a real problem in radiology
manuscripts. "Lesion" and "finding" have different meanings; "examination" and "image"
are not interchangeable. Pick the most precise term and use it consistently.

---

### Pattern 12: False Ranges

AI uses "from X to Y" where X and Y are not on a meaningful continuum.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "from improved detection to enhanced workflow efficiency" | "improved detection and workflow efficiency" |
| 2 | "ranging from data augmentation to transfer learning" | "including data augmentation and transfer learning" |
| 3 | "from clinical practice to research applications" | "in clinical practice and research" |

---

## Style Patterns

### Pattern 13: Em Dash Overuse

AI uses em dashes far more frequently than human academic writers.

**Threshold:** More than 2 em dashes per 1000 words. This density is one of two scales: the `/self-review` classical-style check uses a whole-manuscript count (more than 25 prose em dashes), which it reports as a Minor finding without failing the run. The two agree at about 12,500 words; a shorter manuscript reaches the density limit first.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "The model -- trained on 50,000 images -- achieved an AUC of 0.94" | "The model, trained on 50,000 images, achieved an AUC of 0.94" |
| 2 | "Three features -- size, shape, and margin -- were selected" | "Three features (size, shape, and margin) were selected" |
| 3 | "CT -- the most widely used modality -- remains essential" | "CT, the most widely used modality, remains essential" |

---

### Pattern 14: Title Case in Headings

AI capitalizes all major words in section headings. Most medical journals use sentence case.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Statistical Analysis And Primary Endpoints" | "Statistical analysis and primary endpoints" |
| 2 | "Deep Learning Model Architecture" | "Deep learning model architecture" |
| 3 | "Inter-Reader Agreement Assessment" | "Inter-reader agreement assessment" |

**Note:** Follow the target journal's style guide. Most radiology journals (Radiology, AJR,
European Radiology) use sentence case for section headings.

---

### Pattern 15: Curly Quotation Marks

ChatGPT and similar tools produce curly (smart) quotes. Many journal submission systems
and LaTeX workflows expect straight quotes.

| BAD | GOOD |
|-----|------|
| \u201csensitivity\u201d | "sensitivity" |
| \u2018specificity\u2019 | 'specificity' |

**Fix:** Find-and-replace all curly quotes with straight quotes before submission.

---

## Filler and Hedging Patterns

### Pattern 16: Filler Phrases

Empty phrases that add words without adding meaning.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "It is important to note that the AUC exceeded 0.90" | "The AUC exceeded 0.90" |
| 2 | "It is worth noting that sensitivity decreased in smaller lesions" | "Sensitivity decreased in smaller lesions" |
| 3 | "In order to evaluate diagnostic performance" | "To evaluate diagnostic performance" |
| 4 | "Due to the fact that the dataset was imbalanced" | "Because the dataset was imbalanced" |
| 5 | "At the present time, no consensus exists" | "No consensus exists" |
| 6 | "With respect to image quality" | "For image quality" |
| 7 | "The model has the ability to detect" | "The model can detect" |
| 8 | "In the context of emergency radiology" | "In emergency radiology" |

**Detection method:** Search for "It is" at sentence start, "In order to," "Due to the fact,"
"With respect to," "has the ability to," "In the context of."

---

### Pattern 17: Excessive Hedging

AI stacks multiple hedging words, making claims weaker than the evidence supports.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "may potentially suggest the possibility of improved outcomes" | "improved outcomes" (if the data clearly shows it) or "suggests improved outcomes" (if uncertain) |
| 2 | "It could be argued that this might have some impact" | "This may affect diagnostic accuracy" |
| 3 | "These findings seem to indicate that AI may perhaps assist" | "These findings indicate that AI assists" (if the data supports it) |

**Calibration guide for radiology manuscripts:**
Set the strength from the design, the estimate and its confidence interval, not from the P value. The CI does not cover bias, so a serious design flaw still needs its caveat. In a systematic review, keep wording that reflects the rated certainty of the evidence ("probably", "may").
- Not tested, such as a mechanism: Single hedge. "This may reflect better detection of small lesions."
- Exploratory (post hoc, not pre-specified): Always keep the label; the bullets below then set the verb. "In an exploratory analysis, sensitivity was higher for small lesions (difference, 9 points; 95% CI, 2 to 16)."
- Measured directly, and the CI settles the question (every value in it gives the same answer, judged against the margin or minimal important difference where one exists): State it plainly in the past tense. "Sensitivity was higher with AI assistance (difference, 6 points; 95% CI, 3 to 9)."
- The CI still admits a different answer: Give the estimate and what remains open. "The difference was 2 points (95% CI, -1 to 5), and the 95% CI cannot exclude a loss of up to 1 point."
- Association whose CI excludes no association, from a design that does not support a causal reading: "was associated with", with no further hedge. If the CI includes no association, use the rule above.

Removing a stacked hedge must not turn an association into a cause or an accuracy result into a clinical benefit. If the text does not show how strong the evidence is, keep one hedge and flag it for the author.

---

### Pattern 18: Generic Positive Conclusions

AI ends papers with content-free optimistic statements.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "The future looks bright for AI-assisted radiology" | (delete) |
| 2 | "This paves the way for transformative advances in diagnostic imaging" | (delete, or flag: [next step — author to supply]) |
| 3 | "AI continues to reshape the landscape of medical imaging" | (delete) |
| 4 | "These findings open new avenues for research" | (delete) |
| 5 | "This work lays the foundation for future innovations" | (delete) |

**Fix strategy:** Delete. If the paragraph is then left without a closing sentence, end on a
finding or next step the manuscript already states, or leave `[CONCLUSION — author to supply]`
and flag it for the user.

---

## Senior MA Reviewer and Typographic Patterns

### Pattern 19: § (Section-Sign) Marker

AI models frequently use the `§` symbol to point to sections in the body text. A senior MA reviewer recognizes this immediately as an "AI pattern" — a LaTeX-style notation that is almost never used in Korean or US medical-journal manuscripts.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "as described in §2.3" | "as described in the Methods" |
| 2 | "(see §Discussion)" | "(see Discussion)" |
| 3 | "§Results" | "Results" |

**Detection:** `grep -c "§" manuscript.md` → must be 0.
**Fix strategy:** Delete every § or replace it with the section name (`Methods`, `Results`, `Discussion`).

---

### Pattern 20: Methods/Results Self-Reference Parenthetical

Self-reference parentheticals of the form `(Methods §X)`, `(Results §Y)`, `(Methods, Section 2.3)`. Frequently co-occurs with Pattern 19 (§). A reviewer judges that there is no need to cross-reference one's own section.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "We applied bootstrap resampling (Methods §2.3) to..." | "We applied bootstrap resampling (described in Methods) to..." or simply delete |
| 2 | "The pooled estimate (Results §3.1) was..." | "The pooled estimate was..." |
| 3 | "As shown in Table 1 (Methods)..." | "As shown in Table 1..." |

**Detection:** `grep -inE "\((Methods|Results|Discussion|Introduction)\s*§" manuscript.md` → 0 lines.
**Fix strategy:** Delete the parenthetical when the flow is self-evident. When an explicit pointer is needed, shorten to "(Methods)" or "(see Methods)".

---

### Pattern 21: AI Disclosure Boilerplate (Body)

An AI-use disclosure belongs wherever the target journal asks for it, and journals disagree:
some require it in Methods or Acknowledgments, others want it only in the cover letter, title
page or submission form. The pattern is a disclosure in the wrong place for the target, or one
repeated in several places when the journal asks for one. Take the location from the journal
profile's `Disclosure location`; `/self-review` `check_classical_style.py` (`INBODY_AI_DISCLOSURE`)
reports a body disclosure only when the target does not accept it there.

| # | BAD | GOOD |
|---|-----|------|
| 1 | A generic "## Artificial Intelligence Disclosure" section in the body of a journal that wants disclosure only in the cover letter or submission form | Move it to the place the journal asks for |
| 2 | The same disclosure in Methods, Acknowledgments and the cover letter when the journal asks for one place | Keep it where the journal asks; remove the copies |
| 3 | A required disclosure reworded into something vaguer ("Language editing was performed") so the tool is not named | Never. Name the tool and the tasks wherever the journal requires disclosure |

**Detection:** `grep -inE "artificial intelligence disclosure|generative ai was not used|ai acknowledg(e)?ment" manuscript.md` → 0 lines in the body, unless the journal profile's `Disclosure location` puts it there.
**Fix strategy:** Remove from the body → keep only on the submission form / cover letter. Exception only when the journal requires an in-body statement.

---

### Pattern 25: Inline-Emphasis Over-Use (Typographic Over-Signposting)

LLM-drafted prose italicises words the sentence already stresses. A human copy-editor strips
almost all of it — which is how this pattern was found, in a co-author's track-changed edits of
an AI-drafted section. Unlike Patterns 19-21 this is not senior-MA-specific; it applies to any
prose, including response letters.

**Watch for:** single-word italics (*into*, *passive*, *same*, *not*), whole-clause italics
(*a redesign of the relationship itself*), bold used mid-paragraph to signpost a phrase.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "The model was trained *on* the derivation cohort, not *within* it." | "The model was trained on the derivation cohort, not within it." |
| 2 | "This is *a fundamental shift in how the reference standard is constructed*." | "This changes how the reference standard is constructed." |
| 3 | "Sensitivity improved, but **only in the subgroup with prior imaging**." | "Sensitivity improved only in the subgroup with prior imaging." |

**Legitimate italics — never strip these:** statistical symbols (*P*, *t*, *n*, *F*, *r*),
Latin (*in vivo*, *et al.*, *post hoc*), gene and species names (*BRCA1*, *E. coli*), journal
titles. A **bold run-in subheading** at line start is correct Nature/npj style and is not counted.

**Detection:** `python3 "${CLAUDE_SKILL_DIR}/../self-review/scripts/check_emphasis_density.py" --manuscript manuscript.md`
→ `EMPHASIS_OVERUSE` (Minor). Counts non-allowlisted *italic* spans per 1,000 body words;
bold is deliberately excluded so the gate does not fight the run-in-subheading rule. Fires
only when density and raw count both clear a floor, so one stray italic in a short note is
never flagged. A whole-clause italic span carries an escalation note — it is the strongest tell.

**Fix strategy:** Delete the emphasis and let word order carry the stress. If the sentence
genuinely needs the contrast, rewrite it so the contrast is structural rather than typographic.

### Pattern 26: Aphorism Density (Every Sentence Lands, None Explains)

LLM-drafted argumentative prose writes in epigrams. Each sentence is built to be quotable,
and the sentences that merely carry information forward — the ones a human writer puts
between the good lines — are missing. Two co-occurring signals make this measurable: the
**negative definition** (`X is not Y` as a whole short sentence) and a high share of **very
short declaratives** used as punchlines. Found when an external reader said a heavily
revised draft was "clearer, but still reads like AI", and the cause turned out to be rhythm
rather than grammar.

**Watch for:** "Authority is not cognition." "Involvement is not independence." "It did
not." "It is not one." "It cost more than it paid." Any paragraph whose every sentence
could be pulled out and put on a slide.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Agreement is not confirmation. The circle does not merely overlap. It is dragged inward." | "Agreement here is not confirmation, because the tool is working from the reader's own framing; rather than overlapping the reader's error, its error is pulled toward it." |
| 2 | "That answer is only half-built. It is not sufficient." | "That answer is only half-built, and the missing half is the part the safety argument actually rests on." |
| 3 | "Involvement is not independence. Partial decorrelation is not independence either." | "Involvement is not independence, and partial decorrelation does not close the gap either, since the bound assumes the stronger property." |

**Calibration.** Across eight published *npj Digital Medicine* Perspectives, cleaned to body
prose, the negative-definition rate ran 0.00–0.45% of sentences (seven of eight were 0.00%)
and the short-declarative share 0.94–10.47%. A manuscript at 2% and 24% is outside that
range on both axes.

**Detection:** `python3 "${CLAUDE_SKILL_DIR}/../self-review/scripts/check_aphorism_density.py" --manuscript manuscript.md`
→ `APHORISM_DENSITY` (Minor). Fires only when BOTH rates clear thresholds set above the
observed published maxima, so ordinary emphatic prose does not trip it. Use `--calibrate`
to regenerate thresholds on your own corpus; the shipped numbers come from argumentative
Perspectives and another genre may sit elsewhere.

**Fix strategy:** Do not delete the epigrams — two or three are what a reader remembers.
Absorb most of them into the neighbouring sentence and write back the explanatory sentence
that was compressed out. Deleting them instead of absorbing them shortens the prose further
and makes the problem worse.

### Pattern 27: Antithesis-and-Cleft Density (Structural AI Tells)

LLM-drafted argumentative prose over-builds two marked constructions that no per-instance
rule can flag, because each single occurrence is grammatical and often functional:

- **antithesis parallelism** — "authority *rather than* cognition", "*not* a check *but* a
  second road", "involvement, *not* independence".
- **cleft / pseudo-cleft** — sentence-initial "*What* matters *is* …", "*It is* X *that* …".

One of each is legitimate; a run of them is an epigram machine. Found when a native-fluent
co-author's comprehension review flagged prose that had already cleared the em-dash, passive
and vocabulary sweeps (Patterns 7, 13) — the residue was structural, not lexical (one draft
carried 28 "rather than" and roughly ten sentence-initial clefts). Unlike Pattern 26
(whole-sentence negative definitions), this counts *within-sentence* antithesis markers and
fronting constructions, and is a density measure — never a single instance.

**Watch for:** "X rather than Y" (the dominant tic), "not X but Y", "X, not Y", "What X is
Y", "It is X that Y". Do NOT touch "instead of" — it is the functional, non-decorative
sibling of "rather than" and its presence is not a tell.

| # | BAD (antithesis / cleft density) | GOOD (plain construction) |
|---|---|---|
| 1 | "The model earns trust by what it measures rather than by what it claims. What matters is the validation set, not the training curve. It is the external cohort, rather than the internal split, that carries the evidence." | "The model earns trust from what it measures. The validation set matters more than the training curve, and the external cohort carries the evidence the internal split cannot." |
| 2 | "This is calibration, not discrimination. What the reader needs is a probability, rather than a rank." | "This is calibration rather than discrimination; the reader needs a probability, and a rank does not supply one." |
| 3 | "It is the disagreement that informs, not the agreement." | "Disagreement between the two readers is what carries the information here." |

**Calibration.** Across this toolkit's three published-quality demo manuscripts, "rather
than" runs 1.4–3.8 per 1,000 body words and sentence-initial clefts are absent. The gate's
thresholds (antithesis 6.0 / 1,000, cleft 2.5 / 1,000, each behind a raw-count floor) sit
above that range, so a lone functional "rather than" or one pseudo-cleft never trips it.

**Detection:** `python3 "${CLAUDE_SKILL_DIR}/../self-review/scripts/check_rhetorical_density.py" --manuscript manuscript.md`
→ `ANTITHESIS_DENSITY` / `CLEFT_DENSITY` (both Minor, independent). Each fires only when the
per-1,000 rate AND the raw count both clear a floor, so functional use in ordinary prose does
not trip it.

**Fix strategy (M2 heuristic):** For each negative/antithesis construction, delete the
negative half and rewrite the clause in the positive. If a fact disappears the contrast was
functional — keep it; if nothing disappears it was decoration — cut it. Judge by the
manuscript's overall rate, not instance by instance, and keep two or three for emphasis.
Rewrite clefts in plain subject-verb order ("What matters is X" → "X matters"). The
negative-form test is adapted from the SNL-UCSB paper-writing skill's `gate_mechanical.md`
(MIT-licensed).


---

## Response-Letter Patterns (R2R)

These three patterns are specific to response-to-reviewers (R2R) letters and editor cover
letters. They rarely appear in manuscript bodies but dominate machine-drafted rebuttals,
where the model narrates the editing process instead of the science. Apply them whenever the
text under review is a response letter or cover letter. See the revise skill's
`references/r2r_voice.md` for full before/after skeletons. Examples below are synthetic
(a fictional deep-learning lung-nodule CT study).

**Related (triage, not a fixed-string pattern):** *defensive over-elaboration* — pre-emptive
cross-reviewer lobbying ("Reviewers 2 and 3 also accepted this"), defensive meta-comments ("we
confirm this is unchanged and not softened"), manufactured paragraphs answering a satisfied
reviewer, or a separate cover letter on an R2+ round when its content belongs in the
response-letter head — is a succinctness / round-discipline issue, not a regex pattern, and is
most common on R2+ rounds. The normative guidance lives in the revise skill (Step 5 +
Response-Letter Voice), its `references/r2r_voice.md`, and the `rebuttal-letter-style` rule;
humanize only cross-references it (no hard fail, no detection regex added here).

### Pattern 22: Editing-Mechanism / Change-Log Narration

The response prose narrates *how the text was edited* — what was added, where, how many phrases
were swapped, which pass produced it — instead of stating what changed and why. The reviewer
reads this as auto-generated and as checklist-clearing rather than scientific engagement.

**Scope — this targets editing-mechanism narration only (avoid over-flagging):** narrating a
*new analysis you ran* ("we performed a sensitivity analysis restricted to one eye per patient,
and the result held") is the science the reviewer asked for — never flag it. Likewise "we added
a sentence to the Methods: '...'", structured `Response:` / `Changes made:` blocks, and
`Original → Revised` before/after pairs are normal human conventions. The tell is the *editing
mechanism* layered on top, not the act of describing, quoting, or locating a change.

**Watch phrases (the tell):** version-prefixed edits ("v2 Methods adds one sentence"), "we
softened six phrases", "demoted the term at all N locations", "a grep-and-soften pass", "the v2
revision changes", bare "No further manuscript change" stubs, "reframed via the vocabulary cascade".

| # | BAD (editing-mechanism) | GOOD (substantive / science) |
|---|---|---|
| 1 | "v2 Methods adds one sentence: '...'. This is a short visible clarification rather than only in the Limitations." | "We agree the design is observational; we have added to the Methods: '...'" |
| 2 | "We softened six over-interpretive phrases in Results and Discussion." | "We have rephrased the over-interpretive passages; for example, '...' now reads '...'." |
| 3 | "No further manuscript change was applied." | "The existing Discussion text already addresses this; the relevant statement is '...'." |

**Detection (triage, not auto-fail):** `grep -inE "v[0-9]+ .*(add|demote|soften|reframe)|softened [0-9a-z]+ phrases|no further (manuscript )?change|grep-and-soften|vocabulary cascade|demoted .* at all [0-9]+" response_to_reviewers.md` — review each hit and flag only genuine editing-mechanism narration, never analysis narration or quoted additions.
**Fix strategy:** Delete the mechanism narration. State the substantive change and quote the new sentence; omit how it was found or made.

### Pattern 23: Internal Line-Number Reference Tone

Pointing reviewers to internal draft/markdown line numbers ("(line 43)", "at lines 43, 49,
58, 60, 77–79"). These never match the reviewer's view of the revised manuscript and read as
a diff log. Section names are what authors actually use.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "We clarified this at line 43." | "We clarified this in the Methods (Design subsection)." |
| 2 | "Single-sentence clarifications were added at lines 43, 49, 58, 60, and 77–79." | "We added short clarifications to the Methods covering the design, the intervention, and the outcome definitions." |
| 3 | "v2 line 127 retains this sentence and adds the adjustment after it." | "In the Results (Between-group comparison) we retained the original sentence and added the adjustment immediately after." |

**Not a tell:** a **revised-manuscript** page/line ("page 7, lines 177-178") when the letter
states once that all page/line numbers refer to the revised manuscript the reviewer is reading.
The tell is the *internal draft* line number that will not match the reviewer's PDF.

**Detection:** `grep -inE "\(line [0-9]+|at lines? [0-9]+|line [0-9]+(–|-)[0-9]+" response_to_reviewers.md` → review each hit; keep only those that demonstrably point to the revised manuscript.
**Fix strategy:** Replace internal/draft line numbers with a section name; keep revised-manuscript page/line only if it matches what the reviewer sees.

### Pattern 24: Tooling / Scaffolding Leak

Exposing internal tooling, verification mechanics, or draft scaffolding to the reviewer:
grep counts, internal FIX/category codes, references to "the circulated bundle" or "the
internal supplementary index", or `§` self-references carried into the response letter.

| # | BAD | GOOD |
|---|-----|------|
| 1 | "Final grep verification returned zero occurrences across the circulated bundle." | (delete — describe the corrected wording instead) |
| 2 | "Addressed via the FIX-1 vocabulary cascade." | "We replaced [old term] with [new term] throughout the manuscript." |
| 3 | "These strings remain only in the internal supplementary index, which is not part of the circulated bundle." | (delete — never reference internal scaffolding to a reviewer) |
| 4 | "as reframed in §Discussion" | "as reframed in the Discussion" |

**Detection (triage, except `§`):** `grep -inE "grep verification|grep-and-soften|circulated bundle|internal (supplementary )?index|FIX-[0-9]|vocabulary cascade|§" response_to_reviewers.md cover_letter.md` — only `§` is a hard 0 (always a tell). The other terms can rarely be legitimate (e.g., "a cascade detector", "we grep-checked our own data pipeline"), so confirm each hit is an internal-tooling reference before flagging.
**Fix strategy:** Strip confirmed references to internal tooling, verification passes, and draft scaffolding. The reviewer should see only the science and the substantive changes.

---

## Section-Specific Application Guide

### Abstract (ALL patterns)

The abstract is the most visible section and the most likely to be checked for AI writing.
Apply all applicable patterns (1-21 and 25) with zero tolerance.

**Common abstract issues:**
- Pattern 1 in the Background sentence.
- Pattern 4 in the Results sentence ("demonstrated remarkable performance").
- Pattern 18 in the Conclusion sentence ("paves the way").

### Introduction (Patterns 1, 2, 5, 7, 12)

- Opening paragraph: Check for significance inflation (Pattern 1) and AI vocabulary (Pattern 7).
- Literature review paragraph: Check for vague attributions (Pattern 5).
- Gap statement: Check for notability claims (Pattern 2).

### Methods (Patterns 8, 16)

- Methods should be the most straightforward section. Watch for copula avoidance ("serves as
  the reference standard" instead of "is the reference standard") and filler phrases.

### Results (Patterns 3, 4, 6, 10, 11)

- After every statistical result, check for appended -ing clauses (Pattern 3).
- Check for promotional adjectives before numbers (Pattern 4).
- Check for synonym cycling of key terms (Pattern 11).

### Discussion (Patterns 1, 5, 6, 17, 18)

- First paragraph: Check for significance inflation (Pattern 1).
- Comparison paragraphs: Check for vague attributions (Pattern 5).
- Limitations: Check for formulaic language (Pattern 6).
- Final paragraph: Check for generic conclusions (Pattern 18) and excessive hedging (Pattern 17).

### Conclusion (Patterns 1, 18)

- The conclusion should be 1-3 sentences stating the main finding and its specific implication.
- No significance inflation, no generic optimism.

### Meta-analysis / systematic review (Patterns 19, 20, 21)

- Methods: `§` markers (19), self-reference parentheticals (20) and AI-disclosure boilerplate
  (21) are senior-MA-reviewer red flags.
- Discussion: self-reference parentheticals (19, 20) are especially common when discussing methods.

### Any section (Pattern 21)

- An AI-use disclosure goes where the target journal asks for it, once (Pattern 21).

### Response to Reviewers / Cover letter (Patterns 22, 23, 24 — plus 13, 16, 19)

- Response letters and cover letters are reviewer-facing argument, not change-logs. The
  dominant AI-tell here is the editing-mechanism register (Pattern 22), internal draft
  line-number pointers (Pattern 23), and tooling/scaffolding leaks (Pattern 24).
- Also sweep for em dashes (13), filler phrases (16), and `§` markers (19).
- Patterns 1-18 still apply where relevant, but 22-24 are the highest-yield checks for this
  document type.

---

## Quick Checklist (Pre-Submission)

Run this checklist on the final manuscript before submission:

- [ ] No "Additionally" / "Furthermore" / "Moreover" at sentence start (allow max 1 total)
- [ ] No "pivotal" / "crucial" / "landscape" / "delve" / "utilize" / "leverage"
- [ ] No "-ing" participial phrases appended to statistical results
- [ ] No "serves as" / "stands as" / "represents a" (use "is")
- [ ] No vague "Studies have shown" without a specific citation
- [ ] No "not only X but also Y" (allow max 1 total)
- [ ] No generic positive conclusions ("paves the way," "the future looks bright")
- [ ] Consistent terminology throughout (no synonym cycling)
- [ ] Em dashes: no more than 2 per 1000 words
- [ ] Hedging calibrated to evidence level (no stacked hedges)
- [ ] Filler phrases eliminated ("It is important to note that," "In order to")
- [ ] Straight quotation marks (not curly)
- [ ] Sentence case in headings (unless journal requires title case)
- [ ] AI pattern density < 2.0 per 1000 words
- [ ] § (section sign): 0 occurrences (Pattern 19) — `grep -c "§"` = 0
- [ ] (Methods §X) / (Results §Y) self-reference: 0 occurrences (Pattern 20)
- [ ] AI disclosure placed where the target journal asks for it, once, naming the tool (Pattern 21)
- [ ] Inline-emphasis over-use (Pattern 25) — `check_emphasis_density.py`; strip single-word and whole-clause italics, keep stat symbols / Latin / gene-species
- [ ] Aphorism density (Pattern 26) — `check_aphorism_density.py`; a run of negative definitions plus very short declaratives; absorb most into neighbouring sentences, keep two or three
- [ ] Antithesis / cleft density (Pattern 27) — `check_rhetorical_density.py`; "rather than" / "not X but Y" / "X, not Y" and sentence-initial "What … is …" / "It is … that …"; delete the negative half and rewrite positive, keep two or three
- [ ] Sentence-length variety (SKILL.md Fix rule 7) — `check_sentence_variety.py`; short (8-12 words) and long (25-35 words) sentences both present
- [ ] Rewrite footprint reviewed — `check_rewrite_fidelity.py` when humanize rewrote a file; `EDIT_FOOTPRINT_HIGH` (over `--warn-pct`, default 70% of word tokens) means re-read the diff; it is advisory and never halts on its own

### Response letters / cover letters only (Patterns 22-24)

- [ ] No editing-mechanism narration (Pattern 22) — "v2 adds one sentence", "softened N phrases", "No further manuscript change" (analysis narration and quoted additions are fine)
- [ ] No internal draft line-number pointers (Pattern 23) — "(line NN)", "at lines N, M" (revised-manuscript page/line is fine)
- [ ] No tooling/scaffolding leak (Pattern 24) — "grep", "FIX-N", "circulated bundle", "internal index", `§`
