#!/usr/bin/env python3
"""CRediT integrity — a contribution taxonomy is a factual claim, published with the paper.

WHY THIS EXISTS

CRediT terms are printed in the published record and every co-author sees them, but nothing
ties a term to anything. During one byline negotiation three terms were requested for an
author in sequence — Visualization, then Methodology, then Formal analysis — each after the
previous was checked against the project record and found unsupported: the author's
tracked-changes file contained zero embedded images and left the figure legends untouched,
the analysis protocol was frozen two days before they joined, and the coding was recorded as
two named coders whose blind passes predated their arrival. A fourth term, Conceptualization,
turned out to be *entirely* legitimate — it rested on work that happens off-repo, in email
and meetings. The pattern was a taxonomy expanding to justify a position rather than to
describe work, and the honest version of it is indistinguishable from the legitimate one
without evidence.

WHAT IS DELIBERATELY OUT OF SCOPE

**Author order and equal-contribution designation are not gated here and never will be.**
Those are negotiated, and negotiation is legitimate. Only the taxonomy — a factual claim
about who did what — is checked. Conflating the two is why they get edited as one block.

WHAT IS CHECKED, AND WHY EACH IS SAFE

Three of the four verdicts need nothing but the manuscript, so they hold on any project:

  CREDIT_TERM_INVALID (major)
      A section that calls itself CRediT uses a term outside the official fourteen.
      "Statistical analysis", "Manuscript writing" and "Study design" are the usual ones —
      they read as CRediT and are not, and a journal that asks for CRediT wants the fourteen.

  CREDIT_INITIALS_UNRESOLVED (major)
      Initials in the contributions section that match no author, or match two. This is what
      a byline change actually leaves behind: an author is removed or reordered and their
      initials keep working somewhere in the paragraph.

  CREDIT_AUTHOR_UNLISTED (major)
      A byline author with no contribution attributed anywhere. Under ICMJE every author must
      have contributed; a name with no term is either an authorship problem or an edit that
      dropped a clause.

  CREDIT_UNCORROBORATED (prompt — never a blocker)
      A term whose footprint is absent. Two sources, both optional and neither invented:
      the manuscript itself (Visualization claimed on a paper with no figures; Software with
      no code availability statement) and, if the project keeps one, a contribution record
      passed with --contribution-record. A missing record simply means this half does not run.

WHY THE LAST ONE CANNOT BE A BLOCKER

Real contributions happen off-repo. The one term in the incident above that WAS supported —
Conceptualization — had no artifact in the repository at all; it lived in email and in a
critique that drove a restructure. A gate that failed the build on that would be wrong, and
would teach its user to disable it. So it asks for the artifact or an attestation, and gets
out of the way.

WHAT IS NOT BUILT, AND WHY

The original proposal wanted Visualization corroborated against a *figure provenance table*
and Formal analysis against an *analysis record*. Neither convention exists in this toolkit.
Building against them would mean inventing the convention and then gating against our own
invention. Instead --contribution-record accepts a record if the project already keeps one,
and asserts nothing when it does not.

Usage:
    check_credit_integrity.py --manuscript m.md [--contribution-record contributions.yaml]
        [--out qc/credit_integrity.json] [--quiet]

Exit 0 clean, 1 any finding (majors and prompts alike — the caller decides severity from the
JSON), 2 no CRediT section to check, or a section whose contributors could not be compared with the
byline. Stdlib only; .docx via python-docx when available.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

DETECTOR = "check_credit_integrity"

# The fourteen. https://credit.niso.org/ — this list is the standard, not a house style.
CREDIT_TERMS = {
    "conceptualization": "Conceptualization",
    "data curation": "Data curation",
    "formal analysis": "Formal analysis",
    "funding acquisition": "Funding acquisition",
    "investigation": "Investigation",
    "methodology": "Methodology",
    "project administration": "Project administration",
    "resources": "Resources",
    "software": "Software",
    "supervision": "Supervision",
    "validation": "Validation",
    "visualization": "Visualization",
    "writing original draft": "Writing – original draft",
    "writing review editing": "Writing – review & editing",
}
# Near-misses that read as CRediT but are not, mapped to what was meant. Naming them is the
# difference between "invalid" and a usable message.
NEAR_MISS = {
    "statistical analysis": "Formal analysis",
    "statistics": "Formal analysis",
    "analysis": "Formal analysis",
    "study design": "Conceptualization or Methodology",
    "design": "Conceptualization or Methodology",
    "manuscript writing": "Writing – original draft",
    "writing": "Writing – original draft or Writing – review & editing",
    "drafting": "Writing – original draft",
    "revision": "Writing – review & editing",
    "critical revision": "Writing – review & editing",
    "data collection": "Investigation or Data curation",
    "data analysis": "Formal analysis",
    "interpretation": "Formal analysis or Validation",
    "literature search": "Investigation",
    "figure preparation": "Visualization",
    "final approval": "Writing – review & editing",
}

CREDIT_HEADING_RE = re.compile(
    r"^#{1,6}\s*\*{0,2}\s*(?:Author(?:s|ship)?[’'\s]*\s*contributions?(?:\s+statements?)?|Contributions?\s+of\s+(?:the\s+)?authors|"
    r"Contributors(?:hip)?(?:\s+statement)?|CRediT[^\n]*)\s*:?\s*\*{0,2}\s*:?\s*$",
    re.M | re.I)
IMG_LINK_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
FIGURE_CAPTION_RE = re.compile(r"^\s*\**\s*(?:Figure|Fig\.?)\s*\d+\b", re.M | re.I)
CODE_AVAIL_RE = re.compile(r"^#{1,6}\s*\*{0,2}\s*Code Availability", re.M | re.I)
# "R. Cortese", "M.P. Amato", "Y. Lai": initials with the surname written out.
SURNAME_STYLE_RE = re.compile(r"\b(?:[A-Z]\.[-\s]?){1,3}\s?((?:(?:de|van|von|der|den|di|da|la|le|el)\s+)*[^\W\d_][\w'’-]+)")


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        try:
            import docx  # type: ignore
        except ImportError:
            print(f"ERROR: reading {path.name} needs python-docx", file=sys.stderr)
            raise SystemExit(2)
        return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    return path.read_text(encoding="utf-8", errors="replace")


def credit_heading(md: str) -> re.Match | None:
    """The heading of the contributions section. "Contributors" may list a study group, so it counts only without another."""
    found = list(CREDIT_HEADING_RE.finditer(md))
    return next((m for m in found if not re.match(r"[#\s*]*Contributors\b", m.group(0), re.I)), found[0] if found else None)


def credit_section(md: str) -> str | None:
    m = credit_heading(md)
    if not m:
        return None
    rest = md[m.end():]
    nxt = re.search(r"^#{1,6}\s", rest, re.M)
    return (rest[: nxt.start()] if nxt else rest).strip()


def norm_term(t: str) -> str:
    n = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", t.lower())).strip()
    # "Writing—original draft preparation" is MDPI's rendering of "Writing – original draft", not a
    # fifteenth term. The trailing noun is house style, so it is normalised away rather than
    # reported as a near miss.
    return re.sub(r" preparation$", "", n)


def without_accents(s: str) -> str:
    """"Àlex Rovira" signs as "A. Rovira"."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def initials_of(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    return "".join(p[0].upper() + "." for p in parts)


def byline_block(md: str) -> str:
    """The manuscript head, before the first section, without the title."""
    head = md[: md.index("\n## ")] if "\n## " in md else md[:1500]
    return re.sub(r"^#\s+.*$", "", head, count=1, flags=re.M)


LOOKS_LIKE_NAME_RE = re.compile(r"\s*[^\W\d_a-z]\S*\s+(?:\S+\s+)*(?:[a-z]{1,3}-)?[^\W\d_a-z]")
AFFILIATION_RE = re.compile(r"\b(?:Department|Division|Univers\w+|Hospital|Institut\w*|Cent(?:er|re)|School|College|Faculty|"
                            r"Clinic|Republic|Address|Correspond\w*|Medicine|Radiology)\b", re.I)


def without_markup(block: str) -> str:
    """The byline without what stands beside a name: links, "$^{1}$", "<sup>1</sup>", "^a,b^", "[1,2]" and "M.D."."""
    # "[Jane Doe](https://orcid.org/...)" keeps the name; "[ORCID](https://...)" and an image say nothing.
    block = re.sub(r"!?\[([^\]\n]*)\]\([^)\n]*\)", lambda m: m.group(1) if LOOKS_LIKE_NAME_RE.match(m.group(1)) else " ", block)
    block = re.sub(r"<(su[pb])>.*?</\1>|<[^>\n]*>|\$[^$\n]{1,20}\$|\\textsuperscript\{[^}\n]*\}|\^[^^\n]{1,12}\^|"
                   r"\[[\d\s,^*†‡§¶a-z-]{1,12}\]", " ", block)
    block = re.sub(r"^\W*Authors?\s*:", " ", block, flags=re.M)
    return re.sub(r"\b(?:M\.\s?D|Ph\.\s?D|M\.\s?Sc?|M\.\s?P\.\s?H|D\.\s?O|R\.\s?N)\.(?=\W*(?:[,;]|\band\b|$|M\.|Ph\.))|[*_`^~†‡§¶\d]", " ",
                  block, flags=re.M)


def author_names(md: str) -> list[str]:
    """The authors, from the first line with two capitalised names, or from a list with one name a line.
    Affiliations below them ("Republic of Korea") are not names."""
    # A byline wrapped after a comma is one line.
    block = re.sub(r"(?:(?<=[,;&])|(?<=\band))[ \t]*\n(?=[ \t]*\S)", " ", without_markup(byline_block(md)))
    lines = [[n.strip() for n in re.split(r"[,;|\u00b7\u2022]|\band\b|&", x)] for x in block.splitlines()]
    # "Paul Rossi on behalf of the ABC Study Group" is Paul Rossi; "A Randomized, Double-Blind Trial" is a subtitle.
    lines = [[re.sub(r"^[-•.)\s]+|\s+(?:on behalf of|for the)\b.*", "", n) for n in x] for x in lines]
    lines = [[n for n in x if not re.search(r"\b(?:Trial|Randomi[sz]ed|Blind|Review|Analysis|Cohort)\b", n)] for x in lines]
    named = [[n for n in x if LOOKS_LIKE_NAME_RE.match(n) and not AFFILIATION_RE.search(n)] for x in lines]
    together = next((x for x in named if len(x) >= 2), None)
    return together or [x[0] for x, whole in zip(named, lines) if x and not AFFILIATION_RE.search(" ".join(whole))]


# One syllable of a romanised Chinese or Korean given name.
_PINYIN = r"(?:[bpmfdtnlgkhjqxrzcsyw]|zh|ch|sh)?(?:iang|iong|uang|ang|eng|ing|ong|iao|ian|uai|uan|ai|ei|ao|ou|an|en|in|un|ia|ie|iu|ua|uo|ui|ue|er|yu|a|o|e|i|u|v)"
_KOREAN = r"(?:kk|tt|pp|ss|jj|ch|sh|[gkndtrlmbpsjhyw])?(?:yeo|yoo|yae|eo|eu|ae|oo|ee|ya|ye|yo|yu|wa|wo|we|wi|oe|ui|a|e|i|o|u)(?:ng|[nkgmlpbthr])?"
_KOREAN_SURNAME = re.compile(
    r"(?:Kim|Lee|Yi|Rhee|Park|Pak|Choi|Choe|Jung|Jeong|Chung|Kang|Cho|Jo|Yoon|Yun|Jang|Chang|Lim|Im|Han|Oh|Seo|Suh|Shin|"
    r"Kwon|Hwang|Ahn|An|Song|Yoo|Yu|Ryu|Hong|Jeon|Chun|Ko|Koh|Moon|Yang|Son|Bae|Baek|Paik|Heo|Hur|Nam|Noh|Roh|Ha|Joo|Ju|"
    r"Woo|Koo|Ku|Min|Na|Ji|Cha|Um|Eom|Sung|Do|Byun|Bang|Pyo|Ku|Shim|Sim|Won|Chae|Cheon|Ma|Seok|Ok|Kwak|Huh|Maeng|Jin)$", re.I)
# "M.J.G." for Maria Jose Garcia Lopez: read only when both last words are family names of this kind, since "Mary Jane Grace
# Tanaka" has one family name and may not leave it out.
_IBERIAN_SURNAME = re.compile(
    r"(?:\w{2,}[eio]z|Garcia|Romero|Torres|Moreno|Navarro|Molina|Ortega|Delgado|Castro|Rubio|Marin|Blanco|Serrano|Medina|Cortes|Castillo|"
    r"Guerrero|Lozano|Cano|Prieto|Calvo|Vidal|Reyes|Aguilar|Herrera|Flores|Rivera|Vargas|Rojas|Mendoza|Morales|Ramos|Silva|Santos|"
    r"Oliveira|Souza|Sousa|Pereira|Costa|Ferreira|Rodrigues|Almeida|Carvalho|Gomes|Martins|Fernandes|Lopes|Alves|Ribeiro|Barbosa|Pinto|Guzman)$", re.I)
_DEGREE = re.compile(r"(?:MNutr|MBChB|MEd|MRes|DPhil|MMed|EdD|ScD|DSc|DVM|FRCS|FRCP|BSN|MSN|RD|MD|PhD|MSc|MS|MPH|MBBS|BS|BSc|MA|RN|NP|DNP|APRN|DDS|FRCR|FRCPC|FACR|Jr|Sr|II|III|DrPH|PharmD|MBA|DSc)$")
GROUP_RE = re.compile(r"\b(?:Group|Consortium|Investigators?|Collaborat\w+|Network|Committee|Alliance|Initiative|Team|Society)\b|"
                      r"\bon behalf of\b|\bfor the\b", re.I)


def _splits(word: str, surname: str) -> list[list[str]]:
    """The ways one word of a given name can shorten: "Minghao" to M or M.H., "JianPing" to J or J.P."""
    out = [[word]]
    camel = re.findall(r"[A-Z][a-z]+", word)
    if len(camel) > 1 and "".join(camel) == word:
        out.append(camel)
    low = word.lower()
    romanised = ([_PINYIN] if re.fullmatch(f"(?:{_PINYIN}){{1,2}}", surname.lower()) else []) + (
        [_KOREAN] if _KOREAN_SURNAME.match(surname) else [])
    for syllable in romanised:
        for i in range(1, len(low)):
            if not re.fullmatch(syllable, low[:i]):
                continue
            if re.fullmatch(syllable, low[i:]):
                out.append([word[:i], word[i:]])
            out += [[word[:i], word[i:j], word[j:]] for j in range(i + 1, len(low))
                    if re.fullmatch(syllable, low[i:j]) and re.fullmatch(syllable, low[j:])]
    return out


def name_forms(name: str, syllables: bool = True) -> list[list[str]]:
    """Every list of words whose first letters may stand for this author, nicknames and particles in or out."""
    words = [w for w in re.split(r"[\s\-\u2010\u2011\u2013.]+", without_accents(name)) if w.strip("()") and not _DEGREE.match(w)]
    if not 2 <= len(words) <= 8:
        return []
    forms: list[list[str]] = [[]]
    for i, w in enumerate(words):
        bare = w.strip("()")
        prefix = re.match(r"([OD])['\u2019]([A-Z].*)|(Ma?c)([A-Z].*)|([A-Z][a-z]{1,3})([A-Z][a-z].*)", bare)
        ways = [[bare]] if i == len(words) - 1 or not syllables else _splits(bare, words[-1])
        if prefix:  # "S.O.B." or "S.OB." for Sean O'Brien
            ways = ways + [[g for g in prefix.groups() if g]]
        if i and i == len(words) - 1 and re.fullmatch(r"[A-Z]{2,3}", bare):  # "Sreeram MP" signs as "SMP"
            ways = ways + [list(bare)]
        if w.startswith("(") or (w[0].islower() and i):
            ways = ways + [[]]
        forms = [f + way for f in forms for way in ways][:400]
    # "KOA" for Khaldoon O. Al-Nosairy, "SKF" for Sofia K. Forslund-Startceva: a family name with a hyphen may be one letter.
    if m := re.search(r"\s([^\s\-\u2010\u2011\u2013]+)[\-\u2010\u2011\u2013]([^\s\-\u2010\u2011\u2013]+)$", without_accents(name)):
        if [m[1], m[2]] == words[-2:] and len(words) > 2:
            forms += [f[:-2] + [f"{m[1]}-{m[2]}"] for f in list(forms) if f[-2:] == words[-2:]]
    return forms


# "A.B.C.", "Y.-R.J.W.", "D.v.d.V.", "L.Ki.", "YY.W.", "L. Z.", "J. T.-S.", and "Y.K.K" or "T.W-C." with one point missing.
_PIECE = r"(?:Ma?c[A-Z]|[A-Z]{1,2}[a-z]{0,2})"
TOKEN_RE = re.compile(
    rf"(?<![\w.-])(?:{_PIECE}\.(?:-?(?:{_PIECE}|[a-z]{{1,3}})(?:\.|-(?=[A-Z]\.))){{0,6}}-?(?:{_PIECE}\.|[A-Z](?![\w.]))|[A-Z]\.(?: [A-Z]\.(?:-[A-Z]\.)?){{1,3}})")
# Written like initials, and usually nobody's.
NOT_INITIALS = {"US", "UK", "USA", "UAE", "EU", "PHD", "MD", "MSC", "BSC", "DPHIL", "EG", "IE", "NO", "DRS"}


def token_parts(token: str) -> list[str]:
    parts = [p for p in re.split(r"[.\s-]+", token) if p]
    out: list[str] = []
    for p in parts:
        out += [p[0], p[1:]] if re.fullmatch(r"[A-Z]{2}", p) else [p]
    # "L.Li.W." beside "L.La.W.": the longer part repeats the letter before it.
    return [p for i, p in enumerate(out) if not (i + 1 < len(out) and len(p) == 1 and len(out[i + 1]) > 1
                                                 and out[i + 1][0] == p and len(out) > 2)]


# Initials without points: "DY", "CTF", "EvdG", "JBo", "XWY", "J-HK".
# A digit after them tells two authors apart ("YL1"), "S-hL" is Sook-hyun Lee, and "editing.AT:" lacks a space.
UNDOTTED_RE = re.compile(r"(?:(?<![\w.\-/])|(?<=[a-z]{2}\.))(?:[A-Z]-[a-z][A-Z]|[A-Z][A-Za-z]{0,4}(?:-?[A-Z][a-z]{0,2}){1,4})(?=[1-9]?(?![\w\-/]|\.\w)|-(?:\s|$))")
# Capitals that stand in such sections and are nobody's initials, unless an author has them.
ACRONYMS = NOT_INITIALS | {"CT", "MR", "MRI", "PET", "AI", "ML", "DL", "IT", "LLM", "IRB", "ICMJE", "PRISMA", "ROI", "RCT", "EEG", "ECG", "ICU",
                           "GRADE", "COI", "PPI", "DNA", "RNA", "QC", "PI", "CI", "HR", "OR", "RR", "SPSS", "WHO", "NIH", "GP", "ORCID",
                           "NHS", "NRF", "NSFC", "NCI", "NHLBI", "NIHR", "MRC", "ERC", "DFG", "CIHR", "FDA", "EMA", "CDC", "UKB", "ADNI", "TCGA", "SEER", "CRO",
                           "DSMB", "SAP", "CRF", "EDC", "STATA", "SAS", "CAD", "OCT", "BMI", "QA", "PPIE", "CTU",
                           "NSF", "GSK", "BMS", "MSD", "PCR", "QPCR", "IHC", "ELISA", "FACS", "NGS", "WGS", "WES", "SNP", "GWAS", "HPLC", "LC", "HE", "IF", "WB",
                           "AUC", "ROC", "AUROC", "SD", "SE", "SEM", "IQR", "ANOVA", "GEE", "MRA", "CTA", "MRS", "SPECT", "CBCT", "DWI", "DTI", "ADC", "PACS", "DICOM",
                           "HIV", "HCV", "HBV", "HCC", "HPV", "CKD", "COPD", "CVD", "DM", "TB", "NLP", "CNN", "GPT", "API", "EHR", "EMR", "PDF", "REB", "IEC"}
# What a contributor is said to do, and a company, a funder or a method usually is not.
_WORK_VERB = (r"(?:\w+ly\s+|also\s+)?(?:designed|collected|performed|draft\w*|wrote|analy[sz]ed|interpreted|conceived|conceptuali[sz]ed|supervised|revised|"
              r"reviewed|contributed|conducted|led|acquired|recruited|prepared|edited|carried|did|participated|curated|created|extracted|screened)\b")
_ROLE_VERB = (r"(?:\w+ly\s+|also\s+|further\s+)?(?:(?!need|includ|follow|bas)[a-z-]+ed|wrote|did|led|drew|made|gave|took|oversaw|undertook|had|"
              r"(?:was|were|is|are)\s+(?:the\s+|jointly\s+|also\s+)?(?:responsible|involved|guarantors?|in\s+charge|PI|principal|lead|major))\b")


def dotted_form(token: str, forms: dict[str, list[list[str]]]) -> tuple[float, str]:
    """"EvdG" as "E.v.d.G.": the reading of undotted initials that fits an author best, and how well."""
    pieces = re.findall(r"-?[A-Z][a-z]*|-[a-z]+", token)   # "J-HK" keeps its hyphen, which may tell it from "JHK"
    readings = [[]]
    for p in pieces:
        h, p = ("-", p[1:]) if p[0] == "-" else ("", p)
        ways = [[h + p]] + ([[h + p[0], *p[1:]]] if len(p) > 1 else []) + ([[h + p[0], p[1:]]] if len(p) > 2 else [])
        readings = [r + w for r in readings for w in ways][:200]
    plain = ".".join(pieces) + "."
    scored = [(max((match_rank(".".join(r) + ".", f) for f in forms.values()), default=0), ".".join(r) + ".") for r in readings]
    best = max(scored, key=lambda x: x[0], default=(0, plain))
    return best if best[0] else (0, plain)


def with_points(body: str, forms: dict[str, list[list[str]]]) -> tuple[str, dict[str, str]]:
    """The section with "DY: design; AB and CD drafted" written "D.Y.: ...", and how each was printed.

    Only for a section that uses this style: two such tokens or more are an author's, and none has
    points. A token that fits nobody is taken only where a contributor stands: before a colon, in a
    list with another author's initials, before what the person did, or after "by"."""
    # "JH. L and FZ. C conceived": a style of its own, which is not read here.
    if TOKEN_RE.search(body) or len(re.findall(r"\b[A-Z]{1,3}\. [A-Z]\b(?!\.)", body)) > 1:
        return body, {}
    tokens = list(UNDOTTED_RE.finditer(body))
    fit = {t: dotted_form(t, forms) for t in {m.group(0) for m in tokens}}
    if sum(1 for rank, _ in fit.values() if rank) < 2:
        return body, {}
    joined = re.compile(r"[1-9]?\s*(?:,\s*(?:and\s+|&\s*)?|\band\s+|&\s*)")
    linked = [False] * len(tokens)   # stands in one list with a token that is an author's
    for step in (range(1, len(tokens)), range(len(tokens) - 2, -1, -1)):
        for i in step:
            j = i - 1 if step.step == 1 else i + 1
            a, b = tokens[min(i, j)], tokens[max(i, j)]
            linked[i] = linked[i] or bool(joined.fullmatch(body, a.end(), b.start()) and (fit[tokens[j].group(0)][0] or linked[j]))
            # "RA RLU DJ": a list with spaces only, where both must be an author's.
            linked[i] = linked[i] or bool(body[a.end():b.start()] == " " and fit[a.group(0)][0] and fit[b.group(0)][0])
    printed, out, pos = {}, [], 0
    for m, near in zip(tokens, linked):
        t, (rank, dotted) = m.group(0), fit[m.group(0)]
        after, before = body[m.end():].lstrip("123456789"), body[:m.start()].rstrip()
        starts = not before or bool(re.search(r"[.;:)\n]$|\bby$", before)) or body[:m.start()].endswith("\n")
        # "Supervision: XY.", "methodology, XY;", and "(BX)" where another author stands in brackets too.
        term = re.search(r"([A-Za-z][A-Za-z \u2013\u2014&-]*),$", before)
        ends = bool(re.match(r"\s*(?:[.,;]|and\b|&|$|\n)", after))
        listed = ends and (before.endswith(":") or bool(term and (norm_term(term[1]) in CREDIT_TERMS or re.search(rf"^\s*{_ROLE}\s*$", term[1], re.I))))
        words = re.findall(r"[A-Za-z]+", before)[-len(t):]
        listed = listed or before.endswith("(") and after.startswith(")") and "".join(w[0] for w in words).upper() != t.upper() and any(
            fit[a][0] for a in re.findall(r"\(([A-Z][A-Za-z-]+)\)", body) if a in fit)
        # ", PB collected the data, and QX drafted the paper": after a comma or "and", only before such work.
        works = bool(re.search(r"(?:,|\band)$", before) and re.match(rf"\s+{_WORK_VERB}", after))
        funds = bool(re.match(r"\s+(?:provided|funded|supported|sponsored|approved)\b", after)) and not rank
        stands = near or listed or works or bool(re.match(r"\s*(?:\([^)\n]*\)\s*)?:", after)) or (starts and not funds and bool(re.match(rf"\s+{_ROLE_VERB}", after))) or bool(
            re.search(r"\bby$", before) and re.match(r"\s*(?:[.,;)]|and\b|$)", after))
        if not stands and not (rank and (t.upper() not in ACRONYMS or starts or re.match(r"\s*(?:[.,;)&]|and\b|$)", after))):
            continue
        if not rank and (t.upper() in ACRONYMS or len(re.findall(r"[A-Z]", t)) > 4 or re.search(r"[a-z]{3}", t)):
            continue
        out += [body[pos:m.start()], (" " if body[:m.start()].endswith(".") else "") + dotted]
        pos, printed[dotted] = m.end(), t
    return "".join(out) + body[pos:], printed


def same_form(token: str, authors: list[str]) -> str:
    """The letters of the initials, without points and spaces. A hyphen counts only where it can tell the authors
    apart: "J.-H.K." beside "J.H.K." for Ji-Hoon Kim and Jihoon Kim, not for Jane Roe and John Roe."""
    hyphened = {bool(re.search(r"[-\u2010\u2011\u2013]", n)) for n in authors}
    return ("-" if "-" in token and len(hyphened) == 2 else "") + ".".join(token_parts(token))


def match_rank(token: str, forms: list[list[str]]) -> float:
    """How well initials fit one author: 0 not at all, 0.5 with the second family name left out ("A.G." for Ana Garcia
    Lopez, "M.J.G." for Maria Jose Garcia Lopez), 1 with the names in family-first order or a middle name left out, 2 with every name in order."""
    parts = [p.lower() for p in token_parts(token)]
    fits = lambda p, w: w.lower().startswith(p)
    best = 0.0
    for form in forms:
        if len(parts) == len(form) and all(map(fits, parts, form)):
            if "-" not in form[-1]:
                return 2
            best = 1
        # "W.Z." for Zhang Wei: only where the family name may come first.
        family_first = _KOREAN_SURNAME.match(form[-1]) or re.fullmatch(f"(?:{_PINYIN}){{1,2}}", form[-1].lower())
        turned = form[-1:] + form[:-1]
        if family_first and len(parts) == len(form) and all(map(fits, parts, turned)):
            best = 1
        # "A.D." for Alan B. Doe: names may be left out, the family name may not.
        if 2 <= len(parts) < len(form) and fits(parts[-1], form[-1]):
            rest = iter(form[:-1])
            if all(any(fits(p, w) for w in rest) for p in parts[:-1]):
                best = 1
        two_family_names = (len(parts) == 2 and len(form) == 3 and (re.search(r"(?:ez|iz|oz|[ao]s?)$", form[-1]) or _IBERIAN_SURNAME.match(form[-1]))
                            or len(parts) == 3 and len(form) == 4 and all(map(_IBERIAN_SURNAME.match, form[-2:])))
        if two_family_names and all(map(fits, parts, form)):
            best = max(best, 0.5)
        # "MSe" for Maria Magdalena Segura Arderiu: two letters or more name the first of two family names.
        if len(parts) == 2 and len(form) == 4 and len(parts[1]) > 1 and fits(parts[0], form[0]) and fits(parts[1], form[2]):
            best = max(best, 0.5)
    return best


# "All authors interpreted the results", "Methodology: all authors". Reading, revising and approving the paper is
# what every author does anyway, so a sentence that says no more credits nobody with a contribution.
_ROLE = (r"(?:concept\w*|design\w*|methodolog\w+|acquisition|acquir\w+|analy[sz]\w+|interpret\w+|investigation|data\s+(?:collection|curation)|"
         r"collect\w+|perform\w+|conduct\w+|validation|visuali[sz]ation|software)")
ALL_AUTHORS_RE = re.compile(
    rf"(?<!\bnot\s)\ball\s+(?:the\s+)?(?:co-?)?authors\b(?!\s+(?:had|have)\s+(?:full\s+)?access)[^.;]{{0,80}}?\b(?:contribut\w+|participat\w+|perform\w+|involved|"
    rf"designed|conceived|interpreted|analy[sz]ed|collected|conducted|conceptuali[sz]ed)\b(?P<rest>[^.;]*)|"
    rf"\b(?:{_ROLE}|review\s*(?:&|and)\s*editing)\b[^.;:]*:\s*all\s+(?:the\s+)?authors\b(?!\s+(?:\w+ly\s+)?(?:read|approv|review|revis|agree|had|have))", re.I)


# "All other authors provided critical revision": the rest of the byline, credited as a group.
OTHER_AUTHORS_RE = re.compile(
    r"(?<!\bnot\s)\ball\s+(?:the\s+)?(?:other|remaining)\s+(?:co-?)?authors\b[^.;]{0,60}?\b(?:contribut\w+|participat\w+|"
    r"(?:provid|perform|ma[dk]e|gave)\w*\s+(?:\w+\s+){0,2}(?:revis\w+|input|feedback|comments)|critical\w*\s+(?:\w+\s+)?(?:revis|review)\w*|"
    r"interpret\w+|collected|analy[sz]ed)\b[^.;]*", re.I)
_APPROVAL_RE = re.compile(r"\b(?:approv|agree|accountab|responsib|read(?:ing)?\b|submi)\w*", re.I)
_OTHER_WORK_RE = re.compile(rf"\b(?:{_ROLE}|revis\w+|review\w*|edit\w+|writing|draft\w*|input|feedback|comments|recruit\w*|enrol\w*|discuss\w*|"
                            r"stud(?:y|ies)|work|research|project|patients?|data|supervis\w+|resources|materials)\b", re.I)


# "All other authors did not contribute to the study", "all authors made no contribution".
_NO_PART_RE = re.compile(r"\bauthors\s+(?:\w+\s+)?(?:\w+n['\u2019]t|(?:did|do|have|had|has|were|was|are|could)\s+(?:not|never)|never|(?:made|had|have|make)\s+no|neither)\b", re.I)


_TOOL_NAMES = {"DeepL", "JavaScript", "GraphPad", "MedCalc", "RevMan", "EndNote", "PubMed", "GitHub", "PyTorch", "TensorFlow"}


def shortened_names(body: str, names: list[str]) -> tuple[dict[str, str], list[str]]:
    """Authors printed as the start of the given name with the start of the family name: "JianW", "GulAbud", "HYoshid".
    Only where one author fits, since such forms are chosen to tell apart authors with the same initials.
    Beside them, "JianX" and "HYoshim" are entries that no author fits, returned second. "PyTorch" in "trained in PyTorch"
    is no entry: one stands in a list of names that opens a clause or follows "by", and starts like an author's given name."""
    out, strangers = {}, []
    words = {n: without_accents(n).lower().split() for n in names}
    for m in re.finditer(r"(?<![\w.\-/])(?=[A-Za-z]{4})([A-Z][a-z]*)([A-Z][a-z]*)(?![\w\-/])", body):
        given, family = m.groups()
        entry = re.search(r"(?:^|[.;:(\n]|\bby\s)[\s*]*(?:[A-Z][\w.\-]*(?:\s*[,&]\s*(?:and\s+)?|\s+and\s+))*$", body[:m.start()]) and not re.match(
            r"\s+(?:is|was)\b", body[m.end():])
        if not entry or given + family in _TOOL_NAMES:
            continue
        g, f = given.lower(), family.lower()
        # "LucasO" for Lucas de Oliveira Santos: with the given name written out, any family name will do.
        fit = [n for n, w in words.items() if w[0].startswith(g) and any(x.startswith(f) for x in (w[1:] if len(g) > 2 else w[-1:]))]
        if len(fit) == 1:
            out[given + family] = fit[0]
        elif not fit and any(w[0].startswith(g) and (len(g) > 2 or len(f) > 2 and w[-1].startswith(f[:3])) for w in words.values()):
            strangers.append(given + family)
    return out, list(dict.fromkeys(strangers)) if out else []


def everyone_credited(body: str) -> bool:
    for m in OTHER_AUTHORS_RE.finditer(body):
        if _NO_PART_RE.search(m.group(0)):
            continue
        # "contributed to final approval of the manuscript" says no more than every author does anyway.
        approval = _APPROVAL_RE.search(m.group(0))
        if not approval or _OTHER_WORK_RE.search(re.sub(r"\bapprov\w*\s+(?:of\s+)?(?:the\s+)?[^,]*?(?=,|\band\b|$)", "", m.group(0), flags=re.I)):
            return True
    for m in ALL_AUTHORS_RE.finditer(body):
        if _NO_PART_RE.search(m.group(0)):
            continue
        # "contributed to revision after interpretation of the data by J.R." credits no one else with the interpretation.
        said = re.split(r"\b(?:after|following|before|once|and\s+(?:take|had|have|agree|approve|read|gave|give|are|accept)\w*)\b", m.group(0))[0]
        if m.group("rest") is None or re.search(rf"\b{_ROLE}\b", said, re.I):
            return True
    return False


def load_record(path: Path) -> dict[str, set[str]]:
    """Optional contribution record: {initials or name: [artifact, ...]}.

    Accepts JSON, or the trivial `key: a, b` YAML subset, so a project can keep one without
    taking a dependency. Absent -> this half of the check simply does not run.
    """
    raw = path.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
        for line in raw.splitlines():
            line = line.split("#", 1)[0].strip()
            if not line or ":" not in line or line.startswith("-"):
                continue
            k, v = line.split(":", 1)
            data[k.strip().strip("'\"")] = [x.strip() for x in v.split(",") if x.strip()]
    return {str(k).upper(): {str(x).lower() for x in (v if isinstance(v, list) else [v])}
            for k, v in data.items()}


# Terms whose absence the MANUSCRIPT alone can speak to. Anything else needs a record.
def manuscript_footprint(md: str) -> dict[str, bool]:
    has_figure = bool(IMG_LINK_RE.search(md) or FIGURE_CAPTION_RE.search(md))
    return {
        "Visualization": has_figure,
        "Software": bool(CODE_AVAIL_RE.search(md)),
    }


def build_report(manuscript: Path, record_path: Path | None) -> dict | None:
    md = read_text(manuscript)
    body = credit_section(md)
    if body is None:
        return None

    findings: list[dict] = []
    # "CRediT" may be declared in the heading ("## CRediT authorship statement") or in the
    # body ("CRediT: J.D. Conceptualization…"). Scoping the test to the heading alone made a
    # section that says CRediT in its first word grade its invalid terms as merely minor.
    heading_text = credit_heading(md).group(0)
    section_says_credit = bool(re.search(r"CRediT", heading_text + "\n" + body, re.I))

    # --- 1. terms outside the fourteen
    #
    # Only for a section that IS a CRediT block. The docstring above already says so — "a section
    # that calls itself CRediT" — and the code had drifted from it: the scan ran on any
    # "Authors' Contributions" heading and merely graded the result `minor`. A minor finding still
    # exits non-zero, so a free-prose contributions paragraph fired.
    #
    # Measured against 12 accepted papers, that is exactly what happened: "analysis" and "writing"
    # reported as invalid CRediT terms in papers carrying NO CRediT statement at all — zero of the
    # fourteen present. A journal that never asked for CRediT has not asked its authors to use the
    # fourteen. A challenge card always contains the block being validated, so no fixture in this
    # repo could have shown it.
    #
    # A block counts as CRediT if it says so, or carries at least three of the official terms.
    # Three, not one: "Investigation", "Validation" and "Software" are ordinary English words that
    # turn up in prose by accident; three of them together do not.
    # Count against the NORMALISED body, because CREDIT_TERMS is keyed normalised: the key is
    # "writing original draft" and the page says "Writing – original draft". Matching the raw text
    # undercounts every hyphenated term and lets a real CRediT block fall below the bar.
    body_norm = norm_term(body)
    official_present = {t for t in CREDIT_TERMS if t and t in body_norm}
    is_credit_block = section_says_credit or len(official_present) >= 3

    # The em dash belongs in this class. MDPI renders the taxonomy as "Writing—original draft
    # preparation"; without U+2014 the term is shredded at the dash and the fragment "writing" is
    # reported as an invalid CRediT term — against a block that had written the term correctly for
    # its publisher. Two accepted MDPI papers failed this way.
    used_raw = re.findall(r"[A-Za-z][A-Za-z—–\-&' ]{3,40}", body) if is_credit_block else []
    seen: set[str] = set()
    for raw in used_raw:
        n = norm_term(raw)
        if n in CREDIT_TERMS or not n or n in seen:
            continue
        if n in NEAR_MISS:
            seen.add(n)
            findings.append({
                "verdict": "CREDIT_TERM_INVALID",
                "severity": "major" if section_says_credit else "minor",
                "term": raw.strip(),
                "suggest": NEAR_MISS[n],
                "message": (
                    f"\"{raw.strip()}\" is not a CRediT term; the taxonomy has fourteen and "
                    f"this is not one of them. The closest is {NEAR_MISS[n]}."
                ),
            })

    # --- 2/3. initials <-> byline
    # In "M.P. Amato: ..." the surname says who it is; a surname that the byline lacks is kept as initials.
    md_plain, body_plain = without_accents(md), without_accents(body)
    byline = byline_block(md_plain)
    author_line = [n for n in author_names(md_plain) if not GROUP_RE.search(n) and len(n) <= 60]
    forms = {" ".join(n.split()): f for n in author_line if (f := name_forms(n))}
    names = list(forms)
    # "The ABC consortium (S.W., A.G., O.K.) provided the data": members, who need not be in the byline.
    body_plain = re.sub(
        r"(\b(?:consortium|investigators|collaborators|study\s+group|network)\s*)\(([^()]*\.[^()]*)\)",
        lambda m: m.group(1) + "(" + TOKEN_RE.sub(lambda t: t.group(0) if any(match_rank(t.group(0), f) for f in forms.values())
                                                  else "", m.group(2)) + ")", body_plain, flags=re.I)
    body_plain, printed = with_points(body_plain, forms)
    shown = {without_accents(" ".join(n.split())): " ".join(n.split()) for n in author_names(md)}

    by_surname = [m for m in SURNAME_STYLE_RE.finditer(body_plain)
                  if m.group(1).split()[-1][0].isupper()
                  and re.search(rf"\b{re.escape(m.group(0)[0])}[^,;\n]*\b{re.escape(m.group(1))}\b", byline)]
    # "J. Kim" says who it is only when one author fits: not with Jane Kim and John Kim in the byline.
    short, short_strangers = shortened_names(without_accents(body), names)
    by_full = {n for n in names if re.search(rf"\b{re.escape(n)}\b", body_plain)} | set(short.values())
    for m in by_surname:
        fit = [n for n in names if re.search(rf"\b{re.escape(m.group(0)[0])}[^,;\n]*?\b{re.escape(m.group(1))}$", n)]
        if len(fit) == 1:
            by_full.add(fit[0])
    # "James Pike" for James Russell Pike; "YShen", "H Zhang", "YQChen": initials beside the surname.
    folded = {n: without_accents(n).split() for n in names}
    for n, words in folded.items():
        def fits(o: list[str], start: str) -> bool:
            return o[-1] == words[-1] and o[0].startswith(start)
        family = re.escape(words[-1])
        # "Daniel Livesey" for Dan Livesey, when no other author has the family name.
        if [o[-1] for o in folded.values()].count(words[-1]) == 1 and any(
                min(len(g), len(words[0])) >= 3 and (g.startswith(words[0]) or words[0].startswith(g))
                for g in re.findall(rf"\b([A-Z][a-z]+)\s+(?:[A-Z][\w.-]*\s+){{0,2}}{family}\b", body_plain)):
            by_full.add(n)
        # "Lele Zhang" for Le-le Zhang, and "Luiz Vinicius:" for Luiz Vinicius de Alcantara Sousa.
        plain = [re.sub(r"\W", "", " ".join(o)).lower() for o in folded.values()]
        mine = re.sub(r"\W", "", " ".join(words)).lower()
        given = " ".join(words[:2])
        if plain.count(mine) == 1 and any(re.sub(r"\W", "", x).lower() == mine for x in re.findall(
                r"(?:^|(?<=[\n.;,]))\s*([A-Z][\w'\u2019-]*(?:\s+[\w'\u2019-]+){1,4}?)(?=\s*[:,;]|\s+and\b)", body_plain)) or (
                len(words) > 3 and sum(" ".join(o[:2]) == given for o in folded.values()) == 1 and re.search(rf"(?:^|[\n.;]\s*){re.escape(given)}\s*:", body_plain)):
            by_full.add(n)
        # "Kroeger Jan: supervision": the family name first.
        if re.search(rf"(?:^|(?<=[\n.;,:]\s)|(?<=[\n.;,]))\s*{family}\s+{re.escape(words[0])}\s*(?=[:,;]|and\b)", body_plain) and sum(fits(o, words[0]) for o in folded.values()) == 1:
            by_full.add(n)
        if re.search(rf"\b{re.escape(words[0])}\s+(?:[A-Z][\w.-]*\s+){{0,2}}{family}\b", body_plain) and sum(fits(o, words[0]) for o in folded.values()) == 1:
            by_full.add(n)
        for m in re.finditer(rf"(?<![\w.-])([A-Z][a-z]{{0,2}})(?:-?[A-Z]){{0,2}}\s?{family}(?![\w-])", body_plain):
            others = [o for o in folded.values() if fits(o, m.group(1))]
            if others == [words] or len(others) > 1 and words[0].startswith(m.group(1)) and match_rank(
                    ".".join(re.findall(r"[A-Z][a-z]{0,2}", m.group(0)[:-len(words[-1])].strip())) + f".{words[-1][0]}.", forms[n]) == 2:
                by_full.add(n)
    # "M. Rivas Santos", "D. Van Dyck": a family name of several words, printed whole.
    for n in names:
        words = n.split()
        for k in range(1, len(words) - 1):
            family = rf"(?:[-\s]?[A-Z]\.)*\s+{re.escape(' '.join(words[k:]))}\b"
            if re.search(rf"\b{re.escape(words[0][0])}\.{family}", body_plain) and not any(
                    o != n and o[0] == n[0] and o.endswith(" " + " ".join(words[k:])) for o in names):
                by_full.add(n)
    spans = [m.span() for m in by_surname]
    used_initials = sorted({m.group(0) for m in TOKEN_RE.finditer(body_plain)
                            if not any(a <= m.start() < b for a, b in spans)})
    # "i.e." or "Ph.D." is initials only when an author has them (Ivan Elm is "I.E.").
    used_initials = [i for i in used_initials if re.sub(r"\W", "", i).upper() not in NOT_INITIALS
                     or any(match_rank(i, f) for f in forms.values())]
    # "Jane Doe: design. Alan Roe: ...": full names stand for initials once half of the byline is written so.
    checked = len(names) >= 2 and bool(used_initials or by_surname or 2 * len(by_full) >= max(4, len(names)))
    if checked:
        # Each token goes to the authors it fits best.
        owners: dict[str, list[str]] = {}
        for ini in used_initials:
            ranks = {n: match_rank(ini, forms[n]) for n in names}
            best = max(ranks.values())
            owners[ini] = [n for n in names if best and ranks[n] == best]
        # "J.A.R. ... A.R." with Jane Anne Roe in the byline: she already signs in full, so "A.R." is somebody else, perhaps an
        # author who was taken off. "J.R." beside "J.A.R." is still her.
        in_full = {n: [i for i in used_initials if owners[i] == [n] and match_rank(i, name_forms(n, syllables=False)) == 2] for n in names}
        for n in names:
            mine = [i for i in used_initials if owners[i] == [n]]
            first, last = without_accents(n)[0], without_accents(n.split()[-1])[0]
            signed = in_full[n] or [i for i in mine if (p := token_parts(i))[0][0] == first and p[-1][0] == last]
            for ini in mine if signed else []:
                part, whole = token_parts(ini), token_parts(signed[0])
                if ini not in signed and not (len(part) < len(whole) and part[0][0] == whole[0][0] and part[-1][0] == whole[-1][0]):
                    owners[ini] = []
        # In "H.-C.L. and C.L.", or "A.Be. and A.B.", one author has a form of their own, so the other form is the other author.
        settled = {v[0] for v in owners.values() if len(v) == 1}
        for ini, who in owners.items():
            left = [n for n in who if n not in settled]
            if len(who) > 1 and len(left) == 1:
                owners[ini] = left
        # "A.B." and "A.Be." for Bergmann and Beyer: as many forms as authors, so each has one.
        # "J.R." and "J.R" are one form printed twice, and say nothing about which of two authors is meant.
        for ini, who in list(owners.items()):
            alike: dict[str, list[str]] = {}
            for i, w in owners.items():
                if w == who:
                    alike.setdefault(same_form(i, who), []).append(i)
            if len(who) > 1 and len(alike) == len(who):
                owners.update({i: [n] for group, n in zip(alike.values(), who) for i in group})
        # "S.Z.1" and "S.Z.2" for two authors: a number wherever the initials stand tells them apart.
        numbered = set()
        for ini, who in owners.items():
            marks = [m.group(1) for m in re.finditer(rf"(?<![\w.-]){re.escape(ini)}(?![A-Za-z-])(\d?)(?!\d)", body_plain)]
            if len(who) > 1 and set(marks) == {str(k + 1) for k in range(len(who))}:
                numbered.add(ini)
        # "MS (Maximilian Schmidt)": the name printed beside the initials says whose they are, and not Maria Silva's.
        for ini in used_initials:
            beside = " | ".join(re.findall(rf"(?<![\w.-]){re.escape(ini)}\s*\(([^()\n]+)\)", body_plain))
            if named := [n for n in names if n in beside]:
                # "M.Ş.: Investigation" is Mustafa Şahbazlar, whose initials read "M.S." once the accents are gone.
                own = {n: initials_of(unicodedata.normalize("NFC", shown.get(n, n))) for n in owners[ini]}
                text = unicodedata.normalize("NFC", body)
                named += [n for n, i in own.items() if n not in named and i != without_accents(i)
                          and re.search(rf"(?<![\w.-])(?:{re.escape(i)}|{re.escape(i.replace('.', ''))}(?!\w))", text)]
                owners[ini] = named
                numbered.add(ini)
        listed = by_full | {n for who in owners.values() for n in who}
        # "JK: design" and "C.S., D.N., and JK edited": initials without points, standing in a list.
        for m in re.finditer(r"(?:^|(?<=[\s(,;:/]))([A-Z]{2,4})(?=\s*(?:[,;:)/.]|\band\b|&|$|\n))|"
                             r"(?:^|(?<=[.;,]\s)|(?<=\n)|(?<=\band\s))([A-Z]{2,4})(?=\s+[a-z])", body_plain):
            # "J.R. read the CT, MRI and PET images": beside initials with points, only one that stands among them counts.
            before, after = body_plain[:m.start()].rstrip(), body_plain[m.end():]
            if re.search(r"\b(?:the|on|in|of|for|with)$", before):
                continue
            if used_initials and not (re.search(r"\b[A-Z]\.,?\s*(?:and|&)?$", before) or re.match(r"\s*(?:,|and\b|&)\s*(?:and\s+)?[A-Z]\.|\s*:", after)):
                continue
            token = ".".join(m.group(1) or m.group(2)) + "."
            ranks = {n: match_rank(token, forms[n]) for n in names}
            if max(ranks.values()):
                listed |= {n for n in names if ranks[n] == max(ranks.values())}
        # "CCD and AO contributed": two such tokens side by side, each with every name of one author.
        for m in re.finditer(r"\b([A-Z]{2,4})(?:,\s+|,?\s+and\s+)([A-Z]{2,4})(?=\s+[a-z]|\s*[.,;])", body_plain):
            fits_two = [[n for n in names if match_rank(".".join(t) + ".", forms[n]) == 2] for t in m.groups()]
            # "reviewed the CT and MR images"
            if not set(m.groups()) & {"CT", "MR", "MRI", "US", "PET", "CXR", "AI", "ML", "DL", "IT"} and all(len(f) == 1 for f in fits_two) and fits_two[0] != fits_two[1]:
                listed |= {n for f in fits_two for n in f}
        unlisted = [] if everyone_credited(body_plain) else [n for n in names if n not in listed]
        for ini in used_initials:
            who = owners[ini]
            if len(who) == 1 or ini in numbered or printed.get(ini, ini) in short:
                continue
            # "D.L.C." for Dana Cole: the byline and this section give the name differently.
            parts = [p.lower() for p in token_parts(ini)]
            near = [n for n in names if n not in listed and len(parts) > 2
                    and any(f[0].lower().startswith(parts[0]) and f[-1].lower().startswith(parts[-1]) for f in forms[n])]
            if not who and len(near) == 1:
                unlisted = [n for n in unlisted if n != near[0]]
                message = (f"\"{printed.get(ini, ini)}\" in the contributions section matches no author in the byline as printed. The closest is "
                           f"{shown.get(near[0], near[0])}, whose middle initial would be in only one of the two places. "
                           f"Print the name the same way in both.")
            else:
                message = (f"\"{printed.get(ini, ini)}\" in the contributions section matches "
                           + (f"{len(who)} authors ({', '.join(shown.get(n, n) for n in who)}), and nothing tells them apart. "
                              f"Add a letter or write the surname." if who
                              else "no author in the byline. A byline edit leaves initials behind that still read as valid."))
            findings.append({
                "verdict": "CREDIT_INITIALS_UNRESOLVED",
                "severity": "major",
                "initials": printed.get(ini, ini),
                "matches": who,
                "message": message,
            })
        for token in [t for t in short_strangers if t not in {printed.get(i, i) for i in used_initials}]:
            findings.append({
                "verdict": "CREDIT_INITIALS_UNRESOLVED",
                "severity": "major",
                "initials": token,
                "matches": [],
                "message": f"\"{token}\" in the contributions section matches no author in the byline. A byline edit leaves "
                           f"initials behind that still read as valid.",
            })
        for n in unlisted:
            ini = initials_of(n)
            findings.append({
                "verdict": "CREDIT_AUTHOR_UNLISTED",
                "severity": "major",
                "author": shown.get(n, n),
                "initials": ini,
                "message": (
                    f"{shown.get(n, n)} ({ini}) is in the byline but has no contribution attributed. "
                    f"Under ICMJE every author must have contributed — this is either an "
                    f"authorship question or an edit that dropped a clause."
                ),
            })

    # --- 4. corroboration (prompt only)
    footprint = manuscript_footprint(md)
    claimed = {CREDIT_TERMS[norm_term(r)] for r in used_raw if norm_term(r) in CREDIT_TERMS}
    for term, present in footprint.items():
        if term in claimed and not present:
            why = ("the manuscript has no figures — no image embeds and no figure captions"
                   if term == "Visualization" else
                   "the manuscript has no Code Availability statement")
            findings.append({
                "verdict": "CREDIT_UNCORROBORATED",
                "severity": "minor",
                "term": term,
                "message": (
                    f"{term} is claimed, but {why}. Point at the artifact, or record an "
                    f"explicit attestation — contributions do happen off-repo."
                ),
            })

    record = load_record(record_path) if record_path and record_path.is_file() else None
    if record is not None:
        for ini in used_initials:
            artifacts = record.get(ini) or record.get(printed.get(ini, ini).upper())
            if artifacts is None:
                findings.append({
                    "verdict": "CREDIT_UNCORROBORATED",
                    "severity": "minor",
                    "initials": printed.get(ini, ini),
                    "message": (
                        f"{printed.get(ini, ini)} is credited in the manuscript but appears nowhere in the "
                        f"contribution record. Add the artifact, or an attestation that the "
                        f"contribution was off-repo."
                    ),
                })

    return {
        "detector": DETECTOR,
        "manuscript": str(manuscript),
        "contribution_record": str(record_path) if record is not None else None,
        "byline_authors": names,
        "initials_used": [printed.get(i, i) for i in used_initials],
        "credit_terms_claimed": sorted(claimed),
        "bijection_checked": checked,
        "not_assessed": [] if checked else [
            "the author names could not be read from the byline" if len(names) < 2 else
            "no initials or names in the contributions section could be read as this byline's authors"],
        "findings": findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="CRediT taxonomy integrity (not author order).")
    ap.add_argument("--manuscript", required=True, type=Path)
    ap.add_argument("--contribution-record", type=Path,
                    help="optional {initials: [artifact, ...]} JSON/simple-YAML; absent = that "
                         "half of the check does not run")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="accepted for call-site symmetry; a finding exits 1 either way")
    args = ap.parse_args()

    if not args.manuscript.is_file():
        print(f"ERROR: manuscript not found: {args.manuscript}", file=sys.stderr)
        return 2

    report = build_report(args.manuscript, args.contribution_record)
    if report is None:
        if not args.quiet:
            print(f"{DETECTOR}: no author-contributions / CRediT section — skipped.")
        return 2

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if not args.quiet:
        print(f"{DETECTOR}: {len(report['credit_terms_claimed'])} CRediT term(s), "
              f"{len(report['initials_used'])} contributor initial(s)"
              + ("" if report["bijection_checked"]
                 else "; author/initials cross-check skipped"))
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['verdict']}: {f['message']}")
        if not report["bijection_checked"]:
            print(f"NOT ASSESSED: {report['not_assessed'][0]}, so nobody checked that every author is credited and "
                  "every contributor is an author. Compare the two lists by hand.")
        elif not report["findings"]:
            print("OK: the taxonomy is CRediT, resolves to the byline, and nothing is "
                  "claimed against an absent footprint." if report["initials_used"] else
                  "OK: every author is named in the section. Not checked: whether it also names somebody "
                  "who is not an author, because it prints names and not initials.")

    return 1 if report["findings"] else 0 if report["bijection_checked"] else 2


if __name__ == "__main__":
    sys.exit(main())
