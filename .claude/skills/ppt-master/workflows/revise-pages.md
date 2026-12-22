---
description: Edit or redo specific generated pages from a chat request and prove nothing else changed
---

# Revise Pages Workflow

> Post-generation step for chat revisions of specific pages. Record what may change, edit only that, prove with `revision_guard.py` that no other page or top-level unit changed, then re-export.

This workflow is **independent**: it reads the generated `svg_output/` pages and, for a page redo, the project's `spec_lock.md` and `design_spec.md`. Safe to invoke in a fresh session.

## When to Run

- The user asks in chat to change specific content or elements of generated page(s) — wording, numbers, colors, positions, an image swap — or to redo one page.
- `<project_path>/svg_output/` holds the generated pages and Step 6 generation is not in progress.

## When NOT to Run

| Request | Route |
|---|---|
| Apply annotations submitted in the browser | [`live-preview`](./live-preview.md) Step 2 |
| Regenerate the deck, or change the outline / story | Main pipeline ([`SKILL.md`](../SKILL.md)) |
| Add, delete, or reorder pages | Main pipeline, or the live-preview **Page** box for delete / reorder |
| Change deck-wide colors or fonts | `update_spec.py` ([`update_spec.md`](../scripts/docs/update_spec.md)) |
| Carry edits made in PowerPoint into a re-exported deck | Not supported — export always rebuilds from `svg_output/` |

---

## Step 1: Pick target pages and mode

**Default — `local` (may override when the user asks to redo or re-layout the page, or the change cannot be expressed as patches to named top-level units)**:

| Request example | Mode |
|---|---|
| "Change the page 3 title to X" | `local` |
| "Fix the number in the page 5 chart label" | `local` |
| "Make the page 4 image bigger" / "move the callout left" | `local` |
| "Redo page 7 with a different layout" | `page` |
| "Page 2 looks crowded — rework it" | `page` |

One revision has one mode. A request that mixes both runs one revision per mode, one after the other.

---

## Step 2: Record the revision

Read each target SVG and list the top-level units the change touches: the direct children of the root `<svg>`, named by `id` (a unit without an `id` is named by its tag, e.g. `defs`).

```bash
# local: only the listed units may change
python3 ${SKILL_DIR}/scripts/revision_guard.py start <project_path> --pages 3 --mode local --groups title-slot
# page: the whole target page may be redone
python3 ${SKILL_DIR}/scripts/revision_guard.py start <project_path> --pages 7 --mode page
```

| Option | Notes |
|---|---|
| `--pages` | Same syntax as `svg_quality_checker.py --pages`: `3`, `3,5`, `3-5`, or a file-name part |
| `--groups` | Required for `local`, refused for `page`. Comma-separated top-level ids; `5:headline` limits an id to page 5; declare a new unit by the id it will have |
| Open revision | `start` refuses while an earlier revision is still open — run `check` on it; if that request was cancelled or its pages changed outside it, run `revision_guard.py abort <project_path> --reason "<why>"` instead (abort leaves `svg_output/` as it is) |

`start` keeps the pre-edit pages under `backup/revisions/<id>/svg_output/` and as live-preview page versions in `backup/pages/`, so the browser **Restore** can roll a page back.

---

## Step 3: Edit

**Hard rule**: in `local` mode, edit only the declared units, with exact-string replacements inside them.

**Tables**: when the unit is a table drawn by `table_svg.py` (its group carries that comment), edit the JSON and run `table_svg.py` on the page; never edit the drawn cells.

**Forbidden — local edits**:
- Rewriting the whole page file
- Renaming or reusing a top-level `id`
- Changing root `<svg>` attributes
- Reformatting, re-indenting, or tidying undeclared units

**`page` mode**: read [`executor-cheatcard.md`](../references/executor-cheatcard.md) (on a structured deck [`executor-base.md`](../references/executor-base.md) instead), `spec_lock.md`, and the page's `design_spec.md` §IX row, then re-author the page under the Executor rules. Keep the file name. On a structured template deck, keep every `data-pptx-layer="master"` / `"layout"` atom identical to the other pages that use the same Master / Layout. Write `data-design-revision` on the root `<svg>`.

---

## Step 4: Quality-check the deck

Run these while the revision is still open, so every fix stays inside the guard. `<NN>` is the page's two-digit file number (`03` for `03_repository.svg`):

```bash
python3 ${SKILL_DIR}/scripts/svg_quality_checker.py <project_path>
python3 ${SKILL_DIR}/scripts/visual_review.py <project_path> --pages <NN> --server-url <live-preview URL>
```

- **Hard rule**: run the checker on the whole deck, without `--pages` — a page-scoped run skips the deck-wide contract checks (structured-template Layout / placeholder consistency) that make export fail later.
- Fix the errors this edit introduced: errors on a target page, or errors naming a Master / Layout that a target page uses. Fix them on the target page only, inside the declared units in `local` mode. Report errors that existed before this revision to the user; never edit another page here.
- `visual_review.py` renders the page to `<project_path>/.preview/`; read the PNG and fix visible defects only. When no browser or preview server is available, tell the user the page was not rendered.

---

## Step 5: Check the revision

🚧 **GATE**: `python3 ${SKILL_DIR}/scripts/revision_guard.py check <project_path>` exits 0 before anything is re-exported.

**Hard rule**: before restoring anything, confirm that this revision's own edit made the flagged change. A change that came from elsewhere — a browser Apply or Restore, an annotation apply, `update_spec.py` — is the user's work: never restore it. Tell the user, run `python3 ${SKILL_DIR}/scripts/revision_guard.py abort <project_path> --reason "<what changed>"`, and start a new revision.

| Report line | Action |
|---|---|
| `undeclared change` / `addition` / `removal` / `move: <unit>` made by this edit | Restore that unit (or its stacking order) from `backup/revisions/<id>/svg_output/<page>` |
| An undeclared neighbour moved only because the declared change displaced it (a title that now wraps pushes the subtitle down) | Re-run `check --also <unit> --reason "<why>"`; the report lists it as `allowed extra` with the reason |
| `<page>: changed outside the revision` / `added during the revision` / `removed during the revision` made by this edit | Restore that page from the baseline copy; `--also` cannot allow another page |
| `<atom> differs from <page> sharing master` / `layout '<key>'` | Restore the shared atom; changing it would change every page that uses that Master / Layout |
| Exit `2`, `No open revision`, after you already edited | The guard cannot verify that edit. Restore the page to its state before your edit (its `backup/pages/<stem>/` version from before the edit, or the last export copy in `backup/<timestamp>/svg_output/`), run `start`, then redo the edit |

Any other exit `2` is a usage or state problem (unparsable page, missing baseline): fix what the message names and run `check` again. A passing `check` closes the revision — do not run `check` again after it.

---

## Step 6: Re-export

```bash
python3 ${SKILL_DIR}/scripts/total_md_split.py <project_path>  # only after editing that page's section of notes/total.md
python3 ${SKILL_DIR}/scripts/finalize_svg.py <project_path>  # only when svg_final/ is requested or already exists
python3 ${SKILL_DIR}/scripts/svg_to_pptx.py <project_path>
python3 ${SKILL_DIR}/scripts/verify_deck.py <project_path>
```

**Speaker notes**: when `notes/total.md` exists and the edit changes what the page says, update only that page's section, then split.

**Hard rule — keep the previous export options**: when the newest deck in `exports/` carries a `_narrated` tag, or a `_native_charts` tag without a plain file of the same version, pass the same option to `svg_to_pptx.py` again (`--recorded-narration audio` / `--native-objects`). A plain export rewrites its `_native_charts` companion by itself.

**Export or verification failure**: when `svg_to_pptx.py` or `verify_deck.py` fails, do not patch pages ad hoc — the revision is already closed. Start a new revision for the fix (Step 2) and repeat Steps 3–6.

---

## Step 7: Report

Tell the user, in their language:

| Item | Source |
|---|---|
| What changed and what stayed | The `check` report: changed units per target page, unchanged counts, other pages unchanged, any `allowed extra` with its reason |
| New deck | `exports/<title>_ver<N>.pptx` from Step 6 |
| Rollback | Browser **Restore** on the page, or copy the page from `backup/revisions/<id>/svg_output/` and re-export |

```markdown
## ✅ Revision Complete

- [x] `revision_guard.py check` PASS — <page>: changed <units>; other pages: <n> unchanged
- [x] `svg_quality_checker.py` (whole deck) reports no error introduced by this revision
- [x] `exports/<title>_ver<N>.pptx` written; `verify_deck.py` exit 0
- [ ] **Next**: user review of the revised page
```
