#!/usr/bin/env python3
"""Demo 4 conference talk, 10 minutes, on the medsci slide template.

    python3 build_deck.py                 # -> demo4_pneumoniamnist_cnn.pptx (pine palette, plain, white layouts)
    python3 build_deck.py --band OUT      # the same slides with the section band, written to OUT

Every number on a slide is read from results/ and qc/ at build time; none is typed in.
Slide text and speaker notes are in English.

Emphasis, one meaning for the whole deck:  [[words]]   = the point of the slide (what to read);
                                           [[2|words]] = what it is set against.
"""
from __future__ import annotations

import argparse
import json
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

FIG = DEMO / "figures"
PALETTE = "pine"

res = json.loads((DEMO / "results" / "results.json").read_text())
cal = json.loads((DEMO / "results" / "calibration.json").read_text())
xai = json.loads((DEMO / "results" / "explainability.json").read_text())
leak = json.loads((DEMO / "qc" / "split_leakage.json").read_text())
hyg = json.loads((DEMO / "qc" / "training_hygiene.json").read_text())

assert leak["summary"]["verdict"] == "OK" and hyg["summary"]["verdict"] == "OK", "the gate slide says both passed"
assert xai["sanity_detail"]["passes"], "the Grad-CAM slide says both sanity checks passed"
assert xai["localization_metric"] == "none", "the limitation slide says there is no localisation metric"

ens = res["ensemble"]
auc_lo, auc_hi = ens["auroc_ci95"]
auroc = res["over_seeds_mean_sd"]["auroc"]
seeds = res["per_seed"]
n_test, prevalence = res["n_test"], res["prevalence"]
parts = leak["partitions"]
ece, brier = cal["ece"], cal["brier"]
sd = xai["sanity_detail"]
n_seeds = len(seeds)
WORDS = {2: "two", 3: "three", 4: "four", 5: "five"}


def f3(value):
    """Three decimals, as the manuscript prints them."""
    return f"{float(value):.3f}"


def r2(value):
    """Two decimals with a true minus sign, as the manuscript prints the correlations."""
    return f"{float(value):.2f}".replace("-", "−")


lo_auc, hi_auc = min(s["auroc"] for s in seeds), max(s["auroc"] for s in seeds)
lo_acc, hi_acc = min(s["accuracy"] for s in seeds), max(s["accuracy"] for s in seeds)
CREDIT = "PneumoniaMNIST images, MedMNIST v2, CC BY 4.0 (Yang et al. 2023)"

GATE_W = [3.0, 6.4, 2.83]                 # inches; the middle column carries the sentence
SEED_W = [3.0, 3.0, 3.0, 3.23]


# (layout, section name, {placeholder idx: text}, options)
SLIDES = [
    ("Cover", None,
     {0: "A reproducibility-gated CNN pipeline, end to end on a public benchmark",
      1: "Presenter", 14: "Department\nInstitution, City, Country",
      13: "MedSci Skills · Demo 4 · tooling demonstration"},
     dict(notes="This is a ten-minute talk. Its claim is not model performance. PneumoniaMNIST is an easy benchmark, and "
                "the results are ordinary by design. The claim is about the pipeline: leakage safety, averaging over "
                "seeds, calibration and rigour in interpretability can be enforced by gates and need not rest on someone "
                "being careful.")),
    ("Disclosure", None, {0: "Disclosures", 1: "None", 13: "None"},
     dict(notes="We have no conflicts of interest and no funding to declare.")),
    ("Result · Table", "Gates",
     {0: "Two gates passed before any model was trained",
      13: "PneumoniaMNIST has no patient grouping, so the split is [[image-level]].",
      14: f"{parts['train']:,} train, {parts['val']} validation and {parts['test']} test images. qc/split_leakage.json, qc/training_hygiene.json"},
     dict(table=[["Gate", "What it checks", "Result"],
                 ["Split leakage", "Train, validation and test sets share no sample", "Passed"],
                 ["Training hygiene", "Seeded RNGs; eval() at inference", "Passed"]],
          widths=GATE_W,
          notes="Two gates ran before training. The first checks for split leakage: it proves by set arithmetic that the "
                "training, validation and test samples do not overlap. The second is a linter that reads the code and "
                "catches unseeded random number generation or a missing eval mode at inference. Both passed. But this "
                "benchmark has no patient grouping, so the proof holds only at the image level. That limit stays on the "
                "slide.")),
    ("Result · Figure", "Results",
     {0: f"Test AUROC was {auroc['mean']:.3f} ± {auroc['sd']:.3f} over {WORDS.get(n_seeds, n_seeds)} seeds",
      14: f"Ensemble AUROC {f3(ens['auroc'])} (95% CI {f3(auc_lo)} to {f3(auc_hi)}), bootstrap {ens['bootstrap_n']:,}. "
          f"n = {n_test}, prevalence {f3(prevalence)}."},
     dict(picture=FIG / "fig2_roc.png", align="ctr",
          notes="We report the mean over three seeds together with the ensemble. The MPS backend is not fully "
                "deterministic, so a number from a single run means little. The figure is the ROC curve of the ensemble, "
                "and the interval comes from bootstrap resampling of the test set. Prevalence is 0.625, so the classes "
                "are imbalanced and we look at AUPRC as well.")),
    ("Result · Table", "Results",
     {0: "AUROC held across seeds; accuracy at 0.5 did not",
      13: f"AUROC spans [[{f3(lo_auc)} to {f3(hi_auc)}]]; accuracy spans [[2|{f3(lo_acc)} to {f3(hi_acc)}]].",
      14: f"Held-out test set, n = {n_test}. Accuracy at threshold 0.5. results/results.json"},
     dict(table=[["Seed", "AUROC", "AUPRC", "Accuracy"]]
          + [[str(s["seed"]), f3(s["auroc"]), f3(s["auprc"]), f3(s["accuracy"])] for s in seeds],
          widths=SEED_W,
          notes="These are the results by seed. AUROC, the measure of discrimination, is almost the same across the three "
                "seeds. Accuracy at the 0.5 threshold varies quite a bit from seed to seed, so a number that depends on a "
                "threshold is hard to trust from one run. That is why we report the mean and standard deviation together.")),
    ("Result · Figure", "Results",
     {0: "High AUROC, yet the probabilities were over-confident",
      14: f"Expected calibration error {f3(ece)}, Brier {f3(brier)}. Temperature scaling was not applied."},
     dict(picture=FIG / "fig3_calibration.png", align="ctr",
          notes="The most valuable output was the one that made the model look worse. Discrimination is good, but the "
                "probabilities are over-confident. In the figure the curve lies below the diagonal. Using this for "
                "decisions would need calibration first, and we state plainly that it was not done here.")),
    ("Result · Figure", "Results",
     {0: f"Grad-CAM passed both sanity checks (r = {r2(sd['mean_pearson_trained_vs_random_model'])}, "
         f"{r2(sd['mean_pearson_trained_vs_permuted_label_model'])})",
      14: f"{CREDIT}."},
     dict(picture=FIG / "fig4_gradcam.png", align="ctr",
          notes="We used two randomisation checks to see whether the saliency really depends on the learned weights and "
                "on the labels. The maps had almost no correlation with those of a random model or of a model trained on "
                "shuffled labels. The top row of the figure is the images and the bottom row the overlaid maps. Passing "
                "these checks is still not evidence that the model is right.")),
    ("Limitations", "Limits",
     {0: "Why this is a demonstration, not a validation",
      13: "No external set", 16: "One small public benchmark; nothing here shows the result travels",
      14: "Image-level split", 17: "The gate proves disjoint images, not disjoint patients",
      15: "Attribution only", 18: f"No lesion masks, so no localisation metric; maps are not proof"},
     dict(notes="There are three limitations. There is no external dataset; the split is at the image level; and there "
                "are no lesion masks, so no localisation metric can be computed and Grad-CAM is attribution, not proof. "
                "External validation is the largest gap.")),
    ("Take-home", "Summary",
     {0: "What to take from this",
      1: ["Two gates passed before any training",
          "[[AUROC]] held; [[2|calibration]] did not",
          "Grad-CAM is attribution, not proof"]},
     dict(notes="To close: two gates passed before training. Discrimination held but calibration did not, and Grad-CAM is "
                "attribution, not proof. Every number on these slides is read from the results files, so when a result "
                "changes, the deck changes with it.")),
]


def build(out, band=False):
    out = Path(out)
    nd.make_deck(out, palette=PALETTE, band=band, force=True)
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
            for col, width in zip(tbl.columns, opt["widths"]):
                col.width = Inches(width)
            for r, row in enumerate(rows[1:], start=1):
                for c, text in enumerate(row):
                    t.set_cell(tbl, r, c, text)
        tf = s.notes_slide.notes_text_frame
        tf.text = opt["notes"]
        nd.set_lang(tf)
    nd.drop_empty_bands(prs)
    prs.save(out)
    t.post_process(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--band", metavar="OUT", help="write the same slides with the section band to OUT")
    a = ap.parse_args()
    print("wrote", build(a.band, band=True) if a.band else build(HERE / "demo4_pneumoniamnist_cnn.pptx"))
