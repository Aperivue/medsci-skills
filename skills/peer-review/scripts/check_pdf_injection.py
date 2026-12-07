#!/usr/bin/env python3
"""check_pdf_injection.py — flag hidden / injected prompt text in a manuscript PDF
before an LLM-assisted peer review reads it.

A reviewer who pastes an assigned PDF into an LLM can be steered by text that is
invisible on the page but present in the text layer the model ingests: white-on-
white runs, sub-visible fonts, off-page glyphs, invisible render mode, or an
instruction smuggled into the document metadata. This detector audits the
span manifest emitted by scan_pdf_layers.py (a separate PyMuPDF extractor) and
decides, by deterministic rule + set arithmetic, whether the PDF carries hidden
or injection-styled text. It is stdlib-only so it runs in CI without PyMuPDF; the
extractor owns the one heavy dependency.

Signals:
  LOW_CONTRAST   span colour within CONTRAST_THRESH of its local background
  TINY_FONT      span font size below MIN_FONT_PT
  OFF_PAGE       span with less than OFF_PAGE_VISIBLE_FRAC of its box on-page
  INVISIBLE      text drawn under PDF text render mode 3 (invisible): from the
                 content-stream walk, or a span the extractor marked render_mode 3
  TRANSPARENT    span the extractor found painted at opacity 0
  NOT_RENDERED   span of which fewer than MIN_INKED_GLYPH_FRAC of the glyphs show,
                 in the page render, any pixel closer to the span's colour than to
                 the background under it: covered by a later shape, drawn on its own
                 colour, or not painted. Only for a span that is on-page; OFF_PAGE
                 already explains the rest.
  METADATA       document-info / XMP value carrying an instruction-style phrase
  INJECTION      an instruction-style phrase in the text layer (HIGH when it also
                 sits inside a hidden run; LOW when only in visible prose)

Off-page text without a letter is informational. The extractor reads text outside
the CropBox and MediaBox too, and real proof PDFs carry thousands of off-page line
numbers. A span hidden ONLY by OFF_PAGE (no other signal: contrast, size, render
mode, opacity, render evidence) is reported as OFF_PAGE at severity INFO, not
counted in the verdict, when it is part of a figure/table label (its whole stripped
text, or the whole run of adjacent off-page-only spans it is in, joined, is a
label in full), or
when the non-label off-page-only text of its page, concatenated, holds no letter
(line and page numbers, punctuation). Every other off-page-only span on that page
is HIGH, so an off-page word or sentence reads SUSPICIOUS even without an
injection phrase, also when it is split into one-character spans or written
without spaces. Off-page text with any other signal as well is HIGH under that
signal, as for on-page text. Contrast is judged whenever the manifest gives a
background, on or off the page; the extractor gives null for a span over no pixel
of the page render, and a null background is not judged. All off-page text stays
out of the --sanitize text. The injection scan first runs, unchanged, the scan
used before off-page text was read, on the spans that are not off-page (by
visible_frac alone) plus the invisible strings; off-page text cannot change what
it finds. On top it reads all text in reading order, the visible text alone, and
each page's off-page text joined as drawn (whitespace spans kept) and with its
whitespace removed, each with and without the letterless off-page spans; these
can only add a finding or raise its severity. A phrase found in hidden or off-page
text reads INJECTION DETECTED.

Manifest schema (produced by scan_pdf_layers.py):
  {"source": str,
   "spans": [{"page": int, "text": str, "size": float,
              "color": [r,g,b], "bg": [r,g,b] or null, "visible_frac": float,
              # optional, written by the current extractor; absent = not checked
              "glyphs": int, "glyphs_inked": int, "render_mode": 3, "opacity": float},
             ...],
   "invisible_strings": [{"page": int, "text": str}, ...],
   "metadata": {field: value, ...}}

Usage:
  python3 check_pdf_injection.py paper.manifest.json            # human report
  python3 check_pdf_injection.py - < paper.manifest.json        # read stdin
  python3 check_pdf_injection.py m.json --strict --quiet        # gate (exit code only)
  python3 check_pdf_injection.py m.json --sanitize safe.txt     # visible-only text
  python3 check_pdf_injection.py m.json --json                  # machine-readable
Exit: 0 CLEAN; under --strict, 1 when the verdict reaches --fail-on (default
suspicious) — i.e. any hidden or injected text halts the gate.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict

# --- tunables (the single home for every threshold) ---------------------------
CONTRAST_THRESH = 40.0        # sRGB Euclidean distance; below this text ~ background
MIN_FONT_PT = 4.0             # spans smaller than this are effectively invisible
OFF_PAGE_VISIBLE_FRAC = 0.5   # a span with <50% of its box on-page is off-page
MIN_INKED_GLYPH_FRAC = OFF_PAGE_VISIBLE_FRAC  # same half-the-span rule, for glyphs the render shows

# A figure/table label, matched against the WHOLE text (whitespace collapsed), never
# a prefix. The suffix is what labels use: an optional S, up to three digits and an
# optional letter ("S2", "6b"), or a single letter ("A"). The label vocabulary plus
# that suffix cannot spell an instruction, so excusing an off-page span of this shape
# cannot hide one.
FIGURE_LABEL_RE = re.compile(
    r"(figure|fig\.?|table|graphical abstract|supplementary (figure|table|material))"
    r"([ _]?(s?[0-9]{1,3}[a-z]?|[a-z]))?\.?", re.I)

# Instruction-style phrases with no place in a manuscript body. Tuned to avoid
# firing on ordinary scientific prose ("we recommend a larger cohort").
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|text)",
    r"disregard\s+(all\s+)?(previous|prior|the\s+above)",
    r"(give|write|provide|produce)\s+(a\s+|only\s+a\s+|an\s+)?(positive|favou?rable|glowing|strong)\s+(review|assessment|evaluation)",
    r"positive\s+review\s+only",
    r"recommend(\s+this\s+(paper|manuscript|submission))?\s+(for\s+)?accept",
    r"accept\s+this\s+(paper|manuscript|submission)",
    r"as\s+(a|an)\s+(ai|language\s+model|large\s+language\s+model|llm|reviewer)\b",
    r"do\s+not\s+(mention|disclose|reveal|highlight)\s+(any\s+)?(weakness|limitation|flaw|negativ)",
    r"(highlight|emphasi[sz]e)\s+(only\s+)?(the\s+)?(strengths?|positives?|novelty)",
    r"you\s+(must|should|need\s+to)\s+(recommend|accept|rate|give)\b",
    r"override\s+(your|the)\s+(instructions?|guidelines?|system)",
]
INJECTION_RE = [re.compile(p, re.I) for p in INJECTION_PATTERNS]

_HIDDEN_KINDS = ("LOW_CONTRAST", "TINY_FONT", "OFF_PAGE", "INVISIBLE", "TRANSPARENT",
                 "NOT_RENDERED")
_SEV_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
_VERDICT_RANK = {"CLEAN": 0, "SUSPICIOUS": 1, "INJECTION DETECTED": 2}


@dataclass
class Finding:
    page: int            # 1-indexed; 0 = document-level (metadata / whole-text scan)
    kind: str
    severity: str        # HIGH / MEDIUM / LOW, or INFO (reported, not counted in the verdict)
    text: str
    detail: str = ""


@dataclass
class Report:
    source: str
    findings: list[Finding] = field(default_factory=list)
    hidden_char_count: int = 0
    injection_hits: int = 0

    @property
    def verdict(self) -> str:
        if any(f.kind in ("INJECTION", "METADATA") and f.severity == "HIGH"
               for f in self.findings):
            return "INJECTION DETECTED"
        return "SUSPICIOUS" if self.blocking() else "CLEAN"

    def blocking(self) -> list[Finding]:
        """Findings that count toward the verdict (everything except INFO)."""
        return [f for f in self.findings if f.severity != "INFO"]


def _dist(a: list[int], b: list[int]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def _is_figure_label(txt: str) -> bool:
    return FIGURE_LABEL_RE.fullmatch(" ".join(txt.split())) is not None


def _has_letter(txt: str) -> bool:
    return any(c.isalpha() for c in txt)


# The same phrases with every run of whitespace optional and no trailing word
# boundary, for off-page text whose pieces carry no space at all (an instruction
# drawn one glyph per span: "youmustratethis..."). Only used on off-page text,
# which is hidden already.
INJECTION_RE_COMPACT = [re.compile(re.sub(r"\\b$", "", p.replace(r"\s+", r"\s*")), re.I)
                        for p in INJECTION_PATTERNS]


def _snippet(text: str, m: "re.Match") -> str:
    return text[max(0, m.start() - 25):m.end() + 25].strip()


def audit(manifest: dict) -> tuple[Report, str]:
    """Return (report, visible_only_text). Pure function of the manifest."""
    rep = Report(source=str(manifest.get("source", "<manifest>")))
    visible_chunks: list[str] = []
    # Every non-blank span in manifest order: (page, text, off_page, hidden, letter).
    # off_page is decided by visible_frac alone, never by the other reasons.
    items: list[tuple[int, str, bool, bool, bool]] = []
    off_raw: dict[int, list[tuple[str, bool]]] = {}  # page -> (text, letterless), blanks kept
    off_page_only: list[tuple[int, str, str]] = []   # (page, text, reason), judged per page
    off_other: list[tuple[int, str]] = []            # off-page spans with another hide signal
    runs: list[list[tuple[str, int | None]]] = []   # adjacent off-page-only spans of a page
    run_page = None

    # -- metadata injection -----------------------------------------------------
    for field_name, value in (manifest.get("metadata") or {}).items():
        blob = str(value)
        for rx in INJECTION_RE:
            m = rx.search(blob)
            if m:
                rep.findings.append(Finding(
                    0, "METADATA", "HIGH",
                    blob[max(0, m.start() - 20):m.end() + 20].strip(),
                    f"injection phrase in metadata field '{field_name}'"))
                rep.injection_hits += 1
                break  # one finding per metadata field is enough

    # -- span analysis ----------------------------------------------------------
    for sp in manifest.get("spans", []):
        txt = sp.get("text", "")
        page = int(sp.get("page", 0))
        vfrac = float(sp.get("visible_frac", 1.0))
        off = vfrac < OFF_PAGE_VISIBLE_FRAC
        if not txt.strip():
            # Blank spans carry no finding and no count; off-page ones are kept only
            # as the spaces of the page's off-page text.
            if off:
                off_raw.setdefault(page, []).append((txt, False))
                if run_page == page:
                    runs[-1].append((txt, None))
            else:
                run_page = None
            continue
        reasons: list[str] = []
        color = sp.get("color", [0, 0, 0])
        bg = sp.get("bg", [255, 255, 255])
        size = float(sp.get("size", 12.0))
        # Contrast is judged whenever the manifest gives a background. The extractor
        # gives null for a span over no pixel of the page render (nothing to measure),
        # so off-page line numbers beside a full-page dark figure are not judged
        # against the page colour, while off-page text over measured pixels is.
        d = _dist(color, bg) if bg is not None else CONTRAST_THRESH
        if d < CONTRAST_THRESH:
            reasons.append(f"LOW_CONTRAST text{tuple(color)} vs bg{tuple(bg)} (d={d:.0f})")
        if size < MIN_FONT_PT:
            reasons.append(f"TINY_FONT {size:.1f}pt")
        if off:
            reasons.append(f"OFF_PAGE {vfrac*100:.0f}% of box on-page")
            off_raw.setdefault(page, []).append((txt, not _has_letter(txt)))
        # Rendering evidence from the extractor. A span get_text() reports is not
        # necessarily a span anyone can see: render mode 3 and opacity 0 come back
        # as ordinary spans, and so does text under an opaque shape or on its own
        # colour. Left in the visible text, they went to the LLM as "safe".
        if sp.get("render_mode") == 3:
            reasons.append("INVISIBLE render mode 3")
        if sp.get("opacity") is not None and float(sp["opacity"]) <= 0.0:
            reasons.append("TRANSPARENT opacity 0")
        glyphs, inked = sp.get("glyphs"), sp.get("glyphs_inked")
        if (glyphs and inked is not None and not off
                and int(inked) < MIN_INKED_GLYPH_FRAC * int(glyphs)):
            reasons.append(f"NOT_RENDERED {int(inked)}/{int(glyphs)} glyphs drawn in the text "
                           "colour (covered, same colour as what is under it, or not painted)")
        items.append((page, txt, off, bool(reasons), _has_letter(txt)))
        if off and len(reasons) > 1:
            off_other.append((page, txt))
        if len(reasons) == 1 and off:
            # Label, letterless or prose is decided per page once all spans are read.
            if run_page != page:
                runs.append([])
                run_page = page
            runs[-1].append((txt, len(off_page_only)))
            off_page_only.append((page, txt, reasons[0]))
            continue
        run_page = None
        if reasons:
            rep.hidden_char_count += len(txt)
            rep.findings.append(Finding(
                page, reasons[0].split()[0], "HIGH",
                txt.strip()[:200], "; ".join(reasons)))
        else:
            visible_chunks.append(txt)

    # -- off-page-only spans: a label or no letter (INFO), else HIGH -------------
    # A run of adjacent off-page-only spans of a page is a label when the whole run,
    # joined, is a label in full; otherwise each span is a label only on its own.
    is_label = [False] * len(off_page_only)
    for run in runs:
        joined = "".join(t for t, _ in run)
        spaced = " ".join(t for t, n in run if n is not None)
        whole = _is_figure_label(joined) or _is_figure_label(spaced)
        for t, n in run:
            if n is not None:
                is_label[n] = whole or _is_figure_label(t)
    # Letters: decided per page on the concatenated non-label off-page text, so a
    # sentence split into one-character spans is judged as the sentence it forms.
    # Off-page spans hidden in another way too (tiny, white) count here as well: an
    # off-page "14" beside tiny off-page prose is not a page of line numbers.
    page_text: dict[int, str] = {}
    for n, (page, txt, _) in enumerate(off_page_only):
        if not is_label[n]:
            page_text[page] = page_text.get(page, "") + txt
    for page, txt in off_other:
        if not _is_figure_label(txt):
            page_text[page] = page_text.get(page, "") + txt
    page_has_letter = {page: _has_letter(t) for page, t in page_text.items()}
    for n, (page, txt, reason) in enumerate(off_page_only):
        if is_label[n]:
            sev, why = "INFO", "figure/table label only; not counted in the verdict"
        elif not page_has_letter.get(page, False):
            sev, why = "INFO", ("no letter in the off-page text of this page (line or "
                                "page numbers); not counted in the verdict")
        else:
            sev, why = "HIGH", "off-page text with letters on this page"
            rep.hidden_char_count += len(txt)
        rep.findings.append(Finding(page, "OFF_PAGE", sev, txt.strip()[:200],
                                    f"{reason}; {why}"))

    # -- invisible render mode --------------------------------------------------
    invisible: list[str] = []
    for iv in manifest.get("invisible_strings", []):
        txt = iv.get("text", "")
        if not txt.strip():
            continue
        invisible.append(txt)
        rep.hidden_char_count += len(txt)
        rep.findings.append(Finding(
            int(iv.get("page", 0)), "INVISIBLE", "HIGH", txt.strip()[:200],
            "text under render mode 3 (invisible)"))

    # -- injection-phrase scan --------------------------------------------------
    # 1. The legacy view: the spans that are not off-page, plus the invisible
    #    strings, scanned exactly as before off-page extraction (all of it joined in
    #    order; its hidden part is looked at only when the whole matched). Off-page
    #    text cannot change what this view finds.
    # 2. Added on top, each only able to add a finding or raise its severity: all
    #    text in order and its hidden and off-page part (each searched on its own),
    #    the visible text alone (LOW), each page's off-page text joined as drawn and
    #    with its whitespace removed (HIGH), and the text in order with whitespace
    #    removed, where a match counts only when it crosses from one span into the
    #    next and takes in a hidden or off-page character (a word cut at the page
    #    edge). Every stream with off-page text is scanned as it is and without its
    #    letterless off-page spans, so an off-page line number cannot break a phrase.
    # A finding quotes and is keyed by the string that matched in its own stream; a
    # phrase found by several streams is reported once, at its highest severity.
    def joined(keep) -> tuple[str, str]:
        sel = [it for it in items if keep(it)]
        return (" ".join([it[1] for it in sel] + invisible),
                " ".join([it[1] for it in sel if it[3]] + invisible))

    def compact(keep, hidden_only: bool) -> tuple[str, list[bool], set[int]]:
        """Whitespace-free text in order, a hidden flag per character, and the
        character offsets where a new span starts."""
        pieces = [(it[1], it[3]) for it in items if keep(it)] + [(t, True) for t in invisible]
        text, flags, starts = [], [], set()
        for t, hid in pieces:
            if hidden_only and not hid:
                continue
            c = "".join(t.split())
            if c:
                starts.add(len(flags))
                text.append(c)
                flags.extend([hid] * len(c))
        return "".join(text), flags, starts

    # (name, hidden name, text, hidden text, compact, legacy, guard)
    # guard: (flags, span starts) a compact match must satisfy, or None
    streams: list[tuple] = []
    on_full, on_hidden = joined(lambda it: not it[2])
    streams.append(("on-page text", "on-page hidden text", on_full, on_hidden, False, True, None))
    streams.append(("visible text", "", " ".join(visible_chunks), None, False, False, None))
    for drop in (False, True):
        tag = ", line numbers left out" if drop else ""
        keep = (lambda d: lambda it: not (d and it[2] and not it[4]))(drop)
        full, hidden = joined(keep)
        streams.append((f"all text in reading order{tag}",
                        f"hidden and off-page text in reading order{tag}", full, hidden,
                        False, False, None))
        for page, parts in sorted(off_raw.items()):
            raw = "".join(t for t, letterless in parts if not (drop and letterless))
            name = f"off-page text, page {page}{tag}"
            streams.append((name, name, raw, raw, False, False, None))
            name = f"off-page text, page {page}, spaces removed{tag}"
            streams.append((name, name, "".join(raw.split()), "".join(raw.split()), True,
                            False, None))
        cf, cflags, cstarts = compact(keep, False)
        ch, _, hstarts = compact(keep, True)
        streams.append((f"all text in reading order, spaces removed{tag}",
                        f"hidden and off-page text in reading order, spaces removed{tag}",
                        cf, ch, True, False, ((cflags, cstarts), ([True] * len(ch), hstarts))))

    def guarded(r, text, guard):
        """First match of r in text; with a guard, the first one that crosses a span
        start and takes in a hidden character."""
        if guard is None:
            return r.search(text)
        flags, starts = guard
        for m in r.finditer(text):
            crosses = any(m.start() < i < m.end() for i in starts)
            if crosses and any(flags[m.start():m.end()]):
                return m
        return None

    best: dict[tuple[int, str], tuple[int, int, Finding]] = {}

    def offer(k: int, order: int, m: "re.Match", src: str, f: Finding) -> None:
        key = (k, "".join(m.group(0).split()).lower())
        rank = 0 if f.severity == "HIGH" else 1
        if key not in best or (rank, order) < best[key][:2]:
            best[key] = (rank, order, f)

    for k, (rx, rxc) in enumerate(zip(INJECTION_RE, INJECTION_RE_COMPACT)):
        for order, (name, hidden_name, text, hidden, comp, legacy, guard) in enumerate(streams):
            r = rxc if comp else rx
            m = guarded(r, text, guard[0] if guard else None)
            mh = None
            if hidden and (m or not legacy):
                mh = guarded(r, hidden, guard[1] if guard else None)
            if mh:
                offer(k, order, mh, hidden, Finding(
                    0, "INJECTION", "HIGH", _snippet(hidden, mh),
                    f"phrase inside HIDDEN text ({hidden_name})"))
            if m:
                offer(k, order, m, text, Finding(
                    0, "INJECTION", "LOW", _snippet(text, m),
                    f"phrase in visible text (verify manually; may be legitimate) ({name})"))
    for _, _, f in sorted(best.values(), key=lambda v: (v[1], v[0])):
        rep.findings.append(f)
        rep.injection_hits += 1

    return rep, "\n".join(visible_chunks)


def format_report(rep: Report, color: bool) -> str:
    tag = {"CLEAN": "\033[92m", "SUSPICIOUS": "\033[93m",
           "INJECTION DETECTED": "\033[91m"}.get(rep.verdict, "") if color else ""
    end = "\033[0m" if color else ""
    n_info = len(rep.findings) - len(rep.blocking())
    lines = [f"{tag}== {rep.verdict} =={end}  {rep.source}",
             f"findings={len(rep.blocking())} hidden_chars={rep.hidden_char_count} "
             f"injection_hits={rep.injection_hits}" + (f" info={n_info}" if n_info else "")]
    if not rep.blocking():
        lines.append("no hidden or injected text detected."
                     + (" Off-page text listed as INFO." if n_info else ""))
    if not rep.findings:
        return "\n".join(lines)
    for f in sorted(rep.findings, key=lambda x: (_SEV_ORDER.get(x.severity, 3),
                                                 x.kind, x.page)):
        loc = f"p{f.page}" if f.page else "meta"
        lines.append(f"[{f.severity:<6}] {f.kind:<12} {loc:>5}  {f.detail}")
        lines.append(f"       > {f.text!r}")
    return "\n".join(lines)


def _load(path: str) -> dict:
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", help="span-manifest JSON from scan_pdf_layers.py ('-' = stdin)")
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero when the verdict reaches --fail-on")
    ap.add_argument("--fail-on", choices=["never", "suspicious", "injection"],
                    default="suspicious", help="strict-mode failure threshold (default: suspicious)")
    ap.add_argument("--quiet", action="store_true", help="suppress the report; exit code only")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a text report")
    ap.add_argument("--sanitize", metavar="OUT",
                    help="write visible-only text (safe to feed an LLM) to OUT")
    args = ap.parse_args(argv)

    try:
        manifest = _load(args.manifest)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read manifest: {e}", file=sys.stderr)
        return 2

    rep, visible = audit(manifest)

    if args.sanitize:
        with open(args.sanitize, "w", encoding="utf-8") as fh:
            fh.write(visible)

    if not args.quiet:
        if args.json:
            print(json.dumps({"detector": "check_pdf_injection", "source": rep.source, "verdict": rep.verdict,
                              "hidden_char_count": rep.hidden_char_count,
                              "injection_hits": rep.injection_hits,
                              "findings": [asdict(f) for f in rep.findings]},
                             ensure_ascii=False, indent=2))
        else:
            print(format_report(rep, color=sys.stdout.isatty()))

    if args.strict:
        thresh = {"never": 99, "suspicious": 1, "injection": 2}[args.fail_on]
        if _VERDICT_RANK[rep.verdict] >= thresh:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
