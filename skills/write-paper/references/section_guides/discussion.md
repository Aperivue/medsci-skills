# Discussion Writing Guide

Reference for write-paper Phase 5 (Discussion).
Loaded on-demand when drafting the Discussion section.

---

## Purpose

Discussion answers: "Why do these results matter?" It connects your findings to
the broader clinical and scientific context. Results tells the reader *what* you found;
Discussion tells them *so what*.

---

## Specifications

- **Word limit**: 800 words for Radiology; check journal profile for others
- **No Table/Figure citations**: Do not reference Tables or Figures in Discussion
  (journal-specific — verify with loaded profile, but this is the default for Radiology)
- **No abbreviations**: In the first and last paragraphs, spell out all abbreviations, also in the claim
  sentence ("CI" with a number may stay where the journal allows it)
- **Structure**: 4-paragraph base (expandable to 5-6 for complex studies)

---

## 4-Paragraph Structure

### Paragraph 1: Summary of Key Findings

- Open with the claim sentence (`argument.md`): population, comparison, primary result with its number
- 1-2 further sentences on what explains or bounds it. Leave the other numbers in Results
- End with what the result means for the decision it addresses, only as far as the result settles it. If the
  primary result is inconclusive, say what stays open instead of advising

**Template**:
```
In [population], [index] [primary result with number] compared with [comparator].
[What explains the result, or where it does and does not hold].
[What this settles for the decision, or what it leaves open].
```

### Paragraphs 2-3 (or 2-4): Interpretation and Literature Comparison

- Organize by theme or finding, not by reviewer expectation
- Order by importance: most significant finding first
- For each comparison with prior work:
  1. State the prior finding with citation
  2. State whether your result agrees or disagrees
  3. If disagrees: explain the discrepancy (methodological or population differences)
- For unexpected results: offer a plausible explanation backed by references

**Rules**:
- Do not list prior studies mechanically ("A found X. B found Y. C found Z.")
- Only cite studies that directly relate to your findings — not tangential background
- Prefer high-impact journal references for comparisons
- Do not attack or disparage prior studies; present differences neutrally
- Speculation is acceptable if flagged as such and supported by a reference

### Limitation Paragraph

This is the most scrutinized paragraph. Write it with care.

**Tone: frank and objective**
- Acknowledge real limitations honestly
- Do not bury limitations under a pile of strengths
- Do not be self-deprecating either — state facts

**Structure for each limitation**:
1. What the limitation is
2. What it does to the result: the direction of bias (overestimate or underestimate) when the study's data or
   design show it, or the use of the result it rules out. If the direction is a guess, say "could" and give the
   reason, or say it is unknown
3. How it was addressed, only where something was actually done and it changes the reader's judgement

**Checklist-guided limitations** (check the relevant guideline):
- **STROBE (cohort)**: Potential bias direction, generalizability
- **TRIPOD (prediction)**: Sample size, overfitting, missing data, data quality
- **STARD (diagnostic)**: Spectrum bias, verification bias, reader experience

**What NOT to do**:
- Do not open with "Our study has several limitations" (generic; dive straight in)
- Do not list 6+ limitations — 3-4 is sufficient for most studies
- Do not neutralize every limitation with "however, our study also has strengths"
  (a few strengths at the end are fine, but limitation-strength-limitation-strength
  ping-pong reads as defensive)

**Last sentence**: A future study recommendation is acceptable here.

**Study-design-specific limitation templates**:

- **Healthy volunteer / screening cohort bias**: Participants in voluntary health screening programs tend to be healthier, more health-conscious, and of higher socioeconomic status than the general population. This selection bias may limit generalizability and likely underestimates event rates compared to population-based cohorts. Mitigations: report the cohort's baseline characteristics against national statistics; acknowledge the direction of bias explicitly.
- **Surveillance bias (repeated screening)**: Participants with more frequent follow-up visits have higher probability of outcome detection. If the number of follow-up visits differs between groups, this asymmetry may inflate apparent event rates in the more-screened group. Report the number of scans/visits per participant (median, IQR) and note any group imbalance in surveillance intensity.

### Conclusion (Final Paragraph or Final Sentences)

- Must align with the Purpose statement from the Introduction
- State only conclusions directly supported by Results (no over-interpretation)
- End with the clinical implication the result supports, or what it leaves open, not "further studies are needed"
- Should be a citable, quotable statement

---

## Relationship with Introduction

Discussion and Introduction are a conversation:
- Introduction foreshadows the gap
- Discussion fills that gap with your findings

The reader should be able to read the Introduction's gap statement and the Discussion's
conclusion and see a direct logical connection. If they do not connect, either the
Introduction was too broad or the Discussion overclaims.

---

## Common Mistakes

1. **Repeating Results**: Restating numbers without adding interpretation
2. **Wandering off-topic**: Discussing tangential findings not in your Results
3. **Introducing new data**: Mentioning analyses not presented in Results
   (if needed, add to Supplementary first, then reference)
4. **Over-interpretation**: Claiming causation from observational data. Under-interpretation is the opposite error: hedging a result the study measured directly (`argument.md`, section 2)
5. **Too long**: Exceeding word limits signals lack of focus
6. **Literature dump**: Paragraphs of prior study summaries with no connection to your findings
7. **Defensive limitation writing**: Every limitation immediately countered with a strength
8. **Ignoring contradictory evidence**: Not addressing studies that found opposite results
9. **Comparison words the design cannot carry**: "superior" needs a supported difference; "non-inferior" needs a pre-specified, clinically justified margin and a CI that excludes the unacceptable loss; "equivalent" needs both CI bounds inside the margin. Without a margin, report the difference with its CI and say what loss cannot be excluded. "Comparable" or "similar" after a non-significant test reads as an equivalence claim, so either support it with a margin or describe the result without it. Post hoc power computed from the observed effect does not support a "no difference" conclusion. A difference that was not statistically supported is not a "trend", a "consistent direction", "numerically higher" or a case of one method "outperforming" another; where a valid comparison was run, report the estimate with its interval, say that no difference was detected, and state what difference the interval cannot exclude; where the two results come from separate cohorts or the difference was not tested, report each estimate and state the limits of the comparison instead. An estimate from very few participants or cases is a preliminary signal and is described as one. A non-inferiority or equivalence conclusion applies only to the endpoint and level of aggregation that was tested (for example, a per-case mean across structures does not establish non-inferiority for each structure). A robustness claim from a sensitivity analysis says whether the direction, the magnitude, or both held.

---

## Stuckler's Alternative Structure (for non-radiology journals)

Some journals or fields prefer limitations before interpretation:

1. **Recap of findings**
2. **Limitations** (early — "psychologically unblock the reader")
3. **Strengths**
4. **Coherence with literature**
5. **Implications for future research**

Rationale: addressing limitations first disarms the reader's skepticism, making them
more receptive to your interpretation. Consider this structure for journals outside
the radiology tradition.

---

## Self-Check

Before finalizing Discussion:

- [ ] Within word limit (800 words for Radiology)?
- [ ] No Table/Figure citations in Discussion?
- [ ] No abbreviations in first and last paragraphs?
- [ ] First paragraph opens with the claim sentence and its key number?
- [ ] Each comparison with prior work includes: their finding, agreement/disagreement, explanation?
- [ ] Limitations are honest, specific, and say what each one does to the result, without guessing a direction?
- [ ] Conclusion matches the Introduction's purpose statement?
- [ ] No new data introduced that is not in Results?
- [ ] No AI pattern phrases ("plays a crucial role", "sheds light on")?
