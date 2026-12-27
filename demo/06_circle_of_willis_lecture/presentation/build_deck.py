#!/usr/bin/env python3
"""Demo 6 resident lecture, 30 minutes, on the medsci slide template: The Circle of Willis.

    python3 build_deck.py                 # -> demo6_circle_of_willis.pptx (pine palette, section band)

Structure: opening case, roadmap table, three parts with a section slide each, two quizzes, summary table,
take-home, references. Slide text and speaker notes are in English. Every figure is cropped from a
CC BY article (assets/SOURCES.md); the numbers are in the dicts below, each with the article and section it
is quoted from.

Emphasis in this deck: [[...]] (first accent) is the number or phrase to read on the slide; [[2|...]] (second
accent) is what that is set against.
"""
from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parents[2] / "skills" / "present-paper" / "templates" / "slide_template"
sys.path.insert(0, str(TEMPLATE))

import build_slide_template as t      # noqa: E402
import new_deck as nd                 # noqa: E402

FIG = HERE / "figures"
OUT = HERE / "demo6_circle_of_willis.pptx"
PALETTE = "pine"

# Numbers, each with the article and section it is quoted from.
K = {  # Kizilgoz 2022, Sci Rep: 867 adults without cerebrovascular disease, 1.5-T TOF MRA
    "n": 867,                                            # Results, Table 1
    "complete_n": 358, "complete_pct": 41.29,            # Results, Table 1 (entirely complete)
    "partial_pct": 48.09, "incomplete_pct": 10.62,       # Results, Table 1
    "ant_A": 75.78, "ant_G": 16.49, "ant_H": 2.88,       # Results, Table 2 (anterior types A, G, H)
    "post_A": 53.98, "post_D": 16.15, "post_E": 27.57,   # Results, Table 2 (posterior types A, D, E)
    "hypoplasia_mm": 0.8,                                # Methods: a segment under 0.8 mm was called hypoplastic
}
R = {  # Rangus 2022, Int J Stroke: 991 patients with ischaemic stroke or TIA, 3-T TOF MRA
    "n": 991,                                            # Methods/Results, study population
    "fpca_pct": 33.3, "fpca_uni": 25.6, "fpca_bi": 7.7,  # Results, posterior circulation
    "a1_pct": 6.7,                                       # Results, anterior circulation (A1 agenesis or hypoplasia)
    "multi_n": 238, "reclass_n": 20, "reclass_pct": 8.4,  # Results, stroke pattern reclassification
}
W = {"ppta_lo": 0.061, "ppta_hi": 0.6}                    # Wang 2022, Front Neurol (review), Introduction
C = {"acoa_ruptured_lo": 23, "acoa_ruptured_hi": 40}      # Chen 2020, Front Neurol (review), Abstract
Z = {"a1_hypo_pct": 27, "a1_aplasia_pct": 9, "n": 1739}   # Zampakis 2015, Insights Imaging, Results (CTA series)
assert abs(100 * K["complete_n"] / K["n"] - K["complete_pct"]) < 0.01
assert abs(K["complete_pct"] + K["partial_pct"] + K["incomplete_pct"] - 100) < 0.01
assert abs(100 * R["reclass_n"] / R["multi_n"] - R["reclass_pct"]) < 0.05
assert abs(R["fpca_uni"] + R["fpca_bi"] - R["fpca_pct"]) < 0.01

SRC = {  # short credits shown on the slides; full citations on the last slide and in assets/SOURCES.md
    "greggio": "Greggio et al., BMC Med Imaging 2025, Fig 2A (CC BY 4.0), cropped",
    "chen": "Chen et al., Front Neurol 2020, Fig 1A (CC BY 4.0), cropped",
    "kiz3": "Kizilgoz et al., Sci Rep 2022, Fig 3 (CC BY 4.0), classification after Chen et al. 2004",
    "kiz4": "Kizilgoz et al., Sci Rep 2022, Fig 4 (CC BY 4.0), classification after Chen et al. 2004",
    "kiz4b": "Schematic: Kizilgoz et al., Sci Rep 2022, Fig 4 (CC BY 4.0), cropped, classification after Chen et al. 2004. "
             "Numbers: Rangus et al., Int J Stroke 2022",
    "kiz5": "Kizilgoz et al., Sci Rep 2022, Fig 5 (CC BY 4.0), cropped",
    "rangus1": "Rangus et al., Int J Stroke 2022, Fig 1 (CC BY 4.0), cropped",
    "rangus2": "Rangus et al., Int J Stroke 2022, Fig 2 (CC BY 4.0), cropped",
    "wang": "Wang and Yu, Front Neurol 2022, Fig 1A (CC BY 4.0), cropped",
    "liu": "Liu et al., Neurol Sci 2021, Fig 1 (CC BY 4.0)",
    "zam": "Image and A1 finding: Zampakis et al., Insights Imaging 2015, Fig 6 (CC BY 4.0). 23% to 40%: Chen et al., Front Neurol 2020",
}
REFS = [  # short form; full citations are in assets/SOURCES.md
    "Kizilgoz V, et al. Sci Rep 2022;12:17611",
    "Rangus I, et al. Int J Stroke 2022;17:770-776",
    "Greggio J, et al. BMC Med Imaging 2025;25:33",
    "Chen J, et al. Front Neurol 2020;11:1020",
    "Wang Y, Yu J. Front Neurol 2022;13:928608",
    "Zampakis P, et al. Insights Imaging 2015;6:33-42",
    "Liu Y, et al. Neurol Sci 2021;42:5335-5342",
]

P1, P2, P3 = "The normal ring", "Variants", "Why it matters"

# (layout, section name, {placeholder idx: text}, options)
# options: notes, pics={idx: file} (crop to fill the slot), fit={idx: file} (whole picture), source (credit line),
# table (rows), answer (idx of the Quiz answer that appears on click)
SLIDES = [
    ("Cover", None,
     {0: "The Circle of Willis", 1: "Presenter", 13: "Example lecture · anatomy and variants",
      14: "Department\nInstitution, City, Country"},
     dict(notes="Hello. Today we look at the circle of Willis in this order: the normal anatomy, the variants, and what "
                "the variants change in the clinic.")),

    ("Imaging · DSA Pair", None,
     {0: "Infarcts in three territories at once: three embolic sources, or one?", 20: "Opening case",
      40: "DWI: left PCA and ACA territories", 41: "DWI: left MCA territory"},
     dict(pics={30: "rangus1_a.png", 31: "rangus1_b.png"}, source=SRC["rangus1"],
          notes="We start with a case. This is the DWI of a patient with acute infarction.\n\n"
                "The left image shows lesions in the left PCA and ACA territories, and the right image shows lesions in "
                "the left MCA territory. These are infarcts in three vascular territories at the same time.\n\n"
                "Infarcts across several territories usually make us think first of a proximal embolic source, such as "
                "the heart or the aorta. We come back to the answer for this patient later in the lecture.")),

    ("Table", "Roadmap",
     {0: "Three parts: the ring, its variants, what the variants change"},
     dict(table=[["Part", "What to know", "Why it matters"],
                 [P1, "A1, AComA, PComA and P1 around the two carotid ends and the basilar tip",
                  "The route between the three inflows"],
                 [P2, "Small or absent segments; fetal-type PCA", f"A ring with no variant: {K['complete_pct']:.0f}%"],
                 [P3, "Infarct territory, collateral flow, aneurysm sites", "Stroke pattern and treatment planning"]],
          widths=[2.6, 5.4, 4.2],
          notes="There are three parts today. First we look at the segments that make up the normal ring, then at which "
                "variants occur and how often, and last at what those variants change in reading infarcts and in "
                "aneurysms.")),

    ("Section", None, {13: "01", 0: P1, 14: "AComA, A1, PComA and P1"},
     dict(notes="Part one, the normal anatomy.")),

    ("Imaging · Full Center", None,
     {0: "Seven segments close the ring", 40: "AComA, two A1, two PComA, two P1",
      41: "The MCA is not part of the ring"},
     dict(pics={30: "greggio_vr.png"}, source=SRC["greggio"],
          notes="This is a volume rendering of a TOF MRA, seen from above.\n\n"
                "At the front, the two A1 segments are joined by the anterior communicating artery. At the back, the two "
                "P1 segments arise from the tip of the basilar artery and connect to the ICAs through the posterior "
                "communicating arteries.\n\n"
                "The segments that make up the ring are one AComA, two A1, two PComA and two P1, seven in all. The MCA is "
                "a branch that continues directly from the ICA, so it is not part of the ring.")),

    ("Lessons", P1,
     {0: "The same ring seen directly",
      1: ["1 AComA · 2 A2 · 3 A1", "4 MCA · 5 ICA · 6 basilar artery", "Here the right A1 is the smaller one"]},
     dict(pics={30: "chen_specimen_a.png"}, source=SRC["chen"],
          notes="Here is the same structure in a photograph of real vessels. Number 1 is the AComA, 2 the A2, 3 the A1, 4 "
                "the MCA, 5 the ICA and 6 the basilar artery.\n\n"
                "In this photograph the right A1 is thinner than the left. Even a picture chosen to show the normal "
                "anatomy already contains a variant. That is the subject of the next part.")),

    ("Section", None, {13: "02", 0: P2, 14: "How often, and which segments"},
     dict(notes="Part two, the variants.")),

    ("Key Finding", P2,
     {0: "On MRA, a ring with no variant was the minority",
      13: f"{K['complete_pct']:.0f}%", 14: "had every segment present and normal in size",
      15: f"{K['complete_n']} of {K['n']} adults without cerebrovascular disease · 1.5-T TOF MRA · "
          f"Kizilgoz et al. 2022; a segment under {K['hypoplasia_mm']} mm counted as hypoplastic"},
     dict(notes=f"This study looked at the TOF MRA of {K['n']} adults with no history of cerebrovascular disease at one "
                "hospital in Türkiye.\n\nA ring with every segment present and normal in calibre was found in "
                f"{K['complete_pct']:.0f} percent. The rest had a variant in the anterior part, the posterior part or "
                f"both.\n\nThis study counted a diameter under {K['hypoplasia_mm']} millimetres as hypoplasia. The numbers "
                "differ between studies with the criterion and the imaging method. The point to remember is that fewer "
                "than half have the ring drawn in textbooks.")),

    ("Result · Figure", P2,
     {0: f"Anterior part: a small or absent AComA was the most common variant ({K['ant_G']:.0f}%)"},
     dict(fit={30: "kiz_anterior.png"},
          source=f"Type A normal {K['ant_A']:.1f}% · G small or absent AComA {K['ant_G']:.1f}% · "
                 f"H small or absent A1 {K['ant_H']:.1f}%. " + SRC["kiz3"],
          notes="This diagram shows ten types of anterior variant. A is normal, and three out of four people fall there.\n\n"
                "The next most common is G in the lower row, a small or absent AComA. In H, one A1 is small or absent and "
                "the opposite ACA gives off both A2 segments.\n\n"
                "The other types are rare, each 2 percent or less.")),

    ("Result · Figure", P2,
     {0: "Posterior part: nearly half had a variant, most often an absent PComA"},
     dict(fit={30: "kiz_posterior.png"},
          source=f"Type A normal {K['post_A']:.1f}% · E both PComAs absent {K['post_E']:.1f}% · "
                 f"D one PComA absent {K['post_D']:.1f}%. " + SRC["kiz4"],
          notes="Variants are more common in the posterior part. The normal type, A, is a little over half.\n\n"
                "The most common variant is E, where neither PComA is seen, and next is D, where one is not seen. In "
                "these, the anterior and posterior circulations are not joined through the ring.\n\n"
                "B and C in the upper row are fetal-type PCA. They were uncommon in this study but matter clinically, so "
                "we look at them separately.")),

    ("Imaging · DSA Pair", None,
     {0: "The two absences to look for on MRA", 20: P2, 40: "Absent left A1", 41: "Both PComAs absent"},
     dict(pics={30: "kiz_mra_absent_a1.png", 31: "kiz_mra_absent_pcoms.png"}, source=SRC["kiz5"],
          notes="These are real MRAs. In the left image the left A1 is not seen, and the ACA coming up from the right ICA "
                "fills both A2 segments.\n\n"
                "In the right image neither PComA is seen. These are types H and E from the diagrams we just saw.\n\n"
                "When you read an MRA, make it a fixed step to check that A1 and PComA are present on both sides.")),

    ("Lessons", P2,
     {0: "Fetal-type PCA: the PComA is larger than P1",
      1: ["The PCA fills from the ICA",
          f"Seen in [[{R['fpca_pct']:.0f}%]] of {R['n']} stroke patients",
          f"One side {R['fpca_uni']}%, both sides {R['fpca_bi']}%"]},
     dict(pics={30: "kiz_fetal_b.png"}, source=SRC["kiz4b"],
          notes="In fetal-type PCA, the PComA is larger than P1. The PCA then receives its flow from the ICA, not from "
                f"the basilar artery.\n\nIn a Berlin stroke cohort of {R['n']} patients it was seen in about one in three, "
                "and one-sided cases were more common than two-sided ones.\n\nIt is a common variant, and it matters "
                "because it changes which vessel is responsible for an infarct in the PCA territory.")),

    ("Imaging · Case", None,
     {0: "Persistent trigeminal artery: a carotid-basilar link outside the ring", 20: P2,
      1: ["From the cavernous ICA to the basilar artery, between AICA and SCA",
          f"Reported in {W['ppta_lo']}% to {W['ppta_hi']}%",
          "The proximal basilar and vertebral arteries may be small"]},
     dict(pics={30: "wang_ppta_a.png"}, source=SRC["wang"],
          notes="There are also vessels that join the anterior and posterior circulations outside the ring. The most "
                "common is the persistent trigeminal artery.\n\n"
                "The asterisk marks it. It leaves the cavernous ICA and enters the basilar artery between the AICA and "
                "the SCA.\n\n"
                "It is a rare variant, but when it is present the proximal basilar artery and the vertebral arteries can "
                "be small. Take care not to misread that as stenosis.")),

    ("Imaging · Quiz", None,
     {0: "Quiz 1", 1: ["TOF MRA, seen from above", "Which segment of the ring is missing?"],
      50: "The right PComA. The left PComA and both A1s are present"},
     dict(pics={30: "kiz_mra_absent_rpcom.png"}, source=SRC["kiz5"], answer=50,
          notes="Here is a quiz. This is a TOF MRA seen from above. Find the segment that is missing from the ring.\n\n"
                "(Click) The right PComA is not seen. The left PComA and both A1 segments are present.")),

    ("Section", None, {13: "03", 0: P3, 14: "Territory, collateral flow, aneurysm"},
     dict(notes="Part three, what the variants change in the clinic.")),

    ("Imaging · 1×3", None,
     {0: "One territory after all: a left fetal PCA puts all three under the left ICA", 20: P3,
      40: "DWI: PCA and ACA", 41: "DWI: MCA", 42: "MRA: left fetal PCA (arrow)",
      1: f"{R['reclass_n']} of {R['multi_n']} multi-territory patterns ({R['reclass_pct']}%) became one territory "
         "once the variant was read"},
     dict(pics={30: "rangus1_a.png", 31: "rangus1_b.png", 32: "rangus1_c.png"}, source=SRC["rangus1"],
          notes="Back to the first case. The third image is this patient's MRA. The arrow marks the left fetal-type PCA.\n\n"
                "Because the left PCA arises from the ICA, the lesions in the PCA, ACA and MCA territories all lie in the "
                "supply of one vessel, the left ICA. The embolic source should be sought on the left carotid side, not in "
                f"three places.\n\nIn this cohort, {R['reclass_n']} of the {R['multi_n']} patients classified as having "
                "multi-territory infarcts became single-territory once the variant was taken into account. All of them "
                "had a fetal-type PCA.")),

    ("Imaging · Case", None,
     {0: "With both carotids narrowed, the AComA is the route between the two sides", 20: P3,
      1: ["Severe left ICA stenosis (1)", "AComA present (2)", "Right ICA nearly occluded (3)"]},
     dict(fit={30: "liu_fig1.png"}, source=SRC["liu"],
          notes="This is collateral flow. The patient has disease in both carotid arteries. Arrow 1 is a severe stenosis "
                "of the left ICA, and arrow 3 is the nearly occluded right ICA.\n\n"
                "Arrow 2 is the AComA. This vessel is the route by which flow from one ICA crosses to the opposite "
                "hemisphere. Without the AComA or an A1, that route does not exist.\n\n"
                "When you read the images of a patient with carotid disease, also write down which segments of the ring "
                "are present.")),

    ("Lessons", P3,
     {0: "Unequal A1s: look at the AComA for an aneurysm",
      1: [f"AComA: {C['acoa_ruptured_lo']}% to {C['acoa_ruptured_hi']}% of ruptured intracranial aneurysms",
          "Most AComA aneurysm patients had a small A1 (one CTA series)",
          "With one A1 absent, both A2s depend on the other side"]},
     dict(pics={30: "zampakis_fig6.png"}, source=SRC["zam"],
          notes="The last topic is aneurysm. The AComA is known as the most common site of ruptured aneurysms.\n\n"
                "In one CTA study, most patients with an AComA aneurysm had a small A1 on one side. The authors noted "
                "that whether this causes the aneurysm is not established. In this CTA too, the white arrow marks the "
                "small right A1, and the patient had an AComA aneurysm.\n\n"
                "It also matters for treatment planning. When one A1 is absent, both A2 segments depend on the single "
                "opposite A1.")),

    ("Table", None,
     {0: "Summary by part"},
     dict(table=[["Part", "Remember"],
                 [P1, "Seven segments: AComA, two A1, two PComA, two P1"],
                 [P2, f"No variant in {K['complete_pct']:.0f}%; AComA and PComA are most often small or absent; "
                      f"fetal PCA in a third of stroke patients"],
                 [P3, "Read the vessels before naming the infarct territory; unequal A1s point to the AComA"]],
          widths=[2.6, 9.6],
          notes="The three rows of this table are today's three parts.")),

    ("Imaging · Quiz", None,
     {0: "Quiz 2", 1: ["DWI showed infarcts in the left thalamus, the pons and the cerebellum", "One territory, or two?"],
      50: "Two. Both PCAs are fetal-type (arrows), so the thalamus is supplied from the ICA"},
     dict(pics={30: "rangus2_c.png"}, source=SRC["rangus2"], answer=50,
          notes="This is the second quiz. It is the MRA of a patient whose DWI showed infarcts in the left thalamus, the "
                "pons and the cerebellum. Is this one territory or two?\n\n"
                "(Click) Two. As the arrows show, both PCAs are fetal-type, so the thalamus is supplied from the ICA, and "
                "the pons and cerebellum from the vertebrobasilar system.")),

    ("Take-home", "Summary",
     {0: "Three things to remember",
      1: [f"A textbook ring is the exception: [[{K['complete_pct']:.0f}%]] on MRA",
          "Name the missing segment: AComA, A1, PComA or P1",
          "Read the vessels before naming the [[2|infarct territory]]"]},
     dict(notes="There are three things to remember. Fewer than half of people have the ring drawn in textbooks. When you "
                "read an MRA or CTA, write down the name of the missing segment. And decide the vascular territory of an "
                "infarct after looking at the vessels. Thank you.")),

    ("Content", "References",
     {0: "Figures: seven open-access articles, all CC BY 4.0", 1: REFS},
     dict(notes="All the figures come from open-access articles under CC BY, and the source is given on each slide.")),
]


def build(out):
    out = Path(out)
    nd.make_deck(out, palette=PALETTE, band=True, force=True)
    prs = Presentation(out)
    lay = {l.name: l for l in prs.slide_layouts}
    for name, section, content, opt in SLIDES:
        s = prs.slides.add_slide(lay[name])
        slot = {p.placeholder_format.idx: p for p in s.placeholders}
        for idx, value in content.items():
            nd.put_rich(slot[idx], value)
        if section and 20 in slot:
            nd.fill(slot[20], section)
        for idx, f in opt.get("pics", {}).items():
            slot[idx].insert_picture(str(FIG / f))              # square slot, crops to fill: for CT/MR/DSA frames
        dark = name.startswith("Imaging")
        for idx, f in opt.get("fit", {}).items():
            nd.fit_picture(slot[idx], FIG / f, align="ctr" if dark else "l")   # whole figure, not cropped
        if "table" in opt:
            rows = opt["table"]
            tbl = t.plain_table(slot[21], len(rows), len(rows[0]), rows[0], size=20, row_h=1.05)
            tbl.rows[0].height = Inches(0.5)             # the header is one line; the body rows hold two
            for r in range(1, len(rows)):
                for c in range(len(rows[0])):
                    t.set_cell(tbl, r, c, rows[r][c], size=20, bold=(c == 0))
            for col, width in zip(tbl.columns, opt["widths"]):
                col.width = Inches(width)
        if "source" in opt:
            nd.credit(s, opt["source"])
        if "answer" in opt:
            nd.appear_on_click(s, [slot[opt["answer"]]])
        tf = s.notes_slide.notes_text_frame
        tf.text = opt["notes"]
        nd.set_lang(tf)
    nd.drop_empty_bands(prs)
    prs.save(out)
    t.post_process(out)
    return out


if __name__ == "__main__":
    print("wrote", build(OUT))
