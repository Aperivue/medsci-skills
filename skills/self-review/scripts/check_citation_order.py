#!/usr/bin/env python3
"""Citation-ORDER gate — numbered floats and the in-text reference series (journal technical-check pass).

Journals (KJR, Radiology, AJR, and most others) require that numbered floats be
**cited in ascending order of first appearance** in the narrative text, evaluated
per series independently:

    main Tables   (Table 1, 2, 3, …)
    main Figures  (Figure 1, 2, 3, …)
    Suppl. Tables (Table S1, S2, … / Supplementary Table S1, …)
    Suppl. Figures(Supplementary Figure S1, … / Figure S1, …)

The same Vancouver discipline governs a FIFTH series the float scan never saw: the
**in-text reference numbers** ("[12]", "[4–11]"). They too must ascend by first
appearance, be contiguous from 1, and reach the reference-list length. A citeproc
manuscript renumbers "[@key]" at render and so has no numbers to check here; but a
HAND-TYPED "[N]" manuscript (the Word/Zotero placeholder path) has no gate at all,
and an out-of-order or gapped reference series is a desk-check reject just like an
out-of-order table.

This is a deterministic, pre-peer-review desk/technical-check item: editorial
offices "unsubmit" manuscripts for it before a reviewer ever sees them. Existing
self-review gates lint xref *resolution* (does the callout resolve to a section)
but never *order*.

What it does: scans the NARRATIVE body (everything before the first float-definition
/ back-matter section header — Figure Legends, Tables, Supplementary, References —
so a legends block that lists figures in order does not mask an out-of-order body),
extracts the first-citation position of every numbered float per series AND of every
bracketed reference number, EXPANDS ranges ("4–11" → 4..11 — so a number inside a
rendered range is never read as a false gap), and flags any series whose first-
appearance sequence is not ascending (or, for references, is gapped or overruns the list).

Verdicts:
  CITATION_ORDER (Major)  a float series is cited out of numerical order (e.g., Table 3
                          first-cited before Table 1, or Suppl. Tables cited
                          S3, S1, S2, …). Technical-check-fatal.
  CITATION_GAP  (Minor)   a float series' cited numbers are not contiguous from 1
                          (a possible missing / mis-numbered float). Report-only.
  REFERENCE_ORDER (Major) in-text reference numbers are cited out of order (e.g. [12]
                          before [5]) — the Vancouver list is mis-numbered. Ranges are
                          expanded first, so a re-citation inside "[4–11]" is not a fault.
                          References first cited in a table, its note, a caption or a box are
                          left out: their place in the file does not show their order.
  REFERENCE_GAP (Minor)   cited reference numbers are not contiguous from 1 (a number
                          never cited) — a missing or mis-numbered citation. Report-only.
  REFERENCE_COUNT_MISMATCH  the highest cited reference overruns the reference-list length
        (Major/Minor)     ([N] resolves to nothing → Major dangling), or the list has
                          trailing entries never cited (→ Minor). Needs a numbered list.
  UNCITED_FLOAT (Minor)   a float that HAS a legend/caption in the back matter is never
                          cited anywhere in the narrative body — a display item the reader
                          is never pointed to (uncited supplements/tables/figures are a
                          recurrent reviewer/technical-check rejection). Report-only.
  DANGLING_SECTION_XREF   an in-text "Section N" / "Section N.M" reference has no
        (Major)           matching numbered heading — the common case being a
                          journal that typesets UNNUMBERED headings, where every
                          such reference dangles at production. Name the heading
                          instead of a number. ("Supplementary/Appendix Section N"
                          is exempt — it points at the supplement.)

Fix: renumber the series by first-citation order (and reorder the float/supplement
document + remap ALL cross-references, expanding ranges like "S12–S15" by hand and
leaving non-float "S1–S6" sensitivity-spec labels untouched), or rephrase to remove
the early out-of-order citation.

INPUT
  --manuscript  manuscript markdown/text (required).
  --include-back-matter  also scan back-matter sections (legends/refs) — off by default.

OUTPUT
  stdout table and, with --out, a JSON artifact {manuscript, claims[], summary}.

Stdlib-only (re / json / argparse / pathlib). Exit codes: 0 clean (or report-only),
1 Major claim(s) found (with --strict), 2 input/usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from _frontmatter import strip_frontmatter

# A back-matter / float-definition section header. Everything from the first such
# header onward is excluded from the body citation-order scan (legends list floats
# in order by construction; references are not citations).
BACK_MATTER_RE = re.compile(
    r"(?im)^#{1,6}\s*\**\s*"
    r"(figure\s+legends?|figure\s+captions?|table\s+legends?|table\s+captions?|"
    r"tables?|supplementary|supplement|references|bibliography)\b")

# The panel letters that may follow a number: "1A", "1a-c", "1A, B", "1A and B".
PANEL = r"(?:[A-Z]\b(?:\s*(?:,\s*and|,|&|–|-|and)\s*[A-Z]\b)*)?"
# "In Figure 2A, 12 patients had": after a comma, a number that counts people or things is not a figure.
NOT_A_COUNT = (r"(?!\d+(?:\.\d+)?\s*(?:%|\(\d|(?:of\s+(?:the\s+)?\d+\s+)?(?:[a-z-]+\s+)?(?:patients|participants|subjects|"
               r"women|men|children|infants|adults|people|individuals|cases|controls|lesions|nodules|tumou?rs|studies|scans|"
               r"images|eyes|samples|readers|events|deaths|years|months|weeks|days|hours|minutes|mm|cm)\b))")
# A "Table(s)/Figure(s)/Fig(s). <numlist>" mention. numlist = S?<digits> tokens joined by
# comma / ampersand / en-dash / hyphen / "and". Captures the kind word + the list.
MENTION_RE = re.compile(
    r"(?<!Extended Data )\b(Tables?(?=\s)|Figures?(?=\s)|Figs?\.|Figs?(?=\s))\s*"
    r"(S?\d+" + PANEL + r"(?:\s*(?:(?:,\s*and|,|&|and)\s*" + NOT_A_COUNT + r"|(?:–|-)\s*)S?\d+" + PANEL + r")*)"
    r"(?!\s+(?:of|in|from)\s+(?:(?-i:[A-Z])[\w-]+\s+(?:et\s+al|and\s+colleagues)|the\s+(?:paper|study|article|work)\s+(?:by|of)\b|ref\b|\[\d))", re.IGNORECASE)

# One citation token inside a numlist: optional S-prefix, a number, and an optional
# "A–B" range tail. Ranges MUST be expanded before ordering/gap analysis — an
# endpoint-only read of "4–11" as {4, 11} both hides the interior (5..10) and reports
# every interior number as a false gap. Shared by the float scan and the reference scan.
TOKEN_RANGE_RE = re.compile(r"(S?)(\d+)(?:\s*[–—-]\s*(S?)(\d+))?", re.IGNORECASE)


def _expand_numlist(numlist: str):
    """Yield (supp_bool, number, offset) for every number in a citation numlist,
    expanding an "A–B" range to A..B. offset is the token's start within numlist so a
    caller can recover first-appearance position; a range's members share the range
    token's offset. The S-prefix of a range is taken from its start token. An inverted
    or absurdly wide (> 500) range degrades to its two endpoints rather than expanding."""
    for m in TOKEN_RANGE_RE.finditer(numlist):
        supp = bool(m.group(1))
        a = int(m.group(2))
        if m.group(4) is not None:
            b = int(m.group(4))
            if a <= b <= a + 500:
                for k in range(a, b + 1):
                    yield supp, k, m.start()
            else:
                yield supp, a, m.start()
                yield bool(m.group(3)) or supp, b, m.start(4)
        else:
            yield supp, a, m.start()


# An in-text numbered reference citation: a bracketed numlist ("[12]", "[4,5]",
# "[4–11]"). Guards against the other square-bracket syntaxes: a wikilink "[[1]]"
# (leading "["), an image "![alt]" (leading "!"), a markdown link "[1](url)" or link-
# definition "[1]:" (trailing "(" / ":"), and a footnote "[^1]" (the "^" is not a digit,
# so it never matches). Only the bracketed Vancouver form is scanned — parenthetical
# "(1)" is left alone: it is indistinguishable from equation, panel, group-size and
# CI-bound numbers.
# "[18]: the authors" and "[27] (see below)" are citations, and so are "[5] [6]".
REF_CITE_RE = re.compile(r"(?<![\[!])\[(\d[\d\s,;&–—-]*)\](?!\((?:https?:|www\.|[#/.]|[^\s()]*[./#])[^\s()]*\))"
                         r"(?!:\s*(?:<|https?:|www\.|[#/]))")
# A numbered entry in the reference list ("1. …", "[1] …", "1) …").
REF_LIST_ITEM_RE = re.compile(r"(?m)^\s{0,3}(?:\[(\d+)\]|(\d+)[.)])\s+\S")
# Below this many distinct in-text reference numbers there is too little signal to tell
# a Vancouver citation apart from a stray "[1]", so the reference-series check stays silent.
REF_MIN_DISTINCT = 3

# "58 [50-65] years" after "median (IQR) age": an interval in square brackets, not references 50-65.
INTERVAL_WORD_RE = re.compile(r"\b(?:IQR|interquartile|median|range|quartiles?|CI|confidence\s+interval)\b", re.I)
SINGLE_RANGE_RE = re.compile(r"\s*(\d+)\s*[–—-]\s*(\d+)\s*")


# "mean [SD] age, 39 [11] years": the label in square brackets says what the brackets after a number hold.
BRACKET_LEGEND_RE = re.compile(r"\[\s*(?:SDs?|SEs?|SEM|IQRs?|range|min(?:imum)?\s*[-\u2013,]\s*max(?:imum)?|(?:95\s*%\s*)?CIs?|%|n|No\.?)\s*\]", re.I)
# No reference list reaches this number: "[24-1950]" is a range and "[1995-2002]" the years of a scanner.
REF_NUMBER_MAX = 999


def _is_not_reference(text: str, m: "re.Match") -> bool:
    """Square brackets that hold a value: "[0, 1]", "[1995-2002]", "39 [11] years", "by [47-48] people" in a quotation."""
    numbers = [int(n) for n in re.findall(r"\d+", m.group(1))]
    if 0 in numbers or (max(numbers) > REF_NUMBER_MAX and (len(numbers) > 1 or 1900 <= numbers[0] < 2100)):
        return True
    if re.match(r"\s*=\s*[-\u2212]?\d", text[m.end():]):
        return True  # degrees of freedom: "QE[127] = 151.48"
    values = re.fullmatch(r"\s*\d+(?:\s*,\s*\d+)+\s*", m.group(1))
    if values and (len(set(numbers)) == 1 or (len(numbers) == 3 and len(set(numbers)) == 2 and min(numbers) >= 16)):
        return True  # "[160, 160, 128] voxels": a size; a citation does not name one reference twice
    before = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
    # "| Score, mean (SD) [No.] | 4.9 (1.2) [704] |": the row label says what the cell holds.
    if before.lstrip().startswith("|") and re.search(r"\d\)?\s*$", before) and BRACKET_LEGEND_RE.search(before.split("|")[1]):
        return True
    if before.rfind("\u201c") > before.rfind("\u201d") and re.match(r"\s+\w", text[m.end():]) and "\u201d" in text[m.end():].split("\n", 1)[0]:
        return True  # inside a quotation: a prompt or a questionnaire item, not this paper's citation
    sentence = re.split(r"(?<=[.!?])\s+(?=[A-Z])", before)[-1]
    return bool(re.search(r"(?<![\w-])(?!(?:19|20)\d\d\s)\d+(?:\.\d+)?\s+$", sentence) and BRACKET_LEGEND_RE.search(sentence))


def _percent_counts(text: str, length: "int | None") -> set[int]:
    """Where "(60.5% [712])" gives the count behind a percentage. Two such numbers at more than twice the length of
    the reference list, or one of them at 100 or more, show that the paper writes counts this way; a mistyped citation does not."""
    found = [m for m in REF_CITE_RE.finditer(text) if m.group(1).strip().isdigit() and text[m.end():m.end() + 1] == ")"
             and re.search(r"\(\s*\d+(?:\.\d+)?\s?%\s+$", text[max(0, m.start() - 12):m.start()])]
    large = [int(m.group(1)) for m in found if length is not None and int(m.group(1)) > 2 * length]
    if not (len(large) > 1 or any(n >= 100 for n in large)):
        return set()
    return {m.start() for m in found}


def _is_interval(text: str, m: "re.Match") -> bool:
    ends = SINGLE_RANGE_RE.fullmatch(m.group(1))
    if not ends:
        return False
    line = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
    line = re.sub(r"(\d)\s*(?:\u00b1|\+/-)\s*\d+(?:\.\d+)?(\s*)$", r"\1\2", line)  # "60.2 \u00b1 15.6 [36-100]"
    value = re.search(r"(?<![\w.-])(\d+(?:\.\d+)?)\s?(?:%|years?|months?|weeks?|days?|hours?|min(?:utes)?|[mcµμ]?m|[kmµμ]?g|m[Ll]|points?)?(?:(?<=\d)\s?|\s)$", line)
    # In a table cell the interval stands beside its estimate, with the unit in the row label.
    # In text a P value or an n may follow it: "62 [55-70] (P = .03)".
    if value and (line.lstrip().startswith("|") or re.search(r"\(\s*[\d.]+% $", line) or re.match(r"\s*\(\s*(?:[Pn]\s*[=<>]|range|IQR)", text[m.end():], re.I)) and int(ends.group(1)) <= float(value.group(1)) <= int(ends.group(2)):
        return True
    # The estimate lies inside its own interval; "after 2020 [3-5]" does not.
    return bool(value and int(ends.group(1)) <= float(value.group(1)) <= int(ends.group(2))
                and INTERVAL_WORD_RE.search(line[-160:]))


# "**Fig. 3.** Survival": a caption set between the paragraphs, not a citation.
FIG_CAPTION_RE = re.compile(r"\s{0,3}[*_]*Figs?\.?\s*S?\d+[a-z]?(?:\s*[.:|]|\s*[*_]{1,2}(?:\s|$)|\s+(?-i:[A-Z]))", re.I)

# A note under a table: "aExpert review", "*P < .05", "Abbreviations: ...", "Data are mean (SD)", "RCT, randomized ...; ...".
TABLE_NOTE_RE = re.compile(
    r"\s*(?:<sup>|[*_]{0,2}(?:Abbreviations?\b|(?:Notes?|Source)\s*[*_]{0,2}[.:])|\*(?=[^\W_])(?![^*\n]*\*)|[\u2020\u2021\u00a7\u00b6^]|[a-h](?:[A-Z]|\s[A-Z])|"
    r"(?:Values?|Data)\s+(?:are|represent|in\s+(?:parentheses|brackets))\s+(?:the\s+)?(?:n\b|no\.|numbers?|counts?|means?|medians?|percent\w*|(?:presented|given|shown|expressed|reported)\s+as\s+(?:the\s+)?(?:n\b|no\.|numbers?|counts?|means?|medians?|percent\w*))|"
    r"Plus-minus\b|[A-Z][\w-]*[A-Z][\w-]*\s?(?:[,:]\s[^;\[\n]{3,80};|=\s[^;,\[\n]{3,60}[,;]))")
BOX_CAPTION_RE = re.compile(r"\s*[*_]*Box\s+\d+\b[^\n]*[*_]{2}\s*$", re.I)
# "**Table 1** summarizes the earlier trials [7]" is text; "**Table 1** Baseline data" is a caption.
CAPTION_RE = re.compile(r"\s{0,3}[*_]*(?:Fig(?:ure)?s?|Tables?)\.?\s*S?\d+[a-z]?(?:\s*[.:|]|\s*[*_]{1,2}(?:\s*$|\s+(?-i:(?![a-z])))|\s+(?-i:[A-Z][a-z]))", re.I)


def _float_spans(text: str) -> list[tuple[int, int]]:
    """Where tables with their notes, figure captions and boxes stand. Journals number the references that only a
    float cites where the float is mentioned, or after those of the text, so their place in the file shows no order."""
    spans, pos = [], 0
    after_table = in_caption = False
    box = 0  # paragraphs of a box still to come: its first, and the list items after it
    blank = True
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if not stripped:
            in_caption, blank = False, True
            pos += len(line)
            continue
        if stripped.startswith("#"):
            box = 0
        elif BOX_CAPTION_RE.match(line):
            box = 2
        elif box and blank:
            box = 1 if box == 2 or re.match(r"(?:[-*\u2022]|\d+[.)])\s", stripped) else 0
        in_caption = in_caption or (blank and bool(CAPTION_RE.match(line)))
        row = stripped.startswith("|")
        note = after_table and bool(TABLE_NOTE_RE.match(line))
        if row or note or box or in_caption:
            spans.append((pos, pos + len(line)))
        if in_caption and re.search(r"\w{3,}\W*[*_]{2}$", stripped):
            in_caption = False  # "**Figure 1. Flow.**" ends there; the line after it is text
        after_table, blank = row or note, False
        pos += len(line)
    return spans


# "supplementary table 5", "Supplementary Table 5": the supplement's own series, like "Table S5".
SUPP_BEFORE_RE = re.compile(r"\b(?:supplement(?:ary|al)(?:[ \t]+(?:material|appendix|data|file|information)s?)?|suppl\.?|online|(?:data[ \t]+)?supplement|appendix)[ \t]+$|"
                            r"\b(?:supplement(?:ary|al)[ \t]+(?:material|appendix|data|file|information)s?|data[ \t]+supplement|online[ \t]+resource[ \t]+\d+),?[ \t]+$", re.I)

SUPP_AFTER_RE = re.compile(r"\s*(?:in|of)\s+(?:the\s+)?(?:(?:online|data|electronic)\s+)*(?:supplement|appendix)", re.I)

SERIES_LABEL = {
    ("table", False): "Table",
    ("figure", False): "Figure",
    ("table", True): "Supplementary Table",
    ("figure", True): "Supplementary Figure",
}

# A float DEFINITION (legend / caption line) in the back matter — line-start, optional
# bold, the kind word, the number, then a caption delimiter (`.`/`:`/`|`). This is a
# definition, not a citation: "Table 3. Baseline characteristics" (legend) vs "Table 3
# shows…" (citation). Series is keyed by the number's S-prefix, exactly as the body-
# citation scan keys it, so a defined float and its in-text citation land in the same
# series and never produce a spurious mismatch.
FLOAT_DEF_RE = re.compile(
    r"(?im)^\s{0,3}\**\s*(Supplementa(?:ry|l)\s+|Suppl\.?\s+|Online\s+|Appendix\s+|e-?)?"
    r"(Table|Figure)\s+(S?\d+)\s*[.:|]")
# The references/bibliography list is back matter too but is not a source of float
# definitions; truncate the definition scan there so a "Fig. 3" inside a citation string
# cannot be read as a legend.
REF_HEADER_RE = re.compile(r"(?im)^#{1,6}\s*\**\s*(references|bibliography)\b")

# In-text reference to a numbered section ("as reported in Section 3.4"). Many
# medical journals typeset UNNUMBERED headings (house style), so a "Section N"
# cross-reference written during drafting dangles at production — a deterministic
# desk/galley flag the float-order check does not cover.
SECTION_REF_RE = re.compile(r"\bSection\s+(\d+(?:\.\d+)?)\b")
# A heading that carries a leading number: "## 3 Results", "### 3.4 Foo".
NUMBERED_HEADING_RE = re.compile(r"^#{1,6}\s+\*{0,2}\s*(\d+(?:\.\d+)*)\b", re.MULTILINE)


# "FDA Safety and Innovation Act Section 907", "Section 251 approval": a section of a law, not of this paper.
LAW_BEFORE_RE = re.compile(r"\b(?:Act|Code|Law|Regulations?|Statute|Title\s+[IVXLC\d]+|C\.?F\.?R\.?|U\.?S\.?C\.?)(?:\s+of\s+\d{4})?,?\s*\(?$")
LAW_AFTER_RE = re.compile(r"(?:\([a-z0-9]\))*\s+(?:approval|exemption|waiver|of\s+the\s+(?:[A-Z][\w&-]*\s+|(?:and|of|for|on)\s+){0,8}(?:Act|Code|Law|Regulations?)\b)")
# "Supplementary Information 4, Section 1"
SUPPLEMENT_BEFORE_RE = re.compile(r"\bsupplement(?:ary|al)\s+\w+(?:\s+[A-Z]?\d+)?[\s,(]*$", re.I)


def _check_section_xref(body: str) -> list[dict]:
    """A `Section N` / `Section N.M` reference must resolve to a numbered heading.
    If the manuscript has no numbered headings at all (the common unnumbered-house-
    style case), every such reference dangles at typeset."""
    refs: list[str] = []
    for m in SECTION_REF_RE.finditer(body):
        pre = body[max(0, m.start() - 60):m.start()]
        if re.search(r"supplement|appendix", pre[-18:], re.I) or SUPPLEMENT_BEFORE_RE.search(pre):
            continue  # "Supplementary Section 3" points at the supplement, not a body section
        if LAW_BEFORE_RE.search(pre) or LAW_AFTER_RE.match(body, m.end()):
            continue
        refs.append(m.group(1))
    if not refs:
        return []
    heading_nums = set(NUMBERED_HEADING_RE.findall(body))
    dangling = [r for r in dict.fromkeys(refs)
                if not any(h == r or h.startswith(r + ".") for h in heading_nums)]
    if not dangling:
        return []
    refs_str = ", ".join(f"Section {d}" for d in dangling)
    if not heading_nums:
        detail = (f"in-text cross-reference(s) to numbered sections ({refs_str}) but the manuscript "
                  f"has no numbered headings — every 'Section N' reference dangles at typeset "
                  f"(unnumbered-heading house style); name the heading (e.g. 'the Sensitivity analyses "
                  f"section') instead of a number")
    else:
        detail = (f"{refs_str} has no matching numbered heading "
                  f"(numbered headings present: {', '.join(sorted(heading_nums))}); "
                  f"name the heading or correct the number")
    return [{
        "verdict": "DANGLING_SECTION_XREF",
        "severity": "Major",
        "detail": detail,
        "where": refs_str[:160],
    }]


def _body(text: str, include_back_matter: bool) -> str:
    if include_back_matter:
        return text
    m = BACK_MATTER_RE.search(text)
    return text[: m.start()] if m else text


def _own_numbers(text: str, m: "re.Match") -> str:
    """The numbers that belong to the mention. After one "Fig. 2" or "Table 2", a comma starts a new
    phrase ("Fig. 2, 14 had a recurrence") unless the next number ends the list or carries a panel."""
    if m.group(1).lower().rstrip(".").endswith("s"):
        return m.group(2)
    for c in re.finditer(r",\s*S?\d+", m.group(2)):
        if not re.match(r"[A-Za-z]\b|\s*(?:[,;:.)\]&]|and\b|show|illustrat|present|summar|$)", text[m.start(2) + c.end():m.start(2) + c.end() + 8]):
            return m.group(2)[:c.start()]
    return m.group(2)


def _first_appearance(text: str):
    """Return {series_label: [numbers in order of first appearance]} for the body."""
    seen: dict[str, dict[int, int]] = {}  # label -> {number: first_position}
    for m in MENTION_RE.finditer(text):
        if FIG_CAPTION_RE.match(text, text.rfind("\n", 0, m.start()) + 1, m.end() + 4):
            continue
        kind = "table" if m.group(1).lower().startswith("table") else "figure"
        named_supp = bool(SUPP_BEFORE_RE.search(text[max(0, m.start() - 32):m.start()])
                          or SUPP_AFTER_RE.match(text, m.end()))
        for supp, num, off in _expand_numlist(_own_numbers(text, m)):
            label = SERIES_LABEL[(kind, supp or named_supp)]
            seen.setdefault(label, {})
            # keep the EARLIEST position for each number
            pos = m.start() + off
            if num not in seen[label] or pos < seen[label][num]:
                seen[label][num] = pos
    order = {}
    for label, num_pos in seen.items():
        # tie-break by number so a range's members read ascending at their shared position
        order[label] = [n for n, _ in sorted(num_pos.items(), key=lambda kv: (kv[1], kv[0]))]
    return order


def _defined_floats(text: str) -> set[tuple[str, int]]:
    """{(series_label, number)} for every float DEFINED by a legend/caption line in the
    back matter (references excluded). Keyed the same way as a body citation."""
    m = REF_HEADER_RE.search(text)
    legends = text[: m.start()] if m else text
    out: set[tuple[str, int]] = set()
    for dm in FLOAT_DEF_RE.finditer(legends):
        kind = "table" if dm.group(2).lower() == "table" else "figure"
        named_supp = (dm.group(1) or "").strip().lower() not in ("", "e", "e-")
        supp = dm.group(3)[0].lower() == "s" or named_supp
        num = int(dm.group(3).lstrip("Ss"))
        out.add((SERIES_LABEL[(kind, supp)], num))
    return out


def _cited_floats(body: str) -> set[tuple[str, int]]:
    """{(series_label, number)} cited at least once in the narrative body."""
    return {(label, n) for label, nums in _first_appearance(body).items() for n in nums}


def _check_uncited_floats(clean: str) -> list[dict]:
    """A float DEFINED by a legend/caption but never cited in the narrative body is a
    display item the reader is never pointed to — editorial offices and reviewers reject
    uncited tables/figures/supplements (DIR-4084: three supplements shipped uncited)."""
    m = BACK_MATTER_RE.search(clean)
    if not m:
        return []  # no legends/back matter -> nothing is "defined" to check against
    body_only = clean[: m.start()]
    defined = _defined_floats(clean[m.start():])
    if not defined:
        return []
    cited = _cited_floats(body_only)
    claims = []
    for label, num in sorted(defined - cited):
        prefix = "S" if label.startswith("Supplementary") else ""
        claims.append({
            "verdict": "UNCITED_FLOAT",
            "severity": "Minor",
            "detail": (f"{label} {prefix}{num} has a legend/caption but is never cited in the "
                       f"main text — cite it at least once or remove it (editorial offices and "
                       f"reviewers flag display items the narrative never points to)"),
            "where": f"{label} {prefix}{num}",
        })
    return claims


def _reference_list_length(text: str) -> "int | None":
    """Highest number in the numbered reference/bibliography list, or None if there is no
    such list (e.g. a citeproc manuscript whose bibliography is generated at render)."""
    m = REF_HEADER_RE.search(text)
    if not m:
        return None
    nums = [int(im.group(1) or im.group(2)) for im in REF_LIST_ITEM_RE.finditer(text[m.end():])]
    return max(nums) if nums else None


def _reference_series(body: str, full_text: str) -> list[dict]:
    """Bracketed in-text reference citations ("[12]", "[4–11]") must be cited in ascending
    order of first appearance, be contiguous from 1, and reach the reference-list length —
    the Vancouver numbering discipline a hand-typed "[N]" manuscript has no other gate for.
    Ranges are expanded first, so a number inside "[4–11]" is never a false gap; citeproc
    "[@key]" manuscripts match nothing here and stay silent."""
    first: dict[int, int] = {}  # reference number -> earliest position
    in_float: set[int] = set()  # first cited in a table, a caption or a box
    floats = _float_spans(body)
    length = _reference_list_length(full_text)
    counts = _percent_counts(body, length)
    for m in REF_CITE_RE.finditer(body):
        if m.start() in counts or _is_interval(body, m) or _is_not_reference(body, m):
            continue
        in_row = any(a <= m.start() < b for a, b in floats)
        for _supp, num, off in _expand_numlist(m.group(1)):
            pos = m.start() + off
            if num not in first or pos < first[num]:
                first[num] = pos
                (in_float.add if in_row else in_float.discard)(num)
    if len(first) < REF_MIN_DISTINCT:
        return []  # too little signal to distinguish citations from stray brackets
    seq = [n for n, _ in sorted(first.items(), key=lambda kv: (kv[1], kv[0]))]
    pretty = ", ".join(str(n) for n in seq)
    claims: list[dict] = []
    ordered = [n for n in seq if n not in in_float]
    if ordered != sorted(ordered):
        inv = next((ordered[i] for i in range(1, len(ordered)) if ordered[i] < ordered[i - 1]), ordered[-1])
        claims.append({
            "verdict": "REFERENCE_ORDER",
            "severity": "Major",
            "detail": (f"in-text references are cited out of numerical order — first-citation "
                       f"sequence is [{pretty}]; Vancouver numbering must ascend by first "
                       f"appearance (renumber the reference list and remap every [N], or correct "
                       f"the marker; first inversion at [{inv}])"),
            "where": "reference series",
        })
        return claims  # order is wrong; gap/count numbers are not yet meaningful
    cited = set(first)
    hi = max(cited)
    if length is not None and hi > length:
        # A citation points past the end of the list — the dominant fault. The apparent
        # gap up to [hi] is an artifact of the dangling number, so report only this.
        claims.append({
            "verdict": "REFERENCE_COUNT_MISMATCH",
            "severity": "Major",
            "detail": (f"the highest in-text reference cited is [{hi}] but the reference list has "
                       f"only {length} entries — [{hi}] resolves to nothing (dangling citation)"),
            "where": "reference series",
        })
        return claims
    missing = [n for n in range(1, hi + 1) if n not in cited]
    if missing:
        claims.append({
            "verdict": "REFERENCE_GAP",
            "severity": "Minor",
            "detail": (f"in-text references cited [{pretty}] are not contiguous from 1 (never "
                       f"cited: {', '.join(str(n) for n in missing)}) — a missing or mis-numbered "
                       f"citation (ranges like [4–11] are expanded before this check)"),
            "where": "reference series",
        })
    if length is not None and hi < length:
        claims.append({
            "verdict": "REFERENCE_COUNT_MISMATCH",
            "severity": "Minor",
            "detail": (f"in-text references reach [{hi}] but the reference list has {length} "
                       f"entries — {length - hi} trailing reference(s) are never cited (or the "
                       f"list is mis-numbered)"),
            "where": "reference series",
        })
    return claims


def check(text: str, include_back_matter: bool) -> list[dict]:
    claims = []
    # Strip any leading YAML front matter first: a `status:`/changelog block that narrates a
    # display-item renumber ("old Table 1 -> Supplementary Table S2") is not a body citation.
    clean = strip_frontmatter(text)
    body = _body(clean, include_back_matter)
    claims += _check_section_xref(body)
    claims += _check_uncited_floats(clean)
    claims += _reference_series(body, clean)
    order = _first_appearance(body)
    for label in ("Table", "Figure", "Supplementary Table", "Supplementary Figure"):
        seq = order.get(label)
        if not seq or len(seq) < 2:
            continue
        prefix = "S" if label.startswith("Supplementary") else ""
        pretty = ", ".join(f"{prefix}{n}" for n in seq)
        # ORDER: first-appearance sequence must be ascending.
        if seq != sorted(seq):
            # locate the first inversion for a precise message
            inv = next((seq[i] for i in range(1, len(seq)) if seq[i] < seq[i - 1]), seq[-1])
            claims.append({
                "verdict": "CITATION_ORDER",
                "severity": "Major",
                "detail": (f"{label}s are cited out of numerical order — first-citation "
                           f"sequence is {pretty}; renumber by first-citation order or "
                           f"rephrase (first inversion at {prefix}{inv})"),
                "where": f"{label} series",
            })
        else:
            # GAP (Minor) only when order is otherwise fine, to avoid double-flagging.
            expected = list(range(1, max(seq) + 1))
            if seq != expected:
                missing = [f"{prefix}{n}" for n in expected if n not in seq]
                claims.append({
                    "verdict": "CITATION_GAP",
                    "severity": "Minor",
                    "detail": (f"{label}s cited {pretty} are not contiguous from 1 "
                               f"(not cited in body: {', '.join(missing)}) — check for a "
                               f"missing or mis-numbered float"),
                    "where": f"{label} series",
                })
    return claims


def analyze(manuscript: str, include_back_matter: bool) -> dict:
    p = Path(manuscript)
    if not p.is_file():
        sys.stderr.write(f"ERROR: manuscript not found: {manuscript}\n")
        sys.exit(2)
    claims = check(p.read_text(encoding="utf-8"), include_back_matter)
    n_major = sum(1 for c in claims if c["severity"] == "Major")
    n_minor = sum(1 for c in claims if c["severity"] == "Minor")
    return {
        "manuscript": str(p),
        "claims": claims,
        "summary": {
            "n_claims": len(claims),
            "n_major": n_major,
            "n_minor": n_minor,
            "verdict": "MAJOR_CANDIDATE" if n_major else "OK",
        },
    }


def render(result: dict) -> str:
    lines = ["| Check | Severity | Detail |", "|---|---|---|"]
    for c in result["claims"]:
        lines.append(f"| {c['verdict']} | {c['severity']} | {c['detail']} |")
    if len(lines) == 2:
        lines.append("| (none) | — | all float series cited in ascending order |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Float citation-order gate (technical-check pass).")
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--include-back-matter", action="store_true",
                    help="also scan legends/references back-matter (off by default)")
    ap.add_argument("--out", help="write JSON artifact to this path")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any Major claim exists")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout table")
    args = ap.parse_args()

    result = analyze(args.manuscript, args.include_back_matter)
    if not args.quiet:
        print("=" * 41)
        print(" Float Citation Order")
        print("=" * 41)
        print(render(result))
        print()
        s = result["summary"]
        print(f"MAJOR candidate: {s['n_major']} out-of-order series." if s["n_major"]
              else "OK: every float series is cited in ascending order.")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"detector": "check_citation_order", **result}, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"\nwrote {args.out}")

    return 1 if (args.strict and result["summary"]["n_major"]) else 0


if __name__ == "__main__":
    sys.exit(main())
