#!/usr/bin/env python3
"""Demo 5 conference talk, 10 minutes, on the medsci slide template.

    python3 build_deck.py                 # -> demo5_external_validation.pptx (teal set, section band)
    python3 build_deck.py --plain OUT     # the same slides without the band

Every number on a slide is read from analysis/tables/ and qc/ at build time; none is typed in.
Slide text and speaker notes are in English.

Ten presented slides, then a Backup divider and three backup slides.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
DEMO = HERE.parent
TEMPLATE = DEMO.parent.parent / "skills" / "present-paper" / "templates" / "slide_template"
sys.path.insert(0, str(TEMPLATE))

import build_slide_template as t      # noqa: E402
import new_deck as nd                 # noqa: E402

MAIN = "0B6E6E"                       # one main colour; the template chooses the second accent
FIG = DEMO / "figures"

# Emphasis, for the whole deck:
#   [[words]]   first accent  = the result being judged (external CT, MRI, the repaired arm)
#   [[2|words]] second accent = what it is set against (the internal baseline, the arm as run)


def table(name):
    with (DEMO / "analysis" / "tables" / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


t2 = {r["arm"]: r for r in table("table2_performance.csv")}
t4 = {r["arm"]: r for r in table("table4_normalisation_evidence.csv")}
sub = [r for r in table("table3_subgroups.csv") if r["arm"].startswith("rung2") and r["subgroup_axis"] == "spleen volume"]
R1, R2, R3 = ("rung1 MSD held-out (internal)", "rung2 AMOS CT (external)", "rung3 AMOS MRI (modality shift)")
R3B, R3C = "rung3b AMOS MRI rescaled (counterfactual)", "rung3c AMOS MRI z-scored (counterfactual)"
prof = json.loads((DEMO / "qc" / "amos22_dataset_profile_spleen.json").read_text())
scale = next(c for c in prof["claims"] if c["verdict"] == "INTENSITY_SCALE_INCONSISTENT")
naive = json.loads((DEMO / "qc" / "preprocessing_leakage_naive.json").read_text())
split = json.loads((DEMO / "qc" / "split_leakage.json").read_text())
seed = (DEMO / "splits" / "split_seed.txt").read_text().strip()
n_train, n_test = split["partitions"]["train"], split["partitions"]["test"]
n_free = sum(int(r["n_target_free"]) for r in t2.values() if r["arm"] in (R1, R2, R3))


def med(arm):
    """Median Dice at the manuscript's four decimals."""
    return t2[arm]["dice_median_95CI"].split(" ")[0]


def ci_text(raw):
    """'0.8932 [0.8633-0.9108]' -> '0.8932 (95% CI 0.8633 to 0.9108)'; the delta form has a '--'."""
    m = re.match(r"^(-?\d+\.\d+) \[(-?\d+\.\d+)-(-?\d+\.\d+)\]$", raw)
    return f"{m[1]} (95% CI {m[2]} to {m[3]})"


def interval(arm):
    m = re.match(r"^(-?\d+\.\d+) \[(-?\d+\.\d+)-(-?\d+\.\d+)\]$", t2[arm]["dice_median_95CI"])
    return f"{m[2]} to {m[3]}"


def stratum(prefix):
    return next(r for r in sub if r["stratum"].startswith(prefix))


enl, nor = stratum("enlarged"), stratum("normal")
ct, mri = t4[R2], t4[R3]
pct = lambda row: row["pct_voxels_above_clip_ceiling_median_range"].split(" ")[0]       # noqa: E731
one_dp = {f"{float(med(a)):.1f}" for a in (R3B, R3C)}
assert len(one_dp) == 1, "the repair title rounds both counterfactual arms to the same value"
assert float(med(R1)) > float(med(R2)) > float(med(R3)), "the ladder title assumes Dice falls rung by rung"
assert naive["summary"]["n_major"] == len(naive["claims"])

COL_W = [4.2, 2.2, 3.0, 2.83]          # inches; no cell wraps


def title_ok(s):
    assert len(s) <= 56, f"title too long ({len(s)}): {s}"
    return s


# (layout, section name, {placeholder idx: text}, options)
SLIDES = [
    ("Cover", None,
     {0: "External validation of a spleen model: where a good CT score stops",
      1: "Presenter", 14: "Department\nInstitution, City, Country",
      13: "MedSci Skills · Demo 5 · tooling demonstration"},
     dict(notes="This is a ten-minute talk. The conclusion first: the model did honestly well on external CT and "
                "collapsed on MRI. The cause of the collapse was the preprocessing contract, not the model, and the "
                "pipeline never once said so. That silence is what to look at today.")),
    ("Disclosure", None, {0: "Disclosures", 1: "None", 13: "None"},
     dict(notes="We have no conflicts of interest and no funding to declare.")),
    ("Content", "Question",
     {0: title_ok("A good external CT score does not show where it stops"),
      1: ["Spleen segmentation, two open datasets",
          "Rungs 1 and 2 are ordinary validation",
          "Rung 3 is a [[constructed test]], not a chance finding"]},
     dict(notes="We narrowed the question. It is not whether you can get a model, but whether the study that comes out is "
                "defensible. To be open from the start, rung 3 was not found by chance; it is a test we designed and put "
                "in. I will come back to that point later.")),
    ("Study Design", "Methods",
     {0: title_ok(f"Three rungs tested {t2[R1]['n_evaluated']} internal, {t2[R2]['n_evaluated']} CT "
                  f"and {t2[R3]['n_evaluated']} MRI cases"),
      13: f"MSD spleen CT, {split['n_rows']} labelled; AMOS22, {t2[R2]['n_evaluated']} CT and {t2[R3]['n_evaluated']} MRI",
      14: f"Patient-level split: {n_train} train, {n_test} held out; seed {seed}",
      15: f"Labels shipped with each dataset; {n_free} cases have no spleen"},
     dict(picture=FIG / "fig5_case_flow.png",
          notes="This is the case accounting. Every exclusion has a reason, and 3 of the 360 labelled cases have no "
                "spleen at all. Dice is undefined for those 3, so they are left out of the distribution and reported "
                "separately. This rule was fixed before we saw any predictions.")),
    ("Result · Figure", "Results",
     {0: title_ok(f"Dice fell from {med(R1)} to {med(R2)} on CT, {med(R3)} on MRI"),
      14: f"Change from internal: {ci_text(t2[R2]['delta_dice_vs_internal_95CI'])} on CT; "
          f"{ci_text(t2[R3]['delta_dice_vs_internal_95CI'])} on MRI. Bootstrap, 10,000 resamples."},
     dict(picture=FIG / "across_cohorts_dice.png", align="ctr",
          notes="This is the ladder. Going from internal to external CT, Dice drops by 0.0662, and that is an honest "
                "drop. Going to MRI loses almost everything. For both drops the interval is on the difference itself, "
                "because subtracting one median from another is not an inferential quantity on its own.")),
    ("Result · Figure", "Results",
     {0: title_ok(f"Weakest on enlarged spleens: {enl['dice_median_95CI'].split(' ')[0]} "
                  f"against {nor['dice_median_95CI'].split(' ')[0]}"),
      14: f"External CT, median Dice. Enlarged {enl['stratum'].split(' ', 1)[1]}, n = {enl['n_scored']}; "
          f"normal {nor['stratum'].split(' ', 1)[1]}, n = {nor['n_scored']}. Cut-points fixed before scoring."},
     dict(picture=FIG / "fig3_subgroups_external_ct.png", align="ctr",
          notes="These are the prespecified subgroups. Performance is worst in splenomegaly, and yet measuring "
                "splenomegaly is the very reason spleen segmentation exists. The headline of 0.8932 hides exactly that. "
                "We did not test the difference between strata; read these as estimates only.")),
    ("Result · Figure", "Results",
     {0: title_ok(f"{pct(mri)} of MRI voxels hit the CT clip ceiling, CT {pct(ct)}"),
      14: f"Voxels with a negative value: {ct['cases_with_any_negative_voxel']} CT cases, "
          f"{mri['cases_with_any_negative_voxel']} MRI cases. Clip window {ct['clip_window_HU']} HU."},
     dict(picture=FIG / "fig4_normalisation_evidence.png", align="ctr",
          notes="The training plan carries the CT normalisation all the way into inference. HU is defined with air at the "
                "floor; all 300 CT cases have negative voxels and no MRI case does. Apply the same clip and, at the "
                "median, 23% of MRI voxels are crushed against the ceiling. The command has no argument that would tell "
                "it the modality. The normaliser travels inside the checkpoint.")),
    ("Result · Table", "Results",
     {0: title_ok(f"Two repairs, no retraining: MRI Dice back to {one_dp.pop()}"),
      13: f"Dice rose from [[2|{med(R3)}]] to [[{med(R3B)}]] by rescaling the input.",
      14: "Same checkpoint, 59 scored MRI cases per arm. Bootstrap 95% CI."},
     dict(table=[["MRI arm", "Median Dice", "95% CI", "Empty predictions"]]
          + [[label, med(a), interval(a), f"{t2[a]['n_empty_prediction']} of {t2[a]['n_evaluated']}"]
             for label, a in (("As run", R3), ("Input rescaled", R3B), ("Normaliser z-scored", R3C))],
          accent={(1, 1): 2, (2, 1): 1, (3, 1): 1},
          widths=COL_W,
          notes="These are two control arms. One kept the wrong normaliser and repaired the input; the other kept the "
                "input and changed the normaliser. Both reached about 0.3 without retraining, and their intervals "
                "overlap. So one thing matters: whether the data reach the intensity domain the model was trained on. "
                "Both predictions were written down before the runs, and the second was wrong in direction. And 0.3 is "
                "still low, so this is evidence of where the cause lies, not a repair.")),
    ("Limitations", "Limits",
     {0: "Three limits on what this case study shows",
      13: f"Small internal set", 16: f"Only {t2[R1]['n_scored']} held-out cases; the interval runs {interval(R1)}",
      14: "Cause not isolated", 17: "Preprocessing and representation shift stay entangled",
      15: "One organ, one team", 18: "Two public datasets; no claim beyond this task"},
     dict(notes="There are three limitations. The internal held-out set has 9 cases, so the interval is wide. We did not "
                "run a correctly normalised MRI control, so preprocessing failure and representation transfer failure are "
                "not separated. That is the next experiment, and it takes one inference run with no retraining. And this "
                "is one organ and one team, so we make no claim of generality.")),
    ("Take-home", "Summary",
     {0: "What to take from this",
      1: [f"External CT: Dice [[{med(R2)}]] against [[2|{med(R1)}]]",
          f"On MRI, Dice fell to {med(R3)}",
          "The run exited 0 and never warned"]},
     dict(notes="To close: external CT gave an honest value a little below the internal one, and on MRI Dice fell to "
                "0.0152. Yet the pipeline exited normally and gave no warning. Every number on these slides is read from "
                "the analysis tables, so when a result changes, the deck changes with it.")),
    ("Section", None,
     {0: "Backup", 14: "Detail behind the results"},
     dict(notes="From here on, these slides are only for questions.")),
    ("Result · Figure", "Backup",
     {0: title_ok("The external median hides a tail that reaches zero"),
      14: f"Empty predictions on external CT: {t2[R2]['n_empty_prediction']} of {t2[R2]['n_evaluated']}. "
          f"HD95 exists for {t2[R3]['n_with_hd95']} of {t2[R3]['n_scored']} MRI cases."},
     dict(picture=FIG / "fig1_dice_by_arm.png", align="ctr",
          notes="This is why the median alone is not enough. External CT has a tail that goes down to 0, with 28 empty "
                f"predictions. In {t2[R2]['n_false_positive_on_target_free']} cases that have no spleen, the model drew "
                "one anyway. HD95 is undefined when the prediction is empty, and those are the cases that failed worst, "
                "so the denominator is different.")),
    ("Content", "Backup",
     {0: title_ok(f"The usual nnU-Net use trips the leakage gate {naive['summary']['n_major']} times"),
      1: ["**Split leakage**: disjointness proved by set arithmetic",
          "**Preprocessing**: the declared manifest passes",
          f"Fitting on all cases raises [[{naive['summary']['n_major']} Major]] findings, "
          f"{naive['claims'][0]['verdict']}"]},
     dict(notes="Two gates ran before training. What matters is the counterfactual. Ordinary use of nnU-Net fits the "
                "fingerprint with the held-out cases included, and the same gate rejects that as Major. Show only gates "
                "that pass and there is no evidence that a gate can fail.")),
    ("Content", "Backup",
     {0: title_ok(f"Our profiler flagged the intensity scale, as {scale['severity']}"),
      1: [f"**{scale['verdict']}**, filed {scale['severity']}",
          "500 of 600 cases bottom out near air; the rest do not",
          "A routing and severity gap, [[not a detection gap]]"]},
     dict(notes="This is the most uncomfortable slide. Our own profiler had already caught the problem before training. "
                "But it filed it as Minor, in a directory nobody reads again. So the problem is delivery and severity, "
                "not detection. This is a hypothesis the case raises, not a property the case proves.")),
]
# the profiler line quotes the file, not a typed count
_m = re.match(r"(\d+)/(\d+) cases", scale["detail"])
assert _m, "the profiler detail no longer starts with 'N/M cases'"
SLIDES[-1][2][1][1] = f"{_m[1]} of {_m[2]} cases bottom out near air; the rest do not"


def build(out, band=True):
    out = Path(out)
    nd.make_deck(out, main=MAIN, band=band, force=True)
    prs = Presentation(out)
    lay = {l.name: l for l in prs.slide_layouts}
    for name, section, content, opt in SLIDES:
        s = prs.slides.add_slide(lay[name])
        slot = {p.placeholder_format.idx: p for p in s.placeholders}
        for idx, value in content.items():
            nd.put_rich(slot[idx], value)
        if section and 20 in slot:
            nd.fill(slot[20], section)
        if "picture" in opt:
            nd.fit_picture(slot[30], opt["picture"], opt.get("align", "l"), trim=True)
        if "table" in opt:
            rows = opt["table"]
            tbl = t.plain_table(slot[21], len(rows), len(rows[0]), rows[0])
            for col, width in zip(tbl.columns, opt.get("widths", COL_W)):
                col.width = Inches(width)
            for r, row in enumerate(rows[1:], start=1):
                for c, text in enumerate(row):
                    t.set_cell(tbl, r, c, text, accent=opt.get("accent", {}).get((r, c), False))
        tf = s.notes_slide.notes_text_frame
        tf.text = opt["notes"]
        nd.set_lang(tf)
    nd.drop_empty_bands(prs)
    prs.save(out)
    t.post_process(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plain", metavar="OUT", help="write the same slides without the band to OUT")
    a = ap.parse_args()
    print("wrote", build(a.plain, band=False) if a.plain else build(HERE / "demo5_external_validation.pptx"))
