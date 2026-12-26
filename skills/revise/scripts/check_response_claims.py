#!/usr/bin/env python3
"""Response-letter claim <-> revised-manuscript verification (rule-backed gate).

A response-to-reviewers letter asserts concrete edits: "we added the sentence
'...'", "we now cite Tariq et al. [15]". The single-source-of-truth is the
*revised manuscript*, not the response prose — yet a claimed edit can be absent
from the body (a real incident: an added Discussion citation was described in the
response but never inserted, and both a reviewer round and the authors missed it
until a body grep). This gate makes that class deterministic for both sides:
`/revise` (author, before sending) and `/peer-review` (reviewer, verifying the
author's claims against the revised manuscript).

It is deliberately conservative — it verifies only claims carrying a strong,
checkable anchor, so paraphrase and honest rewording do not false-positive:

  * RESPONSE_QUOTE_UNVERIFIED (major) — the letter says specific text was
    added / inserted / "now reads" (or labels it "Changes to text:") and quotes it
    verbatim, but that quoted text is absent from the revised manuscript body. Each
    quotation is read to its closing mark, so a long quote is checked whole.
  * RESPONSE_QUOTE_UNRESOLVED (minor) — the quoted text IS there in order, but
    only once foreign tokens are allowed between its words, or a word or two is
    missing. That is the signature of a dirty extraction (a bled reference
    column, PDF line numbers, a footnote marker, a hyphen split across a line),
    not of an edit that was never made. Reported so a human looks; never counted
    as drift. A contiguous substring test cannot tell these apart and calls a
    correct quote absent — the failure that once came one step from having two
    accurate verbatim quotes deleted. Matching lives in _quote_match.py.
  * RESPONSE_CITATION_UNVERIFIED (major) — the letter says a citation was added
    / "now cite(d)", but none of the cited tokens ([N] / [@key] / Author et al.)
    appear in the revised manuscript body.

With --values revision_values.json (the revision-time numerical audit table, declared), each
entry's anchor sentence is located in the body and its declared values are checked there:

  * RESPONSE_VALUE_MISMATCH (major) — the anchor is in the body word for word, but a declared
    value is not among the numbers of the block that holds it: a .docx paragraph or table row,
    or a blank-line-separated .md block or '|' table row (mid-dot decimals, space or comma
    thousands, decimal commas, minus/en-dash signs and leading-dot P values folded).
  * RESPONSE_VALUE_NOT_ASSESSED (minor) — the anchor is not found or only approximately, or
    the value is missing from text whose numbers cannot all be read (superscripts, x10^n,
    e-notation).

Text the letter says was changed does not always live in the manuscript file: a
new title sits on the title page, a paragraph in the supplement, a caption in a
figure source. --extra-source (repeatable) names those files:

  * RESPONSE_QUOTE_IN_EXTRA_SOURCE / RESPONSE_CITATION_IN_EXTRA_SOURCE (minor) —
    the quoted text (word for word) or the cited token is absent from the
    manuscript and present in a named extra source. Not counted as drift, and
    always printed with the file it was found in, because the gate cannot tell
    whether that file is where the letter says the edit went: confirm it is.
    Anything short of a word-for-word match in an extra source changes nothing.

Vague claims with no quote and no citation ("we clarified the Methods") are not
verifiable and are intentionally NOT flagged. Reviewer-comment blockquotes
(lines beginning with '>') are excluded so the reviewer's own quoted text is
never mistaken for an author addition.

Reviewer text that is not in a blockquote is checked like the authors' text, and
nothing else is ever excluded. A finding gets a note ("possible_reviewer_text" in
the JSON, a "note:" line in the report) when the quoted text (for a citation
claim: the claim and every citation it names) follows a reviewer or comment label
at the start of a line ("Comment 2:", "**Reviewer 1, Comment 3.**", "Comment E-1:",
"Major comment 1.", "Referee #2:", "Editor:") with, in between, no response label
("Response:", "Reply 2.", "Response (page 3):", "Response to R1-1:", "Changes to
text:", "Manuscript change:", "Action taken:", "Revised:") and, outside
double-quoted quotations, no wording in the authors' voice (we / our / us, thank
you, as suggested / requested / recommended / advised, apologise). A response
label that opens its line is emphasised, capitalised or ends in ':'. Inside a line
it shows one of three signs when it is capitalised and two when it is not:
emphasis, a closing ':', the end of a sentence before it. So "treatment response.",
"Complete Response (CR)." and "in response to Reviewer 2" are prose. A reviewer
label followed by a sentence that goes on ("**Reviewer 2**, the following ...",
or "Reviewer 1" at the end of a line and "requested ..." on the next) is prose
too. The labelled part ends at the next blank line, the next label, a Markdown
table row or a removed blockquote; in a .docx letter it also ends with its Word
paragraph. The place of the quotation decides, not the place of the verb, because
a quotation is paired with the first claim verb that reaches it and that verb may
be in another paragraph. The note changes no verdict, severity, count or exit
code: with --strict the exit code is 1 when any finding is major, noted or not. It
only says who may be speaking, so that a reader checks before acting, and a
finding without a note may still be a reviewer's text. Known limits. No note: a
comment with no such label, a comment separated from its label by a blank line (in
.docx, by a paragraph break), a comment in a Markdown table row, a comment that
itself uses the authors'-voice wording or a response label ("Response: complete in
40%.", also inside a quotation or as the capitalised first word of a wrapped
line), a label closed by emphasis or the end of its line and followed by a
lower-case word (on the next line too, unless the label is a heading), and, in a
text letter, a label with no heading or list marker that does not end in ':' on a
line whose previous line stops mid-sentence (it reads as a wrapped line of
prose). A note on the authors' text: an authors'
sentence with none of that wording that follows a labelled comment with no blank
line and no response label between them (a .docx letter loses its emphasis, so a
response label there needs its other signs), also when an unmatched double
quotation mark hides that wording, and when a wrapped line of the authors' prose
happens to begin with a label that ends in ':' ("Response to" / "Reviewer 2: ...").

Usage:
    check_response_claims.py --response response.md --manuscript revised.md [--strict]
    check_response_claims.py --response r.md --manuscript revised.md --values revision_values.json
    check_response_claims.py --response r.md --manuscript revised.docx --out qc/response_claims.json
    check_response_claims.py --response r.md --manuscript revised.md \
        --extra-source title_page.md --extra-source supplement.md

Exit 0 when every anchored claim is verified (or none exist). With --strict,
exit 1 if any major verdict fires. Exit 2 on a missing file or an unreadable or malformed
--values file (the message names the field). Stdlib only; .docx read via python-docx when
available.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _quote_match import match_quality, normalize as _qm_normalize  # noqa: E402  (same-dir helper)
from decimal import Decimal, InvalidOperation  # noqa: E402

# A claim that asserts an addition/edit to the manuscript.
CLAIM_VERB = re.compile(
    r"\b("
    r"added the (?:sentence|statement|clause|text|following|phrase)|"
    r"added a (?:sentence|statement|clause|citation|reference|paragraph)|"
    r"we (?:have )?added|have added|now added|"
    r"inserted|included the (?:sentence|statement|text|citation|reference)|"
    r"now (?:reads|read|states|state)|"
    r"(?:revised|changed|reworded|rephrased|amended) [^.\n]{0,60}? to (?:read|state)|"
    r"now cites?|now cited|we (?:now )?cite|added (?:the )?(?:citation|reference)s?"
    r")\b"
    # The labelled form many letters use instead of a verb: 'Changes to text: "..."' or
    # 'Changes to Text (page 5, lines 3-4): "..."'. Its quote is the claimed new text.
    r"|\bchanges?\s+to\s+(?:the\s+)?text\b(?:\s*\([^)\n]{0,80}\))?\s*:",
    re.IGNORECASE,
)

# A quotation opens at one of these marks and closes at a matching one. Single marks are
# also apostrophes, so a single-quoted quotation closes only at a mark that is not followed
# by a letter or digit ("the model's output" does not end the quotation).
QUOTE_CLOSERS = {'"': '"”', "“": "”\"", "‘": "’'", "'": "'’"}
MIN_QUOTE_CHARS = 12  # a sentence-like assertion, not a single quoted term
PARA_BREAK = re.compile(r"\n[ \t]*\n")

# Citation tokens claimed as added.
CIT_NUMERIC = re.compile(r"\[(\d{1,3}(?:\s*[,–-]\s*\d{1,3})*)\]")
CIT_BIBKEY = re.compile(r"\[@([A-Za-z0-9_:.\-]+)\]")
CIT_AUTHOR = re.compile(r"\b([A-Z][A-Za-zÀ-ſ'-]{2,})\s+et\s+al\.?")
# Brackets in the BODY, pandoc's escaped '\[5\]' included. A bracket whose content parses as
# a pure numeric list ('[3; 5, 8-10]', '[5--7]', '[ 5 ]') is checked by whole element, so [15]
# does not cite 5. Any other bracket ('[5, see also 8]', '[5, p. 12]') keeps the lenient
# prefix match below, so nothing the lenient match cleared is newly flagged.
BODY_BRACKET = re.compile(r"\\?\[([^\[\]\n]{0,80}?)\\?\]")
RANGE_DASH = re.compile(r"-{2,3}|[\u2010-\u2015\u2212\uff0d~\u301c]")
NUMERIC_LIST = re.compile(r"\s*\d{1,4}(?:\s*[,;-]\s*\d{1,4})*\s*")

# Chars after a claim verb in which its object must START. A quotation that opens inside
# the window is read to its own closing mark however long it runs: truncating it at the
# window edge used to lose its closing mark, and the quote silently went unchecked.
WINDOW = 320


def _closing_mark(prose: str, i: int) -> int | None:
    """Index of the mark that closes the quotation opened at prose[i], within its paragraph."""
    closers = QUOTE_CLOSERS[prose[i]]
    single = prose[i] in "‘'"
    brk = PARA_BREAK.search(prose, i)
    limit = brk.start() if brk else len(prose)
    for j in range(i + 1, limit):
        if prose[j] in closers:
            if single and j + 1 < len(prose) and prose[j + 1].isalnum():
                continue  # an apostrophe inside the quotation, not its end
            return j
    return None


def quotes_opening_near(prose: str, start: int, window: int = WINDOW):
    """Yield (open_index, text) for each quotation that opens within `window` of `start`."""
    i, end = start, min(len(prose), start + window)
    while i < end:
        if prose[i] in QUOTE_CLOSERS and (i == 0 or not prose[i - 1].isalnum()):
            j = _closing_mark(prose, i)
            if j is not None:
                yield i, prose[i + 1 : j]
                i = j + 1
                continue
        i += 1


def read_text(path: Path, para_starts: set | None = None) -> str:
    """Return plain text from .md/.txt or .docx (recursive paragraphs + tables). For a .docx,
    a set passed as `para_starts` receives the offsets in that text where a Word paragraph
    starts (a paragraph holds more than one line when it has a manual line break)."""
    if path.suffix.lower() == ".docx":
        try:
            from docx import Document  # type: ignore
            from docx.document import Document as _Doc  # noqa: F401
        except Exception as exc:  # pragma: no cover
            raise SystemExit(f"python-docx required to read {path}: {exc}")
        doc = Document(str(path))
        parts: list[str] = []

        def walk_table(tbl):
            for row in tbl.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        parts.append(p.text)
                    for t in cell.tables:
                        walk_table(t)

        for p in doc.paragraphs:
            parts.append(p.text)
        for t in doc.tables:
            walk_table(t)
        if para_starts is not None:
            pos = 0
            for part in parts:
                para_starts.add(pos)
                pos += len(part) + 1
        return "\n".join(parts)
    return path.read_text(encoding="utf-8", errors="replace")


def normalize(s: str) -> str:
    """Casefold + collapse whitespace + strip markdown emphasis for substring match."""
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"')
    s = re.sub(r"[*_`]", "", s)  # markdown emphasis / code ticks
    s = re.sub(r"\s+", " ", s)
    return s.casefold().strip()


def strip_response_blockquotes(text: str) -> str:
    """Drop reviewer-comment blockquote lines (>) so their quotes aren't scanned."""
    keep = [ln for ln in text.splitlines() if not ln.lstrip().startswith(">")]
    return "\n".join(keep)


# --------------------------------------------------------------------- who may be speaking
# Nothing in this section removes or changes a finding. It decides only whether a finding is
# printed with a note that its text may be the reviewer's (see the module docstring).
_LBL_LEAD = (r"[ \t]*(?P<mark>#{1,6}[ \t]+|[-+*][ \t]+|\d+[.)][ \t]+)?"
             r"(?P<emph>\*\*|__|\*|_)?[ \t]*")
# "2", "#2", "R1-1", "2.3" and, for an editor's comment, "E-1".
_LBL_ID = r"(?:[ \t]*#?[ \t]*(?:[a-z][.\-]?)?\d+[a-z]?(?:[.\-][a-z]?\d+[a-z]?)*)?"
# A label ends in ':' or '.' ("Comment 3.2 was addressed ..." is a sentence, so not in a '.'
# before a digit), or in ')', closing emphasis or the end of the line. After one of those last
# three, _opens_label looks at what follows (_GOES_ON).
_LBL_END = (r"(?:[ \t]*\([^()\n]{0,40}\))?[ \t]*"
            r"(?::|\.(?!\d)|[)\]]|\*\*|__|\*(?!\*)|_(?!_)|$)")
_LBL_NOUN = (r"(?:(?:major|minor|general|specific|additional)[ \t]+)?"
             r"(?:comment|point|query|question|concern|remark)s?")
_LBL_WHO = r"(?:reviewer|referee|(?:(?:associate|handling|academic)[ \t]+)?editor)"
# A reviewer or comment label at the start of a line: "Reviewer 1, Comment 2.", "**Comment 3.**",
# "Major comment 1:", "Referee #2:", "## Reviewer 2", "- Point 2:", "Editor:". "Reviewer 2, we
# have added ..." and "Comment 2 raised ..." are prose, not labels.
REVIEWER_LABEL = re.compile(
    _LBL_LEAD + r"(?P<body>" + _LBL_WHO + r"(?:['\u2019]s)?" + _LBL_ID + r"(?:['\u2019]s)?"
    + r"(?:[ \t]*[,:.\-\u2013]?[ \t]*" + _LBL_NOUN + _LBL_ID + r")?"
    + r"|" + _LBL_NOUN + _LBL_ID + r")" + _LBL_END, re.IGNORECASE)
_LEAD = re.compile(_LBL_LEAD)
# After a label that emphasis, a bracket or the end of the line closes, a sentence that goes on:
# "**Reviewer 1** noted that ...", "**Reviewer 2**, the following ...", "**Reviewer 1**'s point
# ...", "**Reviewer 2** (the statistician) asked ...". Such a line is the authors' prose with
# the reviewer as its subject.
_GOES_ON = re.compile(r"[ \t*_]*(?:['\u2019]s\b|(?:\([^()\n]{0,40}\)[ \t]*)?[,;\u2013\u2014-]?[ \t]*[a-z])")
# A response label: "Response:", "Reply 2.", "Authors' response:", "Response (page 3):",
# "Response to Reviewer 1's comment:", "Response to R1-1:", "Changes to text:", "Changes made
# to the manuscript:", "Manuscript change:", "Action taken in the revised manuscript:",
# "Original:", "Revised sentence (page 4):". Which matches count is decided in
# _response_label_at. As for a reviewer
# label, a '.' before a digit does not end one: "Response 3.2 did not address ..." is prose.
_RSP_TO = (r"[ \t]+to[ \t]+(?:the[ \t]+)?(?:" + _LBL_WHO + r"s?['\u2019]?s?" + _LBL_ID + r"(?:['\u2019]s)?"
           + r"(?:[ \t]*,?[ \t]*" + _LBL_NOUN + _LBL_ID + r")?|" + _LBL_NOUN + _LBL_ID
           + r"|" + _LBL_ID[:-1] + r")")
_IN_MS = r"(?:[ \t]+(?:to|in)[ \t]+(?:the[ \t]+)?(?:revised[ \t]+)?(?:text|manuscript))"
RESPONSE_LABEL = re.compile(
    r"(?<![A-Za-z0-9])(?:(?:(?:authors?['\u2019]?s?['\u2019]?|our)[ \t]+)?(?:response|reply|answer)s?"
    + _LBL_ID + r"(?:" + _RSP_TO + r")?"
    + r"|changes?(?:[ \t]+made" + _IN_MS + r"?|" + _IN_MS + r")"
    + r"|manuscript[ \t]+changes?"
    + r"|actions?[ \t]+taken" + _IN_MS + r"?"
    + r"|(?:original|revised)(?:[ \t]+(?:text|manuscript|version|sentence|wording))?)"
    + r"(?:[ \t]*\([^()\n]{0,80}\))?[ \t]*(?P<end>:|\.(?!\d)|[)\]]|\*\*|__|\*|_|$)", re.IGNORECASE)
# "Changes to text:" is also a claim form (CLAIM_VERB), and there it may run over a line break.
_SPLIT_LABEL = re.compile(r"\bchanges?\s+to\s+(?:the\s+)?text\b(?:\s*\([^)\n]{0,80}\))?\s*:", re.IGNORECASE)
# The end of a sentence at the end of a line, closing quotation marks and emphasis allowed.
_SENTENCE_END = re.compile(r"[.?!:;][\"'\u201d\u2019)\]*_]*[ \t]*$")
# The same end of a sentence, inside a line, just before a label (opening emphasis allowed).
_AFTER_SENTENCE = re.compile(r"[.?!:;][\"'\u201d\u2019)\]*_]*[ \t]+[*_(\[]*$")
# A Markdown table row, with or without its outer pipes: one line holds comment and reply.
# After a delimiter row ("---|---", "-|-") every line with a pipe is a row, until one without or
# a removed blockquote; the line before a delimiter row is the header row.
_TABLE_ROW = re.compile(r"^[ \t]*\||[ \t]\|[ \t]|\|[ \t]*$")
_TABLE_SEP = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)+\|?[ \t]*$")
# Wording in the authors' voice. Case matters for "us": "US-guided" is not the authors. A
# letter or digit must not touch the word; '_' and '*' may, as in "_We_ have added".
_AUTHOR_VOICE = re.compile(
    r"(?<![A-Za-z0-9])(?:(?:[Ww]e|WE|[Oo]urs?|OURS?|us)"
    r"|(?i:thank(?:s|[ \t\n]+you)|apolog(?:y|ies|i[sz]e[sd]?)"
    r"|as[ \t\n]+(?:suggested|requested|recommended|advised)))(?![A-Za-z0-9])")
REVIEWER_NOTE = ("This follows a reviewer or comment label, with no response label and no authors' "
                 "wording (we, our, thank you) in between, so it may be the reviewer's text and not "
                 "an authors' claim. The finding stands if the authors wrote it. To keep reviewer "
                 "comments out of this check, put them in '>' blockquote lines.")


def _prose_and_breaks(text: str, para_starts=None):
    """(strip_response_blockquotes(text), offsets in it where blockquote lines were removed,
    offsets in it where a Word paragraph starts). `para_starts` holds those paragraph offsets in
    `text` (see read_text); with None the third value is None: the letter is not a .docx."""
    keep, breaks, pos, dropped = [], set(), 0, False
    paras = None if para_starts is None else set()
    raw, new_para = 0, False
    for ln, full in zip(text.splitlines(), text.splitlines(keepends=True)):
        new_para = new_para or (para_starts is not None and raw in para_starts)
        raw += len(full)
        if ln.lstrip().startswith(">"):
            dropped = True
            continue
        if dropped:
            breaks.add(pos)
            dropped = False
        if new_para:
            paras.add(pos)
            new_para = False
        keep.append(ln)
        pos += len(ln) + 1
    return "\n".join(keep), breaks, paras


def _opens_label(ln: str, wrapped: bool = False, nxt: str = ""):
    """The end of the reviewer or comment label that opens `ln`, or None. A label starts with a
    capital letter unless it is emphasised or follows a heading or list marker, so a wrapped
    line that begins "comment. The Methods now ..." is not one. `wrapped` says the line before
    stopped mid-sentence: then only a label with a heading or list marker, or one that ends in
    ':' (also after its closing emphasis: "**Comment 2**:"), counts, because "... the suggestion
    from\nReviewer 1. The Methods now ..." and the same with "**Reviewer 1**." are the authors'
    prose. `nxt` is the line after: a label that the end of its line closes, a ',' or ';' allowed
    after it, is prose when the sentence goes on there ("Reviewer 1\nrequested", "**Reviewer
    2**,\nwhose question ..."). A Markdown heading is never continued that way."""
    m = REVIEWER_LABEL.match(ln)
    if not m:
        return None
    if not (m.group("mark") or m.group("emph") or ln[m.start("body")].isupper()):
        return None
    closed, rest = m.group(0).rstrip(), ln[m.end():]
    if not closed.endswith((":", ".")):
        heading = (m.group("mark") or "").startswith("#")
        alone = not rest.strip(" \t*_,;")
        if _GOES_ON.match(rest) or (alone and not heading and _GOES_ON.match(nxt)):
            return None
    colon = closed.endswith(":") or (not closed.endswith(".") and re.match(r"[ \t*_]*:", rest) is not None)
    if wrapped and not m.group("mark") and not colon:
        return None
    return m.end()


def _response_label_at(ln: str, start: int = 0):
    """The offset in `ln`, at or after `start`, of the first response label, or None. One that
    opens the line is emphasised, capitalised or ends in ':' ("Response 2" alone on a line
    counts). Inside the line it needs one of three signs when capitalised and two when not:
    emphasis, a closing ':', the end of a sentence before it. "Complete Response (CR)." and
    "please define *response*" are a reviewer's prose."""
    lead = _LEAD.match(ln).end()
    for m in RESPONSE_LABEL.finditer(ln, start):
        at, end = m.start(), m.group("end")
        emph = at > 0 and ln[at - 1] in "*_"
        cap = ln[at].isupper()
        # the ':' may come after closing emphasis or a bracket: "**Response**:", "[response]:".
        # A bracket counts only when it opened just before the label: "(see Response 2):" is prose.
        colon = end == ":"
        tail = None if end in (":", "", ".") else re.match(r"([*_)\]]*)[ \t]*:", ln[m.end():])
        if tail is not None:
            shut = [c for c in end + tail.group(1) if c in ")]"]
            colon = not shut or ln[:at].rstrip("*_")[-1:] == ("(" if shut[0] == ")" else "[")
        if not ln[lead:at].strip("([<*_ \t"):  # it opens the line, brackets allowed: "[Response]"
            if emph or cap or colon:
                return at
            continue
        if end == "":
            continue  # only the end of the line closes it: such a label must open the line
        signs = int(emph) + int(colon) + int(_AFTER_SENTENCE.search(ln, 0, at) is not None)
        if signs >= (1 if cap else 2):
            return at
    return None


def reviewer_spans(prose: str, paras=None, breaks=frozenset()) -> list:
    """[start, end) offsets of text that may be the reviewer's: from a reviewer or comment label
    at the start of a line to the next blank line, the next such label, a removed blockquote or
    the first response label. `paras` is None for a text letter; for a .docx it holds the offsets
    where a Word paragraph starts, and a span also ends with its paragraph. A Markdown table
    row opens no span and ends an open one: its cells may hold comment and reply side by side."""
    split = [m.start() for m in _SPLIT_LABEL.finditer(prose) if "\n" in m.group(0)]
    spans, open_at, pos, prev, in_table = [], None, 0, None, False
    lines = prose.split("\n")
    for k, ln in enumerate(lines):
        # In a text letter a line may be the wrapped rest of the sentence on the line before.
        wrapped = (paras is None and prev is not None and prev.strip() != "" and pos not in breaks
                   and not _SENTENCE_END.search(prev) and not prev.lstrip().startswith("#"))
        in_table = "|" in ln and ((in_table and pos not in breaks) or _TABLE_SEP.match(ln) is not None)
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        row = in_table or _TABLE_ROW.search(ln) is not None or ("|" in ln and _TABLE_SEP.match(nxt) is not None)
        label_end = _opens_label(ln, wrapped, nxt) if ln.strip() and not row else None
        new_para = paras is not None and pos in paras
        if open_at is not None and (new_para or row or not ln.strip() or pos in breaks or label_end is not None):
            spans.append((open_at, pos))
            open_at = None
        if label_end is not None:
            open_at = pos
        if open_at is not None:
            r = _response_label_at(ln, label_end or 0)
            for at in split:  # a "Changes to text:" label whose words run on to the next line
                if pos + (label_end or 0) <= at < pos + len(ln) and (r is None or at - pos < r):
                    r = at - pos
            if r is not None:
                spans.append((open_at, pos + r))
                open_at = None
        prev = ln
        pos += len(ln) + 1
    if open_at is not None:
        spans.append((open_at, len(prose)))
    return spans


def _outside_quotations(prose: str, a: int, b: int, quote_claim: bool) -> str:
    """prose[a:b] with the inside of each double-quoted quotation blanked out. Quoted words are
    the manuscript's, whoever quotes them, so a "We" inside one says nothing about who is
    speaking. Single marks are left alone: they are apostrophes too ("**Reviewer 1**'s point, we
    revised the authors' wording"). For a quotation claim `b` is the opening mark of the claimed
    text, so a mark that seems to close only there or later was not an opening mark; a citation
    claim may sit inside a quotation that closes after `b`."""
    out, i = [], a
    while i < b:
        if prose[i] in "\"\u201c" and (i == 0 or not prose[i - 1].isalnum()):
            j = _closing_mark(prose, i)
            if j is not None and (j < b or not quote_claim):
                end = min(j + 1, b)
                out.append(" " * (end - i))
                i = end
                continue
        out.append(prose[i])
        i += 1
    return "".join(out)


def may_be_reviewer_text(prose: str, spans: list, at: int, last: int) -> bool:
    """True when prose[at:last] lies inside one reviewer span and no wording in the authors' voice
    comes, outside double-quoted quotations, between the start of that span and `last`. For a quotation `at`
    and `last` are both its opening mark; for a citation claim they run from the claim verb to
    the end of the last citation it names."""
    for a, b in spans:
        if a <= at < b:
            return last <= b and not _AUTHOR_VOICE.search(_outside_quotations(prose, a, last, at == last))
    return False


def extract_claims(response: str):
    """Yield (kind, anchor, context) for anchored addition claims in Response prose."""
    return [c[:3] for c in _claims(strip_response_blockquotes(response))]


def _claims(prose: str):
    """(kind, anchor, context, at, last) for each anchored addition claim in `prose`, the letter
    with its blockquote lines removed. `at` and `last` say where the anchor sits (see
    may_be_reviewer_text); they do not affect which claims are found."""
    claims = []
    seen_quotes: set[int] = set()
    for m in CLAIM_VERB.finditer(prose):
        start = m.start()
        window = prose[start : start + WINDOW]
        ctx = re.sub(r"\s+", " ", prose[max(0, start - 20) : start + 120]).strip()
        # quoted additions, each read to its own closing mark
        for at, raw in quotes_opening_near(prose, start):
            text = raw.strip()
            if at in seen_quotes or len(text) < MIN_QUOTE_CHARS or len(text.split()) < 4:
                continue
            seen_quotes.add(at)
            claims.append(("quote", text, ctx, at, at))
        # citation additions
        cits = []
        last = m.end()
        for cm in CIT_NUMERIC.finditer(window):
            last = max(last, start + cm.end())
            for n in re.split(r"[,–-]", cm.group(1)):
                if n.strip():
                    cits.append(("num", n.strip()))
        for cm in CIT_BIBKEY.finditer(window):
            last = max(last, start + cm.end())
            cits.append(("key", cm.group(1)))
        for cm in CIT_AUTHOR.finditer(window):
            last = max(last, start + cm.end())
            cits.append(("author", cm.group(1)))
        # only treat a verb as a citation claim if the verb itself is citation-ish
        if cits and re.search(r"cit|reference", m.group(0), re.IGNORECASE):
            claims.append(("citation", cits, ctx, start, last))
    return claims


def grade_quote(body: str, quote: str) -> dict:
    """Grade the quote's presence in the body via the extraction-tolerant matcher.

    A contiguous search alone is not safe here: the manuscript may arrive as a .docx whose
    extraction wedges a footnote marker, a line number, or a bled column of reference text
    into the middle of the very sentence being checked. Those quotes are present and correct,
    and a substring test calls them absent — the failure that once nearly had two accurate
    verbatim quotes deleted. See _quote_match.py."""
    return match_quality(quote, body)


def body_has_citation(body: str, norm_body: str, cits) -> bool:
    """True if ANY cited token appears in the body (conservative: any-match passes)."""
    nums = rest = None
    for kind, tok in cits:
        if kind == "num":
            if nums is None:
                nums, rest = body_numeric_citations(body)
            if int(tok) in nums:
                return True
            if re.search(r"\[\s*\d*[,\s–-]*" + re.escape(tok) + r"\b", rest):
                return True
            if ("[" + tok + "]") in rest:
                return True
        if kind == "key" and ("@" + tok) in body:
            return True
        if kind == "author" and normalize(tok) in norm_body:
            return True
    return False


def body_numeric_citations(body: str):
    """(numbers cited in pure numeric bracket lists, ranges expanded; body with those removed).

    Whole elements only: [15] does not cite 5, and [14-17] cites 16."""
    out: set = set()

    def take(m):
        content = RANGE_DASH.sub("-", m.group(1))
        if not NUMERIC_LIST.fullmatch(content):
            return m.group(0)
        for part in re.split(r"[,;]", content):
            ends = [int(x) for x in part.split("-") if x.strip()]
            if len(ends) == 2 and ends[0] <= ends[1]:
                out.update(range(ends[0], ends[1] + 1))
            else:
                out.update(ends)
        return " "

    rest = BODY_BRACKET.sub(take, body)
    return out, rest


# --------------------------------------------------------------------------- declared values
# revision_values.json: {"entries": [{"id", "anchor", "values": [...], "location"?}], "notes"?}
# A declared value is a JSON number, or a string: a number, an inequality ("<0.001", "≤ .05"),
# a range ("0.88-0.95", "0.88 to 0.95") or a percentage ("12.5%"). Anything else exits 2.
VALUE_TOP_KEYS = {"entries", "notes"}
VALUE_ENTRY_KEYS = {"id", "anchor", "values", "location"}
_NUM = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
_CMP = {"<": "<", ">": ">", "≤": "<=", "≥": ">=", "<=": "<=", ">=": ">=", "=<": "<=", "=>": ">="}
DECL_SINGLE = re.compile(rf"^\s*(<=|>=|=<|=>|<|>|≤|≥)?\s*({_NUM})\s*%?\s*$")
DECL_RANGE = re.compile(rf"^\s*({_NUM})\s*%?\s*(?:-|–|—|to)\s*({_NUM})\s*%?\s*$")
# Body constructs whose digits cannot be read reliably: superscript digits and x10^n notation.
UNREADABLE = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]|[×x]\s*10\s*[\^⁻⁰-⁹]|\d[eE][-+]?\d")


class ValuesError(ValueError):
    pass


def _reject_constant(name: str):
    raise ValuesError(f"{name} is not a valid JSON number")


def _dec(text: str) -> Decimal:
    t = text.strip()
    neg = t.startswith("-")
    t = t.lstrip("-")
    if t.startswith("."):
        t = "0" + t
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise ValuesError(f"not a number: {text!r}")
    return -d if neg else d


def _declared(value, where: str) -> list:
    """[("eq"|"<"|"<="|">"|">=", Decimal), ...] that the body must contain."""
    if isinstance(value, bool):
        raise ValuesError(f"{where}: expected a number or a value string, got {value!r}")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValuesError(f"{where}: not a finite number")
        return [("eq", _dec(repr(value) if isinstance(value, float) else str(value)))]
    if not isinstance(value, str) or not value.strip():
        raise ValuesError(f"{where}: expected a number or a value string, got {value!r}")
    value = value.replace("\u2212", "-")
    m = DECL_RANGE.match(value)
    if m:
        return [("eq", _dec(m.group(1))), ("eq", _dec(m.group(2)))]
    m = DECL_SINGLE.match(value.replace("−", "-"))
    if m:
        op = _CMP[m.group(1)] if m.group(1) else "eq"
        return [(op, _dec(m.group(2)))]
    raise ValuesError(f"{where}: {value!r} is not a number, an inequality (\"<0.001\"), a range "
                      "(\"0.88-0.95\") or a percentage (\"12.5%\"); write thousands without separators")


def load_values(path: Path) -> list:
    try:
        m = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)
    except (OSError, ValueError, RecursionError) as e:   # ValueError covers JSONDecodeError
        raise ValuesError(f"cannot read values file: {e}")
    if not isinstance(m, dict):
        raise ValuesError("values file must be a JSON object with an \"entries\" list")
    extra = set(m) - VALUE_TOP_KEYS
    if extra:
        raise ValuesError(f"unknown top-level key(s) {sorted(extra)}; allowed {sorted(VALUE_TOP_KEYS)}")
    entries = m.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValuesError("entries: expected a non-empty list")
    out = []
    for i, e in enumerate(entries):
        w = f"entries[{i}]"
        if not isinstance(e, dict):
            raise ValuesError(f"{w}: expected an object")
        extra = set(e) - VALUE_ENTRY_KEYS
        if extra:
            raise ValuesError(f"{w}: unknown key(s) {sorted(extra)}; allowed {sorted(VALUE_ENTRY_KEYS)}")
        eid = e.get("id")
        if not isinstance(eid, str) or not eid.strip():
            raise ValuesError(f"{w}.id: expected a non-empty string")
        anchor = e.get("anchor")
        if not isinstance(anchor, str) or len(_TOK.findall(_qm_normalize(anchor))) < 4:
            raise ValuesError(f"{w}.anchor: expected words of the body sentence that holds the values "
                              "(at least 4 Latin-letter or digit words)")
        loc = e.get("location")
        if loc is not None and not isinstance(loc, str):
            raise ValuesError(f"{w}.location: expected a string")
        vals = e.get("values")
        if not isinstance(vals, list) or not vals:
            raise ValuesError(f"{w}.values: expected a non-empty list")
        parsed = [(v, _declared(v, f"{w}.values[{j}]")) for j, v in enumerate(vals)]
        out.append({"id": eid.strip(), "anchor": anchor, "values": parsed, "location": loc})
    return out


def _fold_numbers(text: str, thousands: bool, spaces: bool) -> str:
    """Rewrite the body's number formats into plain '1234.56' tokens. Several foldings are
    read and a value counts as present under any of them, because a separator is ambiguous
    ("1,234" is a thousand or a decimal comma; "2019 100" is two numbers)."""
    t = text
    if spaces:   # thousands grouped by a space of any width: 12 345 / 12 345
        t = re.sub(r"(?<=\d)[\u00a0\u2009\u202f\u2007 ](?=\d{3}(?!\d))", "", t)
    else:        # only the typographic thin spaces, never a plain space
        t = re.sub(r"(?<=\d)[\u00a0\u2009\u202f\u2007](?=\d{3}(?!\d))", "", t)
    t = re.sub(r"(?<=\d)·(?=\d)", ".", t)                                 # 0·92
    if thousands:
        t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)                    # 1,234
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)                                 # 0,92 / 1,5
    t = re.sub(r"(?<![\d.])\.(?=\d)", "0.", t)                           # P=.03
    t = t.replace("≤", "<=").replace("≥", ">=").replace("&lt;", "<").replace("&gt;", ">")
    return t


_BODY_NUM = re.compile(r"(<=|>=|<|>|=)?\s*(\d+(?:\.\d+)?)")
_SIGN = "-\u2212\u2013"   # hyphen, true minus, and the en dash Word autocorrect uses as a minus


def _paragraph_values(para: str) -> list:
    """(comparator, value) pairs. A dash directly before a number is read as its sign unless a
    digit directly precedes the dash, so "0.88-0.95" gives 0.95 while "-4.1--0.5", "–2.3" and
    "**−2.3**" give negatives. A positive declared value is compared by magnitude, so a range
    dash read as a sign ("0.88 – 0.95") never hides a value."""
    out = []
    for th, sp in ((False, False), (True, False), (True, True)):
        t = _fold_numbers(para, th, sp)
        for m in _BODY_NUM.finditer(t):
            try:
                v = Decimal(m.group(2))
            except InvalidOperation:
                continue
            k = m.start(2)
            if (k and t[k - 1] in _SIGN and not m.group(1)
                    and not (k >= 2 and (t[k - 2].isdigit() or t[k - 2] == "."))):
                v = -v
            out.append((m.group(1) or "", v))
    return out


def _value_present(need: tuple, found: list) -> bool:
    op, val = need
    for fop, fval in found:
        if fval != val and not (val >= 0 and abs(fval) == val):
            continue
        if op == "eq" or fop == op:
            return True
    return False


_TOK = re.compile(r"[0-9a-z]+(?:'[a-z]+)?", re.IGNORECASE)


def read_blocks(path: Path) -> list:
    """Text blocks in which a declared value must sit with its anchor.

    .docx: each paragraph (soft line breaks included) and each table row (cells joined with
    ' | ', nested tables as their own rows). .md/.txt: blank-line-separated blocks, with each
    '|' table row a block of its own."""
    if path.suffix.lower() == ".docx":
        from docx import Document  # type: ignore  (read_text already required it)
        from docx.oxml.ns import qn  # type: ignore
        doc = Document(str(path))
        T, BR, CR, TAB = qn("w:t"), qn("w:br"), qn("w:cr"), qn("w:tab")
        NBH, PTAB, MOVE_FROM = qn("w:noBreakHyphen"), qn("w:ptab"), qn("w:moveFrom")

        def ptext(p) -> str:
            """Paragraph text with tracked changes accepted: inserted runs (w:ins, w:moveTo) are
            read, deleted and moved-away text (w:delText, w:moveFrom) is not. python-docx's
            .text drops the insertions, which would hide exactly the new value a revision put
            in. A non-breaking hyphen reads as '-' and a tab as a tab, as .text renders them."""
            out = []
            for el in p._p.iter(T, BR, CR, TAB, NBH, PTAB):
                if any(a.tag == MOVE_FROM for a in el.iterancestors()):
                    continue
                if el.tag == T:
                    out.append(el.text or "")
                elif el.tag in (TAB, PTAB):
                    out.append("\t")
                elif el.tag == NBH:
                    out.append("-")
                else:
                    out.append("\n")
            return "".join(out)

        blocks = [ptext(p) for p in doc.paragraphs]

        def walk_table(tbl):
            for row in tbl.rows:
                cells = []
                for cell in row.cells:
                    cells.append("\n".join(ptext(p) for p in cell.paragraphs))
                    for t in cell.tables:
                        walk_table(t)
                blocks.append(" | ".join(cells))

        for t in doc.tables:
            walk_table(t)
        return [b for b in blocks if b.strip()]
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = []
    for chunk in re.split(r"\n[ \t]*\n", text):
        prose = []
        for ln in chunk.splitlines():
            if ln.lstrip().startswith("|"):
                blocks.append(ln)
            else:
                prose.append(ln)
        if any(x.strip() for x in prose):
            blocks.append("\n".join(prose))
    return blocks


def _has_anchor(toks: list, want: list) -> bool:
    n = len(want)
    return any(toks[k:k + n] == want for k in range(len(toks) - n + 1))


def check_values(blocks: list, entries: list) -> list:
    findings = []
    block_toks = [_TOK.findall(_qm_normalize(b)) for b in blocks]
    for e in entries:
        want = _TOK.findall(_qm_normalize(e["anchor"]))
        windows = [b for b, t in zip(blocks, block_toks) if _has_anchor(t, want)]
        exact = bool(windows)
        if not exact:   # fall back to the extraction-tolerant matcher, minor only
            windows = [b for b in blocks if match_quality(e["anchor"], b)["grade"] != "ABSENT"]
        if not windows:
            findings.append({
                "verdict": "RESPONSE_VALUE_NOT_ASSESSED", "severity": "minor", "id": e["id"],
                "claimed_text": e["anchor"], "context": e["location"] or e["id"],
                "message": "The declared anchor sentence is not in the revised manuscript, so its "
                           "values were not checked; fix the anchor or confirm the edit by eye.",
            })
            continue
        found = [v for w in windows for v in _paragraph_values(w)]
        unreadable = any(UNREADABLE.search(w) for w in windows)
        for raw, needs in e["values"]:
            if all(_value_present(n, found) for n in needs):
                continue
            if unreadable or not exact:
                why = ("the text there has numbers this gate cannot read (superscripts, x10^n or "
                       "e-notation)" if unreadable else
                       "the anchor matched only approximately (extraction damage or a reworded "
                       "sentence)")
                findings.append({
                    "verdict": "RESPONSE_VALUE_NOT_ASSESSED", "severity": "minor", "id": e["id"],
                    "claimed_text": e["anchor"], "declared_value": raw,
                    "context": e["location"] or e["id"],
                    "message": f"Declared value {raw!r} was not found, but {why}; confirm by eye.",
                })
            else:
                shown = sorted({(op + str(v)) for op, v in found})[:12]
                findings.append({
                    "verdict": "RESPONSE_VALUE_MISMATCH", "severity": "major", "id": e["id"],
                    "claimed_text": e["anchor"], "declared_value": raw,
                    "context": e["location"] or e["id"], "body_values": shown,
                    "message": f"Declared value {raw!r} is not in the paragraph or table row that "
                               f"holds its anchor (numbers there: {', '.join(shown) or 'none'}).",
                })
    return findings

def build_report(response_path: Path, manuscript_path: Path, values: list | None = None,
                 extra_sources: list[Path] | None = None) -> dict:
    para_starts = set() if response_path.suffix.lower() == ".docx" else None
    response = read_text(response_path, para_starts)
    body = read_text(manuscript_path)
    norm_body = normalize(body)
    for p in (extra_sources or []):
        # The letter quotes itself word for word, and the manuscript is already searched.
        if p.samefile(response_path) or p.samefile(manuscript_path):
            raise ValueError(f"extra source {p} is the response letter or the manuscript itself; "
                             "an extra source must be a different file the revision changed")
    extras = [(p, read_text(p)) for p in (extra_sources or [])]
    findings = []
    prose, breaks, paras = _prose_and_breaks(response, para_starts)
    spans = reviewer_spans(prose, paras, breaks)
    for kind, anchor, ctx, at, last in _claims(prose):
        n_before = len(findings)
        if kind == "quote":
            g = grade_quote(body, anchor)
            if g["grade"] == "INTERLEAVED":
                findings.append(
                    {
                        "verdict": "RESPONSE_QUOTE_UNRESOLVED",
                        "severity": "minor",
                        "claimed_text": anchor,
                        "context": ctx,
                        "match": g,
                        "message": (
                            f"Every word of the quoted text appears in order, but with {g['inserted']} "
                            "foreign token(s) wedged in — consistent with a dirty extraction (a bled "
                            "reference column, line numbers, a footnote marker), not a missing edit. "
                            "Confirm by eye; do not treat as absent."
                        ),
                    }
                )
            elif g["grade"] == "PARTIAL":
                findings.append(
                    {
                        "verdict": "RESPONSE_QUOTE_UNRESOLVED",
                        "severity": "minor",
                        "claimed_text": anchor,
                        "context": ctx,
                        "match": g,
                        "message": (
                            f"{g['matched']} of {g['total']} words of the quoted text appear in order "
                            "— enough to be the same sentence damaged in extraction (a hyphen split "
                            "across a line, a dropped glyph) rather than an edit that was never made. "
                            "Confirm by eye."
                        ),
                    }
                )
            elif g["grade"] == "ABSENT":
                # Only a word-for-word match in a named extra source changes the verdict, and it
                # stays a finding: the reader must confirm that file is where the edit belongs.
                src = next((sp for sp, st in extras if grade_quote(st, anchor)["grade"] == "EXACT"), None)
                if src is not None:
                    findings.append(
                        {
                            "verdict": "RESPONSE_QUOTE_IN_EXTRA_SOURCE",
                            "severity": "minor",
                            "claimed_text": anchor,
                            "context": ctx,
                            "source": str(src),
                            "message": (f"Absent from the manuscript; present word for word in {src}. "
                                        "Confirm that is where the letter says this text was added."),
                        }
                    )
                else:
                    findings.append(
                        {
                            "verdict": "RESPONSE_QUOTE_UNVERIFIED",
                            "severity": "major",
                            "claimed_text": anchor,
                            "context": ctx,
                            "match": g,
                            "message": "Response quotes added text that is absent from the revised manuscript body.",
                        }
                    )
        elif kind == "citation":
            if not body_has_citation(body, norm_body, anchor):
                # In the manuscript any one cited token is enough, as before. An extra source
                # lowers a verdict, so there every token the letter names must be present: a
                # supplement that has "[22]" under another author does not carry the claim.
                src = next((sp for sp, st in extras
                            if all(body_has_citation(st, normalize(st), [tok]) for tok in anchor)), None)
                if src is not None:
                    findings.append(
                        {
                            "verdict": "RESPONSE_CITATION_IN_EXTRA_SOURCE",
                            "severity": "minor",
                            "claimed_citation": [t for _, t in anchor],
                            "context": ctx,
                            "source": str(src),
                            "message": (f"No cited token in the manuscript; found in {src}. "
                                        "Confirm that is where the letter says the citation was added."),
                        }
                    )
                else:
                    findings.append(
                        {
                            "verdict": "RESPONSE_CITATION_UNVERIFIED",
                            "severity": "major",
                            "claimed_citation": [t for _, t in anchor],
                            "context": ctx,
                            "message": "Response claims a citation was added but none of the cited tokens appear in the revised manuscript body.",
                        }
                    )
        # A note only: the finding above is unchanged and still counted.
        if len(findings) > n_before and may_be_reviewer_text(prose, spans, at, last):
            for f in findings[n_before:]:
                f["possible_reviewer_text"] = True
                f["note"] = REVIEWER_NOTE
    if values:
        findings.extend(check_values(read_blocks(manuscript_path), values))
    n_major = sum(1 for f in findings if f["severity"] == "major")
    n_extra = sum(1 for f in findings if f["verdict"].endswith("_IN_EXTRA_SOURCE"))
    return {
        "response": str(response_path),
        "manuscript": str(manuscript_path),
        "extra_sources": [str(sp) for sp, _ in extras],
        "findings": findings,
        "summary": {"major": n_major, "unresolved": len(findings) - n_major - n_extra,
                    "in_extra_source": n_extra},
        # An UNRESOLVED quote is a "look at this", not a defect: the words are demonstrably
        # there and only the extraction is suspect. Safety therefore turns on MAJOR findings,
        # which is what --strict has always documented.
        "submission_safe": n_major == 0,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--response", required=True, type=Path, help="response-to-reviewers letter (.md/.txt/.docx)")
    ap.add_argument("--manuscript", required=True, type=Path, help="revised manuscript (.md/.txt/.docx)")
    ap.add_argument("--values", type=Path,
                    help="revision_values.json: declared values to check in the body (see references)")
    ap.add_argument("--extra-source", type=Path, action="append", default=[], metavar="PATH",
                    help="another file the revision changed (title page, supplement, figure text); "
                         "text absent from the manuscript and present here word for word is "
                         "reported as minor with this file named. Repeatable.")
    ap.add_argument("--out", type=Path, help="write JSON report here")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any major verdict fires")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    for p in (args.response, args.manuscript, *args.extra_source):
        if not p.is_file():
            print(f"error: file not found: {p}", file=sys.stderr)
            return 2
    for p in args.extra_source:
        # The letter quotes itself word for word, and the manuscript is already searched.
        for other, name in ((args.response, "--response"), (args.manuscript, "--manuscript")):
            if p.samefile(other):
                print(f"error: --extra-source {p} is the same file as {name}; an extra source "
                      "must be a different file the revision changed", file=sys.stderr)
                return 2
    if args.out is not None and args.out.exists():
        for inp in (args.response, args.manuscript, *args.extra_source):
            if args.out.samefile(inp):
                print(f"error: --out {args.out} is an input file; the report would overwrite it",
                      file=sys.stderr)
                return 2

    values = None
    if args.values is not None:
        if not args.values.is_file():
            print(f"error: file not found: {args.values}", file=sys.stderr)
            return 2
        try:
            values = load_values(args.values)
        except (ValuesError, ValueError, OverflowError, RecursionError) as e:
            print(f"error: {args.values}: {e}", file=sys.stderr)
            return 2
    report = build_report(args.response, args.manuscript, values, args.extra_source)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"detector": "check_response_claims", **report}, indent=2, ensure_ascii=False), encoding="utf-8")

    if not args.quiet:
        s = report["summary"]
        if not report["findings"]:
            print("OK: every anchored response claim is verified against the revised manuscript.")
        else:
            extra = f", {s['in_extra_source']} in an extra source" if s["in_extra_source"] else ""
            print(f"RESPONSE_CLAIM findings — {s['major']} major, {s['unresolved']} unresolved{extra}:")
            for f in report["findings"]:
                anchor = f.get("claimed_text") or ", ".join(f.get("claimed_citation", []))
                print(f"  [{f['verdict']}] ({f['severity']}) {anchor!r}")
                if "declared_value" in f and f["severity"] != "minor":
                    print(f"      {f['message']}")
                print(f"      near: {f['context']}")
                if f["severity"] == "minor":
                    print(f"      {f['message']}")
                if f.get("possible_reviewer_text"):
                    print(f"      note: {f['note']}")
            if s["major"] == 0 and s["unresolved"]:
                print("\nNo major drift: the unresolved item(s) are extraction-quality doubts, "
                      "not claims of an edit that was never made.")
            if s["in_extra_source"]:
                print("\nText found only in an extra source is not counted as drift; check that "
                      "each file named above is where the letter says the edit was made.")
            n_noted = sum(1 for f in report["findings"] if f.get("possible_reviewer_text"))
            if n_noted:
                print(f"\n{n_noted} finding(s) above carry a note that the text may be the "
                      "reviewer's. A note removes nothing and every finding is still counted: "
                      "check who is speaking.")

    if args.strict and not report["submission_safe"]:
        if any(f["verdict"] == "RESPONSE_VALUE_MISMATCH" for f in report["findings"]):
            print("\nRESPONSE_VALUE_MISMATCH: a declared revision value is not in the revised manuscript.", file=sys.stderr)
        if any(f["severity"] == "major" and f["verdict"] != "RESPONSE_VALUE_MISMATCH" for f in report["findings"]):
            print("\nRESPONSE_CLAIM_UNVERIFIED: a response-letter claim is not reflected in the revised manuscript.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
