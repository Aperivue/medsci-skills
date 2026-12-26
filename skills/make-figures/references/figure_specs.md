# Figure Specifications Reference

## Journal Dimension Requirements

| Journal | Single Column | 1.5 Column | Double Column | Full Page | Max Height |
|---------|--------------|------------|---------------|-----------|------------|
| AJR | 3.3 in (84 mm) | 5.0 in (127 mm) | 6.83 in (174 mm) | 6.83 x 9.19 in | 9.19 in |
| Radiology | 3.37 in (85.6 mm) | 5.04 in (128 mm) | 6.83 in (173.5 mm) | 6.83 x 9.19 in | 9.19 in |
| Radiology: AI | 3.37 in (85.6 mm) | 5.04 in (128 mm) | 6.83 in (173.5 mm) | 6.83 x 9.19 in | 9.19 in |
| European Radiology | 3.35 in (85 mm) | -- | 6.85 in (174 mm) | 6.85 x 9.13 in | 9.13 in |
| KJR | 3.27 in (83 mm) | -- | 6.89 in (175 mm) | 6.89 x 9.21 in | 9.21 in |
| **Default** | **3.5 in (88 mm)** | **5.0 in (127 mm)** | **7.0 in (178 mm)** | **7.0 x 9.5 in** | **9.5 in** |

### Notes

- Dimensions are the maximum printable area; figures should not exceed these.
- When in doubt, use single-column width (3.5 in) for simple plots and double-column (7.0 in) for complex or multi-panel figures.
- Height is flexible but should not exceed the max height listed above.

---

## DPI Requirements

| Content Type | Minimum DPI | Recommended DPI | Notes |
|-------------|-------------|-----------------|-------|
| Line art (diagrams, flow charts) | 600 | 1200 | Vector PDF preferred |
| Halftone (photographs, medical images) | 300 | 300 | TIFF or PNG |
| Combination (line art + halftone) | 600 | 600 | |
| Color figures | 300 | 300 | |
| Review/presentation | 150 | 300 | PNG acceptable |
| Poster presentation | 150 | 200 | Lower is acceptable for large-format prints |
| Screen/web only | 72 | 150 | Not for print submission |

### What publishers ask for in graphs (checked 2026-12-25)

A graph sent as vector (EPS, PDF, AI) has no resolution to meet. The dpi applies when it is sent as an
image. `render_core_figures.py` sets ticks and legends at 7 pt, axis labels
at 8 pt and titles at 9 pt: adjust them for a journal with other limits (Springer at least 8 pt, *Nature*
at most 7 pt). Check the target journal's page again before submission.

| Publisher | Graph as an image | Vector | Width | Text |
|-----------|-------------------|--------|-------|------|
| [RSNA, *Radiology*](https://pubs.rsna.org/page/radiology/author-instructions) | 1200 dpi TIFF; PNG not accepted | EPS, AI | images 3 to 7 in | -- |
| [Springer](https://www.springer.com/11604/submission-guidelines) (*Jpn J Radiol* page) | 1200 dpi (600 with halftone) | EPS preferred, fonts embedded | 84 or 174 mm; height ≤ 234 mm | 8–12 pt |
| Elsevier ([type](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-types), [size](https://www.elsevier.com/authors/policies-and-guidelines/artwork-and-media-instructions/artwork-sizing)) | 1000 dpi TIFF (500 with halftone) | EPS, fonts embedded | 90, 140 or 190 mm | 7 pt; 6 pt for sub- and superscripts |
| [*Nature*](https://nature.com/documents/nature-final-artwork.pdf) | not accepted (JPEG, TIFF, PNG) | PDF, EPS, AI | 89 or 183 mm | 5–7 pt |
| [*JAMA Network Open*](https://jamanetwork.com/pages/jama-network-open-instructions-for-authors) | not accepted at revision | EPS, PDF, AI, EMF, WMF, XLS | -- | -- |

Screen captures (e.g., HyperSnap): set the capture DPI to the journal requirement, compose the
figure in PPT at high zoom, capture at the target DPI, save as TIFF/PNG, and verify the final
dimensions match the journal's column width.

---

## File Format Requirements by Journal

| Journal | Preferred Format | Accepted Formats | Notes |
|---------|-----------------|------------------|-------|
| AJR | TIFF | TIFF, EPS, PDF, JPEG | TIFF LZW compression; JPEG only for photos |
| Radiology | EPS or AI (graphs), TIFF (images) | TIFF, EPS, AI, PSD; PowerPoint for graphs | PNG not accepted; PDF not listed |
| Radiology: AI | PDF | PDF, TIFF, EPS, PNG | PDF preferred for vector graphics |
| European Radiology | TIFF | TIFF, EPS, PDF | EPS or PDF for line art |
| KJR | TIFF | TIFF, JPEG, PPT | PPT accepted but not recommended |
| **Default** | **PDF + PNG** | PDF (vector), PNG (raster) | Always produce both |

---

## Color Palettes

### Wong Colorblind-Safe Palette (Default)

| Index | Name | Hex | Use |
|-------|------|-----|-----|
| 0 | Black | `#000000` | Text, axes, reference lines |
| 1 | Orange | `#E69F00` | Primary category 1 |
| 2 | Sky Blue | `#56B4E9` | Primary category 2 |
| 3 | Bluish Green | `#009E73` | Primary category 3 |
| 4 | Yellow | `#F0E442` | Highlight (use sparingly) |
| 5 | Blue | `#0072B2` | Primary model/group |
| 6 | Vermillion | `#D55E00` | Secondary model/group |
| 7 | Reddish Purple | `#CC79A7` | Tertiary model/group |

```python
WONG = ['#000000', '#E69F00', '#56B4E9', '#009E73',
        '#F0E442', '#0072B2', '#D55E00', '#CC79A7']
```

### Sequential Palettes (Heatmaps)

| Use Case | Matplotlib Colormap | Direction |
|----------|-------------------|-----------|
| Positive values only | `Blues`, `Greens`, `Oranges` | Light to dark |
| Diverging (centered at 0) | `coolwarm`, `RdBu_r` | Negative=blue, positive=red |
| Correlation matrix | `coolwarm` | -1 to +1 centered |
| Agreement matrix | `YlOrRd` | Low=yellow, high=red |
| Confusion matrix | `Blues` | Low=white, high=blue |
| p-value heatmap | `Reds_r` | Significant=dark |

### Rules

- Never rely on color alone; combine with line style, marker shape, or hatching.
- Test figures in grayscale to ensure readability.
- Avoid pure red (#FF0000) and pure green (#00FF00) adjacent to each other.

### Colour that carries meaning across figures

When the figures of one paper are drawn by different authors, matching their look is not enough:
a reader links two figures by colour, so a hue must mean the same thing wherever it carries meaning.
Before unifying a multi-author set, write a short palette lock (`PALETTE_LOCK.md`, beside the figure
manifest) and build every figure from it:

- **Hex → meaning**: each semantic colour and the one thing it stands for in this paper.
- **Where it applies**: the figures that use the mapping. A colour given a meaning is reserved for
  it; unrelated categories elsewhere get other colours or shapes, since the visual link survives
  a legend that is silent about it.
- **The ramp**: for a quantity compared across panels, fix unit, range, colour map and any
  diverging midpoint; where panels are normalised separately, say so in each legend.
- **The font**: one family for the set. Confirm which font the build environment selects, and
  check the font and line breaks in the exported file.

---

## Font Size Table

| Element | Size (pt) | Weight | Font Family |
|---------|-----------|--------|-------------|
| Figure title (rare, prefer caption) | 10 | Bold | Arial / Helvetica |
| Axis label | 9 | Regular | Arial / Helvetica |
| Tick label | 8 | Regular | Arial / Helvetica |
| Legend text | 8 | Regular | Arial / Helvetica |
| Annotation text | 8 | Regular | Arial / Helvetica |
| Panel label (A, B, C) | 12 | Bold | Arial / Helvetica |
| Inset text | 7 | Regular | Arial / Helvetica |
| Table text (in figure) | 7-8 | Regular | Arial / Helvetica |

### Rules

- Minimum readable size after print: 6 pt.
- All text in figures must be embedded (not rasterized) for vector formats.
- Use `plt.rcParams['font.family'] = 'sans-serif'` and `plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica']`.

---

## Common Figure Layouts

### Single Panel

```
+-----------+
|           |
|   Plot    |
|           |
+-----------+
```
- Width: single column (3.5 in) or double column (7.0 in)
- Height: proportional, typically 1:1 or 4:3 aspect ratio
- Use: ROC curve, calibration plot, KM curve, Bland-Altman

### 2-Panel Horizontal

```
+-----+-----+
|  A  |  B  |
+-----+-----+
```
- Width: double column (7.0 in), each panel ~3.3 in
- Height: 3.0-3.5 in
- Use: comparing two related plots (e.g., ROC for two endpoints)

### 2-Panel Vertical

```
+-----+
|  A  |
+-----+
|  B  |
+-----+
```
- Width: single column (3.5 in)
- Height: 6.0-7.0 in
- Use: same variable, different conditions (e.g., training vs test set)

### 2x2 Grid

```
+-----+-----+
|  A  |  B  |
+-----+-----+
|  C  |  D  |
+-----+-----+
```
- Width: double column (7.0 in), each panel ~3.3 in
- Height: 6.0-7.0 in
- Use: four related analyses (e.g., subgroup comparisons)

### 3-Panel Horizontal

```
+---+---+---+
| A | B | C |
+---+---+---+
```
- Width: double column (7.0 in), each panel ~2.1 in
- Height: 2.5-3.0 in
- Use: three conditions or progressive stages

### Unequal Panels (GridSpec)

```
+---------+----+
|         | B  |
|    A    +----+
|         | C  |
+---------+----+
```
- Use `matplotlib.gridspec.GridSpec` for custom layouts
- Use: main result (A) with supporting details (B, C)

---

## Per-Type Conventions (types without an `exemplar_plots/` model)

ROC, forest, KM, calibration, Bland–Altman, confusion matrix and the other modelled types follow
their anatomy model in `exemplar_plots/`. For these three:

**Box/violin plot**
- Show individual data points (jittered) overlaid on box or violin.
- Mark median and mean distinctly.
- Statistical annotation brackets with significance stars (* p<0.05, ** p<0.01, *** p<0.001, ns for non-significant).

**Bar chart**
- Error bars: 95% CI (preferred) or SD, stated in caption.
- Individual data points overlaid if n < 30.
- Horizontal orientation for many categories.
- Sort by value (descending) unless order is meaningful.

**Heatmap**
- Annotate cells with values.
- Use sequential colormap for correlation (coolwarm diverging if centered at zero).
- Mask diagonal for correlation matrices.
- Cluster rows/columns if appropriate.

---

## Caption Writing Guidelines

### Structure

1. **Sentence 1**: What the figure shows -- figure type and key finding.
2. **Sentences 2-3**: Define symbols, abbreviations, colors, and line styles.
3. **Sentence 3-4**: State sample sizes, statistical tests, significance levels.
4. **Final sentence**: Interpretation aid (if not self-evident from the plot).

### Format

```
Figure {N}. {Description starting with capital letter, ending with period.}
```

- No bold title. No title case (except proper nouns and abbreviations).
- Use sentence case throughout.
- Spell out abbreviations on first use in the caption.

### Multi-Panel Captions

```
Figure {N}. {Overall description.} (A) {Panel A description.} (B) {Panel B description.}
```

### Examples

**ROC Curve:**
> Figure 2. Receiver operating characteristic curves for the multi-agent validation pipeline. The area under the curve was 0.92 (95% CI: 0.89-0.95) for the full pipeline and 0.84 (95% CI: 0.80-0.88) for the single-agent baseline (DeLong test, p = 0.003). The dashed diagonal line represents chance performance (AUC = 0.5). AUC = area under the curve, CI = confidence interval.

**Flow Diagram:**
> Figure 1. Study flow diagram following the Standards for Reporting Diagnostic Accuracy Studies (STARD) 2015 guidelines. Numbers in each box represent the count of Anki flashcards at each stage of the validation pipeline.

**Multi-Panel:**
> Figure 3. Agreement analysis between human reviewers and the multi-agent pipeline. (A) Bland-Altman plot showing the difference in quality scores between reviewer 1 and the pipeline against their mean. Horizontal dashed lines indicate the mean difference and 95% limits of agreement. (B) Scatter plot of reviewer 1 versus pipeline scores with the line of identity (dashed).

---

## Figure Numbering Conventions

- Number figures sequentially as they appear in the text (Figure 1, Figure 2, ...).
- Supplemental figures: Figure S1, Figure S2, ...
- Reference every figure at least once in the main text.
- Place figures after first mention (or at end, per journal preference).
- Do not include a figure title inside the plot area; use the caption below instead.

---

## Flow Diagram Tool Selection (STROBE / CONSORT / PRISMA / STARD)

All reporting-guideline flow diagrams use a single canonical pipeline: `scripts/generate_flow_diagram.R` (DiagrammeR DOT → DiagrammeRsvg → rsvg).

### Why this stack

| Requirement | Requirement detail | DiagrammeR + rsvg |
|---|---|---|
| Vector PDF (editable, journal-grade) | Radiology/NEJM/Eur Radiol require EPS/AI/PDF | **True vector via `rsvg_pdf()`** |
| 300 / 600 / 1200 dpi PNG | RSNA line-art = 1200 dpi; Eur Radiol = 300–1000 | **Arbitrary DPI via `rsvg_png(width=...)`** |
| Arial font embedded | AMA/RSNA style | `fontname="Arial"` enforced in DOT header |
| Single-color monochrome outline | BMJ/Annals IM convention | `color=black, fillcolor=white, style=filled` |
| Auto-overlap resolution | Labels change size; manual coords fail | Graphviz `dot` hierarchical engine |
| 4 reporting guidelines in one tool | Avoid stack sprawl | Generic DOT template switch |

### Why not the obvious alternatives

| Rejected tool | Reason |
|---|---|
| matplotlib `FancyBboxPatch` (manual coords) | Overlap on label change; DOCX embed distortion. Root cause of an STROBE Figure 1 rework. |
| D2 + post-processing | Weak Arial enforcement; PNG needs 85% vertical compression hack; font-size must be manually set 20–24. Retained as legacy fallback only. |
| R `consort` v1.2.2 | CONSORT/STROBE only; STARD/PRISMA not covered; box style parameters not officially exposed (requires gpar override). |
| R `PRISMA2020` v1.1.1 | `PRISMA_save()` uses webshot → PDF rasterized; no DPI parameter. Not suitable for journal submission. |
| Mermaid / PlantUML | Font control weak; hard to enforce Arial + monochrome outline. |

### PRISMA 2020 compliance

The generic DOT template in `generate_flow_diagram.R` implements the PRISMA 2020 structure (two identification streams, duplicates-removed box, title/abstract screening, full-text retrieval, full-text assessment, final inclusion) and can reproduce the official template shape. When a journal explicitly requires use of the PRISMA2020 R package or Shiny app for provenance, run that tool separately; the DiagrammeR pipeline is the default for all other submissions.

### File outputs

Every render emits three files at the same prefix:

```
<prefix>.pdf        true vector (journal submission, figure_manifest primary)
<prefix>.png        300 dpi (2400 px wide; review copy, DOCX embed)
<prefix>_600.png    600 dpi (4800 px wide; RSNA/Eur Radiol line-art)
```

### System dependency

`brew install librsvg` (macOS; one-time). On Linux: `apt-get install librsvg2-bin`.

## Central Illustration Dimensions

Used by the JACC family and all journals that distinguish a Central Illustration from a Visual Abstract (Fuster V, Mann DL. *JACC.* 2019;74(22):2816–2820). See `references/jacc_central_illustration_principles.md`.

| Spec | Value |
|---|---|
| PPTX slide size | 10 × 7.5 in (4:3 standard) |
| Content figure area | ~4 × 4.2 in (top-center of slide) |
| Citation textbox | 9.4 × 0.5 in at (0.4, 5.3) |
| Content figure resolution | ≥ 600 DPI PNG; PDF vector preferred |
| Font | Sans-serif (Arial or equivalent), ≥ 9 pt at print scale |
| Color | Color allowed; figure should remain interpretable in grayscale |
| Visual zones in content figure | 1–3 (enforced by `--type central-illustration`) |
| Total label word count | ≤ 30 |
| Numerical highlights | ≤ 4 |

**Do not pre-render**: the red outer border and the blue "CENTRAL ILLUSTRATION:" header bar visible in published JACC issues are applied by JACC editorial after acceptance. Authors submit only the content figure and citation footer.
