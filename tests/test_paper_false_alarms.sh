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


def credit(body):
    return (f"# Title\n\nYan-Ran (Joyce) Wang, Paul Rossi, Maria Pia Amato\n\n## Methods\n\nText.\n\n"
            f"## Author Contributions\n\n{body}\n")


def conclusion(text, methods="This was a cross-sectional study."):
    return f"# Title\n\n## Methods\n\n{methods}\n\n## Conclusion\n\n{text}\n"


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
    ("a counted or cited model", SELF + "check_analysis_definitions.py", "MODEL_NOT_IN_METHODS",
     paper("The primary outcome was death.",
           "Logistic regression was used in 78% (40/51) of models.\n\n"
           + table("| Method | Models |", "|---|---|", "| Logistic regression | 16 (47) |",
                   "| Lee et al [4] | Cox regression |") + "\n\nCox calibration slope was 1.0."),
     paper("The primary outcome was death.",
           table("| Model | OR |", "|---|---|", "| Logistic regression | 1.60 (1.10-2.30) |"))),
    ("the outcome in other words", SELF + "check_analysis_definitions.py", "MODEL_OUTCOME_UNDEFINED",
     paper("A logistic regression model gave probability estimates of severe hearing loss."),
     paper("Outcomes were compared by logistic regression. We assessed the risk of bias.")),
    ("a list of outcomes", SELF + "check_analysis_definitions.py", "MODEL_OUTCOME_UNDEFINED",
     paper("There were three primary outcomes: sepsis, jaundice, and death. We used logistic regression."),
     paper("We used logistic regression and estimated the probability of a type I error.")),
    ("the reference standard in other words", SELF + "check_analysis_definitions.py",
     "REFERENCE_STANDARD_UNDEFINED",
     paper("We plotted observed incidence versus predicted probability.", "The AUC was 0.80."),
     paper("We plotted the incidence and the probability.", "The AUC was 0.80.")),
    ("MRI sequences and tumour stages", SELF + "check_analysis_definitions.py", "TIER_LABEL_UNDEFINED",
     paper("We used T1-weighted images.", "T1 was abnormal in 5 scans, and T2-FLAIR in 6."),
     paper("We used FLAIR images. Patients formed three tiers.", "Risk was higher in T2 than in T1.")),
    ("Fig 1A and Fig. 2", SELF + "check_citation_order.py", "CITATION_",
     paper("The design is in Fig 1A.", "See Fig. 2, Figs. 3A, 3B and 4, and Figure 5."),
     paper("The design is in Fig 2A.", "See Fig. 1, Figs. 3A, 3B and 4, and Figure 5.")),
    ("a citation before a colon or a bracket", SELF + "check_citation_order.py", "REFERENCE_GAP",
     paper("We enrolled adults [1]. We followed Lee [2]: all were scanned.",
           "It agrees with others [3] (see Methods) and [4] [5]."),
     paper("We enrolled adults [1]. We followed Lee [2]: all were scanned.",
           "It agrees with others [4] (see Methods) and [5] [6].")),
    ("a total of some of the rows", SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results=table("| Cohort | N | Events |", "|---|---|---|", "| Training | 500 | 50 |",
                         "| Validation A | 100 | 10 |", "| Validation B | 60 | 6 |",
                         "| All validation cohorts | 160 | 16 |")),
     paper(results=table("| Cohort | N | Events |", "|---|---|---|", "| Training | 500 | 50 |",
                         "| Validation A | 100 | 10 |", "| Validation B | 60 | 6 |",
                         "| All validation cohorts | 170 | 17 |"))),
    ("alternative selections of one cohort", SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results=table("| Criterion | N | Events |", "|---|---|---|", "| Total | 1000 | 100 |",
                         "| Age rule | 700 | 80 |", "| Model A | 701 | 85 |", "| Model B | 702 | 86 |",
                         "| Model C | 699 | 87 |")),
     paper(results=table("| Stratum | N | Events |", "|---|---|---|", "| Low | 400 | 20 |",
                         "| Middle | 300 | 30 |", "| High | 200 | 30 |", "| Highest | 200 | 20 |",
                         "| Total | 1000 | 100 |"))),
    ("a denominator in a body row", SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | All (n = 84) |", "|---|---|", "| Lesion count | 705 |",
                         "| Deep | 258 (36.6%) |", "| Cortical | 405 (57.4%) |", "| Other | 42 (6.0%) |")),
     paper(results=table("| Item | All (n = 84) |", "|---|---|", "| Lesion count | 705 |",
                         "| Deep | 258 (36.6%) |", "| Cortical | 405 (57.4%) |", "| Other | 42 (9.0%) |"))),
    ("a denominator in a second header row", SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Cohort (N=900) | Cohort (N=900) |", "|---|---|---|",
                         "|  | Day 2 (n=80 events) | Day 7 (n=110 events) |", "| Seizure | 8 (10%) | 11 (10%) |",
                         "| Stroke | 20 (25%) | 22 (20%) |")),
     paper(results=table("| Item | Cohort (N=900) | Cohort (N=900) |", "|---|---|---|",
                         "|  | Day 2 (n=80 events) | Day 7 (n=110 events) |", "| Seizure | 8 (10%) | 11 (15%) |",
                         "| Stroke | 20 (25%) | 22 (20%) |"))),
    ("hyphenated initials and written surnames", SYNC + "check_credit_integrity.py", "INITIALS_UNRESOLVED",
     credit("Y.-R.J.W., P.R. and M.P. Amato designed the study."),
     credit("Y.-R.J.W., P.R. and K.L. Brown designed the study.")),
    ("an author credited by surname", SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     credit("Y.-R.J.W. and P.R. designed the study. M.P. Amato wrote the text."),
     credit("Y.-R.J.W. and P.R. designed the study.")),
    ("AI as the subject of the paper", SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="We used only axial images. Large language models could improve the text analysis."),
     paper(rest="We used ChatGPT to edit the text.")),
    ("support in other words", SYNC + "check_disclosure_availability.py", "funding_present",
     paper(rest="K.L. is grateful for the support received from the Example Program (no. 1234)."),
     paper(rest="K.L. is grateful for the support received from the nurses of the ward.")),
    ("sources of support", SYNC + "check_disclosure_availability.py", "funding_present",
     paper(rest="### Sources of Support\n\nThe network is funded by the Example Institute."),
     paper(rest="Sites were supported by a central laboratory.")),
    ("cited background in the discussion", SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("Given that the burden has been linked to faster disease progression [5,11], counting matters."),
     conclusion("Our marker should guide surveillance, as others found [5,11].")),
    ("evidence that is still needed", SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("Cohort studies are needed to clarify the prognostic importance of mild disease."),
     conclusion("This score is a prognostic marker and predicts future stroke.")),
    ("a cross-sectional design that was excluded", SELF + "check_scope_coherence.py",
     "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The score has prognostic value.", "We excluded studies with a cross-sectional design."),
     conclusion("The score has prognostic value.", "We excluded children from this cross-sectional study.")),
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
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The score predicts future stroke, although larger studies are needed.")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("Plaque burden predicts future stroke, in line with earlier reports [12].")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The score has prognostic value.",
                "After excluding 20 people with missing data, a cross-sectional analysis was done.")),
    (SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results=table("| Type | N |", "|---|---|", "| Benign lesions | 50 |", "| Malignant lesions | 30 |",
                         "| Indeterminate | 20 |", "| Total lesions | 80 |"))),
    (SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results=table("| Stage | N |", "|---|---|", "| I | 50 |", "| II | 30 |", "| III | 20 |",
                         "| IV | 20 |", "| Total | 12 |"))),
    (SELF + "check_analysis_definitions.py", "MODEL_OUTCOME_UNDEFINED",
     paper("Primary outcomes were compared using Cox regression.")),
    (SELF + "check_analysis_definitions.py", "REFERENCE_STANDARD_UNDEFINED",
     paper("Non-smokers were used as the reference category.", "The AUC was 0.80.")),
    (SELF + "check_analysis_definitions.py", "TIER_LABEL_UNDEFINED",
     paper("Tumours were staged with the AJCC manual. Uptake was split into tertiles.",
           "Survival was worse in T3 than in T1.")),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | Patients (n = 200) |", "|---|---|", "| Platelet count, 10^9/L | 210 |",
                         "| Diabetes | 10 (5%) |", "| Stroke | 8 (4%) |", "| Hypertension | 42 (20%) |"))),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     credit("Y.-R.J.W. and M.P. Amato designed the study. P. Rossi wrote it.").replace(
         "Paul Rossi", "Paul Rossi, Susan Rossi")),
    (SYNC + "check_credit_integrity.py", "INITIALS_UNRESOLVED",
     credit("Y.-R.J.W. and P.R. designed the study. S.H. Amato wrote it.")),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="ChatGPT (OpenAI) was consulted. The authors used this tool to improve readability.")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The index is a strong prognostic marker, extending previous work [12].")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("Regular CT is necessary to determine the surveillance interval.")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The score has prognostic value.",
                "We excluded CT studies with motion artefacts from this cross-sectional analysis.")),
    (SELF + "check_citation_order.py", "CITATION_ORDER",
     paper("See Table 1. Table 3 in men and women.", "Then Table 2.")),
    (SELF + "check_cohort_arithmetic.py", "PARTITION_OVERLAP",
     paper(results=table("| Quartile | N | Events |", "|---|---|---|", "| Q1 | 250 | 10 |", "| Q2 | 250 | 15 |",
                         "| Q3 | 250 | 20 |", "| Q4 | 250 | 25 |", "| Total | 1000 | 35 |"))),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     credit("Y.-R.J.W. and P.R. designed the study. M. Amato wrote it.").replace("Maria Pia Amato", "Maria Amato, Mario Amato")),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="ChatGPT (OpenAI) was used. We used it to translate the draft.")),
    (SYNC + "check_disclosure_availability.py", "funding_present",
     paper(rest="Supported by our foundation model, clinicians improved.")),
    (SYNC + "check_credit_integrity.py", "INITIALS_UNRESOLVED",
     credit("J.-H.K. designed the study. P.R. wrote it.").replace("Maria Pia Amato", "Ji-Hoon Kim, Jae-Hyun Kim")),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     credit("M.P. Amato designed the study.")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The index reported here has strong prognostic value [12].")),
    (SELF + "check_analysis_definitions.py", "MODEL_OUTCOME_UNDEFINED",
     paper("We used Cox regression. Patient outcomes were followed for five years.")),
    (SELF + "check_analysis_definitions.py", "MODEL_NOT_IN_METHODS",
     paper(results=table("| Model | AUC |", "|---|---|", "| Logistic regression [23] | 0.81 |"))),
    (SYNC + "check_disclosure_availability.py", "funding_present",
     paper("### Sources of funding of included studies\n\nTwo reviewers extracted them.")),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="We used an artificial intelligence tool, i.e. ChatGPT, to summarise the literature.")),
    (SYNC + "check_credit_integrity.py", "Mary Roe",
     "# T\n\nJane Doe^1^, John Smith^2^, Mary Roe^1^\n\n^1^ Department of Radiology, Example Hospital\n\n"
     "## Author Contributions\n\nJ. Doe and J. Smith: Conceptualization.\n"),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("Patients with diabetes showed higher scores, which predict future events [12].")),
    (SELF + "check_scope_coherence.py", "CROSS_SECTIONAL_PROGNOSTIC",
     conclusion("The score has prognostic value.",
                "After excluding studies with motion artefact, 200 scans entered a cross-sectional analysis.")),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="We used an AI-powered tool to correct grammar and spelling. The tool was ChatGPT (OpenAI).")),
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
    (SELF + "check_citation_order.py", "CITATION_",
     paper("The design is in Figure 1. In Figure 2A, 12 patients had a recurrence.", "See Fig.3 and Figs. 4, 5 show it.")),
    (SELF + "check_citation_order.py", "CITATION_ORDER",
     paper("See Figure 1. The curve in Fig. 4 of Smith et al. differs.", "See Fig. 2 and Fig. 3.")),
    (SELF + "check_citation_order.py", "REFERENCE_",
     paper("We enrolled adults [1,2].", "It agrees [3].\n\n| Item | All |\n|---|---|\n| Age | 62 [55-70] (n=40) |")),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     credit("Y.-R.W. and P.R. designed the study. M.P. Amato wrote it.").replace(" (Joyce)", "")),
    (SELF + "check_citation_order.py", "CITATION_",
     paper("See Figs. 1A-C and 2A-D. Risks are in Table 1 and in Table 2 in patients and controls.",
           "Figures 3 and 4 clearly show this, and Table 3 gives the models. See Figure 5.")),
    (SELF + "check_citation_order.py", "CITATION_",
     paper("See Fig. 1.\n\n**Fig. 3.** Survival.\n\nSee Fig. 2.", "See Fig. 3.")),
    (SELF + "check_citation_order.py", "CITATION_",
     paper("See Figure 1. Details are in the supplement, Figure 2 shows it.", "See Figure 3.")),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("|  | Men (N=100) | Women (N=50) |", "|---|---|---|", "|  | MRI done (n=80) | MRI done (n=40) |",
                         "| Infarct | 20 (20.0%) | 10 (20.0%) |", "| Smoker | 30 (30.0%) | 15 (30.0%) |"))),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper(rest="Large language models may help. Preparation of the manuscript followed STROBE.")),
    (SELF + "check_citation_order.py", "CITATION_",
     paper("See Fig. 1. As shown in Fig. 2, 14 had a recurrence.",
           "The rate was 40% (Fig. 2, 95% CI 30-50; Fig. 3, 5-year rate). See Fig. 4, 50 cases.")),
    (SELF + "check_citation_order.py", "CITATION_",
     paper("See Fig. 1.\n\n**Fig. 3** Survival curves\n\nSee Fig. 2 (and Fig. 1 in the Supplement).", "See Fig. 3.")),
    (SELF + "check_citation_order.py", "REFERENCE_",
     paper("We enrolled adults [1,2].", "It agrees [3]. Age was 62 [55-70] (P = .03).")),
    (SYNC + "check_disclosure_availability.py", "ai_disclosure_tokens",
     paper("GPT-4 was used to translate 500 radiology reports into plain language.")),
    (SELF + "check_table_percentages.py", "PERCENT_MISMATCH",
     paper(results=table("| Item | All (n = 84) |", "|---|---|", "| Total lesions | 705 |", "| Deep | 58 (8.2%) |",
                         "| Cortical | 50 (7.1%) |", "| Other | 42 (6.0%) |"))),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     "# T\n\nJane Doe^1^, John Smith^2^, Mary Roe^1^\n\n^1^ Department of Radiology, Example Hospital\n\n"
     "## Author Contributions\n\nJ. Doe and J. Smith: Conceptualization. M. Roe: Investigation.\n"),
    (SYNC + "check_credit_integrity.py", "AUTHOR_UNLISTED",
     "# T\n\n- Jane Doe, MD\n- John Smith, MD\n\n## Author Contributions\n\nJ. Doe and J. Smith: Conceptualization.\n"),
    (SELF + "check_citation_order.py", "REFERENCE_",
     paper("We enrolled adults [1,2].", "It agrees [3]. Follow-up was 24 months [18-36] (n = 120).")),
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
