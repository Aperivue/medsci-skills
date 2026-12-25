#!/usr/bin/env python3
"""PRISMA Figure 1 Arithmetic & Cross-Reference Audit.

Loaded by `/check-reporting prisma` Step 4d.

Inputs:
  --md         manuscript markdown (body text PRISMA numbers).
  --figure     Figure 1 source: markdown manifest, caption .md, or text export.
  --out        output JSON (default: qc/prisma_figure_audit.json).

Outputs:
  qc/prisma_figure_audit.json + console table.

Exit codes:
  0  audit_safe (all PRESENT)
  1  arithmetic or cross-reference MISMATCH / MISSING
  2  not assessed: a file is missing (no JSON is written), or no PRISMA number
     could be read from the figure source or from the manuscript body. In the
     second case the JSON carries "status": "not_assessed"; it is not evidence
     that the figure was checked.
     An arithmetic mismatch on the side that WAS read is still listed in
     action_items.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KEYWORDS = {
    "identified": r"(\d[\d,]*)\s+(?:records?|reports?)\s+identified",
    "duplicates": r"(\d[\d,]*)\s+(?:records?|reports?|duplicates?)\s+(?:duplicates?\s+)?removed",
    "screened": r"(\d[\d,]*)\s+(?:records?|reports?)\s+screened",
    # Explicit suffix required to avoid collision with excluded_eligibility.
    "excluded_screening": r"(\d[\d,]*)\s+(?:records?|reports?)\s+excluded\s+(?:at|after|during)\s+screening",
    "sought": r"(\d[\d,]*)\s+(?:reports?|records?)\s+sought(?:\s+for\s+retrieval)?",
    "not_retrieved": r"(\d[\d,]*)\s+(?:reports?|records?)\s+(?:not\s+retrieved|unobtainable)",
    # Match both "reports retrieved" and "retrieved 186 reports".
    "retrieved": r"(?:(\d[\d,]*)\s+(?:records?|reports?)\s+retrieved|retrieved\s+(\d[\d,]*)\s+(?:records?|reports?))",
    "assessed": r"(\d[\d,]*)\s+(?:reports?|records?)\s+assessed(?:\s+for\s+eligibility)?",
    # Explicit suffix required to avoid collision with excluded_screening.
    "excluded_eligibility": r"(\d[\d,]*)\s+(?:records?|reports?)\s+excluded\s+with\s+reasons?",
    "included": r"(\d[\d,]*)\s+(?:studies|records?|reports?)\s+included",
}


# "300 records identified from registers": the count of one source, not of all of them.
SOURCE_RE = re.compile(
    r"\s*(?:from|through|via|in|by)\s+(?:\w+\s+){0,2}?"
    r"(database|regist|other|citation|website|organi[sz]ation|hand)", re.I)
SOURCE_BEFORE_RE = re.compile(
    r"(database|regist|other source|citation search|website|organi[sz]ation)\w*\s*[:=]\s*$", re.I)

# "databases and registers" is one combined count; "of which 200" or "(200" is part of the count before it.
_BOTH = r"(?:databases?\s*(?:and|&|/|,)\s*(?:\w+\s+)?regist\w+|regist\w+\s*(?:and|&|/|,)\s*(?:\w+\s+)?databases?)"
COMBINED_RE = re.compile(rf"\s*(?:from|through|via|in|by)\s+(?:\w+\s+){{0,2}}?{_BOTH}", re.I)
COMBINED_BEFORE_RE = re.compile(rf"{_BOTH}\s*[:=]\s*$", re.I)
PART_OF_RE = re.compile(r"\b(?:including|comprising|of (?:which|these|them))\s*,?\s*$|\(\s*$", re.I)


def _identified_total(text: str) -> int | None:
    """Records identified from databases and registers together, when they are listed separately.
    PRISMA 2020 gives one count for each. Records found by other methods (citation searching,
    websites, organisations) have their own column, do not enter "screened" and are left out.
    None when the first match is already the count to use."""
    by_source: dict[str, list[int]] = {"database": [], "regist": [], "": []}
    for m in re.finditer(KEYWORDS["identified"], text, flags=re.IGNORECASE):
        n = int(m.group(1).replace(",", ""))
        before = text[:m.start()]
        if COMBINED_RE.match(text, m.end()) or COMBINED_BEFORE_RE.search(before):
            return n
        if PART_OF_RE.search(before):
            continue
        src = SOURCE_RE.match(text, m.end()) or SOURCE_BEFORE_RE.search(before)
        nums = by_source.get(src.group(1).lower() if src else "")
        if nums is not None and n not in nums:
            nums.append(n)
    databases, registers, plain = by_source["database"], by_source["regist"], by_source[""]
    if len(databases) == 1 and len(registers) == 1:
        # A total stated beside them is the count to use: it may include the other methods.
        stated = [p for p in plain if p > max(databases + registers)]
        return stated[0] if stated else databases[0] + registers[0]
    if len(plain) > 2 and max(plain) == sum(plain) - max(plain):
        return max(plain)           # unnamed parts and their total are all stated
    return None


def extract_numbers(text: str) -> dict[str, int]:
    """Return {key: int} for keywords that match. First match wins per key, except that
    "identified" is the total when databases and registers are counted separately."""
    out: dict[str, int] = {}
    for key, pattern in KEYWORDS.items():
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if m:
            num = next((g for g in m.groups() if g), None)
            if num is None:
                continue
            try:
                out[key] = int(num.replace(",", ""))
            except ValueError:
                continue
    total = _identified_total(text)
    if total is not None:
        out["identified"] = total
    return out


def check_arithmetic(n: dict[str, int]) -> list[dict]:
    eqs = [
        ("screened = identified - duplicates", "screened", "identified", "duplicates"),
        ("sought = screened - excluded_screening", "sought", "screened", "excluded_screening"),
        ("retrieved = sought - not_retrieved", "retrieved", "sought", "not_retrieved"),
        # PRISMA 2020: reports assessed for eligibility = reports sought - reports not
        # retrieved. Links the retrieval box to the eligibility box; without it a
        # broken chain between them (e.g. 50 retrieved, 60 assessed) passed.
        ("assessed = sought - not_retrieved", "assessed", "sought", "not_retrieved"),
        ("included = assessed - excluded_eligibility", "included", "assessed", "excluded_eligibility"),
    ]
    out = []
    for label, lhs_key, a_key, b_key in eqs:
        if all(k in n for k in (lhs_key, a_key, b_key)):
            lhs = n[lhs_key]
            rhs = n[a_key] - n[b_key]
            out.append({
                "eq": label,
                "lhs": lhs,
                "rhs": rhs,
                "status": "PRESENT" if lhs == rhs else "MISMATCH",
            })
        else:
            missing = [k for k in (lhs_key, a_key, b_key) if k not in n]
            out.append({
                "eq": label,
                "lhs": None,
                "rhs": None,
                "status": "MISSING",
                "missing_keys": missing,
            })
    return out


def cross_reference(body: dict[str, int], figure: dict[str, int]) -> list[dict]:
    out = []
    keys = set(body) | set(figure)
    for key in sorted(keys):
        b = body.get(key)
        f = figure.get(key)
        if b is None and f is None:
            continue
        if b is None:
            status = "MISSING"
            note = "body lacks number"
        elif f is None:
            status = "MISSING"
            note = "figure lacks number"
        elif b == f:
            status = "PRESENT"
            note = ""
        else:
            status = "MISMATCH"
            note = f"body={b}, figure={f}"
        out.append({"key": key, "body": b, "figure": f, "status": status, "note": note})
    return out


def render_table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "  (none)"
    widths = {c: max(len(c), max(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    head = "  " + "  ".join(c.ljust(widths[c]) for c in cols)
    sep = "  " + "  ".join("-" * widths[c] for c in cols)
    body = "\n".join(
        "  " + "  ".join(str(r.get(c, "")).ljust(widths[c]) for c in cols) for r in rows
    )
    return "\n".join([head, sep, body])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--md", required=True, help="manuscript markdown path")
    ap.add_argument("--figure", required=True, help="Figure 1 source path (.md, .txt)")
    ap.add_argument("--out", default="qc/prisma_figure_audit.json", help="output JSON path")
    args = ap.parse_args()

    md_path = Path(args.md)
    fig_path = Path(args.figure)
    if not md_path.exists():
        print(f"ERROR: manuscript not found: {md_path}", file=sys.stderr)
        return 2
    if not fig_path.exists():
        print(f"ERROR: figure source not found: {fig_path}", file=sys.stderr)
        return 2

    body_text = md_path.read_text(encoding="utf-8")
    fig_text = fig_path.read_text(encoding="utf-8")

    body_numbers = extract_numbers(body_text)
    figure_numbers = extract_numbers(fig_text)

    # Nothing read from one side means nothing was compared. That is a different outcome from a
    # mismatch: reported as exit 1 it left an "audit_safe: false" file that named no defect and
    # that a later reader could not tell from a real disagreement.
    not_assessed: list[str] = []
    if not figure_numbers:
        not_assessed.append(
            f"[PRISMA-FIGURE] UNPARSEABLE_FIGURE_SOURCE: no PRISMA count was read from {fig_path} — "
            "the figure was NOT checked. Pass a text source that states the box counts "
            "(a manifest, the caption, a text export), or transcribe them from the image."
        )
    if not body_numbers:
        not_assessed.append(
            f"[PRISMA-FIGURE] UNPARSEABLE_BODY: no PRISMA count was read from {md_path} — "
            "the body was NOT compared with the figure."
        )

    arith_body = check_arithmetic(body_numbers)
    arith_figure = check_arithmetic(figure_numbers)
    xref = cross_reference(body_numbers, figure_numbers)

    audit_safe = (
        all(r["status"] == "PRESENT" for r in arith_body)
        and all(r["status"] == "PRESENT" for r in arith_figure)
        and all(r["status"] == "PRESENT" for r in xref)
    )

    action_items: list[str] = list(not_assessed)
    for r in arith_body:
        if r["status"] == "MISMATCH":
            action_items.append(
                f"[PRISMA-FIGURE] body arithmetic '{r['eq']}' fails: {r['lhs']} vs {r['rhs']}"
            )
    for r in arith_figure:
        if r["status"] == "MISMATCH":
            action_items.append(
                f"[PRISMA-FIGURE] figure arithmetic '{r['eq']}' fails: {r['lhs']} vs {r['rhs']}"
            )
    for r in xref:
        if r["status"] == "MISMATCH":
            action_items.append(
                f"[PRISMA-FIGURE] cross-ref '{r['key']}' MISMATCH: body={r['body']}, figure={r['figure']}"
            )

    result = {
        "manuscript": str(md_path),
        "figure_source": str(fig_path),
        "body_numbers": body_numbers,
        "figure_numbers": figure_numbers,
        "arithmetic_body": arith_body,
        "arithmetic_figure": arith_figure,
        "cross_reference": xref,
        "status": "not_assessed" if not_assessed else "assessed",
        "audit_safe": audit_safe and not not_assessed,
        "action_items": action_items,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"detector": "check_prisma_figure", **result}, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"== PRISMA Figure Audit — {md_path.name} vs {fig_path.name} ==\n")
    print("Body arithmetic:")
    print(render_table(arith_body, ["eq", "lhs", "rhs", "status"]))
    print("\nFigure arithmetic:")
    print(render_table(arith_figure, ["eq", "lhs", "rhs", "status"]))
    print("\nCross-reference (body ↔ figure):")
    print(render_table(xref, ["key", "body", "figure", "status", "note"]))
    print(f"\nstatus: {result['status']}")
    print(f"audit_safe: {result['audit_safe']}")
    print(f"output: {out_path}")
    if action_items:
        print("\nAction items:")
        for a in action_items:
            print(f"  - {a}")

    if not_assessed:
        for a in not_assessed:
            print(f"ERROR: {a}", file=sys.stderr)
        return 2
    return 0 if audit_safe else 1


if __name__ == "__main__":
    sys.exit(main())
