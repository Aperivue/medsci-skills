#!/usr/bin/env python3
"""scan_pdf_layers.py — extract a span manifest from a manuscript PDF for
check_pdf_injection.py.

This is the PyMuPDF-backed reader half of the peer-review injection guard. It
turns a PDF into the deterministic JSON the (stdlib-only) detector audits:
every text span with its font size, colour, the background colour under its own
box when that box has one flat background (else the page's; null when the box
covers no pixel of the page render), how many of its
glyphs the page render actually shows in its colour (glyphs / glyphs_inked),
its on-page fraction and, when the text trace shows it drawn invisibly or
translucently, its render mode (3) or opacity; plus any text drawn under render
mode 3 (invisible) and the
document metadata. It applies no thresholds and makes no verdict — that is the
detector's job — so all tuning lives in one place and this reader stays a thin,
faithful transcription of what an LLM ingesting the text layer would see.

Named scan_* (not check_*/detect_*) on purpose: it carries the one heavy
dependency (PyMuPDF) and is therefore excluded from the MedSci-Audit detector
catalog and its CI, which run stdlib-only.

Usage:
  python3 scan_pdf_layers.py paper.pdf                      # manifest JSON to stdout
  python3 scan_pdf_layers.py paper.pdf -o paper.manifest.json
  python3 scan_pdf_layers.py paper.pdf | python3 check_pdf_injection.py - --strict

Requires: PyMuPDF  (pip install pymupdf)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys

# PyMuPDF. New releases print a deprecation warning to STDOUT on `import fitz`, which
# corrupted the manifest in `scan_pdf_layers.py x.pdf | check_pdf_injection.py -`;
# the `pymupdf` name has no such warning. Releases without it still have `fitz`.
try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:  # keep the module importable so the pure helpers stay testable
        fitz = None     # main() re-raises this as a clean CLI error


def _int_to_rgb(c: int) -> list[int]:
    return [(c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF]


def _xmp_text(doc) -> str:
    """The document's XMP packet, XML tags stripped, or "" if there is none.

    PyMuPDF exposes two similarly named things and only one of them is the
    packet: ``get_xml_metadata()`` returns the XMP as a ``str``, whereas
    ``xref_xml_metadata()`` returns the *xref number* of that object as an
    ``int``. Feeding the latter to ``re.sub`` raises ``TypeError`` — and since a
    document with no XMP yields xref 0, which is falsy and skips the branch, the
    crash fires only on PDFs that actually carry a packet. Those are exactly the
    documents this scan exists to inspect, so the metadata vector was dead on
    every input where it mattered.

    Type is therefore checked rather than trusted, and every failure degrades to
    "no XMP" instead of propagating. This is a security gate run before a model
    reads the manuscript; a traceback here reads to the operator as "nothing
    found", which is the worst possible way to fail.
    """
    getter = getattr(doc, "get_xml_metadata", None)
    if getter is None:
        return ""
    try:
        xmp = getter()
    except Exception:
        return ""
    if not isinstance(xmp, str) or not xmp.strip():
        return ""
    return re.sub(r"<[^>]+>", " ", xmp)


RENDER_DPI = 144  # resolution of the page render that glyph boxes are read from


def _page_pixmap(page: "fitz.Page"):
    """The page as it is drawn: RGB, no alpha, everything painted in paint order."""
    return page.get_pixmap(dpi=RENDER_DPI, colorspace=fitz.csRGB, alpha=False)


def _page_background(page: "fitz.Page") -> list[int]:
    """Most common pixel colour on a low-res render = the page background.

    The fallback for a span whose own box has no single background colour (an
    image, a gradient). A span that covers no pixel of the render gets no
    background at all (null in the manifest)."""
    pix = page.get_pixmap(dpi=36, colorspace=fitz.csRGB, alpha=False)
    counts: dict[tuple[int, int, int], int] = {}
    n = pix.width * pix.height
    step = max(1, n // 4000)  # sample ~4k pixels
    s = pix.samples
    for i in range(0, n, step):
        off = i * 3
        px = (s[off], s[off + 1], s[off + 2])
        counts[px] = counts.get(px, 0) + 1
    return list(max(counts, key=counts.get)) if counts else [255, 255, 255]


def _box_histogram(samples: bytes, width: int, height: int,
                   box: tuple[float, float, float, float]) -> dict:
    """Colour histogram of the rendered RGB pixels under `box` (pixel coordinates),
    clipped to the render. Empty when the box covers no pixel."""
    x0 = max(0, int(math.floor(box[0])))
    y0 = max(0, int(math.floor(box[1])))
    x1 = min(width, int(math.ceil(box[2])))
    y1 = min(height, int(math.ceil(box[3])))
    if x1 <= x0 or y1 <= y0:
        # No overlap. Without this a box left of the render that spans row 0 gave a
        # negative slice end, and Python read that as "from the end": most of row 0.
        return {}
    hist: dict[tuple[int, int, int], int] = {}
    stride = width * 3
    for y in range(y0, y1):
        row = samples[y * stride + x0 * 3: y * stride + x1 * 3]
        for px in zip(row[0::3], row[1::3], row[2::3]):
            hist[px] = hist.get(px, 0) + 1
    return hist


def _covers_pixel(width: int, height: int, box: tuple[float, float, float, float]) -> bool:
    """True when `box` (pixel coordinates) overlaps at least one pixel of the render,
    by the same rounding _box_histogram uses."""
    return (min(width, math.ceil(box[2])) > max(0, math.floor(box[0]))
            and min(height, math.ceil(box[3])) > max(0, math.floor(box[1])))


def _d2(a, b) -> int:
    return sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))


def _local_background(hist: dict, text_rgb) -> tuple[tuple | None, tuple | None]:
    """(background the glyphs are tested against, background to report or None).

    The text's own pixels are never counted as background: on an image or a
    gradient no background colour is common, and the mode of the whole box was the
    text colour itself. So:
      - text colour on more than half of the box: the box is a solid block of the
        text's colour (text on its own colour); both backgrounds are that colour;
      - otherwise the candidate is the most common colour that is not the text
        colour. It is reported only when it holds more than half of those pixels
        (a single flat background: paper, a box, a banner); on an image or a
        gradient None is reported and the caller keeps the page background, as
        before this check existed. The glyph test still uses the candidate.
    (None, None) for an empty histogram."""
    if not hist:
        return None, None
    text = tuple(int(v) for v in text_rgb)
    total = sum(hist.values())
    if hist.get(text, 0) * 2 > total:
        return text, text
    rest = {c: n for c, n in hist.items() if c != text}
    cand = max(rest, key=lambda c: (rest[c], c))
    uniform = rest[cand] * 2 > sum(rest.values())
    return cand, (cand if uniform else None)


def _ink_colour(text_rgb, bg, opacity) -> tuple:
    """Colour a glyph painted at `opacity` over `bg` comes out as (opaque = text)."""
    if opacity is None or opacity >= 1.0:
        return tuple(int(v) for v in text_rgb)
    a = max(0.0, float(opacity))
    return tuple(int(round(a * t + (1.0 - a) * b)) for t, b in zip(text_rgb, bg))


def _inked(hist: dict, ink_rgb, bg: tuple) -> bool:
    """True when some pixel under the box is strictly closer to the ink colour than
    to the background: something in the text's colour was actually drawn there."""
    return any(_d2(px, ink_rgb) < _d2(px, bg) for px in hist)


def _render_check(pix, to_px, span: dict, text_rgb: list[int], opacity=None):
    """(reported local background or None, glyphs, glyphs_inked) for one rawdict span.

    See _local_background for how the background under the span's own box is
    chosen, so white text on a dark banner is judged against the banner, black text
    on a black box against the box, and a label over an image or a gradient against
    the page as before. A glyph is inked when its box in the page render holds a
    pixel closer to the span's colour (blended at the span's opacity) than to that
    background. An un-inked glyph was covered by a later shape, painted
    transparent, not painted, or drawn on its own colour. Applies no threshold; the
    detector decides. (None, 0, 0) when the span covers no pixel of the render.
    """
    samples, w, h = pix.samples, pix.width, pix.height
    hist = _box_histogram(samples, w, h, tuple(fitz.Rect(span["bbox"]) * to_px))
    test_bg, report_bg = _local_background(hist, text_rgb)
    if test_bg is None:
        return None, 0, 0
    ink = _ink_colour(text_rgb, test_bg, opacity)
    glyphs = inked = 0
    for ch in span.get("chars") or ():
        if not ch.get("c", "").strip():
            continue
        ch_hist = _box_histogram(samples, w, h, tuple(fitz.Rect(ch["bbox"]) * to_px))
        if not ch_hist:
            continue
        glyphs += 1
        inked += _inked(ch_hist, ink, test_bg)
    return (list(report_bg) if report_bg is not None else None), glyphs, inked


def _text_traces(page: "fitz.Page") -> list[dict]:
    """Text the page draws invisibly or translucently, from PyMuPDF's text trace:
    render mode 3 (trace type 3) or opacity below 1. get_text("dict") reports both
    as ordinary spans, so without this render-mode-3 and opacity-0 text reached the
    sanitized "visible-only" text, and a faint watermark could not be told from
    text that is not drawn."""
    out: list[dict] = []
    try:
        traces = page.get_texttrace()
    except Exception:
        return out
    for t in traces:
        invisible = t.get("type") == 3
        opacity = t.get("opacity")
        if not invisible and not (opacity is not None and float(opacity) < 1.0):
            continue
        text = "".join(chr(c[0]) for c in t.get("chars", ()) if c and c[0] >= 0)
        out.append({"bbox": tuple(t.get("bbox", (0, 0, 0, 0))), "text": text,
                    "invisible": invisible, "opacity": opacity})
    return out


def _match_hidden(bbox: tuple, text: str, hidden: list[dict]) -> dict | None:
    """The invisible or translucent trace that drew this span: an overlapping box
    and shared text."""
    key = "".join(text.split())
    if not key:
        return None
    for h in hidden:
        hb = h["bbox"]
        if hb[0] >= bbox[2] or bbox[0] >= hb[2] or hb[1] >= bbox[3] or bbox[1] >= hb[3]:
            continue
        hkey = "".join(h["text"].split())
        if hkey and (key in hkey or hkey in key):
            return h
    return None


def _page_frame(page: "fitz.Page") -> tuple:
    """(page box, text-to-render matrix) in the coordinates get_text() uses:
    unrotated, origin at the CropBox's top-left, scaled by /UserUnit.

    page.rect is rotated, so on a /Rotate 90 page it marked ordinary text in the
    lower part of the page as off-page; the CropBox size is not scaled, so on a
    /UserUnit 2 page it did the same to a footer. PyMuPDF's derotation and rotation
    matrices translate by the unscaled page size, so with /Rotate and /UserUnit
    together they moved the box off the text and the render lookup off the glyphs
    (a visible heading read NOT_RENDERED). Both are built here from the scaled
    size instead."""
    rot = page.rotation % 360
    w, h = page.rect.width, page.rect.height        # rotated and scaled
    if rot in (90, 270):
        w, h = h, w                                 # unrotated, scaled
    box = fitz.Rect(0, 0, w, h)
    turn = {0: fitz.Matrix(1, 0, 0, 1, 0, 0),
            90: fitz.Matrix(0, 1, -1, 0, h, 0),
            180: fitz.Matrix(-1, 0, 0, -1, w, h),
            270: fitz.Matrix(0, -1, 1, 0, 0, w)}[rot]
    return box, turn * fitz.Matrix(RENDER_DPI / 72.0, RENDER_DPI / 72.0)


def _page_box(page: "fitz.Page") -> "fitz.Rect":
    return _page_frame(page)[0]


def _span_text(span: dict) -> str:
    """The span's text from its glyphs; from its "text" field when it has no glyph
    list (absent, null or empty)."""
    chars = span.get("chars")
    if chars:
        return "".join(ch.get("c", "") for ch in chars)
    return span.get("text", "")


def _char_key(ch: dict) -> tuple:
    """Identity of one glyph across two reads of the same page."""
    o = ch.get("origin") or ch.get("bbox", (0, 0))[:2]
    return ch.get("c", ""), round(float(o[0]), 2), round(float(o[1]), 2)


def _centre_on(box: "fitz.Rect", bbox) -> bool:
    r = fitz.Rect(bbox)
    return box.contains(fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))


def _page_spans(page: "fitz.Page") -> list[dict]:
    """The page's rawdict spans in extraction order, with the text outside the page
    box added as separate spans marked "off_page".

    get_text() clips to the CropBox and, under TEXT_MEDIABOX_CLIP (the same bit as
    TEXT_CLIP), drops glyphs outside the MediaBox or the current clip path. pypdf
    returns text outside the page box, so a model reading the PDF through it saw an
    instruction this scan never saw. So the page is read twice:
      - the clipped read gives every on-page span, cut at the page edge, in its
        reading position, with its own render evidence;
      - a read with neither clip gives, for each span not wholly on the page, the
        glyphs that the clipped read did not return and whose centre lies outside the
        page box. Glyphs are matched between the reads occurrence by occurrence, so
        the same glyph drawn twice at one spot is matched twice. Off-page glyphs that
        come before the span's first on-page glyph form one span placed right before
        that on-page part (a line crossing the left edge); the others form one span
        placed right after the clipped span holding the last glyph read so far (a
        line crossing the right edge; a wholly off-page span keeps its place).
    A span without per-glyph boxes is kept whole as an off-page span: hidden rather
    than visible. Glyphs that a clip path hides ON the page are in neither part, as
    before (see the challenge card's known limits)."""
    def read(**kw) -> list[dict]:
        return [sp for b in page.get_text("rawdict", **kw).get("blocks", [])
                for ln in b.get("lines", []) for sp in ln.get("spans", [])]

    def part(sp: dict, chars: list[dict]) -> dict:
        r = fitz.Rect(chars[0]["bbox"])
        for ch in chars[1:]:
            r |= fitz.Rect(ch["bbox"])
        return dict(sp, chars=chars, bbox=tuple(r), off_page=True)

    box = _page_box(page)
    clipped = read()
    where: dict[tuple, list[int]] = {}       # glyph key -> clipped span of each occurrence
    for i, sp in enumerate(clipped):
        for ch in sp.get("chars") or ():
            where.setdefault(_char_key(ch), []).append(i)
    used: dict[tuple, int] = {}
    before: dict[int, list[dict]] = {}
    after: dict[int, list[dict]] = {}
    last = -1
    for sp in read(flags=fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_MEDIABOX_CLIP,
                   clip=fitz.INFINITE_RECT()):
        chars = sp.get("chars") or []
        hit: list[int | None] = []
        for ch in chars:
            k = _char_key(ch)
            n = used.get(k, 0)
            if n < len(where.get(k, ())):
                used[k] = n + 1
                hit.append(where[k][n])
            else:
                hit.append(None)
        hits = [h for h in hit if h is not None]
        if box.contains(fitz.Rect(sp["bbox"])):
            last = max([last] + hits)
            continue
        if not chars:
            after.setdefault(last, []).append(dict(sp, off_page=True))
            continue
        off = [j for j, ch in enumerate(chars)
               if hit[j] is None and not _centre_on(box, ch["bbox"])]
        first = next((j for j, h in enumerate(hit) if h is not None), -1)
        head = [chars[j] for j in off if j < first]
        tail = [chars[j] for j in off if j > first]
        if head:
            before.setdefault(hit[first], []).append(part(sp, head))
        last = max([last] + hits)
        if tail:
            after.setdefault(last, []).append(part(sp, tail))
    out = list(after.get(-1, ()))
    for i, sp in enumerate(clipped):
        out.extend(before.get(i, ()))
        out.append(sp)
        out.extend(after.get(i, ()))
    return out


def _visible_fraction(bbox: "fitz.Rect", page_rect: "fitz.Rect") -> float:
    area = abs(bbox.get_area())
    if area == 0:
        return 1.0
    return abs((bbox & page_rect).get_area()) / area


def _invisible_render_strings(page: "fitz.Page") -> list[str]:
    """Best-effort: strings shown while text render mode == 3 (invisible).

    Walks the decompressed content stream, tracks the `N Tr` state, and collects
    literal/hex string operands of Tj/TJ/'/" emitted under mode 3. Any parse
    error just yields fewer hits, never a crash.
    """
    out: list[str] = []
    try:
        data = page.read_contents()
    except Exception:
        return out
    tok_re = re.compile(
        rb"\((?:\\.|[^\\()])*\)"   # literal string
        rb"|<[0-9A-Fa-f\s]*>"      # hex string
        rb"|[-+]?[0-9]*\.?[0-9]+"  # number
        rb"|[A-Za-z'\"*]+")        # operator / name
    render_mode = 0
    nums: list[float] = []
    pending: list[str] = []

    def lit(b: bytes) -> str:
        return re.sub(rb"\\([nrtbf()\\])", b"", b[1:-1]).decode("latin-1", "ignore")

    def hx(b: bytes) -> str:
        h = re.sub(rb"[^0-9A-Fa-f]", b"", b[1:-1])
        if len(h) % 2:
            h += b"0"
        try:
            return bytes.fromhex(h.decode()).decode("latin-1", "ignore")
        except Exception:
            return ""

    for m in tok_re.finditer(data):
        t = m.group(0)
        head = t[:1]
        if head == b"(":
            pending.append(lit(t))
        elif head == b"<":
            pending.append(hx(t))
        elif head in b"-+.0123456789":
            try:
                nums.append(float(t))
            except ValueError:
                pass
        else:
            op = t.decode("latin-1", "ignore")
            if op == "Tr" and nums:
                render_mode = int(nums[-1])
            elif op in ("Tj", "'", '"', "TJ") and render_mode == 3 and pending:
                out.append("".join(pending))
            pending.clear()
            nums.clear()
    return [s for s in out if s.strip()]


def extract(path: str) -> dict:
    doc = fitz.open(path)
    manifest: dict = {"source": path, "spans": [], "invisible_strings": [],
                      "metadata": {}}

    meta = {k: v for k, v in (doc.metadata or {}).items() if v}
    xmp = _xmp_text(doc)
    if xmp:
        meta["_xmp"] = xmp
    manifest["metadata"] = meta

    for pno, page in enumerate(doc, start=1):
        pix = _page_pixmap(page)
        page_bg = _page_background(page)
        # text coordinates are unrotated; the render is rotated and scaled
        prect, to_px = _page_frame(page)
        traces = _text_traces(page)
        for span in _page_spans(page):
            text = _span_text(span)
            if not text:
                continue
            if not text.strip() and not span.get("off_page"):
                # On-page blanks carry nothing. Off-page ones are kept: they are the
                # spaces of an instruction drawn one glyph per span, and the detector
                # keeps them out of findings, counts and the sanitized text.
                continue
            bbox = fitz.Rect(span["bbox"])
            color = _int_to_rgb(span.get("color", 0))
            h = _match_hidden(tuple(span["bbox"]), text, traces)
            opacity = None
            if h is not None and h["opacity"] is not None:
                opacity = float(h["opacity"])
            local_bg, glyphs, inked = _render_check(pix, to_px, span, color, opacity)
            # A span over no pixel of the render has no background to measure: null,
            # and the detector makes no contrast judgement. Any overlap is measured.
            if not _covers_pixel(pix.width, pix.height, tuple(bbox * to_px)):
                bg = None
            else:
                bg = local_bg if local_bg is not None else page_bg
            rec = {
                "page": pno,
                "text": text,
                "size": round(float(span.get("size", 12.0)), 2),
                "color": color,
                "bg": bg,
                "visible_frac": (0.0 if span.get("off_page")
                                 else round(_visible_fraction(bbox, prect), 3)),
                "glyphs": glyphs,
                "glyphs_inked": inked,
            }
            if h is not None:
                if h["invisible"]:
                    rec["render_mode"] = 3
                if opacity is not None:
                    rec["opacity"] = round(opacity, 3)
            manifest["spans"].append(rec)
        for s in _invisible_render_strings(page):
            manifest["invisible_strings"].append({"page": pno, "text": s})

    doc.close()
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", help="manuscript PDF to extract")
    ap.add_argument("-o", "--out", help="write manifest here (default: stdout)")
    args = ap.parse_args(argv)

    if fitz is None:
        sys.exit("scan_pdf_layers.py requires PyMuPDF: pip install pymupdf")

    manifest = extract(args.pdf)
    text = json.dumps(manifest, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
