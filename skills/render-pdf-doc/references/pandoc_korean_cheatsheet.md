# Pandoc Korean PDF Cheatsheet

> How to render Korean academic PDFs (a locale feature of `/render-pdf-doc`).

## Tested frontmatter pattern

```yaml
---
title: "Document title"
author: "Author"
date: "2026-05-01"
mainfont: "Apple SD Gothic Neo"     # macOS / Linux: "Noto Serif CJK KR"
CJKmainfont: "Apple SD Gothic Neo"  # macOS / Linux: "Noto Sans CJK KR"
geometry: "margin=0.85in"            # cover/proposal: 1in / briefing: 0.75in
fontsize: 11pt                       # briefing: 10pt
linestretch: 1.25                    # cover: 1.5 / briefing: 1.2
colorlinks: true
---
```

## Command (raw pandoc)

```bash
pandoc input.md \
  --pdf-engine=xelatex \
  -o output.pdf
```

For automatic OS detection, see `scripts/render_pdf.sh`.

## Inferring column widths automatically

```bash
# 1) make the dash counts of the separator row proportional to the content
python3 scripts/infer_colwidths.py input.md --out input.cw.md

# 2) render
pandoc input.cw.md --pdf-engine=xelatex -o output.pdf
```

Or in one step with the wrapper:
```bash
bash scripts/render_pdf.sh -i input.md -o output.pdf --infer-colwidths
```

## Per-document fonts

frontmatter > `--font` CLI > OS default (lowest priority).

```bash
bash scripts/render_pdf.sh -i input.md --font "Nanum Myeongjo" --cjk-font "Nanum Myeongjo"
```

## Candidate fonts (Korean academic documents)

| Font | Notes |
|------|------|
| Apple SD Gothic Neo | macOS default, sans, the cleanest |
| Noto Sans CJK KR | Linux default |
| Noto Serif CJK KR | body text, serif |
| Nanum Myeongjo | Myeongjo serif (traditional) |
| Nanum Gothic | Gothic sans |
| Pretendard | modern sans, installed separately |

## More options

- `--toc` — table of contents (useful for a long proposal)
- `--number-sections` — automatic section numbers
- `-V documentclass=article` (default) / `report` / `book`
- `-V papersize=a4` — A4 (default: letter)

## Links

- [Pandoc User Guide](https://pandoc.org/MANUAL.html)
- [Pandoc with Chinese (CJK applies)](https://github.com/jgm/pandoc/wiki/Pandoc-with-Chinese)
- [Quarto tbl-colwidths](https://quarto.org/docs/authoring/tables.html#column-widths) (reliable for HTML; beware the PDF regression)
- [Issue 7509 — CJKmainfont smart quotes](https://github.com/jgm/pandoc/issues/7509)
