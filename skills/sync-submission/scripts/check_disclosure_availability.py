#!/usr/bin/env python3
"""AI-disclosure + data/code-availability statement detector (sync-submission).

Top medical-AI journals (Lancet Digital Health, Radiology / Radiology:AI, npj
Digital Medicine, Nature Medicine) now require, before peer review:
  - an AI/LLM-use disclosure that names the **tool**, its **version** and the
    **responsible party** (the authors), and for some journals the **date(s) of
    use** (policy field ai_date_required), with no unresolved placeholders. This
    is the statement about help with writing. A model that the study itself tests
    or uses is reported in the Methods (TRIPOD-LLM, MI-CLEAR-LLM: access route and
    dates too) and is not read here;
  - a Data Availability statement (not a hollow "available on reasonable request"
    when the journal expects a repository);
  - a Code Availability statement with a resolvable URL/DOI for an AI/ML study.

This detector scans the manuscript for those statements and checks them against
references/journal_availability_policy.json (public facts, journal-keyed). It is
deterministic and stdlib-only.

INPUTS
  --manuscript   markdown file (required).
  --journal      journal stem (selects the policy row; falls back to "default").
  --policy       path to journal_availability_policy.json (default: alongside skill).
  --ai-study     treat as an AI/ML study (code availability becomes expected).
  --require      repeatable hard-required statement(s): ai_disclosure |
                 data_availability | code_availability | funding | coi. An absent
                 required statement is a BLOCKER regardless of --strict.
  --strict       promote advisory (P1) findings to blockers.
  --out          JSON report path (default: qc/disclosure_availability_report.json).

VERDICT / EXIT
  CLEAN        no findings.
  ADVISORY     only P1 (warn) findings.
  BLOCKER      a hard rule failed: a --require'd statement absent, OR an AI
               disclosure present but missing a required token / carrying a
               placeholder.
  Exit: 0 clean/advisory (or report-only); 1 BLOCKER (or ADVISORY under --strict);
        2 input/usage error.

Stdlib-only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AI_TRIGGER = re.compile(
    r"generative ai|large language model|\bLLM\b|ai[- ]assisted|"
    r"assisted (?:the|with|in) (?:writing|drafting|editing)|"
    r"\bChatGPT\b|\bGPT-?[0-9]|(?-i:\bClaude\b(?!\s+(?!Opus|Sonnet|Haiku|Fable|Code|Pro|Max|Instant|AI)[A-Z][a-z]+))|\bCopilot\b|\bGemini\b|\bLlama\b",
    re.IGNORECASE,
)
# The tool itself: "AI-assisted tools were used" names none.
TOOL_NAME = re.compile(
    r"ChatGPT|\bGPT\b|GPT-?\d|(?-i:\bClaude\b(?!\s+(?!Opus|Sonnet|Haiku|Fable|Code|Pro|Max|Instant|AI)[A-Z][a-z]+))|\bCopilot\b|\bGemini\b|\bLlama\b|\bDeepSeek\b|\bMistral\b|\bQwen\b|\bGrok\b|(?-i:\bPerplexity\b)|"
    r"\bDeepL\b|\bGrammarly|\bPaperpal\b|\bWritefull\b|\bQuillBot\b|\bTrinka\b|\bGemma\b|(?-i:\bGoogle\s+Bard\b|\bBard\b(?=\s*\())|\bNotebookLM\b|(?-i:\bElicit\b)", re.IGNORECASE)
# Services for grammar and translation show their users no version.
NO_VERSION = re.compile(r"\bGrammarly\b|\bDeepL\b|\bPaperpal\b|\bWritefull\b|\bQuillBot\b|\bTrinka\b", re.IGNORECASE)
TOKEN_VERSION = re.compile(
    r"\b(?:Chat)?GPT-?\s?\d|\bo[1-9]\b|\bversions?\W{0,6}\d|\bv\.?\s?\d|"
    r"\b(?:Claude|Gemini|Llama|Opus|Sonnet|Haiku|Fable|Grok|Qwen|Gemma|DeepSeek[- ][RV])[- ]?\d", re.IGNORECASE)
# "Gemini 2.5", "DeepL (DeepL SE, 24.3)", not "ChatGPT for language editing of 3.5 pages".
DECIMAL_AFTER = re.compile(r"[^.\n]{0,40}?\b\d+\.\d+\b(?!\s*(?:%|pages?|words?))")
TOKEN_DATE = re.compile(r"(?<!-)\b20\d{2}\b")  # not the snapshot in "gpt-4o-2024-08-06"
TOKEN_RESPONSIBLE = re.compile(
    r"\bby [A-Z]\.\s?[A-Z]\.|\bauthors?\b|\breviewed by\b|deployed by|operated by|under the supervision|"
    r"\bwe\b[^.]{0,80}\b(?:review|check|edit|verif|approv|responsib)", re.IGNORECASE)
# What separates "this paper discloses that its authors used an AI tool" from "this paper is about
# AI". Only the first owes a disclosure.
# A writing purpose discloses AI use even when the tool is named in another sentence.
AI_WRITING_USE = re.compile(
    r"\b(?:used|employed|utili[sz]ed)\b[^.\n]{0,60}\b(?:to (?:(?:write|prepare) (?:the|this|our) (?:[\w-]+ ){0,4}?(?:introduction|discussion|abstract|manuscript|paper|article|draft|text)|draft|edit|polish|refine|(?:translate|proofread|rephrase) (?:the|this|our) (?:\w+ )?(?:draft|manuscript|text|paper|article)|(?:improve|assist|help)\b[^.\n]{0,40}\b(?:readab|language|grammar|spelling|writing|english|"
    r"text|manuscript|clarity|wording)|"
    # "to check the grammar of 100 leaflets" is a study, not the writing of this paper.
    r"(?:correct|check) (?:the |our )?(?:english )?(?:grammar|spelling|language)\b(?!(?: and \w+)? (?:of|in) (?!(?:the|this|our) (?:manuscript|paper|article|text|draft)\b)))|"
    r"for (?:language|copy-?editing|copy editing|writing|editing|drafting|proofreading|grammar|translation of (?:the|this|our) (?:\w+ )?(?:draft|manuscript|text|paper|article)))|"
    r"writing assistance|language editing|"
    r"\b(?:helped|assisted) (?:us|the authors) (?:to )?(?:write|draft|edit|polish|refine|translate|proofread)|"
    r"(?:during|in) (?:the )?preparation of (?:this|the) (?:manuscript|work)|no (?:generative )?ai (?:tools? )?(?:was|were) used", re.IGNORECASE)
# In the Methods or the Discussion, "used GPT-4o to draft impressions" is what a study did. Help with this paper names it.
THIS_PAPER = re.compile(r"\b(?:the|this|our)\s+(?:[\w-]+\s+){0,4}?(?:manuscript|paper|article|text)\b|\b(?:language|copy)[- ]?editing\b|\bproofreading\b|\bwriting\s+assistance\b|"
                        r"\bfor\s+(?:grammar|spelling)\b[^.\n]{0,20}\bcheck\w*|\bfor\s+(?:writing|drafting)(?:\s+and\s+editing)?\s*(?=[.,;]|$)|\bpreparation\s+of\s+this\s+work\b", re.IGNORECASE)
# "ChatGPT was used to improve grammar." names no text. It may be about this paper when the tool itself is what was used,
# nothing follows that names another text ("grammar of the leaflets"), and no other part of the paper speaks of such a tool
# (see `grammar_help`). It may also be about a questionnaire of the study, so the finding is an advisory with an "if". The clause must open the sentence: "asked whether they used ChatGPT to ..." is a survey.
_LANGUAGE = r"(?:english|language|grammar|grammatical (?:errors|accuracy)|spelling|punctuation|readability|clarity|wording)"
_TOOL_WORDS = r"(?:ChatGPT|GPT|Claude|Copilot|Gemini|Llama|DeepSeek|Mistral|Qwen|Grok)[\w.-]*(?: (?:[\d.]+\w*|Opus|Sonnet|Haiku|Pro|Plus|version [\d.]+)){0,3}(?: ?\([^()\n]{1,60}\))?"
GRAMMAR_ONLY = re.compile(
    rf"(?:^|(?<=[.;] ))(?:{_TOOL_WORDS} (?:was|has been) (?:only |solely )?(?:used|employed|utili[sz]ed)|(?:we|the authors?) (?:only )?(?:used|employed|utili[sz]ed) {_TOOL_WORDS})"
    rf" (?:only |solely |exclusively )?(?:to (?:only )?(?:improve|correct|check|edit|polish|refine|enhance)|for) (?:the |our )?"
    rf"{_LANGUAGE}(?:(?:, and |, | and | or |/| ){_LANGUAGE}){{0,4}}(?: (?:only|corrections?|improvement|editing|checks?|checking))?"
    r"(?=[.;]|$|,? (?:and|but|after which) (?:the |all )?(?:authors?|we)\b)", re.IGNORECASE)
# What else in a paper says that the study is about such a tool. "AI" alone may be an imaging model, unless the text is
# about how well something reads.
TEXT_AI = re.compile(r"language models?|\bLLMs?\b|chatbots?|\bAI[- ](?:generated|written|simplified|edited|assisted (?:text|writing))|generative", re.IGNORECASE)
ANY_AI = re.compile(r"\bAI\b|artificial intelligence", re.IGNORECASE)
READS_WELL = re.compile(r"readab|clarity|wording|plain language|reading (?:grade|level|ease)|leaflets?|essays?|simplif", re.IGNORECASE)
# The paragraph after the disclosure answers for it only when it says who checked the text or takes responsibility.
TAKES_RESPONSIBILITY = re.compile(r"\b(?:we|authors?)\b[^.\n]{0,120}\b(?:responsib|accountab|review|check|edit|verif|approv)", re.IGNORECASE)
PLACEHOLDER = re.compile(r"\[(?:version|date|tool|name|model|n)\]|\bTODO\b|XXXX|\bTBD\b", re.IGNORECASE)

REASONABLE_REQUEST = re.compile(r"available (?:from the (?:corresponding )?authors? )?(?:up)?on (?:reasonable )?request", re.IGNORECASE)
# The other forms that DATA_OFFERED reads, so that a journal that expects a repository still gets its prompt. Not where the
# data are in a repository named without a link ("deposited in ... under accession ...").
OTHER_REQUEST = re.compile(r"\b(?:available|shared|provided)\b[^.;]{0,80}?\b(?:from\s+the\s+(?:\w+\s+)?authors?|(?:up)?on\s+(?:\w+\s+)?request)\b", re.IGNORECASE)
REFUSED = re.compile(r"\b(?:no|not|cannot|never|neither|nor)\b(?:(?!\bbut\b|\bhowever\b|[.;,]).)*$", re.IGNORECASE | re.DOTALL)
DEPOSITED = re.compile(r"\bdeposited\b(?<!not deposited)(?<!not publicly deposited)|\baccession\b", re.IGNORECASE)
RESOLVABLE = re.compile(r"https?://|doi\.org/|\bgithub\.com\b|\bzenodo\b|\bosf\.io\b|10\.\d{4,}/", re.IGNORECASE)

# House style is not optional vocabulary — it is what the target journal's own author instructions
# tell the author to write. Measured against 12 accepted papers, this detector reported "no Data
# Availability statement found" for a JAMA trial carrying "Data Sharing Statement: See Supplement 3"
# and "no COI statement found" for an Elsevier review carrying "Declaration of competing interest".
# Both statements were present, correctly worded for their journal, and called missing. A fixture
# authored beside a detector always uses the phrasing that detector expects, so this class of defect
# cannot surface until the detector meets a journal that words it differently.
SECTION_LABELS = {
    "data_availability": r"data availability|availability of data|data sharing",
    "code_availability": r"code availability|availability of code|software availability",
    "funding": r"(?:study |research )funding(?=\W*(?:$|[:.*]))|funding|financial support|grant support|"
                r"sources? of (?:financial )?(?:support|funding)(?=\W*(?:$|[:.*]))",
    "coi": (r"conflicts? of interest|competing interests?|"
            r"declarations? of (?:competing |conflicting )?interests?|disclosures?"),
}

# Some journals print these statements as a sentence, in the acknowledgements or the Methods, with no
# label of their own. Only a sentence that IS the statement counts, not one that mentions funding.
STATEMENT_SENTENCES = {
    "funding": re.compile(
        r"\b(?:this|the|our)\s+(?:present\s+)?(?:study|work|research|trial|project)\s+(?:was|is|has\s+been)\s+"
        r"(?:(?:\w+\s+){0,2}(?:funded|sponsored|financed)\s+by\b|(?:\w+\s+){0,2}supported\s+by\b[^.\n]{0,160}?"
        r"\b(?:grants?|funds?|funding|foundation|institutes?|council|award|ministry|fellowship)\b|not\s+funded\b(?!\s+by\s+(?:the\s+)?(?:industry|commercial)))|"
        # "This research received no specific grant", "No funding was granted for this study"
        r"\b(?:this|the|our)\s+(?:present\s+)?(?:study|work|research|trial|project)\s+(?:has\s+)?(?:received|had)\s+no\s+(?:(?:specific|external|dedicated)\s+){0,2}"
        r"(?:grants?|fund(?:s|ing)|financial\s+support)\b(?!\s+from\s+(?:(?:the|any)\s+)?(?:manufacturers?|industry|commercial|compan\w+|sponsors?|vendors?)\b)|"
        r"\bno\s+(?:(?:specific|external|dedicated)\s+){0,2}(?:funding|grants?|financial\s+support)\s+(?:was|were)\s+(?:granted|received|obtained|provided|available)\s+"
        r"(?:for|to\s+support)\s+(?:this|the|our)\s+(?:present\s+)?(?:study|work|research|trial|project)\b|"
        # "We thank the Region for their financial support of this work"
        r"\bthank\b[^.\n]{0,160}?\bfor\s+(?:the|their|its)\s+financial\s+support\s+(?:of|for)\s+(?:this|the|our)\s+(?:present\s+)?(?:study|work|research|trial|project)\b|"
        # "Funded by the ...", as a line of its own.
        r"(?m:(?:\A|(?<=\n\n))\W*(?:funded|(?:financially\s+)?supported)\s+by\b)[^.\n]{0,200}?"
        r"\b(?:grants?|funds?|foundation(?!\s+models?)|institutes?|council|award|ministry|fellowship|program(?:me)?)\b|"
        # "is grateful for the support received from the ... Program (no. 1234)"
        r"(?:\bfinancial\s+support|\b(?<!technical\s)(?<!statistical\s)(?<!editorial\s)(?<!administrative\s)(?<!recruited with\s)(?<!\bno\s)support)\s+"
        r"(?:received\s+)?from\s+(?:the\s+)?[^.\n]{0,120}?\b(?:grants?|foundation|council|ministry|program(?:me)?|fund)\b"
        r"[^.\n]{0,40}\((?:grant\s+)?(?:nos?\.|numbers?|award)\s*(?=[\w-]*\d{3})",
        re.IGNORECASE),
    "data_availability": re.compile(
        r"\bdata\s+(?:that\s+)?(?:support(?:ing)?|underlying)\s+[^.\n]{0,60}?"
        r"\b(?:findings?|results?|conclusions?|study|article|paper|manuscript|analys[ei]s)\b[^.\n]{0,60}?\b(?:is|are)\s+(?:not\s+)?"
        r"(?:\w+\s+)?available\b", re.IGNORECASE),
}


# "The data, analytic methods (code) and study materials are available from the corresponding author upon reasonable request",
# as the AHA journals print it in the Methods. The data must be what is available, not "the code to process the data".
DATA_OFFERED = re.compile(
    r"^(?!(?:if|when\w*|where\w*|unless|although|in\s+case|for\s+(?:studies|trials))\b)(?P<what>[^;]*?)\s(?:is|are|will\s+be)\s+(?:[^;]{0,60}?\s)?(?:available|shared|provided)\b(?!\s+by\s+(?!e-?mail|the\s+(?:\w+\s+)?authors?))(?:"
    r"(?P<asked>[^;]{0,80}?\b(?:from\s+the\s+(?:\w+\s+)?authors?|(?:up)?on\s+(?:\w+\s+)?request(?!\s+(?:in|within|at|of)\b))\b)|"
    r"\s+(?:with)?in\s+(?:the|this)\s+(?:article|paper|manuscript)\b)", re.I)
DATA_ITEM = re.compile(r"^\W*(?:[\w\u2010-]+\s+){0,4}?(?:data|datasets?|data\s+sets?)(?:\s+(?:set|generated|supporting|underlying|that|used|from|of|in|for|collected|analy[sz]ed)\b.*)?\W*$", re.I | re.S)
NOT_THE_DATA = re.compile(r"\b(?:codes?|scripts?|software|algorithms?|models?|methods?|tools?|no|other|additional|further|more)\b", re.I)
# "Published data from previous studies are available from the authors of those studies" is about somebody else's data.
OTHERS_DATA = re.compile(r"\b(?:previous|prior|earlier|published|those|their|other|original|primary|included)\s+(?:\w+\s+){0,2}?(?:stud(?:y|ies)|trials?|authors?|"
                         r"investigators?|reports?|papers?|articles?|reviews|cohorts?|data|datasets?)\b|\bauthors?\s+of\b|\bet\s+al\b", re.I)
OTHER_PART = re.compile(r"(?ims)^(?:#{1,6}\s+\**|\*\*)(?:[\d.]+\s+)?(?:introduction|background|related\s+work|discussion)\b.*?(?=^#{1,2}\s|^\*\*[^*\n]+\*\*\s*$|\Z)")
OWN_DATA = re.compile(r"\b(?:all|generated|supporting|underlying|analy[sz]ed)\b", re.I)
# "Our data use agreement prohibits sharing subject-level data": the reason why the data stay closed. Not "Hospital policy
# prohibits sharing patient data with external servers, so we ran the model locally", which explains the method, and not
# "The monitoring board charter prohibits disclosure of interim data", which is about blinding.
DATA_CLOSED = re.compile(r"\bagreements?\b[^.;\n]{0,60}?\b(?:prohibits?|precludes?|forbids?|(?:does|do)\s+not\s+(?:allow|permit))\s+"
                         r"(?:us\s+from\s+)?(?:the\s+|public\s+)*(?:sharing|distribution)\s+(?:of\s+)?(?:the\s+|these\s+|any\s+|our\s+)?(?:[\w\u2010-]+\s+){0,2}data(?:\s+publicly)?\W*$", re.I)


def data_sentence(text: str) -> str | None:
    """The sentence, in a paper without a labelled statement, that says how its data can be had or why they cannot."""
    body = OTHER_PART.sub("\n\n", re.split(r"(?im)^#{1,6}\s+\**(?:references|bibliography)\b", text)[0])
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n\s*\n", body):
        s = re.sub(r"\s+", " ", s).strip()
        if DATA_CLOSED.search(s):
            return s
        if (m := DATA_OFFERED.match(s)) and not OTHERS_DATA.search(s):
            items = re.split(r",\s*(?:and\s+)?|\band\b|\([^()]*\)", m["what"])
            if any(DATA_ITEM.match(i) and not NOT_THE_DATA.search(re.split(r"\bdata", i, flags=re.I)[0]) for i in items) and (
                    m["asked"] or OWN_DATA.search(m["what"])):
                return s
    return None


# A review that says it is a narrative one, or a printed lecture, has no data of its own to share.
NO_OWN_DATA_TITLE = re.compile(r"\bnarrative\s+(?:\w+\s+)?review\b|\bmini-?\s?review\b|\b(?:award|memorial)\s+lecture\b", re.I)
NO_OWN_DATA_SENTENCE = re.compile(
    r"\b(?:this|the\s+present)\s+(?:(?:narrative\s+(?:\w+\s+)?|mini-?\s?)review\b|"
    r"(?:article|paper|review|work)\s+(?:is|was)\s+(?:(?:conducted|written|designed)\s+as\s+)?(?:a\s+)?(?:narrative\s+(?:\w+\s+)?(?:review|overview)|mini-?\s?review)\b)"
    r"(?!\s+(?:by|of\s+\d|\())", re.I)
# "We interviewed 24 surgeons": there are data, whatever the paper calls itself.
OWN_PARTICIPANTS = re.compile(r"\bwe\s+(?:interviewed|enrol\w+|recruited|surveyed)\b|\binformed\s+consent\s+was\b|\b(?:review|read|reviewed)\s+(?:of\s+)?[\d,]+\s+(?:\w+\s+){0,2}(?:charts?|records?|patients|cases|scans|images)\b", re.I)
OWN_RESULTS = re.compile(r"^(?:#{1,6}\s+\**(?:[\d.]+\s+)?(?:(?:main|key|survey|study)\s+)?(?:results?|findings|case\s+(?:presentation|report|description))\b|"
                         r"\**(?:[\d.]+\s+)?results?\W*$)", re.I | re.M)
OWN_STUDY_TITLE = re.compile(r"\b(?:systematic|scoping|umbrella|meta-?analys[ei]s|trial|cohort|cross-sectional|case-control|retrospective|prospective|surveys?|"
                             r"case\s+(?:reports?|series)|randomi[sz]ed)\b", re.I)


def has_no_own_data(text: str) -> bool:
    title = next((x for x in text.splitlines() if x.strip()), "")
    body = re.split(r"(?im)^#{1,6}\s+\**(?:references|bibliography)\b", text)[0]
    return not OWN_RESULTS.search(body) and not OWN_PARTICIPANTS.search(body) and not OWN_STUDY_TITLE.search(title) and bool(
        NO_OWN_DATA_TITLE.search(title) or NO_OWN_DATA_SENTENCE.search(body))


def offered_on_request(blk: str) -> bool:
    """Not "The data cannot be provided on request because participant consent prohibits external sharing"."""
    return bool(REASONABLE_REQUEST.search(blk)) or not DEPOSITED.search(blk) and any(
        not REFUSED.search(blk[:m.start()]) for m in OTHER_REQUEST.finditer(blk))


def find_statement(text: str, key: str) -> str | None:
    """The labelled section, else the paragraph that carries the unlabelled statement."""
    blk = find_section(text, SECTION_LABELS[key])
    if blk is None and key in STATEMENT_SENTENCES:
        for para in re.split(r"\n\s*\n", text):
            if STATEMENT_SENTENCES[key].search(para):
                return para.strip()
    if blk is None and key == "data_availability":
        return data_sentence(text)
    return blk


# A code statement that needs no link: there is no code, or the authors say why it stays closed.
NO_CODE_TO_LINK = re.compile(
    r"^\W*(?:not\s+applicable|n/?a|none)\W*$|"
    r"\bno\s+(?:(?:new|custom|original|specific|computer|bespoke)\s+)*code\s+(?:was|were|has\s+been)\s+(?:\w+\s+or\s+)?(?:generated|used|developed|written|created|produced)\b|"
    r"\bcode\b[^.\n]{0,80}\b(?:is|are)\s+proprietary\b|"
    r"\bcode\b[^.\n]{0,80}\bcannot\s+be\s+(?:\w+\s+)?(?:shared|released|disclosed)\s+(?:due\s+to|because|owing\s+to|for\s+(?:\w+\s+)?reasons)\b", re.I | re.M)


def _err(msg: str) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return 2


def load_policy(path: Path, journal: str | None) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if journal:
        key = re.sub(r"[\s_]+", "-", journal.strip().lower())
        rows = data.get("journals", {})
        row = rows.get(key) or (rows.get("jama") if key.startswith("jama-") else None)  # one policy for the JAMA Network
        if row:
            return row
    return data.get("default", {})


def find_section(text: str, pattern: str) -> str | None:
    """Return the block of text under a heading/bold label matching `pattern`."""
    lines = text.splitlines()
    head = re.compile(r"^\s*(?:#{1,6}\s*|\*\*\s*)?(?:" + pattern + r")\b", re.IGNORECASE)
    start = None
    for i, ln in enumerate(lines):
        if head.search(ln):
            start = i
            break
    if start is None:
        return None
    out = [lines[start]]
    for ln in lines[start + 1:]:
        if re.match(r"^\s*#{1,6}\s+\S", ln):
            break
        out.append(ln)
    return "\n".join(out).strip()


# "We used ChatGPT", "the authors used an AI tool": the object of the verb is the tool.
AI_TOOL_USED = re.compile(
    r"\b(?:we|the authors?)\b[^.\n]{0,40}\b(?:used|employed|utili[sz]ed|engaged)\s+(?:[\w-]+\s+){0,3}?"
    r"(?:ChatGPT|GPT-?\d|Claude|Copilot|Gemini|Llama|(?:generative |an? )?(?:AI|artificial intelligence|large language model)\b[\w -]{0,20}\b(?:tools?|assistants?))",
    re.IGNORECASE)
# "AI use disclosure", "Use of AI tools", "Declaration of generative AI in the writing process"
_AI = r"(?:\bAI\b|artificial intelligence|language models?|\bLLMs?\b|ChatGPT)"
_USE = r"(?:disclos\w*|declar\w*|statement|\buse of (?:generative |an? )?(?:AI|artificial|large|language|LLM|ChatGPT)|\buse (?:disclos|statement)|\bin (?:the )?(?:writing|preparation|preparing)\b)"
AI_LABEL = re.compile(rf"(?:generative )?(?:AI|artificial intelligence)(?: (?:use|usage|tools?|assistance))?\W*$|(?=[^\n]{{0,80}}{_AI})(?=[^\n]{{0,80}}{_USE})", re.IGNORECASE)
STUDY_PART = re.compile(r"(?:\d[\d.]*\s+)?(?:abstract|introduction|background|(?:materials? and |patients? and )?methods?|results?|"
                        r"discussion|limitations?|conclusions?)\b", re.IGNORECASE)


def ai_disclosure_blocks(text: str) -> list[tuple[str, str]]:
    """Every paragraph that says the authors used an AI tool to prepare the paper, with the paragraph after it,
    which often carries "the authors take full responsibility".

    A model that the study tests or runs its data through is a study component. TRIPOD-LLM and MI-CLEAR-LLM ask for
    its version, access route and dates in the Methods, and the reporting checklists cover it; "we used GPT-4o to
    screen the abstracts" is not a writing disclosure with parts missing.
    """
    out: list[tuple[str, str]] = []
    trail: list[tuple[int, str]] = []  # the headings a paragraph stands under
    section: list[tuple[int, str]] | None = None  # the AI section that the last block came from
    study = ""                         # what the abstract, Methods and Results say
    parts = [p.strip() for p in re.split(r"\n\s*\n|(?m:^(#{1,6}[ \t].*)$)", text) if p and p.strip()]
    n_headings = sum(p.startswith("#") for p in parts)
    for i, para in enumerate(parts):
        heading = re.match(r"(#{1,6})\s+\**\s*(.*)", para)
        if heading:
            if i == 0 and n_headings > 1:
                continue  # the title: "Use of Large Language Models in Radiology" labels no disclosure
            trail = [h for h in trail if h[0] < len(heading.group(1))] + [(len(heading.group(1)), heading.group(2))]
            continue
        titles = [t for _, t in trail]
        in_study = any(STUDY_PART.match(t) for t in titles)
        about_ai = not in_study and any(AI_LABEL.match(t) for t in titles + re.findall(r"^\**([^*\n]{3,80})\*\*", para))
        if any(re.match(r"(?:\d[\d.]*\s+)?(?:abstract|.{0,14}methods?|results?)\b", t, re.I) for t in titles):
            study += "\n" + para
        if about_ai and out and section == trail:  # "**Tool:** ...", "**Version:** ...", each a paragraph of one statement
            out[-1] = (out[-1][0] + "\n" + para, "")
            continue
        if any(re.match(r"(?:references|bibliography)\b", t, re.I) for t in titles) or not (
                AI_TRIGGER.search(para) or TOOL_NAME.search(para)):
            continue
        used = AI_TOOL_USED.search(para)
        tool = used and TOOL_NAME.search(used.group(0))
        own_part = any(re.search(r"\b(?:methods?|results?|abstract)\b", t, re.I) for t in titles)
        # A use with another purpose counts outside the study's own part, unless the study itself runs that tool.
        other_use = used and not (re.search(re.escape(tool.group(0)), study, re.I) if tool else AI_TRIGGER.search(study)) \
            and not own_part
        writing_use = AI_WRITING_USE.search(para) and (
            not in_study or THIS_PAPER.search(para)
            # "### Use of generative AI" in the Methods, over a paragraph on language or readability
            or (any(AI_LABEL.match(t) for t in titles) and re.search(r"\b(?:language|grammar|spelling|writing|english)\b", para, re.I))
            or (not own_part and re.search(r"\b(?:we|the authors?)\b[^.\n]{0,20}\b(?:used|employed|utili[sz]ed)\b", para, re.I)))
        if about_ai or writing_use or other_use:
            after = parts[i + 1] if i + 1 < len(parts) and not parts[i + 1].startswith("#") else ""
            out.append((para, after))
            section = list(trail) if any(AI_LABEL.match(t) for t in titles) else None
    return out


# What the authors review when they answer for the paper: "the output", "the ChatGPT-edited text", "all content".
REVIEWS_THE_PAPER = re.compile(
    r"\b(?:review|check|verif|edit|revis|approv|responsib)\w*(?:\s+(?:and|or|carefully|critically|\w+ed|the|all|its|any|this|full|for|of|final|resulting|entire|"
    r"[\w.-]+-(?:generated|edited|assisted|suggested|revised|polished)|ChatGPT|AI))*"
    r"\s+(?:outputs?|texts?|contents?|suggestions?|edits?|changes|corrections?|manuscript|paper|article|work|publication|draft|wording|language)\b", re.I)


def grammar_help(text: str) -> list[tuple[str, str]]:
    """In a paper without any other disclosure, the paragraph saying that a tool helped with grammar, of which text it does
    not say, with the sentences anywhere in the paper that take responsibility."""
    parts = [p.strip() for p in re.split(r"\n\s*\n|(?m:^(#{1,6}[ \t].*)$)", text) if p and p.strip()]
    body = []
    for p in parts:
        if re.match(r"#+\s+\**\s*(?:[\d.]+\s+)?(?:references|bibliography)\b", p, re.I):
            break
        body.append(p)
    for i, para in enumerate(body):
        flat = re.sub(r"\s+", " ", para)
        m = None if para.startswith("#") else GRAMMAR_ONLY.search(flat)
        if not m:
            continue
        # "The authors reviewed the output of ChatGPT" beside it belongs to the disclosure, a review of study material does
        # not. In another paragraph such a sentence is a disclosure of its own, which answers for this one.
        rest = " ".join(x for x in re.split(r"(?<=[.!?])\s+", flat[:m.start()] + " " + flat[m.end():])
                        if not TAKES_RESPONSIBILITY.search(x) or not REVIEWS_THE_PAPER.search(x))
        rest += "\n" + "\n".join(p for j, p in enumerate(body) if j != i and not AI_LABEL.match(re.sub(r"^#+\s*", "", p)))
        if AI_TRIGGER.search(rest) or TOOL_NAME.search(rest) or TEXT_AI.search(rest) or (
                ANY_AI.search(rest) and READS_WELL.search(rest + m.group(0))):
            continue
        return [(para, " ".join(x for x in re.split(r"(?<=[.!?])\s+|\n", rest) if re.search(r"\b(?:responsib|accountab)", x, re.I)))]
    return []


def ai_missing(block: str, after: str, date_required: bool) -> list[str]:
    """What journals ask of a writing disclosure and this one lacks. ICMJE and most journals ask for the tool and how
    it was used, many for its version, and JAMA Network also for the dates. None asks how the tool was reached."""
    about = " ".join(s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", block) if AI_TRIGGER.search(s) or TOOL_NAME.search(s) or re.search(r"\b(?:tools?|models?|access\w*|dates?)\b", s, re.I))
    if not AI_TRIGGER.search(block) and not TOOL_NAME.search(NO_VERSION.sub("", block)):
        return []  # a grammar or translation service, not called AI
    service = NO_VERSION.search(block) and not TOOL_NAME.search(NO_VERSION.sub("", block))
    checks = [("tool name", TOOL_NAME.search(block)), ("version", service or TOKEN_VERSION.search(block) or any(DECIMAL_AFTER.match(block, t.end()) for t in TOOL_NAME.finditer(block))),
              ("date", TOKEN_DATE.search(about) or not date_required),
              ("responsible party", TOKEN_RESPONSIBLE.search(block) or TAKES_RESPONSIBILITY.search(after))]
    return [name for name, present in checks if not present]


_ANY_AI = r"(?:\bAI\b|artificial intelligence|language models?|\bLLMs?\b|ChatGPT)"
_USED = r"(?:used|employed|utili[sz]ed|involved)"
NO_AI_USED = re.compile(rf"\b(?:no|neither) [^.\n]{{0,30}}?{_ANY_AI}(?:[^.\n]|\.(?=\w)|e\.g\.){{0,80}}?\b(?:was|were|has been|have been) {_USED}|"
                        rf"\bwithout\b[^.\n]{{0,40}}{_ANY_AI}|\bno use of [^.\n]{{0,20}}{_ANY_AI}|"
                        rf"{_ANY_AI}[^.\n]{{0,40}}\b(?:was|were|has|have) not (?:been )?{_USED}|"
                        rf"\b(?:did not|didn't|have not|has not|had not) (?:use|employ|utili[sz]e)d?\b[^.\n]{{0,40}}{_ANY_AI}", re.I)
EXCEPTION = re.compile(r"\b(?:but|except|other than|apart from|besides|however)\b", re.I)


def without_denials(block: str) -> str:
    """The disclosure without its sentences that deny a use: "No AI was used for images" leaves the use beside it."""
    sentences = re.split(r"(?<![eg]\.[eg])(?<=[.!?])\s+(?=[A-Z])", block)
    # "ChatGPT was used for editing, and no AI tools were used for images": each half says its own.
    halves = []
    for s in sentences:
        parts = re.split(r"[,;]?\s+(?:and|but|while|whereas)\s+", s)
        both = len(parts) > 1 and all(re.search(_ANY_AI, p, re.I) or TOOL_NAME.search(p) for p in parts)
        halves += parts if both else [s]
    return " ".join(s for s in halves if not NO_AI_USED.search(s) or EXCEPTION.search(s))


def writing_gaps(blocks: list[tuple[str, str]], date_required: bool) -> list[str]:
    """What the disclosures lack. One paragraph may only mention what another states in full about the same tool."""
    owing = [(rest, after) for b, after in blocks
             if AI_TRIGGER.search(rest := without_denials(b)) or TOOL_NAME.search(rest)]
    by_tool: dict[str, list[list[str]]] = {}
    for b, after in owing:
        gaps = ai_missing(b, after, date_required)
        for tool in {re.sub(r"[\W\d]+", "", t.group(0)).lower() for t in TOOL_NAME.finditer(b)} or {""}:
            by_tool.setdefault(tool, []).append(gaps)
    if len(by_tool) > 1:
        by_tool.pop("", None)
    return max((min(g, key=len) for g in by_tool.values()), key=len, default=[])


def check(text: str, policy: dict, ai_study: bool, require: set[str], strict: bool, venue: str | None = None) -> dict:
    findings: list[dict] = []
    notes: list[str] = []

    # --- AI disclosure (only when the authors say that they used an AI tool to prepare the paper) ---
    blocks = ai_disclosure_blocks(text)
    if blocks:
        missing = writing_gaps(blocks, policy.get("ai_date_required", False))
        if missing:
            findings.append({"rule": "ai_disclosure_tokens", "severity": "hard",
                             "detail": f"AI disclosure does not state: {', '.join(missing)}"})
        if any(PLACEHOLDER.search(b) for b, _ in blocks):
            findings.append({"rule": "ai_disclosure_placeholder", "severity": "hard",
                             "detail": "AI disclosure contains an unresolved placeholder ([version]/[date]/TODO/...)"})
    elif grammar_help(text):
        missing = writing_gaps(grammar_help(text), policy.get("ai_date_required", False))
        if missing:
            findings.append({"rule": "ai_disclosure_unclear", "severity": "soft",
                             "detail": "the paper says that an AI tool helped with language but not of which text; if it was this "
                                       f"paper, the disclosure also needs: {', '.join(missing)}"})
    if not blocks and "ai_disclosure" in require:
        findings.append({"rule": "ai_disclosure_present", "severity": "hard",
                         "detail": "no AI-use disclosure found, but --require ai_disclosure was set"})

    # --- Data availability ---
    data_blk = find_statement(text, "data_availability")
    data_required = policy.get("data_required", False) or ("data_availability" in require)
    if data_blk is None:
        if data_required and not venue and "data_availability" not in require and has_no_own_data(text):
            notes.append("no Data Availability statement, and none is asked for here because the paper calls itself a narrative review "
                         "or lecture; some journals still want \"No new data were generated\"")
        elif data_required:
            findings.append({"rule": "data_availability_present", "severity": "hard",
                             "detail": "no Data Availability statement found"})
    else:
        if policy.get("repository_required") and offered_on_request(data_blk) and not RESOLVABLE.search(data_blk):
            findings.append({"rule": "data_availability_hollow", "severity": "soft",
                             "detail": "Data Availability is 'available on request' but the journal expects a repository/DOI"})

    # --- Code availability (AI/ML studies) ---
    code_blk = find_section(text, SECTION_LABELS["code_availability"])
    code_required = ("code_availability" in require) or (ai_study and policy.get("code_required_if_ai", False))
    if code_blk is None:
        if code_required:
            findings.append({"rule": "code_availability_present", "severity": "hard",
                             "detail": "no Code Availability statement found for an AI/ML study"})
    elif not RESOLVABLE.search(code_blk) and (code_required or not NO_CODE_TO_LINK.search(code_blk) or re.search(r"\b(?:up)?on\s+(?:\w+\s+)?request\b|\bfrom\s+the\s+(?:\w+\s+)?authors?\b|\bwill\s+be\b|\bcode\s+was\s+used\b(?<!no code was used)(?<!no custom code was used)", code_blk, re.I)):
        findings.append({"rule": "code_availability_resolvable", "severity": "soft",
                         "detail": "Code Availability statement has no resolvable URL/DOI (github/zenodo/doi.org)"})

    # --- Funding / COI presence ---
    for key in ("funding", "coi"):
        blk2 = find_statement(text, key)
        if blk2 is None:
            sev = "hard" if key in require else "soft"
            findings.append({"rule": f"{key}_present", "severity": sev,
                             "detail": f"no {key.upper() if key == 'coi' else key.title()} statement found"})

    hard = any(f["severity"] == "hard" for f in findings)
    if hard:
        verdict = "BLOCKER"
    elif findings:
        verdict = "BLOCKER" if strict else "ADVISORY"
    else:
        verdict = "CLEAN"
    return {"verdict": verdict, "ai_disclosure_found": bool(blocks), "findings": findings, "notes": notes}


def main() -> int:
    ap = argparse.ArgumentParser(description="Check AI-disclosure + data/code-availability statements.")
    ap.add_argument("--manuscript", required=True)
    ap.add_argument("--journal")
    ap.add_argument("--policy")
    ap.add_argument("--ai-study", action="store_true")
    ap.add_argument("--require", action="append", default=[],
                    choices=["ai_disclosure", "data_availability", "code_availability", "funding", "coi"])
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--out")
    args = ap.parse_args()

    man = Path(args.manuscript)
    if not man.is_file():
        return _err(f"manuscript not found: {man}")
    policy_path = Path(args.policy) if args.policy else \
        Path(__file__).resolve().parent.parent / "references" / "journal_availability_policy.json"
    if not policy_path.is_file():
        return _err(f"policy not found: {policy_path}")

    policy = load_policy(policy_path, args.journal)
    report = check(man.read_text(encoding="utf-8"), policy, args.ai_study, set(args.require), args.strict, args.journal or args.policy)

    out_path = Path(args.out) if args.out else Path("qc") / "disclosure_availability_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"detector": "check_disclosure_availability", **report}, indent=2) + "\n", encoding="utf-8")

    print("=" * 41)
    print(" Disclosure & Availability")
    print("=" * 41)
    print(f"journal: {args.journal or 'default'}   ai-study: {args.ai_study}")
    print(f"verdict: {report['verdict']}")
    for f in report["findings"]:
        print(f"  [{f['severity']}] {f['rule']}: {f['detail']}")
    for n in report["notes"]:
        print(f"  note: {n}")
    print(f"report: {out_path}")

    if report["verdict"] == "BLOCKER":
        print("\nDISCLOSURE_AVAILABILITY_BLOCKER", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
