#!/usr/bin/env python3
"""Backup slides are not part of the talk, so they are not part of its clock.

Nearly every conference deck carries a backup section — the Q&A slides you do not present
and open only if someone asks. The budget check counted them against the clock, so a
10-minute talk with four backup slides was told to cut, and the honest way to satisfy the
tool was to delete the Q&A preparation. That is the tool being wrong in the one place a
speaker most needs to be prepared.

The clock now stops at the first slide marked "Backup" / "Appendix" / "Q&A" / "백업".
Density and type size still apply past that line — a backup slide is shown *under
questioning*, which is the worst possible moment to find out it is a wall of 11-pt text.

Skips cleanly (exit 0) without python-pptx. Network-free.

    python3 skills/present-paper/tests/test_backup_off_the_clock.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
except ImportError:
    print("python-pptx not installed — SKIP (compile-only)")
    sys.exit(0)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_deck_budget as budget  # noqa: E402

fails: list[str] = []


def deck(headlines, body_words=8, pt=24):
    """One slide per headline: the headline, plus a little body so it counts as content."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for h in headlines:
        s = prs.slides.add_slide(prs.slide_layouts[6])
        for txt, y in ((h, 0.5), (" ".join(["word"] * body_words), 2.5)):
            if not txt:
                continue
            tb = s.shapes.add_textbox(Inches(0.7), Inches(y), Inches(11), Inches(1.2))
            tb.text_frame.text = txt
            tb.text_frame.paragraphs[0].runs[0].font.size = Pt(pt)
    p = Path(tempfile.mkdtemp()) / "d.pptx"
    prs.save(str(p))
    return p


def verdicts(path, minutes=10, archetype="conference_oral"):
    return [f.verdict for f in budget.audit(path, archetype, minutes)]


# --- the boundary itself ------------------------------------------------------------
CASES = [
    (["Backup"], 0),
    (["Backup — Q&A"], 0),
    (["Appendix"], 0),
    (["Q & A"], 0),
    (["백업"], 0),
    # a sentence that merely contains the word is a sentence, not a signpost
    (["Reserved for the appendix of the guideline"], None),
    (["Supplemental oxygen was given to every patient"], None),
    (["58 tells us nothing — four numbers do"], None),
    # the signposts people actually write must stay boundaries -- including a divider whose
    # second word is a section noun (an earlier narrowing of the keyword rule dropped these)
    (["Backup slides"], 0),
    (["Appendix A: sensitivity analyses"], 0),
    (["Supplementary"], 0),
    (["백업 슬라이드"], 0),
    (["Supplementary figures"], 0),
    (["Supplementary analyses"], 0),
    (["Supplementary data"], 0),
    (["Supplementary tables"], 0),
    (["Backup data"], 0),
    (["Backup figures"], 0),
    (["Appendix tables"], 0),
]
for heads, want in CASES:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for h in heads:
        s = prs.slides.add_slide(prs.slide_layouts[6])
        tb = s.shapes.add_textbox(Inches(0.7), Inches(0.5), Inches(11), Inches(1))
        tb.text_frame.text = h
    p = Path(tempfile.mkdtemp()) / "b.pptx"
    prs.save(str(p))
    slides, _n, _w, _h = budget.read_deck(p)
    got = budget.find_backup_boundary(slides)
    if got != want:
        fails.append(f"boundary for {heads[0]!r}: want {want}, got {got}")

# A section divider puts its title AND its subtitle in one text frame. So the shape reads
# "Backup\nQ&A — the four questions this design invites", and a guard that measured the whole
# text threw the boundary away for being ten words long. This is the deck that caught it.
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
s = prs.slides.add_slide(prs.slide_layouts[6])
tb = s.shapes.add_textbox(Inches(1.5), Inches(3.1), Inches(10), Inches(2.5))
tf = tb.text_frame
tf.text = "Backup"
tf.add_paragraph().text = "Q&A — the four questions this design invites"
p = Path(tempfile.mkdtemp()) / "divider.pptx"
prs.save(str(p))
slides, _n, _w, _h = budget.read_deck(p)
if budget.find_backup_boundary(slides) != 0:
    fails.append("a real section divider (title + subtitle in one frame) was not recognised — "
                 "the boundary must be read from the shape's FIRST LINE, not its whole text")


# --- the clock stops there ----------------------------------------------------------
TALK = [f"Finding {i} changed what we do" for i in range(11)]      # 11 presented slides
BACKUP = ["Backup"] + [f"Answer to question {i}" for i in range(6)]  # 7 more, off the clock

# 11 presented slides for a 10-min conference oral: allowed 10, slack to 12.5 -> fits.
if "DECK_OVER_BUDGET" in verdicts(deck(TALK)):
    fails.append("11 presented slides for a 10-min oral should fit (budget 10, +25% slack)")

# The same talk with a backup section must STILL fit -- that is the whole fix.
if "DECK_OVER_BUDGET" in verdicts(deck(TALK + BACKUP)):
    fails.append("backup slides were counted against the clock — the bug this test exists for")

# ...but a genuinely over-long talk must still be caught, backup section or not.
if "DECK_OVER_BUDGET" not in verdicts(deck([f"Point {i} matters here" for i in range(20)] + BACKUP)):
    fails.append("20 presented slides for a 10-min oral must still be caught")


# A real divider worded with a section noun keeps the backup off the clock: 12 talk slides, the
# divider, 8 backup slides, 10-min oral. Every one of these must stay OK.
for head in ("Supplementary figures", "Supplementary analyses", "Supplementary data",
             "Supplementary tables", "Backup data", "Backup figures", "Appendix tables"):
    talk = [f"Point {i} matters here" for i in range(12)] + [head] + \
           [f"Extra {i} matters here" for i in range(8)]
    if "DECK_OVER_BUDGET" in verdicts(deck(talk)):
        fails.append(f"divider {head!r} did not stop the clock (12 + divider + 8 at 10 min)")

# Known limit (SKILL.md): a short finding that opens with a backup word ("Appendix perforation in
# children") still stops the clock. The remedy is --backup-from N, and the CLI must say where the
# clock stopped so the user can see it happened.
talk = [f"Point {i} matters here" for i in range(20)]
talk[1] = "Appendix perforation in children"
r0 = subprocess.run([sys.executable, str(Path(budget.__file__)), str(deck(talk)), "--archetype",
                     "conference_oral", "--minutes", "10"], capture_output=True, text=True)
if "clock: stops at slide 2 (detected divider)" not in r0.stdout:
    fails.append(f"the detected boundary must be printed: {r0.stdout}{r0.stderr}")
r0 = subprocess.run([sys.executable, str(Path(budget.__file__)), str(deck(talk)), "--archetype",
                     "conference_oral", "--minutes", "10", "--backup-from", "20"],
                    capture_output=True, text=True)
if "DECK_OVER_BUDGET" not in r0.stdout:
    fails.append(f"--backup-from 20 must override the mis-detected divider: {r0.stdout}{r0.stderr}")

# An explicit --backup-from overrides detection, and the CLI says where the clock stopped.
SCRIPT = Path(budget.__file__)
long_talk = deck([f"Point {i} matters here" for i in range(20)])
if [f.verdict for f in budget.audit(long_talk, "conference_oral", 10, backup_from=11)
        if f.verdict == "DECK_OVER_BUDGET"]:
    fails.append("--backup-from 11 should leave 10 presented slides, within budget")
r = subprocess.run([sys.executable, str(SCRIPT), str(long_talk), "--archetype", "conference_oral",
                    "--minutes", "10", "--backup-from", "11"], capture_output=True, text=True)
if r.returncode != 0 or "clock: stops at slide 11" not in r.stdout:
    fails.append(f"--backup-from 11: want exit 0 and the boundary printed, got {r.returncode}: "
                 f"{r.stdout}{r.stderr}")
r = subprocess.run([sys.executable, str(SCRIPT), str(long_talk), "--archetype", "conference_oral",
                    "--minutes", "10", "--backup-from", "99"], capture_output=True, text=True)
if r.returncode != 2:
    fails.append(f"--backup-from past the last slide must exit 2, got {r.returncode}")


# --- closing slides are off the clock too ------------------------------------------
# The run of Thank you / Questions / References / Acknowledgements slides that ends the talk is
# off the clock when it holds a Thank you or Questions slide. Each case asserts the slide count.
def clock(path, minutes=10):
    found = budget.audit(path, "conference_oral", minutes)
    slides, _n, _w, _h = budget.read_deck(path)
    at = budget.LAST_BOUNDARY[0]
    return (len(slides) if at is None else at), [f.verdict for f in found]


TWELVE = [f"Finding {i} changed what we do" for i in range(12)]
CLOSING_CASES = [
    ("References then Thank you", TWELVE + ["References", "Thank you"], 12, False),
    ("Thank you then References", TWELVE + ["Thank you", "References"], 12, False),
    ("Questions then References", TWELVE + ["Questions", "References"], 12, False),
    ("closing run before a Backup section",
     TWELVE + ["Thank you", "References", "Backup"] + [f"Answer {i}" for i in range(4)], 12, False),
    ("mid-deck References heading is not a boundary",
     TWELVE[:6] + ["References"] + TWELVE[6:], 13, True),
    ("References alone at the end stays on the clock", TWELVE + ["References"], 13, True),
    # the whole headline must be a closing phrase, not merely start with one of its words
    ("content headline 'Questions remain about generalizability' stays on the clock",
     TWELVE + ["Questions remain about generalizability"], 13, True),
    ("'Reference standard' before Thank you stays on the clock",
     TWELVE[:11] + ["Reference standard", "Thank you"], 12, False),
    ("'Question 3: Which patients benefit?' stays on the clock",
     TWELVE + ["Question 3: Which patients benefit?"], 13, True),
    ("a seven-word 'Thank you for your time and attention' is a close",
     TWELVE + ["Thank you for your time and attention"], 12, False),
]
for name, heads, want_n, want_over in CLOSING_CASES:
    n, v = clock(deck(heads))
    if n != want_n:
        fails.append(f"{name}: want {want_n} presented slides, got {n}")
    if ("DECK_OVER_BUDGET" in v) != want_over:
        fails.append(f"{name}: DECK_OVER_BUDGET {'missing' if want_over else 'raised'} ({v})")

r = subprocess.run([sys.executable, str(SCRIPT), str(deck(TWELVE + ["References", "Thank you"])),
                    "--archetype", "conference_oral", "--minutes", "10"],
                   capture_output=True, text=True)
if "clock: stops at slide 13 (closing slides)" not in r.stdout:
    fails.append(f"the closing boundary must be printed: {r.stdout}{r.stderr}")


# With no title placeholder the headline is the largest type in the upper half, as the
# topic-title check reads it: "Thank you" at 26 pt above contact details at 36 pt is a close.
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
for h in TWELVE:
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    tb = sl.shapes.add_textbox(Inches(0.7), Inches(0.5), Inches(11), Inches(1.2))
    tb.text_frame.text = h
sl = prs.slides.add_slide(prs.slide_layouts[6])
for txt, y, pt in (("Thank you", 0.8, 26), ("Contact: first.last@example.org", 4.5, 36)):
    tb = sl.shapes.add_textbox(Inches(0.7), Inches(y), Inches(11), Inches(1.2))
    tb.text_frame.text = txt
    tb.text_frame.paragraphs[0].runs[0].font.size = Pt(pt)
p_contact = Path(tempfile.mkdtemp()) / "contact.pptx"
prs.save(str(p_contact))
n, _v = clock(p_contact)
if n != 12:
    fails.append(f"Thank you above larger contact text: want 12 presented slides, got {n}")

# The JSON keeps backup_from as the start of the backup section and records the first slide
# off the clock separately: References 13, Thank you 14, Backup 15.
j_out = Path(tempfile.mkdtemp()) / "o.json"
r = subprocess.run([sys.executable, str(SCRIPT),
                    str(deck(TWELVE + ["References", "Thank you", "Backup", "Answer 1"])),
                    "--archetype", "conference_oral", "--minutes", "10", "--json", str(j_out)],
                   capture_output=True, text=True)
import json  # noqa: E402
d = json.loads(j_out.read_text()) if j_out.is_file() else {}
if d.get("backup_from") != 15 or d.get("clock_stops_at") != 13:
    fails.append(f"JSON: want backup_from 15 and clock_stops_at 13, got "
                 f"{d.get('backup_from')} and {d.get('clock_stops_at')} ({r.stderr})")

# --help names the exit contract.
r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True,
                   env={**__import__("os").environ, "COLUMNS": "40"})
flat = " ".join(r.stdout.split())        # argparse wraps to the terminal width
if not all(t in flat for t in ("Exit codes: 0", "1 under --strict", "2 when the deck cannot be opened or")):
    fails.append(f"--help does not name the exit contract: {r.stdout[-300:]}")


# A title placeholder is the headline wherever it sits and however small its type, and a title
# split over two lines (Enter, or the vertical-tab line break PowerPoint writes) reads as one.
def titled_deck(last, top=0.5, pt=None, extra=None):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for h in TWELVE + [last]:
        sl = prs.slides.add_slide(prs.slide_layouts[5])           # Title Only
        t = sl.shapes.title
        t.text_frame.text = h
        if h is last:
            t.left, t.top, t.width, t.height = Inches(0.7), Inches(top), Inches(11), Inches(0.4)
            if pt:
                for para in t.text_frame.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(pt)
            if extra:
                tb = sl.shapes.add_textbox(Inches(0.7), Inches(1.5), Inches(11), Inches(1.2))
                tb.text_frame.text = extra
                tb.text_frame.paragraphs[0].runs[0].font.size = Pt(36)
    p = Path(tempfile.mkdtemp()) / "titled.pptx"
    prs.save(str(p))
    return p


for name, last in (("title 'Thank' / 'you' in two paragraphs", "Thank\nyou"),
                   ("title 'Thank' + line break + 'you'", "Thank\vyou")):
    n, _v = clock(titled_deck(last))
    if n != 12:
        fails.append(f"{name}: want 12 presented slides, got {n}")
n, _v = clock(titled_deck("Thank you", top=0.0, pt=10, extra="Contact: first.last@example.org"))
if n != 12:
    fails.append(f"small 'Thank you' title at the top edge: want 12 presented slides, got {n}")

# References just before a 'Q&A' divider is part of the close: 12 content, References, Q&A.
n, _v = clock(deck(TWELVE + ["References", "Q&A"]))
if n != 12:
    fails.append(f"References before a Q&A divider: want 12 presented slides, got {n}")

# --backup-from N = number of slides + 1 means nothing is backup or closing.
p_ty = deck([f"Finding {i} changed what we do" for i in range(16)] + ["Thank you"])
found = budget.audit(p_ty, "conference_oral", 10, backup_from=18)
over = [f for f in found if f.verdict == "DECK_OVER_BUDGET"]
if budget.LAST_BOUNDARY[0] is not None or budget.LAST_BACKUP[0] is not None:
    fails.append("--backup-from 18 on 17 slides must leave every slide on the clock")
if not over or not over[0].summary.startswith("17 presented slides"):
    fails.append(f"--backup-from 18 on 17 slides: want DECK_OVER_BUDGET for 17 presented slides, "
                 f"got {[f.summary for f in over]}")
p_ty = deck(TWELVE + ["Thank you"])
r = subprocess.run([sys.executable, str(SCRIPT), str(p_ty), "--archetype", "conference_oral",
                    "--minutes", "10", "--backup-from", "14"], capture_output=True, text=True)
if r.returncode != 0 or "nothing is backup or closing" not in r.stdout:
    fails.append(f"--backup-from 14 on 13 slides: want exit 0 and 'nothing is backup or "
                 f"closing', got {r.returncode}: {r.stdout}{r.stderr}")
r = subprocess.run([sys.executable, str(SCRIPT), str(p_ty), "--archetype", "conference_oral",
                    "--minutes", "10", "--backup-from", "15"], capture_output=True, text=True)
if r.returncode != 2:
    fails.append(f"--backup-from 15 on 13 slides must exit 2, got {r.returncode}")

# A deck that cannot be opened (no read permission) exits 2, like one that cannot be parsed.
import os  # noqa: E402
if hasattr(os, "geteuid") and os.geteuid() != 0:
    locked = deck(TWELVE)
    locked.chmod(0)
    r = subprocess.run([sys.executable, str(SCRIPT), str(locked), "--archetype",
                        "conference_oral", "--minutes", "10"], capture_output=True, text=True)
    locked.chmod(0o600)
    if r.returncode != 2:
        fails.append(f"an unopenable deck must exit 2, got {r.returncode}: {r.stderr[-200:]}")


# With no title placeholder the headline shape is read the same way: "Thank" / "you" on two
# lines in the largest text box is a close.
# The first line alone also counts: "Thank you" above a contact line in the same box.
for name, txt in (("two paragraphs", "Thank\nyou"), ("a line break", "Thank\vyou"),
                  ("a contact line under it", "Thank you\nfirst.last@example.org")):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for hd in TWELVE + [txt]:
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        tb = sl.shapes.add_textbox(Inches(0.7), Inches(0.8), Inches(11), Inches(2))
        tb.text_frame.text = hd
        for para in tb.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(40)
    p_tb = Path(tempfile.mkdtemp()) / "tb.pptx"
    prs.save(str(p_tb))
    n, _v = clock(p_tb)
    if n != 12:
        fails.append(f"text-box 'Thank'/'you' over {name}: want 12 presented slides, got {n}")

# Backup detection keeps its own reading of a line break (the break is dropped): a finding
# titled "Appendix" + line break + "perforation ..." is not a divider, and "Q&" + break + "A" is.
for txt, want in (("Appendix\vperforation was confirmed in surgery", None), ("Q&\vA", 0)):
    prs = Presentation()
    s0 = prs.slides.add_slide(prs.slide_layouts[6])
    s0.shapes.add_textbox(Inches(0.7), Inches(0.5), Inches(8), Inches(1)).text_frame.text = txt
    p_b = Path(tempfile.mkdtemp()) / "br.pptx"
    prs.save(str(p_b))
    got = budget.find_backup_boundary(budget.read_deck(p_b)[0])
    if got != want:
        fails.append(f"backup boundary for {txt!r}: want {want}, got {got}")

# A damaged deck whose slide-size element lacks an attribute exits 2, not with a traceback.
import re as _re  # noqa: E402
import zipfile as _zf  # noqa: E402
good = deck(TWELVE)
bad = good.with_name("bad_size.pptx")
with _zf.ZipFile(good) as zi, _zf.ZipFile(bad, "w") as zo:
    for it in zi.infolist():
        data = zi.read(it.filename)
        if it.filename == "ppt/presentation.xml":
            data = _re.sub(rb'(<p:sldSz) cx="\d+"', rb"\1", data)
        zo.writestr(it, data)
r = subprocess.run([sys.executable, str(SCRIPT), str(bad), "--archetype", "conference_oral",
                    "--minutes", "10"], capture_output=True, text=True)
if r.returncode != 2 or "Traceback" in r.stderr:
    fails.append(f"slide size without cx: want exit 2 and no traceback, got {r.returncode}")


# A size set on the paragraph (<a:pPr><a:defRPr sz>) counts when the closing headline is
# picked: "Thank you" at 40 pt set that way is the headline over "Contact" at 16 pt set on
# the run.
from pptx.oxml.ns import qn  # noqa: E402
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
for hd in TWELVE:
    prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(
        Inches(0.7), Inches(0.5), Inches(11), Inches(1)).text_frame.text = hd
sl = prs.slides.add_slide(prs.slide_layouts[6])
tb = sl.shapes.add_textbox(Inches(0.7), Inches(0.8), Inches(11), Inches(1.5))
tb.text_frame.text = "Thank you"
ppr = tb.text_frame.paragraphs[0]._p.get_or_add_pPr()
ppr.append(ppr.makeelement(qn("a:defRPr"), {"sz": "4000"}))
tb = sl.shapes.add_textbox(Inches(0.7), Inches(2.5), Inches(11), Inches(1))
tb.text_frame.text = "Contact"
tb.text_frame.paragraphs[0].runs[0].font.size = Pt(16)
p_para = Path(tempfile.mkdtemp()) / "para_size.pptx"
prs.save(str(p_para))
n, _v = clock(p_para)
if n != 12:
    fails.append(f"'Thank you' sized on its paragraph (40 pt) over 'Contact' (16 pt): want 12 "
                 f"presented slides, got {n}")
# The paragraph size is kept apart from the run sizes the other checks read.
_shape = next(s for s in budget.read_deck(p_para)[0][12] if s.text.strip() == "Thank you")
if (_shape.max_pt, _shape.min_pt, _shape.para_pt) != (0.0, 0.0, 40.0):
    fails.append("paragraph-level size: want max_pt 0, min_pt 0, para_pt 40 on 'Thank you', got "
                 f"{(_shape.max_pt, _shape.min_pt, _shape.para_pt)}")


# --- legibility does NOT stop there -------------------------------------------------
# A dense, tiny backup slide is shown under questioning. It still has to be readable.
dense = deck(TALK + ["Backup"] + ["Answer"], body_words=0)
prs = Presentation(str(dense))
s = prs.slides[-1]
tb = s.shapes.add_textbox(Inches(0.7), Inches(2.5), Inches(11), Inches(4))
tb.text_frame.word_wrap = True
tb.text_frame.text = " ".join(["word"] * 90)              # over the 60-word ceiling
tb.text_frame.paragraphs[0].runs[0].font.size = Pt(9)     # under the 20 pt floor
prs.save(str(dense))
v = verdicts(dense)
if "SLIDE_TOO_DENSE" not in v:
    fails.append("a 90-word backup slide escaped the density check — backups get shown too")
if "TYPE_TOO_SMALL" not in v:
    fails.append("a 9-pt backup slide escaped the type floor — backups get shown too")
if "DECK_OVER_BUDGET" in v:
    fails.append("the backup section was still on the clock")


if fails:
    print("FAIL — backup section")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print(f"PASS — boundary ({len(CASES)} cases), clock stops at backup and closing slides "
      f"({len(CLOSING_CASES)} cases), legibility does not")
