#!/usr/bin/env python3
"""check_dta_denominators.py — cross-check diagnostic-accuracy sensitivity /
specificity denominators against the reference-standard category counts in the
characteristics table.

Sensitivity is a/(a+c) over the disease-positive patients; specificity is d/(b+d)
over the disease-negative patients. Those denominators must equal the reference-
standard positive / negative counts printed in the characteristics table. When
they disagree while the grand total still matches (e.g. table 14/19, Results
15/18, both summing to 33), a totals check passes and the split-level error — which
sits under an Abstract headline — survives multiple review rounds. This detector
recovers both category counts and both denominators and asserts equality per
category, refusing to accept grand-total agreement as passing.

Also `STAGE_ROWSUM`: a staging-confusion breakdown must satisfy
correctly-staged + over-staged + under-staged == n.

Runs on FIRST submissions, not only revisions — the source incident had both
numbers on the page from submission one.

Stdlib-only. Reads the manuscript, never writes it.

Usage:
  python3 check_dta_denominators.py --manuscript paper.md [--strict] [--quiet] [--json]
Exit: 0 clean; with --strict, 1 on any mismatch; 2 on input/usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from itertools import combinations

SEP_RE = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")
NEG_LABEL_RE = re.compile(r"\b(p?N\s*0|node[- ]negative|disease[- ](?:free|negative)|absent|benign|non-?malignant)\b", re.I)
POS_LABEL_RE = re.compile(r"\b(p?N\s*[1-9]|node[- ]positive|disease[- ]positive|present|malignant|metasta\w+)\b", re.I)
# "sensitivity ... 13/18" or "13 of 18"; bounded gap so it does not cross a
# sentence boundary but tolerates a decimal percentage (e.g. "72.2% (13/18)").
SENS_RE = re.compile(r"sensitivit\w*[^\n]{0,40}?\b(\d+)\s*(?:/|of)\s*(\d+)", re.I)
SPEC_RE = re.compile(r"specificit\w*[^\n]{0,40}?\b(\d+)\s*(?:/|of)\s*(\d+)", re.I)
CORRECT_RE = re.compile(r"correctl\w*", re.I)
OVER_RE = re.compile(r"over[- ]?stag\w*", re.I)
UNDER_RE = re.compile(r"under[- ]?stag\w*", re.I)
# Where the text about one staging term ends: the next term, the line, or the sentence.
STAGE_STOP_RE = re.compile(r"correctl|over[- ]?stag|under[- ]?stag|\n|\.(?!\d)", re.I)
# A count, not a percentage ("15%", "66.7%"), a piece of a decimal or a stage label ("pT2").
COUNT_RE = re.compile(r"(?<![\w.])\d+(?!\d|\.\d|\s*%)")
STAGE_N_RE = re.compile(r"\b(in|of|among)\s+(\d+)\s+(?:patients|exams|cases|lesions)\b", re.I)


@dataclass
class Finding:
    kind: str
    severity: str
    detail: str


@dataclass
class Report:
    source: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def n_flag(self) -> int:
        return sum(1 for f in self.findings if f.severity == "MAJOR")

    @property
    def verdict(self) -> str:
        return "DENOMINATOR MISMATCH" if self.n_flag else "OK"


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


# Rows or tables that give what the index test found, not what the reference standard says. In a
# caption or header any imaging or reader word is enough ("MRI nodal status"); in a row label it
# has to say that the test made the call ("node-negative on CT", "MRI-positive").
_MODALITY = (r"(?:CT|MRI?|PET(?:[-/ ]?CT)?|(?-i:US|AI)|ultraso\w+|radiograph\w*|imaging|model|"
             r"algorithm|readers?|radiologists?)")
INDEX_ROW_RE = re.compile(
    rf"\b{_MODALITY}[- ](?:based|positive|negative|predicted|reported)\b|\b(?:on|by|at|per)\s+(?:the\s+)?{_MODALITY}\b"
    r"|\bindex test|\bpredicted\b|\bcN\s*\d", re.I)
INDEX_TABLE_RE = re.compile(rf"\b{_MODALITY}\b|\bindex test|\bpredicted\b|\bfindings\b", re.I)
REFERENCE_RE = re.compile(
    r"reference standard|patholog|histolog|biops|surg|final diagnos|follow[- ]?up|\bp[TN]\s*\d", re.I)
# A characteristics table may name the scanner in its caption and still hold the reference counts.
CHARACTERISTICS_RE = re.compile(r"characteristic|demographic|baseline|\bunder(?:going|went)\b|\b(?:patients|participants) (?:with|who)\b", re.I)


def _label_group(label: str) -> tuple[str, str]:
    """(family, stem) of a category label. Rows count together only within one group, so that
    "Calcification present / absent" is never added to "pN0 / pN1 / pN2". For present/absent the
    stem is what the row is about ("calcification"); the other families name the disease itself."""
    if re.search(r"\bp?N\s*\d|node[- ](?:negative|positive)", label, re.I):
        return "node", ""
    if re.search(r"\bdisease[- ]", label, re.I):
        return "disease", ""
    if re.search(r"\b(?:absent|present)\b", label, re.I):
        stem = re.sub(r"\b(?:absent|present)\b", " ", label, flags=re.I)
        return "presence", " ".join(re.findall(r"\w+", stem.lower()))
    return "malignancy", ""


def _category_rows(text: str) -> list[tuple[bool, bool, int, str, int, int]]:
    """(index-test row?, names the reference standard?, table line, label, 0 negative / 1 positive, count) for each table row."""
    out = []
    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        if "|" in lines[i] and i + 1 < n and SEP_RE.match(lines[i + 1]) and "-" in lines[i + 1]:
            caption = next((ln for ln in reversed(lines[max(0, i - 3): i]) if ln.strip()), "")
            head = caption + " " + lines[i]
            ref_table = bool(REFERENCE_RE.search(head))
            index_table = bool(INDEX_TABLE_RE.search(head)) and not (
                ref_table or CHARACTERISTICS_RE.search(head))
            j = i + 2
            while j < n and "|" in lines[j] and lines[j].strip():
                cells = _split_row(lines[j])
                label = cells[0] if cells else ""
                cm = re.search(r"\b(\d[\d,]*)\b", " ".join(cells[1:]))
                side = 0 if NEG_LABEL_RE.search(label) else 1 if POS_LABEL_RE.search(label) else None
                if cm and side is not None:
                    ref = ref_table or bool(REFERENCE_RE.search(label))
                    index = not ref and (index_table or bool(INDEX_ROW_RE.search(label)))
                    out.append((index, ref, i, label, side, int(cm.group(1).replace(",", ""))))
                j += 1
            i = j
        else:
            i += 1
    return out


def _reference_counts(text: str) -> list[tuple[int, int]]:
    """Candidate (negative, positive) reference-standard counts, the best one first.

    Rows that report the index test (by their label, the column header or the caption) are left
    out when other rows exist: a CT-based node count must not vouch for a wrong denominator.
    Each table is read on its own, and within it each label group. A group counts as a reference
    standard only when it has both a negative and a positive row; groups that name the disease go
    before generic present/absent rows, which are used only when nothing else is there. The sum
    over every row is the last candidate (a standard split over cohorts or label styles), and the
    only one when no group has both sides. Empty when no row matches."""
    all_rows = _category_rows(text)
    rows = [r[1:] for r in all_rows if not r[0]] or [r[1:] for r in all_rows]
    # "Benign (stable on MRI)" beside "Benign at biopsy" is a composite reference standard, so a
    # table that loses only some rows is also offered with all of them.
    split_tables = {r[1] for r in rows} & {r[2] for r in all_rows if r[0]}
    whole_tables: dict[tuple, list[int]] = {}
    for _, _, table, label, side, cnt in all_rows:
        family = _label_group(label)[0]
        if table in split_tables and family != "presence":
            whole_tables.setdefault((table, family), [0, 0])[side] += cnt
    groups: dict[tuple, list[int]] = {}
    seen_rows: set[tuple] = set()
    named_ref: set[tuple] = set()
    total = [0, 0]
    run = 0
    for ref, table, label, side, cnt in rows:
        total[side] += cnt
        family, stem = _label_group(label)
        # Bare "Present" / "Absent" rows under successive sub-headings repeat; a repeated label
        # opens a new group instead of being added to the last one.
        generic = family == "presence"
        if generic and (table, run, stem, side) in seen_rows:
            run += 1
        seen_rows.add((table, run, stem, side))
        key = (generic, table, family, stem, run if generic else 0)
        groups.setdefault(key, [0, 0])[side] += cnt
        if ref:
            named_ref.add(key)
    if not any(total):
        return []
    two_sided = sorted((key for key, g in groups.items() if all(g)), key=lambda k: k not in named_ref)
    kept: list[tuple] = []
    for key in [k for k in two_sided if not k[0]] or two_sided:
        # The same patients split two ways under the same kind of label ("pN0 14 / pN1 19" and
        # "node-negative 15 / node-positive 18"): only one is the reference standard, so the other
        # must not clear a wrong denominator. The one that says so goes first, else the earlier.
        if not any(k[2] == key[2] and sum(groups[k]) == sum(groups[key]) for k in kept):
            kept.append(key)
    return [tuple(groups[k]) for k in kept] + [tuple(w) for w in whole_tables.values() if all(w)] + [tuple(total)]


def _stage_count(m: re.Match, text: str) -> int | None:
    """The first patient count after a staging term, within that term's own clause."""
    stop = STAGE_STOP_RE.search(text, m.end())
    c = COUNT_RE.search(text[m.end(): stop.start() if stop else len(text)])
    return int(c.group(0)) if c else None


def _stage_rowsum(text: str) -> str | None:
    """Detail of a staging breakdown that does not add up to its total, or None."""
    # The first mention with a count: Methods often define the three terms without numbers.
    found = [next(((m, c) for m in rx.finditer(text) if (c := _stage_count(m, text)) is not None), None)
             for rx in (CORRECT_RE, OVER_RE, UNDER_RE)]
    if not all(found):
        return None
    terms, parts = [m for m, _ in found], [c for _, c in found]
    # "correctly assigned in 22 exams ... of 33 patients": 22 is a part, not the total, and "3 of 6
    # patients with T2 disease" is smaller than a part, so it is a subgroup. The sum may agree with
    # a total in the breakdown's own paragraphs or with the first total of the whole text.
    lo = text.rfind("\n\n", 0, min(m.start() for m in terms)) + 1
    hi = text.find("\n\n", max(m.end() for m in terms))
    s = sum(parts)
    # A total equal to the largest part is written "of 33 patients"; "in 22 exams" is the part.
    local, whole = ([t for p, t in ((m.group(1).lower(), int(m.group(2))) for m in STAGE_N_RE.finditer(scope))
                     if t > max(parts) or t == s or (t == max(parts) and p != "in")]
                    for scope in (text[lo: hi if hi != -1 else len(text)], text))
    if not whole or s in local or s == whole[0]:
        return None
    tot = max(local) if local else whole[0]
    return f"correctly {parts[0]} + over {parts[1]} + under {parts[2]} = {s} ≠ n={tot}"


def _sensitivity_row_denominators(text: str) -> set[int]:
    """The denominators printed along one "Sensitivity" row of a table: "| Sensitivity | 93/102 | 18/26 | 17/21 |"."""
    rows = [line for line in text.splitlines() if re.match(r"\s*\|\s*\W*sensitivit", line, re.I)]
    return max(({int(d) for d in re.findall(r"\b\d+\s*/\s*(\d+)\b", line)} for line in rows), key=len, default=set())


def audit(text: str, source: str) -> Report:
    rep = Report(source=source)
    refs = _reference_counts(text)
    sens = SENS_RE.search(text)
    spec = SPEC_RE.search(text)

    # Three or more denominators of sensitivity: several tasks or subgroups, each with its own positives.
    # When some of them add up to the reference count they are parts of it, and the overall one is still compared; so is one
    # close to it (cases left out, or read by several readers), or one whose specificity has the reference's negatives.
    denoms = {int(m.group(2)) for m in SENS_RE.finditer(text)} | _sensitivity_row_denominators(text)
    # "Overall sensitivity 27/30" is about everyone, however many subgroups follow.
    overall = sens and re.search(r"\boverall\b[^.;|\n]*$", text[:sens.start()] + sens.group(0).split(sens.group(2))[0], re.I)
    if len(denoms) >= 3 and not overall:
        sums = {sum(c) for k in (2, 3) for c in combinations(sorted(denoms)[:20], k)}
        refs = [r for r in refs if r[1] in sums or (spec and int(spec.group(2)) == r[0])
                or any(0.8 * r[1] <= d <= 1.25 * r[1] for d in denoms)]
    if refs and (sens or spec):
        sens_denom = int(sens.group(2)) if sens else None
        spec_denom = int(spec.group(2)) if spec else None
        # A candidate that agrees with every reported denominator settles it. Otherwise report
        # against the one with the same grand total, else the first.
        def agrees(r):
            return (sens_denom in (None, r[1]) or not r[1]) and (spec_denom in (None, r[0]) or not r[0])
        neg_ct, pos_ct = next(
            (r for r in refs if agrees(r)),
            next((r for r in refs if sum(r) == (sens_denom or 0) + (spec_denom or 0)), refs[0]))
        if sens_denom is not None and pos_ct and sens_denom != pos_ct:
            rep.findings.append(Finding(
                "DTA_DENOMINATOR_MISMATCH", "MAJOR",
                f"sensitivity denominator {sens_denom} (disease-positive) ≠ reference-standard "
                f"positive count {pos_ct} from the characteristics table"))
        if spec_denom is not None and neg_ct and spec_denom != neg_ct:
            rep.findings.append(Finding(
                "DTA_DENOMINATOR_MISMATCH", "MAJOR",
                f"specificity denominator {spec_denom} (disease-negative) ≠ reference-standard "
                f"negative count {neg_ct} from the characteristics table"))
        # note when the grand totals still agree — that is what hides it
        if rep.n_flag and sens_denom and spec_denom and neg_ct + pos_ct == sens_denom + spec_denom:
            rep.findings.append(Finding(
                "GRAND_TOTAL_AGREES", "INFO",
                f"grand totals agree ({neg_ct}+{pos_ct} = {sens_denom}+{spec_denom} = "
                f"{neg_ct + pos_ct}), so a totals-only check passes — the split-level "
                f"mismatch is the defect"))

    rowsum = _stage_rowsum(text)
    if rowsum:
        rep.findings.append(Finding("STAGE_ROWSUM", "MAJOR", rowsum))
    return rep


def format_report(rep: Report, color: bool) -> str:
    tag = {"OK": "\033[92m", "DENOMINATOR MISMATCH": "\033[91m"}.get(rep.verdict, "") if color else ""
    end = "\033[0m" if color else ""
    out = [f"{tag}== {rep.verdict} =={end}  {rep.source}", f"mismatches={rep.n_flag}"]
    if not rep.findings:
        out.append("sens/spec denominators reconcile with the reference-standard category counts.")
        return "\n".join(out)
    for f in sorted(rep.findings, key=lambda x: (x.severity != "MAJOR", x.kind, x.detail)):
        out.append(f"[{f.severity:<5}] {f.kind}  {f.detail}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any mismatch")
    ap.add_argument("--quiet", action="store_true", help="suppress the report; exit code only")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a text report")
    args = ap.parse_args(argv)
    try:
        text = open(args.manuscript, encoding="utf-8").read()
    except OSError as e:
        print(f"error: cannot read manuscript: {e}", file=sys.stderr)
        return 2
    rep = audit(text, args.manuscript)
    if not args.quiet:
        if args.json:
            print(json.dumps({"detector": "check_dta_denominators", "source": rep.source, "verdict": rep.verdict,
                              "findings": [asdict(f) for f in rep.findings]},
                             ensure_ascii=False, indent=2))
        else:
            print(format_report(rep, color=sys.stdout.isatty()))
    return 1 if (args.strict and rep.n_flag) else 0


if __name__ == "__main__":
    raise SystemExit(main())
