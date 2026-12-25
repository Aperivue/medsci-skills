#!/usr/bin/env bash
# Regression test: correct wordings from published papers that eleven detectors used to flag.
# Each case is a pair of invented texts. The first is correct and must stay silent. The second has a
# real error of the same kind and must still be reported, so a fix that only silences fails here.
# Usage: bash tests/test_paper_false_alarms.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 - <<'PY'
import subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SELF, SYNC, REPORT = ("skills/self-review/scripts/", "skills/sync-submission/scripts/",
                      "skills/check-reporting/scripts/")


def paper(methods="We enrolled adults.", results="The groups were similar.", rest="",
          abstract=""):
    return (f"# Title\n\n{abstract}## Methods\n\n{methods}\n\n## Results\n\n{results}\n\n"
            f"## Discussion\n\nWe discuss the findings.\n\n{rest}\n")


def table(*rows):
    return "**Table 1.** Counts\n\n" + "\n".join(rows)


ABSTRACT = ("## Abstract\n\n### Methods\n\nWe followed adults for ten years.\n\n### Results\n\n"
            "Blood pressure fell more with the drug.\n\n")

# (name, detector, verdict, correct text, text with a real error)
CASES = [
    ("primary outcome is a change", SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper("The primary end point was the change in blood pressure from baseline to week 12."),
     paper("The primary end point was later changed from mortality to blood pressure.")),
    ("primary outcome changed by an amount", SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper(results="The primary outcome changed by 5 mm Hg."),
     paper("The primary outcome changed after the interim analysis.")),
    ("post hoc subgroup of the primary", SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper("Post hoc outcomes included subgroup analyses of the primary outcome by site."),
     paper("Weight was a post hoc choice of primary outcome.")),
    ("predictive value is not an E-value", SELF + "check_artifact_coverage.py", "E-value",
     paper("We calculated the positive predictive value.", "Sensitivity was 90%."),
     paper("We calculated the E-value.", "Sensitivity was 90%.")),
    ("results under subheadings", SELF + "check_artifact_coverage.py", "PROMISED_ABSENT",
     paper("We performed sensitivity analyses.",
           "### Primary end point\n\nSensitivity analyses gave similar results.", abstract=ABSTRACT),
     paper("We performed sensitivity analyses.",
           "### Primary end point\n\nBlood pressure fell.", abstract=ABSTRACT)),
    ("percentages of the row total", SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Site | Lesions | Ruptured |", "|---|---|---|", "| A | 198 | 89 (44.9%) |",
                         "| B | 56 | 6 (10.7%) |", "| Total | 254 | 95 (37.4%) |")),
     paper(results=table("| Site | Lesions | Ruptured |", "|---|---|---|", "| A | 198 | 89 (44.9%) |",
                         "| B | 56 | 6 (17.0%) |", "| Total | 254 | 95 (37.4%) |"))),
    ("section with its own denominator", SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | AI (n = 2000) |", "|---|---|", "| Women recalled, n (%) | 100 (5.0%) |",
                         "| Stage, n (% of cancers detected) |  |", "| Stage 0 | 3 (30.0%) |",
                         "| Stage 1 | 7 (70.0%) |")),
     paper(results=table("| Item | AI (n = 2000) |", "|---|---|", "| Women recalled, n (%) | 100 (9.0%) |",
                         "| Stage, n (% of cancers detected) |  |", "| Stage 0 | 3 (30.0%) |",
                         "| Stage 1 | 7 (70.0%) |"))),
    ("space-grouped thousands beside a mean (SD)", SELF + "check_table_percentages.py",
     "PERCENT_MISMATCH",
     paper(results=table("| Item | Men (N = 275 000) |", "|---|---|", "| Systolic pressure, mm Hg | 140 (18) |",
                         "| Heart failure | 11 000 (4%) |")),
     paper(results=table("| Item | Men (N = 275 000) |", "|---|---|", "| Systolic pressure, mm Hg | 140 (18) |",
                         "| Heart failure | 11 000 (9%) |"))),
    ("overlapping sites", SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results="Infection at the genital, throat and rectal sites was found in 200 (25%) of 800 "
                   "participants, 80 (10%) of 799 participants, and 24 (3%) of 801 participants, "
                   "respectively."),
     paper(results="Of the 800 participants, 200 (25%), 500 (62.5%) and 180 (22.5%) were classified as "
                   "low, middle and high risk, respectively.")),
    ("predictive value decreased", SELF + "check_incorporation_bias.py", "INCORPORATION_BIAS",
     paper("Nodules were classified as benign if they were stable or decreased in size.",
           "The positive predictive value for carcinoma decreased when washout or a capsule was accepted."),
     paper("Nodules were classified as benign if they were stable or decreased in size.",
           "Nodule growth was associated with malignancy (OR, 4.1).")),
    ("no longitudinal follow-up", SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     paper("This was a cross-sectional study.",
           rest="## Conclusion\n\nLimitations include the lack of longitudinal follow-up."),
     paper("This was a cross-sectional study.",
           rest="## Conclusion\n\nLimitations include the lack of longitudinal follow-up. "
                "The sign predicts future disability.")),
    ("detection rate of a sign", SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_YIELD_LANGUAGE",
     paper("This was a cross-sectional study.", "The detection rate of the sign was 90%."),
     paper("This was a cross-sectional screening study.", "The detection rate was 0.9%.")),
    ("Disclosures heading", SYNC + "check_disclosure_availability.py", "coi_present",
     paper(rest="**Disclosures of conflicts of interest:** None."),
     paper(rest="**Acknowledgments:** We thank the staff.")),
    ("funding in a sentence", SYNC + "check_disclosure_availability.py", "funding_present",
     paper(rest="## Acknowledgments\n\nThis study was fully funded by a public institute."),
     paper(rest="## Acknowledgments\n\nThis conclusion was supported by the second reader.")),
    ("data availability in a sentence", SYNC + "check_disclosure_availability.py",
     "data_availability_present",
     paper("The data that support the findings of this study are available from the authors."),
     paper("Follow-up data were available for 90% of patients.")),
    ("TRIPOD+AI needs no base", REPORT + "check_framework_naming.py", "BASE_MISSING",
     paper("This study followed the TRIPOD+AI statement [1]."),
     paper("This study followed the CONSORT-AI statement [1].")),
    ("Fine and Gray", SELF + "check_analysis_definitions.py", "MODEL_NOT_IN_METHODS",
     paper("The primary outcome was heart failure. We used Fine and Gray models.",
           "The subdistribution hazard ratio was 1.5."),
     paper("The primary outcome was heart failure. We used linear models.",
           "The subdistribution hazard ratio was 1.5.")),
    ("definitions in the body, not the abstract", SELF + "check_analysis_definitions.py",
     "MODEL_NOT_IN_METHODS",
     paper("The primary outcome was death. We used logistic regression.",
           "In logistic regression, the odds ratio was 2.0.", abstract=ABSTRACT),
     paper("The primary outcome was death.",
           "In logistic regression, the odds ratio was 2.0.", abstract=ABSTRACT)),
    ("interval in square brackets", SELF + "check_citation_order.py", "REFERENCE_",
     paper("We enrolled adults [1,2] at one site [3].", "The median (IQR) age was 58 [50-65] years.",
           "## References\n\n1. A.\n2. B.\n3. C."),
     paper("We enrolled adults [1,2] at one site [3].", "This was seen before [50-65].",
           "## References\n\n1. A.\n2. B.\n3. C.")),
    ("references inside a table", SELF + "check_citation_order.py", "REFERENCE_ORDER",
     paper("We enrolled adults [1,2].", "| Study | n |\n|---|---|\n| A [5] | 9 |\n\nIt agrees [3,4]."),
     paper("We enrolled adults [1,2].", "It agrees [5] and differs [3,4].")),
    ("supplementary table in lower case", SELF + "check_citation_order.py", "CITATION_ORDER",
     paper("Details are in supplementary table 5.", "Table 1 and Table 2 list the studies."),
     paper("Details are in Table 5.", "Table 1 and Table 2 list the studies.")),
    ("secondary remark in the conclusion", SELF + "check_null_calibration.py", "CONFIRM_NULL_NO_MDE",
     paper(rest="## Conclusion\n\nThere were no meaningful shifts in susceptibility."),
     paper(rest="## Conclusion\n\nThere were no meaningful differences between groups.")),
]


# More real errors of the same kinds, each lost at some point while the fixes were written.
STILL_REPORTED = [
    *[(SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED", paper(sentence)) for sentence in (
        "The primary outcome changed from 30-day mortality to 90-day mortality.",
        "The primary efficacy endpoint of the trial changed from overall survival to response.",
        "The primary outcome, originally mortality, changed to a composite in protocol version 3.",
        "The primary end point was survival but changed to response in amendment 2.",
        "Slow recruitment required the primary outcome to be changed.",
        "The primary outcome changed to all-cause mortality in version 3 of the protocol.",
        "The primary outcome has changed since trial registration.",
        "The primary outcome measure changed from the 6-minute walk to quality of life.",
        "A primary endpoint change was approved by the steering committee in 2020.",
        "In a post hoc analysis of the primary outcome we chose death as the new primary outcome.")],
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | A (n = 200) |", "|---|---|", "| Events, n (% of surgical patients) |  |",
                         "| Leak | 5 (10%) |", "| Sepsis | 10 (20%) |", "| Hypertension | 40 (30%) |"))),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | A (n = 200) |", "|---|---|", "| Adherence >80% of doses | 40 (30%) |",
                         "| Death | 10 (5%) |"))),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Births (n = 400) |", "|---|---|", "| Cesarean, n (% of births) | 100 (35%) |",
                         "| Twins | 20 (5%) |"))),
    (SYNC + "check_disclosure_availability.py", "data_availability_present",
     paper("Data supporting the use of this drug in children are not available.")),
    (SELF + "check_incorporation_bias.py", "INCORPORATION_BIAS",
     paper("Nodules were classified as benign if they were stable.",
           "The accuracy of volumetric growth for malignancy was high (OR, 4.1).")),
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper("The primary outcome was changed by the steering committee after the interim analysis.")),
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper("The primary outcome had changed from death to stroke.")),
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper("The primary outcome was selected in a post hoc analysis of the primary cohort.")),
    (SELF + "check_artifact_coverage.py", "PROMISED_ABSENT",
     paper("We performed sensitivity analyses.").replace("# Title", "# Imaging findings in cancer", 1)),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | AI (n = 2000) |", "|---|---|", "| Stage, n (% of cancers detected) |  |",
                         "| Stage 0 | 3 (30.0%) |", "| Women recalled, n (%) | 100 (9.0%) |"))),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Drug (n = 200) |", "|---|---|", "| Sepsis, n (% of infants) | 20 (30%) |",
                         "| Death | 10 (5%) |"))),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Drug (n = 200), n (%) |", "|---|---|", "| Women | 100 (50%) |",
                         "| Sepsis | 20 (30) |"))),
    (SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results="The 800 participants comprised 200 (25%) in 2019, 500 (62.5%) in 2020, and "
                   "180 (22.5%) in 2021.")),
    (SELF + "check_incorporation_bias.py", "INCORPORATION_BIAS",
     paper("Nodules were classified as benign if they were stable or decreased in size.",
           "Sensitivity analysis confirmed that growth was associated with malignancy (OR, 4.1).")),
    (SELF + "check_analysis_definitions.py", "MODEL_OUTCOME_UNDEFINED",
     paper("We fitted a mixed model with a random intercept.", "The linear mixed model gave 2.0.")),
    (SELF + "check_citation_order.py", "REFERENCE_ORDER",
     paper("We enrolled adults [1,2].", "It agrees [5] and differs [3,4].\n\n| Study | n |\n|---|---|\n"
           "| A [5] | 9 |")),
    (SELF + "check_null_calibration.py", "CONFIRM_NULL_NO_MDE",
     paper(rest="## Conclusion\n\nThere was no meaningful between-group difference.")),
]

# More correct texts, each flagged at some point while the fixes were written.
STILL_SILENT = [
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper(results="The primary outcome changed from 5.1% to 4.2% and changed after treatment.")),
    (SELF + "check_artifact_coverage.py", "PROMISED_ABSENT",
     paper("We used multiple imputation.", "### Primary outcome\n\nMortality was lower.",
           "## Supplementary Material\n\nTable S2. Complete cases versus multiple imputation.")),
    (SELF + "check_artifact_coverage.py", "PROMISED_ABSENT",
     paper("We used multiple imputation.", "### Primary outcome\n\nMortality was lower.")),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Drug, n = 118 100 mg |", "|---|---|", "| Women | 59 (50%) |"))),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | All (n = 500) | Disease (n = 95) |", "|---|---|---|",
                         "| Men | 300 | 60 (20.0%) |", "| Women | 200 | 35 (17.5%) |"))),
    (SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results="Among the 600 participants, events occurred in 20 (10%) of 200 participants, 30 (15%) of "
                   "200 participants, and 24 (12%) of 200 participants in the low, middle, and high groups, "
                   "respectively.")),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item, n (%) or mean (SD) | A (N = 12 500) |", "|---|---|",
                         "| Systolic pressure | 136 (20) |", "| Dead | 1 250 (10%) |"))),
    (SELF + "check_analysis_definitions.py", "MODEL_NOT_IN_METHODS",
     paper("The primary outcome was death. We used the subdistribution hazards approach.",
           "In the Fine and Gray model, the ratio was 2.0.")),
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper(results="Sensitivity analyses did not change the primary findings.")),
    (SELF + "check_claim_artifact.py", "PRIMARY_REASSIGNED",
     paper(results="The primary outcome changed from baseline to week 12 in both groups.")),
    (SELF + "check_citation_order.py", "REFERENCE_",
     paper("We enrolled adults [1,2].", "The median stay was longer with COVID-19 [3-5].",
           "## References\n\n1. A.\n2. B.\n3. C.\n4. D.\n5. E.")),
    (SELF + "check_analysis_definitions.py", "MODEL_NOT_IN_METHODS",
     paper("### Summary measures\n\nThe primary outcome was death. We used logistic regression.",
           "In logistic regression, the odds ratio was 2.0.")),
]


def fires(detector, verdict, text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "paper.md"
        path.write_text(text, encoding="utf-8")
        cmd = [sys.executable, str(Path(detector).resolve()), "--manuscript", str(path)]
        if detector.endswith("check_disclosure_availability.py"):
            cmd += ["--require", "data_availability"]
        run = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        if run.returncode not in (0, 1) or "Traceback" in run.stderr:
            raise SystemExit(f"ENV-ERR: {detector}: {run.stderr[-400:]}")
        return verdict in run.stdout


def judge(case):
    name, detector, verdict, ok, bad = case
    return [f"{name}: {problem}" for problem, wrong in (
        ("a correct text is flagged", fires(detector, verdict, ok)),
        ("a real error is missed", not fires(detector, verdict, bad))) if wrong]


with ThreadPoolExecutor(4) as pool:
    failures = [f for found in pool.map(judge, CASES) for f in found]
    failures += [f"{d}: a real error is missed: {v}" for d, v, t in STILL_REPORTED if not fires(d, v, t)]
    failures += [f"{d}: a correct text is flagged: {v}" for d, v, t in STILL_SILENT if fires(d, v, t)]
print("\n".join(f"  FAIL  {f}" for f in failures) or f"PASS: {len(CASES)} pairs, {len(STILL_REPORTED)} more errors, {len(STILL_SILENT)} more correct texts")
sys.exit(bool(failures))
PY
