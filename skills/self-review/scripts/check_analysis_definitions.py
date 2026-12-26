#!/usr/bin/env python3
"""check_analysis_definitions.py — every analysis reported in Results must be
defined in Methods. A model with no outcome variable is not complex; it is
incomplete.

Twenty-four detectors in this skill ask whether a number is *correct*. None asks
whether the analysis that produced it was ever *defined*. This one does.

The failure it catches is not "the statistics are too advanced". It is a Cox model
whose dependent variable is never stated, and a calibration analysis whose
reference standard is, in a reviewer's words, "not defined anywhere". Both were
asked for twice in the rejection that motivated this gate, alongside "this section
is largely incomprehensible in its current form".

Load is the *cause*, not the crime. The same reviewer wrote: "too many analyses
have been performed and reported, resulting in a manuscript with multiple tables
and a lengthy Results section. This appears to have contributed to omissions of
critical information in the Materials and Methods section." A second reviewer, on
the same manuscript, listed the sensitivity analyses as a *strength*. So the count
is reported here as context (`ANALYSIS_LOAD`, informational) and never as a
verdict: a detector that punished the strength and missed the defect would be
worse than none.

Fires on:
  MODEL_NOT_IN_METHODS        a model reported in Results that Methods never
                              describes at all.
  MODEL_OUTCOME_UNDEFINED     a model described in Methods with no outcome /
                              dependent variable (and, for time-to-event, no time
                              variable) named anywhere near it.
  REFERENCE_STANDARD_UNDEFINED
                              discrimination (C-index / AUC) or calibration is
                              reported, but Methods names no reference standard or
                              observed outcome to score against.
  TIER_LABEL_UNDEFINED        a tier/group label (T1–T4, Group A, Class 2) carries
                              results but Methods never states its defining
                              criterion.
  ANALYSIS_LOAD               informational: distinct analyses + tables. Context
                              for the above, never a verdict on its own.

The first three are prompts to confirm (MINOR), not verdicts of error: Methods can
define an analysis in words that no pattern here knows, so read the Methods first.

Stdlib-only. Reads the manuscript, never writes it.

Usage:
  python3 check_analysis_definitions.py --manuscript paper.md [--strict] [--quiet] [--json]
Exit: 0, also with --strict, because no finding is MAJOR; 2 on input/usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict

# Journals name this section differently and a gate that cannot find it is a gate
# that silently passes. CHEST requires "Study Design and Methods"; others use
# "Subjects and Methods", "Design and Methods", "Methods and Materials".
METHODS_RE = re.compile(
    r"^#{1,4}\s*\**\s*(?:\d+\.?\s*)?"
    r"(?:(?:study\s+design|design|subjects?|patients?|participants?|materials?|"
    r"methods?)\s+and\s+)?"
    r"(?:methods?|materials?)\b", re.I | re.M)
RESULTS_RE = re.compile(r"^#{1,4}\s*\**\s*(?:\d+\.?\s*)?results?\b", re.I | re.M)
DISCUSSION_RE = re.compile(r"^#{1,4}\s*\**\s*(?:\d+\.?\s*)?discussion\b", re.I | re.M)

# Model families a reader must be told the outcome of.
MODELS = {
    "Cox proportional-hazards": r"\bCox\b(?!\s+calibration|\s*(?:[-–—&]|and)\s*Snell)(?:[^.]{0,40}?\b(?:model|regression|hazard))?",
    "Fine–Gray subdistribution": r"\bFine(?:[-–—\s]?|\s+(?:and|&)\s+)Gray\b|\bsubdistribution\s+hazards?\b",
    "logistic regression": r"\blogistic\s+regression\b",
    "Poisson / negative-binomial": r"\b(?:Poisson|negative[-\s]binomial)\s+(?:model|regression)\b",
    "linear / mixed model": r"\b(?:linear\s+mixed|mixed[-\s]effects)\s+model\b",
}

# Looser wordings that count as naming the model in Methods ("a mixed model with a random
# intercept"), but are too loose to be read as a model that carries results.
METHODS_ALIASES = {
    "Fine–Gray subdistribution": r"\bcompeting[-\s]risks?\s+(?:regression|model)",
    "linear / mixed model": r"\bmixed(?:[-\s]effects?)?\s+(?:linear\s+|regression\s+)?models?\b|\brandom\s+(?:intercept|slope)",
}

# "Primary outcomes were compared using Cox regression" names no outcome.
_NOT_ONLY_ANALYSED = (r"(?!(?:\w+ly\s+|then\s+|also\s+|not\s+)*(?:analy[sz]|compar|assess|evaluat|model|test|adjust|"
                      r"summar|report|collect|examin|record|obtain|retriev|extract|ascertain|adjudicat|pre-?specif|follow|blind|mask|investigat|measur|calculat|censor|express|present|stratif|dichotomi|availab|explorator|tabulat|missing|good|poor|excellent|favou?rable|comparable|similar|better|worse))")
# Methods must say what the model predicts.
OUTCOME_DECL_RE = re.compile(
    r"\b(?:"
    r"outcome\s+(?:was|were|is|variable|of\s+interest)|"
    r"dependent\s+variable|"
    r"event\s+of\s+interest|"
    r"(?:primary|secondary)\s+(?:endpoint|outcome)\s+(?:was|were|is)|"
    r"time[-\s]to[-\s]\w+|"
    r"time\s+(?:variable|scale|origin)|"
    r"modell?ed\s+(?:the\s+)?(?:time\s+to|risk\s+of|hazard\s+of|odds\s+of)|"
    r"the\s+outcome\s+for\s+(?:the|this)|"
    r"failure\s+time|"
    r"(?:primary|secondary)\s+(?:end\s?-?points?|outcomes?)(?:\s+measures?)?"
    r"(?:\s+(?:was|were|is|are|consisted|included|comprised)\s+" + _NOT_ONLY_ANALYSED + r"|\s*:)|"
    r"outcome\s+measures?\s+(?:was|were|is|are|included)\s+" + _NOT_ONLY_ANALYSED + r"|"
    r"outcomes\s+(?:were|are|included|comprised)\s+" + _NOT_ONLY_ANALYSED + r"|"
    r"(?:predict\w*|estimat\w+|modell?ed|calculat\w+)\s+(?:the\s+|a\s+|each\s+\w+['’]s\s+)?(?:\w+\s+)?"
    r"(?:probabilit(?:y|ies)|risks?|odds)\s+of\s+(?!(?:an?\s+|the\s+)?(?:bias|agreement|type|error|confounding|false|overfitting))|"
    r"probability\s+(?:estimates?\s+)?of\s+(?:being|having|developing|dying|experiencing)|"
    r"probability\s+estimates?\s+of|"
    r"censor\w+\s+at"
    r")(?:\b|(?<=\W))", re.I)

# Discrimination / calibration need something to be scored against.
PERF_RE = re.compile(
    r"\b(?:C[-\s]?index|c[-\s]?statistic|Harrell'?s?\s+C|Uno'?s?\s+C|"
    r"AUROC|AUC\b|discrimination|calibration|Brier\s+score|"
    r"calibration\s+(?:slope|plot|curve))\b", re.I)
REFSTD_DECL_RE = re.compile(
    r"\b(?:"
    r"reference[-\s]+standard|ground[-\s]+truth|gold[-\s]+standard|"
    r"(?:diagnos\w+|patholog\w+|histo\w+|biops\w+|consensus|follow[-\s]?up|surgery|angiography)\s+(?:\w+\s+){0,3}"
    r"(?:served|used|regarded|considered)\s+as\s+(?:the\s+)?reference(?!\s+(?:group|categor|level))|"
    r"final\s+diagnos[ei]s|"
    r"(?:with|against|to)\s+the\s+(?:\w+['’]s?\s+)?(?:clinical|histolog\w+|histopatholog\w+|patholog\w+)\s+(?:\w+\s+)?diagnos[ei]s|"
    # Not the expected and observed frequencies of a chi-square test.
    r"(?:expected|predicted)\s+(?!(?:cell\s+)?(?:frequenc|counts?\b))(?:\w+\s+){0,3}(?:to|and|versus|vs\.?|against|with)\s+"
    r"(?:the\s+)?observed(?!\s+(?:cell\s+)?(?:frequenc|counts?\b))|"
    r"observed\s+(?!(?:cell\s+)?(?:frequenc|counts?\b))(?:\w+\s+){0,3}(?:to|and|versus|vs\.?|against|with)\s+"
    r"(?:the\s+)?(?:expected|predicted)(?!\s+(?:cell\s+)?(?:frequenc|counts?\b))|"
    r"observed\s+(?:outcome|event|risk|proportion)s?|"
    r"predicted\s+(?:versus|vs\.?|against)\s+observed|"
    r"against\s+the\s+observed|"
    r"compared\s+with\s+(?:the\s+)?observed"
    r")\b", re.I)

TIER_LABEL_RE = re.compile(r"\b([TC][1-9]|Group\s+[A-D]|Class\s+[1-4]|Tier\s+[1-4])\b")
# A tier is defined when its label sits next to a criterion: "T1 (≥6.5 mg/dL)", "T1 = ...",
# "T1 was defined as", "Group C (5.5–6.4)".
TIER_DEF_TMPL = (r"{lab}\s*(?:\(|,|:|=|\bwas\s+defined\b|\bwere\s+defined\b|\bdenote|\brefer)"
                 r"[^.\n]{{0,60}}?(?:[<>≥≤]|\d|\bmm\b|\bcm\b|defined)")

# "T1-weighted" is an MRI sequence and "stage T1" a tumour stage. Neither is a tier that the paper made
# up, so a text that uses the label in one of those senses owes no cut-off for it.
MRI_LABEL_RE = re.compile(
    r"\b(T[12])(?:\*|\s*(?:[-–/]\s*T?[12]?\s*)?(?:[-–\s]\s*)?(?:weighted|FLAIR|w\b|WI\b|mapping|maps?\b|signal|"
    r"hyperintens|hypointens|relax|contrast|sequence|images?\b|imaging|MRI?\b|black\s+holes?))|"
    r"\bFLAIR\s*(?:,|/|and|or)\s*(T[12])\b|\b(T[12])\s*(?:,|/|and|or)\s*(?:T[12]|FLAIR)[-\s]*(?:weighted|images?\b|FLAIR|sequence)", re.I)
TUMOUR_STAGE_RE = re.compile(r"\bstages?\s+[cpy]*T[1-4]|\b[cpy]+T[1-4]|\bT[1-4][a-d]?\s?N[0-3x]\b|\bT\s+(?:stage|categor)")


VERTEBRA_RE = re.compile(r"\bT\d{1,2}\s*[-–/]\s*[TL]\d{1,2}\b[^.\n]{0,40}\bvertebra|\bvertebra\w*\s*\(?T\d{1,2}\b|\bT\d{1,2}\s+to\s+L\d\b", re.I)


def _borrowed_labels(text: str) -> set[str]:
    """T labels that the text uses for an MRI sequence, a tumour stage or a vertebra."""
    text = re.sub(r"[ \t]{2,}", " ", text)
    out = {g.upper() for m in MRI_LABEL_RE.finditer(text) for g in m.groups() if g}
    if re.search(r"\b(?:tertiles?|tiers?)\s*[(:,]?\s*T[1-3]\b", text, re.I):
        out = set()  # "tertiles T1, T2 and T3" in a paper that also has T1-weighted images
    if VERTEBRA_RE.search(text):
        out |= {f"T{i}" for i in range(1, 10)}
    return out | ({"T1", "T2", "T3", "T4"} if TUMOUR_STAGE_RE.search(text) and not re.search(r"\btertiles?\b|\btiers?\b", text, re.I)
                  else set())


# "| Logistic regression | 16 (47) |": a category that is counted, not a model that gives a result.
COUNT_CELL_RE = re.compile(r"\d[\d,\s]*(?:\(\s*\d+(?:[.·]\d+)?\s*%?\s*\))?")


# "| Wen et al, 2017 [45] | ..." and "used in 78% (40/51) of models": the models of reviewed studies.
CITED_ROW_RE = re.compile(r"\[\d+\]|\bet\s+al\b", re.I)
SHARE_OF_STUDIES_RE = re.compile(r"\d\s*%?\s*(?:\(\d+/\d+\)\s*)?of\s+(?:the\s+|these\s+)?(?:included\s+|reviewed\s+|eligible\s+|identified\s+|published\s+)?(?:models|studies|papers)\b", re.I)


def _carries_results(rx: "re.Pattern", results: str) -> "re.Match | None":
    """The first match that gives a result of this paper, not of the studies that it reviews."""
    for m in rx.finditer(results):
        start = results.rfind("\n", 0, m.start()) + 1
        end = results.find("\n", m.end())
        row = results[start:end if end >= 0 else len(results)].strip()
        if row.startswith("|"):
            cells = [c.strip() for c in row.strip("|").split("|")]
            values = [c for c in cells if c and c != cells[0]]
            if CITED_ROW_RE.search(cells[0]) and not rx.search(cells[0]):
                continue
            if (rx.search(cells[0]) and any("(" in c for c in values)
                    and all(COUNT_CELL_RE.fullmatch(c) for c in values)):
                continue
        elif SHARE_OF_STUDIES_RE.search(re.split(r"\.\s", row[m.start() - start:])[0]):
            continue
        return m
    return None


SENS_RE = re.compile(
    r"\b(?:sensitivity\s+analys[ie]s|subgroup\s+analys[ie]s|landmark\s+analys[ie]s|"
    r"competing[-\s]risk\w*|robustness\s+(?:check|analys[ie]s)|"
    r"meta[-\s]regression|leave[-\s]one[-\s]out|E[-\s]value)\b", re.I)
TABLE_RE = re.compile(r"^\s*\**\s*Table\s+\d+\b", re.I | re.M)


CONFIRM_KINDS = ("MODEL_NOT_IN_METHODS", "MODEL_OUTCOME_UNDEFINED", "REFERENCE_STANDARD_UNDEFINED")


@dataclass
class Finding:
    kind: str
    severity: str
    line: int
    detail: str


@dataclass
class Report:
    source: str
    load: dict = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    @property
    def n_major(self) -> int:
        return sum(1 for f in self.findings if f.severity == "MAJOR")

    @property
    def verdict(self) -> str:
        """These are prompts to look, not proof: Methods can define an analysis in words that no
        pattern here knows. In 30 published papers, all 19 findings that were read were false alarms."""
        return "CONFIRM DEFINITIONS" if any(f.kind in CONFIRM_KINDS for f in self.findings) else "OK"


ABSTRACT_RE = re.compile(r"^(#{1,6})\s*\**\s*(?:structured\s+)?(?:abstract|summary)\s*\**\s*:?\s*\**\s*$", re.I | re.M)


def _blank_abstract(text: str) -> str:
    """The text with a structured abstract blanked out, line breaks and offsets kept.

    A structured abstract has its own Methods and Results. Reading those as the paper's sections
    reports every definition as missing that the body gives in full.
    """
    a = ABSTRACT_RE.search(text)
    if not a:
        return text
    level = len(a.group(1))
    end = re.search(rf"^#{{1,{level}}}\s", text[a.end():], re.M)
    if not end:
        return text
    stop = a.end() + end.start()
    out = text[:a.start()] + re.sub(r"[^\n]", " ", text[a.start():stop]) + text[stop:]
    return out if METHODS_RE.search(out) and RESULTS_RE.search(out) else text


def _sections(text: str) -> tuple[str, str]:
    """Return (methods, results). Empty strings when a heading is absent."""
    m = METHODS_RE.search(text)
    r = RESULTS_RE.search(text)
    d = DISCUSSION_RE.search(text)
    methods = text[m.end(): r.start()] if m and r and r.start() > m.start() else (
        text[m.end():] if m else "")
    if r:
        results = text[r.end(): d.start()] if d and d.start() > r.start() else text[r.end():]
    else:
        results = ""
    return methods, results


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def audit(text: str, source: str) -> Report:
    rep = Report(source=source)
    text = _blank_abstract(text)
    methods, results = _sections(text)
    if not methods or not results:
        rep.findings.append(Finding(
            "SECTIONS_NOT_FOUND", "MINOR", 1,
            "could not locate both a Methods and a Results heading; "
            "the definition cross-check needs both"))
        return rep

    m_off = text.index(methods) if methods else 0
    outcome_declared = bool(OUTCOME_DECL_RE.search(methods))

    # --- models -----------------------------------------------------------
    for label, pat in MODELS.items():
        rx = re.compile(pat, re.I)
        in_results = _carries_results(rx, results)
        m_hits = list(rx.finditer(methods))
        alias = METHODS_ALIASES.get(label)
        if in_results and not m_hits and alias:
            m_hits = list(re.finditer(alias, methods, re.I))
        if in_results and not m_hits:
            rep.findings.append(Finding(
                "MODEL_NOT_IN_METHODS", "MINOR",
                _line_of(text, text.index(results) + in_results.start()),
                f"a {label} model appears in Results but Methods does not name it — confirm that Methods describes it"))
            continue
        if not m_hits:
            continue
        # Search the WHOLE Methods section, not a window around the model. A
        # manuscript that declares its outcome once under "Outcomes" and then
        # specifies models under "Statistical Analysis" is doing it *correctly*;
        # a windowed search punishes the recommended structure.
        if not outcome_declared:
            rep.findings.append(Finding(
                "MODEL_OUTCOME_UNDEFINED", "MINOR",
                _line_of(text, m_off + m_hits[0].start()),
                f"a {label} model is specified and no outcome / dependent variable "
                f"was recognised in Methods — confirm that Methods states the event and, for time-to-event, the time "
                f"variable and the censoring rule"))

    # --- discrimination / calibration -------------------------------------
    # "Reference standard" is diagnostic-accuracy vocabulary. A prognostic model
    # scores its predictions against the outcome it already declared, so a declared
    # outcome satisfies this too. Fire only when neither exists.
    perf_hit = PERF_RE.search(results) or PERF_RE.search(methods)
    if perf_hit and not REFSTD_DECL_RE.search(methods) and not outcome_declared:
        where = results if PERF_RE.search(results) else methods
        base = text.index(where)
        rep.findings.append(Finding(
            "REFERENCE_STANDARD_UNDEFINED", "MINOR",
            _line_of(text, base + PERF_RE.search(where).start()),
            "discrimination and/or calibration are reported, but no reference standard or "
            "observed outcome was recognised in Methods — confirm that Methods says what the predictions "
            "were scored against"))

    # --- tier labels -------------------------------------------------------
    used = {m.group(1) for m in TIER_LABEL_RE.finditer(results)} - _borrowed_labels(text)
    for lab in sorted(used):
        rx = re.compile(TIER_DEF_TMPL.format(lab=re.escape(lab)), re.I)
        if not rx.search(methods):
            first = TIER_LABEL_RE.search(results)
            rep.findings.append(Finding(
                "TIER_LABEL_UNDEFINED", "MINOR",
                _line_of(text, text.index(results) + (first.start() if first else 0)),
                f"'{lab}' carries results but Methods never states its defining "
                f"criterion — give the range or rule, and prefer the criterion itself "
                f"over an invented label"))

    # --- load (context only, never a verdict) ------------------------------
    n_models = sum(1 for pat in MODELS.values()
                   if re.search(pat, methods + results, re.I))
    n_sens = len({m.group(0).lower() for m in SENS_RE.finditer(methods + results)})
    n_tables = len(TABLE_RE.findall(text))
    rep.load = {"model_families": n_models, "auxiliary_analyses": n_sens, "tables": n_tables}
    rep.findings.append(Finding(
        "ANALYSIS_LOAD", "INFO", 0,
        f"{n_models} model famil{'y' if n_models == 1 else 'ies'}, {n_sens} auxiliary "
        f"analys{'is' if n_sens == 1 else 'es'}, {n_tables} table{'' if n_tables == 1 else 's'}. "
        f"Load is context, not a verdict — but it is what crowds the Methods until "
        f"definitions fall out. If the checks above fired, look here first."))
    return rep


def format_report(rep: Report, color: bool) -> str:
    tag = {"OK": "\033[92m", "CONFIRM DEFINITIONS": "\033[93m"}.get(rep.verdict, "") if color else ""
    end = "\033[0m" if color else ""
    out = [f"{tag}== {rep.verdict} =={end}  {rep.source}"]
    if rep.load:
        out.append(f"load: models={rep.load['model_families']} "
                   f"auxiliary={rep.load['auxiliary_analyses']} tables={rep.load['tables']}")
    majors = [f for f in rep.findings if f.severity != "INFO"]
    if not majors:
        out.append("no missing definition was recognised.")
    for f in sorted(rep.findings, key=lambda x: (x.severity == "INFO", x.line, x.kind)):
        out.append(f"[{f.severity}] {f.kind} L{f.line}  {f.detail}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manuscript", required=True, help="manuscript markdown/text")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any MAJOR finding (none is MAJOR now; kept for callers)")
    ap.add_argument("--quiet", action="store_true", help="suppress the report; exit code only")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a text report")
    args = ap.parse_args(argv)
    try:
        text = open(args.manuscript, encoding="utf-8").read()
    except OSError as e:
        print(f"error: cannot read manuscript: {e}", file=sys.stderr)
        return 2
    rep = audit(text, args.manuscript)
    if not args.quiet:
        if args.json:
            print(json.dumps({"detector": "check_analysis_definitions",
                              "source": rep.source, "verdict": rep.verdict,
                              "load": rep.load,
                              "findings": [asdict(f) for f in rep.findings]},
                             ensure_ascii=False, indent=2))
        else:
            print(format_report(rep, color=sys.stdout.isatty()))
    return 1 if (args.strict and rep.n_major) else 0


if __name__ == "__main__":
    raise SystemExit(main())
