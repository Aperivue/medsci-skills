#!/usr/bin/env python3
"""Cohort arithmetic gate for observational studies (self-review Phase 2.5 / 2.5b).

Phase 2.5 covers n/N percentage arithmetic and Phase 2.5b reconciles SR/MA
study counts from ID sets. Neither covers the cohort-specific arithmetic that a
reviewer recomputes by hand and that survives a single prose pass because every
section echoes the same wrong number:

  1. RATE_BACKCALC     a reported incidence rate must invert to its own
                       numerator/denominator: rate ~= events / person-years * scale.
                       An impossible rate (more implied events than person-time, or
                       a rate that does not recompute from the stated events and PY)
                       is the failure mode where "X per 1,000 person-years" was
                       transcribed or computed wrong.
  2. CASCADE_SUM       a STROBE exclusion cascade must balance: start - sum(excluded)
                       == final analytic N; and a complete-case statement must
                       balance: total - missing == complete. A footnote that says
                       3,667 where 4,252 - 583 = 3,669 is this finding.
                       A list with one verb is read too ("3,685 were excluded for age,
                       394 for a missing BMI, and 165 for ..."), within one paragraph
                       and only when every count in it is accounted for.
  3. PARTITION_OVERLAP an ordinal tier/stratum partition that is presented as
                       mutually exclusive must satisfy sum(stratum N) == unique
                       total and sum(stratum events) == total events. A tier split
                       whose denominators sum above the unique cohort double-counts
                       subjects; a table where every stratum n equals the grand
                       total is a stratum-total mis-entry. This also fires on an
                       in-text PROSE enumeration presented as an exhaustive split
                       of a stated total (>=3 "count (pct%)" categories with
                       partition-cue language, e.g. "of the 289 cases, 37 (12.8%)
                       ... 185 (64.0%) ... 103 (35.6%) ...") when the counts do not
                       sum to the total or the percentages do not sum to ~100% --
                       the sign that a non-exclusive component was mixed among the
                       mutually exclusive categories. The partition-cue gate keeps
                       it off legitimate overlapping-attribute prose (comorbidity
                       prevalence). In a manuscript, four or more rows, or a
                       sentence whose percentages do not add up to 100, must
                       come to between half and one and a half times the total
                       (or miss it by one zero): further off, they are usually
                       not a split. So a very large mismatch can stay silent.
                       A --data file is held to the exact sum.
  4. ANALYSIS_UNIT_   when --data carries a subject ID and records > unique
     UNDISCLOSED       subjects (health-screening / EMR / registry repeat
                       attendees), observations are non-independent -> anti-
                       conservative CIs. Fires only when the manuscript discloses
                       neither the analysis unit nor a one-record-per-subject
                       sensitivity. Pass --id-col, or it auto-detects a common ID
                       column name (with a cardinality guard).

The script is deterministic but conservative: it fires only when it can extract a
complete equation (all operands present in one window, or a Total row in a parsed
table, or recomputable columns in --data). Read the reconciliation table; a missed
case is safer than a false Major on a widely-used gate.

INPUTS
  --manuscript  manuscript markdown/text (required). Prose equations + GFM tables
                are parsed from it.
  --data        optional CSV for exact recompute. Auto-detected columns:
                  events / event / n_events / cases
                  person_years / py / person-years / personyears
                  rate / ir / incidence_rate          (RATE_BACKCALC)
                  stratum / tier / group + n / count + (events)  (PARTITION_OVERLAP)
                A row whose label normalizes to total/overall is the marginal.

OUTPUT
  A reconciliation table (stdout) and, with --out, a JSON artifact:
    {manuscript, data, claims[{verdict, severity, detail, where}], summary}
  verdicts RATE_BACKCALC / CASCADE_SUM / PARTITION_OVERLAP are Major candidates;
  FOLLOWUP_VS_CRITERION, SUBGROUP_DUPLICATE_CI (the same subgroup rendered twice in one
  table with divergent confidence intervals) and NESTED_MODEL_NO_BASELINE (nested
  discrimination models sharing a covariate set with no base-model row / ΔC) are Minor.
  Exit 1 (with --strict) when any Major-severity claim exists.

Stdlib-only (csv / json / re / argparse). Exit codes: 0 clean (or report-only),
1 Major claim(s) found (with --strict), 2 input/usage error.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

# Relative tolerance for a rate to "recompute" from events/PY (covers rounding of
# the displayed rate and of the inputs). 5% is generous; a real impossible rate
# misses it by far more.
RATE_REL_TOL = 0.05
SCALE_WORDS = {"100": 100, "1,000": 1000, "1000": 1000, "10,000": 10000, "10000": 10000,
               "100,000": 100000, "100000": 100000}

TOTAL_LABELS = ("total", "overall", "all", "whole cohort", "entire cohort", "full cohort",
                "all participants", "all subjects", "all patients")


# --- number / column helpers ----------------------------------------------

def _num(s: str):
    """Parse '1,234' / '1234' / '3.5' -> float, else None."""
    if s is None:
        return None
    m = re.search(r"-?\d[\d,]*\.?\d*", s.strip())
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _ints_in(text: str) -> list[int]:
    """All comma-grouped integers in a span, as ints (drops decimals/percent)."""
    out = []
    for m in re.finditer(r"\d[\d,]*(?!\.\d)", text):
        try:
            out.append(int(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return out


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _is_total_label(label: str) -> bool:
    n = _norm(label)
    return any(n == t or n.startswith(t + " ") or n == t.replace(" ", "") for t in TOTAL_LABELS)


# A hint shorter than this is matched only exactly — never as a substring.
MIN_SUBSTRING_HINT = 3


def _pick(header: list[str], hints: tuple[str, ...]):
    norm = [_norm(h) for h in header]
    for hint in hints:
        h = _norm(hint)
        for i, col in enumerate(norm):
            if col == h and h:
                return i
    # Substring fallback, with the guard the exact pass does not need. A hint of one or two
    # characters has no business matching a longer word: the hint "n" found "Normal" in the
    # header of an exposure-stratified Table 1, so every characteristic row's Normal-column
    # value was summed as if it were a stratum size and compared with the column's "total".
    # The same one-character-substring bug was fixed once in check_confounding_completeness
    # and never here. Longer hints still match, but only on a word boundary.
    for hint in hints:
        h = _norm(hint)
        if len(h) < MIN_SUBSTRING_HINT:
            continue
        for i, col in enumerate(norm):
            if col and re.search(rf"(?<![a-z0-9]){re.escape(h)}(?![a-z0-9])", col):
                return i
    return None


# --- Check 1: RATE_BACKCALC ------------------------------------------------

RATE_LINE_RE = re.compile(
    r"([0-9][0-9,]*\.?[0-9]*)\s*(?:per|/)\s*([0-9][0-9,]*)\s*person[-\s]?years?", re.I)
# The numerator must be a count glued to a count noun (events/cases), optionally
# "N incident cases/events". Two guards against grabbing the wrong integer:
#   (a) lookbehind (?<![A-Za-z0-9.]) so a tier label's digit ("T1") or a decimal's
#       fractional part ("0.97") is never captured as the numerator;
#   (b) drop the bare "incident" alternative, which matched the word in "incident
#       rate" and bound the nearest stray small integer (the false-positive source).
#   (c) a HYPHEN or slash before the digit means it belongs to a label, not to the count:
#       "417 ABC R2-1 events occurred" bound the 1 of "R2-1" and reported the rate as
#       irreconcilable with 1 event. When the count cannot be bound the check must say
#       nothing — an unbindable numerator is not evidence of an arithmetic error.
EVENTS_NEAR_RE = re.compile(
    r"(?<![A-Za-z0-9.\-\u2013\u2014/])([0-9][0-9,]*)\s*(?:incident\s+)?(?:events?|cases?)\b", re.I)
# Person-time is frequently reported to one decimal ("12,630.3 person-years"). Without the
# decimal branch the integer part failed to reach the noun and the FRACTIONAL DIGIT matched
# instead — a cohort of "3 person-years" — so the same lookbehind applies here.
PY_NEAR_RE = re.compile(
    r"(?<![A-Za-z0-9.\-\u2013\u2014/])([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:person[-\s]?years?|py\b)", re.I)


# With zero events the sentence often carries a number that is not the rate of that group: an upper
# confidence bound, a "<" value, or the rate of the other arm. None of them recomputes to zero, so a
# zero count is compared only when the sentence gives one count and a plain rate.
BOUND_BEFORE_RATE_RE = re.compile(
    r"(?:[<\u2264]|&lt;|\b(?:below|under|less\s+than|lower\s+than|fewer\s+than|up\s+to|at\s+most|no\s+more\s+than))\s*\.?$"
    r"|\d\s*(?:[-–—]|to)\s*\.?$"
    r"|\b(?:(?:confidence|credible|upper|lower)\s+(?:bounds?|limits?|intervals?)|CIs?|upper\s+[\d.]+\s*%)(?![\w])", re.I)
INTERVAL_AFTER_RATE_RE = re.compile(r"\s*[,;(]?\s*(?:upper\s+)?[\d.]+\s*%\s*(?:CI|confidence)\b(?![^;.]*?\d)"
                                    r"|\s*(?:or\s+(?:less|lower|below|fewer))\b", re.I)
PLAIN_NUMBER_RE = re.compile(r"\s*[+-]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?\s*$", re.I)
OTHER_ARM_RE = re.compile(
    r"\b(?:versus|vs|whereas|compared\s+with|compared\s+to|respectively)\b|\band\s+\d[\d,]*\s+(?:in|among|for)\b"
    r"|\b(?:and|while|but)\s+(?:the\s+)?(?:\w+\s+){0,2}(?:group|arm|cohort|patients|participants|controls)\s+(?:had|has|showed|was|were)\b", re.I)


def _zero_count_is_ambiguous(line: str, rate: re.Match) -> bool:
    return bool(BOUND_BEFORE_RATE_RE.search(line[:rate.start()])
                or INTERVAL_AFTER_RATE_RE.match(line, rate.end())
                or OTHER_ARM_RE.search(line)
                or len(EVENTS_NEAR_RE.findall(line)) > 1)


def _sentences(text: str) -> list[str]:
    """Split into sentences after flattening intra-paragraph line wraps, so a
    sentence that the source wrapped across lines is still one unit. Markdown
    table rows (pipe-delimited) are kept as their own units."""
    units = []
    for para in re.split(r"\n[ \t]*\n", text):
        if para.lstrip().startswith("|"):
            units.extend(para.splitlines())
            continue
        flat = re.sub(r"\s*\n\s*", " ", para).strip()
        units.extend(re.split(r"(?<=[.;])\s+", flat))
    return [u for u in units if u.strip()]


def check_rate_text(text: str) -> list[dict]:
    """Fire when a single sentence carries a rate, an event count, and a
    person-time, and the rate does not recompute from them."""
    claims = []
    for line in _sentences(text):
        rm = RATE_LINE_RE.search(line)
        if not rm:
            continue
        rate = _num(rm.group(1))
        scale = _num(rm.group(2))
        if rate is None or not scale:
            continue
        em = EVENTS_NEAR_RE.search(line)
        # the PY in "rate per <scale> person-years" is the scale, not the cohort PY;
        # the cohort PY is a *different*, larger person-time figure in the same span.
        py_candidates = [float(g.replace(",", "")) for g in PY_NEAR_RE.findall(line)]
        py_candidates = [p for p in py_candidates if abs(p - scale) > 1e-9]
        if not em or not py_candidates:
            continue
        events = _num(em.group(1))
        py = max(py_candidates)  # cohort person-time is the larger figure
        if events is None or py <= 0:
            continue
        if events == 0 and _zero_count_is_ambiguous(line, rm):
            continue
        expected = events / py * scale
        # Compare expected <= 0 too. Dropping it let a non-zero rate over zero
        # events (and a negative event count) pass with no claim. |expected|
        # keeps the relative tolerance, so a zero recomputation flags any
        # non-zero rate and never divides by zero. Skipped above: no person-time,
        # and a zero count whose number is a bound or another arm's rate.
        if abs(rate - expected) / max(abs(expected), 1e-9) > RATE_REL_TOL:
            claims.append({
                "verdict": "RATE_BACKCALC",
                "severity": "Major",
                "detail": (f"reported rate {rate:g} per {int(scale):,} PY does not recompute "
                           f"from {int(events):,} events / {py:,.6g} PY "
                           f"(= {expected:.4g} per {int(scale):,})"),
                "where": line.strip()[:160],
            })
    return claims


def check_rate_csv(rows: list[dict]) -> list[dict]:
    claims = []
    if not rows:
        return claims
    header = list(rows[0].keys())
    ei = _pick(header, ("events", "event", "n_events", "cases", "n_cases"))
    pi = _pick(header, ("person_years", "person-years", "personyears", "py", "person years"))
    ri = _pick(header, ("rate", "ir", "incidence_rate", "incidence rate"))
    si = _pick(header, ("scale", "per", "rate_per"))
    if ei is None or pi is None or ri is None:
        return claims
    cols = list(header)
    for idx, row in enumerate(rows):
        events = _num(row[cols[ei]])
        py = _num(row[cols[pi]])
        rate = _num(row[cols[ri]])
        scale = _num(row[cols[si]]) if si is not None else 1000.0
        if None in (events, py, rate) or not scale or py <= 0:
            continue
        if events == 0 and not PLAIN_NUMBER_RE.match(row[cols[ri]]):
            continue  # "<0.1" or "upper 95% CI 0.37" is a bound, consistent with zero events
        expected = events / py * scale
        # Compare expected <= 0 too. Dropping it let a non-zero rate over zero
        # events (and a negative event count) pass with no claim. |expected|
        # keeps the relative tolerance, so a zero recomputation flags any
        # non-zero rate and never divides by zero. Skipped above: no person-time,
        # and a zero count whose number is a bound or another arm's rate.
        if abs(rate - expected) / max(abs(expected), 1e-9) > RATE_REL_TOL:
            claims.append({
                "verdict": "RATE_BACKCALC",
                "severity": "Major",
                "detail": (f"row {idx + 1}: rate {rate:g} per {int(scale):,} PY != "
                           f"{events:g}/{py:g}*{int(scale):,} = {expected:.4g}"),
                "where": f"--data row {idx + 1}",
            })
    return claims


# --- Check 2: CASCADE_SUM --------------------------------------------------

COMPLETE_CASE_RE = re.compile(
    r"\b(?:of|among|from)\s+([0-9][0-9,]{2,})\b.{0,80}?"
    r"\b([0-9][0-9,]{1,})\s*(?:had|were|with)?\s*"
    r"(?:missing|incomplete|excluded|without)\b.{0,80}?"
    r"\b(?:leaving|remaining|resulting in|yielded?|left|final(?:ly)?|analyti\w+|included)\D{0,20}"
    r"([0-9][0-9,]{2,})\b",
    re.I | re.S)

# An exclusion flow within one paragraph, also as a list with one verb: "Of 9,254 participants, 3,685 were
# excluded for age, 394 for a missing BMI, and 165 for ...; the final sample comprised 5,010." An equation
# is built only when EVERY whole number between the start and the final count is accounted for: one
# unexplained number, a number in words, an overlap of reasons or a change of unit, and the flow is left
# alone. An earlier version paired the first "screened" with the first "included" of the whole document and
# summed whatever stood beside "excluded" in between; on 481 open-access papers fetched from PubMed Central
# (2026-12-26, development use, not the held-out set) all four alerts of that pairing were wrong.
_N = r"(\d{1,3}(?:,\d{3})+|\d+)(?![\d,]*\d|\.\d|\s*%|[-\u2010-\u2015/]\d)"
_PEOPLE = r"(?:participants?|patients?|subjects?|individuals?|persons?|people|adults?|children|women|men|respondents?)"
_OTHER_UNITS = (r"(?:eyes?|lesions?|nodules?|images?|scans?|exam(?:ination)?s?|samples?|specimens?|records?|reports?|"
                r"visits?|admissions?|hospitali[sz]ations?|episodes?|events?|cases?|EEGs?|ECGs?|CTs?|MRIs?|studies|"
                r"articles?|citations?|knees?|hips?|breasts?|births?|pregnancies|deliveries|tumou?rs?|procedures?|encounters?)")
_UNIT_RE = re.compile(rf"\b(?:({_PEOPLE})|({_OTHER_UNITS}))\b", re.I)
_LIST_START_RE = re.compile(
    rf"\b(?:of|among|from)\s+(?:the\s+|an?\s+|all\s+|these\s+)?(?:(?:initial|total|remaining)\s+(?:of\s+)?)?{_N}(?=\s+[^.;]*?"
    rf"\b(?:{_PEOPLE}|{_OTHER_UNITS})\b)"
    rf"|(?<![\w.,]){_N}\s+(?:[A-Za-z][\w-]*\s+){{0,4}}?(?:{_PEOPLE}|{_OTHER_UNITS})\s+(?:[A-Za-z][\w-]*\s+){{0,6}}?"
    rf"(?:were|was)\s+(?:initially\s+|consecutively\s+|retrospectively\s+)?"
    rf"(?:screened|assessed|identified|enrolled|eligible|recruited|reviewed|included)\b"
    rf"|\bwe\s+(?:\w+ly\s+)?(?:screened|identified|enrolled|recruited|reviewed)\s+(?:a\s+total\s+of\s+)?{_N}"
    rf"(?=\s+(?:[A-Za-z][\w-]*\s+){{0,4}}?(?:{_PEOPLE}|{_OTHER_UNITS})\b)", re.I)
_REASON = (r"(?:for|because|due\s+to|owing\s+to|as|since|with|without|who|whose|that|had|did|lacking|missing|having|"
           r"declined|refused|withdrew|lost|aged|younger|older|under|not)\b")
_LIST_HEAD_RE = re.compile(
    rf"{_N}\s+(?:(?:[A-Za-z][\w-]*\s+){{0,3}})?(?:(?:were|was)\s+)?(?:\w+ly\s+|first\s+|then\s+|also\s+)?(?:excluded|removed)\b"
    rf"|{_N}\s+(?:[A-Za-z][\w-]*\s+){{0,3}}?(?:did\s+not|had|could\s+not|lacked)\s[^.;:,\d]{{1,80}}?\band\s+(?:were|was)\s+(?:excluded|removed)\b"
    rf"|\b(?:excluded|excluding|removed|removing|exclusion\s+of|removal\s+of)\s+{_N}(?=\s+[A-Za-z])", re.I)
_LIST_ITEM_RE = re.compile(
    rf"(?:[,;:]\s*(?:and\s+)?|\band\s+)(?:(?:then|finally|an?|another|further|additional|the\s+other)\s+){{0,3}}{_N}\s+"
    rf"(?:(?:more|other|others|further|additional)\s+)?(?:(?:{_PEOPLE}|{_OTHER_UNITS})\s+)?"
    rf"(?:(?:were|was)\s+(?:\w+\s+)?(?:excluded|removed)\s+)?{_REASON}", re.I)
_FILL = (r"(?:(?:us|with|an?|the|of|by|total|final|full|overall|only|just|analy(?:tic|tical|sis|ses)|study|sample|cohort|population|"
         r"dataset|set|size|number|remaining|eligible|therefore|then|thus|finally|comprised|comprising|included|including|"
         r"consisted|consisting|was|were|is|contained|totall?ed)\s+)")
_KEPT = r"(?:were|was)\s+(?:finally\s+|ultimately\s+)?(?:included|retained|analy[sz]ed)\b"
_LIST_FINAL_RE = re.compile(
    rf"\b(?:leaving|yielding|resulting\s+in|resulted\s+in)\s+{_FILL}{{0,7}}?{_N}"
    rf"|\bfinal\s+(?:(?!\d|exclu|remov)[\w-]+\s+){{0,3}}?(?:sample|cohort|population|dataset|set|analysis)\s+{_FILL}{{0,5}}?{_N}"
    rf"|\bremaining\s+{_N}"
    rf"|\b(?:finally|ultimately|overall|thus|therefore|in\s+total),?\s+{_N}\s+(?:(?!\d|exclu|remov)[\w-]+\s+){{1,6}}?{_KEPT}"
    rf"|{_N}\s+(?:(?!\d|exclu|remov|(?:with|in|who|from|of|for|without)\b)[\w-]+\s+){{0,2}}?(?:{_PEOPLE}|{_OTHER_UNITS})\s+{_KEPT}"
    rf"|{_N}\s+{_KEPT}(?=\s*(?:[.,;:]|$|in\s+(?:the|this|our)\s+(?:\w+\s+){{0,2}}?(?:analys[ei]s|study|cohort|sample)\b))"
    # "300 excluded, and 850 patients included in the final analysis"; "850 patients comprised the final cohort"
    rf"|(?:[,;]|\band)\s+{_N}\s+(?:{_PEOPLE}|{_OTHER_UNITS})\s+(?:finally\s+)?(?:included|retained|analy[sz]ed)\s+in\s+the\s+(?:final|present|current)\s+(?:analys[ei]s|study|cohort|sample)(?=\s*(?:[.;]|$))"
    rf"|{_N}\s+(?:{_PEOPLE}|{_OTHER_UNITS})\s+(?:comprised|constituted|formed|made\s+up)\s+(?:the|our)\s+final\s+(?:(?:study|analytic|patient)\s+)?(?:cohort|sample|population|dataset)\b", re.I)
# What may follow the final count: nothing, a clause about the whole sample, or up to two adjectives and the
# start's own unit. An unknown noun ("12 hospitals", "820 pairs") means the number counts something else.
_LIST_TAIL_RE = re.compile(rf"\s*(?:$|[,.;:)]|(?:for|in|as|to|with|at|who|whose|were|was|comprised|constituted|formed|made|remained|remaining\b(?!\s+\w+s\b))\b"
                           rf"|(?:(?![\w-]*match|pair)[A-Za-z][\w-]*\s+){{0,2}}?({_PEOPLE}|{_OTHER_UNITS})\b)", re.I)
# "300 were excluded for several reasons" gives one total; how the reasons overlap does not change it.
_LIST_REASONS_RE = re.compile(r"\b(?:for|due\s+to)\s+(?:several|multiple|various|different)\s+(?:other\s+)?reasons\b", re.I)
_SEXED_RE = re.compile(r"(?:men|women|children)$", re.I)
_LIST_STOP_RE = re.compile(
    rf"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty)"
    rf"(?:-\w+)?\s+(?:(?:[A-Za-z][\w-]*\s+){{0,2}}?(?:{_PEOPLE}|{_OTHER_UNITS})|other|others|more|further|additional|were|was|"
    rf"withdrew|declined|refused|died|due|{_REASON})\b"
    r"|\b(?:respectively|overlap\w*|more\s+than\s+one|multiple|several|some|mutually|"
    r"(?:of|among)\s+(?:whom|which|these|those|them)|match(?:ed|ing)|random\w*|sampled|added|adding|re-?included|reinstat\w*|propensity|per|each)\b", re.I)
# "100 for scans and 20 for both": the groups overlap. "both A and B" is no overlap.
_LIST_OVERLAP_RE = re.compile(r"\bboth\b(?!\s[^,.;()]*\band\b|\s+(?:the\s+)?(?:arms|groups|cohorts|sexes|readers|cent(?:er|re)s|sites)\b)|\boverlap\w*|\bmore\s+than\s+one\b|\bmutually\s+exclusive\b"
                              r"|\b(?:several|multiple|two\s+or\s+more)\s+(?:exclusion\s+)?(?:criteri|reason)", re.I)
# The count of one arm or one data split is not what remains of the start.
_LIST_PART_RE = re.compile(r"\b(?:training|validation|derivation|development|test(?:ing)?|discovery|intervention|control|"
                           r"treatment|placebo|comparison|exposed|unexposed)\s+(?:cohort|set|group|arm|sample|dataset|population)s?\b"
                           r"|\bfor\s+(?:model\s+)?(?:training|validation|testing|derivation|development)\b"
                           r"|\b(?:in\s+each|per)\s+(?:\w+\s+)?(?:group|arm|cohort|set)\b", re.I)
# "included 640 patients with diabetes" can name a subset; "with complete data" describes the whole sample.
_LIST_SUBSET_RE = re.compile(rf"\s+(?:{_PEOPLE}|{_OTHER_UNITS})\s+with\s+(?!(?:an?\s+|the\s+)?(?:complete|available|valid|full|"
                             r"sufficient|adequate|usable|evaluable|non-?missing|follow|data)\b)", re.I)
_LIST_CONSENT_RE = re.compile(r"\bwho\s+(?:consented|agreed)\b", re.I)
_LIST_SIDE_RE = re.compile(r"\b(?:sensitivity|secondary|exploratory|post[- ]hoc|sub-?(?:study|group|set|analysis|sample)|per[- ]protocol)\b", re.I)
# A verb of exclusion that no count belongs to: "We also excluded patients with missing data."
_LIST_VERB_RE = re.compile(r"(?<!these )(?<!all )(?<!such )(?<!the )\b(?:excluded|excluding|exclusion|removed|removing|removal)\b"
                           r"(?!\s*(?:criteri|,))", re.I)
# A step that takes people out without a count: a selection, or "... and those with missing data".
_LIST_UNCOUNTED_RE = re.compile(rf"\b(?:we|then|further|and)\s+(?:select|restrict|limit)(?:ed)?\b|\b(?:was|were)\s+(?:then\s+|further\s+)?"
                                rf"(?:selected|restricted|limited)\b|\blistwise\b|\bdozens?\b"
                                r"|\bthose\s+(?:with|without|who|whose|aged|lacking|missing)\b[^.;,]*?\b(?:were|was)\s+(?:eligible|included|considered)\b"
                                rf"|\band\s+(?:those|any|all|{_PEOPLE})\s+(?:with|without|who|whose|aged|lacking|missing)\b", re.I)
# "100 were excluded for stroke, and 200 had diabetes": such a count need not be an exclusion.
_LIST_WEAK_RE = re.compile(r"\s+(?:[A-Za-z][\w-]*\s+){0,2}?(?:with|without|who|whose|that|had|having|lacking|missing|aged|younger|older|under)\b", re.I)
_LIST_KEPT_ITEM_RE = re.compile(r"\b(?:retained|kept|included|analy[sz]ed)\b", re.I)
_LIST_ITEM_UNIT_RE = re.compile(rf"\s+(?:(?!{_REASON}|were\b|was\b)[A-Za-z][\w-]*\s+){{0,2}}?(?:({_PEOPLE})|({_OTHER_UNITS}))\b", re.I)
# "A total of 2,747 studies were eliminated after screening": also a step.
_LIST_GONE_RE = re.compile(r"\s+(?:(?!(?:after|that|which|who)\b)[A-Za-z][\w-]*\s+){0,4}?(?:were|was)\s+(?:\w+ly\s+|then\s+|first\s+)?(?:eliminated|discarded|rejected|dropped|omitted)\b", re.I)
_COMPLETE_OTHER_RE = re.compile(r"\s+(?:(?!(?:with|for|in|after|before|who|from)\b)[\w:-]+\s+){0,2}?(?:[\w-]*match(?:ed|ing)|pairs?)\b", re.I)
_COMPLETE_UNIT_RE = re.compile(r"\s+(?:(?!(?:with|for|in|after|before|who|from)\b)[a-z][\w-]*\s+)?(?:eyes?|lesions?|nodules?|images?|scans?|samples?|specimens?|visits?|knees?|hips?|breasts?|tumou?rs?|procedures?)\b", re.I)
_COMPLETE_WORDS_RE = re.compile(r"\band\s+(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty(?:-\w+)?)\s+"
                                rf"(?:(?:{_PEOPLE}|others?|more)\s+)?(?:for|due|because|with|without|who|had|were|was|withdrew|declined|refused|died)\b", re.I)
# "leaving 320 women and 280 men": a second count in the same sentence is the other part of the remainder, unless its
# wording makes it a subset ("of whom 20", "with 20") or an event ("and 20 died").
_SUBSET_BEFORE_RE = re.compile(r"\b(?:of\s+(?:whom|which|these|them)|with|including|among\s+(?:whom|which|these|them)|after|during|(?<!we\s)(?<!also\s)ha(?:d|s|ve))\s*,?\s+(?:(?:only|about|another|a\s+total\s+of)\s+)?$", re.I)
# Whatever else it says, a later sentence gives the other part when the count belongs to a named part, to "the other" people or to another treatment:
# "The second group comprised 300 patients.", "Placebo was used in 300 patients."
_PART_WORD = r"(?:arm|group|cohort|subset|subgroup|half|set|sample|dataset|population|controls|cases)s?"
_PART_BEFORE_RE = re.compile(rf"\b{_PART_WORD}\b[^.;\d]{{0,40}}$|\b(?:other|remaining|rest|further|another|additional)\s+(?:\w+\s+){{0,2}}?$"
                             r"|\b(?:given|administered|offered|prescribed|used|applied|performed|received|undergone|assigned|allocated)\s+(?:to|in|by|for|on|with)\s+(?:the\s+|a\s+total\s+of\s+)?$", re.I)
_PART_AFTER_RE = re.compile(rf"\s*(?:[A-Za-z][\w-]*\s+){{0,3}}?(?:(?:in|to|into|formed|comprised|constituted|served\s+as|as)\s+(?:the\s+|an?\s+)?(?:[\w-]+\s+){{0,3}}?{_PART_WORD}\b"
                            r"|(?:were|was)\s+(?:\w+ly\s+)?(?:treated|managed|given|assigned|allocated|randomi[sz]ed)\b|(?:received|underwent|took|used)\b)", re.I)
# "leaving 320 women. There were 280 men.": a later sentence may give the other part in any wording, unless it counts
# events ("The number of deaths was 20"), a feature of some patients ("20 patients had diabetes") or no patients at all.
_EVENT_BEFORE_RE = re.compile(r"\b(?:deaths?|died|events?|recurrences?|relapses?|complications?|dropouts?|withdrawals?|lost|loss(?:es)?|readmissions?)\b", re.I)
_NO_PART_RE = re.compile(rf"\s+(?:(?!who\b|with\b|in\b)[A-Za-z][\w-]*\s+){{0,2}}?(?:had|have|has|hospitals?|cent(?:er|re)s?|sites?|countries|readers?|radiologists?|variables?|features?|"
                         r"who\s+(?:died|relapsed|withdrew|developed|experienced|were\s+lost)|predictors?|covariates?|bootstrap|iterations?|folds?)\b(?!\s+(?:formed|surgery))", re.I)
# "20 deaths in the control group": a count of events, whichever part it names.
_EVENT_RE = re.compile(r"(?:\s*(?:(?!in|with|for|from|who)[A-Za-z][\w-]*\s+){0,4}?(?:deaths?|died|events?|recurrences?|relapsed?|complications?|dropouts?|withdr[ae]w\w*|"
                       r"lost|strokes?|infarctions?|experienced|developed|readmitted|discontinued|dropped)\b(?!-|\s+(?:patients|participants|survivors|subjects|women|men|controls|cases(?!\s+(?:occurred|developed|during|over|were|was)))\b))", re.I)
# "In the external dataset, 450 patients comprised the final cohort": the final count of other people than the start's.
_DATA = r"(?:data\s?(?:set|base)s?|cohorts?|registr(?:y|ies)|hospitals?|cent(?:er|re)s?|institutions?|sites?|populations?|samples?|sets?|groups?|arms?)"
_OTHER_DATA_RE = re.compile(rf"\b(?:external(?:ly)?|independent|separate|second|third|another|other|replication|validation)\s+"
                            rf"(?:(?!\d)[\w-]+\s+){{0,2}}?{_DATA}\b|\b(?:for|in|at)\s+(?:the\s+)?external\s+(?:validation|testing|test)\b", re.I)
_IN_DATA_RE = re.compile(rf"(?:^|[.;,]\s+|\b(?:and|while|whereas)\s+)(?:in|from|at|within|for)\s+(?:the\s+|an?\s+|our\s+)?((?:(?!\d)[\w-]+\s+){{1,4}}?{_DATA})\s*,", re.I)
_SAME_DATA_RE = re.compile(r"\b(?:final|entire|whole|overall|total|study|analy\w+|present|current|intention|full|complete|eligible|main|primary|same|this|remaining|resulting|patient)\b", re.I)
# "At Hospital B, 450 patients comprised the final cohort": a place that opens the sentence with the final count, told by a
# label or by a word such as University. A bare name is not read: "At Diagnosis," and "At Johns Hopkins," look the same.
_LABEL = r"(?:hospital|cent(?:er|re)|site|institution|clinic|cohort|data\s?(?:set|base)|registry)\s+(?-i:[A-Z]|\d{1,2}|[IVX]+)"
_AT_PLACE_RE = re.compile(rf"(?:^|[.;]\s+|\b(?:and|while|whereas)\s+)(?:in|from|at)\s+(?:the\s+)?({_LABEL}"
                          r"|(?-i:University|Institute|College)\s+of(?:\s+(?-i:[A-Z])[\w'\u2019-]+){1,3}|(?:(?-i:[A-Z])[\w'\u2019-]+\s+){1,4}(?-i:University|Institute|College))"
                          r"\s*,\s*(?:(?:a\s+total\s+of|the\s+(?:remaining|other))\s+)?$", re.I)
_ANY_LABEL_RE = re.compile(rf"\b{_LABEL}\b", re.I)
_LIST_REACH = 3000  # characters; a flow longer than this is not one statement
_LIST_MAX_NUMBERS = 200  # a paragraph with more numbers is pasted data, not a sentence
# "163 251 patients": several journals group thousands with a space.
_SPACED_THOUSANDS_RE = re.compile(r"(?<![\d.,])(?<!\d\s)\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+(?![\d,]|\.\d|\s\d)")
# Numbers that count nobody: a bound, an age, a dose or a duration, a year, a citation.
_NOT_A_COUNT_RE = re.compile(
    r"(?:[<>=\u2264\u2265\u00b1~]|\b(?:than|least|most|aged?|under|over|below|above|score|grade|stage|type|phase|version|day|week|month|table|figure|fig\.))\s*\d[\d,.]*"
    r"|\d[\d,.]*(?:\s*(?:-|\u2013|to|or|and)\s*\d[\d,.]*)?[\s-]*(?:%|years?|yrs?|y\b|months?|weeks?|days?|hours?|h\b|min(?:utes?)?\b|seconds?|mm|cm|kg|mg|ml|g\b|points?)"
    r"|\d+\.\d+|\[[^\]]*\]|(?<![\d,])(?:19|20)\d\d\s*(?:-|\u2013|to|and|through)\s*(?:19|20)?\d\d(?!\d|,\d)"
    r"|\b(?:in|since|before|after|between|until|by|from|January|February|March|April|May|June|July|August|September|October|November|December)\s+(?:19|20)\d\d(?!\d|,\d)"
    r"|\b[A-Za-z]+-?\d+\w*", re.I)


def _unit(text: str):
    """'people', another counted thing in the singular, or None when no counted noun is named."""
    m = _UNIT_RE.search(text)
    if not m:
        return None
    return "people" if m.group(1) else m.group(2).lower().rstrip("s")


def _first(m: re.Match):
    return next((int(g.replace(",", "")), i + 1) for i, g in enumerate(m.groups()) if g)


def _list_cascades(text: str) -> list[dict]:
    """Every exclusion flow of one paragraph that can be read completely, balanced or not."""
    out = []
    paras = re.split(r"\n[ \t]*\n", text)
    for number, para in enumerate(paras):
        if para.lstrip().startswith("|") or "exclu" not in para.lower() and "remov" not in para.lower():
            continue
        if len(re.findall(r"\d+", para)) > _LIST_MAX_NUMBERS or re.search(r"\d{12}", para):
            continue
        flat = re.sub(r"\s+", " ", _SPACED_THOUSANDS_RE.sub(lambda m: re.sub(r"\s", ",", m.group(0)), para))
        # Brackets, years, ages and doses are blanked at equal length, so positions stay valid. _read_flow
        # looks at the brackets again and leaves a flow alone when one of them carries a step of its own.
        raw = flat
        for _ in range(2):
            flat = re.sub(r"\([^()]*\)", lambda m: " " * len(m.group(0)), flat)
        flat = _NOT_A_COUNT_RE.sub(lambda m: re.sub(r"\d", "_", m.group(0)), flat)
        done = 0
        for head in _LIST_HEAD_RE.finditer(flat):
            if head.start() < done:
                continue
            starts = list(_LIST_START_RE.finditer(flat, max(done, head.start() - _LIST_REACH), head.start()))
            fm = _LIST_FINAL_RE.search(flat, head.end(), head.end() + _LIST_REACH)
            if not starts or not fm:
                continue
            c = _read_flow(flat, raw, starts[-1], head, fm, "\n\n".join(paras[:number]) + "\n\n")
            if c:
                c["para"], c["span"] = number, (_place(raw, starts[-1].start()), _place(raw, fm.end()))
                c["where"] = raw[starts[-1].start():fm.end()][:160]
                out.append(c)
                done = head.end()
    return out


def _remainder_is_split(after: str, expected: int, final: int) -> bool:
    """Whether the text after the final count says that the count is one part of the remainder: it gives the other part
    ("... in arm A and 280 in arm B"), or the right remainder itself as a number of people or things.
    A number that merely equals the difference ("There were 20 deaths") explains nothing."""
    text = _NOT_A_COUNT_RE.sub(lambda m: re.sub(r"\d", "_", m.group(0)), re.sub(r"\s+", " ", after))
    for m in re.finditer(r"(?<![\w,.])(?:\d[\d,]*\d|\d)(?![\w])", text):
        value = int(m.group(0).replace(",", ""))
        before, rest = re.split(r"[.;]\s", text[:m.start()])[-1], re.split(r"[.;](?:\s|$)", text[m.end():])[0]
        if value == expected and re.match(rf"\s+(?:(?!bootstrap|simulat|permut|resampl)[A-Za-z][\w-]*\s+){{0,2}}?(?:{_PEOPLE}|{_OTHER_UNITS})\b", rest, re.I):
            return True
        if value != expected - final or value <= 0 or _EVENT_RE.match(rest):
            continue
        same_sentence = not re.search(r"\.\s", text[:m.start()])
        if not _SUBSET_BEFORE_RE.search(before) and (same_sentence or not _EVENT_BEFORE_RE.search(before) and not _NO_PART_RE.match(rest)):
            return True
        if _PART_BEFORE_RE.search(before) or _PART_AFTER_RE.match(rest):
            return True
    return False


def _story(para: str, start: int, end: int) -> str:
    """The sentence with the starting count, and the one before it when that names one source: "The study used the MIMIC-IV
    database. Of 1,000 patients, ...". After "MIMIC-IV and eICU" nothing says which of the two the count belongs to."""
    at = max((m.end() for m in re.finditer(r"\.\s+", para[:start])), default=0)
    before = re.split(r"\.\s+", para[:at].rstrip().rstrip("."))[-1]
    several = re.search(r"\b(?:and|or|two|both|three|several|versus|plus|as\s+well\s+as)\b|[,;]", re.sub(r"\d\s+and\s+(?=\w*\s*\d)", " ", before))
    return ("" if several else before + " ") + para[at:end]


_ALL_OF_THEM_RE = re.compile(rf"\s*(?:(?:all|these|the)\s+)?(?:(?:of|the|these|remaining|included|enrolled|eligible|study)\s+){{0,3}}(?:{_PEOPLE})\b", re.I)


def _other_dataset(story: str, last: str, final: str, after: str, earlier: str = "") -> bool:
    """Whether the final count belongs to other people than the start. `story` runs up to the first exclusion's reason, `last`
    from there to the wording of the final count, `final` is that wording and `after` the rest of its sentence.
    A dataset that `story` names is the start's own. In "treated at another hospital, leaving 850" it is a reason, so
    between the two counts a dataset is read only where a sentence opens with it. `earlier` is the paper before the start."""
    plain = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    known = plain(story)
    known_kinds = {m.group(0).split()[0].lower() for m in _OTHER_DATA_RE.finditer(story)}  # "second hospital", then "second cohort"
    named = [m.group(1) for m in _IN_DATA_RE.finditer(last) if re.search(r"[A-Z]", m.group(1)) and not _SAME_DATA_RE.search(m.group(1))]
    opens = re.compile(rf"\s*(?:(?:in|at|from|for|the|an?|our|final)\s+){{0,3}}?(?={_OTHER_DATA_RE.pattern})", re.I)
    for sentence in re.split(r"(?<=\.)\s", last)[1:]:
        if opens.match(sentence):
            named.append(_OTHER_DATA_RE.search(sentence).group(0))
    named += [m.group(0) for m in _OTHER_DATA_RE.finditer(final)]
    source = re.match(rf"\s*(?:(?:{_PEOPLE}|{_OTHER_UNITS})\s+)?(?=(?:in|from|of|at|for)\s)(?:[\w-]+\s+){{1,3}}?(?={_OTHER_DATA_RE.pattern})", after, re.I)
    named += [_OTHER_DATA_RE.search(after, source.end()).group(0)] if source else []
    named = [x for x in named if x.split()[0].lower() not in known_kinds]
    place = _AT_PLACE_RE.search(last)
    if place:
        here = re.compile(r"\b" + r"\s+".join(map(re.escape, place.group(1).split())) + r"\b", re.I)
        # Named further up, it is the start's own place only when it is the one place there.
        only = lambda x: here.search(x) and all(here.fullmatch(m.group(0)) for m in _ANY_LABEL_RE.finditer(x))
        before = re.split(r"(?<=\.)\s+", re.sub(r"\s+", " ", earlier).strip())
        # The sentence with the start is `story`'s, so `earlier` may end inside it.
        alone = only(earlier) or any(only(x) for x in before[-2:])
        # "All patients were enrolled at Hospital B" between the two counts says it as well.
        between = re.split(r"(?<=\.)\s+", last[:place.start()] + ".")
        said = any(here.search(x) and _ALL_OF_THEM_RE.match(x) for x in between) or re.search(rf"\bat\s+(?:the\s+)?{here.pattern}\W*$", between[0], re.I)
        if not here.search(story) and not alone and not said:
            return True
    # "MIMIC-IV", then "the MIMIC-IV database": the name decides, not the noun after it.
    names = [[w for w in x.split() if re.search(r"[A-Z]", w) and not re.fullmatch(_DATA, w, re.I)] or [x] for x in named]
    return any(plain(w) not in known for words in names for w in words)


def _place(text: str, at: int) -> int:
    """A position that survives a change of white space and of the thousands separator."""
    return sum(ch.isalnum() for ch in text[:at])


def _read_flow(flat: str, raw: str, sm: re.Match, head: re.Match, fm: re.Match, before: str = ""):
    start, sg = _first(sm)
    final, fg = _first(fm)
    lo, hi = sm.end(sg), fm.start(fg)
    if _LIST_HEAD_RE.match(flat, sm.start(sg)) or _LIST_GONE_RE.match(flat, sm.end(sg)):
        return None  # "a total of 554 patients were excluded" is a step, not a start
    # The final count stands in the last exclusion's own sentence or in one of the next two.
    items = {}
    for m in _LIST_HEAD_RE.finditer(flat, head.start(), hi):
        v, g = _first(m)
        items[m.start(g)] = (v, m.end(g), True)
    for m in _LIST_ITEM_RE.finditer(flat, head.end(), hi):
        v, g = _first(m)
        items.setdefault(m.start(g), (v, m.end(g), False))
    order = sorted(items)
    values = [items[k][0] for k in order]
    everything = sum(values)
    # "We excluded 300 patients: 200 for age and 100 for stroke": the parts repeat the first count. They are
    # taken out of the sum only after a colon or "including", with no verb of their own, when they add up exactly.
    parts = set()
    for i in range(len(order)):
        for j in range(i + 3, len(order) + 1):
            if order[i] not in parts and re.search(r":|\bincluding\b", flat[items[order[i]][1]:order[i + 1]], re.I) and sum(values[i + 1:j]) == values[i] and not any(items[k][2] for k in order[i + 1:j]):
                parts.update(order[i + 1:j])
                break
    order = [k for k in order if k not in parts]
    values = [items[k][0] for k in order]
    if len(re.findall(r"[.;]\s", flat[items[order[-1]][1]:hi])) > 2:
        return None
    region = re.sub(r"\b(?:of|among)\s+(?:whom|which|these|those|them),?\s+(?=\d)", " ", flat[lo:hi], flags=re.I)
    end = re.search(r"[.;]\s|$", flat[fm.end(fg):])
    sentence_end = fm.end(fg) + end.start()
    seen = raw[lo:sentence_end + 250]
    if len(order) == 1:
        region, seen = _LIST_REASONS_RE.sub(" ", region), _LIST_REASONS_RE.sub(" ", seen)
    if (_LIST_STOP_RE.search(region) or _LIST_UNCOUNTED_RE.search(region) or _LIST_OVERLAP_RE.search(seen)
            or _LIST_PART_RE.search(flat[hi - 40:sentence_end])):
        return None
    verbs = [m.start() for m in _LIST_VERB_RE.finditer(flat, lo, sentence_end)]
    for at in verbs:
        a = max(flat.rfind(". ", 0, at), flat.rfind("; ", 0, at), lo - 1)
        z = re.search(r"[.;]\s|$", flat[at:]).start() + at
        if not any(a < k < z for k in order):
            return None
    if _LIST_SIDE_RE.search(flat[max(flat.rfind(". ", 0, hi), order[-1]):sentence_end]):
        return None
    # "patients with prior surgery (n = 300)": a count that stands only in a bracket is a step of its own.
    # Brackets are harmless when they repeat a count or break the count before them down.
    marks = [lo] + order + [hi]
    for value, a, b in zip([start] + values, marks, marks[1:]):
        inner = [int(x.replace(",", "")) for g in re.findall(r"\((?!\d\))([^()]*)\)", raw[a:b])
                 for x in re.findall(r"(?<![\d,._])\d[\d,]*\d|(?<![\d,._])\d", _NOT_A_COUNT_RE.sub("", re.sub(r"\bn\s*=\s*", "", g)))]
        if inner and sum(inner) != value and any(x != value for x in inner):
            return None
    # Any other whole number must be the running balance ("..., leaving 5,569 adults; of these, 394 ...").
    for m in re.finditer(r"(?<![\d,])\d[\d,]*\d|\d", flat[lo:hi]):
        at = lo + m.start()
        if at in parts:
            continue
        so_far = sum(v for k, v in zip(order, values) if k < at)
        if at not in items and (not so_far or int(m.group(0).replace(",", "")) != start - so_far):
            return None
        if at not in items and at > order[-1]:
            return None  # the balance after the last exclusion is stated; what follows is another step
    # "200 were excluded: 120 for ... and 80 for ..." breaks the first count down. A count followed by a
    # list is one group among the others only if it has a reason of its own.
    for a, b in zip(order, order[1:]):
        own = flat[items[a][1]:b]
        if not items[b][2] and (re.search(r":|\bincluding\b", own, re.I) or not re.search(rf"\b{_REASON}", own, re.I)):
            return None
        clause = re.match(r"[^.;]*[.;]", flat[items[b][1]:hi])
        if not items[b][2] and clause and _LIST_KEPT_ITEM_RE.search(clause.group(0)):
            return None  # "and 200 with diabetes were analyzed separately"
    if any(sum(values[i + 1:j]) == values[i] for i in range(len(values)) for j in range(i + 3, len(values) + 1)):
        return None
    tail = _LIST_TAIL_RE.match(flat[fm.end(fg):sentence_end])
    if not tail:
        return None
    unit, first_noun = _unit(flat[lo:head.end()]), _UNIT_RE.search(flat[lo:head.end()])
    if tail.group(1) and (_unit(tail.group(1)) != unit or (_SEXED_RE.match(tail.group(1)) and first_noun
                                                           and first_noun.group(0).lower() != tail.group(1).lower())):
        return None
    if _LIST_CONSENT_RE.search(flat[fm.end(fg):sentence_end]):
        return None
    first = items[order[0]][1]
    if _other_dataset(_story(raw, sm.start(), first), flat[first:max(fm.start(), first)], flat[fm.start():hi], flat[fm.end(fg):sentence_end], before + raw[:sm.start()]):
        return None
    if (re.search(r"\binclud(?:ed|ing)\s", flat[fm.start():fm.start(fg)], re.I)
            and _LIST_SUBSET_RE.match(flat[fm.end(fg):sentence_end])):
        return None
    expected = start - sum(values)
    for k in order:
        m = _LIST_ITEM_UNIT_RE.match(flat, items[k][1])
        if m and _unit(m.group(0)) != unit:
            return None
    if expected <= 0 or final >= start:
        return None
    if final != expected:
        if parts and final == start - everything:
            return None
        # "300 were excluded because ..., 200 for age and 90 for stroke": the later counts can be parts of the first.
        if len(values) > 1 and start - values[0] == final and sum(values[1:]) < values[0]:
            return None
        # Counts without a verb of their own ("and 200 had diabetes") may describe people who stayed.
        firm = sum(items[k][0] for k in order if items[k][2] or not _LIST_WEAK_RE.match(flat, items[k][1]))
        if start - firm == final:
            return None
        # The remainder may itself be split ("300 in arm A and 280 in arm B"), and exclusions may belong to
        # parallel analyses, each in a sentence of its own and taken from the start: then some of them alone give
        # the final count. Within one sentence that is the error itself, a group left out of the subtraction.
        if _remainder_is_split(raw[fm.end(fg):fm.end(fg) + _LIST_REACH], expected, final):
            return None
        sums = {0}
        for v in values[:12]:
            sums |= {x + v for x in sums}
        if start - final in sums and re.search(r"[.;]\s", flat[order[0]:order[-1]]):
            return None
    return {"start": start, "excluded": values, "final": final, "expected": expected}


def check_cascade_text(text: str) -> list[dict]:
    claims = []
    flows = _list_cascades(text)
    # (a) complete-case: total - missing == complete
    paras = [(i, p) for i, p in enumerate(re.split(r"\n[ \t]*\n", text)) if not p.lstrip().startswith("|")]
    for i, para, m in ((i, p, m) for i, p in paras for m in COMPLETE_CASE_RE.finditer(p)):
        total, missing, complete = (_num(m.group(1)), _num(m.group(2)), _num(m.group(3)))
        if None in (total, missing, complete):
            continue
        # The same words were read as a flow already. The same two counts elsewhere are another statement.
        a, b = _place(para, m.start()), _place(para, m.end())
        if any(c["para"] == i and (c["start"], c["final"]) == (total, complete) and c["span"][0] < b and a < c["span"][1] for c in flows):
            continue
        if missing >= total:
            continue  # three numbers of different things: nobody can miss more than the total
        between = para[m.end(1):m.start(2)] + para[m.end(2):m.start(3)]
        if re.search(r"\d", _NOT_A_COUNT_RE.sub("", re.sub(r"\([^()]*\)", "", between))):
            continue  # another count stands in between, so the three need not form one equation
        if re.search(r"\bothers?\b|\bthose\b", between, re.I) or _LIST_UNCOUNTED_RE.search(between):
            continue  # "100 had missing glucose, others lacked insulin": a step without a count
        after = re.split(r"[.;]\s", para[m.end(3):])[0]
        # "300 for age and ten for stroke": a step without digits. "leaving 1,800 eyes", "640 matched patients":
        # the last number counts something else.
        if _COMPLETE_WORDS_RE.search(between) or _COMPLETE_OTHER_RE.match(after):
            continue
        if _COMPLETE_UNIT_RE.match(after) and _unit(para[m.end(1):m.start(2)]) == "people":
            continue
        if _other_dataset(_story(para, m.start(), m.end(2)), para[m.end(2):m.start(3)], "", after, "\n\n".join(p for j, p in paras if j < i) + "\n\n" + para[:m.start()]):
            continue
        steps = [c for c in re.split(r"[.;]\s", para[m.end(2):m.start(3)] + after)[1:] if _LIST_VERB_RE.search(c)]
        if steps or _LIST_CONSENT_RE.search(after) or _LIST_SIDE_RE.search(para[m.end(2):m.start(3)] + after):
            continue
        if _LIST_PART_RE.search(after) or (_LIST_SUBSET_RE.match(after)
                                           and re.search(r"\binclud(?:ed|ing)\s", para[m.end(2):m.start(3)], re.I)):
            continue  # the last number is one part or a subset of what remains
        if abs((total - missing) - complete) >= 1:  # off by >= 1 (not rounding)
            if _remainder_is_split(para[m.end(3):], int(total - missing), int(complete)):
                continue  # the remainder is split: "leaving 450 with diabetes and 450 without"
            claims.append({
                "verdict": "CASCADE_SUM",
                "severity": "Major",
                "detail": (f"complete-case arithmetic: {int(total):,} - {int(missing):,} = "
                           f"{int(total - missing):,}, but text states {int(complete):,}"),
                "where": m.group(0).strip()[:160],
            })
    # (b) exclusion flow: start - sum(excluded) == final
    for c in flows:
        if c["expected"] != c["final"]:
            claims.append({
                "verdict": "CASCADE_SUM",
                "severity": "Major",
                "detail": (f"exclusion cascade: {c['start']:,} - "
                           f"({' + '.join(f'{e:,}' for e in c['excluded'])}) = "
                           f"{c['expected']:,}, but final stated {c['final']:,}"),
                "where": c["where"],
            })
    return claims


# --- Check 3: PARTITION_OVERLAP --------------------------------------------

def _parse_md_tables(text: str) -> list[list[list[str]]]:
    """Return GFM tables as lists of cell-rows (header + body, separator dropped)."""
    tables, cur = [], []
    for line in text.splitlines():
        if line.lstrip().startswith("|") and line.count("|") >= 2:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) or c == "" for c in cells) and cur:
                continue  # separator row
            cur.append(cells)
        else:
            if len(cur) >= 2:
                tables.append(cur)
            cur = []
    if len(cur) >= 2:
        tables.append(cur)
    return tables


# What a table counts. "Total lesions" covers every row, also the one that is only called "Indeterminate".
COUNTED_THINGS = {"total", "overall", "patient", "participant", "subject", "lesion", "nodule", "case", "women", "men",
                  "person", "people", "individual", "image", "scan", "exam", "examination", "event", "study", "studie",
                  "sample", "group", "cohort", "number", "stage", "with", "tumor", "tumour", "eye", "breast", "node", "risk"}


def _subtotal_rows(rows, label_of, value_of, total_row, tot) -> list:
    """The rows that a qualified total adds up: "All validation cohorts" leaves out the training row.

    Only when the total's label shares a word with each of those rows and with none of the others,
    and they add up to it. Otherwise all rows, so a missing or extra stratum is still reported.
    """
    words = {w.rstrip("s") for w in re.findall(r"[a-z]{4,}", label_of(total_row).lower())} - COUNTED_THINGS
    named = [r for r in rows if words & {w.rstrip("s") for w in re.findall(r"[a-z]{4,}", label_of(r).lower())}]
    vals = [value_of(r) for r in named]
    if 2 <= len(named) < len(rows) and tot is not None and None not in vals:
        # "All validation cohorts 170" over 100 and 60 is a wrong subtotal of those two rows. "Total cholesterol
        # 185" over HDL and LDL is a mean, so only "All ..." is read this way.
        everyone = sum(v for v in map(value_of, rows) if v is not None)
        wrong_subtotal = (re.match(r"\W*all\s", label_of(total_row), re.I)
                          and not _is_near_total(everyone, tot) and _is_near_total(sum(vals), tot))
        if abs(sum(vals) - tot) < 1 or wrong_subtotal:
            return named
    return rows


def _alternatives(vals: list[float], tot: float) -> bool:
    """Four or more rows that together count everyone twice or more: overlapping selections, such as
    eligibility under each of several criteria, or several characteristics. Not one partition."""
    return len(vals) >= 4 and sum(vals) >= 2 * tot > 0 and max(vals) <= tot


def _is_near_total(parts: float, tot: float) -> bool:
    """Rows that miss or double-count someone still add up to about the total. A sum far from it mostly means that
    the rows are several characteristics, or that the "total" is a score or a mean. A zero left out of either
    number ("Total 98" under rows that add up to 980) is still an error."""
    return 0.5 * tot <= parts <= 1.5 * tot or tot > 0 and (parts == 10 * tot or tot == 10 * parts)


def _is_split(vals: list, tot: float) -> bool:
    """Two or three rows are a split whatever they add up to ("Male 5000, Female 480, Total 980"). A longer
    table is often a list of characteristics, so there the sum must be near the total."""
    return len(vals) <= 3 or _is_near_total(sum(vals), tot)


def _partition_from_rows(label_of, n_of, ev_of, rows, source: str) -> list[dict]:
    claims = []
    given = source == "--data partition"  # a --data file is given as a partition, so there any difference counts
    labelled = [label_of(r).strip() for r in rows if _is_total_label(label_of(r))]

    def is_total(r) -> bool:
        # Beside a "Total" row, "ALL" is a disease (acute lymphoblastic leukemia).
        # and "Total volume < 2 mL" is a stratum.
        return (_is_total_label(label_of(r)) and not (label_of(r).strip() == "ALL" and set(labelled) != {"ALL"})
                and not re.match(r"\W*total\s+[a-z][^(]*[<>\u2264\u2265]", label_of(r), re.I))

    totals = [i for i, r in enumerate(rows) if is_total(r) and n_of(r) is not None]
    if len(totals) > 1:
        # One Total row for each block ("Set A: male, female, total; Set B: male, female, total").
        first = next(i for i, r in enumerate(rows) if n_of(r) is not None)
        cuts = totals + [len(rows)] if totals[0] == first else [0] + [i + 1 for i in totals]
        count = lambda rs: sum(n for r in rs if not is_total(r) and (n := n_of(r)) is not None)
        agree = lambda x, y: abs(x - y) < 1
        subtotals = 0.0

        def check_events(total_row, *addends) -> None:
            # Participants add up; the events must too, in one of the ways the rows can be read.
            tot_ev = ev_of(total_row)
            sums = [sum(evs) for rs in addends if len(evs := [ev_of(r) for r in rs]) >= 2 and None not in evs]
            if tot_ev is not None and sums and not any(agree(x, tot_ev) for x in sums):
                claims.append({
                    "verdict": "PARTITION_OVERLAP",
                    "severity": "Major",
                    "detail": f"stratum events sum to {int(sums[0]):,} but total events stated {int(tot_ev):,}",
                    "where": source,
                })

        counted = lambda rs: [r for r in rs if n_of(r) is not None]
        strata = lambda rs: [r for r in counted(rs) if not is_total(r)]
        part_rows = []  # the subtotal rows that `subtotals` adds up
        for a, b in zip(cuts, cuts[1:]):
            block = rows[a:b]
            stated = next((n_of(r) for r in block if is_total(r) and n_of(r) is not None), None)
            own = [r for r in block if not is_total(r) and n_of(r) is not None]
            if stated is None:
                continue
            if a == cuts[0] and totals[0] == first:
                # A grand total printed first, before the blocks.
                others = sum(n_of(rows[i]) for i in totals[1:])
                if own or agree(others, stated) or agree(count(rows), stated) or len(totals) < 3:
                    claims += _partition_from_rows(label_of, n_of, ev_of, block, source)
                    if not own and agree(count(rows), stated):
                        check_events(block[0], strata(rows), [rows[i] for i in totals[1:]])
                    elif not own and agree(others, stated):
                        check_events(block[0], [rows[i] for i in totals[1:]])
                    continue
                parts = others
            elif subtotals and (agree(subtotals + count(own), stated) or agree(count(rows[:b]), stated)):
                readings = ([strata(rows[:b])] if agree(count(rows[:b]), stated) else []) + (
                    [part_rows + own] if agree(subtotals + count(own), stated) else [])
                check_events(next(r for r in block if is_total(r) and n_of(r) is not None), *readings)
                continue  # "Early stage 70, III 20, IV 10, Total 100": the total of all rows above it
            elif len(own) >= 2 or not subtotals or stated <= subtotals:
                claims += _partition_from_rows(label_of, n_of, ev_of, block, source)
                subtotals += stated
                part_rows += [r for r in block if is_total(r) and n_of(r) is not None][:1]
                continue
            else:
                parts = subtotals + count(own)
            if not given and not _is_near_total(parts, stated):
                continue
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"the subtotals and other rows sum to {int(parts):,} but the stated total is "
                           f"{int(stated):,} (difference {int(parts - stated):+,}) — "
                           f"non-disjoint strata or a missing/extra row"),
                "where": source,
            })
        # Rows after the last total ("Total 100, Unstaged 15") belong to it, unless they split a total once more.
        after, last = strata(rows[cuts[-1]:]), n_of(rows[totals[-1]])
        same = [rows[i] for i in reversed(totals) if agree(count(after), n_of(rows[i]))]
        if after and same:
            check_events(same[0], after)
        elif after and not claims and (given or count(after) <= 1.5 * last):
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"rows after the last total add {int(count(after)):,} to its {int(last):,} — "
                           f"non-disjoint strata or a missing/extra row"),
                "where": source,
            })
        return claims
    body, total_row = [], None
    for r in rows:
        if is_total(r):
            total_row = r
        else:
            body.append(r)
    ns = [n_of(r) for r in body]
    ns = [x for x in ns if x is not None]
    if len(ns) < 2:
        return claims
    # all-equal-to-total mis-entry
    if total_row is not None:
        tot_n = n_of(total_row)
        if tot_n is not None and all(abs(x - tot_n) < 1 for x in ns):
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"every stratum n equals the grand total ({int(tot_n):,}) — "
                           f"stratum-total mis-entry, not a partition"),
                "where": source,
            })
            return claims
        ns = [x for x in map(n_of, _subtotal_rows(body, label_of, n_of, total_row, tot_n)) if x is not None]
        if (tot_n is not None and abs(sum(ns) - tot_n) >= 1 and not _alternatives(ns, tot_n)
                and (given or _is_split(ns, tot_n))):
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"stratum N sum to {int(sum(ns)):,} but the stated total is "
                           f"{int(tot_n):,} (difference {int(sum(ns) - tot_n):+,}) — "
                           f"non-disjoint strata or a missing/extra row"),
                "where": source,
            })
        # events partition
        tot_ev = ev_of(total_row)
        evs = [ev_of(r) for r in _subtotal_rows(body, label_of, ev_of, total_row, tot_ev)]
        evs = [x for x in evs if x is not None]
        is_partition = tot_n is not None and abs(sum(ns) - tot_n) < 1
        if (len(evs) >= 2 and tot_ev is not None and abs(sum(evs) - tot_ev) >= 1
                and (is_partition or not _alternatives(evs, tot_ev))
                and (given or is_partition or _is_split(evs, tot_ev))):
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"stratum events sum to {int(sum(evs)):,} but total events "
                           f"stated {int(tot_ev):,}"),
                "where": source,
            })
    return claims


def check_partition_md(text: str) -> list[dict]:
    claims = []
    for tbl in _parse_md_tables(text):
        header = tbl[0]
        ni = _pick(header, ("n", "count", "number", "no", "denominator", "subjects", "patients"))
        ei = _pick(header, ("events", "event", "cases", "outcomes", "incident"))
        if ni is None:
            continue
        li = 0  # first column is the stratum label by convention
        if ni == li:
            li = 1 if len(header) > 1 else 0

        def label_of(r, li=li):
            return r[li] if li < len(r) else ""

        def n_of(r, ni=ni):
            return _num(r[ni]) if ni < len(r) else None

        def ev_of(r, ei=ei):
            return _num(r[ei]) if (ei is not None and ei < len(r)) else None

        claims += _partition_from_rows(label_of, n_of, ev_of, tbl[1:],
                                       source=f"table[{' | '.join(header)[:60]}]")
    return claims


def check_partition_csv(rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    header = list(rows[0].keys())
    li = _pick(header, ("stratum", "tier", "group", "category", "level", "label"))
    ni = _pick(header, ("n", "count", "number", "denominator", "subjects", "patients"))
    ei = _pick(header, ("events", "event", "cases", "outcomes"))
    if li is None or ni is None:
        return []
    cols = list(header)

    def label_of(r):
        return r[cols[li]]

    def n_of(r):
        return _num(r[cols[ni]])

    def ev_of(r):
        return _num(r[cols[ei]]) if ei is not None else None

    return _partition_from_rows(label_of, n_of, ev_of, rows, source="--data partition")


# Prose partition: an in-text enumeration presented as an exhaustive split of a
# stated total. A sentence that decomposes N into >=3 "count (pct%)" categories
# with partition-cue language, but whose counts do not sum to N (or whose
# percentages do not sum to ~100), has mixed a non-exclusive component in among
# mutually exclusive categories -- a "these don't add to N" reviewer flag. The
# partition-cue gate is what keeps this off legitimate overlapping-attribute prose
# ("210 (72.7%) had hypertension, 140 (48.4%) had diabetes, ..."): comorbidity
# prevalence is not a partition, and its counts legitimately sum above N.
_PART_CUE_RE = re.compile(
    r"\b(?:decomposed|broke\s+down|broken\s+down|breakdown|comprised|"
    r"consist(?:ed|ing)\s+of|partitioned|categori[sz]ed|classified|of\s+which|"
    r"identified\s+(?:by|as|through)|attributable\s+to|ascertained\s+(?:by|through|via)|"
    r"accounted\s+for|respectively)\b", re.I)
_PART_TOTAL_RE = re.compile(
    r"\b(?:among|of|the|these|totall?ing)\s+(?:the\s+)?([0-9][0-9,]{2,})\s+"
    r"(?:incident\s+|total\s+|remaining\s+|eligible\s+|included\s+)?"
    r"(?:cases|patients|subjects|participants|individuals|events|records|women|men|"
    r"children|deaths|lesions|nodules|tumou?rs|samples|episodes|visits)\b", re.I)
_PART_CAT_RE = re.compile(r"\b([0-9][0-9,]{0,})\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*%\s*\)")
# "235 (25%) of 923 participants, 104 (11%) of 922 participants": each count carries its own
# denominator. Such counts are separate prevalences, not one total split into parts.
# "200 (25%) in 2019" and "in 12 centers" are not denominators, so "in" needs a counted noun.
_PART_OWN_DENOM_RE = re.compile(
    r"\(\s*[0-9.]+\s*%\s*\)\s+(?:(?:of|among)\s+(?:the\s+)?|in\s+(?:the\s+)?(?=[0-9][0-9,]*\s+"
    r"(?:patients|participants|subjects|individuals|people|persons|adults|children|women|men|cases|lesions|"
    r"samples)\b))([0-9][0-9,]*)", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")
# Bound the scan to a paragraph so an enumeration cannot accrue counts across a
# blank line or a markdown header (a partition claim lives in one sentence).
_BLOCK_SPLIT_RE = re.compile(r"\n\s*\n|\n#{1,6}\s")


def _iter_partition_sentences(text: str):
    for block in _BLOCK_SPLIT_RE.split(text):
        for sent in _SENT_SPLIT_RE.split(block):
            yield sent


def check_partition_text(text: str) -> list[dict]:
    claims = []
    for sent in _iter_partition_sentences(text):
        tm = _PART_TOTAL_RE.search(sent)
        if not tm:
            continue
        cats = _PART_CAT_RE.findall(sent)
        if len(cats) < 3:
            continue
        if not _PART_CUE_RE.search(sent):
            continue  # cue gate: only an exhaustive-split claim, never overlapping attributes
        total = _num(tm.group(1))
        own = [_num(d) for d in _PART_OWN_DENOM_RE.findall(sent)]
        if len(own) > 1 and any(d != total for d in own):
            continue
        counts = [_num(c) for c, _ in cats]
        if total is None or any(c is None for c in counts):
            continue
        sum_c = sum(counts)
        sum_p = sum(float(p) for _, p in cats)
        if not _is_near_total(sum_c, total) and not 99.0 <= sum_p <= 101.0:
            continue  # counts before and after a test, or one count from each of several groups
        if abs(sum_c - total) >= 1:
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"enumerated counts sum to {int(sum_c):,} but the stated total is "
                           f"{int(total):,} (difference {int(sum_c - total):+,}); a non-exclusive "
                           f"component may be mixed among the mutually exclusive categories"),
                "where": sent.strip()[:160],
            })
        elif not (99.0 <= sum_p <= 101.0):
            claims.append({
                "verdict": "PARTITION_OVERLAP",
                "severity": "Major",
                "detail": (f"category percentages sum to {sum_p:.1f}% (expected ~100%) for an "
                           f"exhaustive split of {int(total):,}; a non-exclusive component may be "
                           f"mixed among the mutually exclusive categories"),
                "where": sent.strip()[:160],
            })
    return claims


# --- Check: FOLLOWUP_VS_CRITERION ------------------------------------------
# A reported "median follow-up was 102 days" against a reference standard that
# requires "size stability for >=24 months" reads, to a reviewer, as if the
# benign classification had 102 days to work with. Usually the 102 days is the
# index-visit interval and the total observation window (median 442 days) is
# simply never stated. Pure arithmetic: if the shortest reported follow-up is
# below the longest duration threshold the outcome/reference standard requires,
# and no total-observation window is labelled, ask which quantity is reported.
_DUR_UNIT_DAYS = {"day": 1.0, "week": 7.0, "month": 30.44, "year": 365.25}
_FOLLOWUP_RE = re.compile(
    r"(?:median|mean)\s+follow[-\s]?up[^.]{0,40}?(\d[\d,]*(?:\.\d+)?)\s*(day|week|month|year)s?", re.I)
_CRITERION_CUE = re.compile(
    r"stabilit|stable|reference standard|benign if|confirmed by|criterion|classified as|"
    r"resolution over|no growth for|unchanged for|followed for", re.I)
_CRITERION_DUR_RE = re.compile(
    r"(?:>=|≥|at least|minimum of|for|over)\s*(\d+)\s*(day|week|month|year)s?", re.I)
_TOTAL_WINDOW_RE = re.compile(
    r"total observation|observation period|overall follow[-\s]?up|maximum follow[-\s]?up|"
    r"observed for a (?:median|maximum) of|total follow[-\s]?up", re.I)


def check_followup_criterion(text: str) -> list[dict]:
    fu = [(_num(v) or 0) * _DUR_UNIT_DAYS[u.lower()]
          for v, u in _FOLLOWUP_RE.findall(text)]
    fu = [d for d in fu if d > 0]
    if not fu:
        return []
    # criterion thresholds: a duration inside a reference-standard/outcome cue window
    crit = []
    for m in _CRITERION_DUR_RE.finditer(text):
        win = text[max(0, m.start() - 120):m.end() + 40]
        if _CRITERION_CUE.search(win):
            crit.append(int(m.group(1)) * _DUR_UNIT_DAYS[m.group(2).lower()])
    if not crit:
        return []
    min_fu, max_crit = min(fu), max(crit)
    if min_fu >= max_crit:
        return []
    if _TOTAL_WINDOW_RE.search(text):
        return []  # a distinctly-labelled total-observation window is already reported
    return [{
        "verdict": "FOLLOWUP_VS_CRITERION",
        "severity": "Minor",
        "detail": (f"the shortest reported follow-up ({min_fu / 30.44:.1f} months / {min_fu:.0f} days) "
                   f"is below a {max_crit / 30.44:.0f}-month duration criterion in the outcome/reference "
                   f"standard, and no total-observation window is reported — state whether the reported "
                   f"follow-up is the index-visit interval or the total observation, and give the latter"),
        "where": (_FOLLOWUP_RE.search(text).group(0)[:120] if _FOLLOWUP_RE.search(text) else "follow-up"),
    }]


# --- Check 4: ANALYSIS_UNIT_UNDISCLOSED ------------------------------------
# Health-screening / EMR / registry cohorts routinely have repeat attendees, so a
# record count is not a subject count. When the data carry a subject ID and
# records > subjects, non-independent observations give anti-conservative CIs. The
# finding is the *undisclosed* gap: fire only when the manuscript neither states
# the analysis unit nor reports a one-record-per-subject sensitivity.

# Safelist of normalized ID column names for auto-detection (tight, to avoid
# mistaking a low-cardinality flag like "valid" for an identifier). Explicit
# --id-col bypasses both the safelist and the cardinality guard.
ID_NAME_SAFELIST = {
    "id", "mockid", "mock id", "subjectid", "subject id", "patientid", "patient id",
    "personid", "person id", "recordid", "record id", "studyid", "study id",
    "pid", "eid", "uid", "mrn",
}

UNIT_STATED_RE = re.compile(
    r"one record per subject|per[-\s]subject|per subject|analysis unit|analytic unit|"
    r"screening encounter|one observation per (?:subject|participant|person)|"
    r"one row per (?:subject|participant|person)|first (?:qualifying )?(?:visit|encounter)",
    re.IGNORECASE)
SENSITIVITY_STATED_RE = re.compile(
    r"first[-\s](?:visit|encounter)|one[-\s]record[-\s]per[-\s]subject|de[-\s]?duplicat|"
    r"unique (?:subject|participant|individual)s?|repeat (?:attendee|visit|screen)|"
    r"sensitivity analysis[^.]{0,80}(?:subject|visit|first|repeat)",
    re.IGNORECASE)


def _detect_id_col(header: list[str], rows: list[dict], explicit: str | None) -> str | None:
    if explicit:
        for h in header:
            if _norm(h) == _norm(explicit) or h == explicit:
                return h
        sys.stderr.write(f"WARN: --id-col '{explicit}' not found in {header}\n")
        return None
    n = len(rows)
    for h in header:
        if _norm(h) in ID_NAME_SAFELIST:
            distinct = len({(r.get(h) or "").strip() for r in rows})
            if n and distinct >= 0.5 * n:   # subject-level, not a low-cardinality flag
                return h
    return None


def check_analysis_unit(rows: list[dict], text: str, id_col: str | None) -> list[dict]:
    if not rows:
        return []
    header = list(rows[0].keys())
    col = _detect_id_col(header, rows, id_col)
    if not col:
        return []
    ids = [(r.get(col) or "").strip() for r in rows]
    ids = [i for i in ids if i]
    nrow = len(ids)
    counts: dict[str, int] = {}
    for i in ids:
        counts[i] = counts.get(i, 0) + 1
    subjects = len(counts)
    if nrow <= subjects:
        return []                                   # already one record per subject
    if UNIT_STATED_RE.search(text) or SENSITIVITY_STATED_RE.search(text):
        return []                                   # disclosed -> not a finding
    repeats = sum(1 for c in counts.values() if c > 1)
    max_visits = max(counts.values())
    return [{
        "verdict": "ANALYSIS_UNIT_UNDISCLOSED",
        "severity": "Major",
        "detail": (f"records={nrow:,}, unique_subjects={subjects:,}, "
                   f"repeat_subjects={repeats:,}, max_visits={max_visits} "
                   f"(id column '{col}'); the manuscript states neither the analysis "
                   f"unit nor a one-record-per-subject sensitivity, so non-independent "
                   f"observations give anti-conservative CIs"),
        "where": f"--data id column '{col}'",
    }]


# --- driver ----------------------------------------------------------------

def load_csv(path: str) -> list[dict]:
    p = Path(path)
    if not p.is_file():
        sys.stderr.write(f"ERROR: --data not found: {path}\n")
        sys.exit(2)
    with p.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f)]


# Effect estimate with a bracketed CI: "3.40 (2.95-3.92)" / "3.40 [2.95 to 3.92]".
_EFFECT_CI_RE = re.compile(
    r"(?P<pt>\d+(?:\.\d+)?)\s*[\(\[]\s*"
    r"(?P<lo>\d+(?:\.\d+)?)\s*(?:[-–—]|to|,)\s*(?P<hi>\d+(?:\.\d+)?)\s*[\)\]]"
)


def check_duplicate_subgroup_ci(text: str) -> list[dict]:
    """Within one GFM table, two rows that share the SAME effect estimate AND the same
    identity counts (n / events) but print DIFFERENT confidence intervals are the same
    subgroup rendered twice (relabeled) with independently-resampled uncertainty — a
    reviewer asks why one group has two intervals. High precision by construction: it
    requires the non-effect integer cells (n, events) to be IDENTICAL between the rows,
    so two genuinely distinct subgroups with a coincidentally-equal point estimate do
    not fire; a table with no count columns is left alone."""
    claims: list[dict] = []
    for tbl in _parse_md_tables(text):
        if len(tbl) < 3:            # header + at least two body rows
            continue
        groups: dict = {}
        for row in tbl[1:]:
            eff = eff_idx = None
            for ci, cell in enumerate(row):
                m = _EFFECT_CI_RE.search(cell)
                if m:
                    eff, eff_idx = m, ci
                    break
            if eff is None:
                continue
            # Identity = the count columns (n / events), NOT the label (col 0, which is
            # exactly what differs between the two relabeled rows) and NOT the effect+CI
            # cell. _ints_in already drops decimals, so CI bounds / p-values / percents
            # do not enter the identity.
            ids: list[int] = []
            for ci, cell in enumerate(row):
                if ci not in (0, eff_idx):
                    ids += _ints_in(cell)
            if not ids:             # need n/events to confirm it is the same subgroup
                continue
            key = (eff.group("pt"), tuple(sorted(ids)))
            label = (row[0] if row else "").strip()
            groups.setdefault(key, []).append(((eff.group("lo"), eff.group("hi")), label))
        for (pt, ids), members in groups.items():
            cis = {ci for ci, _ in members}
            if len(members) >= 2 and len(cis) >= 2:
                labels = [lab for _, lab in members if lab]
                intervals = "; ".join(f"{lo}–{hi}" for lo, hi in sorted(cis))
                claims.append({
                    "verdict": "SUBGROUP_DUPLICATE_CI",
                    "severity": "Minor",
                    "detail": (f"rows sharing estimate {pt} and identity counts {list(ids)} print "
                               f"different confidence intervals ({intervals}); the same subgroup appears "
                               f"rendered twice with divergent uncertainty — harmonize to one interval, "
                               f"or footnote why the two differ"
                               + (f" (rows: {', '.join(labels)})" if labels else "")),
                    "where": (" / ".join(labels))[:120] or f"estimate {pt}",
                })
    return claims


_CINDEX_HDR = ("c-index", "c index", "cindex", "c-statistic", "c statistic", "concordance",
               "auc", "auroc", "harrell", "discrimination", "c (95")
_MODEL_HDR = ("model", "covariate", "predictor", "variables", "adjustment")
# tokens that appear in a model label but are NOT covariates
_COVAR_STOP = {"model", "models", "only", "vs", "versus", "plus", "the", "and", "reference",
               "baseline", "base", "full", "final", "adjusted", "unadjusted", "alone",
               "with", "index"}
_CI_VAL_RE = re.compile(r"\b0\.[5-9]\d")


def _covar_set(label: str) -> frozenset:
    """'Biomarker + age + sex' -> {'biomarker','age','sex'} (additive split on '+', notes and
    non-covariate words dropped)."""
    label = re.sub(r"\(.*?\)", " ", label)
    out = set()
    for tok in re.split(r"\s*\+\s*", label):
        t = re.sub(r"[^a-z0-9]", "", tok.lower())
        if t and len(t) >= 2 and t not in _COVAR_STOP:
            out.add(t)
    return frozenset(out)


def check_nested_model_baseline(text: str) -> list[dict]:
    """A table of nested prediction models reports a discrimination statistic (C-index /
    AUC) for two or more models that all embed a common covariate set (e.g. every model
    is 'X + age + sex'), but there is no BASE-model row (the common covariates alone) and
    no incremental deltaC — so the shared covariates could account for the discrimination,
    and 'model A comparable to model B' is uninterpretable. Deterministic and header-gated:
    only tables with a discrimination column and additive ('X + Y') model labels are
    considered, so an ordinary results table does not fire."""
    claims: list[dict] = []
    for tbl in _parse_md_tables(text):
        if len(tbl) < 3:
            continue
        header = tbl[0]
        ci_idx = _pick(header, _CINDEX_HDR)
        if ci_idx is None:
            continue
        model_idx = _pick(header, _MODEL_HDR)
        if model_idx is None:
            model_idx = 0
        additive: list[tuple[str, frozenset]] = []
        ci_row_sets: set = set()
        for row in tbl[1:]:
            if ci_idx >= len(row) or not _CI_VAL_RE.search(row[ci_idx]):
                continue
            label = row[model_idx] if model_idx < len(row) else (row[0] if row else "")
            cset = _covar_set(label)
            ci_row_sets.add(cset)
            if "+" in label:
                additive.append((label, cset))
        if len(additive) < 2:
            continue
        common = frozenset.intersection(*(s for _, s in additive))
        if not common or common in ci_row_sets:
            continue
        if re.search(r"(?:Δ|delta[-\s]?)\s?(?:c\b|auc)|incremental (?:c[-\s]?index|auc|discrimination)",
                     text, re.IGNORECASE):
            continue
        claims.append({
            "verdict": "NESTED_MODEL_NO_BASELINE",
            "severity": "Minor",
            "detail": (f"{len(additive)} nested models report a discrimination statistic and all embed "
                       f"the covariates {sorted(common)}, but no base-model row (those covariates alone) "
                       f"and no incremental ΔC is reported; the shared covariates could account for the "
                       f"discrimination — add the base-model C-index and the ΔC so the incremental value "
                       f"is interpretable"),
            "where": ("; ".join(lab for lab, _ in additive[:3]))[:120],
        })
    return claims


def analyze(manuscript: str, data: str | None, id_col: str | None = None) -> dict:
    p = Path(manuscript)
    if not p.is_file():
        sys.stderr.write(f"ERROR: manuscript not found: {manuscript}\n")
        sys.exit(2)
    text = p.read_text(encoding="utf-8")

    claims = []
    claims += check_rate_text(text)
    claims += check_cascade_text(text)
    claims += check_partition_md(text)
    claims += check_partition_text(text)
    claims += check_followup_criterion(text)
    claims += check_duplicate_subgroup_ci(text)
    claims += check_nested_model_baseline(text)

    if data:
        rows = load_csv(data)
        claims += check_rate_csv(rows)
        claims += check_partition_csv(rows)
        claims += check_analysis_unit(rows, text, id_col)

    n_major = sum(1 for c in claims if c["severity"] == "Major")
    return {
        "manuscript": str(p),
        "data": data,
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
        lines.append("| (none) | — | no cohort-arithmetic discrepancy detected |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Cohort arithmetic gate (Phase 2.5 / 2.5b).")
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--data", help="optional CSV for exact recompute (rate / partition / analysis-unit)")
    ap.add_argument("--id-col", help="subject-ID column in --data for the records-vs-subjects "
                                     "analysis-unit check (auto-detected from common ID names if omitted)")
    ap.add_argument("--out", help="write JSON artifact to this path")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any Major claim exists")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout table")
    args = ap.parse_args()

    result = analyze(args.manuscript, args.data, args.id_col)

    if not args.quiet:
        print("=" * 41)
        print(" Cohort Arithmetic (Phase 2.5 / 2.5b)")
        print("=" * 41)
        print(render(result))
        print()
        s = result["summary"]
        if s["n_major"]:
            print(f"MAJOR candidate: {s['n_major']} cohort-arithmetic discrepancy(ies).")
        else:
            print("OK: no cohort-arithmetic discrepancy detected.")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"detector": "check_cohort_arithmetic", **result}, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"\nwrote {args.out}")

    return 1 if (args.strict and result["summary"]["n_major"]) else 0


if __name__ == "__main__":
    sys.exit(main())
