---
name: space-card
description: Millimeter-locked 3D virtual furniture staging and real-SKU room replacement pipeline (SPACE CARD / 空间标尺 AI). Use when the user provides or mentions a floorplan (or room width×depth×ceiling mm) + an existing furnished interior render/photo or empty room photo + specific furniture product images with millimeter dimensions (width/depth/height), and wants to replace furniture at exact physical scale, add Package A / Package B multi-package real-SKU room staging, generate backstage 3D millimeter bounding-box guides, or build a button-toggle "Empty vs Furnished" HTML viewer. Do NOT use for drafting CAD drawings from floorplans, painting 2D marketing floorplans, or generic style-only interior moodboards without specific furniture SKUs.
---

# SPACE CARD — Millimeter-Locked 3D Furniture Staging Skill

Turn real furniture product photos (`width × depth × height` in mm) into dimensionally accurate, camera-locked interior photographs inside a real room — without changing walls, flooring, windows, lighting, or architectural perspective, and with zero wireframe residue in the final output.

## Why This Pipeline Exists (Core Engineering Principles)

1. **Anchor Before Erase (Mode A — Furnished Render Replacement)**
   Never erase an existing room render into an empty room first and guess furniture placement afterward. Blindly staging an empty room causes severe spatial bugs (side-facing sofas flipped to face the camera, beds pushed in front of windows or wardrobes, dining tables blocking walkways). Always lock the room's millimeter span, ground perspective camera, and primary furniture wall/facing orientation (`+X / -X / -Y / yaw_deg`) against the **original furnished render + floorplan** *before* erasing old movable furniture.
2. **Backstage 3D Millimeter Lock, Clean Frontstage Output**
   Generative image models distort furniture proportions when given text dimensions alone. SPACE CARD projects exact 8-vertex 3D bounding boxes (in mm) + a virtual `300×300 mm` floor scale square onto a backstage guide image (`02_3d_guide_mm.jpg`), then passes `[Clean Empty Room + 3D Millimeter Guide + Studio SKU Images]` together so the final render (`04_rendered_<pkg>.jpg`) keeps 100% clean floor/wall textures from Image 1 while obeying the exact 3D volume of Image 2.
3. **Clean Single-Piece SKU Inputs**
   If a SKU dimensions record says `1800×2050×1080 mm` (bed only) but the SKU photo includes two attached nightstands or catalog collage text, the 3D box scale breaks. Always run `inspect_inputs.py` first to catch multi-piece collages, attached nightstands, or extended recliner footrests.

---

## Directory & Runtime Setup

All scripts live under `scripts/` relative to this `SKILL.md` directory (`<SKILL_DIR>`) and require only Python 3.10+ with `Pillow` (`numpy` is optional and used automatically when available; every script also includes PEP 723 metadata so `uv run` works out of the box with zero manual environment setup).

```bash
# Run with uv (recommended, auto-resolves Pillow + numpy):
uv run <SKILL_DIR>/scripts/inspect_inputs.py --scene path/to/scene.json

# Or standard Python with Pillow installed:
python3 <SKILL_DIR>/scripts/inspect_inputs.py --scene path/to/scene.json
```

---

## Standard 5-Step Workflow

### Step 1 — Build or Validate `scene.json` (`scripts/inspect_inputs.py`)

Organize the user's floorplan / room dimensions, room image (`furnished_render` or `empty_room`), and product SKUs into a `scene.json` manifest (see [`references/input-spec.md`](references/input-spec.md) for the full schema and clean-SKU rules, or copy from `examples/case_01_105_vertical_living/scene.json`).

Run pre-flight validation:
```bash
uv run <SKILL_DIR>/scripts/inspect_inputs.py --scene <WORK_DIR>/scene.json --emit-uv-grid <WORK_DIR>/work/00_uv_grid.jpg
```
- Verifies all image paths, aspect ratios, millimeter dimensions, zero-price desensitization policy, and SKU border cleanliness.
- Optional `--emit-uv-grid` overlays a `10%` `(u%, v%)` coordinate ruler on the room image so `uv_anchors` (`floor_uv_pct`) can be read accurately on the first pass.
- Flags SKU pitfalls (catalog collage thumbnails, beds bundled with nightstands, extended electric footrests, extreme dimension-to-room ratios) and prints ready-to-use studio cleanup prompts if any SKU needs isolation first.

### Step 2 — Joint 3D Relocation, Empty-Room Plate & Millimeter Wireframe (`scripts/relocate_and_guide_3d.py`)

Solve or load the 3D pinhole camera (`pos`, `target`, `fov_h_deg` in mm), prepare the clean empty room plate (`01_empty_room.jpg`), and render 8-vertex millimeter 3D wireframe guides (`02_3d_guide_<pkg>.jpg`) plus the side-by-side verification board (`02_dual_check_<pkg>.jpg`):

```bash
uv run <SKILL_DIR>/scripts/relocate_and_guide_3d.py \
  --scene <WORK_DIR>/scene.json \
  --out-dir <WORK_DIR>/work \
  --provider auto
```
- **Camera calibration modes** (configured in `scene.json` -> `calibration`):
  1. `camera` (explicit pinhole `pos`, `target`, `fov_h_deg` in mm);
  2. `ground_homography_4pt` (4 floor corner/reference points mapping pixel `[u, v]` <-> floor `[x_mm, y_mm]`, automatically decomposed into pinhole `pos / target / fov_h_deg`);
  3. `uv_anchors` (room `width_mm × depth_mm × ceiling_mm` + primary furniture floor anchor `uv_pct` and `facing` / `headboard_wall` surveyed from the original render + floorplan).
- **Mode A (`furnished_render`)**: Locks slots from the original render first. If `empty_room_image` is not yet provided, invokes the selected image provider (or writes an erase handoff pack in `handoff` mode) to erase only movable furniture into `01_empty_room.jpg` while preserving architecture 1:1.
- **Dynamic physical clearances**:
  - Bedroom nightstands automatically offset symmetrically along the headboard wall by `bed_width/2 + nightstand_width/2 + 60 mm`;
  - Dining sets (`1 table + 4 chairs`) automatically add `+450 mm` chair pull-out depth to the 3D footprint box.
- **Pre-render gate**: Always inspect `02_dual_check_<pkg>.jpg` (`[Original / Empty Reference | 3D Wireframe Guide]`) to confirm boxes sit cleanly on the floor without piercing walls or flipping side-facing layouts into front-facing ones before generating final renders.

### Step 3 — Pluggable 5-Mode Staging Render (`scripts/render_staging.py`)

Render clean furnished photographs for a single selection or multiple packages (`PKG_A`, `PKG_B`, etc.):

```bash
uv run <SKILL_DIR>/scripts/render_staging.py \
  --scene <WORK_DIR>/scene.json \
  --work-dir <WORK_DIR>/work \
  --provider auto   # auto | host_builtin | gemini | seedream | openai | openai_compatible | handoff
```

#### Zero-API-Key Client Built-in Image Tool Loop (`host_builtin` — Default When No API Key Is Configured)
Most users in **Antigravity (`agy`)**, **ChatGPT / GPT Desktop & Web**, **Gemini App**, or **WorkBuddy** already have a **built-in image generation tool** inside their client subscription and **do NOT have or need an external API Key**:
- When `--provider host_builtin` is used (or `--provider auto` detects no external API key and emits `status=handoff_ready` with `handoff_manifest.json`), **never stop halfway and never ask the user for an API key**.
- Immediately read `handoff_manifest.json` (in Step 2 for `01_empty_room.jpg` erasure if needed, and in Step 3 for each package `handoff_<pkg>/handoff_manifest.json`), call your client's **own built-in image tool** directly:
  - **Antigravity (`agy`)**: Invoke the built-in `image-generator` subagent (`invoke_subagent(TypeName="image-generator", ...)`), passing the exact local paths in `ordered_inputs` (`Image 1 .. Image N`) and `prompt`, then copy/convert the generated image file to `target_output_path` (`<WORK_DIR>/work/01_empty_room.jpg` or `<WORK_DIR>/work/outputs/rendered_<pkg>.jpg`).
  - **ChatGPT / GPT Client & WorkBuddy**: Pass `ordered_inputs` (`01_empty_room.jpg`, `02_3d_guide_mm.jpg`, `03_sku_*.jpg`) and `prompt` directly into your built-in image generation tool (`gpt-image-1` / native image generator) and save the result to `target_output_path`.
- Once `target_output_path` is saved, proceed seamlessly to Step 4 (`qa_check.py`) and Step 5 (`build_toggle_viewer.py`). Only fall back to handing `locked_prompt.md` to the user if you are running in a bare terminal CLI with **neither** a built-in image tool **nor** any API key.

#### External Headless API Providers (Optional, for Batch CLI / CI / Bare Terminal Agents)
See [`references/providers.md`](references/providers.md) for environment variables and `config.json` settings when running headless batch jobs:
- `host_builtin` (alias `handoff`): **Zero API Key** — drives the host client's built-in image generator (Antigravity Nano Banana / ChatGPT `gpt-image-1` / WorkBuddy) via `handoff_manifest.json`.
- `gemini`: Google Gemini Interactions API (`GEMINI_API_KEY` or `gemini-api` CLI, `gemini-nano-banana-3`).
- `seedream`: Volcengine Ark Doubao Seedream (`ARK_API_KEY` + `SEEDREAM_MODEL`, domestic China direct connection).
- `openai`: OpenAI Images Edits API (`OPENAI_API_KEY`, `gpt-image-1`).
- `openai_compatible`: Custom `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` + `IMAGE_MODEL` endpoint.

### Step 4 — Post-Render Automated QA (`scripts/qa_check.py`)

Never deliver unverified renders. Run deterministic pixel checks (and optional multimodal orientation/chair-count verification when an API key is configured):

```bash
uv run <SKILL_DIR>/scripts/qa_check.py \
  --scene <WORK_DIR>/scene.json \
  --work-dir <WORK_DIR>/work
```
- Checks resolution & aspect ratio consistency, non-empty diff (`MAD`) against `01_empty_room.jpg`, neon 3D wireframe line residue ratio (`< 0.015`), and `300×300 mm` white floor calibration square residue.
- Optional `--vision-check` compares the original reference vs rendered output via `gemini-decision-1` or OpenAI vision to catch flipped sofa/bed orientation or non-`1-table-4-chairs` counts.

### Step 5 — Button-Toggle HTML Viewer (`scripts/build_toggle_viewer.py`)

Generate a self-contained, zero-dependency `preview.html` with **direct toggle buttons** (never use a split-screen drag slider):

```bash
uv run <SKILL_DIR>/scripts/build_toggle_viewer.py \
  --scene <WORK_DIR>/scene.json \
  --work-dir <WORK_DIR>/work \
  --out <WORK_DIR>/preview.html
```
- Renders instant in-place toggle buttons: **`[无家具空房]`** / **`[有家具 · 方案 A]`** / **`[有家具 · 方案 B]`** (or `[无家具]` / `[有家具]` for single-set jobs), keyboard shortcuts (`0 / 1 / 2`), and a clean millimeter specification bill of materials below (strictly zero prices by default).

---

## Bundled Desensitized Examples (`examples/`)

Use these 3 real-world architectural benchmarks to test or demonstrate the full pipeline immediately:
- `examples/case_01_105_vertical_living/` — `105㎡` vertical living-dining room (side-facing sofa along right window facing left TV wall + rear dining alcove + Package A/B dual-package switching).
- `examples/case_02_128_wide_hall/` — `128㎡` wide-span living-dining hall (floating center sofa facing camera + rear bookshelf dining zone + Package A/B replacement).
- `examples/case_03_184_suite_bedroom/` — `184㎡` master bedroom suite (right-wall side-placed king bed + dynamic symmetric dual nightstands + Package A/B replacement).

## Additional References

- [`references/input-spec.md`](references/input-spec.md) — Complete `scene.json` schema, camera calibration options, and SKU pre-flight cleanup templates.
- [`references/providers.md`](references/providers.md) — Detailed setup for `gemini`, `seedream`, `openai`, `openai_compatible`, and zero-key `handoff`.
