#!/usr/bin/env python3
"""Small credit lines are information; small body text is TYPE_TOO_SMALL.

Every text run under the type floor used to be one TYPE_TOO_SMALL finding, so a deck whose only
small text was image credits got the same finding as a deck with unreadable body text, and the
finding was waived whole. Credit, source and attribution lines are now listed as information
(SMALL_TYPE_CREDIT) and do not reach TYPE_TOO_SMALL or the exit code. The rule is conservative:
a line that only mentions "source" mid-sentence is still body text.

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
fails = []


def build(name, small_boxes):
    """One slide: a 32 pt headline, a 24 pt body line, and the given small boxes (text, top in
    inches), each set at 12 pt."""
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
        tb.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    p = TMP / f"{name}.pptx"
    prs.save(str(p))
    return p


def run(path):
    out = TMP / (path.stem + ".json")
    r = subprocess.run([sys.executable, str(DET), str(path), "--archetype", "conference_oral",
                        "--minutes", "10", "--strict", "--json", str(out)],
                       capture_output=True, text=True)
    data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    return r, data


def texts(entries):
    return " | ".join(entries)


# --- 1. only credit lines are small: no TYPE_TOO_SMALL, the information lists them ----------------
p = build("credits_only", [("Image: Wikimedia Commons, CC BY-SA 4.0", 4.5),
                           ("Adapted from Smith et al. Radiology 2020;295:1-9", 5.0),
                           ("https://doi.org/10.1148/radiol.2020123456", 5.5)])
r, d = run(p)
if r.returncode != 0 or "OK: the deck fits" not in r.stdout:
    fails.append(f"credits only: want exit 0 and the OK line, got {r.returncode}: {r.stdout!r}")
verdicts = [f["verdict"] for f in d.get("findings", [])]
if "TYPE_TOO_SMALL" in verdicts:
    fails.append(f"credits only: TYPE_TOO_SMALL fired on credit lines: {d['findings']}")
info = [f for f in d.get("information", []) if f["verdict"] == "SMALL_TYPE_CREDIT"]
if len(info) != 1 or len(info[0]["evidence"]) != 3:
    fails.append(f"credits only: want one SMALL_TYPE_CREDIT listing 3 lines, got {d.get('information')}")
if "info SMALL_TYPE_CREDIT" not in r.stdout:
    fails.append(f"credits only: the information was not printed: {r.stdout!r}")

# --- 2. small body text and a credit line on one slide: the finding names the body only ----------
p = build("body_and_credit", [("Recurrence was lower in every subgroup we examined", 3.5),
                              ("Source: hospital registry, 2015 to 2022", 5.0)])
r, d = run(p)
if r.returncode != 1 or "finding(s)" not in r.stdout:
    fails.append(f"body + credit: want exit 1 under --strict and a findings line, got "
                 f"{r.returncode}: {r.stdout!r}")
small = [f for f in d.get("findings", []) if f["verdict"] == "TYPE_TOO_SMALL"]
if len(small) != 1:
    fails.append(f"body + credit: want one TYPE_TOO_SMALL, got {d.get('findings')}")
else:
    ev = texts(small[0]["evidence"])
    if "Recurrence was lower" not in ev or "Source:" in ev:
        fails.append(f"body + credit: TYPE_TOO_SMALL must name the body text only, got {ev!r}")
    if not small[0]["summary"].startswith("1 text block"):
        fails.append(f"body + credit: want 1 block counted, got {small[0]['summary']!r}")
info = [f for f in d.get("information", []) if f["verdict"] == "SMALL_TYPE_CREDIT"]
if len(info) != 1 or "Source:" not in texts(info[0]["evidence"]):
    fails.append(f"body + credit: the credit line is not in the information: {d.get('information')}")

# --- 3. "source" mid-sentence is body text --------------------------------------------------------
p = build("source_mid_sentence", [("The source of bleeding was found in nine patients", 5.0)])
r, d = run(p)
if r.returncode != 1 or "finding(s)" not in r.stdout:
    fails.append(f"source mid-sentence: want exit 1 under --strict and a findings line, got "
                 f"{r.returncode}: {r.stdout!r}")
small = [f for f in d.get("findings", []) if f["verdict"] == "TYPE_TOO_SMALL"]
if len(small) != 1 or "source of bleeding" not in texts(small[0]["evidence"]):
    fails.append(f"source mid-sentence: want it under TYPE_TOO_SMALL, got {d.get('findings')}")
if d.get("information"):
    fails.append(f"source mid-sentence: listed as a credit line: {d['information']}")

# --- 4. a reference-style line counts as credit only in the footer --------------------------------
p = build("reference_high", [("Smith et al. Radiology 2020;295:1-9", 3.5)])
r, d = run(p)
if r.returncode != 1 or not [f for f in d.get("findings", []) if f["verdict"] == "TYPE_TOO_SMALL"]:
    fails.append(f"a reference line mid-slide is body text: want TYPE_TOO_SMALL and exit 1, got "
                 f"{r.returncode}: {d.get('findings')}")
p = build("reference_footer", [("Smith et al. Radiology 2020;295:1-9", 6.1)])
r, d = run(p)
if r.returncode != 0 or "OK: the deck fits" not in r.stdout:
    fails.append(f"a reference line in the footer: want exit 0 and the OK line, got "
                 f"{r.returncode}: {r.stdout!r}")
if [f for f in d.get("findings", []) if f["verdict"] == "TYPE_TOO_SMALL"] or not d.get("information"):
    fails.append(f"a reference line in the footer is a credit line: got findings "
                 f"{d.get('findings')}, information {d.get('information')}")

if fails:
    print("FAIL: small type: body text vs credit lines")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print("PASS: small credit lines are information, small body text is TYPE_TOO_SMALL (5 cases)")
