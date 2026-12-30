#!/usr/bin/env python3
"""check_table_percentages.py — recompute every ``n (p%)`` table cell and every
``n/N (p%)`` in the text, and flag a printed percentage that does not match the count.

The cheapest, highest-precision arithmetic check a reviewer can run: a
characteristics table printing ``79 (63%)`` and ``53 (37%)`` under a denominator of
132 is simply wrong (59.8% / 40.2%), needs no judgement or domain knowledge, and
routinely survives multiple review rounds because it was on the page from the
first submission. This detector parses GFM pipe tables from a manuscript, recovers
each column's denominator, and recomputes ``100·n/denominator`` for every count/
percentage cell.

Percentage-column detection (so ``mean (SD)`` cells never fire): a column is
treated as percentages only when a cell carries an explicit ``%`` OR its
parenthetical values (each ≤ 100) sum to ~100 — a percentage partition. Standard
deviations do not sum to 100 and carry no ``%``, so they are skipped.

Denominator recovery, in order: a ``n = N`` in the column header; a Total/Overall
row's count; or the column's own counts summing (a partition), if that sum explains at least
half of the cells; or a section's counts, if the sum explains all of its rows but one. Cells with
no recoverable denominator are not checked, and ``PERCENT_DENOM_UNKNOWN`` says so (informational only).

Fractions: ``27/261 (13.0%)``, ``13.0% (27/261)`` and ``27 of 261 patients (13.0%)`` carry their own
denominator. A difference of up to one unit in the last printed place is let through (authors often
truncate). Weighted, pooled, adjusted or model-based percentages are not n/N: they are left out, all of them when the
manuscript calls its percentages weighted, and the report counts them.

When no percentage could be checked at all, the verdict is ``NOT_ASSESSED``, not ``OK``.

Tolerance: by default a printed percentage must equal the recomputed one rounded to the
printed precision, i.e. differ by at most half a unit in its last printed place (0.5 pp
for ``15%``, 0.05 pp for ``15.0%``). A cell that misses only that printed-precision rule
(within 0.5 pp) on a row whose label ends in a footnote marker (``^a``, ``*``, ``†``) is a
MINOR ``PERCENT_PRECISION_NOTE``: the footnote may give the row its own denominator. ``--tol X`` replaces that with a fixed X pp for
every cell. Whether an INFERRED denominator explains a cell is judged at the printed precision,
or at X where that is wider.

Stdlib-only. Reads the manuscript, never writes it.

Usage:
  python3 check_table_percentages.py --manuscript paper.md
  python3 check_table_percentages.py --manuscript paper.md --strict --quiet
  python3 check_table_percentages.py --manuscript paper.md --tol 0.5 --json
Exit: 0 clean; with --strict, 1 on any PERCENT_MISMATCH, 2 when nothing could be checked;
2 on input/usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict

DEFAULT_TOL = 0.5  # percentage points: half a unit of an integer-printed percentage
_ROUND_EPS = 1e-9  # float slack so an exact half-unit tie (1/8 = 12.5 -> "13") is not flagged

# "336 772" is one number: many journals group thousands with a (thin) space.
_INT = r"(?:[0-9]{1,3}(?:[ \u00a0\u2009\u202f][0-9]{3})+(?![0-9])|[0-9][0-9,]*)"
CELL_RE = re.compile(rf"^\s*({_INT})\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*(%?)\s*\)\s*$")
# Not "n = 118 100 mg": the second number is a dose.
HEADER_N_RE = re.compile(rf"\bn\s*=\s*({_INT})(?!\s*(?:mg|mcg|[µμ]g|g|mL|IU|units?)\b)", re.I)
PLAIN_INT_RE = re.compile(rf"^\s*({_INT})\s*$")
# "n (% of cancers detected)": the rows below state their own denominator, not the column's.
OWN_DENOM_RE = re.compile(
    r"(?<!\d)(?<!\d\s)%\s+of\s+(?!(?:the\s+)?(?:(?:randomi[sz]ed|enrolled|each|included|treated|analy[sz]ed|eligible|study)\s+)?"
    r"(?:all|total|overall|entire|whole|column|groups?|arms?|ITT|intention|cohort|sample|population|patients?|participants?|"
    r"subjects?|individuals?|people|persons?|adults?|children|infants?|neonates?|newborns?|n)\b)", re.I)
# "Women recalled, n (%)" under such a section is back on the column's denominator.
PLAIN_N_PCT_RE = re.compile(r"\b(?:n|no\.?|number)\s*\(\s*%\s*\)", re.I)
MEAN_RE = re.compile(r"\bmean\b|\bSD\b|\bmedian\b|standard deviation", re.I)
PCT_LABEL_RE = re.compile(r"%|\bpercent", re.I)
# "| Lesion count | 705 | 502 |" gives the rows below it their denominator.
# Not a laboratory count such as "Platelet count, 10^9/L" or "CD4 count".
LAB_COUNT_RE = re.compile(r"\b(?:platelet|cell|blood|CD\d+|\w+(?:cyte|phil))s?\s+counts?\b|\bcounts?\b[^|]*(?:/|×|\bper\b)", re.I)
COUNT_LABEL_RE = re.compile(r"\bcounts?\b|^\s*total\s+[a-z]+s\b|\b(?:total\s+)?(?:number|no\.?)\s+of\b|^\s*n\s*$|,\s*n\s*$|"
                            r"^\s*(?:n|no\.?|number|patients|participants)\s+at\s+risk\b", re.I)
TOTAL_LABEL_RE = re.compile(r"^\s*(total|overall|all|entire cohort|full cohort|whole cohort)\b(?!\s+[a-z][^|(]*[<>≤≥])", re.I)  # not "Total volume < 2 mL"
SEP_RE = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")
# A row label that ends in a footnote marker ("Current smoker^a", "Obesity*", "BMI†",
# "Smoker<sup>a</sup>", "Smokerᵃ"): the footnote may give the row its own denominator.
LABEL_FOOTNOTE_RE = re.compile(r"(?:\^[A-Za-z0-9]+\^?|[*†‡§¶]+|<sup>[^<]*</sup>|[ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ]+)\s*$")


@dataclass
class Finding:
    kind: str            # PERCENT_MISMATCH / PERCENT_PRECISION_NOTE / PERCENT_DENOM_UNKNOWN
    severity: str        # MAJOR / MINOR / INFO
    table_line: int      # 1-indexed line of the table header
    cell: str
    detail: str


@dataclass
class Report:
    source: str
    findings: list[Finding] = field(default_factory=list)
    n_checked: int = 0   # percentages compared with a denominator
    n_skipped: int = 0   # fractions left out as weighted, pooled, adjusted or a change

    @property
    def n_mismatch(self) -> int:
        return sum(1 for f in self.findings if f.kind == "PERCENT_MISMATCH")

    @property
    def verdict(self) -> str:
        return "MISMATCH FOUND" if self.n_mismatch else "OK" if self.n_checked else "NOT_ASSESSED"


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _parse_tables(text: str):
    """Yield (header_cells, data_rows, header_line_no) for each GFM pipe table."""
    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        if "|" in lines[i] and i + 1 < n and SEP_RE.match(lines[i + 1]) and "-" in lines[i + 1]:
            header = _split_row(lines[i])
            rows, j = [], i + 2
            while j < n and "|" in lines[j] and lines[j].strip():
                rows.append(_split_row(lines[j]))
                j += 1
            yield header, rows, i + 1
            i = j
        else:
            i += 1


def _cell_count_pct(cell: str):
    m = CELL_RE.match(cell)
    if not m:
        return None
    count = _to_int(m.group(1))
    pct = float(m.group(2))
    has_pct = m.group(3) == "%"
    return count, pct, has_pct


def _to_int(s: str) -> int:
    return int(re.sub(r"[,\s]", "", s))


def _is_section_row(row: list[str]) -> bool:
    """A row that only names the rows below it: one label, alone or repeated across a span."""
    filled = {c for c in row if c}
    return bool(row and row[0]) and filled == {row[0]}


def _implied_denominators(cell: str) -> tuple[float, float] | None:
    """The range of denominators that would print this cell's percentage."""
    cp = _cell_count_pct(cell)
    if not cp or not cp[0] or not cp[1]:
        return None
    tol = _printed_tol(cell)
    return 100.0 * cp[0] / (cp[1] + tol), 100.0 * cp[0] / max(cp[1] - tol, 1e-9)


def _names_own_denominator(label: str, head: str) -> bool:
    """"% of cancers detected" does, but "% of births" under a "Births (n = 400)" header does not."""
    m = OWN_DENOM_RE.search(label)
    noun = re.match(r"(?:the\s+)?(\w{4,})", label[m.end():], re.I) if m else None
    return bool(m) and not (noun and noun.group(1).lower().rstrip("s") in head.lower())


def _own_denominator_rows(rows: list[list[str]], col: int, head: str) -> set[int]:
    """ids of rows whose label, or whose section heading, names a denominator of its own.

    Nothing in a table marks where a section ends, so a row stays in it only while its percentage
    fits the denominator that the section's rows share in this column.
    """
    own, section, shared = set(), False, None
    for r in rows:
        if _is_section_row(r):
            section, shared = _names_own_denominator(r[0], head), None
        elif r and _names_own_denominator(r[0], head):
            own.add(id(r))
        elif r and section:
            section = not PLAIN_N_PCT_RE.search(r[0])
            fit = _implied_denominators(r[col]) if col < len(r) else None
            if section and fit:
                both = (max(fit[0], shared[0]), min(fit[1], shared[1])) if shared else fit
                if both[0] > both[1]:
                    continue
                shared = both
            if section:
                own.add(id(r))
    return own


def _second_header(rows: list[list[str]], col: int) -> "re.Match | None":
    """The column's own n when the header runs over two rows: "| | Day 2 (n=814) | Day 7 (n=1156) |"."""
    first = rows[0] if rows else []
    if len(first) <= col or any(CELL_RE.match(c) for c in first) or sum(bool(HEADER_N_RE.search(c)) for c in first) < 2:
        return None
    return HEADER_N_RE.search(first[col])


def _n_reconciled(parsed: list, n_match: "re.Match") -> int:
    """How many of the column's cells a header's n explains."""
    n = _to_int(n_match.group(1))
    return sum(1 for _, raw, count, pct, _ in parsed if n and abs(100.0 * count / n - pct) <= _printed_tol(raw))


def _count_row_cells(rows: list[list[str]], col: int, header_n: int | None) -> set[int]:
    """ids of the rows whose percentage is of a count given in a body row above them.

    One cell can fit such a count by chance, so the count must explain at least two cells that the
    header's n does not.
    """
    out: set[int] = set()
    for i, r in enumerate(rows):
        m = PLAIN_INT_RE.match(r[col]) if r and col < len(r) else None
        if not m or not COUNT_LABEL_RE.search(r[0]) or LAB_COUNT_RE.search(r[0]) or not _to_int(m.group(1)):
            continue
        fits, unexplained = set(), 0
        for below in rows[i + 1:]:
            cp = _cell_count_pct(below[col]) if col < len(below) else None
            if cp and cp[0] and abs(100.0 * cp[0] / _to_int(m.group(1)) - cp[1]) <= _printed_tol(below[col]):
                fits.add(id(below))
                unexplained += not header_n or abs(100.0 * cp[0] / header_n - cp[1]) > _printed_tol(below[col])
        if unexplained >= 2:
            out |= fits
    return out


def _fits(raw: str, denom: int, tol: float | None = None) -> bool:
    """The cell's percentage is its count over denom, at the printed precision or within a wider --tol."""
    count, pct, _ = _cell_count_pct(raw)
    return bool(denom) and abs(100.0 * count / denom - pct) <= max(_printed_tol(raw), tol or 0)


def _section_sums(rows: list[list[str]], col: int, checked: set[int], tol: float | None) -> dict[int, int]:
    """id of a row -> the sum of its section's counts, where that sum explains the section.

    A section runs from one row without a count in this column to the next. Its rows are a partition
    when all of them but one fit their own sum ("Age, years": six bands, five that fit).
    """
    out: dict[int, int] = {}
    groups: list[list[list[str]]] = [[]]
    for r in rows:
        if id(r) in checked:
            groups[-1].append(r)
        else:
            groups.append([])
    for g in groups:
        counts = [_cell_count_pct(r[col])[0] for r in g]
        total = sum(counts)
        if len(g) < 3 or not total:
            continue
        misfits = [c for r, c in zip(g, counts) if not _fits(r[col], total, tol)]
        # The rows that fit must hold at least half of the counts: two small rows prove little.
        if len(misfits) > 1 or 2 * sum(misfits) > total:
            continue
        # "Missing" or "Prior stroke" below the smoking rows is not one of them: without it, all the others fit.
        if misfits and any(all(_fits(r[col], total - c, tol) for r in g if r is not odd) for odd, c in zip(g, counts)):
            continue
        # A few patients not listed leave a sum just below the true N, which explains every row.
        spans = [s for s in (_implied_denominators(r[col]) for r in g) if s]
        if misfits and max(s[0] for s in spans) <= min(s[1] for s in spans):
            continue
        out.update({id(r): total for r in g})
    return out


COLUMN_PCT_RE = re.compile(r"\b(?:column|col\.?)[\s-]*(?:%|percent)|(?:%|\bpercentages?|\bpercent)\s+(?:(?:is|are|were)\s+)?(?:of|by|within|per|in)\s+(?:the\s+|each\s+)?columns?\b", re.I)
# "Current menstruation in females": the rows below are about a part of the column's people.
SUBGROUP_SECTION_RE = re.compile(
    r"\b(?:in|among)\s+(?:the\s+)?(?!(?:all|both|each|total)\b)(?:[a-z-]+\s+)?(?:fe)?(?:males?|men|women|girls|boys|children|adolescents|adults|infants|neonates|newborns|"
    r"mothers|fathers|parents|(?:non-?|ex-?)?smokers|(?:non-?)?drinkers|users|carriers|survivors|responders|diabetics|workers|"
    r"patients|participants|subjects|individuals|persons|people|respondents)\s*$", re.I)


def _subgroup_rows(rows: list[list[str]], col: int, denom: int) -> set[int]:
    """ids of the rows of such a section, when they all fit their own sum and that sum is below the column's n."""
    out: set[int] = set()
    for i, r in enumerate(rows):
        if not (r and _is_section_row(r) and SUBGROUP_SECTION_RE.search(r[0])):
            continue
        below = []
        for x in rows[i + 1:]:
            if len(x) <= col or _is_section_row(x) or not _cell_count_pct(x[col]):
                break
            below.append(x)
        total = sum(_cell_count_pct(x[col])[0] for x in below)
        if len(below) >= 2 and 0 < total < denom and all(_fits(x[col], total) for x in below):
            out |= {id(x) for x in below}
    return out


def _is_row_share(row: list[str]) -> bool:
    """"Urban | 13,729 (19.5%) | 56,547 (80.5%)": the row's people divided over the columns. Equal counts
    ("30 (50%) | 30 (50%)") would fit any table, so they show nothing."""
    cells = [c for c in row[1:] if _cell_count_pct(c)]
    counts = [_cell_count_pct(c)[0] for c in cells]
    return len(set(counts)) >= 2 and all(counts) and all(_fits(c, sum(counts)) for c in cells)


def _is_row_percentage(col: int, data_rows: list[list[str]]) -> bool:
    """True when every percentage in the column is of the integer in ONE other column of its row."""
    cells = []
    for r in data_rows:
        cp = _cell_count_pct(r[col]) if col < len(r) else None
        if cp:
            cells.append((r, cp[0], cp[1], _printed_tol(r[col])))
    if len(cells) < 2:
        return False
    for other in range(1, max(len(r) for r, *_ in cells)):
        if other == col:
            continue
        for r, count, pct, tol in cells:
            m = PLAIN_INT_RE.match(r[other]) if other < len(r) else None
            n = _to_int(m.group(1)) if m else 0
            if n < count or n == 0 or abs(100.0 * count / n - pct) > tol:
                break
        else:
            return True
    return False


def _pct_text(raw: str) -> str:
    """The percentage exactly as printed ("15.0", not 15)."""
    m = CELL_RE.match(raw)
    return m.group(2) if m else ""


def _printed_tol(raw: str) -> float:
    """Half a unit in the last printed place of the cell's percentage."""
    num = _pct_text(raw)
    decimals = len(num.split(".", 1)[1]) if "." in num else 0
    return 0.5 * 10 ** (-decimals) + _ROUND_EPS


# What closes "(13.0%": "(52% women" says something else. "10\u00b73%" is the Lancet's decimal point.
_END = r"(?=\s*(?:[)\]|,;\[(]|$))"
_PCT = (r"(?<![\d.,\u00b7\-\u2013])(?P<pct>\d{1,3}(?:[.\u00b7]\d+)?)\s*%(?!\s*(?:CI\b|confidence|credible|CrI\b|UI\b|PI\b|[-\u2013]\s*\d|(?:versus|vs?\.?|and|or|compared|to|/)\s*\d|"
        # "13.0%, 95% CI 9 to 17" and "13.0%, 9.0-17.0" give an interval, "13.0%, 14.0%" a second estimate.
        r",\s*\d(?!\d*(?:\.\d+)?\s*(?:%\s*(?:CI\b|confidence|credible|CrI\b|UI\b|PI\b)|%?\s*(?:[-\u2013]|to\b)\s*\d))))")
_FRAC = rf"(?<![\w./,\-\u2010-\u2013])(?P<n>{_INT})\s*/\s*(?P<d>{_INT})(?![\d/]|\.\d)"
_OF = rf"(?<![\d./,\-\u2010-\u2013])(?P<n>{_INT})\s+(?:out\s+)?of\s+(?:the\s+|all\s+|these\s+|our\s+)?(?P<d>{_INT})(?![\d/]|\.\d)"
FRACTION_RES = [re.compile(x, re.M) for x in (
    rf"{_FRAC}\*{{0,2}}(?:\s+[a-z][a-z-]*){{0,3}}\s*[(\[]\s*{_PCT}{_END}",  # 27/261 (13.0%)   27/261 patients (13.0%)
    rf"{_FRAC}\s*[,;:=]\s*{_PCT}{_END}",  # (27/261, 13.0%), not "27/261; 50% were men"
    rf"{_OF}(?:\s+[a-z][a-z-]*){{0,3}}\s*[(\[]\s*{_PCT}{_END}",  # 27 of 261 patients (13.0%)
    rf"{_PCT}\s*[(\[]\s*(?:n\s*=\s*)?{_FRAC}(?:\s+[a-z][a-z-]*){{0,3}}\s*[)\],;]",  # 13.0% (27/261)
    rf"{_PCT}\s*[(\[]\s*(?:n\s*=\s*)?{_OF}\s*[)\],;]",    # 13.0% (27 of 261)
)]
# Such a percentage is not n/N.
NOT_CRUDE_RE = re.compile(r"\b(?:weighted|pooled|adjusted|standardi[sz]ed|imputed|cumulative|Kaplan|predicted|modell?ed|person-\w+|per\s+\d[\d,]*|"
                          r"bootstrap\w*|kappa|random[- ]effects)\b|I\s?[2\u00b2]\b", re.I)
# "a reduction of 13.0% (27/261)": only just before it.
CHANGE_RE = re.compile(r"\b(?:reduc\w+|increas\w+|decreas\w+|improv\w+|chang\w+|estimate[sd]?)\b[^.;,()|]{0,30}$", re.I)
# "grade 3/4 (12%)", "PI-RADS 4/5", "ECOG 0/1": a pair of labels. A small one may stand later in the sentence.
LABEL_RE = re.compile(r"(?:\bHPV|\btypes?|\bgrades?|\bstages?|\bscores?|\bclass(?:es)?|\bphases?|RADS|\bDeauville|\bASA|\bECOG|\bCKD|\bPS|\bGleason|"
                      r"\bNYHA|\blevels?|\bcategor(?:y|ies)|\bexons?|\bcodons?)\b(?=[^.]*$)", re.I)
# "HPV types 6/11", "exons 18/21": the word right before the pair names two types, however far apart the numbers are.
OWN_VALUE_RE = re.compile(r"\s*(?:(?:[IVX]+|\d+)[A-Da-d]?(?![\w/])(?!\s*(?:[-\u2010-\u2014/,&+]|and\b|or\b|to\b)\s*(?:[IVX]+\b|\d))\s+(?!(?:or|and|to|vs|versus)\b)[a-z]|"
                          r"[^/]*\b(?:patients|participants|cases|subjects|of\s+(?:the|these))\b[^/]*$)")
PAIR_LABEL_RE = re.compile(r"\b(?:(?:sero|geno|sub)?types?|exons?|codons?)\s*$", re.I)
HPV_TYPES = {6, 11, 16, 18, 26, 31, 33, 35, 39, 40, 42, 43, 44, 45, 51, 52, 53, 54, 56, 58, 59, 61, 66, 68, 70, 72, 73, 81, 82}
BOUND_RE = re.compile(r"(?:\b(?:over|(?:more|less|fewer|greater|higher|lower)\s+than|under|at\s+(?:least|most)|up\s+to|exceed\w*|below|above)|[<>\u2264\u2265]|\d\s*%?\s*(?:to|and|or|[-\u2010-\u2013]))\s*$", re.I)
WEIGHTED_DOC_RE = re.compile(r"\bweighted\s+(?:\w+\s+){0,2}(?:percent\w*|%|proportions?|prevalence|frequenc\w+)|\b(?:percentages?|proportions?|prevalence)\s+(?:\w+\s+){0,2}weighted\b", re.I)
REFERENCES_RE = re.compile(r"^#{1,6}\s*\*{0,2}\s*(?:\d+\.?\s*)?(?:References|Bibliography)\b[^\n]*$", re.I | re.M)


def _check_fractions(text: str, rep: Report, tol: float | None) -> None:
    """A fraction with its percentage beside it, anywhere in the text: "(27/261, 13.0%)"."""
    all_weighted = bool(WEIGHTED_DOC_RE.search(text))
    refs = REFERENCES_RE.search(text)
    nxt = re.search(r"^#{1,6}\s", text[refs.end():], re.M) if refs else None
    skip = (refs.start(), refs.end() + nxt.start() if nxt else len(text)) if refs else (0, 0)
    seen: set[int] = set()
    for rx in FRACTION_RES:
        for m in rx.finditer(text):
            n, d, raw = _to_int(m["n"]), _to_int(m["d"]), m["pct"].replace("\u00b7", ".")
            if m.start("n") in seen or skip[0] <= m.start() < skip[1] or not 0 < d or n > d or "\n" in m.group(0):
                continue
            seen.add(m.start("n"))
            # "HPV 16/18: 0.3%" is a virus type, "grade 3/4 (12%)" a toxicity grade.
            start = max(text.rfind("\n", 0, m.start()), text.rfind(". ", 0, m.start()), text.rfind("|", 0, m.start())) + 1
            lead = text[start:m.start("n")] if d <= 5 else text[max(0, m.start("n") - 14):m.start("n")]
            label = max(LABEL_RE.finditer(lead), key=lambda x: x.start(), default=None) if d <= 5 or n >= d - 2 else None
            # "stage III cancer, 3/5 (90%) responded": the label has its own value, and the pair counts patients.
            if label and not (d <= 5 and OWN_VALUE_RE.match(lead[label.end():])):
                continue
            near = text[max(0, m.start("n") - 14):m.start("n")]
            if PAIR_LABEL_RE.search(near) or re.search(r"\bHPV[\s-]*$", near) and {n, d} <= HPV_TYPES:
                continue
            # "<20% (27/261)" is a bound, not the value.
            before = text[max(0, m.start("pct") - 16):m.start("pct")]
            if BOUND_RE.search(before):
                continue
            ends = [e for e in (text.find(x, m.end()) for x in ("\n", ". ", "|")) if e != -1]
            if all_weighted or NOT_CRUDE_RE.search(text[start:min(ends, default=len(text))]) or CHANGE_RE.search(text[start:m.start()]):
                rep.n_skipped += 1
                continue
            rep.n_checked += 1
            unit = 10 ** -(len(raw.split(".", 1)[1]) if "." in raw else 0)
            true, allow = 100.0 * n / d, (unit if tol is None else tol) + _ROUND_EPS
            # "approximately 70% (53/80)" is rounded on purpose.
            if re.search(r"(?:\b(?:approximately|about|around|nearly|almost|roughly)|[~\u2248])\s*$", before, re.I):
                allow = max(allow, 5.0)
            if abs(true - float(raw)) <= allow:
                continue
            rep.findings.append(Finding(
                "PERCENT_MISMATCH", "MAJOR", text.count("\n", 0, m.start()) + 1, m.group(0).strip(),
                f"printed {raw}% but {n}/{d} = {true:.{2 if unit < 0.1 else 1}f}%: one of the three numbers is wrong"))


def audit(text: str, source: str, tol: float | None = None) -> Report:
    """tol=None: per-cell tolerance from the printed precision; a number: fixed pp."""
    fit_tol = DEFAULT_TOL if tol is None else tol
    rep = Report(source=source)
    lines = text.splitlines()
    for header, rows, lineno in _parse_tables(text):
        ncols = len(header)
        data_rows = [r for r in rows if r and not TOTAL_LABEL_RE.match(r[0])]
        total_rows = [r for r in rows if r and TOTAL_LABEL_RE.match(r[0])]

        # Such rows among rows of column percentages are an error, not a table laid out this way.
        shares = {id(r) for r in data_rows if _is_row_share(r)}
        in_columns = any(_fits(r[c], _to_int(m.group(1))) for r in data_rows if id(r) not in shares
                         for c in range(1, min(ncols, len(r)))
                         if _cell_count_pct(r[c]) and (m := HEADER_N_RE.search(header[c]) or _second_header(rows, c)))
        # "Values are n (column %)" in the header, in a label or in the caption settles it.
        around = lines[max(0, lineno - 4):lineno] + lines[lineno + len(rows):lineno + len(rows) + 5]
        said = " ".join(header + [r[0] for r in rows if r] + [x for x in around if "|" not in x])
        by_column = bool(COLUMN_PCT_RE.search(said))
        if len(shares) < 2 or in_columns or by_column:
            shares = set()
        # These were compared with the sum of their own row.
        rep.n_checked += sum(1 for r in data_rows if id(r) in shares for x in r[1:] if _cell_count_pct(x))

        for col in range(1, ncols):  # col 0 is the row label
            # gather count/pct cells in this column
            parsed = []
            own_denom = _own_denominator_rows(data_rows, col, header[col] if col < len(header) else "")
            for r in data_rows:
                if col < len(r) and id(r) not in own_denom and id(r) not in shares:
                    cp = _cell_count_pct(r[col])
                    if cp:
                        parsed.append((r[0], r[col], *cp))  # label, raw, count, pct, has_pct
            if not parsed:
                continue
            hn = HEADER_N_RE.search(header[col]) if col < len(header) else None
            counted = _count_row_cells(rows, col, _to_int(hn.group(1)) if hn else None)
            by_count_row = {r[0] + "|" + r[col] for r in data_rows if id(r) in counted}

            # is this a percentage column?
            has_pct = any(p[4] for p in parsed)
            le100 = [p[3] for p in parsed if p[3] <= 100]
            is_partition = len(le100) >= 2 and 98.0 <= sum(le100) <= 102.0
            if not (has_pct or is_partition):
                continue  # e.g. mean (SD): no %, SDs don't sum to 100

            # recover denominator
            denom = None
            src = ""
            if col < len(header):
                hm, second = HEADER_N_RE.search(header[col]), _second_header(rows, col)
                if second and (not hm or _n_reconciled(parsed, second) > _n_reconciled(parsed, hm)):
                    hm = second
                if hm:
                    denom, src = _to_int(hm.group(1)), "header n="
            if denom is None:
                for tr in total_rows:
                    if col < len(tr):
                        tc = CELL_RE.match(tr[col]) or PLAIN_INT_RE.match(tr[col])
                        if tc:
                            denom, src = _to_int(tc.group(1)), "Total row"
                            break
            # Summing a column's counts is a denominator only for a partition — mutually exclusive
            # categories accounting for everyone. For the most common table in clinical research, a
            # Table 1 of independent binary characteristics with N declared in the CAPTION, the sum
            # is a meaningless number larger than N, and using it accused every correct cell of bad
            # arithmetic while printing a specific wrong replacement percentage.
            #
            # Gating on `is_partition` is NOT the fix: that flag is computed from the printed
            # percentages summing to ~100, so a partition with a wrong percentage stops looking like
            # a partition — the check would go silent on exactly the error it exists to catch.
            #
            # The denominator is INFERRED here, unlike a header `n =` or a Total row, which the
            # author declared. So it must earn its use: keep it only if it explains at least one
            # cell. A denominator that reconciles nothing is not evidence that every cell is wrong,
            # it is evidence that it is the wrong denominator. Verified below, after recomputation.
            inferred = False
            if denom is None:
                denom, src, inferred = sum(p[2] for p in parsed), "column count-sum", True

            part = set() if by_column else _subgroup_rows(data_rows, col, denom)
            if part:
                by_count_row |= {r[0] + "|" + r[col] for r in data_rows if id(r) in part}

            if _is_row_percentage(col, data_rows):
                rep.n_checked += len(parsed)
                continue  # each row is a proportion of its own total, and they all reconcile

            if not denom:
                rep.findings.append(Finding("PERCENT_DENOM_UNKNOWN", "INFO", lineno,
                                            f"column {col}", "percentage column with no recoverable denominator"))
                continue

            column_findings: list[Finding] = []
            reconciled = 0
            head = header[col] if col < len(header) else ""

            def is_mean(label: str, hp: bool) -> bool:
                """"136 (20)" among cells printed with "%": a mean (SD), not a percentage."""
                says_pct = PLAIN_N_PCT_RE.search(head) or PCT_LABEL_RE.search(label + header[0])
                return bool(has_pct and not hp and (not says_pct or MEAN_RE.search(f"{label} {header[0]} {head}")))

            n_compared = 0
            for label, raw, count, pct, hp in parsed:
                if is_mean(label, hp):
                    continue
                if count > denom:
                    continue  # not a proportion of this denominator
                n_compared += 1
                recomputed = 100.0 * count / denom
                diff = abs(recomputed - pct)
                cell_tol = _printed_tol(raw) if tol is None else tol
                if diff > cell_tol and f"{label}|{raw}" not in by_count_row:
                    shown = 1 if diff >= 0.05 else 2
                    msg = (f"printed {_pct_text(raw) or format(pct, 'g')}% but {count}/{denom} ({src}) = {recomputed:.{max(1, shown)}f}% "
                           f"(Δ{diff:.{shown}f}pp)")
                    if tol is None and diff <= DEFAULT_TOL and LABEL_FOOTNOTE_RE.search(label):
                        # Off only at the printed precision, on a footnoted row: the footnote
                        # may give the row its own (missing-data) denominator, which the table
                        # does not show. Advisory, not a Major.
                        column_findings.append(Finding(
                            "PERCENT_PRECISION_NOTE", "MINOR", lineno, f"{label}: {raw}",
                            msg + "; the row label carries a footnote marker, so its denominator "
                                  "may differ from the column's (e.g. missing data): confirm "
                                  "against the footnote"))
                    else:
                        column_findings.append(Finding(
                            "PERCENT_MISMATCH", "MAJOR", lineno, f"{label}: {raw}", msg))
                if diff <= fit_tol:
                    reconciled += 1

            # An inferred denominator that reconciles NOTHING is the wrong denominator, not proof
            # that every cell is wrong. Report the gap rather than the accusation. A declared
            # denominator (header `n =`, Total row) is never second-guessed this way: if the author
            # states N and the arithmetic disagrees, that is the finding.
            # One small percentage ("2 (0.2%)") fits almost any denominator, so an inferred one has to
            # explain at least half of the cells.
            checked = {id(r): r for r in data_rows if id(r) not in own_denom and col < len(r)
                       and _cell_count_pct(r[col]) and not is_mean(r[0], _cell_count_pct(r[col])[2])}
            telling = [r[col] for r in checked.values() if _cell_count_pct(r[col])[0]]  # "0 (0%)" fits any
            exact = sum(1 for raw in telling if _fits(raw, denom, tol))
            if inferred and column_findings and (reconciled == 0 or (2 * exact < len(telling) and not is_partition)):
                sums, unchecked = _section_sums(data_rows, col, set(checked), tol), []
                for r in checked.values():
                    if id(r) in counted:
                        continue
                    if id(r) not in sums:
                        unchecked.append(f"{r[0]}: {r[col]}")
                        continue
                    count, pct, _ = _cell_count_pct(r[col])
                    recomputed = 100.0 * count / sums[id(r)]
                    diff = abs(recomputed - pct)
                    if diff > (_printed_tol(r[col]) if tol is None else tol):
                        note = tol is None and diff <= DEFAULT_TOL and LABEL_FOOTNOTE_RE.search(r[0])
                        rep.findings.append(Finding(
                            "PERCENT_PRECISION_NOTE" if note else "PERCENT_MISMATCH", "MINOR" if note else "MAJOR",
                            lineno, f"{r[0]}: {r[col]}",
                            f"printed {_pct_text(r[col])}% but {count}/{sums[id(r)]} (sum of its section, which "
                            f"the section's other rows fit) = {recomputed:.{1 if diff >= 0.05 else 2}f}%"
                            + ("; confirm against the row's footnote" if note else "")))
                rep.n_checked += len(checked) - len(unchecked)
                if unchecked:
                    rep.findings.append(Finding(
                        "PERCENT_DENOM_UNKNOWN", "INFO", lineno, f"column {col}",
                        f"{len(unchecked)} of {len(checked)} percentage(s) not checked"
                        + (f" ({'; '.join(unchecked)})" if len(unchecked) <= 3 else "") + ": the column header declares no "
                        f"denominator, and neither the column's count-sum ({denom}) nor a count row above "
                        f"explains them — declare N in the column header (n = N) or a Total row to check"))
            else:
                rep.findings.extend(column_findings)
                rep.n_checked += n_compared
    _check_fractions(text, rep, tol)
    return rep


def format_report(rep: Report, color: bool) -> str:
    tag = {"OK": "\033[92m", "MISMATCH FOUND": "\033[91m"}.get(rep.verdict, "") if color else ""
    end = "\033[0m" if color else ""
    lines = [f"{tag}== {rep.verdict.replace('_', ' ')} =={end}  {rep.source}",
             f"mismatches={rep.n_mismatch} findings={len(rep.findings)}"]
    unchecked = sum(1 for f in rep.findings if f.kind == "PERCENT_DENOM_UNKNOWN")
    if unchecked:
        lines.append(f"{unchecked} column(s) not fully checked: no denominator found (see INFO below).")
    if rep.n_skipped:
        lines.append(f"{rep.n_skipped} fraction(s) with a percentage not checked: the text speaks of weighted, pooled, adjusted or "
                     "changed values there. Recompute them by hand.")
    if not rep.findings:
        lines.append("every n (%) cell that was checked reconciles with its denominator." if rep.n_checked else
                     "no percentage was compared with a count and its denominator.")
        return "\n".join(lines)
    for f in sorted(rep.findings, key=lambda x: (x.kind != "PERCENT_MISMATCH", x.table_line, x.cell)):
        lines.append(f"[{f.severity:<5}] {f.kind:<22} L{f.table_line}  {f.detail}")
        lines.append(f"        cell> {f.cell}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text with GFM tables")
    ap.add_argument("--tol", type=float, default=None,
                    help="fixed flag threshold in percentage points (default: half a unit in "
                         "the last printed place of each cell, e.g. 0.5 for '15%%', 0.05 for '15.0%%')")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any PERCENT_MISMATCH, 2 if no percentage could be checked")
    ap.add_argument("--quiet", action="store_true", help="suppress the report; exit code only")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a text report")
    ap.add_argument("--out", help="write the JSON artifact to this path")
    args = ap.parse_args(argv)

    try:
        text = open(args.manuscript, encoding="utf-8").read()
    except OSError as e:
        print(f"error: cannot read manuscript: {e}", file=sys.stderr)
        return 2

    rep = audit(text, source=args.manuscript, tol=args.tol)
    payload = {"source": rep.source, "verdict": rep.verdict,
               "n_mismatch": rep.n_mismatch, "n_checked": rep.n_checked, "n_skipped": rep.n_skipped, "findings": [asdict(f) for f in rep.findings]}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"detector": "check_table_percentages", **payload}, fh, ensure_ascii=False, indent=2)

    if not args.quiet:
        print(json.dumps({"detector": "check_table_percentages", **payload}, ensure_ascii=False, indent=2) if args.json
              else format_report(rep, color=sys.stdout.isatty()))

    if args.strict and rep.verdict == "NOT_ASSESSED":
        return 2
    return 1 if (args.strict and rep.n_mismatch) else 0


if __name__ == "__main__":
    raise SystemExit(main())
