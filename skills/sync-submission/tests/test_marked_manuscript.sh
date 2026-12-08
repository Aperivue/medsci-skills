#!/usr/bin/env bash
# Regression test for skills/sync-submission/scripts/check_marked_manuscript.py — the
# marked (tracked-changes) manuscript round-trip gate.
#
# The fixtures are synthetic OOXML written at run time (stdlib zipfile; no Word, no
# python-docx), so the gate is exercised on the exact revision encodings Word emits:
# w:ins / w:del for edits and w:moveFrom / w:moveTo for relocated content.
#
# The moved-paragraph case is the point of the test. It is a real discriminator: a
# verifier that knows only ins/del reconstructs the *original* as containing the moved
# paragraph twice (once from the moveFrom delText, once from the moveTo run it fails to
# recognise as an insertion) and reports a good file as corrupt. The test asserts both
# halves — the naive resolution fails, the move-aware gate passes.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
V="$REPO_ROOT/skills/sync-submission/scripts/check_marked_manuscript.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0
ck() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    printf '  PASS  %-54s exit=%s\n' "$label" "$actual"
    pass=$((pass + 1))
  else
    printf '  FAIL  %-54s expected=%s actual=%s\n' "$label" "$expected" "$actual"
    fail=$((fail + 1))
  fi
}

# --- fixtures -------------------------------------------------------------------
python3 - "$TMP" <<'PY'
import sys, zipfile
from pathlib import Path

TMP = Path(sys.argv[1])
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
AUTHOR, OTHER = "Submitting Author", "Other Person"
D = 'w:date="2026-07-13T00:00:00Z"'
_id = iter(range(100, 999))

def run(t):        return f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>'
def drun(t):       return f'<w:r><w:delText xml:space="preserve">{t}</w:delText></w:r>'
def ins(t, a=AUTHOR):      return f'<w:ins w:id="{next(_id)}" w:author="{a}" {D}>{run(t)}</w:ins>'
def dele(t, a=AUTHOR):     return f'<w:del w:id="{next(_id)}" w:author="{a}" {D}>{drun(t)}</w:del>'
def move_from(t, a=AUTHOR): return f'<w:moveFrom w:id="{next(_id)}" w:author="{a}" {D}>{drun(t)}</w:moveFrom>'
def move_to(t, a=AUTHOR):   return f'<w:moveTo w:id="{next(_id)}" w:author="{a}" {D}>{run(t)}</w:moveTo>'
def p(*inner):     return "<w:p>" + "".join(inner) + "</w:p>"
def table(t):      return f'<w:tbl><w:tr><w:tc>{p(run(t))}</w:tc></w:tr></w:tbl>'

def docx(name, *blocks):
    body = "".join(blocks)
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           f'<w:document {NS}><w:body>{body}'
           f'<w:sectPr><w:pgMar w:top="1440" w:bottom="1440"/></w:sectPr>'
           f'</w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            '</Relationships>')
    with zipfile.ZipFile(TMP / name, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)

A, B, C = "Alpha. ", "Bravo. ", "Charlie. "
B2 = "Bravo revised. "

# 1) baseline pair for the edit + move cases
docx("original.docx", p(run(A)), p(run(B)), p(run(C)))

# an ordinary edit: Bravo rewritten
docx("revised_edit.docx", p(run(A)), p(run(B2)), p(run(C)))
docx("marked_edit.docx", p(run(A)), p(dele(B), ins(B2)), p(run(C)))

# same edit, but half the revisions attributed to someone else
docx("marked_author.docx", p(run(A)), p(dele(B), ins(B2, OTHER)), p(run(C)))

# Compare dropped a paragraph: Charlie is simply gone from the marked file
docx("marked_dropped.docx", p(run(A)), p(dele(B), ins(B2)))

# a MOVE: Bravo relocated after Charlie. Word encodes this as moveFrom/moveTo,
# NOT as del/ins — the whole reason this gate must be move-aware.
docx("revised_move.docx", p(run(A)), p(run(C)), p(run(B)))
docx("marked_move.docx", p(run(A)), p(move_from(B)), p(run(C)), p(move_to(B)))

# a clean copy of the revised file — no tracked changes at all
docx("marked_clean.docx", p(run(A)), p(run(B2)), p(run(C)))

# 2) table-loss pair: identical text, but Compare flattened the table to a paragraph
CELL = "Cell one "
docx("original_tbl.docx", p(run(A)), table(CELL))
docx("revised_tbl.docx", p(run(B2)), table(CELL))
docx("marked_tbl.docx", p(dele(A), ins(B2)), p(run(CELL)))

# 3) a baseline that itself still carries tracked changes
docx("original_dirty.docx", p(run(A)), p(ins(B)), p(run(C)))
PY

# --- 1) a moved paragraph must PASS (move-aware) ---------------------------------
python3 "$V" --marked "$TMP/marked_move.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_move.docx" --author "Submitting Author" --strict \
  --out "$TMP/move.json" > /dev/null 2>&1
ck "moved paragraph passes the round trip" 0 "$?"

python3 - "$TMP/move.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))["summary"]
m = s["revision_marks"]
assert m["moveTo"] and m["moveFrom"], f"fixture is not a move fixture: {m}"
assert not m["ins"] and not m["del"], f"move must not be encoded as ins/del: {m}"
PY
ck "fixture really encodes a move (moveFrom/moveTo, no ins/del)" 0 "$?"

# ... and the same file must FAIL a naive ins/del-only resolver — otherwise the
# fixture would not discriminate and the move-awareness could silently regress.
python3 - "$TMP/marked_move.docx" "$TMP/original.docx" <<'PY'
import re, sys, xml.etree.ElementTree as ET, zipfile
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
def dom(p): return ET.fromstring(zipfile.ZipFile(p).read("word/document.xml"))
def norm(s): return re.sub(r"\s+", " ", s).strip()

def naive_reject(root):
    """Knows only w:ins / w:del: emits every delText and every w:t outside w:ins.
    The moveTo run is not inside w:ins, so the moved paragraph comes back twice."""
    out, parents = [], {c: p for p in root.iter() for c in p}
    for el in root.iter():
        if el.tag not in (W + "t", W + "delText"):
            continue
        anc, cur = set(), el
        while cur in parents:
            cur = parents[cur]
            anc.add(cur.tag)
        if el.tag == W + "delText" or (W + "ins") not in anc:
            out.append(el.text or "")
    return norm("".join(out))

def plain(root): return norm("".join(e.text or "" for e in root.iter(W + "t")))

got, want = naive_reject(dom(sys.argv[1])), plain(dom(sys.argv[2]))
assert got != want, "naive resolver passed — fixture does not discriminate"
assert got.count("Bravo") == 2, f"expected the naive duplicate, got {got!r}"
PY
ck "naive ins/del-only resolver fails the same file (duplicate)" 0 "$?"

# --- 2) an ordinary edit passes ---------------------------------------------------
python3 "$V" --marked "$TMP/marked_edit.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" --author "Submitting Author" --strict > /dev/null 2>&1
ck "ordinary ins/del edit passes the round trip" 0 "$?"

# --- 3) a dropped paragraph must FAIL ---------------------------------------------
python3 "$V" --marked "$TMP/marked_dropped.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" --strict > /dev/null 2>&1
ck "dropped paragraph fails (--strict)" 1 "$?"

OUT="$(python3 "$V" --marked "$TMP/marked_dropped.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" 2>&1)"
echo "$OUT" | grep -q MARKED_ACCEPT_MISMATCH
ck "dropped paragraph reports MARKED_ACCEPT_MISMATCH" 0 "$?"

ck "drift tolerated without --strict" 0 "$(
  python3 "$V" --marked "$TMP/marked_dropped.docx" --original "$TMP/original.docx" \
    --revised "$TMP/revised_edit.docx" > /dev/null 2>&1; echo $?)"

# --- 4) mixed revision authors ----------------------------------------------------
OUT="$(python3 "$V" --marked "$TMP/marked_author.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" --author "Submitting Author" 2>&1)"
echo "$OUT" | grep -q MARKED_AUTHOR_MIXED
ck "revisions by a second author report MARKED_AUTHOR_MIXED" 0 "$?"

# the same file is clean when no author is asserted (the round trip still holds)
python3 "$V" --marked "$TMP/marked_author.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" --strict > /dev/null 2>&1
ck "author check does not fire when --author is omitted" 0 "$?"

# --- 5) a clean copy is not a marked manuscript -------------------------------------
OUT="$(python3 "$V" --marked "$TMP/marked_clean.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" 2>&1)"
echo "$OUT" | grep -q MARKED_NO_REVISIONS
ck "clean copy reports MARKED_NO_REVISIONS" 0 "$?"

# --- 6) a flattened table (identical text) ------------------------------------------
OUT="$(python3 "$V" --marked "$TMP/marked_tbl.docx" --original "$TMP/original_tbl.docx" \
  --revised "$TMP/revised_tbl.docx" 2>&1)"
echo "$OUT" | grep -q MARKED_TABLE_LOSS
ck "flattened table reports MARKED_TABLE_LOSS" 0 "$?"
echo "$OUT" | grep -q MARKED_ACCEPT_MISMATCH
ck "table loss is isolated (text round trip still holds)" 1 "$?"

# --- 7) a baseline that still carries tracked changes --------------------------------
OUT="$(python3 "$V" --marked "$TMP/marked_edit.docx" --original "$TMP/original_dirty.docx" \
  --revised "$TMP/revised_edit.docx" 2>&1)"
echo "$OUT" | grep -q MARKED_BASE_TRACKED
ck "baseline with live tracked changes reports MARKED_BASE_TRACKED" 0 "$?"

# --- 8) a clean file that still carries revision colour -------------------------------
# Most revised (clean) files below hold the same text as revised_edit.docx, so against
# marked_edit.docx the round trip holds and only the colour check can fire. Files that add a
# table or a text box are run against a matching original and marked file of their own. Each
# negative control is a file whose colour a correct check must ignore; it must also pass
# --strict, which a missing fixture or a crashed run cannot do.
python3 - "$TMP" <<'PY'
import sys, zipfile
from pathlib import Path

TMP = Path(sys.argv[1])
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
A, B2, C = "Alpha. ", "Bravo revised. ", "Charlie. "

def run(t, rpr=""):
    return f'<w:r>{"<w:rPr>" + rpr + "</w:rPr>" if rpr else ""}<w:t xml:space="preserve">{t}</w:t></w:r>'
def p(*inner, ppr=""):
    return f'<w:p>{"<w:pPr>" + ppr + "</w:pPr>" if ppr else ""}' + "".join(inner) + "</w:p>"
def pstyle(sid): return f'<w:pStyle w:val="{sid}"/>'
def rstyle(sid): return f'<w:rStyle w:val="{sid}"/>'
RED = '<w:color w:val="FF0000"/>'

DEFAULT_ATTR = ' w:default="1"'
HL_YELLOW = '<w:highlight w:val="yellow"/>'

def style(kind, sid, name, rpr="", ppr="", based=None, default=False):
    dflt = DEFAULT_ATTR if default else ""
    return (f'<w:style w:type="{kind}" w:styleId="{sid}"{dflt}>'
            f'<w:name w:val="{name}"/>' + (f'<w:basedOn w:val="{based}"/>' if based else "")
            + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "")
            + "</w:style>")

STYLES = "".join([
    style("paragraph", "Normal", "Normal", default=True),
    style("character", "DefaultParagraphFont", "Default Paragraph Font", default=True),
    # colour reaches the text only through basedOn: RevisedText -> RedBase
    style("paragraph", "RedBase", "Red Base", rpr=RED, based="Normal"),
    style("paragraph", "RevisedText", "Revised Text", based="RedBase"),
    style("character", "RedChar", "Red Char", rpr=RED, based="DefaultParagraphFont"),
    style("character", "Hyperlink", "Hyperlink", rpr='<w:color w:val="0563C1"/><w:u w:val="single"/>'),
    style("paragraph", "Heading1", "heading 1", rpr='<w:color w:val="2F5496"/>', based="Normal"),
    style("paragraph", "Title", "Title", rpr='<w:color w:val="2F5496"/>', based="Normal"),
    # a localised display name: recognised by its ID
    style("character", "FollowedHyperlink", "Lien hypertexte visit\u00e9", rpr='<w:color w:val="954F72"/>'),
    # a custom heading: the outline level sits on the style it is based on
    style("paragraph", "OutlineBase", "Outline Base", ppr='<w:outlineLvl w:val="1"/>',
          rpr='<w:color w:val="2F5496"/>', based="Normal"),
    style("paragraph", "ChapterHead", "Chapter Head", based="OutlineBase"),
])

def docx(name, *blocks, extra=None, styles=None):
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           f'<w:document {NS}><w:body>{"".join(blocks)}<w:sectPr/></w:body></w:document>')
    with zipfile.ZipFile(TMP / name, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml",
                   f'<?xml version="1.0" encoding="UTF-8"?><w:styles {NS}>{STYLES if styles is None else styles}</w:styles>')
        for part, xml in (extra or {}).items():
            z.writestr(part, xml)

def body(b2):
    return (p(run(A)), b2, p(run(C)))

# positives: each mark of revision colour on the middle paragraph
docx("col_font.docx", *body(p(run(B2, RED))))
docx("col_highlight.docx", *body(p(run(B2, '<w:highlight w:val="yellow"/>'))))
docx("col_run_shd.docx", *body(p(run(B2, '<w:shd w:val="clear" w:color="auto" w:fill="FFFF00"/>'))))
docx("col_para_shd.docx", *body(p(run(B2), ppr='<w:shd w:val="clear" w:color="auto" w:fill="FFFF00"/>')))
docx("col_pstyle.docx", *body(p(run(B2), ppr=pstyle("RevisedText"))))
docx("col_rstyle.docx", *body(p(run(B2, rstyle("RedChar")))))
# a coloured run in a table cell is still body text
docx("col_in_table.docx", p(run(A)),
     f'<w:tbl><w:tr><w:tc>{p(run(B2, RED))}</w:tc></w:tr></w:tbl>', p(run(C)))
# six coloured paragraphs: the finding lists the first five and counts the rest
docx("col_many.docx", *[p(run(t, RED)) for t in ("One. ", "Two. ", "Three. ", "Four. ", "Five. ", "Six. ")])

# negative controls
docx("nc_hyperlink_el.docx", *body(p(f'<w:hyperlink r:id="rId9">{run(B2, RED)}</w:hyperlink>')))
docx("nc_hyperlink_style.docx", *body(p(run(B2, rstyle("Hyperlink")))))
docx("nc_heading.docx", p(run(A), ppr=pstyle("Heading1")), p(run(B2), ppr=pstyle("Title")), p(run(C)))
def cell(inner): return ('<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="D9D9D9"/>'
                         f'</w:tcPr>{p(inner)}</w:tc></w:tr></w:tbl>')
def ins(t): return f'<w:ins w:id="1" w:author="Submitting Author" w:date="2026-01-01T00:00:00Z">{run(t)}</w:ins>'
def dele(t): return ('<w:del w:id="2" w:author="Submitting Author" w:date="2026-01-01T00:00:00Z">'
                     f'<w:r><w:delText xml:space="preserve">{t}</w:delText></w:r></w:del>')
docx("nc_cell_shd.docx", p(run(A)), cell(run(B2)), p(run(C)))
docx("original_cell.docx", p(run(A)), cell(run("Bravo. ")), p(run(C)))
docx("marked_cell.docx", p(run(A)), cell(dele("Bravo. ") + ins(B2)), p(run(C)))
RED_PART = (f'<?xml version="1.0" encoding="UTF-8"?><w:{{0}} {NS}>'
            f'{p(run("Coloured note. ", RED + HL_YELLOW))}</w:{{0}}>')
docx("nc_other_parts.docx", *body(p(run(B2))), extra={
    "word/header1.xml": RED_PART.format("hdr"), "word/footer1.xml": RED_PART.format("ftr"),
    "word/footnotes.xml": RED_PART.format("footnotes"), "word/comments.xml": RED_PART.format("comments")})
# complex fields: fldChar begin, instrText, fldChar separate, result runs, fldChar end
def fld(kind):     return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'
def instr(t):      return f'<w:r><w:instrText xml:space="preserve">{t}</w:instrText></w:r>'
def field(code, *result, end=True):
    return fld("begin") + instr(code) + fld("separate") + "".join(result) + (fld("end") if end else "")
BLUE = '<w:color w:val="0563C1"/>'
# a linked citation written as a HYPERLINK field, blue result, no Hyperlink style
docx("nc_field_hyperlink.docx", *body(p(field(' HYPERLINK \\l "_ENREF_1" ', run(B2, BLUE)))))
# a citation field (plain result) whose result holds a nested HYPERLINK field (blue result)
docx("nc_field_nested.docx", *body(p(field(" ADDIN CITATION ", run("Bravo "),
     field(' HYPERLINK \\l "_ENREF_2" ', run("revised. ", BLUE))))))
# a REF cross-reference is not a hyperlink: its red result is body text
docx("col_field_ref.docx", *body(p(field(" REF _Ref1 \\h ", run(B2, RED)))))
# a HYPERLINK field left open in paragraph 1 does not cover paragraph 2
docx("col_field_open.docx", p(run(A), field(' HYPERLINK "https://example.org" ', end=False)),
     p(run(B2, RED)), p(run(C)))
# headings: style colour is ignored, a mark set by hand is not
docx("col_heading_hl.docx", *body(p(run(B2, '<w:highlight w:val="yellow"/>'), ppr=pstyle("Heading1"))))
docx("col_heading_colour.docx", *body(p(run(B2, RED), ppr=pstyle("Title"))))
docx("col_heading_shd.docx", *body(p(run(B2), ppr=pstyle("Heading1")
     + '<w:shd w:val="clear" w:color="auto" w:fill="FFFF00"/>')))
# a white highlight is not a visible mark
docx("nc_white_hl.docx", *body(p(run(B2, '<w:highlight w:val="white"/>'))))
# near-black greys (text pasted from a browser) and near-white fills read as plain text
def colour_run(v): return run(B2, f'<w:color w:val="{v}"/>')
def shd(val, fill): return f'<w:shd w:val="{val}" w:color="auto" w:fill="{fill}"/>'
for v in ("222222", "111111", "3C4043"):
    docx(f"nc_grey_{v}.docx", *body(p(colour_run(v))))
docx("nc_fill_FCFCFC.docx", *body(p(run(B2, shd("clear", "FCFCFC")))))
# just past the thresholds: a channel above 0x60, a spread above 0x20, a fill channel below 0xF0
for v in ("002060", "7F7F7F", "C00000"):
    docx(f"col_colour_{v}.docx", *body(p(colour_run(v))))
docx("col_shd_pct15.docx", *body(p(run(B2, shd("pct15", "FFFFFF")))))
docx("col_fill_F2F2EF.docx", *body(p(run(B2, shd("clear", "F2F2EF")))))
# B: only an instruction whose first token is HYPERLINK makes a hyperlink field
def fsimple(code, *inner): return f'<w:fldSimple w:instr="{code}">' + "".join(inner) + "</w:fldSimple>"
docx("col_fldsimple_ref.docx", *body(p(fsimple(" REF HyperlinkTarget \\h ", run(B2, RED)))))
docx("col_field_ref_name.docx", *body(p(field(" REF HyperlinkTarget \\h ", run(B2, RED)))))
docx("nc_fldsimple_hyperlink.docx", *body(p(fsimple(" hyperlink &quot;https://example.org&quot; ", run(B2, BLUE)))))
# C: one red run holds link-result text, the field end, then body text
docx("col_run_mixed.docx", *body(p(fld("begin"), instr(' HYPERLINK \\l "_ENREF_3" '), fld("separate"),
     '<w:r><w:rPr>' + RED + '</w:rPr><w:t xml:space="preserve">Bravo </w:t>'
     '<w:fldChar w:fldCharType="end"/><w:t xml:space="preserve">revised. </w:t></w:r>')))
# D: a stored hex value wins over the theme name; the theme decides only without one
docx("col_theme_tint.docx", *body(p(run(B2, '<w:color w:val="808080" w:themeColor="text1" w:themeTint="80"/>'))))
docx("col_theme_noval_tint.docx", *body(p(run(B2, '<w:color w:themeColor="text1" w:themeTint="80"/>'))))
docx("col_theme_accent.docx", *body(p(run(B2, '<w:color w:themeColor="accent1"/>'))))
docx("col_themefill.docx", *body(p(run(B2, '<w:shd w:val="clear" w:color="auto" w:themeFill="accent2"/>'))))
docx("nc_theme_text1.docx", *body(p(run(B2, '<w:color w:themeColor="text1"/>'))))
docx("nc_themefill_bg.docx", *body(p(run(B2, '<w:shd w:val="clear" w:color="auto" w:themeFill="background1"/>'))))
# F: a text box stored twice (AlternateContent Choice and Fallback) inside an ordinary paragraph
MC = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
def textbox(inner):
    box = f"<w:txbxContent>{inner}</w:txbxContent>"
    return (f'<w:r><mc:AlternateContent {MC}><mc:Choice Requires="wps"><w:drawing>{box}</w:drawing>'
            f'</mc:Choice><mc:Fallback><w:pict>{box}</w:pict></mc:Fallback></mc:AlternateContent></w:r>')
docx("col_textbox.docx", p(run(A), textbox(p(run(B2, RED)))), p(run(C)))
docx("original_textbox.docx", p(run(A), textbox(p(run("Bravo. ")))), p(run(C)))
docx("marked_textbox.docx", p(run(A), textbox(p(dele("Bravo. "), ins(B2)))), p(run(C)))
# G: a highlighted space shows; a red space does not; a red symbol does
docx("col_space_hl.docx", *body(p(run("Bravo"), run(" ", HL_YELLOW), run("revised. "))))
docx("nc_space_colour.docx", *body(p(run("Bravo"), run(" ", RED), run("revised. "))))
docx("col_sym.docx", *body(p(run(B2), '<w:r><w:rPr>' + RED + '</w:rPr><w:sym w:font="Symbol" w:char="F0B7"/></w:r>')))
# H: a hyperlink style with a localised name, and a custom style with an outline level
docx("nc_hyperlink_localname.docx", *body(p(run(B2, rstyle("FollowedHyperlink")))))
docx("nc_outline_heading.docx", *body(p(run(B2), ppr=pstyle("ChapterHead"))))
docx("col_outline_heading_hl.docx", *body(p(run(B2, HL_YELLOW), ppr=pstyle("ChapterHead"))))
# A: a style ID that styles.xml does not define falls back to the default style of its kind
RED_DEFAULTS = "".join([
    style("paragraph", "Normal", "Normal", rpr=RED, default=True),
    style("paragraph", "Plain", "Plain"),
    style("character", "DefaultParagraphFont", "Default Paragraph Font", default=True),
])
RED_CHAR_DEFAULT = "".join([
    style("paragraph", "Normal", "Normal", default=True),
    style("character", "DefaultParagraphFont", "Default Paragraph Font", rpr=RED, default=True),
    style("character", "PlainChar", "Plain Char"),
])
docx("col_dangling_pstyle.docx", p(run(A), ppr=pstyle("Plain")), p(run(B2), ppr=pstyle("Missing")),
     p(run(C), ppr=pstyle("Plain")), styles=RED_DEFAULTS)
docx("col_dangling_rstyle.docx", p(run(A, rstyle("PlainChar"))), p(run(B2, rstyle("Missing"))),
     p(run(C, rstyle("PlainChar"))), styles=RED_CHAR_DEFAULT)
# B: a no-break or soft hyphen is a character; a tab is whitespace
docx("col_nbhyphen.docx", *body(p(run("Bravo"), '<w:r><w:rPr>' + RED + '</w:rPr><w:noBreakHyphen/></w:r>',
     run(" revised. "))))
docx("col_softhyphen.docx", *body(p(run("Bravo"), '<w:r><w:rPr>' + RED + '</w:rPr><w:softHyphen/></w:r>',
     run(" revised. "))))
docx("col_tab_hl.docx", *body(p(run("Bravo "), '<w:r><w:rPr>' + HL_YELLOW + '</w:rPr><w:tab/></w:r>',
     run("revised. "))))
docx("nc_tab_colour.docx", *body(p(run("Bravo "), '<w:r><w:rPr>' + RED + '</w:rPr><w:tab/></w:r>',
     run("revised. "))))
# C: hidden text is not judged; vanish switched off is ordinary text
docx("nc_hidden.docx", *body(p(run(B2, RED + "<w:vanish/>"))))
docx("col_vanish_off.docx", *body(p(run(B2, RED + '<w:vanish w:val="false"/>'))))
# D: paragraph shading on a paragraph whose only text is a link
docx("nc_link_para_shd.docx", *body(p(f'<w:hyperlink r:id="rId9">{run(B2)}</w:hyperlink>',
     ppr='<w:shd w:val="clear" w:color="auto" w:fill="FFFF00"/>')))
# E: a red equation character, in a paragraph of its own
M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
def omath(t, rpr=""):
    return (f'<m:oMath {M_NS}><m:r>{"<w:rPr>" + rpr + "</w:rPr>" if rpr else ""}'
            f'<m:t>{t}</m:t></m:r></m:oMath>')
docx("col_equation.docx", p(run(A)), p(run(B2)), p(omath("x", RED)), p(run(C)))
docx("nc_equation.docx", p(run(A)), p(run(B2)), p(omath("x")), p(run(C)))
# F: a stored hex value wins over the theme name, on inputs where the two readings differ
docx("nc_hex_over_theme_colour.docx", *body(p(run(B2, '<w:color w:val="000000" w:themeColor="accent1"/>'))))
docx("nc_hex_over_theme_fill.docx", *body(p(run(B2, '<w:shd w:val="clear" w:color="auto" w:fill="FFFFFF" w:themeFill="accent2"/>'))))
docx("nc_black.docx", p(run(A, '<w:color w:val="auto"/>')), p(run(B2, '<w:color w:val="000000"/>')),
     p(run(C, '<w:color w:val="000000" w:themeColor="text1"/><w:highlight w:val="none"/>')))
PY

# the unchanged contract: a passing run with no coloured body text prints and exits as before
GOT="$(python3 "$V" --marked "$TMP/marked_edit.docx" --original "$TMP/original.docx" \
  --revised "$TMP/revised_edit.docx" --author "Submitting Author" --strict 2>&1)"; RC=$?
WANT="marked_edit.docx: ins 1, del 1, moveTo 0, moveFrom 0, tables 0
  PASS  accept-all reproduces the revised manuscript
  PASS  reject-all reproduces the original manuscript
  OK — marked manuscript verified; safe to upload"
[ "$GOT" = "$WANT" ] && [ "$RC" -eq 0 ]
ck "passing run without colour prints and exits as before" 0 "$?"

colour() {  # $1 = revised file; prints the gate output, sets RC to the --strict exit code
  OUT="$(python3 "$V" --marked "$TMP/marked_edit.docx" --original "$TMP/original.docx" \
    --revised "$TMP/$1" --strict 2>&1)"; RC=$?
}
for case in "col_font.docx:colour" "col_highlight.docx:highlight" "col_run_shd.docx:shading" \
            "col_para_shd.docx:shading" "col_pstyle.docx:style" "col_rstyle.docx:style" \
            "col_field_ref.docx:colour" "col_field_open.docx:colour" \
            "col_heading_hl.docx:highlight" "col_heading_colour.docx:colour" \
            "col_heading_shd.docx:shading" "col_colour_002060.docx:colour" \
            "col_colour_7F7F7F.docx:colour" "col_colour_C00000.docx:colour" \
            "col_shd_pct15.docx:shading" "col_fill_F2F2EF.docx:shading" \
            "col_fldsimple_ref.docx:colour" "col_field_ref_name.docx:colour" \
            "col_run_mixed.docx:colour" "col_theme_tint.docx:colour" \
            "col_theme_noval_tint.docx:colour" "col_theme_accent.docx:colour" \
            "col_themefill.docx:shading" "col_space_hl.docx:highlight" "col_sym.docx:colour" \
            "col_outline_heading_hl.docx:highlight" "col_dangling_pstyle.docx:style" \
            "col_dangling_rstyle.docx:style" "col_nbhyphen.docx:colour" "col_softhyphen.docx:colour" \
            "col_tab_hl.docx:highlight" "col_vanish_off.docx:colour"; do
  f="${case%%:*}"; kind="${case##*:}"
  colour "$f"
  echo "$OUT" | grep -q "MARKED_BASE_COLOURED: .* 1 body paragraph(s): paragraph 2 ($kind): 'Bravo revised.'"
  ck "$f reports MARKED_BASE_COLOURED ($kind)" 0 "$?"
  ck "$f fails --strict" 1 "$RC"
done

OUT="$(python3 "$V" --marked "$TMP/marked_edit.docx" --original "$TMP/original.docx" \
  --revised "$TMP/col_many.docx" --out "$TMP/many.json" 2>&1)"
echo "$OUT" | grep -q "in 6 body paragraph(s): paragraph 1 (colour): 'One.'.*paragraph 5 (colour): 'Five.'; and 1 more"
ck "six coloured paragraphs: first five listed, one more counted" 0 "$?"
python3 - "$TMP/many.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["summary"]["revised_coloured_paragraphs"] == 6, d["summary"]
f = [x for x in d["findings"] if x["verdict"] == "MARKED_BASE_COLOURED"][0]
assert f["severity"] == "major" and len(f["paragraphs"]) == 6, f
PY
ck "JSON carries the count and every paragraph" 0 "$?"

for f in nc_hyperlink_el.docx nc_hyperlink_style.docx nc_heading.docx nc_other_parts.docx nc_black.docx \
         nc_field_hyperlink.docx nc_field_nested.docx nc_white_hl.docx \
         nc_grey_222222.docx nc_grey_111111.docx nc_grey_3C4043.docx nc_fill_FCFCFC.docx \
         nc_fldsimple_hyperlink.docx nc_theme_text1.docx nc_themefill_bg.docx nc_space_colour.docx \
         nc_hyperlink_localname.docx nc_outline_heading.docx nc_tab_colour.docx nc_hidden.docx \
         nc_link_para_shd.docx nc_equation.docx nc_hex_over_theme_colour.docx nc_hex_over_theme_fill.docx; do
  colour "$f"
  echo "$OUT" | grep -q MARKED_BASE_COLOURED
  ck "$f does not report MARKED_BASE_COLOURED" 1 "$?"
  ck "$f passes --strict" 0 "$RC"
done
# table-cell shading, against an original and a marked file that hold the same table
OUT="$(python3 "$V" --marked "$TMP/marked_cell.docx" --original "$TMP/original_cell.docx" \
  --revised "$TMP/nc_cell_shd.docx" --strict 2>&1)"; RC=$?
echo "$OUT" | grep -q MARKED_BASE_COLOURED
ck "nc_cell_shd.docx does not report MARKED_BASE_COLOURED" 1 "$?"
ck "nc_cell_shd.docx passes --strict" 0 "$RC"

# a red run in a table cell, against the matching table pair: the colour verdict is the only one
OUT="$(python3 "$V" --marked "$TMP/marked_cell.docx" --original "$TMP/original_cell.docx" \
  --revised "$TMP/col_in_table.docx" --strict 2>&1)"; RC=$?
[ "$(echo "$OUT" | grep -c '^  \[')" = 1 ] && \
  echo "$OUT" | grep -q "MARKED_BASE_COLOURED: .* 1 body paragraph(s): paragraph 2 (colour): 'Bravo revised.'"
ck "table-cell red run is the only verdict" 0 "$?"
ck "table-cell red run fails --strict" 1 "$RC"

# an equation character: the paragraph that holds only the equation is reported
colour col_equation.docx
echo "$OUT" | grep -q "MARKED_BASE_COLOURED: .* 1 body paragraph(s): paragraph 3 (colour): 'x'"
ck "red equation character reports MARKED_BASE_COLOURED" 0 "$?"
ck "red equation character fails --strict" 1 "$RC"

# a text box stored twice: its red paragraph is one finding, with its own first words
OUT="$(python3 "$V" --marked "$TMP/marked_textbox.docx" --original "$TMP/original_textbox.docx" \
  --revised "$TMP/col_textbox.docx" 2>&1)"
echo "$OUT" | grep -q "MARKED_BASE_COLOURED: .* 1 body paragraph(s): paragraph 2 (colour): 'Bravo revised.'\. "
ck "text box paragraph reported once, with its own words" 0 "$?"
echo "$OUT" | grep -q "MARKED_ACCEPT_MISMATCH\|MARKED_REJECT_MISMATCH"
ck "text box pair holds the round trip" 1 "$?"

echo "----"
echo "test_marked_manuscript: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
