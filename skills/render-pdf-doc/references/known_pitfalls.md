# Known Pitfalls — Korean Academic PDF via pandoc + xelatex

> Failure modes when rendering Korean PDFs (a locale feature of `/render-pdf-doc`).

## 1. Evenly split dash separator (`|---|---|---|`)

**Symptom**: the first column holds only short labels but gets the same width as the data columns, so the data wrap and are hard to read.

**Fix**: use `scripts/infer_colwidths.py`. It replaces the separator row with dash counts proportional to the maximum display width (CJK = 2) of the header and cell content.

Manual override: attach `{tbl-colwidths="[20,40,40]"}` after the caption (Quarto 1.4+, HTML only; for PDF use the script above).

## 2. CJKmainfont not set → Hangul fallback

**Symptom**: text falls back to a Latin font such as Times New Roman. Hangul prints as empty □ boxes or broken glyphs.

**Fix**: set both `mainfont` and `CJKmainfont` in the frontmatter: `Apple SD Gothic Neo` on macOS, `Noto Sans CJK KR` on Linux. xeCJK loads automatically with xelatex.

## 3. Smart quotes break when CJKmainfont is set

**Symptom**: pandoc issue 7509 — with CJKmainfont active, the straight quotes in `"hello"` are rendered in the CJK font and look like `”hello”`.

**Fix**: this matters only when the body has many English quotes. If needed, use `--smart=off` or write the quotes explicitly as `\enquote{...}`.

## 4. Line breaks fail at em-dashes

**Symptom**: when `—` is used without spaces on both sides, xelatex does not break the line, and the text runs into the right margin.

**Fix**: keep the body under 25 em-dashes. If needed, add a space on each side or use `\,—\,`.

## 5. Change history, version numbers or PI attribution visible in a circulated PDF

**Symptom**: the first recipient sees an internal version such as "v3.2.2" or an author comment and is confused.

**Fix**: keep the circulation markdown in a separate file (`anchor_circulation.md` or similar). Move the change-history section to a supplementary file. A frontmatter option `redact_internal: true` is future work.

## 6. xelatex not installed (Linux CI)

```bash
sudo apt-get install -y texlive-xetex texlive-lang-cjk fonts-noto-cjk
```

On macOS, `brew install --cask mactex-no-gui` (~5 GB), or `basictex` + `tlmgr install xecjk` (lightweight).

## 7. A ` | ` character inside a pipe table

**Symptom**: a `|` in the cell text splits the columns in the wrong place.

**Fix**: escape it as `\|`, or use a grid table (`+---+---+`). infer_colwidths.py handles pipe tables only.

## 8. Quarto `tbl-colwidths` PDF regression

In Quarto 1.4+ it is reported to be ignored for PDF in some cases (issues 6089, 9200). HTML is fine. PDF is not reliable, so use raw pandoc + infer_colwidths.
