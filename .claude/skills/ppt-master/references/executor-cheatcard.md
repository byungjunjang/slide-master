# Executor Card — flat decks

Default Executor read for every free-design / brand-only deck (`pptx_structure.mode: flat`), including decks with charts, tables, diagrams and images. It distills [`executor-base.md`](./executor-base.md) (EB) and [`shared-standards.md`](./shared-standards.md) (SS). Read sections of those two files only through the table below.

**Hard rule — not for these routes**: structured deck/layout templates (`mode: structured`), mirror templates, strict 1:1 beautify. They read EB and SS in full.

**On-demand sections** — before the first page that uses the feature, read exactly the named part, once per deck. Print one section with `awk '/^### 6\.4 /{p=1;print;next} /^##/{p=0} p' references/shared-standards.md` (change the number and file; use `## ` for a two-hash heading such as EB §5 or native-objects §3).

| Page uses | Read |
|---|---|
| Data chart (`Visual: chart:<key>` with numbers) | EB §3.1, §3.2 and §5; [`native-objects.md`](./native-objects.md) §3 |
| Table | [`native-objects.md`](./native-objects.md) §3, block "Drawing a table from its metadata" |
| Diagram (`Visual: diagram:<type>`) | the vendored `diagram-design` skill and its `references/type-<type>.md`; [`native-shape-authoring.md`](./native-shape-authoring.md) §6 for connectors |
| §VIII image | EB §6 and §6.1; the entries of [`image-layout-patterns.md`](./image-layout-patterns.md) named in the row's Layout pattern |
| Gradient beyond §6 below, pattern fill | SS §6.3; SS §7 Pattern Fill |
| Shadow, glow, faux glass, picture treatment beyond §6 below | SS §6.4, §6.5 |
| Dashes, arrowheads, gradient strokes | SS §1.1, §6.6 |
| Text outline, tracking, strikethrough, native bullets | SS §6.7 |
| Rotate, mirror, local `<use>` | SS §6.8, §1.3 |
| Curved freeform, shaped picture clip | SS §6.9, §1.2 |
| Donut, gauge, sunburst, calculated arrowhead | SS §6.10 |
| Hand-drawn, ink, riso, halftone, isometric, paper-cut look | SS §6.11 |
| An effect the checker or this card forbids | SS §6.12 |

---

## 0. Before the first page (once)
- Output **design parameters**: canvas dims, body px, primary/accent/text HEX, font stacks (from `spec_lock.md`).
- Start live preview (non-fatal if it fails — state the failure):
  `python3 ${SKILL_DIR}/scripts/svg_editor/server.py <project> --live --daemon`
- Re-read `spec_lock.md` before P01, P05, P09, and after any compaction. Use **only** its colors / fonts / sizes / icons / `page_rhythm`.

## 1. Every page — root + chrome
- Root: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 <W> <H>" data-pptx-page-role="cover|toc|section|content|ending">`. `viewBox` MUST equal the canvas. No root `transform`.
- Root also carries `data-design-revision="<n>"` when `spec_lock.md` has `design_revision`. When revising a page, keep every top-level group `id` and leave untouched groups byte-identical.
- First child: full-canvas solid `<rect>` background (promotes to native slide bg).
- **Flat route:** NO `data-pptx-master/layout/layer/placeholder` metadata anywhere. Every object stays Slide-local.
- **Grouping (mandatory):** wrap every logical unit in a **top-level `<g id="descriptive">`**. Aim **3–8** content groups per page. Put the page title alone in `<g id="page-title">` with exactly one `<text>` (line breaks as `<tspan>`); kicker, subtitle and rule go in a sibling `<g id="header">`. No giant page-wrapping `<g>`, no ungrouped top-level `<text>/<rect>/<path>` atoms, no one-group-per-line.

## 2. Text = well-formed XML
- Typography glyphs (— – · © → NBSP full-width): **raw Unicode**, never HTML entities (`&mdash;` etc.).
- XML reserved chars in text/attrs: `&amp; &lt; &gt; &quot; &apos;` only. One bare `&`/`<`/`>` aborts export.
- One editable paragraph = one `<text>` with sibling `<tspan>` that **repeat the parent `x`** and use the **same positive `dy`** (line-height) and **same font-size**. A changed `x`, growing `dy`, or size change splits the frame.

- **Never split a full-sentence §IX block into bullets.** Line-height: 1.4–1.5× for dense blocks, 1.6–2.0× for sparse or large type.
- **Numbers**: show only values `design_spec.md §XI` holds. A `계산`/`전망`/`가정`/`웹` value carries its tag word once on the page (same run, series name, column header or footnote; titles and hero numbers take no suffix). Source lines name publisher and date, never a file path or ledger id.

## 3. Type lock (the #1 "looks unprofessional" trap)
- Copy the locked px from `spec_lock.typography` **verbatim** (`body` 24 → write `24`; no pt, no "rounder" number, no long decimals).
- **Structural roles hold ONE size deck-wide:** page title, body, subtitle, annotation/caption, footnote/page-number. Never re-pick per page.
- Feature elements (hero number, cover/section display, one-off emphasis) may take an in-ramp intermediate size; if it recurs, it must be a declared slot.
- Page **core message ≥ body** (map to `lead`/`subtitle`). Never below body.
- Last-resort body-only shrink: −2px steps, floor `body − 4`. Title/subtitle/caption/footnote never shrink.

## 4. Width + vertical budget — measure BEFORE you draw (kills the warn/error→edit loop)
- SVG has no auto-wrap; every break is your manual `<tspan>`. So decide per block:
  `est = Σ glyph  (CJK/full-width 1.0×fs · Latin/digit/ASCII 0.55×fs · space 0.25×fs) + letter_spacing×(n−1)`
- `available = right_bound − x`, where `right_bound = canvasW − 5%` (1216 on 1280) unless a nearer right-side element.
- `est ≤ available` → **one line** (wrapping a fitting sentence is a flagged defect).
- `est > available` → wrap; a lead/core/subtitle wraps as a **balanced** 2-line at a phrase boundary (no orphan tail). Body prose may wrap freely.
- Over budget, in this order: ① widen or redistribute the zone; ② balanced two-line break; ③ trim redundancy, at most ~20% of the sentence, keeping names, figures and terms; ④ never shrink a title or lead.
- Vertical: last baseline + 0.2×fs must clear the next element and the bottom margin. When the locked size needs more room, move or grow the container, not the font.
- **Use the helper instead of guessing** — it returns the exact checker verdict + a balanced-break suggestion:
  `python3 ${SKILL_DIR}/scripts/text_fit.py "text" -s <fs> --x <x>` (or `--zone <w>` for a bounded column). Batch: `--batch blocks.json`.
- **Batch ONCE, not per-line — and use the page object.** One `--batch` per page covering its risk lines (leads/core-messages, cover/section heroes, every column body) costs one round-trip; five ad-hoc calls cost five. Skip trivially-short lines. Preferred form is the **page object**, which also pre-clears the gate's A-class *errors* (vertical canvas overflow, cross-group intrusion, declared-bound overshoot) with the checker's exact conditions:
  `{"vb_width":1280,"vb_height":720,"blocks":[{"label","x","y","dy","font_size","lines",("bottom_bound")}...],"obstacles":[{"label","box":[x0,y0,x1,y1]}...]}`
  List as `obstacles` **every** opaque rect/image the checker counts — cards/panels/photos **and any partial scrim/gradient/badge behind text** (the gate treats a rect/image as an obstacle unless it covers **≥85%** of the canvas or is **≤0.15** fill-opacity). Text fully **contained** is exempt underlay; the defect is an **edge-crossing** intrusion — matching the checker. Omitting a partial scrim is the P05-class miss: make text-backing scrims **full-canvas** (or ≤0.15 opacity) so both the pre-check and the gate exempt them as background.
- **Column-wrap trap (the checker measures the FULL canvas, not your column).** The gate's unnecessary-wrap warning uses `right_bound = canvasW − 5%` and only narrows it to a **sibling shape** (rect/line/icon) that sits to the block's right *and vertically overlaps its y-band*. A column separated only by whitespace is **not** narrowed — so a 2-line body that would fit one line at full width is flagged even though it fits *your* column. `--zone` can't predict this (it only measures single lines). For any block you intend to **wrap in a column**, pass its lines to the checker-parity mode and give the real bound:
  `{"lines":["l1","l2"],"font_size":24,"x":72,"right_bound":<column right edge>}` → `CHECKER_OK` (wrap justified) / `CHECKER_FLAG` (gate will warn). Resolve a FLAG one of three ways: **(a)** draw it as one line (shorten the copy to fit the column), **(b)** add a vertical divider / right-edge shape spanning the block's y-band so the checker bounds the column (then it's OK even wrapped), or **(c)** split it into **separate `<text>` paragraphs** (each is its own single-line block, no wrap detected).

## 5. Color / icons (from the lock only)
- Fill/stroke/stop MUST be `spec_lock.colors` values. `fill="transparent"` = no paint; use color+alpha for a painted translucent layer.
- Icons: `<use data-icon="<library>/<name>" x y width height fill="#HEX"/>` — library = `spec_lock.icons.library` (one library, no mixing), name ∈ `inventory`. **Always `fill="#HEX"`; never `stroke`/`fill="none"`.** Verify a name exists: `ls ${SKILL_DIR}/templates/icons/<library>/ | grep <kw>`.

- Font family: the locked Pretendard stack and its weight-cut names from `spec_lock.typography`.
- A page that needs a value the lock lacks: surface it, do not invent one.

## 6. Banned SVG (export aborts / strips)
`mask`, `<style>`, `class`, external CSS, `<foreignObject>`, `textPath`, `@font-face`, `<animate*>`/`<set>`, `<script>`/event attrs, `<iframe>`. No `clip-path` except on `<image>` (single supported shape). No filter on `<image>` or on a multi-element `<g>`. Shadows/glow: one `feDropShadow`/`feGaussianBlur` on `<rect>/<circle>/<path>/<text>`, single light direction per page — reach for it only on genuinely floating elements (editorial: mostly flat).

- **Gradient**: `<linearGradient id>` in `<defs>` with `x1 y1 x2 y2` in 0..1 and direct `<stop offset stop-color stop-opacity>` children, used as `fill="url(#id)"`. No `gradientTransform`, `href`, `spreadMethod`, or user-space units. Radial export is centered only.
- **Text over a picture**: order is image → full-canvas scrim → text. Directional scrim stops: `0%: 0.88; 55%: 0.30; 100%: 0`, darkest beside the text; bottom fade: `0 → 0.72`.
- **Arrow line**: `<line marker-end="url(#a)">` with `<marker id="a" orient="auto">` holding one 3-vertex `<polygon>` filled in the line color.
- **Shadow**: `<feDropShadow dx="0" dy="4–8" stdDeviation="4–10" flood-opacity="0.06–0.15">`; at most 2–3 shadowed objects per page.

## 7. Visuals — chart, table, diagram, image
- Draw what the page's §IX `Visual` line names. Never replace it with cards or a table.
- **Catalog template** (`page_charts`): adapt the SVG read in the batch read. Keep the visualization type, every data point and the series encoding. Replace its colors, gradients, shadows and font sizes with the lock's values.
- **Data chart**: wrap it in `<g id="chartArea">` with `<!-- chart-plot-area: x_min,y_min,x_max,y_max -->` after the axis lines, plus the `data-pptx-native="chart"` marker and its JSON. After all pages exist, run [`verify-charts`](../workflows/verify-charts.md).
- **Table**: write the grid as JSON only and let `python3 ${SKILL_DIR}/scripts/table_svg.py <page.svg>` draw it. No `text_fit.py` pass is needed for its cells.
- **Stock shapes** (block arrow, chevron, banner, callout, flowchart node, star): `preset_shape_svg.py`, per [`native-shape-authoring.md`](./native-shape-authoring.md).
- **Diagram**: at most ~9 nodes, density 4/10; `spec_lock.md` sizes, colors and font win over the diagram skill's own; bind connectors with `data-pptx-start` / `data-pptx-end`.
- **Image**: `<image href="../images/<file>" preserveAspectRatio="xMidYMid slice">`; `no-crop` and formula rows use `meet` at the native ratio. Use only files in `spec_lock.images`. `attribution-required` rows need a visible credit line.

## 8. Rhythm and composition (breaks the "AI card-grid" look)
- Read each page's `page_rhythm` tag. `anchor` = structural (cover/section/TOC/ending). `dense` = grids/columns/lists OK. `breathing` = **no multi-card grid** — naked text, dividers, whitespace, or full-bleed; single rounded elements are fine.
- **Default — stage the page with one page-scale move from the visual style's §1 `Composition geometry` (may override when the content calls for a plain grid)**: bleed shape, diagonal split, oversized numeral, orbit rings. Stacked rounded cards are one option, not the house layout.
- Cover and closing pages deliver their §IX `Cover impact` / `Closing impact`, never a default centered title or "Thank you".
- Section cards use [`CHART_STYLE_GUIDE.md`](../templates/charts/CHART_STYLE_GUIDE.md) §11 patterns.

## 9. Per-page + milestone gate
- Every page, right after writing it: render once and look (SKILL.md Step 6 Page render check).
- After P01: `python3 ${SKILL_DIR}/scripts/svg_quality_checker.py <project> --authoring`
- After every 4th page (P04, P08…), **block only**: `... svg_quality_checker.py <project> --pages 2-4` (then `5-8`, `9-12`, …) — earlier pages' dispositioned findings stay closed.
- Once on the whole project at the end (full run, no `--pages`) — this sweep owns the deck-wide contract checks.
- Then `python3 ${SKILL_DIR}/scripts/consistency_check.py <project> --terms`.
- Fix every `error`. Disposition each `text geometry:` warning (fix, or state the intended balanced break). Clean block: continue to the next page; report the gate only when it found something to fix.

## 10. Then export (SKILL.md Step 7 owns it)
- finalize (7.2) deferred by default. Export: `python3 ${SKILL_DIR}/scripts/svg_to_pptx.py <project>`. Verify: `verify_deck.py <project>` + `unzip -t`, then read the `_pptx_render/<stem>-grid.png` contact sheet it renders. If it is suspicious, recommend `verify-pptx-export` and wait for explicit approval; never auto-run it. Add `--no-render` only while iterating; the final run renders.

---

**Layout skeletons:** [`layout-archetypes.md`](./layout-archetypes.md) has fill-in SVG for cover/closing poster, numbered list, two-column activity, horizontal steps, and breathing pull-quote — instantiate those instead of re-deriving geometry per new pattern.
