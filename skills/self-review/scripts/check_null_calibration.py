#!/usr/bin/env python3
"""Power-aware null-interpretation gate (self-review §C estimand contracts).

A headline negative claim ("no synergy", "no association", "not associated",
"showed no difference") is only interpretable next to a *precision* statement —
a minimum-detectable-effect, a power calculation, an equivalence margin / TOST,
or a confidence-interval-compatibility sentence. A primary NULL that asserts
"the null was not underpowered or fragile" while the interval (e.g. interaction
OR 1.04, 95% CI 0.75–1.44) does not exclude a modest effect, with no MDE/
equivalence reported, is a Major a prose pass misses but a panel/co-reviewer
catches.

Verdict:
  CONFIRM_NULL_NO_MDE (Major)  a negative/equivalence claim sits in the Title, the findings
                               of the Abstract or the Conclusion, or a Discussion sentence
                               concludes from it ("our results suggest"), with no confidence
                               interval in its own sentence (or in the next one, when that
                               gives the estimate) and no minimum-detectable-effect,
                               power, equivalence-margin/TOST or CI-compatibility statement
                               in it or the sentences beside it.

The check is per claim SITE, not per region: a power-aware caveat next to the Abstract-Results
null does NOT license a bare "equivalence within +/-0.10" in the Conclusions. A null of a cited
study, a result restated in the Discussion ("we found no difference in weight"), and "whether X is not associated" are not headline claims.

Exit codes: 0 clean (or report-only), 1 with --strict when any Major exists, 2 usage.
Stdlib-only (json / re / argparse / pathlib).

Usage:
    python3 check_null_calibration.py --manuscript manuscript.md \
        [--out qc/null_calibration.json] [--strict] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Headline negative / equivalence claims. Anchored to a NULL conclusion, not a
# mere mention of the word "no".
NEGATIVE_CLAIM = re.compile(
    r"\bno\s+(?:significant\s+)?(?:synerg|associat|interaction|difference|effect|relationship|correlation|impact)"
    r"|\bnot\s+(?:significantly\s+)?associat(?:ed)?"
    r"|\b(?:was|were|is|are)\s+not\s+associated"
    # "was associated with neuroma but not with hallux valgus"
    r"|(?<=\bbut\s)not\s+with\b"
    r"|\bshowed\s+no\b|\bfound\s+no\b|\bdid\s+not\s+(?:differ|increase|decrease|affect|predict|improve)"
    r"|\bno\s+evidence\s+(?:of|for|that)\b"
    r"|\bhad\s+no\s+(?:significant\s+)?(?:effect|association|impact)"
    r"|\bnull\b(?:\s+(?:finding|result|association|hypothesis))"
    r"|\b(?:were|was)\s+(?:statistically\s+)?equivalent\b"
    # "No meaningful shifts in susceptibility" describes the data; a shift between groups is a null.
    r"|\bno\s+meaningful\b(?!\s+shifts?\b(?![^.]*\b(?:between|versus|vs|than|compared)\b))",
    re.IGNORECASE)

# Precision / MDE / equivalence / CI-compatibility tokens that make a null
# interpretable.
PRECISION_TOKEN = re.compile(
    r"minimum\s+detectable\s+effect|\bMDE\b|detectable\s+(?:effect|difference)"
    r"|power(?:ed)?\s+to\s+detect|statistical(?:ly)?\s+power|post[-\s]?hoc\s+power|a\s+priori\s+power"
    r"|equivalence\s+(?:margin|bound|test|range)|\bTOST\b|two\s+one[-\s]sided"
    r"|non[-\s]?inferiority\s+margin|smallest\s+effect\s+size\s+of\s+interest|\bSESOI\b"
    r"|(?:confidence\s+interval|CI)\s+(?:excludes?|is\s+compatible|includes?\s+values|rules?\s+out|cannot\s+exclude)"
    r"|compatible\s+with\s+(?:effects?|a\s+(?:clinically\s+)?(?:meaningful|modest|important))"
    r"|cannot\s+(?:exclude|rule\s+out)\s+a\b|(?<!\bnot\s)\bunder-?powered"
    r"|\bnot\s+(?:\w+ly\s+)?powered\b|adequately\s+powered\s+(?:\w+\s+){0,2}(?:is|are)\s+(?:needed|required|warranted)"
    r"|(?:cannot|could\s+not)\s+be\s+(?:excluded|ruled\s+out)|preclude[sd]?\s+(?:\w+\s+){0,2}conclusions?"
    r"|\bimprecis(?:e|ion)\b(?!\s+(?:\w+\s+){0,3}(?:measure|exposure))|limit(?:s|ed|ing)?\s+(?:the\s+)?(?:statistical\s+)?(?:precision|power)\b(?!\s+of\s+(?!(?:our|the|these|this)\b))|\binconclusive\b"
    r"|wide\s+confidence\s+interval|interval\s+(?:does\s+not\s+exclude|spans)|equivalence\s+was\s+(?:not\s+)?established",
    re.IGNORECASE)

# "Residual confounding cannot be excluded" is a caveat about bias, not about precision.
NOT_PRECISION = re.compile(r"\b(?:confounding|bias|causa\w+|misclassification)\b[^.;]{0,40}(?:cannot|could\s+not)\s+be\s+(?:excluded|ruled\s+out)", re.IGNORECASE)

# An interquartile range ("4 days [3-6]") is not one.
# "OR 1.02 (95% CI, 0.95 to 1.10)" or "HR 0.98 [0.87-1.10]": the interval printed in the claim's own sentence.
PRINTED_INTERVAL = re.compile(
    r"\b(?:CI|CrI|UI|confidence\s+intervals?|credible\s+intervals?)\b[^.;]{0,20}?\s*[-\u2212\u2013]?\d|"
    r"(?:\b(?:a?(?:HR|OR|RR)|IRR|S?MD|WMD|RD|ratio|beta)\b|(?<!\bno\s)\bdifference\b)[^;()\[\]]{0,30}?\d[^\[\]();,.]{0,12}[\[(]\s*[-\u2212]?\d+(?:\.\d+)?\s*(?:[-\u2013,]|to)\s*[-\u2212]?\d+(?:\.\d+)?\s*[\])]", re.IGNORECASE)
# "There was no difference in death. The hazard ratio was 0.98 (95% CI, 0.87-1.10)."
ESTIMATE_FOLLOWS = re.compile(r"\s*The\s+(?:[\w-]+\s+){0,3}(?:ratio|difference|HR|OR|RR|SMD|MD)\b", re.IGNORECASE)
# "HR was 0.98 (95% CI, 0.87-1.10)." Nothing else may stand in it: "HR of bleeding was ..." is another outcome.
BARE_ESTIMATE_FOLLOWS = re.compile(
    r"\s*(?:(?:adjusted|unadjusted|pooled|hazard|odds|risk|rate|mean)\s+){0,2}(?:ratio|difference|a?HR|a?OR|a?RR|IRR|SMD|MD)\s*(?:was|is|=|:|,)?\s*"
    r"[-\u2212]?\d[\d.]*%?\s*[(\[][^()\[\]]*[)\]](?:[,;]?\s*P\s*[=<>][^A-Za-z]*)?[.*]*\s*$", re.IGNORECASE)

HEADING = re.compile(r"^(#{1,6})[*\s]*(?:\d+(?:\.\d+)*\.?\s+)?(\S[^\n]*)$", re.MULTILINE)
ABSTRACT = re.compile(r"(?:structured\s+)?abstract\b", re.IGNORECASE)
CONCLUSION = re.compile(r"(?:conclusions?|interpretation|clinical\s+implications?|summary\s*$)", re.IGNORECASE)
DISCUSSION = re.compile(r"discussion\b", re.IGNORECASE)
# The parts of an abstract that state no finding. "Methods and Results" states some.
NOT_A_FINDING = (r"(?!(?:[\w ]+\s+)?methods?\s+(?:and|&)\s+(?:results|findings))(?:background|introduction|context|importance|objectives?|aims?|purpose|questions?|rationale|"
                 r"(?:materials?\s+and\s+|patients?\s+and\s+)?methods?|design|settings?|participants?|interventions?|exposures?|"
                 r"main\s+outcomes?|data\s+(?:sources?|extraction)|study\s+(?:selection|design)|trial\s+registration)\b")
NO_FINDING_HEADING = re.compile(NOT_A_FINDING, re.IGNORECASE)
# "Background: ... Results: ...", "Objective To test ... Results The ...", each on its own line or all in one paragraph.
# "Background parenchymal enhancement was not ..." is a sentence.
LABEL_END = r"(?:[\w ,&]{0,40}(?:\*\*\s*:?|:)|\s+[-\u2013\u2014]\s|\.?\s+(?-i:(?![B-Z]\s|A\s(?!total|random))[A-Z]))"
PART_LABEL = re.compile(
    r"(?:^|(?<=[.!?]\s)|(?<=[.!?]\*\*\s)|(?<=\n))\s*(?=(?:\*\*\s*)?(?:" + NOT_A_FINDING + r"|(?:methods?\s+(?:and|&)\s+|(?:measurements\s+and\s+|methodology/)?(?:main|key|principal|primary)\s+)?"
    r"(?:results|findings)\b|"
    r"conclusions?\b|interpretation\b)" + LABEL_END + ")", re.IGNORECASE)
NO_FINDING_LABEL = re.compile(r"\s*(?:\*\*\s*)?" + NOT_A_FINDING + LABEL_END, re.IGNORECASE)
LONE_LABEL = re.compile(r"\s*(?:\*\*([^*\n]{3,60})\*\*\s*:?|((?-i:[A-Z][A-Z &]{4,40})))\s*")
INLINE_CONCLUSION = re.compile(r"\s*\*{0,2}(?:Conclusions?|Interpretation)\*{0,2}\s*[:.]", re.IGNORECASE)

# A sentence ends at "." and, in most journals, at the citation after it: "effect.[12] We".
SENTENCE_END = re.compile(r"(?<!\bvs)(?<!\bal)(?<!\bi\.e)(?<!\be\.g)[.!?]\*{0,2}(?:\[[\d\s,;\u2013-]+\])?\s+(?=[\"\u201c(*]*[A-Z])")

# A Discussion restates many results whose intervals stand in the Results ("we found no difference in weight") and
# compares them with the literature. Only a sentence that concludes from the null is a headline claim there:
# "Our results suggest that the null association exists", "In conclusion, ...", "The main finding was ...".
OWN_FINDING = re.compile(
    r"^\W*(?:thus|therefore|hence|overall|accordingly)\b|\bbased\s+on\s+(?:our|these)\b|\bin\s+(?:conclusion|summary)\b|\bwe\s+(?:\w+ly\s+)?conclude[sd]?\b|\bthis\s+(?:indicates|suggests|shows|means|implies)\b|"
    r"\bto\s+conclude\b|\btaken\s+together\b|"
    r"\b(?:main|principal|key|primary|major)\s+findings?\b|"
    r"\b(?:this|these|our|the\s+(?:present|current))\s+(?:[\w-]+\s+){0,3}?(?:study|trial|analys[ei]s|meta-analys[ei]s|review|findings?|results?|data)(?:\s+|,[^,.;]{3,60},\s+)"
    r"(?:ha(?:s|ve|d)\s+)?(?:\w+ly\s+|also\s+)?(?:found|finds?|show(?:s|ed|n)?|conclude[sd]?|suggest(?:s|ed)?|demonstrate[sd]?|indicate[sd]?|reveal(?:s|ed)?|"
    r"confirm(?:s|ed)?|support(?:s|ed)?|provide[sd]?)\b", re.IGNORECASE)
OPENING_FINDING = re.compile(r"In\s+(?:this|our|the\s+present)\s+(?:[\w-]+\s+){0,5}?(?:study|trial|analysis|meta-analysis|review|cohort)\b")
# "Our findings support those of an earlier trial, which found no difference": the null is the other study's.
OTHER_STUDY = re.compile(
    r"\b(?:et\s+al|those\s+of|(?<!compared\swith\s)(?<!compared\sto\s)(?<!unlike\s)(?<!contrary\sto\s)(?:previous|prior|earlier|other|another|large|recent|the\s+[A-Z][\w-]+)\s+(?:[\w-]+\s+){0,2}"
    r"(?:trials?|stud(?:y|ies)|reports?|work|analys[ei]s|reviews?|cohorts?))\b(?![^.]*\bwe\s+(?:\w+ly\s+)?(?:found|observed|show\w*|saw)?\s*$)", re.IGNORECASE)
# "no difference in baseline age", "baseline characteristics did not differ", "did not differ at baseline" describe the groups.
BASELINE_SUBJECT = re.compile(r"\W*(?:the\s+)?baseline\s", re.IGNORECASE)
BASELINE = re.compile(r"s?\s*(?:in|for)\s+(?:the\s+|any\s+)?baseline\b|[^.;,]{0,40}\bat\s+baseline\b", re.IGNORECASE)
# Both describe the groups only when they compare them. "Baseline aspirin use was not associated with mortality" and
# "baseline aspirin use made no difference to mortality" are results.
_IN_OUTCOME = (r"(?:to|for|in)\s+(?:(?!(?:baseline|predicted|expected|estimated)\b)[\w-]+\s+){0,3}?"
               r"(?:mortality|deaths?|survival|outcomes?|prognosis|recurrence|relapse|progression|incidence)\b(?!\s+(?:risk\s+)?(?:scores?|predictions?))")
COMPARES_GROUPS = re.compile(
    rf"(?:(?:showed|found)\s+)?no\s+(?:evidence\s+(?:of|for|that)\s+)?(?:(?!association|effect|relationship)[\w-]+\s+){{0,3}}?"
    rf"(?:differ(?:ences?|ed)?|imbalances?)\b(?!\s+{_IN_OUTCOME})"
    r"|(?:(?:was|were)\s+not|not|(?:(?:showed|found|had)\s+)?no|did\s+not\s+(?:predict|affect))\s+(?:evidence\s+of\s+(?:an?\s+)?)?(?:(?!and\b|but\b)[\w-]+\s+){0,3}?"
    r"(?:(?:associat|relat|correlat)\w+\s+(?:with|to)\s+)?(?:the\s+)?(?:(?:group|treatment|study|arm|trial|intervention)\s+)?"
    r"(?:assignment|allocation|randomi[sz]ation|(?:treatment|study|intervention|trial)\s+(?:groups?|arms?)|group\s+membership)\b"
    rf"|did\s+not\s+differ\b(?!\s+{_IN_OUTCOME})|(?:was|were)\s+(?:statistically\s+)?equivalent\b", re.IGNORECASE)
# "no evidence of disease" is an outcome; "no evidence of publication bias" and a rejected null hypothesis are no null result.
NOT_A_NULL = re.compile(r"\s*(?:(?:residual|active|recurrent|persistent|progressive|distant)\s+(?:\w+\s+)?|\w*metasta\w+|disease|recurrence|progression|publication\s+bias|"
                        r"small[- ]study|(?:\w+\s+)?heterogeneity|inconsistency)\b|\s*(?:\w+\s+){0,3}(?:rejected|tested)\b", re.IGNORECASE)
# "whether X is not associated", "would have had no effect", "should not be interpreted as evidence that".
NOT_ASSERTED = re.compile(
    r"(?<!regardless\sof\s)(?<!irrespective\sof\s)\bwhether\b[^,;]*$|\bwould\s+(?:have\s+)?$|\b(?:should|must|can|could|does|do)\s*not\s+(?:be\s+)?"
    r"(?:interpret\w*|taken|read|regarded|mean|imply|prove|establish)\b[^;]*$", re.IGNORECASE)


def _has_own_interval(sentence: str, start: int, end: int) -> bool:
    """An interval after the claim, or before it in the same clause: in "associated with neuroma (95% CI, 0.6 to 0.8)
    but not with hallux valgus" the interval is the other result's."""
    if ESTIMATE_FOLLOWS.match(sentence) and PRINTED_INTERVAL.search(sentence[:start]):
        return True  # "The hazard ratio was 0.98 (95% CI, 0.87-1.10) and aspirin was not associated with stroke."
    clause = re.split(r"[;,)\]]\s*(?:but|whereas|while|although|and)\b|;", sentence[:start] + "\0")[-1]
    if re.match(r"\s*(?:but|whereas|while|although)\b", clause) or sentence[:start].rstrip().endswith(("but", "with")):
        clause = ""
    # "Although it did not improve survival, it reduced pain (...)": the other half carries the interval.
    turn = r"\b(?:but|whereas|while(?!\s+(?:in|on|at)\b)|although|however)\b|,\s+and\b(?!\s+the\s+(?:difference|ratio|hazard|odds|risk))"
    if re.match(r"\W*(?:although|though|while|whereas)\b", sentence, re.IGNORECASE):
        turn += r"|,\s+(?=[a-z])"
    after = re.split(turn, sentence[end:])[0]
    return bool(PRINTED_INTERVAL.search(after) or PRINTED_INTERVAL.search(clause))


# A GRADE rating weighs imprecision: "no evidence of benefit, with moderate certainty", in a paper that rates its evidence.
GRADE_RATING = re.compile(r"\b(?:low|moderate)[-\s]+(?:to[-\s]+\w+[-\s]+)?certainty\b|\bhigh[-\s]+certainty\s+evidence\b", re.IGNORECASE)
RATES_EVIDENCE = re.compile(r"\bGRADE\b|\b(?i:certainty\s+of\s+(?:the\s+)?evidence|certainty\s+evidence)\b")

RESTATED_NULL = re.compile(
    r"\bno\s+(?:statistically\s+)?(?:significant\s+)?(?:difference|effect|association|change|improvement)|\b(?:did|was|were)\s+not\b", re.IGNORECASE)
OBJECT_END = re.compile(r"[.,;:(]|\b(?:but|and|or|vs|versus|compared|than|relative|during|after|before|among|at|when|while|although|over|within|between)\b", re.IGNORECASE)
# "no difference in mortality among patients with diabetes": the result is about some of them.
PART_OF_PATIENTS = re.compile(r"\bsubgroups?\b|\b(?:among|in)\s+(?:the\s+)?(?:patients|women|men|participants|adults|children|people|those)\s+(?:with(?:out)?|aged|who|older|younger)\b", re.IGNORECASE)
BETWEEN_GROUPS = re.compile(r"\b(?:between|across)\s+(?:the\s+)?(?:\w+\s+)?(?:groups|arms)\b")
NEXT_RESULT = re.compile(
    r";|(?<=[)\]]),?\s+(?:and|but|whereas|while|although)\b|,\s+(?:and|but|whereas|while|although)\b"
    r"|\b(?:and|but)\s+(?=(?:[\w-]+\s+){0,3}(?:was|were|did|had|improved|reduced|increased|decreased|lowered|raised)\b)", re.IGNORECASE)
COMPARED_ARMS = re.compile(r"\b(?:between|with|for|of|vs|versus|than|compared)\b", re.IGNORECASE)
GENERIC_SUBJECT = {"treatment", "therapy", "intervention", "administration", "addition", "adding", "program", "programme", "skills", "training", "with", "this", "that", "overall"}
SMALL_WORDS = {"with", "of", "the", "in", "on", "for", "to", "a", "an", "any", "a", "their", "its", "from", "significantly"}


def _abstract_gives_interval(sentence: str, start: int, end: int, results: list[str]) -> bool:
    """The abstract's conclusion restates a null of its own Results, where the same outcome stands with its interval:
    "did not improve weight loss" after "no difference in weight loss (0.03 [95% CI, -0.05 to 0.10])"."""
    cut = OBJECT_END.search(sentence, end)
    if cut and cut.group(0).lower() in ("and", "or", "among", "within"):
        return False  # "survival or quality of life", "survival among women": more, or less, than the result covers
    named = sentence[end:cut.start() if cut else len(sentence)]
    subject = {w.lower() for w in re.findall(r"\b(?:[\w-]{4,}|[A-Z])\b", re.split(r"[,;]", sentence[:start])[-1])}
    words = [w for w in re.findall(r"[^\W_]+(?:[-/][^\W_]+)*", named.lower()) if w not in SMALL_WORDS]
    if not words:
        return False
    # "at 1 year" must be the time of that result too.
    when = re.findall(r"\b\d+[-\s]*(?:day|week|month|year|hour)", re.split(r"\b(?:but|and|while|whereas)\b|;", sentence[end:])[0], re.IGNORECASE)
    labels = {w for w in subject if len(w) == 1}
    outcome = r"(?:^|(?<=[,;(])|\b(?:in|the|of|for|on|and|overall|with))\s*" if len(words) == 1 else r"\b"
    for s in results:
        m = RESTATED_NULL.search(s)
        if (any(w.lower() not in s.lower() for w in when) or PART_OF_PATIENTS.search(s) or OTHER_STUDY.search(s)
                or labels - {w.lower() for w in re.findall(r"\b[A-Z]\b", s)}):
            continue
        # "Drug A had no effect on pain (...)" does not answer for "Drug B had no effect on pain".
        if m and not re.match(r"\W*There\b", s) and not BETWEEN_GROUPS.search(s):
            own = {w.lower() for w in re.findall(r"\b(?:[\w-]{4,}|[A-Z])\b", s[:m.start()])}
            if not subject <= own:
                continue
        # "There was no difference in pain between aspirin and placebo (...)" does not answer for ibuprofen.
        if m and re.match(r"\W*There\b", s) and COMPARED_ARMS.search(s) and not BETWEEN_GROUPS.search(s):
            if not subject - GENERIC_SUBJECT <= {w.lower() for w in re.findall(r"\b(?:[\w-]{4,}|[A-Z])\b", s)}:
                continue
        if not m:
            continue
        # "Aspirin did not improve pain (0.1 [95% CI, ...]) and survival was better" gives no interval for survival.
        a = max((t.end() for t in NEXT_RESULT.finditer(s) if t.end() <= m.start()), default=0)
        turn = NEXT_RESULT.search(s, m.end())
        b = turn.start() if turn else len(s)
        if all(re.search(outcome + re.escape(w) + r"\b", s[a:b], re.IGNORECASE) for w in words) and (
                _has_own_interval(s[:b], m.start(), m.end())):
            return True
    return False


def _rated_claim(sentence: str, start: int, end: int) -> bool:
    """The GRADE rating is of this null result: not in "reduced pain with moderate certainty and had no effect on
    mortality", but in "moderate-certainty evidence that X reduced pain and had no effect on mortality"."""
    half = re.split(r"\b(?:but|whereas|while)\b|;", sentence[:start])[-1]
    if re.search(rf"(?:{GRADE_RATING.pattern})" + r"[^.;]{0,20}\b(?:that|shows?|showed|suggests?|suggested|indicates?|indicated)\b", half, re.IGNORECASE):
        return True
    a = max((t.end() for t in NEXT_RESULT.finditer(sentence) if t.end() <= start), default=0)
    turn = NEXT_RESULT.search(sentence, end)
    return bool(GRADE_RATING.search(sentence[a:turn.start() if turn else len(sentence)]))


def _sentences(paragraph: str) -> list[str]:
    out, start = [], 0
    for m in SENTENCE_END.finditer(paragraph):
        out.append(paragraph[start:m.end()].strip())
        start = m.end()
    return [s for s in out + [paragraph[start:].strip()] if s]


def headline_paragraphs(text: str) -> list[tuple[str, str]]:
    """(place, paragraph) for the title, the findings of the abstract, the conclusions and the Discussion.
    A text with none of these is read whole."""
    heads = list(HEADING.finditer(text))
    if heads:
        out = [("title", heads[0].group(2).rstrip("*: "))]
    else:
        out = [("title", next((x.strip() for x in text.splitlines() if x.strip()), ""))]
    place, depth, found = None, 0, False
    for i, h in enumerate(heads):
        level, name = len(h.group(1)), h.group(2).rstrip("*: \t")
        if place is None or level <= depth:
            depth = level
            place = ("abstract" if ABSTRACT.match(name) else "conclusion" if CONCLUSION.match(name)
                     else "discussion" if DISCUSSION.match(name) else None)
            here = place
        elif place == "abstract":
            here = None if NO_FINDING_HEADING.match(name) else "abstract"
        else:
            here = "conclusion" if CONCLUSION.match(name) else place
        body = text[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        found = found or here is not None
        paragraphs = [p for p in re.split(r"\n\s*\n", body) if p.strip()]
        if here == "abstract":
            paragraphs = [part for p in paragraphs for part in ([p] if LONE_LABEL.fullmatch(p) else PART_LABEL.split(p)) if part.strip()]
        label: str | None = ""  # a bold line of its own ("**Results**") names the paragraphs after it
        for para in paragraphs:
            alone = LONE_LABEL.fullmatch(para)
            if alone:
                label = ("conclusion" if CONCLUSION.match((alone.group(1) or alone.group(2))) else
                         None if place == "abstract" and NO_FINDING_HEADING.match((alone.group(1) or alone.group(2))) else "")
            elif label != "" and here:
                if label:
                    out.append((label, para))
            elif INLINE_CONCLUSION.match(para):
                out.append(("conclusion", para))
            elif here and not para.lstrip().startswith("|") and not (here == "abstract" and NO_FINDING_LABEL.match(para)):
                out.append((here, para))
    if not found and len(out) == 1:
        out += [("text", p) for p in re.split(r"\n\s*\n", text)]
    return [(where, re.sub(r"\s+", " ", p).strip()) for where, p in out if p.strip()]


PLACE_NAME = {"title": "Title", "abstract": "Abstract", "conclusion": "Conclusion",
              "discussion": "Discussion, as a conclusion of this study", "text": "text"}


def check(text: str) -> list[dict]:
    text = re.sub(r"(?<=\d)\u00b7(?=\d)", ".", text)  # the Lancet's decimal point
    claims: list[dict] = []
    seen: set[str] = set()
    places = headline_paragraphs(text)
    rated = bool(RATES_EVIDENCE.search(text))
    concluded = any(place == "conclusion" for place, _ in places)
    in_abstract = [s for place, para in places if place == "abstract" for s in _sentences(para)]
    opening = next((para for place, para in places if place == "discussion"), None)
    for place, para in places:
        sentences = _sentences(para)
        for i, sentence in enumerate(sentences):
            for nm in NEGATIVE_CLAIM.finditer(sentence):
                before = sentence[:nm.start()]
                # "We examined whether X helps and found no association": the finding starts after "and".
                asserted = "" if re.search(r"\b(?:and|but)\s+(?:we\s+|there\s+(?:was|were)\s+|it\s+)?$", before[-40:]) else before[-400:]
                about_groups = (BASELINE.match(sentence, nm.end()) or BASELINE_SUBJECT.match(before)) and not re.search(r"\bma(?:d|k)es?\s+$", before) and COMPARES_GROUPS.match(sentence, nm.start())
                if (NOT_ASSERTED.search(asserted) or about_groups
                        or (re.match(r"no\s+evidence|null", nm.group(0), re.IGNORECASE) and NOT_A_NULL.match(sentence, nm.end()))):
                    continue
                if place == "discussion":
                    own = list(OWN_FINDING.finditer(before + nm.group(0)))
                    # "Our results show a benefit, although two trials found no difference": the subject is the other trials.
                    cited = own and own[-1].end() <= len(before) and re.search(r"\b(?:trials?|stud(?:y|ies)|reviews?|cohorts?)\s*$", before)
                    # Without a Conclusion, "In this trial, aspirin did not improve survival" opening the Discussion is the headline.
                    if not concluded and para is opening and i == 0 and OPENING_FINDING.match(sentence):
                        own = own or [OPENING_FINDING.match(sentence)]
                    if not own or cited or OTHER_STUDY.search(before, own[-1].end()):
                        continue
                # A precision statement counts in the claim's own sentence and the ones beside it,
                # not in another section; a printed interval counts in the claim's own sentence, or in the
                # next one when that gives the estimate ("The hazard ratio was ...").
                beside = " ".join(sentences[max(0, i - 1):i + 2])
                estimate = sentences[i + 1] if i + 1 < len(sentences) and (
                    ESTIMATE_FOLLOWS.match(sentences[i + 1]) or BARE_ESTIMATE_FOLLOWS.match(sentences[i + 1])) else ""
                about = re.search(r"\bfor\s+(?:the\s+)?(\w+)", estimate)
                if about and about.group(1).lower() not in sentence.lower():
                    estimate = ""  # "no effect on stroke. The odds ratio for bleeding was ...": another outcome
                if (PRECISION_TOKEN.search(NOT_PRECISION.sub("", beside)) or PRINTED_INTERVAL.search(estimate)
                        or _has_own_interval(sentence, nm.start(), nm.end())):
                    continue
                if rated and _rated_claim(sentence, nm.start(), nm.end()):
                    continue
                if place == "abstract" and _abstract_gives_interval(sentence, nm.start(), nm.end(), in_abstract):
                    continue
                # "coincided with fewer X but not with fewer Y" describes two trends, not a test.
                if nm.group(0).lower() == "not with" and re.search(r"\bcoincid\w+\s+with\b[^.;]*$", before):
                    continue
                key = re.sub(r"\s+", " ", nm.group(0).strip().lower())
                if key in seen:
                    continue
                seen.add(key)
                claims.append({
                    "verdict": "CONFIRM_NULL_NO_MDE",
                    "severity": "Major",
                    "detail": (f"a headline negative/equivalence claim ('{nm.group(0).strip()}') in the "
                               f"{PLACE_NAME[place]} has no confidence interval in its sentence and no minimum-detectable-"
                               f"effect, power, equivalence-margin/TOST, or CI-compatibility statement beside it; a "
                               f"non-significant result is not evidence of no effect without one "
                               f"(a caveat elsewhere in the manuscript does not cover this claim site)"),
                    "where": sentence[max(0, nm.start() - 60):nm.end() + 100].strip()[:160],
                })
    return claims


def analyze(manuscript: str) -> dict:
    p = Path(manuscript)
    if not p.is_file():
        sys.stderr.write(f"ERROR: manuscript not found: {manuscript}\n")
        sys.exit(2)
    claims = check(p.read_text(encoding="utf-8"))
    n_major = sum(1 for c in claims if c["severity"] == "Major")
    return {
        "manuscript": str(p),
        "claims": claims,
        "summary": {
            "n_claims": len(claims),
            "n_major": n_major,
            "n_flag": len(claims) - n_major,
            "verdict": "MAJOR_CANDIDATE" if n_major else "OK",
        },
    }


def render(result: dict) -> str:
    lines = ["| Check | Severity | Detail |", "|---|---|---|"]
    for c in result["claims"]:
        lines.append(f"| {c['verdict']} | {c['severity']} | {c['detail']} |")
    if len(lines) == 2:
        lines.append("| (none) | — | no headline null lacks a precision/MDE statement |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Power-aware null-interpretation gate (§C).")
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--out", help="write JSON artifact to this path")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any Major claim exists")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout table")
    args = ap.parse_args()

    result = analyze(args.manuscript)

    if not args.quiet:
        print("=" * 41)
        print(" Null Calibration (§C)")
        print("=" * 41)
        print(render(result))
        print()
        s = result["summary"]
        if s["n_major"]:
            print(f"MAJOR candidate: {s['n_major']} headline null without a precision/MDE statement.")
        else:
            print("OK: no headline null lacks a precision/MDE statement.")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"detector": "check_null_calibration", **result}, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"\nwrote {args.out}")

    return 1 if (args.strict and result["summary"]["n_major"]) else 0


if __name__ == "__main__":
    sys.exit(main())
