#!/usr/bin/env python3
"""Demo 3 conference talk, 10 minutes, on the medsci slide template.

    python3 build_deck.py                 # -> demo3_nhanes_obesity.pptx (stone palette, section band)
    python3 build_deck.py --plain OUT     # the same slides without the band

Every number on a slide is read from analysis/tables/ at build time; none is typed in.
Slide text and speaker notes are in English.

Emphasis, for the whole deck: [[first accent]] = the point of the slide (the estimate or finding);
[[2|second accent]] = what that point is set against (the self-report estimate against HbA1c,
association against cause).
"""
from __future__ import annotations

import argparse
import csv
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

T = DEMO / "analysis" / "tables"
F = DEMO / "analysis" / "figures"
PALETTE = "stone"

k = {r["metric"]: r["value"] for r in csv.DictReader((T / "key_scalars.csv").open())}
primary = {r["term"]: r for r in csv.DictReader((T / "regression_or.csv").open())}
OB = "Obesity (BMI>=30 vs <30)"
assert float(primary[OB]["estimate"]) == max(
    float(r["estimate"]) for term, r in primary.items() if term not in ("(Intercept)", "Age (per year)")
), "the forest title says obesity has the largest adjusted odds of the model"
assert abs(float(k["aOR_obesity_hba1c"]) - float(k["aOR_obesity"])) < 0.25, \
    "the sensitivity title says the HbA1c estimate is nearly the same"


def f(key, nd_=2):
    return f"{float(k[key]):.{nd_}f}"


def n(key):
    return f"{int(float(k[key])):,}"


def p_text(value):
    value = float(value)
    return "p < 0.001" if value < 0.001 else f"p = {value:.3f}"


N = n("analytic_N")
CI_W = [4.6, 2.0, 2.2, 3.43]            # inches; the sensitivity table
PREV_W = [5.0, 3.0, 4.23]               # inches; the prevalence table


def ci(prefix):
    return f"{f(prefix + '_ci_lo')} to {f(prefix + '_ci_hi')}"


def ci1(prefix):
    return f"{f(prefix + '_ci_lo', 1)} to {f(prefix + '_ci_hi', 1)}"


# (layout, section name, {placeholder idx: text}, options)
SLIDES = [
    ("Cover", None,
     {0: "Obesity and diabetes in US adults: a survey-weighted association in NHANES 2017–2018",
      1: "Presenter", 14: "Department\nInstitution, City, Country",
      13: "MedSci Skills · Demo 3 · tooling demonstration"},
     dict(notes="This is a ten-minute talk. The most common mistake in this field is to ignore the complex sample design "
                "and run a plain logistic regression. Here the weights, strata and PSUs are all accounted for, which is "
                "why the intervals are wider than in a naive analysis.")),
    ("Disclosure", None, {0: "Disclosures", 1: "None", 13: "None"},
     dict(notes="We have no conflicts of interest and no funding to declare.")),
    ("Result · Table", "Question",
     {0: f"Weighted prevalence: obesity {f('weighted_obesity_prev_pct', 1)}%, "
         f"diabetes {f('weighted_diabetes_prev_pct', 1)}%",
      13: "Question: is [[obesity]] linked to diabetes after adjusting for age, sex and race?",
      14: f"US adults aged 20 or older, n = {N}. Weighted to the US population. "
          "analysis/tables/key_scalars.csv"},
     dict(table=[["Measure", "Weighted %", "95% CI"],
                 ["Obesity (BMI 30 or more)", f("weighted_obesity_prev_pct", 1), ci1("weighted_obesity")],
                 ["Diabetes (self-reported)", f("weighted_diabetes_prev_pct", 1), ci1("weighted_diabetes")]],
          widths=PREV_W,
          notes="These are weighted prevalences. NHANES oversamples certain groups, so a proportion counted without "
                "weights does not estimate the US population. The intervals also account for the design. There is one "
                "question: after adjusting for age, sex and race, is obesity still associated with diabetes?")),
    ("Study Design", "Methods",
     {0: f"{N} adults remained after a stated exclusion cascade",
      13: f"US adults aged 20 or older; NHANES 2017–2018",
      14: f"Survey-weighted logistic regression, {f('n_strata', 0)} strata",
      15: "Self-reported diabetes; obesity is BMI 30 or more"},
     dict(picture=F / "strobe_flow.png",
          notes="This is the STROBE flow diagram. Every exclusion has a reason and a number, and the subtraction lands "
                "exactly on the analysed sample. If this arithmetic does not add up, every number below it is in doubt. "
                "On the right are the participants, the design and the outcome definition.")),
    ("Result · Figure", "Results",
     {0: "Obesity had the largest adjusted odds of the model",
      14: f"Design-based logistic regression, n = {N}; covariates are age, sex and race/ethnicity. "
          f"Obesity {p_text(k['aOR_obesity_p'])}."},
     dict(picture=F / "forest_or.png", align="ctr",
          notes="This is the forest plot of adjusted odds ratios. The regression is design-based, so the standard errors "
                "are larger than under simple random sampling. The covariates are age, sex and race, and what was "
                "included and why decides how far this result can be trusted.")),
    ("Key Finding", "Results",
     {0: f"Obesity carried {f('aOR_obesity')}-fold adjusted odds of diabetes",
      13: f("aOR_obesity"), 14: "adjusted odds ratio, obesity against no obesity",
      15: f"95% CI {ci('aOR_obesity')} · {p_text(k['aOR_obesity_p'])} · n = {N}",
      16: "analysis/tables/regression_or.csv"},
     dict(notes="This is the main number: the adjusted odds ratio with its 95% confidence interval. Even the lower end of "
                "the interval is above 2, so chance is an unlikely explanation for the association. But the study is "
                "cross-sectional, so it cannot say anything about direction.")),
    ("Result · Table", "Results",
     {0: "The HbA1c definition gave nearly the same odds ratio",
      13: f"Obesity: [[{f('aOR_obesity_hba1c')}]] by HbA1c against [[2|{f('aOR_obesity')}]] by self-report.",
      14: "Adjusted for age, sex and race/ethnicity. analysis/tables/regression_or_hba1c_sensitivity.csv"},
     dict(table=[["Outcome", "n", "Adjusted OR", "95% CI"],
                 ["Self-reported diabetes", N, f("aOR_obesity"), ci("aOR_obesity")],
                 ["HbA1c 6.5% or more", n("sens_n_hba1c"), f("aOR_obesity_hba1c"), ci("aOR_obesity_hba1c")]],
          widths=CI_W,
          notes="This is the sensitivity analysis. Defining the outcome as HbA1c of 6.5% or more instead of self-report "
                "gives almost the same odds ratio. Self-report can miss undiagnosed diabetes, so this agreement supports "
                "the result. The two definitions do not pick out the same people.")),
    ("Limitations", "Limits",
     {0: "Three reasons to read this as association only",
      13: "Cross-sectional", 16: "Exposure and outcome were measured together, so there is no order in time",
      14: "Self-reported diabetes", 17: "Undiagnosed cases are missed; the HbA1c outcome gave a similar estimate",
      15: "One BMI cutoff", 18: "Residual confounding by diet, activity and income is likely"},
     dict(notes="There are three limitations. The study is cross-sectional, so it can speak only of association; that is "
                "a limit of the design, not a matter of taste. The self-reported outcome was checked against HbA1c, but "
                "that does not resolve the problem completely. Obesity was defined by BMI alone, and diet, activity and "
                "socioeconomic factors were not adjusted for.")),
    ("Take-home", "Summary",
     {0: "What to take from this",
      1: [f"[[{f('aOR_obesity')}-fold]] adjusted odds of diabetes",
          "Same answer with an HbA1c outcome",
          "An association, [[2|not a cause]]"]},
     dict(notes="To close: the adjusted odds ratio of obesity for diabetes was about 3, and defining diabetes by HbA1c "
                "gave the same answer. But the study is cross-sectional, so we do not call it a cause. Every number on "
                "these slides is read from the analysis tables.")),
]


def build(out, band=True):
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
    ap.add_argument("--plain", metavar="OUT", help="write the same slides without the band to OUT")
    a = ap.parse_args()
    print("wrote", build(a.plain, band=False) if a.plain else build(HERE / "demo3_nhanes_obesity.pptx"))
