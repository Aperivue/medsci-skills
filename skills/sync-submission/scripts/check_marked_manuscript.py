#!/usr/bin/env python3
"""Marked (tracked-changes) manuscript round-trip gate.

Every journal revision round asks for a *marked* manuscript: the revised paper
with tracked changes against the version the reviewers saw. It is produced by
Microsoft Word's Compare (see `build_marked_manuscript.py` — pandiff and
LibreOffice `--compare` corrupt OOXML tables and superscript runs), and its
correctness has traditionally been "checked" by grepping the file for a couple
of sentences that ought to be inserted or deleted. That check is far too weak:
it passes even when Compare has silently dropped a paragraph, duplicated one, or
attributed half the revisions to a different author.

This gate replaces the grep with a round trip that is correct *by construction*:

    accept every revision  -> must reproduce the revised document, exactly
    reject every revision  -> must reproduce the original document, exactly

If both hold, no content was invented, dropped, or duplicated — there is nothing
left for the marked file to get wrong.

MOVES ARE NOT INSERT+DELETE. Word encodes relocated content as `w:moveFrom` /
`w:moveTo`, not `w:ins` / `w:del`. A resolver that only knows ins/del sees a
moved paragraph in *both* halves of the round trip and reports an untracked
duplicate — a false "Word corrupted the document" alarm on a perfectly good
file. The resolution below is move-aware:

    revised  = unchanged + w:ins     + w:moveTo
    original = unchanged + w:delText + w:moveFrom

TEXT EXTRACTION. Text is read by walking exact `w:t` / `w:delText` elements.
The tempting regex `<w:t[^>]*>(.*?)</w:t>` also matches `<w:tbl>`, `<w:tc>` and
`<w:tr>`, swallowing table markup as prose and inflating the character count
(roughly doubling it on a table-heavy manuscript) — which then reads as a
mismatch. Do not reintroduce it.

Verdicts (all major):
  MARKED_ACCEPT_MISMATCH   accepting all revisions does not reproduce --revised
  MARKED_REJECT_MISMATCH   rejecting all revisions does not reproduce --original
  MARKED_NO_REVISIONS      the file carries no tracked changes at all
  MARKED_AUTHOR_MIXED      revisions are attributed to someone other than --author
  MARKED_TABLE_LOSS        the marked file has fewer/more tables than --revised
  MARKED_BASE_TRACKED      --original / --revised themselves carry tracked changes,
                           which makes the round trip ill-defined
  MARKED_BASE_COLOURED     --revised (the clean file) still shows revision colour in
                           its body text: a font colour other than automatic or black,
                           a highlight, or run or paragraph shading, set directly or
                           through a paragraph or character style

CLEAN-FILE COLOUR. Editorial offices return a clean file that still shows red or
highlighted text. The check reads word/document.xml and word/styles.xml only, so
headers, footers, footnotes and comments are out of scope. It resolves each run's
colour, highlight and shading in Word's order (direct formatting, then the
character style chain, then the paragraph style chain, following basedOn). It does
not flag text inside a hyperlink (an element, the result of a field whose first
token is HYPERLINK, or a hyperlink character style matched by ID or name), colour
that comes from a heading, title or outline-level style (Word colours its built-in
headings), shading set on a table cell, or colour values that mean automatic or
black. A dark grey counts as black (every channel at most 0x60, channels within
0x20 of each other), and a clear shading whose fill has every channel at or above
0xF0 counts as no shading: text pasted from a browser carries both and prints as
black on white. A stored hex value is judged as it is; a theme name decides only
when no hex value is stored. A style ID that styles.xml does not define is read as
the default style of its kind. A run that holds only spaces or tabs counts for
highlight and shading, not for font colour; a symbol and a no-break or soft hyphen
count as characters. A run hidden by a direct w:vanish is not judged. Paragraph
shading counts only when a character outside link text remains. An equation run
(m:r) is judged by its direct colour, highlight and shading. Each paragraph owns
only the runs whose nearest paragraph it is, and the Fallback copy of a text box is
not counted. Any other run with visible text counts as body text.

Known limits of the colour check:
  - the styles part is read from word/styles.xml; a package that relocates it
    through the relationships file is read as having no styles
  - inside a paragraph, both branches of an AlternateContent element are read, so a
    Fallback branch that differs from the Choice branch can be reported
  - cached text of a field nested inside another field's instruction is read as
    body text
  - a hyperlink element that wraps a text box does not exempt the text in the box

Usage:
    check_marked_manuscript.py --marked marked.docx \\
        --original R0.docx --revised v8_clean.docx \\
        [--author "Submitting Author"] [--strict] [--out qc/marked.json]

Exit 0 when the round trip holds (or, without --strict, whenever the file could
be read). With --strict, exit 1 if any verdict fires. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

INS, DEL = W + "ins", W + "del"
MOVE_TO, MOVE_FROM = W + "moveTo", W + "moveFrom"
TEXT, DEL_TEXT = W + "t", W + "delText"
TBL = W + "tbl"


def styles_xml(path: Path) -> bytes | None:
    """The style definitions of a .docx, or None when the package has none."""
    try:
        with zipfile.ZipFile(path) as z:
            return z.read("word/styles.xml")
    except KeyError:
        return None


def document_xml(path: Path) -> bytes:
    """The main document part of a .docx (headers/footers are out of scope)."""
    try:
        with zipfile.ZipFile(path) as z:
            return z.read("word/document.xml")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"not a readable .docx: {path} ({exc})")


def _norm(s: str) -> str:
    """Collapse runs of whitespace. Word splits a sentence across runs freely and
    re-splits it when comparing; only the character stream is meaningful."""
    return re.sub(r"\s+", " ", s).strip()


def resolve(root: ET.Element, accept: bool) -> str:
    """Text of a document with every revision accepted (or rejected).

    Walks the tree carrying the revision state of the enclosing elements, so a
    run nested inside `w:ins` / `w:del` / `w:moveTo` / `w:moveFrom` is resolved
    by the region it lives in rather than by its own tag.
    """
    out: list[str] = []

    def visit(el: ET.Element, added: bool, gone: bool) -> None:
        if el.tag in (INS, MOVE_TO):
            added = True
        elif el.tag in (DEL, MOVE_FROM):
            gone = True

        if el.tag == TEXT:
            # Present in the revised text unless it was deleted or moved away.
            # Present in the original text unless it was inserted or moved in.
            if (not gone) if accept else (not added):
                out.append(el.text or "")
        elif el.tag == DEL_TEXT:
            # Deleted/moved-away text: belongs to the original only.
            if not accept:
                out.append(el.text or "")

        for child in el:
            visit(child, added, gone)

    visit(root, False, False)
    return _norm("".join(out))


def plain_text(root: ET.Element) -> str:
    """Text of an ordinary (untracked) document."""
    return _norm("".join(e.text or "" for e in root.iter(TEXT)))


def revision_marks(root: ET.Element) -> dict[str, int]:
    counts = {"ins": 0, "del": 0, "moveTo": 0, "moveFrom": 0}
    for el in root.iter():
        if el.tag == INS:
            counts["ins"] += 1
        elif el.tag == DEL:
            counts["del"] += 1
        elif el.tag == MOVE_TO:
            counts["moveTo"] += 1
        elif el.tag == MOVE_FROM:
            counts["moveFrom"] += 1
    return counts


def revision_authors(root: ET.Element) -> set[str]:
    authors: set[str] = set()
    for el in root.iter():
        if el.tag in (INS, DEL, MOVE_TO, MOVE_FROM):
            a = el.get(W + "author")
            if a:
                authors.add(a)
    return authors


def n_tables(root: ET.Element) -> int:
    return sum(1 for _ in root.iter(TBL))


# Revision colour in the clean file. Each run property is resolved the way Word
# resolves it: the first level that sets it wins.
COLOR, HIGHLIGHT, SHD = W + "color", W + "highlight", W + "shd"
P, R, PPR, RPR = W + "p", W + "r", W + "pPr", W + "rPr"
PSTYLE, RSTYLE, HYPERLINK, FLD_SIMPLE = W + "pStyle", W + "rStyle", W + "hyperlink", W + "fldSimple"
FLD_CHAR, INSTR_TEXT, SYM = W + "fldChar", W + "instrText", W + "sym"
NB_HYPHEN, SOFT_HYPHEN, TAB, VANISH = W + "noBreakHyphen", W + "softHyphen", W + "tab", W + "vanish"
GLYPHS = (SYM, NB_HYPHEN, SOFT_HYPHEN)  # characters without a text element
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
M_R, M_T = M + "r", M + "t"
MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
BLACK = {"auto", "000000"}
# Theme names, used only when no hex value is stored beside them.
BLACK_THEME = {"text1", "text2", "dark1", "dark2"}  # black unless tinted or shaded
LIGHT_THEME = {"background1", "background2", "light1", "light2"}  # a fill that is no fill
NO_FILL = {"auto", "ffffff", "none"}
NO_SHADE = {"clear", "nil"}
# Text pasted from a browser or another editor carries near-black greys and
# near-white fills. They print as plain black on white, so they are not marks.
DARK_MAX, DARK_SPREAD = 0x60, 0x20  # every channel <= 0x60 and max - min <= 0x20
LIGHT_MIN = 0xF0  # every fill channel >= 0xF0


def _rgb(val: str) -> tuple[int, int, int] | None:
    """Channels of a six-hex-digit colour value, or None for anything else."""
    if not re.fullmatch(r"[0-9a-f]{6}", val):
        return None
    return int(val[0:2], 16), int(val[2:4], 16), int(val[4:6], 16)


def _is_black(val: str) -> bool:
    if val in BLACK:
        return True
    rgb = _rgb(val)
    return rgb is not None and max(rgb) <= DARK_MAX and max(rgb) - min(rgb) <= DARK_SPREAD


def _is_no_fill(fill: str) -> bool:
    if fill in NO_FILL:
        return True
    rgb = _rgb(fill)
    return rgb is not None and min(rgb) >= LIGHT_MIN


HEADING_NAME = re.compile(r"^(heading\s*\d*|title|subtitle)$", re.I)
SHOWN = 5  # paragraphs listed in the finding


def _style_table(root: ET.Element | None) -> tuple[dict[str, ET.Element], str | None, str | None]:
    """Styles by id, plus the default paragraph and character style ids."""
    if root is None:
        return {}, None, None
    by_id: dict[str, ET.Element] = {}
    default = {"paragraph": None, "character": None}
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId")
        if not sid:
            continue
        by_id[sid] = st
        kind = st.get(W + "type")
        if st.get(W + "default") in ("1", "true", "on") and kind in default:
            default[kind] = sid
    return by_id, default["paragraph"], default["character"]


def _chain(styles: dict[str, ET.Element], sid: str | None) -> list[ET.Element]:
    """A style and its basedOn ancestors, nearest first (cycle-safe)."""
    out: list[ET.Element] = []
    seen: set[str] = set()
    while sid and sid in styles and sid not in seen:
        seen.add(sid)
        st = styles[sid]
        out.append(st)
        based = st.find(W + "basedOn")
        sid = based.get(W + "val") if based is not None else None
    return out


def _style_labels(st: ET.Element) -> list[str]:
    """A style's display name and its ID (the ID stays English in a localised Word)."""
    name = st.find(W + "name")
    return [(name.get(W + "val") if name is not None else None) or "", st.get(W + "styleId") or ""]


def _outline_level(st: ET.Element) -> bool:
    lvl = st.find(PPR + "/" + W + "outlineLvl")
    return lvl is not None and (lvl.get(W + "val") or "") in {str(i) for i in range(9)}


def _is_heading(chain: list[ET.Element]) -> bool:
    """A heading, title or subtitle style, or a style (or one it is based on) that
    declares an outline level 0 to 8."""
    return any(
        _outline_level(st) or any(HEADING_NAME.match(lb.strip()) for lb in _style_labels(st))
        for st in chain
    )


def _is_hyperlink_style(chain: list[ET.Element]) -> bool:
    return any(
        lb.replace(" ", "").lower() in ("hyperlink", "followedhyperlink")
        for st in chain
        for lb in _style_labels(st)
    )


def _is_hyperlink_instr(instr: str) -> bool:
    """A field is a hyperlink only when the first token of its instruction is HYPERLINK."""
    tokens = instr.split()
    return bool(tokens) and tokens[0].upper() == "HYPERLINK"


def _marks(props: ET.Element | None) -> dict[str, bool | None]:
    """What one properties element sets: True (visible), False (explicitly plain),
    None (does not say)."""
    out: dict[str, bool | None] = {"colour": None, "highlight": None, "shading": None}
    if props is None:
        return out
    # A stored hex value is judged as it is; the theme name decides only without one.
    c = props.find(COLOR)
    if c is not None:
        val = (c.get(W + "val") or "").lower()
        theme = (c.get(W + "themeColor") or "").lower()
        if _rgb(val) is not None:
            out["colour"] = not _is_black(val)
        elif theme:
            plain = c.get(W + "themeTint") is None and c.get(W + "themeShade") is None
            out["colour"] = not (theme in BLACK_THEME and plain)
        else:
            out["colour"] = not _is_black(val or "auto")
    h = props.find(HIGHLIGHT)
    if h is not None:
        out["highlight"] = (h.get(W + "val") or "none").lower() not in ("none", "white")
    s = props.find(SHD)
    if s is not None:
        val = (s.get(W + "val") or "clear").lower()
        fill = (s.get(W + "fill") or "").lower()
        theme = (s.get(W + "themeFill") or "").lower()
        if _rgb(fill) is not None:
            filled = not _is_no_fill(fill)
        elif theme:
            filled = theme not in LIGHT_THEME
        else:
            filled = not _is_no_fill(fill or "auto")
        out["shading"] = val not in NO_SHADE or filled
    return out


def _resolve(levels: list[tuple[ET.Element | None, bool]]) -> list[tuple[str, bool]]:
    """Visible marks of a run as (mark, set by a style). `levels` runs from direct
    formatting outward; the flag says whether that level is a style."""
    marks: list[tuple[str, bool]] = []
    for key in ("colour", "highlight", "shading"):
        for props, is_style in levels:
            v = _marks(props)[key]
            if v is None:
                continue
            if v:
                marks.append((key, is_style))
            break
    return marks


def _add(kinds: list[str], marks: list[tuple[str, bool]]) -> None:
    """Record marks as kinds; a mark set by a style reports as 'style'."""
    for key, is_style in marks:
        kind = "style" if is_style else key
        if kind not in kinds:
            kinds.append(kind)


def coloured_paragraphs(doc: ET.Element, styles_root: ET.Element | None) -> list[dict]:
    """Body paragraphs of a clean file that still show revision colour."""
    styles, p_default, r_default = _style_table(styles_root)
    parents = {c: p for p in doc.iter() for c in p}

    def owner(el: ET.Element) -> ET.Element | None:
        """The nearest enclosing paragraph: a text box's runs belong to its own paragraphs."""
        cur = parents.get(el)
        while cur is not None and cur.tag != P:
            cur = parents.get(cur)
        return cur

    def in_fallback(el: ET.Element) -> bool:
        """Word stores a text box twice; the mc:Fallback copy is not counted."""
        cur = parents.get(el)
        while cur is not None:
            if cur.tag == MC_FALLBACK:
                return True
            cur = parents.get(cur)
        return False

    found: list[dict] = []
    paras = [p for p in doc.iter(P) if not in_fallback(p)]
    for index, para in enumerate(paras, start=1):
        # Text runs and equation runs whose nearest paragraph is this one, in document order.
        runs = [r for r in para.iter() if r.tag in (R, M_R) and owner(r) is para]
        ppr = para.find(PPR)
        ps = ppr.find(PSTYLE) if ppr is not None else None
        # A style ID that styles.xml does not define shows as the default style of its kind.
        p_chain = _chain(styles, _known(styles, ps.get(W + "val") if ps is not None else None, p_default))
        # A heading keeps only marks set by hand: Word's built-in heading styles are coloured.
        heading = _is_heading(p_chain)
        # Paragraph shading: direct pPr, then the paragraph style chain.
        p_levels = [(ppr, False)] + [(st.find(PPR), True) for st in p_chain]
        p_marks = _resolve([lv for lv in p_levels if not (heading and lv[1])])
        run_kinds: list[str] = []
        words: list[str] = []
        visible = False  # any character shows, link text included
        body = False  # a character shows outside link text
        fields: list[dict] = []  # complex fields open in this paragraph, innermost last
        for run in runs:
            rpr = run.find(RPR)
            # (is a glyph, is link text) for each visible element, at its own position
            if run.tag == M_R:
                seen = [(bool((t.text or "").strip()), False) for t in run if t.tag == M_T and t.text]
                texts = [t.text or "" for t in run if t.tag == M_T]
            else:
                seen = _step_fields(run, fields)
                texts = [t.text or "" for t in run if t.tag == TEXT]
            if _hidden(rpr) or not seen:
                continue  # hidden text is neither displayed nor printed
            words.extend(texts)
            visible = visible or any(glyph for glyph, _ in seen)
            if all(linked for _, linked in seen) or _in_hyperlink(run, para, parents):
                continue
            if run.tag == M_R:
                # An equation run has no character style: only its direct marks count.
                levels = [(rpr, False)]
            else:
                rs = rpr.find(RSTYLE) if rpr is not None else None
                r_chain = _chain(styles, _known(styles, rs.get(W + "val") if rs is not None else None, r_default))
                if _is_hyperlink_style(r_chain):
                    continue
                levels = (
                    [(rpr, False)]
                    + [(st.find(RPR), True) for st in r_chain]
                    + [(st.find(RPR), True) for st in p_chain]
                )
            marks = _resolve([lv for lv in levels if not (heading and lv[1])])
            glyph = any(g for g, linked in seen if not linked)
            body = body or glyph
            # A highlight or shading shows on a space or a tab; a font colour does not.
            if not glyph:
                marks = [m for m in marks if m[0] != "colour"]
            _add(run_kinds, marks)
        if not visible:
            continue
        kinds: list[str] = []
        if body:  # paragraph shading behind link text alone is not a body mark
            _add(kinds, p_marks)
        for k in run_kinds:
            if k not in kinds:
                kinds.append(k)
        if kinds:
            text = "".join(words)
            found.append({"paragraph": index, "kinds": kinds, "first_words": " ".join(text.split()[:8])})
    return found


def _known(styles: dict[str, ET.Element], sid: str | None, default: str | None) -> str | None:
    """The named style when styles.xml defines it, else the default style of that kind."""
    return sid if sid in styles else default


def _hidden(rpr: ET.Element | None) -> bool:
    """Hidden text (w:vanish set directly on the run and not switched off)."""
    v = rpr.find(VANISH) if rpr is not None else None
    return v is not None and (v.get(W + "val") or "true").lower() not in ("0", "false", "off")


def _step_fields(run: ET.Element, fields: list[dict]) -> list[tuple[bool, bool]]:
    """Advance the complex-field state through one run, in document order, and return
    (is a glyph, is link text) for each visible element of the run: a text element
    with any characters (a glyph unless it is only whitespace), a symbol or a
    no-break or soft hyphen (glyphs), or a tab (whitespace). Link text
    is the result of a HYPERLINK field at any nesting depth, judged at the element's
    own position, so a field that ends inside the run covers only what precedes it.

    A field is fldChar begin, instrText, fldChar separate, result runs, fldChar end.
    The caller starts a new list for each paragraph, so a field left open at the end
    of a paragraph does not reach the next one."""
    seen: list[tuple[bool, bool]] = []
    for el in run:
        if el.tag == FLD_CHAR:
            kind = el.get(W + "fldCharType")
            if kind == "begin":
                fields.append({"instr": "", "result": False})
            elif kind == "separate" and fields:
                fields[-1]["result"] = True
            elif kind == "end" and fields:
                fields.pop()
        elif el.tag == INSTR_TEXT and fields and not fields[-1]["result"]:
            fields[-1]["instr"] += el.text or ""
        elif (el.tag == TEXT and el.text) or el.tag in GLYPHS or el.tag == TAB:
            linked = any(f["result"] and _is_hyperlink_instr(f["instr"]) for f in fields)
            glyph = el.tag in GLYPHS or (el.tag == TEXT and bool(el.text.strip()))
            seen.append((glyph, linked))
    return seen


def _in_hyperlink(run: ET.Element, para: ET.Element, parents: dict) -> bool:
    cur = run
    while cur is not para and cur in parents:
        cur = parents[cur]
        if cur.tag == HYPERLINK:
            return True
        if cur.tag == FLD_SIMPLE and _is_hyperlink_instr(cur.get(W + "instr") or ""):
            return True
    return False


def first_divergence(a: str, b: str, window: int = 60) -> str:
    """Where two texts first differ, with context — a mismatch must be actionable."""
    i = 0
    for i, (ca, cb) in enumerate(zip(a, b)):
        if ca != cb:
            break
    else:
        i = min(len(a), len(b))
    lo = max(0, i - window)
    return (
        f"first differs at char {i}\n"
        f"      round-trip: ...{a[lo:i + window]!r}\n"
        f"      expected:   ...{b[lo:i + window]!r}"
    )


def check(
    marked: Path, original: Path, revised: Path, author: str | None
) -> tuple[list[dict], dict]:
    m_root = ET.fromstring(document_xml(marked))
    o_root = ET.fromstring(document_xml(original))
    r_root = ET.fromstring(document_xml(revised))

    marks = revision_marks(m_root)
    authors = sorted(revision_authors(m_root))
    tbl_marked, tbl_revised = n_tables(m_root), n_tables(r_root)
    r_styles = styles_xml(revised)
    coloured = coloured_paragraphs(r_root, ET.fromstring(r_styles) if r_styles else None)

    findings: list[dict] = []

    # A baseline that itself carries revisions makes the round trip meaningless:
    # its plain text would contain both the inserted and the deleted wording.
    dirty = [
        name
        for name, root in (("original", o_root), ("revised", r_root))
        if any(revision_marks(root).values())
    ]
    if dirty:
        findings.append(
            {
                "verdict": "MARKED_BASE_TRACKED",
                "severity": "major",
                "detail": (
                    f"{' and '.join(dirty)} still carries tracked changes; accept or "
                    "reject them in Word first — the round trip compares against the "
                    "plain text of these files."
                ),
            }
        )

    if not any(marks.values()):
        findings.append(
            {
                "verdict": "MARKED_NO_REVISIONS",
                "severity": "major",
                "detail": (
                    "no w:ins / w:del / w:moveTo / w:moveFrom in the marked file — "
                    "Compare produced a clean copy, not a marked manuscript."
                ),
            }
        )

    accepted, want_revised = resolve(m_root, accept=True), plain_text(r_root)
    if accepted != want_revised:
        findings.append(
            {
                "verdict": "MARKED_ACCEPT_MISMATCH",
                "severity": "major",
                "detail": (
                    f"accepting every revision yields {len(accepted)} chars, but the "
                    f"revised manuscript has {len(want_revised)}; content was dropped, "
                    f"duplicated, or invented.\n      "
                    + first_divergence(accepted, want_revised)
                ),
            }
        )

    rejected, want_original = resolve(m_root, accept=False), plain_text(o_root)
    if rejected != want_original:
        findings.append(
            {
                "verdict": "MARKED_REJECT_MISMATCH",
                "severity": "major",
                "detail": (
                    f"rejecting every revision yields {len(rejected)} chars, but the "
                    f"original manuscript has {len(want_original)}; the marked file is "
                    f"not a faithful diff of the version the reviewers saw.\n      "
                    + first_divergence(rejected, want_original)
                ),
            }
        )

    if author is not None and authors and set(authors) != {author}:
        findings.append(
            {
                "verdict": "MARKED_AUTHOR_MIXED",
                "severity": "major",
                "detail": (
                    f"revisions are attributed to {authors} — expected only {author!r}. "
                    "Pass the submitting author to Word's Compare (`author name`) rather "
                    "than rewriting w:author afterwards."
                ),
            }
        )

    if tbl_marked != tbl_revised:
        findings.append(
            {
                "verdict": "MARKED_TABLE_LOSS",
                "severity": "major",
                "detail": (
                    f"marked file has {tbl_marked} tables, the revised manuscript has "
                    f"{tbl_revised}; Compare mangled the table structure."
                ),
            }
        )

    if coloured:
        where = "; ".join(
            f"paragraph {c['paragraph']} ({', '.join(c['kinds'])}): {c['first_words']!r}"
            for c in coloured[:SHOWN]
        )
        more = f"; and {len(coloured) - SHOWN} more" if len(coloured) > SHOWN else ""
        findings.append(
            {
                "verdict": "MARKED_BASE_COLOURED",
                "severity": "major",
                "detail": (
                    f"the revised (clean) manuscript shows revision colour in {len(coloured)} "
                    f"body paragraph(s): {where}{more}. Remove the colour, highlight and "
                    "shading in Word (including any set by a style), save the clean file, and rebuild the marked file from it."
                ),
                "paragraphs": coloured,
            }
        )

    summary = {
        "marked": str(marked),
        "original": str(original),
        "revised": str(revised),
        "revision_marks": marks,
        "revision_authors": authors,
        "tables": {"marked": tbl_marked, "revised": tbl_revised},
        "revised_coloured_paragraphs": len(coloured),
        "accept_roundtrip_ok": accepted == want_revised,
        "reject_roundtrip_ok": rejected == want_original,
        "chars": {
            "accepted": len(accepted),
            "revised": len(want_revised),
            "rejected": len(rejected),
            "original": len(want_original),
        },
    }
    return findings, summary


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--marked", required=True, type=Path, help="the tracked-changes docx to verify")
    ap.add_argument(
        "--original", required=True, type=Path, help="baseline: the version the reviewers saw (R0)"
    )
    ap.add_argument("--revised", required=True, type=Path, help="the new clean manuscript")
    ap.add_argument("--author", help="the one name every revision must be attributed to")
    ap.add_argument("--out", type=Path, help="write the JSON audit record here")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any verdict fires")
    a = ap.parse_args()

    for f in (a.marked, a.original, a.revised):
        if not f.is_file():
            raise SystemExit(f"not found: {f}")

    findings, summary = check(a.marked, a.original, a.revised, a.author)

    m = summary["revision_marks"]
    print(
        f"{a.marked.name}: ins {m['ins']}, del {m['del']}, "
        f"moveTo {m['moveTo']}, moveFrom {m['moveFrom']}, "
        f"tables {summary['tables']['marked']}"
    )
    print(f"  {'PASS' if summary['accept_roundtrip_ok'] else 'FAIL'}  accept-all reproduces the revised manuscript")
    print(f"  {'PASS' if summary['reject_roundtrip_ok'] else 'FAIL'}  reject-all reproduces the original manuscript")
    for f in findings:
        print(f"  [{f['severity'].upper()}] {f['verdict']}: {f['detail']}")
    if not findings:
        print("  OK — marked manuscript verified; safe to upload")

    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(
            json.dumps({"detector": "check_marked_manuscript", "summary": summary, "findings": findings}, indent=2) + "\n",
            encoding="utf-8",
        )

    if a.strict and findings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
