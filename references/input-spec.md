# Input Contract & `scene.json` Specification

SPACE CARD uses a single declarative `scene.json` file to bind together **floorplan dimensions**, **room photography/renders**, **3D camera calibration**, and **real furniture SKUs** (either a single set or multiple packages such as `PKG_A` / `PKG_B`).

## Table of Contents
1. [Three Required Inputs](#1-three-required-inputs)
2. [`scene.json` Full Schema & Example](#2-scenejson-full-schema--example)
3. [Three Camera Calibration Modes](#3-three-camera-calibration-modes)
4. [SKU Pre-Flight Anti-Pitfall Rules & Cleanup Prompts](#4-sku-pre-flight-anti-pitfall-rules--cleanup-prompts)
5. [Privacy & Desensitization Rules](#5-privacy--desensitization-rules)

---

## 1. Three Required Inputs

1. **Floorplan & Physical Room Span (`room`)**
   - Provide an architectural floorplan image (`floorplan_image`, cropped clean of title blocks) **and/or** explicit interior net dimensions in millimeters: `width_mm` (span), `depth_mm`, and `ceiling_mm`.
   - Purpose: Locks true physical room scale and verifies doorway/walkway/window topology so a `3430 mm` sofa is never squeezed into a `2800 mm` wall.
2. **Room Image (`room.mode`)**
   - **`furnished_render` (Mode A — Replace Old Furniture)**: Upload an existing interior render or real photo containing old furniture (`original_render_image`). Optionally supply a pre-cleaned `empty_room_image` if already available; otherwise Step 2 generates `01_empty_room.jpg` *after* locking 3D anchors from the original render.
   - **`empty_room` (Mode B — IKEA-Style New Package Staging)**: Upload a clean hard-finished empty room photo (`empty_room_image`).
3. **Product SKUs (`skus` + `packages`)**
   - Clean white-background studio product photos + exact outer dimensions in millimeters (`width`, `depth`, `height`).
   - Supports either **1 single package** (e.g., `PKG_MAIN` -> renders `[无家具]` / `[有家具]`) or **multiple packages** (e.g., `PKG_A`, `PKG_B` -> renders `[无家具空房]` / `[有家具 · A套包]` / `[有家具 · B套包]`).

---

## 2. `scene.json` Full Schema & Example

All file paths inside `scene.json` are resolved relative to the directory containing `scene.json`.

```json
{
  "schema_version": "1.0",
  "scene_id": "case_01_105_vertical_living",
  "title": "105㎡ 竖厅客餐厅 · 双套包锁尺演示",
  "room_type": "living_dining",
  "price_policy": "ZERO_PRICE",
  "room": {
    "mode": "furnished_render",
    "width_mm": 4090,
    "depth_mm": 6930,
    "ceiling_mm": 2940,
    "floorplan_image": "inputs/floorplan.jpg",
    "original_render_image": "inputs/original_render.jpg",
    "empty_room_image": "inputs/empty_room.jpg"
  },
  "calibration": {
    "method": "camera",
    "camera": {
      "pos": [0, -1000, 1350],
      "target": [-60, 4000, 1550],
      "fov_h_deg": 68.0
    },
    "scale_card_xy": [200, 3200],
    "spatial_note": "The main sofa MUST run longitudinally parallel along the RIGHT floor-to-ceiling window facing LEFT toward the left vertical-slat TV and fireplace wall — NEVER rotate the sofa horizontally facing the camera and NEVER block the rear dining zone! Place the coffee table between the sofa and left TV console, and place the 1-table-4-chairs dining set strictly in the rear dining alcove directly beneath the round pendant lamp.",
    "slots": {
      "sofa": {
        "center_xy": [1420, 5400],
        "yaw_deg": -90.0,
        "color": [34, 197, 94],
        "label": "SOFA"
      },
      "coffee_table": {
        "center_xy": [-280, 5100],
        "yaw_deg": -90.0,
        "color": [59, 130, 246],
        "label": "COFFEE_TABLE"
      },
      "dining_set": {
        "center_xy": [40, 9000],
        "yaw_deg": 0.0,
        "color": [245, 158, 11],
        "label": "DINING_1T4C"
      }
    }
  },
  "skus": {
    "KUKA_SOFA_KZ_1070B": {
      "sku_id": "KUKA_SOFA_KZ_1070B",
      "brand": "顾家家居",
      "model": "KZ.1070B",
      "category": "sofa",
      "material": "精选皮艺 / 软包",
      "color": "草灰绿",
      "dimensions_mm": { "width": 2910, "depth": 990, "height": 930 },
      "image": "inputs/skus/KUKA_SOFA_KZ_1070B.jpg"
    }
  },
  "packages": [
    {
      "package_id": "PKG_A",
      "name": "A套包 · 自然原木整搭",
      "selections": {
        "sofa": "KUKA_SOFA_KZ_1070B",
        "coffee_table": "DESHANG_COFFEE_TABLE_E2_Y5_88DC",
        "dining_set": "DESHANG_DINING_SET_C2_6621_9682"
      },
      "pre_rendered_image": "outputs/rendered_pkg_a.jpg"
    }
  ]
}
```

### Supported Slot Types & Built-in Physical Allowances
- `sofa` (Green `[34, 197, 94]`): Uses exact `width × depth × height` mm.
- `coffee_table` (Blue `[59, 130, 246]`): Automatically checks center-to-center clearance (`≥ 950 mm` from sofa center when calibrated via `uv_anchors`).
- `dining_set` (Amber `[245, 158, 11]`): Automatically expands 3D box depth by `+450 mm` (`d_box = depth + 450`) for 4-chair pull-out seating clearance and enforces strict `1 table + 4 chairs (2+2 on long sides, 0 on narrow ends)` prompt locking.
- `master_bed` / `second_bed` (Green `[34, 197, 94]`): Supports wall-flush anchoring (`wall_back_x` with `orient: "+X"` or `"-X"`, or `wall_back_y` with `orient: "-Y"`), so beds of different depths (`2050 mm` vs `2280 mm`) always keep their headboards flush against the target wall!
- `nightstand_near` / `nightstand_far` (Purple `[168, 85, 247]`): Linked to the `"nightstand"` selection key; automatically shifts laterally along the bed's headboard wall by `bed_width/2 + nightstand_width/2 + 60 mm` whenever a narrower (`1500 mm`) or wider (`1800 mm`) bed is swapped in.

---

## 3. Three Camera Calibration Modes

World coordinates are always in **millimeters (mm)**:
- `X`: Horizontal right (`0` at camera optical axis or room center)
- `Y`: Depth forward away from camera
- `Z`: Vertical height upward (`Z = 0` is the finished floor plane)

### Mode 3.1 — Explicit Pinhole Camera (`"method": "camera"`)
Provide `camera: { "pos": [x, y, z], "target": [tx, ty, tz], "fov_h_deg": 68.0 }` directly. Best for pre-calibrated room templates.

### Mode 3.2 — 4-Point Ground Homography Decomposition (`"method": "ground_homography_4pt"`)
Mark 4 visible floor corners or floor tile intersections on the room image (in normalized `[u_pct, v_pct]` from `0` to `100`) and their real millimeter floor coordinates `[x_mm, y_mm]`:
```json
"calibration": {
  "method": "ground_homography_4pt",
  "fov_h_deg_hint": 68.0,
  "ground_correspondences": [
    { "uv_pct": [22.5, 88.0], "xy_mm": [-1800, 1800] },
    { "uv_pct": [78.0, 88.0], "xy_mm": [1800, 1800] },
    { "uv_pct": [68.5, 62.0], "xy_mm": [1800, 5200] },
    { "uv_pct": [31.0, 62.0], "xy_mm": [-1800, 5200] }
  ],
  "spatial_note": "...",
  "slots": { ... }
}
```
`relocate_and_guide_3d.py` computes the exact 2D-to-ground homography $H$ and fits the optimal 3D pinhole camera `(pos, target, fov_h_deg)` minimizing pixel reprojection error across the floor plane, while also supporting direct UV anchor back-projection.

### Mode 3.3 — Anchor Survey Back-Projection (`"method": "uv_anchors"`)
Fastest workflow when uploading a new furnished render + floorplan: inspect where each main piece sits on the floor in the original render (`floor_uv_pct: [u_pct, v_pct]`) and which way it faces (`CAMERA | LEFT | RIGHT | BACK | FRONT_LEFT | FRONT_RIGHT`, or `headboard_wall: "LEFT" | "RIGHT" | "BACK"` for bedrooms):
```json
"calibration": {
  "method": "uv_anchors",
  "spatial_note": "Sofa along RIGHT window facing LEFT toward TV wall; 1-table-4-chairs dining set in rear alcove.",
  "anchors": {
    "sofa": { "floor_uv_pct": [68.0, 73.0], "facing": "LEFT" },
    "coffee_table": { "floor_uv_pct": [46.0, 75.0], "facing": "LEFT" },
    "dining_set": { "floor_uv_pct": [50.5, 60.5], "facing": "BACK" }
  }
}
```

---

## 4. SKU Pre-Flight Anti-Pitfall Rules & Cleanup Prompts

Real-world supplier catalogs frequently break 3D bounding-box accuracy due to 4 common defects:
1. **Multi-thumbnail catalog collages**: Main sofa image surrounded by small color swatches, corner dimension line drawings, or model text. (`inspect_inputs.py` detects separated non-white border/corner blobs).
2. **Bed photo includes attached nightstands**: Causes the model to squeeze `bed + 2 nightstands` inside the `1800 mm` bed-only green box, resulting in a tiny single bed plus duplicate nightstands!
3. **Bare bed frame without mattress**: Renders an unlivable wooden/slatted skeleton unless paired with neat neutral bedding.
4. **Electric recliner shown with footrest extended**: Depth dimension is closed (`980 mm`), so the prompt must explicitly lock closed/retracted state.

**Standard Studio Isolation Prompt (if `inspect_inputs.py` flags a dirty SKU image):**
> Isolate ONLY the single main furniture piece (`<brand> <model>`) centered on a pure `#FFFFFF` studio background with soft natural floor contact shadow only. Completely remove all side nightstands, coffee tables, throw props, corner thumbnails, color swatches, text watermarks, and dimension lines. Keep upholstery color, stitching, and leg geometry 100% faithful to the original product.

---

## 5. Privacy & Desensitization Rules

When preparing open or client-facing packages:
- Crop out architectural title blocks, company logos, project/compound names, and designer signature bars from floorplans.
- Strip all EXIF / XMP / IPTC metadata (`relocate_and_guide_3d.py` and `sanitize_examples.py` write clean metadata-free RGB buffers).
- Omit internal wholesale costs, profit formulas, and currency symbols (`¥` / `$`) unless the user explicitly opts into retail pricing.
