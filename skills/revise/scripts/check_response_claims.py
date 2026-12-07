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
verifiable and are intentionally NOT flagged. Reviewer text is excluded only
where it is marked, so the reviewer's own quoted text is not mistaken for an
author addition. Everything else is checked, and an exclusion whose guards do
not all hold excludes nothing:

  1. Blockquote lines ('>') are dropped before the scan.
  2. A reviewer or comment label ("Comment 2:", "**Reviewer 1, Comment 3.**")
     that opens a paragraph, list item, heading, bold line or table cell, and
     whose first content (on that line or the next) is a quotation: the opening
     mark of that quotation is excluded. A label at a line start opens a
     paragraph only when the line above is blank, is the first line, is a
     heading, list or table line, or ends a sentence (. ? ! with any closing
     quotation marks or brackets after it); blockquote lines are already
     dropped, so the line before them is the line above. The quotation does not
     run into a line that starts with another label.
  3. In a table whose header names the reviewer's column ("Comment", "Reviewer
     comment" or "Reviewer's comment", singular or plural: the layouts this
     skill teaches), the opening marks of the quotations in that column's cells,
     when the row has another non-empty cell and the cell holds no we/our/us.
     The row holds no escaped pipe (a backslash before '|') and as many cells
     as the header row; in a row with an escaped pipe rule 2 is off as well.

  Guards for rules 2 and 3. The text the exclusion skips (rule 2: from the
  label to the closing mark of the quotation; rule 3: the whole cell) holds no
  claim verb and no response label ("Response:", "**Reply 2.**"). Each
  quotation closes inside its own paragraph (a .docx letter: inside its own Word
  paragraph or cell) and inside its cell. A quotation that opens with a curly
  mark closes only at its curly partner, and if another double mark (for a
  single quotation, a double mark or a curly single opening mark) comes before
  the closing mark, the quotation is unclosed. Only opening marks are excluded:
  the scan that reaches one jumps to its closing mark, and a closing mark it
  reaches some other way is checked as before.

Known limit: reviewer prose that is neither in a blockquote nor in quotation
marks is checked like the authors' text, so put reviewer comments in
blockquotes.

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


def read_text(path: Path) -> str:
    """Return plain text from .md/.txt or .docx (recursive paragraphs + tables)."""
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


# A reviewer or comment label at the start of a line or table cell: "Reviewer 1, Comment 2.",
# "**Comment 3.**", "Reviewer #2:", "## Reviewer 2", "- Comment 2:". The identifier is digits
# ("2", "#2", "1a", "2.3", "R1-2"); the label ends in ':', '.', ')', closing emphasis or the end
# of the line, so "Reviewer 2, we have added ..." is prose. Both apostrophes are accepted.
_APOS = "['’]"
_LABEL_ID = r"(?:#[ \t]*\d+[a-z]?|\d+[a-z]?(?:[.\-]\d+[a-z]?)*|r\d+(?:[.\-]\d+[a-z]?)*)"
_LABEL_LEAD = (r"^[ \t]*(?P<mark>#{1,6}[ \t]+|[-+*][ \t]+|\d+[.)][ \t]+)?"
               r"(?P<emph>\*\*|__|\*|_)?[ \t]*")
_LABEL_END = r"(?:[ \t]*[:.)*_]{1,4}(?=[ \t]|$)|[ \t]*$)"
REVIEWER_LABEL = re.compile(
    _LABEL_LEAD + r"(?:reviewer(?:" + _APOS + r"s)?(?:[ \t]*" + _LABEL_ID + r")?"
    r"(?:[ \t]*,[ \t]*comment[ \t]*" + _LABEL_ID + r"|[ \t]+comment(?:[ \t]*" + _LABEL_ID
    + r")?)?|comment(?:[ \t]*" + _LABEL_ID + r")?)" + _LABEL_END, re.IGNORECASE)
RESPONSE_LABEL = re.compile(
    _LABEL_LEAD + r"(?:(?:authors?(?:" + _APOS + r"s?)?|our)[ \t]+)?(?:response|reply|answer)s?"
    r"(?:[ \t]*" + _LABEL_ID + r")?(?:" + _LABEL_END
    + r"|[ \t]+to[ \t]+(?:the[ \t]+)?(?:reviewer|editor|comment))", re.IGNORECASE)
_WE_OUR_US = re.compile(r"\b(?:we|our|us)\b", re.IGNORECASE)
# A response label anywhere in a line ("Response:", "**Reply 2.**", "our response to the
# reviewer"). Any 'response' word before ':', '.' or ')' counts, so it errs towards checking.
_RESPONSE_ANY = re.compile(
    r"(?:\*\*|__)[ \t]*(?:response|reply|answer)s?\b|\b(?:response|reply|answer)s?(?:[ \t]*"
    + _LABEL_ID + r")?[ \t]*(?:\*\*|__|\*|_)?[ \t]*[:.)]|\b(?:response|reply|answer)s?[ \t]+to"
    r"[ \t]+(?:the[ \t]+)?(?:reviewer|editor|comment)", re.IGNORECASE)
# Rule 3 header names: the reviewer column of the layouts this skill teaches ("Comment",
# "Reviewer comment", "Reviewer's comment"), singular or plural.
_COMMENT_HEADER = re.compile(r"\s*(?:reviewer(?:" + _APOS + r"s)?\s+)?comments?\s*", re.IGNORECASE)
_TABLE_SEP = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*$")
_DOUBLE = "\"“”"
_SENTENCE_END = re.compile(r"[.?!][\"”’')\]]*[ \t]*$")
_BLOCK_LINE = re.compile(r"^[ \t]*(?:#{1,6}[ \t]|[-+*][ \t]|\d+[.)][ \t]|\|)")


def _strict_close(prose: str, i: int, end: int, word: bool) -> int | None:
    """Index of the mark that closes the quotation opened at prose[i] before `end` and inside
    its paragraph (any line break in a Word letter), or None. A curly mark closes only at its
    curly partner, and no other double mark (no other single opening mark, for a single
    quotation) may come first."""
    j = _closing_mark(prose, i)
    brk = prose.find("\n", i) if word else -1
    if j is None or j >= end or 0 <= brk < j:
        return None
    seg, o = prose[i + 1 : j], prose[i]
    if o in _DOUBLE:
        if any(c in _DOUBLE for c in seg) or (o == "“" and prose[j] != "”"):
            return None
    elif any(c in _DOUBLE + "‘" for c in seg) or (o == "‘" and prose[j] != "’"):
        return None
    return j


def _skipped_text_ok(text: str) -> bool:
    """Guard for both rules: the text an exclusion skips holds no claim verb, no response label."""
    return not (CLAIM_VERB.search(text) or _RESPONSE_ANY.search(text))


def _quote_after_label(prose: str, lab: int, at: int, end: int, word: bool) -> list[int]:
    """Rule 2: [opening offset] of the reviewer's quotation that is the first thing after a
    label spanning prose[lab:at], or [] when a guard fails. `end` bounds the search (a table
    cell's end). Only the opening mark is returned: the scan that reaches it jumps to its
    closing mark, and its other marks are reached only when the scan pairs them differently."""
    i, newlines = at, 0
    while i < end and (prose[i] in " \t*_" or (prose[i] == "\n" and newlines == 0)):
        newlines += prose[i] == "\n"
        i += 1
    if i >= end or prose[i] not in QUOTE_CLOSERS or (i and prose[i - 1].isalnum()):
        return []
    j = _strict_close(prose, i, end, word)
    if j is None or not _skipped_text_ok(prose[lab : j + 1]):
        return []
    if any(REVIEWER_LABEL.match(ln) for ln in prose[i:j].split("\n")[1:]):
        return []                                # it runs into the next label
    return [i]


def _comment_cell(prose: str, a: int, b: int, word: bool) -> list[int]:
    """Rule 3: the opening offsets of the quotations in a comment-column cell prose[a:b], or []
    when the cell holds we/our/us, a claim verb or a response label, or a quotation in it is
    unclosed."""
    if _WE_OUR_US.search(prose[a:b]) or not _skipped_text_ok(prose[a:b]):
        return []
    found, i = [], a
    while i < b:
        if prose[i] in QUOTE_CLOSERS and (i == 0 or not prose[i - 1].isalnum()):
            j = _strict_close(prose, i, b, word)
            if j is None:
                return []
            found.append(i)
            i = j
        i += 1
    return found


def reviewer_quotations(prose: str, word: bool = False) -> set[int]:
    """Offsets of quotation marks that belong to the reviewer, never the object of a claim:
    rules 2 and 3 of the module docstring, each applied only when all of its guards hold.
    `word` is True for a .docx letter, whose lines are Word paragraphs and table cells."""
    out: set[int] = set()
    lines = prose.split("\n")
    starts, pos = [], 0
    for ln in lines:
        starts.append(pos)
        pos += len(ln) + 1
    col, ncells, k = None, 0, 0
    while k < len(lines):
        ln, off = lines[k], starts[k]
        if ln.lstrip().startswith("|"):
            head = k == 0 or not lines[k - 1].lstrip().startswith("|")
            if head:
                col, ncells = None, len(ln.split("|"))
                if k + 1 < len(lines) and _TABLE_SEP.match(lines[k + 1]) and "\\|" not in ln:
                    col = next((n for n, c in enumerate(ln.split("|"))
                                if _COMMENT_HEADER.fullmatch(c)), None)
            if not _TABLE_SEP.match(ln) and not (head and col is not None) and "\\|" not in ln:
                cells, a = ln.split("|"), off
                spans = []
                for c in cells:
                    spans.append((a, a + len(c), c))
                    a += len(c) + 1
                for n, (a, b, c) in enumerate(spans):
                    others = any(o.strip() for m, (_x, _y, o) in enumerate(spans) if m != n)
                    if n == col and others and len(cells) == ncells:
                        got = _comment_cell(prose, a, b, word)
                        if got:
                            out.update(got)
                            continue
                    lead = len(c) - len(c.lstrip())
                    lab = REVIEWER_LABEL.match(c.strip())
                    if lab:
                        out.update(_quote_after_label(prose, a + lead, a + lead + lab.end(), b,
                                                      word))
            k += 1
            continue
        lab = REVIEWER_LABEL.match(ln)
        prev = lines[k - 1] if k else ""
        if lab and (k == 0 or not prev.strip() or (
                (lab.group("mark") or lab.group("emph") in ("**", "__"))
                and (_BLOCK_LINE.match(prev) or _SENTENCE_END.search(prev)))):
            out.update(_quote_after_label(prose, off, off + lab.end(), len(prose), word))
        k += 1
    return out


def extract_claims(response: str, word: bool = False):
    """Yield (kind, anchor, context) for anchored addition claims in Response prose."""
    prose = strip_response_blockquotes(response)
    claims = []
    seen_quotes: set[int] = reviewer_quotations(prose, word)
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
            claims.append(("quote", text, ctx))
        # citation additions
        cits = []
        for cm in CIT_NUMERIC.finditer(window):
            for n in re.split(r"[,–-]", cm.group(1)):
                if n.strip():
                    cits.append(("num", n.strip()))
        for cm in CIT_BIBKEY.finditer(window):
            cits.append(("key", cm.group(1)))
        for cm in CIT_AUTHOR.finditer(window):
            cits.append(("author", cm.group(1)))
        # only treat a verb as a citation claim if the verb itself is citation-ish
        if cits and re.search(r"cit|reference", m.group(0), re.IGNORECASE):
            claims.append(("citation", cits, ctx))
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
    response = read_text(response_path)
    body = read_text(manuscript_path)
    norm_body = normalize(body)
    for p in (extra_sources or []):
        # The letter quotes itself word for word, and the manuscript is already searched.
        if p.samefile(response_path) or p.samefile(manuscript_path):
            raise ValueError(f"extra source {p} is the response letter or the manuscript itself; "
                             "an extra source must be a different file the revision changed")
    extras = [(p, read_text(p)) for p in (extra_sources or [])]
    findings = []
    for kind, anchor, ctx in extract_claims(response, response_path.suffix.lower() == ".docx"):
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
            if s["major"] == 0 and s["unresolved"]:
                print("\nNo major drift: the unresolved item(s) are extraction-quality doubts, "
                      "not claims of an edit that was never made.")
            if s["in_extra_source"]:
                print("\nText found only in an extra source is not counted as drift; check that "
                      "each file named above is where the letter says the edit was made.")

    if args.strict and not report["submission_safe"]:
        if any(f["verdict"] == "RESPONSE_VALUE_MISMATCH" for f in report["findings"]):
            print("\nRESPONSE_VALUE_MISMATCH: a declared revision value is not in the revised manuscript.", file=sys.stderr)
        if any(f["severity"] == "major" and f["verdict"] != "RESPONSE_VALUE_MISMATCH" for f in report["findings"]):
            print("\nRESPONSE_CLAIM_UNVERIFIED: a response-letter claim is not reflected in the revised manuscript.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
