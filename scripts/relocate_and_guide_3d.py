#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
Step 2: Joint Floorplan + Original Render 3D Relocation & Millimeter Wireframe Engine (`relocate_and_guide_3d.py`).

Enforces "Anchor Before Erase":
1. Resolves 3D pinhole camera & furniture wall/orientation anchors FIRST against the original furnished render
   (via explicit `camera`, 4-point `ground_homography_4pt`, or `uv_anchors`).
2. Prepares `01_empty_room.jpg` (uses provided clean empty plate with EXIF stripped, or invokes the configured
   provider / zero-key handoff pack to erase movable furniture from `original_render_image`).
3. Projects exact 8-vertex millimeter 3D bounding boxes + 300x300mm floor scale square for each package
   (`02_3d_guide_<pkg>.jpg`) and outputs a side-by-side verification board (`02_dual_check_<pkg>.jpg`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core_3d import (  # noqa: E402
    render_3d_wireframe_guide,
    render_dual_check_board,
    resolve_scene_calibration,
    save_clean_jpeg,
)
from providers import get_provider  # noqa: E402

ERASE_FURNITURE_PROMPT = (
    "Architectural empty-room restoration plate:\n"
    "- Input Image 1 is an existing furnished interior photograph/render.\n"
    "- Keep the exact camera lens perspective, walls, moldings, windows, curtains, built-in wardrobes/cabinets, "
    "ceiling lights, wood/tile floor texture, and daylight shadows 100% identical.\n"
    "- Completely erase ONLY movable loose furniture (sofa, coffee table, loose area rug, dining table, dining chairs, "
    "loose bed, nightstands, throw pillows, tabletop props) and seamlessly reconstruct the continuous floor and baseboard behind them.\n"
    "- Output a 100% clean, realistic empty hard-finished room photograph at the exact same camera framing."
)


def main() -> int:
    ap = argparse.ArgumentParser(description="Solve 3D millimeter anchors and render backstage wireframe guides.")
    ap.add_argument("--scene", required=True, help="Path to scene.json")
    ap.add_argument("--out-dir", required=True, help="Working directory for empty plate & 3D guides")
    ap.add_argument("--provider", default="auto", help="Provider for auto empty-room erasure if needed (default: auto)")
    ap.add_argument("--config", help="Optional path to provider config.json")
    args = ap.parse_args()

    scene_path = Path(args.scene).resolve()
    base_dir = scene_path.parent
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    room = scene["room"]
    orig_p = (base_dir / room["original_render_image"]).resolve() if room.get("original_render_image") else None
    empty_src_p = (base_dir / room["empty_room_image"]).resolve() if room.get("empty_room_image") else None

    anchor_ref_p = orig_p if (orig_p and orig_p.is_file()) else empty_src_p
    if not anchor_ref_p or not anchor_ref_p.is_file():
        print("[ERROR] Neither original_render_image nor empty_room_image exists.", file=sys.stderr)
        return 2

    # 1. ANCHOR FIRST: lock 3D camera & slots from the reference image dimensions before any erasure
    with Image.open(anchor_ref_p) as ref_im:
        ref_im_t = ImageOps.exif_transpose(ref_im)
        img_w, img_h = ref_im_t.size

    resolved_calib = resolve_scene_calibration(scene, img_w, img_h)
    calib_out = out_dir / "00_resolved_calibration.json"
    calib_out.write_text(json.dumps(resolved_calib, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Prepare clean `01_empty_room.jpg`
    work_empty_p = out_dir / "01_empty_room.jpg"
    empty_status = "existing_empty_plate"
    if empty_src_p and empty_src_p.is_file():
        with Image.open(empty_src_p) as emp_im:
            save_clean_jpeg(emp_im, work_empty_p, quality=93)
    elif not work_empty_p.is_file():
        # Auto-erase movable furniture via selected provider (or zero-key handoff)
        prov = get_provider(args.provider, Path(args.config) if args.config else None)
        aspect = "16:9" if (img_w / max(img_h, 1)) >= 1.55 else "4:3"
        res = prov.generate(
            ERASE_FURNITURE_PROMPT,
            [anchor_ref_p],
            work_empty_p,
            task_id="01_erase_empty_room",
            aspect_ratio=aspect,
            handoff_dir=out_dir / "handoff_01_erase_empty_room",
            metadata={"step": "erase_movable_furniture", "source": str(anchor_ref_p)},
        )
        empty_status = res["status"]
        if res["status"] == "handoff_ready":
            # Use original image temporarily ONLY as background canvas so 3D wireframe pre-check board can still be inspected immediately!
            with Image.open(anchor_ref_p) as tmp_bg:
                 guide_bg_p = out_dir / "01_anchor_reference_canvas.jpg"
                 save_clean_jpeg(tmp_bg, guide_bg_p, quality=90)
            print(
                f"[HANDOFF] Empty room erasure bundle written to {res['handoff_dir']}. "
                f"Generate `{work_empty_p}` first, then re-run Step 2/3."
            )
    else:
        empty_status = "cached_work_empty_plate"

    guide_canvas_p = work_empty_p if work_empty_p.is_file() else (out_dir / "01_anchor_reference_canvas.jpg")

    # 3. Render 8-vertex millimeter 3D wireframe guides + Dual-Panel Pre-Check Boards for all packages
    skus_db = scene["skus"]
    packages = scene["packages"]
    room_span_txt = f"{room['width_mm']}x{room['depth_mm']}x{room.get('ceiling_mm', 2850)}mm"

    guides_summary = []
    for pkg in packages:
        pid = pkg["package_id"]
        pid_slug = pid.lower()
        sels = pkg["selections"]
        skus_by_slot = {slot: skus_db[sid] for slot, sid in sels.items() if sid in skus_db}

        guide_p = out_dir / f"02_3d_guide_{pid_slug}.jpg"
        box_meta = render_3d_wireframe_guide(guide_canvas_p, resolved_calib, skus_by_slot, guide_p)

        dual_p = out_dir / f"02_dual_check_{pid_slug}.jpg"
        note_short = resolved_calib.get("spatial_note") or "Verify 3D boxes match original furniture zone & wall orientation."
        render_dual_check_board(
            anchor_ref_p,
            guide_p,
            title=f"{scene.get('title', scene.get('scene_id'))} · {pkg.get('name', pid)} ({room_span_txt})",
            subtitle=note_short,
            out_board_path=dual_p,
        )
        guides_summary.append({
            "package_id": pid,
            "guide_image": str(guide_p),
            "dual_check_image": str(dual_p),
            "projected_boxes": box_meta["boxes"],
        })

    summary = {
        "scene_id": scene.get("scene_id"),
        "calibration_method": resolved_calib["method"],
        "homography_reprojection_rmse_px": resolved_calib.get("homography_reprojection_rmse_px"),
        "empty_room_status": empty_status,
        "empty_room_image": str(work_empty_p) if work_empty_p.is_file() else None,
        "packages": guides_summary,
    }
    (out_dir / "02_guides_manifest.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    rmse_info = (
        f" | homography_rmse={resolved_calib['homography_reprojection_rmse_px']}px"
        if "homography_reprojection_rmse_px" in resolved_calib
        else ""
    )
    print(
        f"[SPACE CARD 3D Guide: OK] method={resolved_calib['method']}{rmse_info} | "
        f"empty={empty_status} | packages_guided={len(guides_summary)} -> {out_dir}"
    )
    for g in guides_summary:
        print(f"  - [{g['package_id']}] guide={Path(g['guide_image']).name} | dual_check={Path(g['dual_check_image']).name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
