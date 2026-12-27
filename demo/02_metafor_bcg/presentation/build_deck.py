#!/usr/bin/env python3
"""Demo 2 conference talk, 10 minutes, on the medsci slide template.

    python3 build_deck.py                 # -> demo2_bcg_meta_analysis.pptx (mono palette, plain: no section band)
    python3 build_deck.py --band OUT      # the same slides with the section band, written to OUT

Every number on a slide is read from analysis/tables/ at build time; none is typed in.
Slide text and speaker notes are in English.

Emphasis in this deck, one meaning each for the whole deck:
    [[words]]    first accent  = the point of the slide
    [[2|words]]  second accent = what that point is set against
"""
from __future__ import annotations

import argparse
import csv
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

TABLES = DEMO / "analysis" / "tables"
FIGURES = DEMO / "analysis" / "figures"
PALETTE = "mono"

m = {r["metric"]: r["value"] for r in csv.DictReader((TABLES / "meta_results.csv").open())}
per_study = list(csv.DictReader((TABLES / "per_study_escalc.csv").open()))
loo = list(csv.DictReader((TABLES / "leave_one_out.csv").open()))

k = int(float(m["k_trials"]))
n_part = f"{int(float(m['total_participants'])):,}"
n_below1 = sum(float(r["RR"]) < 1 for r in per_study)    # trials whose point estimate favours BCG
loo_lo, loo_hi = min(float(r["RR"]) for r in loo), max(float(r["RR"]) for r in loo)
assert len(per_study) == k, "one row per trial"
assert float(m["pred_interval_lb"]) < 1 < float(m["pred_interval_ub"]), "the slides say the prediction interval crosses 1"
assert float(m["pooled_RR_uci"]) < 1, "the slides say the confidence interval excludes 1"
assert all(float(r["RR_uci"]) < 1 for r in loo), "the leave-one-out row says every interval excludes 1"
assert float(m["egger_p"]) > 0.05 and float(m["ranktest_p"]) > 0.05, "the funnel slide says neither test is significant"


def f(key, nd_=3):
    """Decimals as the manuscript prints them: 3 for RR, tau2, p and tau; pass 1 for I2, 2 for Q and z."""
    return f"{float(m[key]):.{nd_}f}"


def f3(value):
    return f"{float(value):.3f}"


COL_W = [5.2, 2.2, 2.2, 2.63]     # inches; the first column carries the long row labels


# (layout, section name, {placeholder idx: text}, options)
SLIDES = [
    ("Cover", None,
     {0: f"BCG vaccination and tuberculosis: a random-effects meta-analysis of {k} trials",
      1: "Presenter", 14: "Department\nInstitution, City, Country",
      13: "MedSci Skills · Demo 2 · tooling demonstration"},
     dict(notes=f"This is a ten-minute talk. It is a meta-analysis of the {k} trials in the classic BCG dataset. The "
                "pooled estimate lowers the risk by about half, but the thing to look at in this talk is the "
                f"heterogeneity. With I² around {f('I2_percent', 0)}%, it is not honest to read a single summary value as "
                "it stands.")),
    ("Disclosure", None, {0: "Disclosures", 1: "None", 13: "None"},
     dict(notes="We have no conflicts of interest and no funding to declare.")),
    ("Key Finding", "Results",
     {0: f"BCG roughly halved tuberculosis risk in {k} trials",
      13: f("pooled_RR"), 14: "pooled risk ratio, BCG against control",
      15: f"95% CI {f('pooled_RR_lci')} to {f('pooled_RR_uci')} · {k} trials · {n_part} participants",
      16: "analysis/tables/meta_results.csv"},
     dict(notes=f"The pooled risk ratio is {f('pooled_RR')}, with a 95% confidence interval from {f('pooled_RR_lci')} to "
                f"{f('pooled_RR_uci')}. That is {k} trials and {n_part} participants. On average, the risk of tuberculosis "
                "fell by about half. But the interval only gives the precision of the average effect, and from the next "
                "slide we look at how representative that average is.")),
    ("Result · Figure", "Results",
     {0: "Trial estimates scatter widely around the pooled one",
      14: f"{k} trials, {n_part} participants. {n_below1} of {k} trial estimates below 1. "
          f"Random effects (REML), tau² {f('tau2')}."},
     dict(picture=FIGURES / "forest.png", align="ctr",
          notes="This is the forest plot. The trial estimates are not clustered on one spot but spread widely, and "
                f"{n_below1} of the {k} trials have a point estimate below 1. Quote only the pooled value and that spread "
                "disappears.")),
    ("Result · Table", "Results",
     {0: f"At I² {f('I2_percent', 1)}%, a new trial could show no benefit",
      13: "[[Prediction interval]] crosses 1; [[2|confidence interval]] does not.",
      14: f"Q = {f('Q', 2)} on {m['Q_df']} df, tau² = {f('tau2')}. Leave-one-out: pooled RR with each trial omitted in turn."},
     dict(table=[["Interval", "Lower", "Upper", "Excludes 1"],
                 ["95% confidence interval, pooled RR", f("pooled_RR_lci"), f("pooled_RR_uci"), "Yes"],
                 ["95% prediction interval, a new trial", f("pred_interval_lb"), f("pred_interval_ub"), "No"],
                 ["Leave-one-out pooled RR, range", f3(loo_lo), f3(loo_hi), "Yes, every interval"]],
          accent={(2, 3): 1,       # the prediction interval: the point
                  (1, 3): 2},      # the confidence interval it is set against
          widths=[5.2, 2.0, 2.0, 3.03],
          notes="This is the central slide. The confidence interval is the precision of the average effect; the "
                f"prediction interval says where a new trial would fall. The confidence interval, {f('pooled_RR_lci')} to "
                f"{f('pooled_RR_uci')}, excludes 1, but the prediction interval runs from {f('pred_interval_lb')} to "
                f"{f('pred_interval_ub')} and crosses 1. Leaving out any one trial keeps the pooled value between "
                f"{f3(loo_lo)} and {f3(loo_hi)}, so no single trial drives the result. Report only the pooled RR and the "
                "prediction interval stays out of sight.")),
    ("Result · Figure", "Results",
     {0: "Neither small-study test found funnel asymmetry",
      14: f"Egger z = {f('egger_z', 2)}, p = {f('egger_p')}. Rank test tau = {f('ranktest_tau')}, p = {f('ranktest_p')}. "
          f"k = {k}, so power is low."},
     dict(picture=FIGURES / "funnel.png", align="ctr",
          notes=f"The funnel plot shows no clear asymmetry, and neither test is significant. But with k = {k} these tests "
                "have low power. The accurate statement is 'this sample cannot tell', not 'there is no publication bias'.")),
    ("Limitations", "Limits",
     {0: "Three limits on reading the pooled value as the answer",
      13: "Very high heterogeneity", 16: f"I² {f('I2_percent', 1)}%: one summary does not describe a future trial",
      14: f"Only {k} trials", 17: "Egger and rank tests have little power at this size",
      15: "Illustrative search counts", 18: "Trials are metafor's dat.bcg; no risk-of-bias or GRADE rating was done"},
     dict(notes="There are three limitations. Heterogeneity is very high, so one summary value does not describe a new "
                "trial. There are few trials, so the asymmetry tests have low power. And this analysis is a demonstration "
                "of method: the search counts in the upstream PRISMA stages are illustrative, and study-level risk of "
                "bias and GRADE are out of scope. We state that openly on the slide.")),
    ("Take-home", "Summary",
     {0: "What to take from this",
      1: [f"Pooled [[2|RR {f('pooled_RR')}]]: risk about halved",
          f"[[Prediction interval]] {f('pred_interval_lb')} to {f('pred_interval_ub')}",
          f"Bias tests: no asymmetry, but k = {k}"]},
     dict(notes=f"To close: the pooled RR of {f('pooled_RR')} is an average, and it says the risk fell by about half. But "
                f"the prediction interval runs from {f('pred_interval_lb')} to {f('pred_interval_ub')}, so a new trial "
                "could show no effect. The asymmetry tests were not significant, but with this few trials they settle "
                "nothing.")),
]

for _name, _sec, _content, _opt in SLIDES:      # the length rules of the brief, checked at build time
    plain = lambda s: re.sub(r"\[\[(?:2\|)?(.*?)\]\]", r"\1", s)
    if _name in ("Key Finding", "Result · Figure", "Result · Table", "Limitations"):
        assert len(_content[0]) <= 55, f"title too long: {_content[0]}"
    if _name == "Take-home":
        assert all(len(plain(x)) <= 45 for x in _content[1]), "take-home line too long"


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
    ap.add_argument("--band", metavar="OUT", help="write the same slides with the section band to OUT")
    a = ap.parse_args()
    print("wrote", build(a.band, band=True) if a.band else build(HERE / "demo2_bcg_meta_analysis.pptx"))
