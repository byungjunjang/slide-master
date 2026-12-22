---
description: Draw hand-written SVG spot illustrations with the vendored illustration-mengto skill and hand them to the main pipeline as user-supplied PNG image rows.
---

# SVG Illustration Workflow

> Step of the main SVG pipeline. Runs when the confirmed `image_usage` includes `svg`, or when the user asks in chat for illustrations ("일러스트 넣어줘", "삽화", "add illustrations", "illustrated deck") drawn as SVG rather than AI-generated.
>
> The drawing rules belong to [`illustration-mengto`](../../illustration-mengto/SKILL.md). This workflow owns only the hand-off: when it runs, what it writes, and how the result enters `design_spec.md §VIII`.

## When to Run

- After the Strategist confirmation stage is approved and **before** `analyze_images.py` and `design_spec.md` / `spec_lock.md` are written — the same slot as formula rendering in SKILL.md Step 4.
- The user confirmed `svg` on the confirmation surface or asked in chat. The Strategist may recommend it (strategist.md §h); never run it on a recommendation the user has not confirmed.

## When NOT to Run

- `image_usage: none` was confirmed — it wins; write no illustration rows.
- Direct-PPTX routes (`ppt-template-fill`, `native-enhance-pptx`) and strict 1:1 beautify.
- Node, `playwright-core`, or Chrome / Chromium is missing and the user declines to install them — stop and report; do not substitute another generator.

---

## 1. Lock one style

Recommend **one** style from the `illustration-mengto` index with a one-line reason and state it in chat together with the illustration count; do not add another blocking question when `svg` was already confirmed. One deck, one style.

- The illustration keeps the style's own palette. Do not recolor it to the deck HEX values — the style rules and `lint.mjs` break.
- Pick by how the style sits on the confirmed deck background: white-ground styles (`flat`, `flat-with-black`, `line-interior`, `ink-sketch`, `isometric-mono`) blend into a white page; styles with their own paper or colour ground read as a framed picture on any page.
- Record the style and the reason in `design_spec.md §III` image direction notes.

## 2. Plan the slots

- Default cap: 3 illustrations per deck unless the user names a count. One illustration costs roughly 130–180K tokens and 2–7 minutes.
- Per slot decide: the scene in one line (who does what), the size, and the filename `images/<slot_name>.svg`.
- Body pages: spot illustration, `viewBox="0 0 480 360"` (4:3), placed beside text.
- Cover / section divider only: 16:9 illustration, `viewBox="0 0 480 270"` (see the index, "16:9 삽화").
- No sentences inside the artwork. Slide text stays in the page SVG.

## 3. Draw

One illustration per slot. When general subagents are available, launch one per slot concurrently; an illustration needs no deck context, so this does not conflict with the main-agent page-authoring rule (page SVGs stay with the main agent). Hand each subagent: the skill path, the style name, the scene line, the viewBox, the output path, and "pass lint and open the PNG to check it". Without subagents, draw serially.

Run the subagents in the background and keep writing the spec: the PNG size is fixed (1920x1440, or 1920x1080 for 16:9), so the §VIII rows need no measured facts. Collect the finished PNGs before the first page that places one, the same way as background image acquisition in SKILL.md Step 6.

## 4. Render to PNG

Run from the style folder (`.claude/skills/illustration-mengto/styles/<style>/`); on Windows set `CHROME_PATH`:

```bash
node scripts/render.mjs <project_path>/images/<slot_name>.svg <project_path>/images/<slot_name>.png --scale 4                       # spot, 1920x1440
node scripts/render.mjs <project_path>/images/<slot_name>.svg <project_path>/images/<slot_name>.png --zoom 0,0,480,270 --scale 4   # 16:9, 1920x1080
```

Read each PNG and fix visible defects. Keep the SVG source beside the PNG so it can be re-rendered.

## 5. Hand off to the main pipeline

- Return to SKILL.md Step 4: `analyze_images.py <project_path>/images` now sees the PNGs.
- Write one `design_spec.md §VIII` row per PNG: `Type: Illustration`, `Acquire Via: user`, `Status: Existing`, a `Layout pattern` chosen as for any user image, `Reference` = the scene line. These rows never enter Step 5.
- List each PNG in `spec_lock.md images` with `| no-crop`, so the Executor sizes the container to the native ratio and uses `meet`.
- Page SVGs reference the PNG with `<image>`. Do not inline the illustration SVG into a page: the artwork uses `clipPath`, `pattern`, `mask`, `filter` and `matrix()` that the DrawingML converter cannot turn into native shapes. In the PPTX each illustration is one picture.

---

## Output Contract

For every planned slot: `images/<slot_name>.svg`, `images/<slot_name>.png`, one §VIII row (`user` / `Existing`), one `spec_lock.md images` entry with `no-crop`.
