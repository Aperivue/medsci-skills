#!/usr/bin/env python3
"""Feature-selection-outside-CV leakage gate (self-review Phase 2.5 / data-prep).

For a classifier / NLP / tabular manuscript, if feature selection, vocabulary
construction, log-odds / univariate filtering, or a threshold is chosen on the WHOLE
dataset and only THEN cross-validation is run, the CV performance is optimistically
inflated: the selection has already seen the held-out folds. The fix is to nest the
selection inside each training fold (nested CV). This is a class a statistical
reviewer catches deterministically, and it is distinct from patient-vs-image split
leakage (`model-assessment/check_split_leakage.py`).

Verdict:
  CV_SELECTION_LEAKAGE (Major)  a feature-selection / vocabulary / threshold step
                                co-occurs with a cross-validation description AND no
                                fold-nesting disclosure ("within each fold", "nested
                                CV", "inside the training fold") is present. The
                                headline CV metric is likely optimistic.

Read for this study only: the Introduction, tables, the reference list and a systematic review of other
people's models are left out. LASSO and elastic net do not count where the sentence names
them as a model that predicts or is compared with others, unless it also selects with them; "log odds" counts where it ranks features or words.

Conservative by construction: fires only when BOTH a selection token AND a CV token
appear AND no nesting-disclosure token is anywhere in the document. A single
"within each training fold" / "nested cross-validation" sentence suppresses it.

Exit codes: 0 clean/report-only, 1 with --strict when any Major, 2 usage. Stdlib-only.

Usage:
    python3 check_cv_leakage.py --manuscript manuscript.md \
        [--out qc/cv_leakage.json] [--strict] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# A data-driven selection / construction step that must be nested inside CV.
SELECTION = re.compile(
    r"\bfeature\s+selection\b|\bselected\s+(?:the\s+)?(?:top\s+)?\d+\s+(?:features|variables|predictors)"
    r"|\blog[-\s]?odds\b(?=[^.\n]{0,120}\b(?:select|filter|rank|features?|vocabulary|words?|terms|tokens?|n-?grams?)\w*)"
    r"|\b(?:select|filter|rank)\w*\b[^.\n]{0,80}\blog[-\s]?odds\b|\bvocabulary\s+(?:construction|was\s+built|building)\b|\bbuilt\s+(?:a\s+)?vocabulary"
    r"|\bfeature\s+ranking\b|\bunivariate\s+(?:filter|screening|selection)\b|\btop[-\s]?k\s+features"
    r"|\bmutual[-\s]information\s+(?:selection|ranking)\b|\bchi[-\s]?square(?:d)?\s+selection"
    r"|\b(?:selected|chose|retained|kept)\s+(?:the\s+)?(?:most\s+)?(?:informative|discriminative|predictive)\s+features"
    r"|\bthreshold(?:ed|ing)?\b[^.\n]{0,40}\b(?:on|over|across|using)\s+the\s+(?:entire|full|whole|complete)\s+(?:data|dataset|cohort|corpus)"
    r"|\b(?:recursive\s+feature\s+elimination|RFE|Boruta)\b",
    re.IGNORECASE)

# A cross-validation evaluation.
CV = re.compile(
    r"\bcross[-\s]?validat(?:ion|ed)\b|(?<![\d.])\b\d+[-\s]?fold\b(?!\s+(?:\w+ly\s+)?(?:higher|lower|greater|larger|smaller|more|less|fewer|increas|decreas|reduc|chang|ris[ek]|excess|elevat|differen|coverage|dilution|enrich))|\bk[-\s]?fold\b"
    r"|\bleave[-\s]one[-\s]out\b|\bLOOCV\b|\bstratified\s+(?:\d+[-\s]?)?fold",
    re.IGNORECASE)

# Disclosure that the selection is correctly nested inside the CV training folds.
NESTING = re.compile(
    r"\bnested,?\s+(?:(?:repeated|stratified|patient-level|(?:\d+|k|two|three|four|five|ten)[-\s]?fold|\d+\s?[x\u00d7]\s?\d+|leave-one-out)\s+){0,3}(?:cross[-\s]?validat\w*|CV\b)"
    r"|\bwithin\s+each\s+(?:(?:training|outer|inner|cross[-\s]?validation|CV)\s+){0,3}fold\b|\binside\s+(?:the\s+)?training\s+(?:fold|partition|split)"
    r"|\bper[-\s]?fold\b|\bfold[-\s]specific\b|\bfor\s+each\s+(?:training\s+)?fold\b"
    r"|\bon\s+the\s+training\s+(?:fold|partition|split|set)\s+only\b"
    r"|\b(?:select(?:ed|ion)|RFE|Boruta)\b(?![^.\n]*\b(?:full|entire|whole|all)\s+(?:cohort|dataset|data|sample|patients))(?:(?!\band\b)[^.,;\n]){0,120}\b(?:exclusively|only|solely|confined|restricted|limited)\s+(?:\w+\s+)?(?:using|on|in|within|to|from)\s+the\s+training\s+(?:folds?|partitions?|splits?)\b"
    r"|\brefit(?:ted)?\s+within\b|\brepeated\s+(?:in|within|inside)\s+each\s+fold"
    r"|\bselection\s+was\s+(?:performed|done|repeated)\s+(?:in|within|inside)\s+each\b",
    re.IGNORECASE)


INTRODUCTION = re.compile(r"(?:\d+\.?\s+)?(?:introduction|background|objectives?|importance|references|bibliography)(?:\s+(?:and|&)\s+\w+)?[\s*:]*$", re.IGNORECASE)
PENALISED = re.compile(r"\b(?:LASSO|elastic[-\s]net|least\s+absolute\s+shrinkage)\b", re.IGNORECASE)
SELECTS = re.compile(r"\b(?:select|screen|retain|filter|identif|reduc|shr[iu]nk(?!age\s+and)|kept|keep|cho[os]|leaving|yield|non-?zero|signature)\w*(?!\s+operator)", re.IGNORECASE)
AS_A_MODEL = re.compile(
    r"\b(?:ridge|random\s+forests?|gradient[-\s]boost\w*|(?:Extreme|Light|Cat)\s*(?:gradient|GBM|boost)|XGBoost|support\s+vector|SVM|neural\s+networks?|"
    r"k-?nearest|naive\s+Bayes|decision\s+trees?|outperform\w*)\b|"
    r"\bmodels?\s+(?:\w+\s+){0,2}(?:using|with|by)\s+(?:elastic[-\s]net|LASSO)\b", re.IGNORECASE)


def _selects_with_penalty(text: str) -> "re.Match | None":
    """The first LASSO or elastic net that is not only a prediction model: "we compared LASSO, ridge and XGBoost"."""
    for m in PENALISED.finditer(text):
        a = max(text.rfind("\n", 0, m.start()), text.rfind(". ", 0, m.start())) + 1
        ends = [e for e in (text.find("\n", m.end()), text.find(". ", m.end())) if e >= 0]
        sentence = text[a:min(ends, default=len(text))]
        if not AS_A_MODEL.search(sentence) or (
                SELECTS.search(sentence) and re.search(r"\b(?:features?|variables?|predictors?|covariates?|parameters?|factors?|characteristics|coefficients?|items?|\w*markers?|genes?|proteins?)\b", sentence, re.IGNORECASE)):
            return m
    return None


REVIEW_TITLE = re.compile(r"(?<!\bfor\s)(?<!\bfor\sa\s)(?<!\bin\s)(?<!\bof\s)\b(?:systematic|scoping|umbrella|narrative)\s+(?:literature\s+)?review\b|\bmeta-?analys[ei]s\b", re.IGNORECASE)


# A review that also develops a model: "Development of a prognostic model and systematic review", "in our cohort".
OWN_MODEL_TITLE = re.compile(
    r"\b(?:develop\w*|deriv\w*|validat\w*|cohort|trial)\b[^:]*\b(?:and|with|plus)\s+(?:an?\s+)?(?:updated\s+)?(?:systematic|scoping|umbrella|narrative|meta-?analys)", re.IGNORECASE)
OWN_MODEL = re.compile(
    r"\b(?:in|from|on|using)\s+our\s+(?:own\s+)?(?:cohort|patients|data(?:set)?|institution|hospital)\b"
    r"|\bwe\s+(?:also\s+|then\s+)?(?:developed|trained|derived|built|fitted|enrolled|recruited)\b(?![^.\n]{0,60}\b(?:search|strateg|form|protocol|criteri))", re.IGNORECASE)


def own_text(text: str) -> str:
    """What this study did: no Introduction, tables or references; empty for a review of other studies."""
    lines, out, skip = text.splitlines(), [], 0
    title = next((x for x in lines if x.startswith("# ")), "")
    if (REVIEW_TITLE.search(title) and not re.search(r"\bstudy\s+(?:and|with)\b|\bautomat\w*", title, re.IGNORECASE)
            and not OWN_MODEL_TITLE.search(title) and not OWN_MODEL.search(text)):
        return ""
    for line in lines:
        h = re.match(r"(#{1,6})\s+\**\s*(.*)", line)
        if h and not (skip and len(h.group(1)) > skip):
            skip = len(h.group(1)) if INTRODUCTION.match(h.group(2)) else 0
        if not skip and not line.lstrip().startswith("|"):
            out.append(line)
    return "\n".join(out)


def check(text: str) -> list[dict]:
    text = own_text(text)
    sel = SELECTION.search(text) or _selects_with_penalty(text)
    cv = CV.search(text)
    if not (sel and cv):
        return []
    if NESTING.search(text):
        return []  # nesting is disclosed
    return [{
        "verdict": "CV_SELECTION_LEAKAGE",
        "severity": "Major",
        "detail": (f"a data-driven selection step ('{sel.group(0).strip()}') co-occurs with "
                   f"cross-validation ('{cv.group(0).strip()}') but no fold-nesting is disclosed "
                   f"(no 'within each fold' / 'nested CV'); if the selection was fit on the full "
                   f"dataset the CV metric is optimistically inflated — nest it in each training fold"),
        "where": text[max(0, sel.start() - 30):sel.end() + 50].replace("\n", " ").strip()[:170],
    }]


def analyze(manuscript: str) -> dict:
    p = Path(manuscript)
    if not p.is_file():
        sys.stderr.write(f"ERROR: manuscript not found: {manuscript}\n")
        sys.exit(2)
    claims = check(p.read_text(encoding="utf-8"))
    n_major = sum(1 for c in claims if c["severity"] == "Major")
    return {
        "manuscript": str(p),
        "claims": claims,
        "summary": {"n_claims": len(claims), "n_major": n_major, "n_flag": len(claims) - n_major,
                    "verdict": "MAJOR_CANDIDATE" if n_major else "OK"},
    }


def render(result: dict) -> str:
    lines = ["| Check | Severity | Detail |", "|---|---|---|"]
    for c in result["claims"]:
        lines.append(f"| {c['verdict']} | {c['severity']} | {c['detail']} |")
    if len(lines) == 2:
        lines.append("| (none) | — | no feature-selection-outside-CV leakage detected |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Feature-selection-outside-CV leakage gate (Phase 2.5 / data-prep).")
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--out", help="write JSON artifact to this path")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any Major claim exists")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout table")
    args = ap.parse_args()

    result = analyze(args.manuscript)

    if not args.quiet:
        print("=" * 44)
        print(" CV selection-leakage (§2.5 / data-prep)")
        print("=" * 44)
        print(render(result))
        print()
        if result["summary"]["n_major"]:
            print("MAJOR candidate: a selection step co-occurs with CV and no fold-nesting is disclosed.")
        else:
            print("OK: no feature-selection-outside-CV leakage detected.")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"detector": "check_cv_leakage", **result}, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"\nwrote {args.out}")

    return 1 if (args.strict and result["summary"]["n_major"]) else 0


if __name__ == "__main__":
    sys.exit(main())
