#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
Step 3: Multi-Provider Millimeter-Locked Staging Renderer (`render_staging.py`).

Supports:
- Single-set furniture replacement or Package A / Package B multi-package batch staging.
- 5 pluggable backends (`gemini`, `seedream`, `openai`, `openai_compatible`, `handoff`, plus `auto`).
- Dual start-and-end `CRITICAL ORIENTATION LOCK`, strict `1 dining table + 4 matching chairs` rule,
  closed footrest rule for electric recliners, clean hotel bedding rule for beds, and SHA-256 signature caching.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core_3d import save_clean_jpeg  # noqa: E402
from PIL import Image  # noqa: E402
from providers import get_provider  # noqa: E402

SLOT_RENDER_ORDER: list[tuple[str, str]] = [
    ("sofa", "SOFA (green 3D box)"),
    ("coffee_table", "COFFEE_TABLE (blue 3D box)"),
    ("dining_set", "DINING_1T4C (amber 3D box, 1 dining table + EXACTLY 4 matching chairs)"),
    ("master_bed", "MASTER_BED (green 3D box)"),
    ("second_bed", "SECOND_BED (green 3D box)"),
    ("bed", "BED (green 3D box)"),
    ("nightstand", "NIGHTSTAND_1 and NIGHTSTAND_2 (purple 3D boxes flanking the bed)"),
]


def build_locked_staging_prompt(
    calib: dict[str, Any],
    skus_by_slot: dict[str, dict[str, Any]],
    base_dir: Path,
) -> tuple[list[Path], str]:
    """Assemble ordered SKU image paths and the V4 dual-orientation-locked staging prompt."""
    defined_slots = calib.get("slots") or {}
    spatial_note = (calib.get("spatial_note") or "").strip()

    sku_paths: list[Path] = []
    desc_lines: list[str] = []
    img_num = 3  # Image 1 = empty room, Image 2 = 3D wireframe guide

    for slot_k, box_lbl in SLOT_RENDER_ORDER:
        if slot_k == "nightstand":
            if not any(k in defined_slots for k in ("nightstand_near", "nightstand_far", "nightstand")):
                continue
        elif defined_slots and slot_k not in defined_slots:
            continue

        sku = skus_by_slot.get(slot_k)
        if not sku:
            continue

        sku_p = (base_dir / sku["image"]).resolve()
        sku_paths.append(sku_p)
        d = sku["dimensions_mm"]

        extra_rule = ""
        if slot_k == "dining_set":
            extra_rule = (
                " STRICTLY render 1 dining table + EXACTLY 4 matching chairs (2 chairs on one long side and "
                "2 chairs on the opposite long side, ZERO chairs at the two narrow ends — NEVER draw 3, 5, or 6 chairs)."
            )
        elif slot_k in ("master_bed", "second_bed", "bed"):
            extra_rule = (
                " Fit clean hotel-grade neutral mattress & tasteful neutral linen bedding inside the exact headboard "
                "& bed frame (omit any black showroom brand sash or tag strip if present on the reference mattress)."
            )
        elif slot_k == "sofa":
            extra_rule = (
                " If an electric recliner footrest is shown extended in the reference image, render it in its normal "
                f"closed/retracted seating state fitting cleanly within the {d['depth']}mm box depth."
            )

        extra_anchor = f" {sku['visual_prompt_anchor']}" if sku.get("visual_prompt_anchor") else ""
        desc_lines.append(
            f"- Image {img_num} is the EXACT {sku.get('brand', '')} {sku.get('model', sku['sku_id'])} "
            f"({sku.get('material', '')}, {d['width']}x{d['depth']}x{d['height']}mm): place it strictly inside the "
            f"{box_lbl} in Image 2, matching its exact 3D box orientation, silhouette, upholstery color/texture, "
            f"stitching, and leg structure (ignore any extra props in Image {img_num}).{extra_rule}{extra_anchor}"
        )
        img_num += 1

    orient_header = f"- CRITICAL ORIENTATION LOCK: {spatial_note}\n" if spatial_note else ""
    orient_footer = f"\n- DOUBLE-CHECK ORIENTATION BEFORE RENDERING: {spatial_note}" if spatial_note else ""

    prompt = (
        "Photorealistic architectural interior staging with strict physical millimeter scale AND furniture orientation lock:\n"
        + orient_header
        + "- Image 1 is the clean empty room master plate. Keep Image 1's exact camera perspective, walls, floor texture, "
        "windows, curtains, built-in cabinetry, ceiling lighting, and natural sunlight direction 100% unchanged.\n"
        "- Image 2 is ONLY a backstage 3D millimeter bounding-box placement & orientation guide.\n"
        + "\n".join(desc_lines)
        + orient_footer
        + "\n- Add natural floor contact shadows and subtle, tasteful neutral soft-furnishing realism "
        "(a neutral low-pile rug under the coffee table or bed without obscuring furniture legs).\n"
        "- CRITICAL OUTPUT RULE: Output a 100% clean, natural interior photograph based on Image 1 — "
        "COMPLETELY REMOVE all colored 3D wireframe boxes, amber/green/blue/purple lines, dark text label rectangles, "
        "and the white 300x300mm floor calibration square from Image 2 so zero guide marks remain!"
    )
    return sku_paths, prompt


def main() -> int:
    ap = argparse.ArgumentParser(description="Render millimeter-locked room staging across 5 pluggable modes.")
    ap.add_argument("--scene", required=True, help="Path to scene.json")
    ap.add_argument("--work-dir", required=True, help="Work directory created by relocate_and_guide_3d.py")
    ap.add_argument(
        "--provider",
        default="auto",
        help="gemini | seedream | openai | openai_compatible | handoff | auto",
    )
    ap.add_argument("--package", help="Optional single package_id to render (defaults to all packages)")
    ap.add_argument("--config", help="Optional path to provider config.json")
    ap.add_argument(
        "--use-prerendered",
        action="store_true",
        help="Copy scene.json pre_rendered_image when present (fast offline verification of bundled examples)",
    )
    ap.add_argument("--force", action="store_true", help="Ignore existing SHA-256 signature cache and re-render")
    args = ap.parse_args()

    scene_path = Path(args.scene).resolve()
    base_dir = scene_path.parent
    work_dir = Path(args.work_dir).resolve()
    out_renders_dir = work_dir / "outputs"
    out_renders_dir.mkdir(parents=True, exist_ok=True)

    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    calib_path = work_dir / "00_resolved_calibration.json"
    if not calib_path.is_file():
        print("[ERROR] Missing 00_resolved_calibration.json. Run relocate_and_guide_3d.py first.", file=sys.stderr)
        return 2

    calib = json.loads(calib_path.read_text(encoding="utf-8"))
    empty_p = work_dir / "01_empty_room.jpg"
    if not empty_p.is_file():
        print(f"[ERROR] Missing clean empty room plate: {empty_p}", file=sys.stderr)
        return 2

    with Image.open(empty_p) as emp_im:
        aspect = "16:9" if (emp_im.width / max(emp_im.height, 1)) >= 1.55 else "4:3"

    prov = get_provider(args.provider, Path(args.config) if args.config else None)
    avail, avail_reason = prov.is_available()
    if not avail and getattr(prov, "can_use_cli_fallback", lambda: False)():
        avail, avail_reason = True, "gemini-api CLI"
    if not avail:
        print(f"[ERROR] Provider '{prov.name}' is not available: {avail_reason}", file=sys.stderr)
        return 2

    cache_file = work_dir / "03_render_cache.json"
    cache_db: dict[str, str] = {}
    if cache_file.is_file():
        try:
            cache_db = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache_db = {}

    skus_db = scene["skus"]
    packages = [
        p for p in scene["packages"]
        if not args.package or p["package_id"].lower() == args.package.lower()
    ]
    if not packages:
        print(f"[ERROR] No matching package found for '{args.package}'.", file=sys.stderr)
        return 2

    results = []
    for pkg in packages:
        pid = pkg["package_id"]
        pid_slug = pid.lower()
        guide_p = work_dir / f"02_3d_guide_{pid_slug}.jpg"
        if not guide_p.is_file():
            print(f"[ERROR] Missing 3D guide for package '{pid}': {guide_p}", file=sys.stderr)
            return 2

        skus_by_slot = {sl: skus_db[sid] for sl, sid in pkg["selections"].items() if sid in skus_db}
        sku_paths, prompt = build_locked_staging_prompt(calib, skus_by_slot, base_dir)
        ordered_inputs = [empty_p, guide_p, *sku_paths]

        sig_payload = json.dumps({
            "scene_id": scene.get("scene_id"),
            "package_id": pid,
            "selections": pkg["selections"],
            "empty_sha16": hashlib.sha256(empty_p.read_bytes()).hexdigest()[:16],
            "guide_sha16": hashlib.sha256(guide_p.read_bytes()).hexdigest()[:16],
        }, sort_keys=True)
        combo_sig = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:12]

        out_img = out_renders_dir / f"rendered_{pid_slug}.jpg"

        if not args.force and cache_db.get(combo_sig) == str(out_img) and out_img.is_file():
            res = {"package_id": pid, "status": "cached", "signature": combo_sig, "output": str(out_img)}
            results.append(res)
            continue

        pre_rel = pkg.get("pre_rendered_image")
        if args.use_prerendered and pre_rel and (base_dir / pre_rel).is_file():
            with Image.open(base_dir / pre_rel) as pim:
                save_clean_jpeg(pim, out_img, quality=92)
            # Also emit handoff prompt alongside if provider is handoff so both bundle and preview work!
            if prov.name in ("host_builtin", "handoff"):
                prov.generate(
                    prompt,
                    ordered_inputs,
                    out_img,
                    task_id=pid_slug,
                    aspect_ratio=aspect,
                    handoff_dir=work_dir / f"handoff_{pid_slug}",
                    metadata={"package_id": pid, "package_name": pkg.get("name"), "signature": combo_sig},
                )
            cache_db[combo_sig] = str(out_img)
            results.append({
                "package_id": pid,
                "status": "prerendered_copied",
                "provider": prov.name,
                "signature": combo_sig,
                "output": str(out_img),
            })
            continue

        gen_info = prov.generate(
            prompt,
            ordered_inputs,
            out_img,
            task_id=pid_slug,
            aspect_ratio=aspect,
            handoff_dir=work_dir / f"handoff_{pid_slug}",
            metadata={"package_id": pid, "package_name": pkg.get("name"), "signature": combo_sig},
        )
        gen_info["package_id"] = pid
        gen_info["signature"] = combo_sig
        if gen_info.get("status") == "rendered" and out_img.is_file():
            cache_db[combo_sig] = str(out_img)
        results.append(gen_info)

    cache_file.write_text(json.dumps(cache_db, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest_p = work_dir / "03_render_results.json"
    manifest_p.write_text(json.dumps({"provider": prov.name, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[SPACE CARD Render: OK] provider={prov.name} ({avail_reason}) | tasks={len(results)}")
    for r in results:
        loc = r.get("output") or r.get("handoff_dir")
        print(f"  - [{r['package_id']}] status={r['status']} | sig={r['signature']} -> {loc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
