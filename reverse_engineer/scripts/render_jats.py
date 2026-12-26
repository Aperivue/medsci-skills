#!/usr/bin/env python3
"""JATS XML -> Markdown, for the held-out corpus. The renderer IS the denominator.

WHY THIS EXISTS AS A COMMITTED SCRIPT
    The first held-out corpus was rendered by a throwaway script in a session scratchpad. That
    script took four corrections, each of which moved the measured fire rate, and then it was gone
    — so the corpus could not be rebuilt, the corrections could not be re-run, and the number had
    no reproducible provenance. For a measurement instrument that is a hole, not an inconvenience.

WHAT A DROPPED SECTION DOES TO A MEASUREMENT
    A converter that loses a section the detectors read does not produce a missing signal. It
    produces a FIRE, and that fire is indistinguishable from a detector defect at the point of
    reading. The four corrections, in order, and the fire rate after each:

      <body> only                                    disclosure detector fired on 12 of 12   0.031
      + <author-notes>, <back>                       JAMA / Elsevier keep disclosures there   0.018
      + <funding-group>, <custom-meta>               PLOS keeps them there and nowhere else   0.015
      + <contrib-group> (the byline)                 CRediT cannot resolve initials without it 0.015

    And a fifth, subtler one: <author-notes> flattened into a single paragraph puts every JAMA
    label ("Funding/Support:", "Data Sharing Statement:") mid-line, where a line-anchored section
    finder cannot see it. Structure is part of the content.

    And three more, found on 2026-12-25 by reading a development batch of 13 papers against their
    rendering. Each one made a detector speak about the converter, or left it nothing to read:

      citation markers were deleted     check_reference_adequacy reported "no citations in Methods"
                                        on 13 of 13 papers, all of which cite there
      table cells were deleted (or,     every count and percentage check was recorded as "observed
      inside a <p>, fused into prose)   clean" on tables it had never been shown
      <floats-group> was not read       author manuscripts keep all tables and figure legends there

    So a citation is rendered as a bracketed marker ("adults [12]"), a table as a pipe table with
    its label and footnotes, and "Table 2" in a sentence stays in the sentence.

THE BIAS THIS GUARDS AGAINST
    Publishers disagree about WHERE a disclosure lives in the XML. A renderer that knows one
    publisher's location manufactures fires for the other publishers' papers only — a bias
    correlated with journal rather than with quality, which for a benchmark corpus is worse than
    noise: it is systematic, and it aligns with a variable nobody thought to control. So the
    fidelity test is PER PUBLISHER SHAPE, not overall (test_render_jats.sh).

Usage:
    render_jats.py --xml a.nxml --out _corpus/heldout/record_id.md
    render_jats.py --xml-dir raw/ --out-dir _corpus/heldout/   # stem is preserved as record_id

Exit: 0 rendered, 1 a required element was absent (named), 2 usage/parse error. Stdlib-only.
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

# PMC writes housekeeping into custom-meta too. These are not article content and a detector that
# reads them is reading our pipeline, not the paper.
PMC_INTERNAL_META = {"pmc-simple-viewer", "pmc-article-type", "processing-meta", "dtd-version"}

# Elements whose text is never article prose.
DROP_TAGS = {"graphic", "inline-graphic", "media", "label"}
# Floats are blocks. Inside a paragraph they are rendered after it, never fused into its text.
BLOCK_TAGS = {"table-wrap", "table-wrap-group", "fig", "fig-group", "boxed-text"}
# Elements that end a line. "10<break/>20" is not 1020, and two paragraphs in a cell are two values.
SEPARATE_TAGS = {"break", "p", "list-item"}
# Cross-references that are furniture (affiliation letters, footnote daggers). "bibr" becomes a
# marker, and every other kind is words of the sentence ("Table 2", "Figure 1").
FURNITURE_XREFS = {"aff", "author-notes", "contrib", "corresp", "fn", "table-fn"}

# Private-use brackets around one citation number, merged into "[1,2]" / "[1\u20136]" at the end.
CITE_OPEN, CITE_CLOSE = "\ue000", "\ue001"
_CITE = f"{CITE_OPEN}\\d+{CITE_CLOSE}"
CITE_RUN_RE = re.compile(rf"(?:[\[(]\s*)?{_CITE}(?:\s*[,;\u2010-\u2014\-]?\s*{_CITE})*(?:\s*[\])])?")


def merge_citations(text: str) -> str:
    """Adjacent citation numbers become one bracketed marker, whatever the house style was."""
    def one(m: "re.Match") -> str:
        run = m.group(0)
        opened, closed = run[0] in "[(", run[-1] in "])"
        core = run.strip("[]() ")
        core = re.sub(rf"{CITE_CLOSE}\s*{CITE_OPEN}", ",", core)
        core = core.replace(CITE_OPEN, "").replace(CITE_CLOSE, "")
        core = re.sub(r"\s*([,;\u2010-\u2014\-])\s*", r"\1", core).replace(";", ",")
        core = re.sub("[\u2010-\u2012]", "\u2013", core)
        if re.fullmatch(r"[\d,]+", core):  # "13-15" on one link, then 14 and 15 on their own
            core = ",".join(dict.fromkeys(core.split(",")))
        # An unmatched bracket belongs to the sentence: "(as in 12)" must keep its own ")".
        before = run[0] if opened and not closed else ""
        after = run[-1] if closed and not opened else ""
        return f"{before}[{core}]{after}"
    return CITE_RUN_RE.sub(one, text)


# rid -> position in the reference list, for the article being rendered.
REF_NUMBER: Dict[str, int] = {}
# The same position, stored on the <ref> itself, because a <ref> may have no id.
REF_POSITION = "render-position"


def cite_numbers(node: ET.Element) -> List[str]:
    """What a citation points at: places in the reference list, else its printed digits."""
    printed = "".join(node.itertext()).strip()
    known = [str(REF_NUMBER[rid]) for rid in (node.get("rid") or "").split() if rid in REF_NUMBER]
    # Neurology and EHJ link "1,2" or "13-15" to the first paper only; the text names them all.
    if len(known) == 1 and re.fullmatch(r"\d{1,3}(?:\s*[,\u2010-\u2014-]\s*\d{1,3})+", printed):
        numbers: List[int] = []
        for part in printed.split(","):
            first, *last = (int(n) for n in re.findall(r"\d+", part))
            numbers += range(first, max([first, *last]) + 1)
        shift = int(known[0]) - numbers[0]  # An unnumbered entry moves list positions off the print.
        if max(numbers) + shift <= len(set(REF_NUMBER.values())):
            return [str(n + shift) for n in numbers]
    # A printed year is not a reference number.
    return known or re.findall(r"(?<!\d)\d{1,3}(?!\d)", printed)[:1]


def text_of(el: Optional[ET.Element]) -> str:
    """All descendant text, whitespace-normalised, with citations as bracketed markers.

    itertext() would inline a citation number into the sentence ("405 adults12"), which corrupts
    the count. Deleting it corrupts the paper: every citation check then reads an uncited text.
    """
    if el is None:
        return ""
    parts: List[str] = []

    def walk(node: ET.Element) -> None:
        tag = node.tag.split("}")[-1]
        if tag == "xref" and node is not el:
            kind = node.get("ref-type")
            numbers = cite_numbers(node) if kind == "bibr" else []
            words = "".join(node.itertext())
            if kind == "bibr" and re.search(r"[^\W\d_]{2,}", words):
                parts.append(words + " ")  # "Smith et al. (2020)" is part of the sentence.
            if numbers:
                parts.extend(f"{CITE_OPEN}{n}{CITE_CLOSE}" for n in numbers)
            elif kind != "bibr" and kind not in FURNITURE_XREFS:
                parts.append(words)
            if node.tail:
                parts.append(node.tail)
            return
        if node is not el and (tag in DROP_TAGS or tag in BLOCK_TAGS):
            if node.tail:
                parts.append(node.tail)
            return
        if tag in SEPARATE_TAGS and node is not el:
            parts.append(" ")
        if tag == "sup" and node.find(".//xref") is None:
            # 10<sup>9</sup> is not 109.
            exponent = re.fullmatch(r"\s*[\u2212\u2013-]?\d+(?:\.\d+)?\s*", "".join(node.itertext()))
            before = "".join(parts)[-1:]
            if exponent and before.isdigit():
                parts.append("^")
        if node.text:
            parts.append(node.text)
        for child in node:
            walk(child)
        if tag in SEPARATE_TAGS and node is not el:
            parts.append(" ")
        if node.tail:
            parts.append(node.tail)

    walk(el)
    # The caller's own tail is the sentence AFTER this element, not part of it.
    if el.tail and parts and parts[-1] == el.tail:
        parts.pop()
    return merge_citations(re.sub(r"\s+", " ", "".join(parts))).strip()


def render_table(table: ET.Element) -> List[str]:
    """A pipe table. Spanned cells are repeated, so each row has every column it covers."""
    rows: List[List[str]] = []
    carry: Dict[int, List] = {}  # column -> [rows still covered, text]
    for tr in table.iter("tr"):
        row: List[str] = []

        def fill() -> None:
            while len(row) in carry:
                col = len(row)
                left, text = carry[col]
                row.append(text)
                if left <= 1:
                    del carry[col]
                else:
                    carry[col] = [left - 1, text]

        for cell in tr:
            if cell.tag.split("}")[-1] not in ("td", "th"):
                continue
            fill()
            text = text_of(cell).replace("|", "\\|")
            down = int(cell.get("rowspan") or 1)
            for _ in range(int(cell.get("colspan") or 1)):
                if down > 1:
                    carry[len(row)] = [down - 1, text]
                row.append(text)
        fill()
        if any(row):
            rows.append(row)
    if not rows:
        return []
    width = max(len(r) for r in rows)
    lines = ["| " + " | ".join(r + [""] * (width - len(r))) + " |" for r in rows]
    lines.insert(1, "|" + " --- |" * width)
    return lines


def render_float(el: ET.Element, out: List[str]) -> None:
    """A table or figure: label, caption, cells, footnotes."""
    tag = el.tag.split("}")[-1]
    label, caption = text_of(el.find("label")), text_of(el.find("caption"))
    if label or caption:
        out.append((f"**{label}** {caption}" if label else caption).strip() + "\n")
    if tag == "boxed-text":
        title = text_of(el.find("title"))
        if title:
            out.append(f"**{title}**\n")
        render_sections(el, 4, out)
        return
    if tag.endswith("-group"):
        for child in el:
            if child.tag.split("}")[-1] in BLOCK_TAGS:
                render_float(child, out)
        return
    for table in el.iter("table"):
        out.extend(render_table(table))
        out.append("")
    if tag == "table-wrap" and el.find(".//table") is None:
        render_sections(el, 4, out)  # A "table" set as a list or as paragraphs.
    foot = el.find("table-wrap-foot")
    if foot is not None:
        for p in [e for e in foot.iter() if e.tag.split("}")[-1] in ("p", "attrib")] or [foot]:
            t = text_of(p)
            if t:
                out.append(t + "\n")


def nested_floats(el: ET.Element) -> List[ET.Element]:
    """The outermost tables and figures inside a paragraph."""
    found: List[ET.Element] = []
    for child in el:
        if child.tag.split("}")[-1] in BLOCK_TAGS:
            found.append(child)
        else:
            found.extend(nested_floats(child))
    return found


def find(el: ET.Element, path: str) -> Optional[ET.Element]:
    return el.find(path)


def byline(article_meta: ET.Element) -> str:
    """Author names in order. Without this the CRediT check cannot resolve a single initial."""
    names: List[str] = []
    for group in article_meta.findall("contrib-group"):
        for contrib in group.findall("contrib"):
            if contrib.get("contrib-type") not in (None, "author"):
                continue
            name = contrib.find("name")
            if name is not None:
                given = text_of(name.find("given-names"))
                sur = text_of(name.find("surname"))
                full = " ".join(x for x in (given, sur) if x)
                if full:
                    names.append(full)
                continue
            coll = contrib.find("collab")
            if coll is not None and text_of(coll):
                names.append(text_of(coll))
    return ", ".join(names)


def render_references(ref_list: ET.Element, out: List[str]) -> None:
    """References under the numbers their citations use, which run on across several lists."""
    for ref in ref_list.iter("ref"):
        t = text_of(ref)
        if t:
            out.append(f"{ref.get(REF_POSITION)}. {t}")
    out.append("")


def render_sections(parent: ET.Element, level: int, out: List[str]) -> None:
    """Sections recursively, heading level tracking depth. Paragraphs stay paragraphs."""
    for child in parent:
        tag = child.tag.split("}")[-1]
        if tag == "sec":
            title = text_of(child.find("title"))
            if title:
                out.append(f"\n{'#' * min(level, 6)} {title}\n")
            render_sections(child, level + 1, out)
        elif tag in ("p", "disp-quote", "statement"):
            t = text_of(child)
            if t:
                out.append(t + "\n")
            for block in nested_floats(child):
                render_float(block, out)
        elif tag == "list":
            for item in child.findall("list-item"):
                t = text_of(item)
                if t:
                    out.append(f"- {t}")
                for block in nested_floats(item):
                    out.append("")
                    render_float(block, out)
            out.append("")
        elif tag in BLOCK_TAGS:
            render_float(child, out)
        elif tag == "fn-group":
            # BMJ keeps contributors, funding and competing interests in <notes><fn-group>.
            for fn in child.findall("fn"):
                for p in fn.findall("p") or [fn]:
                    t = text_of(p)
                    if t:
                        out.append(t + "\n")
                    for block in nested_floats(p):
                        render_float(block, out)
        elif tag == "ref-list":
            render_references(child, out)
        elif tag == "notes":
            # Springer nests "Conflict of interest" inside "Compliance with ethical standards".
            title = text_of(child.find("title"))
            if title:
                out.append(f"\n{'#' * min(level, 6)} {title}\n")
            render_sections(child, level + 1, out)
        elif tag == "title":
            continue


def render_author_notes(article_meta: ET.Element, out: List[str]) -> None:
    """Author notes, ONE PARAGRAPH PER CHILD.

    Flattening these was the fourth correction. JAMA puts "Funding/Support:", "Data Sharing
    Statement:" and "Conflict of Interest Disclosures:" in sibling <fn> blocks; joined into one
    paragraph, every label lands mid-line and a line-anchored section finder sees none of them.
    """
    notes = article_meta.find("author-notes")
    if notes is None:
        return
    blocks: List[str] = []
    for child in notes:
        tag = child.tag.split("}")[-1]
        if tag == "corresp":
            t = text_of(child)
            if t:
                blocks.append(t)
        elif tag == "fn":
            for p in child.findall("p") or [child]:
                t = text_of(p)
                if t:
                    blocks.append(t)
        else:
            t = text_of(child)
            if t:
                blocks.append(t)
    if blocks:
        out.append("\n## Article Information\n")
        out.extend(b + "\n" for b in blocks)


def render_funding(article_meta: ET.Element, out: List[str]) -> None:
    """PLOS keeps funding in <funding-group> and nowhere a body-only renderer would look."""
    fg = article_meta.find("funding-group")
    if fg is None:
        return
    lines: List[str] = []
    stmt = fg.find("funding-statement")
    if stmt is not None and text_of(stmt):
        lines.append(text_of(stmt))
    for award in fg.findall("award-group"):
        t = text_of(award)
        if t:
            lines.append(t)
    if lines:
        out.append("\n## Funding\n")
        out.extend(x + "\n" for x in lines)


def render_custom_meta(article_meta: ET.Element, out: List[str]) -> None:
    """Non-PMC custom-meta. PLOS puts data availability here — as a <custom-meta>, not a section.

    Rendered as `**name:** value` on its own line so a label-anchored finder can see it, which is
    the same lesson as author-notes: the label has to start a line.
    """
    for group in article_meta.findall("custom-meta-group"):
        for meta in group.findall("custom-meta"):
            name = text_of(meta.find("meta-name"))
            value = text_of(meta.find("meta-value"))
            if not name or not value:
                continue
            if name.strip().lower() in PMC_INTERNAL_META or name.strip().lower().startswith("pmc-"):
                continue
            label = name.replace("-", " ").strip().title()
            out.append(f"\n**{label}:** {value}\n")


def render_back(back: Optional[ET.Element], out: List[str]) -> None:
    """Acknowledgements, notes, footnote groups, back sections, then references.

    Elsevier's "Declaration of competing interest" is a back <sec>; MDPI's contributions live in a
    back <fn-group>. Both are invisible to a <body>-only renderer.
    """
    if back is None:
        return
    for child in back:
        tag = child.tag.split("}")[-1]
        if tag == "ack":
            # Radiology prints its funding statement in an <ack> titled "Funding:".
            out.append(f"\n## {text_of(child.find('title')) or 'Acknowledgements'}\n")
            render_sections(child, 3, out)
        elif tag == "fn-group":
            out.append("\n## Notes\n")
            for fn in child.findall("fn"):
                for p in fn.findall("p") or [fn]:
                    t = text_of(p)
                    if t:
                        out.append(t + "\n")
                    for block in nested_floats(p):
                        render_float(block, out)
        elif tag == "notes":
            title = text_of(child.find("title")) or "Notes"
            out.append(f"\n## {title}\n")
            render_sections(child, 3, out)
        elif tag == "sec":
            title = text_of(child.find("title")) or "Section"
            out.append(f"\n## {title}\n")
            render_sections(child, 3, out)
        elif tag == "ref-list":
            out.append("\n## References\n")
            render_references(child, out)


def render(xml_path: Path) -> str:
    try:
        root = ET.parse(str(xml_path)).getroot()
    except ET.ParseError as exc:
        raise SystemExit(f"render_jats: cannot parse {xml_path}: {exc}")

    article = root if root.tag.split("}")[-1] == "article" else root.find(".//article")
    if article is None:
        raise SystemExit(f"render_jats: no <article> element in {xml_path}")

    front = article.find("front")
    article_meta = front.find("article-meta") if front is not None else None
    if article_meta is None:
        raise SystemExit(f"render_jats: no front/article-meta in {xml_path}")

    REF_NUMBER.clear()
    for position, ref in enumerate(article.iter("ref"), 1):
        ref.set(REF_POSITION, str(position))
        if ref.get("id"):
            REF_NUMBER.setdefault(ref.get("id"), position)

    out: List[str] = []
    title = text_of(article_meta.find("title-group/article-title"))
    out.append(f"# {title}\n" if title else "# (untitled)\n")

    names = byline(article_meta)
    if names:
        out.append(names + "\n")

    for abstract in article_meta.findall("abstract"):
        kind = abstract.get("abstract-type")
        out.append(f"\n## {'Abstract' if not kind else kind.title() + ' Abstract'}\n")
        render_sections(abstract, 3, out)
        # An unsectioned abstract is a bare <p> run, which render_sections already emits.

    body = article.find("body")
    if body is not None:
        render_sections(body, 2, out)
    floats = article.find("floats-group")
    if floats is not None:
        out.append("\n## Tables and Figures\n")
        render_sections(floats, 3, out)

    render_author_notes(article_meta, out)
    render_funding(article_meta, out)
    render_custom_meta(article_meta, out)
    render_back(article.find("back"), out)

    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--xml", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--xml-dir", type=Path)
    ap.add_argument("--out-dir", type=Path)
    a = ap.parse_args(argv)

    if a.xml_dir:
        if not a.out_dir:
            ap.error("--xml-dir requires --out-dir")
        a.out_dir.mkdir(parents=True, exist_ok=True)
        n = 0
        for x in sorted(a.xml_dir.iterdir()):
            if x.suffix.lower() not in (".xml", ".nxml"):
                continue
            (a.out_dir / f"{x.stem}.md").write_text(render(x), encoding="utf-8")
            n += 1
        print(f"render_jats: {n} file(s) -> {a.out_dir}")
        return 0

    if not a.xml or not a.out:
        ap.error("pass --xml and --out, or --xml-dir and --out-dir")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(a.xml), encoding="utf-8")
    print(f"render_jats: {a.xml} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
