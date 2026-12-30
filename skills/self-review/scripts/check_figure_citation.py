#!/usr/bin/env python3
"""Orphan figure / table gate — every numbered float must be cited in the body
(self-review Phase 2.5d cross-reference).

A figure or table that has a legend/caption but is never cited in the running text
is an "orphan": a reviewer or production editor flags it, and a journal may refuse
the float. This gate cross-checks each declared "Figure N." / "Table N." caption
against at least one in-text "Figure N" / "Table N" citation elsewhere in the body.

Verdict:
  FIGURE_ORPHAN (Minor)  a figure with a caption "Figure N." has no in-text
                         "Figure N" / "Fig. N" citation anywhere outside its caption.
  TABLE_ORPHAN  (Minor)  the same for a "Table N." caption.
  FIGURE_NOT_EMBEDDED    the manuscript has figure captions but NO markdown image link
        (Major, only     (`![...](...)`) anywhere, so every figure is captioned yet
   with --require-       absent from the rendered output — the "complete" submission that
   embedded)             ships with the legends and none of the pictures. Fires only when
                         ZERO images are embedded, never a per-figure guess. Without the
                         flag it is no finding: a text manuscript keeps its figures in
                         separate files, so a "Not checked" line says that nobody looked
                         whether those files are attached.

  FIGURE_CALLOUT_NO_CAPTION / TABLE_CALLOUT_NO_CAPTION
        (Minor)        the text sends the reader to "Figure 4", other figures are
                       captioned, and no caption for Figure 4 was found. Calls to a
                       supplement or to another paper's figure are left alone.

Deterministic and caption-anchored: a line beginning "Figure N." / "Table N." (with
optional **bold** or a heading mark), or a bold label with no punctuation
("**Figure 6** Study flow"), DECLARES float N; any "Figure N" / "Table N" mention on a
line that is not a caption of N CITES it. A float declared but never cited elsewhere is the orphan.
This needs no section-boundary heuristic — the caption line itself is the anchor, so
a caption that happens to reference another float still counts as citing that other
float.

When the text calls out figures or tables and no caption was recognised, the result is
NOT ASSESSED, never OK.

Exit codes: 0 clean/report-only, 1 with --strict when any Major, 2 usage, or --strict with NOT_ASSESSED. Major is reachable two
ways: FIGURE_ATTR_STALE is Major unconditionally, and FIGURE_NOT_EMBEDDED, raised only under
--require-embedded, is Major. (This line used to read "none — Minor only", which was stale in the direction
that matters: it described a submission-adjacent gate as unable to block.) Stdlib-only.

Usage:
    python3 check_figure_citation.py --manuscript manuscript.md \
        [--out qc/figure_citation.json] [--strict] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# A caption/legend line: (optional **) Figure|Table N (.|:) ...
# What may stand before the label: a quote, a heading, pandoc's ": Table 2.", "![Figure 1. Flow](a.png)", "<b>", "__".
_LEAD = r"^\s*(?:>\s*)*(?:#{1,6}\s+)?(?:!\[|:\s+)?(?:<(?:b|strong|i|em)>\s*)*[*_]{0,3}\s*"
CAPTION_RE = re.compile(_LEAD + r"(?P<kind>Figure|Fig\.?|Table)\s*(?P<num>\d+)\s*[*_]{0,3}\s*(?:</(?:b|strong|i|em)>\s*)*[.:|](?!\d)", re.I)
# A bold label with no punctuation, "**Figure 6** Study flow". Many journals print it so. What
# follows starts a title: "**Figure 6** shows ..." is a sentence.
BOLD_LABEL_RE = re.compile(r"^\s*(?:#{1,6}\s+)?\*\*\s*(?P<kind>(?i:Figure|Fig\.?|Table))\s+(?P<num>\d+)\s*(?:\*\*\s*(?:$|[^\sa-z,;)(]|\([a-zA-Z]\))|\s[^*]*\*\*\s*$)")
# "Figure 6 Study flow" with no markup may be a caption or a sentence, so it settles nothing:
# neither an orphan nor a missing caption is claimed for that number. The same holds for a bold
# label before a small letter ("**Fig. 1** summarizes the workflow" is some papers' caption),
# and for "Table 1a", whose table may be printed as parts only.
MAYBE_CAPTION_RE = re.compile(r"^\s*\*\*\s*(?P<bold>(?i:Figure|Fig\.?|Table))\s*(?P<bnum>\d+)[a-zA-Z]?\s*(?:\*\*|[.:|])|^\s*(?:#{1,6}\s+)?\*{0,2}\s*(?P<kind>(?i:Figure|Fig\.?|Table))\s+(?P<num>\d+)[a-zA-Z]?\s*\*{0,2}\s*[-\u2013\u2014(.:|]?\s*(?:[A-Z]|$)|"
                              + _LEAD + r"(?P<any>(?i:Figure|Fig\.?|Table))\s*(?P<anum>\d+)[a-zA-Z]?\s*[*_\]<]")
# Any in-text mention: Figure N / Fig N / Fig. N / Table N (+ "Figures 1 and 2" heads),
# with an OPTIONAL single-letter panel suffix so "Figure 3a" / "(Figure 3b)" registers
# as citing Figure 3 (multi-panel figures are cited only by panel, and without this the
# num-then-\b never matched "3a"). Panels never appear in CAPTION_RE ("Figure 3." names
# the whole float), so caption<->citation correspondence is preserved; the trailing \b
# after the optional letter keeps "Figure 3rd" / "3mg" from matching (no boundary
# between the letter and a following word char).
MENTION_RE = re.compile(r"\b(?P<kind>Figures?|Figs?\.?|Tables?)\s*(?P<num>\d+)(?P<panel>[a-zA-Z])?\b", re.I)
# "Figures 1 and 2", "Figs. 2-4", "Tables 1, 2 and 3": the numbers after the first.
MORE_RE = re.compile(r"\s*(?P<sep>,\s*and|,|and|&|or|to|through|[-\u2010-\u2014])\s*(?:(?P<noun>Figs?\.?|Figures?|Tables?)\s*)?(?P<num>\d+)[a-zA-Z]?\b(?!\.\d|\s*%|\s+(?:of|out|patients|participants|subjects|cases|studies|trials|women|men|eyes|lesions|years|months|weeks|days|hours)\b)", re.I)
# Not this manuscript's own numbered figure: a supplement's, or another paper's.
ELSEWHERE_BEFORE_RE = re.compile(r"(?:\bsuppl\w*\.?|\bappendi(?:x|ces)|\bextended\s+data|\badditional\s+file|\besm|\bS\d+|et\s+al\.?[^.]*|\bref(?:s|\.|erences?)?\s*\[?\d[^.]*)[\s,(:\w]{0,20}$|\b(?:online|web|additional|(?:source|their|original)(?:\s+(?:paper|article|report|study|publication))?)\s*\(?$", re.I)
ELSEWHERE_AFTER_RE = re.compile(
    r"^[a-zA-Z]?\s*(?:\)\s*)?(?:,\s*)?(?:(?:of|in|from)\s+(?:the\s+)?(?:S\d|\[|ref|suppl|append|additional\s+file|multimedia|data\s+suppl|esm\b|protocol|(?-i:[A-Z]{3,}\b)|online|original|previous|published|guideline|statement|"
    r"their|[A-Z]\w+(?:\s+(?:et\s+al|and\s+[A-Z]\w+|\[|\()))|(?:in\s+)?\(?(?:suppl(?!\w*\.?\s+(?:Fig|Tab))|append|online\s+resource|additional\s+file|multimedia)|\[\d)", re.I)
REFERENCES_RE = re.compile(r"^#{1,6}\s*\*{0,2}\s*(?:\d+\.?\s*)?(?:References|Bibliography|Literature cited)\b", re.I)
# A markdown image embed: ![alt](path). Its presence is how a figure reaches the
# rendered output; a manuscript with figure captions but zero image links ships
# with every legend and no picture.
IMG_LINK_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
# The author-contributions / CRediT heading.
CREDIT_HEADING_RE = re.compile(
    r"^#{1,6}\s*\*{0,2}\s*(?:Authors?[’'\s]*\s*[Cc]ontributions?|CRediT[^\n]*)\*{0,2}\s*:?\s*$",
    re.MULTILINE)


def _kind(raw: str) -> str:
    return "Table" if raw.lower().startswith("tab") else "Figure"


def _numbers(line: str, m: "re.Match") -> tuple[list[int], int]:
    """Every number a mention names, and where it ends: "Figures 1 and 2" is 1 and 2, "Figs. 2-4" is 2, 3 and 4."""
    out, pos = [int(m.group("num"))], m.end()
    # "Figs. 3c, d and 5": further panels of the same figure stand between.
    panels = re.compile(r"(?:\s*(?:,|and|&|[-\u2010-\u2014])\s*[a-zA-Z]\b(?!\s+\w{2}(?<!to)(?<!an)))+")
    while more := MORE_RE.match(line, pos) or (
            m.group("panel") and len(out) == 1 and (p := panels.match(line, pos)) and MORE_RE.match(line, p.end())):
        n = int(more.group("num"))
        if more.group("noun") and _kind(more.group("noun")) != _kind(m.group("kind")):  # "Figure 2, Table 1"
            break
        if more.group("sep").lower() in ("to", "through") or more.group("sep") in "-\u2010\u2011\u2012\u2013\u2014":
            if not 0 < n - out[-1] <= 20:
                break
            out += range(out[-1] + 1, n + 1)
        else:
            out.append(n)
        pos = more.end()
    return out, pos


def _scan(text: str) -> tuple[dict, set, dict, set]:
    """Captions (first line of each), numbers cited, first own callout of each number, unclear lines."""
    lines = [re.sub(r"[ \t]{2,}", " ", x) for x in text.splitlines()]   # long padding makes the patterns slow
    declared: dict[tuple[str, int], int] = {}   # (kind, num) -> caption line index
    own_line: dict[int, tuple[str, int]] = {}   # every caption line, a repeated or continued one too
    maybe: set[tuple[str, int]] = set()
    for i, line in enumerate(lines):
        m = CAPTION_RE.match(line) or BOLD_LABEL_RE.match(line)
        if m:
            own_line[i] = (_kind(m.group("kind")), int(m.group("num")))
            declared.setdefault(own_line[i], i)
        elif m := MAYBE_CAPTION_RE.match(line):
            maybe.add((_kind(m.group("bold") or m.group("kind") or m.group("any")), int(m.group("bnum") or m.group("num") or m.group("anum"))))

    cited: set[tuple[str, int]] = set()
    called: dict[tuple[str, int], int] = {}
    in_refs = False
    for i, line in enumerate(lines):
        if line.startswith("#"):
            in_refs = bool(REFERENCES_RE.match(line))
        for m in MENTION_RE.finditer(line):
            kind = _kind(m.group("kind"))
            nums, end = _numbers(line, m)
            plural = m.group("kind").rstrip(".").lower().endswith("s")
            # "As shown in Figure 1, 2 died": a count. "Figure 1 and 2" is a loose plural.
            if not plural and re.fullmatch(r"(?:\s*,\s*\d+)+", line[m.end():end]) and re.match(r"\s+(?!(?:and|or)\s+(?:Fig|Tab))\w", line[end:]):
                nums, end = nums[:1], m.end()
            listed = plural or bool(re.search(r"\band\b|&", line[m.end():end]) and not re.match(r"\s+[a-z]", line[end:]))
            elsewhere = bool(ELSEWHERE_BEFORE_RE.search(line[max(0, m.start() - 80):m.start()])
                             or ELSEWHERE_AFTER_RE.match(line[m.end():]) or ELSEWHERE_AFTER_RE.match(line[end:]))
            for k, num in enumerate(nums):
                # "Supplementary Figures 1 and 2" does not cite this manuscript's Figure 2.
                if k and elsewhere:
                    break
                # a mention on any line other than this float's own caption line = a citation
                if own_line.get(i) != (kind, num):
                    cited.add((kind, num))
                    # "Figure 2, 30 patients": a plural says that the later numbers are figures, and so does "Figure 1 and 2."
                    if (not in_refs and (k == 0 or listed)
                            # "Figure 3-1" is a number of its own, "Figs. 1-3" is a range.
                            and not re.match(r"\.\d" if len(nums) > 1 and plural else r"[.\-]\d", line[m.end():]) and num and not elsewhere):
                        called.setdefault((kind, num), i)
    return declared, cited, called, maybe


def check(text: str, require_embedded: bool = False) -> list[dict]:
    lines = text.splitlines()
    declared, cited, called, maybe = _scan(text)

    claims = []
    for (kind, num), cap_line in sorted(declared.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if (kind, num) in cited:
            continue
        claims.append({
            "verdict": "TABLE_ORPHAN" if kind == "Table" else "FIGURE_ORPHAN",
            "severity": "Minor",
            "detail": (f"{kind} {num} has a caption (line {cap_line + 1}) but is never cited "
                       f"in the body; add an in-text '{kind} {num}' citation or remove the float"),
            "where": lines[cap_line].strip()[:120],
        })

    # A callout to a number that has no caption, where other floats of the kind do have one.
    for (kind, num), at in sorted(called.items()):
        have = sorted(n for k, n in declared if k == kind)
        if not have or num in have or (kind, num) in maybe:
            continue
        claims.append({
            "verdict": "TABLE_CALLOUT_NO_CAPTION" if kind == "Table" else "FIGURE_CALLOUT_NO_CAPTION",
            "severity": "Minor",
            "detail": (f"the text refers to {kind} {num} (line {at + 1}), but no caption for {kind} {num} was found "
                       f"(captions found: {', '.join(str(n) for n in have)}); correct the number, or confirm that "
                       f"{kind} {num} is in a separate file"),
            "where": lines[at].strip()[:120],
        })

    # FIGURE_NOT_EMBEDDED: captioned figures but no image link anywhere in the file.
    # Conservative on purpose (only the zero-embed case, never a per-figure guess) so
    # it stays silent whenever any figure is embedded. Tables are inline markdown, not
    # embedded images, so they are exempt.
    figures = sorted((n, ln) for (k, n), ln in declared.items() if k == "Figure")
    # Only under --require-embedded, where captions-with-no-picture is the "complete package that
    # ships with the legends and none of the figures" failure. A text manuscript with figures in
    # separate files embeds none by design: on 225 published papers turned into text the finding
    # appeared on 213 and said nothing about any of them. `analyze` reports it as not checked.
    if figures and require_embedded and not IMG_LINK_RE.search(text):
        # ONE claim, because the condition above is document-level: `not IMG_LINK_RE.search(text)`
        # is true or false for the whole manuscript, never per figure. Emitting it once per caption
        # repeated a single fact N times — on the repo's own demo manuscripts, 8 claims for 3
        # documents — which inflates every count downstream that treats a claim as a finding.
        nums = ", ".join(f"Figure {n}" for n, _ in figures)
        claims.append({
            "verdict": "FIGURE_NOT_EMBEDDED",
            "severity": "Major",
            "detail": (f"no image is embedded anywhere in the manuscript, while {len(figures)} "
                       f"figure(s) are captioned ({nums}); confirm they are embedded or attached "
                       f"as separate files before submission"),
            "where": lines[figures[0][1]].strip()[:120],
        })

    # Author-contributions / CRediT figure-number attribution. A "prepared Figure 4"
    # attribution silently breaks when figures are renumbered or merged; the canonical
    # CRediT "Visualization" role carries no numbers and is drift-proof. Scanned ONLY
    # inside the author-contributions/CRediT section (never Results/Discussion, where
    # "Figure N" is a normal citation).
    cm = CREDIT_HEADING_RE.search(text)
    if cm:
        start = cm.end()
        nxt = re.search(r"^#{1,6}\s", text[start:], re.MULTILINE)
        region = text[start: start + nxt.start()] if nxt else text[start:]
        declared_fignums = {n for (k, n) in declared if k == "Figure"}
        fig_tokens = [int(m.group("num")) for m in MENTION_RE.finditer(region)
                      if _kind(m.group("kind")) == "Figure"]
        if fig_tokens:
            claims.append({
                "verdict": "AUTHOR_CONTRIB_FIGURE_REF",
                "severity": "Minor",
                "detail": ("the author-contributions/CRediT section attributes work by figure number "
                           "(e.g. 'prepared Figure N'); this attribution breaks on any figure renumber or "
                           "merge — use the CRediT 'Visualization' role, which carries no figure numbers"),
                "where": "author contributions",
            })
            for num in sorted(set(fig_tokens)):
                if num not in declared_fignums:
                    claims.append({
                        "verdict": "FIGURE_ATTR_STALE",
                        "severity": "Major",
                        "detail": (f"the author-contributions/CRediT section attributes Figure {num}, but no "
                                   f"Figure {num} is declared in the manuscript — a stale attribution left by a "
                                   f"figure renumber/merge (declared figures: "
                                   f"{', '.join(str(n) for n in sorted(declared_fignums)) or 'none'})"),
                        "where": "author contributions",
                    })
    return claims


def analyze(manuscript: str, require_embedded: bool = False) -> dict:
    p = Path(manuscript)
    if not p.is_file():
        sys.stderr.write(f"ERROR: manuscript not found: {manuscript}\n")
        sys.exit(2)
    text = p.read_text(encoding="utf-8")
    claims = check(text, require_embedded=require_embedded)
    declared, _, called, _ = _scan(text)
    # Callouts of a kind whose captions were not found at all: nothing about them was checked.
    unread = {k: sum(1 for x, _ in called if x == k) for k in ("Figure", "Table")
              if not any(x == k for x, _ in declared)}
    n_figures = sum(1 for k, _ in declared if k == "Figure")
    images_unchecked = n_figures if not require_embedded and not IMG_LINK_RE.search(text) else 0
    n_major = sum(1 for c in claims if c["severity"] == "Major")
    # Counted BY VERDICT, because the summary line names a kind of defect and `n_major`/`n_flag`
    # name a severity. This detector emits five verdicts, only two of which are orphans, so
    # "n_flag orphan float(s)" described the wrong thing whenever a non-orphan was the finding —
    # on the repo's own demo manuscripts it printed "3 orphan float(s)" with zero orphans present.
    n_orphan = sum(1 for c in claims if c["verdict"] in ("FIGURE_ORPHAN", "TABLE_ORPHAN"))
    n_not_embedded = sum(1 for c in claims if c["verdict"] == "FIGURE_NOT_EMBEDDED")
    return {
        "manuscript": str(p),
        "claims": claims,
        "summary": {
            "n_claims": len(claims),
            "n_major": n_major,
            "n_flag": len(claims) - n_major,
            "n_orphan": n_orphan,
            "n_not_embedded": n_not_embedded,
            "n_captions": len(declared),
            "n_figures_image_not_checked": images_unchecked,
            "n_callouts_not_assessed": sum(unread.values()),
            "not_assessed": [f"{n} {k.lower()} number(s) called out, no {k.lower()} caption found"
                             for k, n in unread.items() if n],
            "verdict": ("MAJOR_CANDIDATE" if n_major else "REVIEW" if claims
                        else "NOT_ASSESSED" if called and not declared else "OK"),
        },
    }


def render(result: dict) -> str:
    lines = ["| Check | Severity | Detail |", "|---|---|---|"]
    for c in result["claims"]:
        lines.append(f"| {c['verdict']} | {c['severity']} | {c['detail']} |")
    if len(lines) == 2:
        n = result["summary"]["n_captions"]
        lines.append(f"| (none) | — | {n} caption(s) found, each cited in the body |" if n else
                     "| (none) | — | no figure or table caption was found |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Orphan figure/table gate — captioned floats must be cited (Phase 2.5d).")
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--out", help="write JSON artifact to this path")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any Major (a captioned figure with no embedded image under --require-embedded); "
                         "exit 2 if the text calls out floats and no caption was found")
    ap.add_argument("--require-embedded", action="store_true",
                    help="submission context: raise FIGURE_NOT_EMBEDDED (Major) when no image is embedded (figures must be "
                         "embedded in the manuscript, not kept as separate files)")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout table")
    args = ap.parse_args()

    result = analyze(args.manuscript, require_embedded=args.require_embedded)

    if not args.quiet:
        print("=" * 44)
        print(" Orphan figure / table citation (§2.5d)")
        print("=" * 44)
        print(render(result))
        print()
        s = result["summary"]
        # Say what was found, by name. Each part appears only when it happened, so the line can no
        # longer report a count of a thing that is not there.
        parts = []
        if s["n_orphan"]:
            parts.append(f"{s['n_orphan']} orphan float(s)")
        if s["n_not_embedded"]:
            parts.append("no image embedded for the captioned figure(s)")
        other = s["n_claims"] - s["n_orphan"] - s["n_not_embedded"]
        if other:
            parts.append(f"{other} other finding(s)")
        if parts:
            level = "MAJOR" if s["n_major"] else "REVIEW"
            print(f"{level}: " + "; ".join(parts) + ".")
        elif s["verdict"] == "NOT_ASSESSED":
            print("NOT ASSESSED: " + "; ".join(s["not_assessed"]) + ". Start each caption line with "
                  "\"Figure N.\" or \"Table N.\", or check the numbers by hand.")
        elif s["n_captions"]:
            print(f"OK: all {s['n_captions']} captioned float(s) are cited"
                  + ("." if s["n_figures_image_not_checked"] else " and embedded."))
        else:
            print("OK: no figure or table is captioned or called out, so there was nothing to check.")
        if s["not_assessed"] and s["verdict"] != "NOT_ASSESSED":
            print("Not checked: " + "; ".join(s["not_assessed"]) + ".")
        if s["n_figures_image_not_checked"]:
            print(f"Not checked: whether the image files of the {s['n_figures_image_not_checked']} captioned figure(s) are "
                  "attached, because this text has no markdown image link.")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"detector": "check_figure_citation", **result}, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"\nwrote {args.out}")

    if args.strict and result["summary"]["verdict"] == "NOT_ASSESSED":
        return 2
    return 1 if (args.strict and result["summary"]["n_major"]) else 0


if __name__ == "__main__":
    sys.exit(main())
