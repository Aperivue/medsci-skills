#!/usr/bin/env python3
"""
prisma_cascade_check.py — PRISMA flow cascade arithmetic auto-verify.

PRISMA 2020 flow diagrams chain a cascade of subtractions:

    [identified across databases] → [after dedup]
    → [title/abstract screened]
    → [full-text reviewed]
    → [included in qualitative synthesis]
    → [included in quantitative synthesis]

Each transition has a corresponding "excluded" count. The arithmetic is
trivial in principle but reviewers and editors find off-by-one errors at
high frequency: the prose cascade `151 + 108 + 39 + 1 + 1 + 4 = 304` is
followed by a prose summary "305" four lines later. The desk-reject
follows immediately because the prose is presented as fact.

This script:

1. Reads round-by-round screening TSV artifacts
   (`round1.tsv`, `round2.tsv`, `round3_adjudication.tsv`).
2. Computes the canonical flow chain from raw decisions.
3. Optionally cross-checks against a manuscript markdown body and emits
   a per-stage drift report.

Usage
=====

    python prisma_cascade_check.py \\
        --round1 2_Screening/round1.tsv \\
        --round2 2_Screening/round2.tsv \\
        --round3 2_Screening/round3_adjudication.tsv \\
        --out qc/prisma_cascade.json

    python prisma_cascade_check.py \\
        --round1 ... --round2 ... --round3 ... \\
        --manuscript manuscript.md \\
        --out qc/prisma_cascade.json

Decision column defaults:
    round 1 / round 2: `decision` ∈ {INCLUDE, EXCLUDE, MAYBE}
    round 3: `round3_decision` ∈ {INCLUDE, EXCLUDE}

Output JSON:

    {
      "submission_safe": false,
      "stage_counts": {
        "round1_total": 458,
        "round1_include": 220,
        "round2_include": 87,
        "round3_include": 42,
        "round3_exclude": 45
      },
      "cascade_arithmetic": {
        "round1_to_round2": {"excluded": 238, "other_decisions": 0, "checked": true},
        "round2_to_round3": {"excluded": 133, "other_decisions": 0, "checked": true},
        "round3_unadjudicated": {"count": 0, "checked": true}
      },
      "manuscript_drift": [
        {"stage": "round3_include", "computed": 42, "manuscript": 43,
         "manuscript_line": 67}
      ]
    }

Excluded counts come from each file's own decision rows (the same total as
`round1_total`: rows with a non-empty decision). `round1_include` and
`round2_include` are INCLUDE plus MAYBE; EXCLUDE does not proceed.

- `round1_to_round2.excluded` = round 1's EXCLUDE rows (here 458 - 220 = 238).
- `round2_to_round3.excluded` = round 2's own EXCLUDE rows. Round 2 is not assumed to be only the round-1 keeps.
  When the file lists those keeps (220 rows, 87 INCLUDE or MAYBE), excluded
  is 133. When round 2 re-screens every round-1 record, as `/meta-analysis`
  does (`round2_tag` is EXCLUDE only when both reviewers exclude), the file
  has one row per round-1 record and INCLUDE plus MAYBE can exceed
  `round1_include`. A 458-row re-screen with 250 INCLUDE or MAYBE and 208
  EXCLUDE excludes 208, not `round1_include - round2_include` (that difference is -30).
- `other_decisions` (rounds 1 and 2) = rows whose decision is none of INCLUDE, MAYBE and EXCLUDE
  (for example PENDING). They are not exclusions; settle them before reporting.
- `round3_unadjudicated.count` = `round2_include - (round3_include +
  round3_exclude)`: round-2 keeps with no round-3 INCLUDE or EXCLUDE. The
  example is 87 - (42 + 45) = 0. A positive count is a missing adjudication,
  which `/meta-analysis` treats as a P0, not an exclusion. It compares totals,
  not record IDs, so a round-3 row for a record round 2 did not keep can hide one. The field is
  reported and does not by itself change `submission_safe`.

When --manuscript is supplied but none of the stage phrases is found in it,
the drift check could not run: `manuscript_check` is "unverifiable",
`submission_safe` is false, and an UNVERIFIED line is printed. With --strict
that case exits 1.

Exit codes:
    0 — no drift (and manuscript agrees if supplied)
    1 — drift between computed cascade and manuscript prose, or (with
        --strict) a supplied manuscript in which no stage count was found
    2 — invocation error (including a --manuscript path that is not a file)
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path


def count_decisions(tsv_path: Path, decision_col: str) -> dict[str, int]:
    """Return {decision: count} for the given TSV."""
    delim = "," if tsv_path.suffix.lower() == ".csv" else "\t"
    counts: dict[str, int] = {}
    total = 0
    with tsv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=delim)
        if reader.fieldnames is None or decision_col not in reader.fieldnames:
            print(
                f"ERROR: decision column {decision_col!r} not in {tsv_path}",
                file=sys.stderr,
            )
            sys.exit(2)
        for row in reader:
            decision = (row.get(decision_col) or "").strip().upper()
            if decision:
                counts[decision] = counts.get(decision, 0) + 1
                total += 1
    counts["_total"] = total
    return counts


def search_manuscript_stage(text: str, stage_name: str) -> tuple[int | None, int | None]:
    """Best-effort grep for a stage count and its line number.

    Stage names map to a small dictionary of cascade phrases. Returns
    (value, lineno) or (None, None) when no match found.
    """
    patterns = {
        "round1_include": [
            r"(\d{1,3}(?:,\d{3})*)\s+records?\s+(?:were\s+)?(?:included\s+)?after\s+title.{0,40}abstract",
            r"(\d{1,3}(?:,\d{3})*)\s+records?\s+screened\s+by\s+title",
        ],
        "round2_include": [
            r"(\d{1,3}(?:,\d{3})*)\s+records?\s+(?:moved\s+forward\s+)?to\s+full.?text",
            r"(\d{1,3}(?:,\d{3})*)\s+records?\s+(?:were\s+)?retrieved\s+for\s+full.?text",
        ],
        "round3_include": [
            r"(\d{1,3}(?:,\d{3})*)\s+studies?\s+(?:were\s+)?included\s+in\s+(?:the\s+)?(?:final\s+)?(?:qualitative|quantitative)\s+synthesis",
            r"(\d{1,3}(?:,\d{3})*)\s+studies?\s+(?:were\s+)?included\s+in\s+(?:the\s+)?(?:meta-analysis|review)",
            r"(?:included|comprised|finally\s+included)\s+(\d{1,3}(?:,\d{3})*)\s+studies?",
        ],
    }
    pats = patterns.get(stage_name)
    if not pats:
        return None, None
    for lineno, line in enumerate(text.splitlines(), start=1):
        for pat in pats:
            m = re.search(pat, line, flags=re.IGNORECASE)
            if m:
                try:
                    val = int(m.group(1).replace(",", ""))
                except ValueError:
                    continue
                return val, lineno
    return None, None


@dataclass
class CascadeReport:
    submission_safe: bool
    stage_counts: dict[str, int] = field(default_factory=dict)
    cascade_arithmetic: dict[str, dict] = field(default_factory=dict)
    manuscript_drift: list[dict] = field(default_factory=list)
    # "not_supplied" | "compared" | "unverifiable" (no stage phrase found)
    manuscript_check: str = "not_supplied"
    stages_compared: list[str] = field(default_factory=list)


def build_report(
    round1: Path,
    round2: Path,
    round3: Path,
    manuscript: Path | None,
    r1_col: str,
    r2_col: str,
    r3_col: str,
) -> CascadeReport:
    r1 = count_decisions(round1, r1_col)
    r2 = count_decisions(round2, r2_col)
    r3 = count_decisions(round3, r3_col)

    stage_counts = {
        "round1_total": r1.get("_total", 0),
        "round1_include": r1.get("INCLUDE", 0) + r1.get("MAYBE", 0),
        "round2_include": r2.get("INCLUDE", 0) + r2.get("MAYBE", 0),
        "round3_include": r3.get("INCLUDE", 0),
        "round3_exclude": r3.get("EXCLUDE", 0),
    }

    cascade: dict[str, dict] = {
        "round1_to_round2": {
            "excluded": r1.get("EXCLUDE", 0),
            "other_decisions": r1.get("_total", 0) - stage_counts["round1_include"] - r1.get("EXCLUDE", 0),
            "checked": True,
        },
        "round2_to_round3": {
            "excluded": r2.get("EXCLUDE", 0),
            "other_decisions": r2.get("_total", 0) - stage_counts["round2_include"] - r2.get("EXCLUDE", 0),
            "checked": True,
        },
        "round3_unadjudicated": {
            "count": (
                stage_counts["round2_include"]
                - (stage_counts["round3_include"] + stage_counts["round3_exclude"])
            ),
            "checked": True,
        },
    }

    drifts: list[dict] = []
    manuscript_check = "not_supplied"
    stages_compared: list[str] = []
    if manuscript is not None:
        text = manuscript.read_text(encoding="utf-8")
        for stage in ("round1_include", "round2_include", "round3_include"):
            val, lineno = search_manuscript_stage(text, stage)
            if val is None:
                continue
            stages_compared.append(stage)
            if val != stage_counts[stage]:
                drifts.append(
                    {
                        "stage": stage,
                        "computed": stage_counts[stage],
                        "manuscript": val,
                        "manuscript_line": lineno,
                    }
                )

        manuscript_check = "compared" if stages_compared else "unverifiable"

    submission_safe = not drifts and manuscript_check != "unverifiable"
    return CascadeReport(
        submission_safe=submission_safe,
        stage_counts=stage_counts,
        cascade_arithmetic=cascade,
        manuscript_drift=drifts,
        manuscript_check=manuscript_check,
        stages_compared=stages_compared,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PRISMA flow cascade arithmetic auto-verify.")
    parser.add_argument("--round1", type=Path, required=True)
    parser.add_argument("--round2", type=Path, required=True)
    parser.add_argument("--round3", type=Path, required=True)
    parser.add_argument("--manuscript", type=Path, default=None)
    parser.add_argument("--r1-col", default="decision")
    parser.add_argument("--r2-col", default="decision")
    parser.add_argument("--r3-col", default="round3_decision")
    parser.add_argument("--out", type=Path, default=Path("qc/prisma_cascade.json"))
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument(
        "--strict", action="store_true",
        help="exit 1 when --manuscript is supplied but no stage count was found in it",
    )
    args = parser.parse_args(argv)

    for p, label in (
        (args.round1, "--round1"),
        (args.round2, "--round2"),
        (args.round3, "--round3"),
    ):
        if not p.is_file():
            print(f"ERROR: {label} not a file: {p}", file=sys.stderr)
            return 2
    if args.manuscript is not None and not args.manuscript.is_file():
        print(f"ERROR: --manuscript not a file: {args.manuscript}", file=sys.stderr)
        return 2

    report = build_report(
        args.round1, args.round2, args.round3,
        args.manuscript, args.r1_col, args.r2_col, args.r3_col,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "submission_safe": report.submission_safe,
                "stage_counts": report.stage_counts,
                "cascade_arithmetic": report.cascade_arithmetic,
                "manuscript_drift": report.manuscript_drift,
                "manuscript_check": report.manuscript_check,
                "stages_compared": report.stages_compared,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    unverifiable = report.manuscript_check == "unverifiable"
    if unverifiable:
        # Printed even under --quiet: a check that could not run must say so.
        print(
            f"UNVERIFIED: no stage count found in {args.manuscript}; the manuscript "
            "drift check did not run (submission_safe=false).",
            file=sys.stderr,
        )
    if not args.quiet and not unverifiable:
        if report.submission_safe:
            print(
                "PASS: cascade computed. Stages: "
                + " → ".join(
                    f"{k}={v}" for k, v in report.stage_counts.items() if not k.startswith("_")
                )
            )
        else:
            print(
                f"FAIL: {len(report.manuscript_drift)} manuscript-prose "
                "drift(s) vs computed cascade."
            )
            for d in report.manuscript_drift:
                print(
                    f"  {d['stage']}: computed={d['computed']} "
                    f"manuscript={d['manuscript']} (line {d['manuscript_line']})"
                )

    if report.manuscript_drift:
        return 1
    if unverifiable:
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
