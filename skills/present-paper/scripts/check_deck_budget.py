#!/usr/bin/env python3
"""Is this deck the right shape for the room it is going into?

Forty words on a slide is a normal academic slide and a catastrophic keynote slide. Thirty slides is
right for a fifty-minute lecture and fatal for a ten-minute oral abstract. There is no universal
threshold for "too much text" — there is only too much text *for this podium*, which is why this
takes an archetype instead of pretending one number fits every room.

It checks the things about a deck that are mechanical, and therefore checkable:

  DECK_OVER_BUDGET    slides against the clock. A 40-slide deck for a 10-minute oral is not a
                      style choice; it is a talk that will be cut off at the microphone.
  SLIDE_TOO_DENSE     words on a slide, against what this archetype's audience can absorb while
                      also listening to you. A keynote audience is not reading.
  TYPE_TOO_SMALL      the back row exists. Below the floor, the slide is decoration. Body text
                      only: credit lines under the floor are listed apart (below).
  ZERO_AREA_TEXT      text sitting in a box with no width or no height. Nothing below can measure
                      it, so the three checks above are unreliable until it is fixed — and a deck
                      in this state passes them by being unreadable rather than by being right.

Information, not a finding:

  SMALL_TYPE_CREDIT   text under the floor that is a credit, source or attribution line. It is
                      printed and written to the JSON under "information", and it does not count
                      toward TYPE_TOO_SMALL or the exit code. An image credit is meant to be
                      small; reporting it as unreadable body text taught authors to waive the
                      whole type finding.

A text block counts as credit only when every one of its lines is a credit line. A line is a
credit line when it:
  - starts with Source, Sources, Data source, Data sources, Credit, Credits, Image credit,
    Image credits, Photo credit or Photo credits, followed by a colon (write "Image credit:" or
    "Source:", not "Image:", which opens captions as often as credits);
  - starts with Adapted from, Modified from, Reproduced from or Reprinted from (each also with
    "with permission" before "from"), Redrawn from, Courtesy of or Image courtesy of;
  - starts with a copyright sign, or with the word Copyright and a year, a copyright sign or
    "(c)" (a bare "(c) 2020 ..." is not accepted: a panel caption opens the same way);
  - is the source line references/presentation_design_guidelines.md teaches: Fig. or Figure, a
    number with an optional letter, a middle dot, then text that ends in a year or holds a DOI
    or a PMID ("Fig. 2b · Author, Journal 2024");
  - is only a URL, only a DOI or only a PMID;
  - or, in a text block whose top edge sits in the lowest fifth of the slide, is a reference,
    with or without a reference number in front ("1.", "[2]"): either a journal-first short
    citation (up to four words, then year;volume:pages to the end of the line, "N Engl J Med
    2020;382:727-733"), or a line that opens as an author list and holds year;volume:pages, a
    DOI or a PMID outside parentheses and square brackets. An author list opens with a
    capitalised surname followed by a comma, by "et al", or by initials and a comma or period,
    and goes on with a capitalised word or "et al" ("Smith, Radiology", "Smith et al. Radiology",
    "Smith AB, Jones C"); a label and a letter ("Panel A.", "Table B,") is not one, and neither
    is "However, recurrence fell" or "Kim et al. showed". year;volume:pages is written without spaces, with an optional (issue) and pages of
    two digits or more or a page range ("2020;295(2):e123", "2020;1:5-9").
Anything else is body text: a line that mentions "source" mid-sentence; a caption or panel label
("Fig. 2b. Recurrence fell", "Table S1 ...", "Suppl. Fig. 3 ...", "Panel A ...", "(b) ...",
"Image: ..."), with or without a citation; a sentence that cites its source in parentheses; a
sentence followed by a reference on the same line. When the rule is unsure, the text stays a
finding.

Known limits, lines listed as information that an audience may have to read: a body line that
opens with one of the labels above ("Source: left gastric artery"); a caption written in the
taught source form that ends in a year ("Fig. 2b · Recurrence fell in 2021"); a footer sentence
that itself opens like an author list (a word, a comma and a capitalised word) and is followed on
the same line by a reference outside parentheses ("However, CT showed no change. Radiology
2021;300:123-130"). Every listed block is printed with its slide and
first words, so read the list.
Known limits, credit lines that stay findings: a reference written with spaces ("2020; 295:
123-130"), with a prefixed page range ("S5-S9"), dated before 1900, opening with a lower-case
surname ("van Ginneken B, ...") or wrapped whole in parentheses; a bare "(c) 2020 ..." notice; a
reference outside the lowest fifth of the slide. Start such a line with "Source:" to have it
listed. A source line in the template's source slot sits in the bottom chrome band, is not
measured against the floor at all, and so is not listed either.

The clock stops at the backup section. Nearly every conference deck carries one — the slides you
do not present, and open only if someone asks. Counting them against the clock told people to
delete their Q&A preparation, so the check was wrong in the one place a speaker most needs to be
prepared. A slide whose headline starts with "Backup", "Appendix", "Q&A", "Reserve" or
"Supplementary" ends the talk: everything from there on is off the clock. Slides are taken in the
order they are shown (presentation.xml), and the output says where the clock stopped, because the
keyword also matches a short finding that opens with one of those words ("Appendix perforation in
children"); --backup-from N sets the boundary explicitly when the detected one is wrong.

Closing slides are off the clock too: the run of slides headed Thank you, Questions, References or
Acknowledgements that ends the talk (immediately before the backup section, or at the end of the
deck), when that run contains a Thank you or Questions slide. A backup divider headed Q&A (the
backup words include Q&A, not Questions) is part of that run, so References just before it comes
off the clock too. The headline is the title placeholder wherever it sits and in any type size,
else the largest type in the upper half; its lines joined by spaces and its first line are both
tried. A References heading earlier in the deck is not a boundary, and a
deck that ends with References alone keeps it on the clock. For any other layout use
--backup-from N, which sets the boundary exactly and skips this walk; N = number of slides + 1
means nothing is backup or closing.

Density and type size still apply to those backup or closing slides. Anything you might put on a screen has to be
readable when it gets there; a backup slide is shown under questioning, which is the worst possible
moment to discover it is a wall of 11-point text.

Everything else about an archetype — whether the argument opens with its answer, whether the case is
a pretext, whether the limitation is the one that matters — is judgment, and is in
`references/presentation_archetypes.md` where a person can act on it.

Stdlib only. Reads the .pptx as the ZIP of XML it is.

Usage:
    check_deck_budget.py deck.pptx --archetype conference_oral --minutes 10 [--backup-from N]
                         [--json out.json] [--strict]
    check_deck_budget.py --list
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_slide_tells import is_page_number, read_deck, unmeasurable_text_shapes  # noqa: E402

DETECTOR = "check_deck_budget"


@dataclass(frozen=True)
class Budget:
    label: str
    slides_per_minute: float  # the pace the room can take
    words_median: int  # typical content slide
    words_max: int  # the worst slide you are allowed
    min_pt: int  # the back row
    note: str


# The table at the top of references/presentation_archetypes.md, made executable.
BUDGETS: Dict[str, Budget] = {
    "conference_oral": Budget(
        "Conference oral (society meeting, oral abstract)", 1.0, 40, 60, 20,
        "One finding, defensibly, in the time you were given. Roughly a slide a minute."),
    "critique": Budget(
        "Journal club / critique", 1.0, 50, 70, 20,
        "The paper is the specimen; the appraisal is yours."),
    "case_anchored": Budget(
        "Grand rounds / tumour board", 1.0, 45, 65, 20,
        "The patient carries the argument."),
    "didactic": Budget(
        "Lecture / didactic", 0.7, 40, 70, 20,
        "A slide should survive several minutes of talking. They will study from it."),
    "defence": Budget(
        "Thesis defence / job talk", 1.0, 45, 65, 20,
        "They are deciding about you. The limitations slide is your best slide."),
    "keynote": Budget(
        "Keynote / big idea", 3.0, 12, 20, 40,
        "They came to be moved, and they are not taking notes. The slide is punctuation."),
    "lay_talk": Budget(
        "Public / lay audience", 2.0, 12, 20, 32,
        "One true idea they can repeat to someone tonight."),
    "decision_brief": Budget(
        "Investors / grant panel / steering committee", 1.0, 25, 40, 30,
        "Answer first. The deck read as titles alone must be the whole argument."),
}


# The boundary the last audit() used (0-based index or None), so main() can say where the clock
# stopped instead of leaving the user to guess why a long deck passed.
LAST_BOUNDARY: List[Optional[int]] = [None]
# Whether that boundary is the start of a closing run (Thank you, Questions, References) rather
# than a backup divider or --backup-from.
LAST_CLOSING: List[bool] = [False]
# Where the backup section starts (detected divider or --backup-from), 0-based, or None. It can
# differ from LAST_BOUNDARY, which also counts the closing slides before it.
LAST_BACKUP: List[Optional[int]] = [None]


@dataclass
class Finding:
    detector: str
    verdict: str
    slide: Optional[int]
    summary: str
    evidence: List[str]


def words_on(shapes) -> int:
    n = 0
    for s in shapes:
        if s.is_chrome or is_page_number(s.text) or not s.text:
            continue
        n += len(s.text.split())
    return n


# The keyword heuristic is main's, unchanged: a short first line that STARTS with one of these
# words. It also matches a finding that opens with one ("Appendix perforation in children"), and
# that is a known limit. Narrowing it to "the whole line is a signpost" needs a list of the nouns
# real dividers use ("Supplementary figures", "Backup data", ...); a narrower list stopped clearing
# real dividers, and a longer one is another prose heuristic. The explicit --backup-from N and the
# printed boundary are the remedy instead.
_BACKUP_RE = re.compile(
    r"^\W*(back[\s-]?up|appendix|q\s*&\s*a|q\s*and\s*a|reserve|supplement(?:ary)?"
    r"|백업|부록|예비)(?![A-Za-z])", re.I)


def is_backup_signpost(line: str) -> bool:
    head = line.strip()
    return bool(head) and len(head.split()) <= 6 and bool(_BACKUP_RE.match(head))


def find_backup_boundary(slides) -> Optional[int]:
    """Index of the first backup slide, or None. Everything from there on is off the clock.

    A backup section opens with a marker slide -- a divider or a heading that says "Backup",
    "Appendix", "Q&A". We look for that *headline*, and we require it to be short: a slide whose
    body happens to discuss "the appendix of the guideline" is not a boundary, and a nine-word
    sentence containing the word "reserve" is a sentence, not a signpost. A short finding that
    opens with one of the words ("Appendix perforation in children") still matches -- a known
    limit; the CLI prints the slide the clock stopped at, and --backup-from N overrides it.

    Headline means the shape's FIRST LINE, not its whole text. A section divider normally carries
    its title and its subtitle in one text frame, so the shape reads

        "Backup\\nQ&A -- the four questions this design invites"

    and a guard that measured the whole text threw the boundary away for being ten words long.
    That is not hypothetical: it is how this check failed the first real deck it met.

    When a deck's divider says something else, pass --backup-from N instead of renaming it.
    """
    for i, shapes in enumerate(slides):
        for s in shapes:
            head = next((ln.strip() for ln in (s.text or "").splitlines() if ln.strip()), "")
            if is_backup_signpost(head):
                return i
    return None


# A closing slide: its whole headline (first line) is one of these phrases, with optional
# trailing punctuation. A content headline that merely starts with one of the words
# ("Questions remain about generalizability", "Reference standard") is not a closing slide.
# Only a Thank you or Questions slide (group 1) makes a trailing run of them a close;
# References and Acknowledgements ride along when they sit in that run.
_CLOSING_RE = re.compile(
    r"^\W*(?:("
    r"thank\s+you(?:\s+(?:very\s+much|all|"
    r"for\s+(?:your|the)\s+(?:kind\s+)?(?:time|attention|listening)"
    r"(?:\s+and\s+(?:your\s+)?(?:time|attention))?|for\s+listening))?"
    r"|thanks(?:\s+(?:a\s+lot|for\s+listening))?"
    r"|(?:any\s+)?questions(?:\s*(?:and|&)\s*(?:discussion|answers|comments))?"
    r"|q\s*&\s*a|q\s+and\s+a"
    r")|references|acknowledge?ments)[\s.!?:]*$",
    re.I)


def _headlines(shapes, h: int) -> List[str]:
    """The slide's headline, picked as check_slide_tells.check_topic_titles does: the title
    placeholder when it has text, wherever it sits and in whatever size; otherwise the largest
    type in the upper half of the slide (topmost on a tie), or with nothing there the topmost
    text. Chrome and page numbers are skipped in that fallback only. In that fallback a run
    that sets no size is read at the size its paragraph sets, when it sets one.

    Whichever shape is chosen, its text is read with line breaks inside a paragraph as new
    lines (Shape.broken_text), and both its lines joined by spaces and its first line alone
    are returned: "Thank" / "you" on two lines may match either way. Backup detection does not
    use this and reads the text as before.
    """
    texts = [s for s in shapes if s.text and s.text.strip()]
    titled = [s for s in texts if s.ph_type in ("title", "ctrTitle")]
    if titled:
        head = titled[0]
    else:
        texts = [s for s in texts if not s.is_chrome and not is_page_number(s.text)]
        if not texts:
            return [""]
        upper = [s for s in texts if s.cym < h * 0.5]
        # A text box may be sized on its paragraph, not on its runs (Shape.para_pt).
        head = (max(upper, key=lambda s: (max(s.max_pt, s.para_pt), -s.y)) if upper
                else min(texts, key=lambda s: s.y))
    lines = [ln.strip() for ln in (head.broken_text or head.text).splitlines() if ln.strip()]
    return [" ".join(" ".join(lines).split()), lines[0]] if lines else [""]


def _closing_match(shapes, h: int):
    """The _CLOSING_RE match for the slide's headline, or None."""
    return next((m for m in (_CLOSING_RE.match(t) for t in _headlines(shapes, h)) if m), None)


def find_closing_start(slides, end: int, h: int) -> Optional[int]:
    """Index where the closing run before `end` starts, or None when there is no close.

    Walk back from slide end-1 while the whole headline is a closing phrase (Thank you,
    Questions, Q&A, References, Acknowledgements). The run is a close only if it holds a Thank
    you or Questions slide.
    """
    j, closes = end, False
    while j > 0:
        m = _closing_match(slides[j - 1], h)
        if not m:
            break
        closes = closes or bool(m.group(1))
        j -= 1
    return j if closes and j < end else None


# Credit lines (see the module docstring). Each pattern is matched against one stripped line.
_CREDIT_LEAD_RE = re.compile(
    r"^(?:(?:image|photo)\s+credits?|data\s+sources?|sources?|credits?)\s*:"
    r"|^(?:adapted|modified|reproduced|reprinted)(?:\s+with\s+permission)?\s+from\b"
    r"|^redrawn\s+from\b"
    r"|^(?:image\s+)?courtesy\s+of\b"
    r"|^©"
    r"|^copyright\s*(?:©|\(c\)|(?:19|20)\d{2}\b)",
    re.I)
_DOI = r"\b10\.\d{4,9}/\S+"
_PMID = r"\bpmid\s*:?\s*\d+"
# year;volume(issue):pages, written without spaces. The pages are two digits or more, or a range,
# so "2021;3:1 randomisation" and "2020; 12: 24 mg" are not a tail.
_YVP = r"\b(?:19|20)\d{2};\d+(?:\([\w-]+\))?:(?:[a-z]?\d{2,}|\d+[-\u2013]\d+)(?![\w:])"
# The source line references/presentation_design_guidelines.md teaches:
# "Fig. 2b · Author, Journal 2024". The middle dot is required, and the text after it ends in a
# year or holds a DOI or a PMID, so "Fig. 2b · Recurrence fell after treatment" stays a caption.
_TAUGHT_SOURCE_RE = re.compile(
    r"^(?:fig\.|figure)\s*\d+[a-z]?\s*\u00b7.*(?:\b(?:19|20)\d{2}\W*$|" + _DOI + "|" + _PMID + ")",
    re.I)
_URL_ONLY_RE = re.compile(r"^(?:https?://|www\.)\S+$", re.I)
_DOI_ONLY_RE = re.compile(r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)?10\.\d{4,9}/\S+$", re.I)
_PMID_ONLY_RE = re.compile(r"^pmid\s*:?\s*\d+$", re.I)
_REF_TAIL_RE = re.compile(_YVP + "|" + _DOI + "|" + _PMID, re.I)
# A journal-first short citation: up to four words, an optional period, then the tail through the
# end of the line ("N Engl J Med 2020;382:727-733.").
_JOURNAL_FIRST_RE = re.compile(
    r"^(?:[a-z]+\s+){0,3}[a-z]+\.?\s*" + _YVP + r"(?:[-\u2013]\d+)?\W*$", re.I)
# The opening of an author list: a surname, then a comma, "et al", or initials and a comma or
# period ("Smith,", "Smith et al.", "Smith AB.", "Kim J-H,"). A bare word and a period is not one,
# so "Fig. 2b." and "Suppl. Fig. 3." are not. Case matters here, so no re.I; the capital that opens
# the surname is checked in _opens_as_author, and so is the word that follows.
_INITIALS = r"\s+[A-Z][A-Z.\-]{0,4}"
_AUTHOR_OPEN_RE = re.compile(
    r"^[^\W\d_][\w'\u2019-]+(?:(?:" + _INITIALS + r")?(?:\s*,|\s+et\s+al\b)|" + _INITIALS
    + r"\s*\.)")
_AUTHOR_NEXT_RE = re.compile(r"(?:et\s+al\b|and\b|&)")
# A label and a letter open a caption or a panel, not an author list ("Panel A.", "Table B,").
_LABEL_LETTER_RE = re.compile(r"^(?:panels?|fig(?:ure)?s?|tables?|images?)\s+[a-z]\b", re.I)
# A reference number or footnote mark in front of a reference ("1.", "[2]", "(3)", "*").
_REF_MARK_RE = re.compile(
    r"^(?:\[\d{1,3}\]|\(\d{1,3}\)|\d{1,3}[.)]|[\u00b9\u00b2\u00b3\u2070-\u2079]+|[*\u2020\u2021])\s*")
FOOTER_TOP = 0.8  # a text block whose top edge is at or below this fraction of the slide height


def _opens_as_author(ln: str) -> bool:
    m = _AUTHOR_OPEN_RE.match(ln)
    if not m or not ln[:1].isupper() or _LABEL_LETTER_RE.match(ln):
        return False
    # an author list goes on with another name, a title or a journal: "However, recurrence fell"
    # and "Kim et al. showed" go on in lower case and are sentences
    rest = ln[m.end():].lstrip(" .,;")
    return rest[:1].isupper() or bool(_AUTHOR_NEXT_RE.match(rest))


def _has_ref_outside_brackets(ln: str) -> bool:
    """True when a bibliographic tail, a DOI or a PMID starts outside parentheses and brackets."""
    for m in _REF_TAIL_RE.finditer(ln):
        before = ln[:m.start()]
        if before.count("(") <= before.count(")") and before.count("[") <= before.count("]"):
            return True
    return False


def is_credit_line(line: str, in_footer: bool) -> bool:
    ln = line.strip()
    if not ln:
        return False
    if (_CREDIT_LEAD_RE.match(ln) or _TAUGHT_SOURCE_RE.match(ln) or _URL_ONLY_RE.match(ln)
            or _DOI_ONLY_RE.match(ln) or _PMID_ONLY_RE.match(ln)):
        return True
    if not in_footer:
        return False
    ref = _REF_MARK_RE.sub("", ln, count=1)
    if _JOURNAL_FIRST_RE.match(ref):
        return True
    return _opens_as_author(ref) and _has_ref_outside_brackets(ref)


def is_credit_block(s, h: int) -> bool:
    """True only when every non-empty line of the shape is a credit line."""
    lines = [ln for ln in (s.broken_text or s.text).splitlines() if ln.strip()]
    in_footer = s.y >= FOOTER_TOP * h
    return bool(lines) and all(is_credit_line(ln, in_footer) for ln in lines)


# Credit lines under the floor found by the last audit(): information, not findings, so they
# never reach the exit code. main() prints them and writes them to the JSON.
LAST_INFO: List[Finding] = []


def audit(deck: Path, archetype: str, minutes: float,
          backup_from: Optional[int] = None) -> List[Finding]:
    from check_slide_tells import mark_chrome  # noqa: PLC0415

    b = BUDGETS[archetype]
    slides, _notes, _w, h = read_deck(deck)
    mark_chrome(slides, h)
    out: List[Finding] = []

    # --- text nothing can measure ------------------------------------------------------------
    # Reported first, and deliberately so: everything after it is computed from the shapes that
    # survived parsing, and these did not. A deck with one of these is not a deck that passed.
    hidden = unmeasurable_text_shapes(deck)
    if hidden:
        out.append(Finding(
            DETECTOR, "ZERO_AREA_TEXT", None,
            f"{len(hidden)} text block(s) sit in a shape with no measurable geometry. They are in "
            "the file and not on the slide, and every other verdict below was computed without "
            "them.",
            [f"slide {i}: {why} — {txt[:44]!r}" for i, why, txt in hidden[:6]]
            + ["A placeholder inherits its position and size. Assign one of them and python-pptx "
               "writes an <a:xfrm> for the whole shape and records the rest as zero or absent — so "
               "set left, top, width and height together, or none of them.",
               "Re-run this check after fixing the coordinates. The findings it reports then were "
               "always there; the silence was the defect talking."],
        ))

    # --- the clock -------------------------------------------------------------------------
    # Backup and closing slides are not part of the talk, so they are not part of its clock.
    LAST_CLOSING[0] = False
    if backup_from is not None:
        # N = number of slides + 1 says "nothing is backup or closing": every slide counts.
        if not 1 <= backup_from <= len(slides) + 1:
            raise ValueError(f"--backup-from {backup_from} is outside 1..{len(slides) + 1} "
                             f"for the deck's {len(slides)} slide(s)")
        backup_at: Optional[int] = backup_from - 1 if backup_from <= len(slides) else None
    else:
        backup_at = find_backup_boundary(slides)
    LAST_BACKUP[0] = backup_at
    if backup_from is None:
        end = len(slides) if backup_at is None else backup_at
        # A backup divider that is also a closing headline (Q&A: the backup words do not include
        # Questions) belongs to the closing run, so References or Acknowledgements just before it
        # come off the clock too.
        divider = _closing_match(slides[backup_at], h) if backup_at is not None else None
        if divider is not None and divider.group(1):
            end = backup_at + 1
        closing = find_closing_start(slides, end, h)
        if closing is not None and (backup_at is None or closing < backup_at):
            backup_at, LAST_CLOSING[0] = closing, True
    LAST_BOUNDARY[0] = backup_at
    n = backup_at if backup_at is not None else len(slides)
    allowed = max(1, round(minutes * b.slides_per_minute))
    if n > allowed * 1.25:  # 25% of slack: some slides are a divider, some are a single number
        held = "" if backup_at is None else (
            f" ({len(slides) - backup_at} more are held as backup or closing slides from slide "
            f"{backup_at + 1}, "
            "off the clock.)")
        out.append(Finding(
            DETECTOR, "DECK_OVER_BUDGET", None,
            f"{n} presented slides for a {minutes:g}-minute {b.label.lower()}. At this archetype's "
            f"pace (~{b.slides_per_minute:g} slide/min) that is a talk of about "
            f"{n / b.slides_per_minute:.0f} minutes.{held}",
            [f"Budget: ~{allowed} slides.",
             "Cutting is the work. A talk that runs over is not a talk with more content in it — "
             "it is a talk whose ending was taken away at the microphone."],
        ))

    # --- what one slide can hold ------------------------------------------------------------
    counts = [(i, words_on(sh)) for i, sh in enumerate(slides, start=1)]
    content = [(i, c) for i, c in counts if c > 0]
    for i, c in content:
        if c > b.words_max:
            out.append(Finding(
                DETECTOR, "SLIDE_TOO_DENSE", i,
                f"Slide {i} carries {c} words; this archetype's ceiling is {b.words_max}.",
                [b.note,
                 "They cannot read this and listen to you at the same time. One of the two is "
                 "going to lose, and it will be you."],
            ))
    if content:
        ranked = sorted(c for _i, c in content)
        median = ranked[len(ranked) // 2]
        p75 = ranked[math.ceil(0.75 * len(ranked)) - 1]  # nearest-rank 75th percentile
        if median > b.words_median:
            # Report what was measured, not a cause. The median is over the slides that carry
            # words, so deleting sparse slides (dividers, a title card) raises it while no slide
            # got any denser — "the deck's habit" was then a wrong diagnosis to act on.
            out.append(Finding(
                DETECTOR, "SLIDE_TOO_DENSE", None,
                f"Median {median} words per slide, 75th percentile {p75}, over the "
                f"{len(ranked)} slides that carry words. For {b.label.lower()} the working "
                f"figure is {b.words_median}.",
                [b.note,
                 f"Measured over these {len(ranked)} slides only: removing sparse slides raises "
                 "the median without making any slide denser. Before cutting, check which "
                 "slides are above the working figure."],
            ))

    # --- the back row -----------------------------------------------------------------------
    # Body text and credit lines are reported apart: a credit line is meant to be small.
    small: List[str] = []
    credits: List[str] = []
    for i, shapes in enumerate(slides, start=1):
        for s in shapes:
            if s.is_chrome or is_page_number(s.text) or not s.text or not s.max_pt:
                continue
            smallest = getattr(s, "min_pt", 0.0) or s.max_pt   # the smallest run is what must be read
            if smallest < b.min_pt:
                entry = f"slide {i}: {smallest:g} pt — {s.text[:44]!r}"
                (credits if is_credit_block(s, h) else small).append(entry)
    LAST_INFO.clear()
    if credits:
        LAST_INFO.append(Finding(
            DETECTOR, "SMALL_TYPE_CREDIT", None,
            f"{len(credits)} credit or source text block(s) fall below the {b.min_pt} pt floor. They "
            "are listed for information and do not count as a type-size finding.",
            credits,   # every block, uncapped: this list is how an author checks what was set aside
        ))
    if small:
        out.append(Finding(
            DETECTOR, "TYPE_TOO_SMALL", None,
            f"{len(small)} text block(s) fall below this archetype's {b.min_pt} pt floor.",
            small[:6] + ["Below the floor the text is not being read — it is being *seen*, which is "
                         "another way of saying it is decoration."],
        ))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n")[0],
        epilog="Exit codes: 0 when the run completes (report-only, or --strict with no finding); "
               "1 under --strict when any finding is reported; 2 when the deck cannot be opened or "
               "parsed, or on an invalid option (including --backup-from outside the deck). "
               "Information (SMALL_TYPE_CREDIT) never changes the exit code.")
    ap.add_argument("deck", nargs="?", type=Path)
    ap.add_argument("--archetype", choices=sorted(BUDGETS))
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--list", action="store_true", help="show the archetypes and their budgets")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--backup-from", type=int, metavar="N",
                    help="slide N (1-based, presentation order) opens the backup or closing "
                         "section; overrides the detected divider and closing slides. N = number "
                         "of slides + 1 means nothing is backup or closing")
    a = ap.parse_args()

    if a.list:
        print(f"{'archetype':<16} {'slides/min':>10} {'words':>10} {'min pt':>7}  what the room is")
        for k, b in BUDGETS.items():
            print(f"{k:<16} {b.slides_per_minute:>10g} {b.words_median:>7}–{b.words_max:<3} "
                  f"{b.min_pt:>6}  {b.note}")
        print("\nSee references/presentation_archetypes.md for the skeletons themselves.")
        return 0

    if not (a.deck and a.archetype and a.minutes):
        ap.error("give a deck, --archetype and --minutes (or --list)")
    if not a.deck.is_file():
        print(f"cannot read {a.deck}", file=sys.stderr)
        return 2

    try:
        findings = audit(a.deck, a.archetype, a.minutes, a.backup_from)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError, TypeError) as exc:
        print(f"{a.deck} is not a readable .pptx ({exc})", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(
            {"detector": DETECTOR, "deck": str(a.deck), "archetype": a.archetype,
             "minutes": a.minutes,
             "backup_from": None if LAST_BACKUP[0] is None else LAST_BACKUP[0] + 1,
             "clock_stops_at": None if LAST_BOUNDARY[0] is None else LAST_BOUNDARY[0] + 1,
             "findings": [f.__dict__ for f in findings],
             "information": [f.__dict__ for f in LAST_INFO]},
            indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    b = BUDGETS[a.archetype]
    if LAST_BOUNDARY[0] is None and a.backup_from is not None:
        print(f"clock: every slide counts (--backup-from {a.backup_from}: nothing is backup "
              "or closing)")
    elif LAST_BOUNDARY[0] is None:
        print("clock: every slide counts (no backup divider or closing slides found; "
              "--backup-from N sets one)")
    else:
        how = ("given by --backup-from" if a.backup_from is not None
               else "closing slides" if LAST_CLOSING[0] else "detected divider")
        print(f"clock: stops at slide {LAST_BOUNDARY[0] + 1} ({how}); "
              "slides from there on are backup or closing, off the clock")
    if not findings:
        print(f"OK: the deck fits {b.label} at {a.minutes:g} minutes.")
    else:
        print(f"{len(findings)} finding(s) — {b.label}, {a.minutes:g} min\n")
        for f in findings:
            where = f"slide {f.slide}" if f.slide else "deck"
            print(f"  [{f.verdict}] ({where})")
            print(f"      {f.summary}")
            for e in f.evidence:
                print(f"      - {e}")
            print()
    # Information has no brackets, so a reader of the [VERDICT] lines never counts it.
    for f in LAST_INFO:
        print(f"  info {f.verdict}: {f.summary}")
        for e in f.evidence:
            print(f"      - {e}")
    if not findings:
        return 0
    return 1 if a.strict else 0


if __name__ == "__main__":
    sys.exit(main())
