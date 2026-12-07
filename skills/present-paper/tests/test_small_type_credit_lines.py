#!/usr/bin/env python3
"""Small credit lines are information; small body text is TYPE_TOO_SMALL.

Every text run under the type floor used to be one TYPE_TOO_SMALL finding, so a deck whose only
small text was image credits got the same finding as a deck with unreadable body text, and the
finding was waived whole. Credit, source and attribution lines are now listed as information
(SMALL_TYPE_CREDIT) and do not reach TYPE_TOO_SMALL or the exit code. The rule is conservative:
text an audience has to read must never be listed as information, so every line in BODY below
stays a finding.

Each case runs the CLI under --strict and checks the exit code and the normal output line, so a
case that asserts something is absent cannot pass on a run that stopped early.

Skips cleanly (exit 0) without python-pptx. Network-free.

    python3 skills/present-paper/tests/test_small_type_credit_lines.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
except ImportError:
    print("python-pptx not installed, SKIP (compile-only)")
    sys.exit(0)

DET = Path(__file__).resolve().parents[1] / "scripts" / "check_deck_budget.py"
TMP = Path(tempfile.mkdtemp())
MID, FOOTER = 4.5, 6.1   # top edge in inches on a 7.5 in slide; the footer starts at 6.0
fails = []
n_runs = [0]


def build(small_boxes):
    """One slide: a 32 pt headline, a 24 pt body line, and the given small boxes (text, top in
    inches), each set at 12 pt. A "\\n" in the text starts a new paragraph and a "\\v" a manual
    line break inside one."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    s = prs.slides.add_slide(prs.slide_layouts[6])
    for txt, y, pt in (("Ablation halved local recurrence", 0.5, 32),
                       ("Twelve percent against twenty six percent", 2.0, 24)):
        tb = s.shapes.add_textbox(Inches(0.7), Inches(y), Inches(11), Inches(1))
        tb.text_frame.text = txt
        tb.text_frame.paragraphs[0].runs[0].font.size = Pt(pt)
    for txt, y in small_boxes:
        tb = s.shapes.add_textbox(Inches(0.7), Inches(y), Inches(11), Inches(0.4))
        tb.text_frame.text = txt
        for para in tb.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(12)
    n_runs[0] += 1
    p = TMP / f"deck{n_runs[0]}.pptx"
    prs.save(str(p))
    return p


def run(small_boxes):
    p = build(small_boxes)
    out = p.with_suffix(".json")
    r = subprocess.run([sys.executable, str(DET), str(p), "--archetype", "conference_oral",
                        "--minutes", "10", "--strict", "--json", str(out)],
                       capture_output=True, text=True)
    data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    return r, data


def evidence(entries):
    return " | ".join(e for f in entries for e in f["evidence"])


def expect_body(label, boxes, text):
    """The run reports TYPE_TOO_SMALL naming `text`, exits 1 under --strict, lists nothing."""
    r, d = run(boxes)
    if r.returncode != 1 or "finding(s)" not in r.stdout:
        fails.append(f"{label}: want exit 1 and a findings line, got {r.returncode}: {r.stdout!r}")
    found = d.get("findings", [])
    if [f["verdict"] for f in found] != ["TYPE_TOO_SMALL"] or text[:30] not in evidence(found):
        fails.append(f"{label}: want TYPE_TOO_SMALL naming {text[:30]!r}, got {found}")
    if d.get("information") != []:
        fails.append(f"{label}: want no information, got {d.get('information')}")


def expect_credit(label, boxes, text, n_blocks=1):
    """The run is clean (exit 0, OK line, no findings) and the information names `text`."""
    r, d = run(boxes)
    if r.returncode != 0 or "OK: the deck fits" not in r.stdout:
        fails.append(f"{label}: want exit 0 and the OK line, got {r.returncode}: {r.stdout!r}")
    if d.get("findings") != []:
        fails.append(f"{label}: want an empty findings list, got {d.get('findings')}")
    info = d.get("information", [])
    if ([f["verdict"] for f in info] != ["SMALL_TYPE_CREDIT"]
            or not info[0]["summary"].startswith(f"{n_blocks} credit or source text block(s)")
            or text[:30] not in evidence(info)):
        fails.append(f"{label}: want one SMALL_TYPE_CREDIT of {n_blocks} block(s) naming "
                     f"{text[:30]!r}, got {info}")
    if "info SMALL_TYPE_CREDIT" not in r.stdout:
        fails.append(f"{label}: the information was not printed: {r.stdout!r}")


# --- lines an audience has to read: body text, wherever they sit ----------------------------------
BODY = [
    ("Image: axial CT shows a 3 cm enhancing mass in segment 6", MID),
    ("Images: before and after treatment", MID),
    ("Copyright matters when you reuse a figure", MID),
    ("(C) Delayed enhancement marks the lesion", MID),
    ("Kim et al. showed a 12% drop in 2021", FOOTER),
    ("Mortality fell from 12% in 2019: 8 deaths per 100", FOOTER),
    ("Patients enrolled in 2020: 42", FOOTER),
    ("Figure 2. Recurrence fell after treatment (Smith et al., 2020).", FOOTER),
    ("Fig. 2b. Recurrence fell after treatment", FOOTER),
    # a caption or panel label that cites its source is still a caption
    ("Figure 3. Survival by arm (Smith A, Radiology 2020;295:123-130)", FOOTER),
    ("(B) Follow-up CT at 6 months, doi:10.1148/radiol.2020123456", FOOTER),
    ("The source of bleeding was found in nine patients", MID),
    ("Author A, et al. Journal 2020;295:123-130.", MID),   # a reference, but not in the footer
    # a year, a semicolon and a ratio are not a bibliographic tail
    ("Follow-up from 2021;3:1 randomisation", FOOTER),
    ("Dose escalation in 2020; 12: 8 mg", FOOTER),
]
for line, y in BODY:
    expect_body(f"body {line!r}", [(line, y)], line)

# --- credit, source and attribution lines: information ---------------------------------------------
CREDIT = [
    ("Source: Wikimedia Commons", MID),
    ("Image credit: Wikimedia Commons, CC BY-SA 4.0", MID),
    ("© 2020 Radiological Society of North America", MID),
    ("(c) 2020 Radiological Society of North America", MID),
    ("Copyright 2020 Radiological Society of North America", MID),
    ("Fig. 2b · Author, Journal 2024", MID),
    ("Redrawn from Fig. 2b · Author, Journal 2024", MID),
    ("Redrawn from Smith et al., Radiology 2020", MID),
    ("Author A, et al. Journal 2020;295:123-130.", FOOTER),
    ("Author A. Radiology 2020;295(2):e123", FOOTER),
    ("Author A, et al. Radiology. PMID 31234567", FOOTER),
    ("Author A. Radiol Case Rep 2020;1:5-9", FOOTER),   # single-digit pages, as a range
    ("10.1148/radiol.2020123456", MID),          # a bare DOI, away from the footer
    ("doi: 10.1148/radiol.2020123456", MID),
]
for line, y in CREDIT:
    expect_credit(f"credit {line!r}", [(line, y)], line)

# --- several credit boxes, no body text: no finding at all ------------------------------------------
expect_credit("three credit boxes",
              [("Source: hospital registry, 2015 to 2022", MID),
               ("Adapted from Smith et al. Radiology 2020;295:1-9", 5.0),
               ("https://doi.org/10.1148/radiol.2020123456", 5.5)],
              "Source: hospital registry", n_blocks=3)

# --- more credit boxes than a finding prints: the information still names every one ---------------
# (eight boxes on one slide may raise a density finding; the claim here is about the list only)
eight = [(f"Source: registry extract number {k}", 3.2 + 0.42 * k) for k in range(8)]
r, d = run(eight)
info = d.get("information", [])
listed = info[0]["evidence"] if len(info) == 1 else []
if ("OK: the deck fits" not in r.stdout and "finding(s)" not in r.stdout) or len(listed) != 8 or any(
        not any(f"number {k}" in e for e in listed) for k in range(8)):
    fails.append(f"eight credit boxes: want all eight listed, got {r.returncode}: {info}")
if "TYPE_TOO_SMALL" in [f["verdict"] for f in d.get("findings", [])]:
    fails.append(f"eight credit boxes: credit lines reached TYPE_TOO_SMALL: {d.get('findings')}")

# --- body and credit in separate boxes on one slide: the finding names the body only ---------------
r, d = run([("Recurrence was lower in every subgroup we examined", 3.5),
            ("Source: hospital registry, 2015 to 2022", 5.0)])
if r.returncode != 1 or "finding(s)" not in r.stdout:
    fails.append(f"two boxes: want exit 1 and a findings line, got {r.returncode}: {r.stdout!r}")
found = d.get("findings", [])
if [f["verdict"] for f in found] != ["TYPE_TOO_SMALL"]:
    fails.append(f"two boxes: want exactly [TYPE_TOO_SMALL], got {found}")
elif "Recurrence was lower" not in evidence(found) or "Source:" in evidence(found):
    fails.append(f"two boxes: TYPE_TOO_SMALL must name the body only, got {evidence(found)!r}")
if "Source:" not in evidence(d.get("information", [])):
    fails.append(f"two boxes: the credit box is not in the information: {d.get('information')}")

# --- body and credit in ONE box: the box is body text -----------------------------------------------
for sep, how in (("\n", "a paragraph break"), ("\v", "a manual line break")):
    expect_body(f"one box, {how}",
                [(f"Recurrence was lower in every subgroup{sep}Source: hospital registry", MID)],
                "Recurrence was lower")

if fails:
    print("FAIL: small type, body text vs credit lines")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print(f"PASS: small credit lines are information, small body text is TYPE_TOO_SMALL "
      f"({n_runs[0]} decks: {len(BODY)} body lines, {len(CREDIT)} credit lines, mixed boxes)")
