#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
Step 1: Input Contract & Anti-Pitfall Pre-Flight Inspector (`inspect_inputs.py`).

Checks:
1. `scene.json` structural validity, room millimeter dimensions, and image readability.
2. Zero-price desensitization compliance (flags accidental wholesale/retail prices or currency symbols).
3. Single-SKU image hygiene:
   - Border studio whiteness (detects uncleaned lifestyle room backgrounds);
   - Disconnected corner thumbnail / swatch / text-block collages;
   - Suspicious width-to-height aspect mismatches (e.g., bed SKU photo bundled with two side nightstands);
   - Furniture millimeter span vs room net span clearance warnings.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

PRICE_KEY_RE = re.compile(r"(price|cost|margin|profit|cny|usd|rmb)", re.I)
CURRENCY_VAL_RE = re.compile(r"(¥|￥|\$\s*\d|\bRMB\s*\d|\bCNY\s*\d)")


def _scan_price_leaks(obj: Any, path: str = "$") -> list[str]:
    leaks: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "price_policy":
                continue
            sub = f"{path}.{k}"
            if PRICE_KEY_RE.search(str(k)):
                leaks.append(f"Price-related field key '{sub}'")
            leaks.extend(_scan_price_leaks(v, sub))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            leaks.extend(_scan_price_leaks(item, f"{path}[{idx}]"))
    elif isinstance(obj, str):
        if CURRENCY_VAL_RE.search(obj):
            leaks.append(f"Currency symbol/amount in '{path}': {obj[:60]}")
    return leaks


def _analyze_sku_image(img_path: Path, sku: dict[str, Any]) -> dict[str, Any]:
    """Pure-Python downsampled studio background & multi-blob collage check."""
    with Image.open(img_path) as im:
        orig_w, orig_h = im.size
        has_exif = bool(im.info.get("exif") or im.info.get("xmp"))
        gw, gh = 120, 90
        raw_b = im.convert("RGB").resize((gw, gh), Image.Resampling.BILINEAR).tobytes()
        px = [(raw_b[i], raw_b[i + 1], raw_b[i + 2]) for i in range(0, len(raw_b), 3)]

    def is_fg(rgb: tuple[int, int, int]) -> bool:
        r, g, b = rgb
        mx = max(r, g, b)
        mn = min(r, g, b)
        return mx < 242 or (mx - mn) > 14

    # 1. Outer 4% border whiteness ratio + top-margin whiteness (distinguishes tight-cropped white studio SKUs from room scenes)
    border_total = 0
    border_clean = 0
    top_total = 0
    top_clean = 0
    margin_x, margin_y = max(2, gw // 20), max(2, gh // 20)
    for y in range(gh):
        for x in range(gw):
            if y < margin_y:
                top_total += 1
                if not is_fg(px[y * gw + x]):
                    top_clean += 1
            if x < margin_x or x >= gw - margin_x or y < margin_y or y >= gh - margin_y:
                border_total += 1
                if not is_fg(px[y * gw + x]):
                    border_clean += 1
    clean_border_ratio = round(border_clean / max(border_total, 1), 3)
    top_clean_ratio = round(top_clean / max(top_total, 1), 3)

    # 2. Connected components on foreground mask (detect separated catalog swatches / corner text)
    fg_grid = [is_fg(c) for c in px]
    visited = [False] * (gw * gh)
    components: list[tuple[int, int, int, int, int]] = []  # (area, minx, miny, maxx, maxy)

    for idx in range(gw * gh):
        if fg_grid[idx] and not visited[idx]:
            q = deque([idx])
            visited[idx] = True
            area = 0
            minx = maxx = idx % gw
            miny = maxy = idx // gw
            while q:
                cur = q.popleft()
                area += 1
                cx, cy = cur % gw, cur // gw
                minx, maxx = min(minx, cx), max(maxx, cx)
                miny, maxy = min(miny, cy), max(maxy, cy)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < gw and 0 <= ny < gh:
                            nidx = ny * gw + nx
                            if fg_grid[nidx] and not visited[nidx]:
                                visited[nidx] = True
                                q.append(nidx)
            if area >= 14:  # >= ~0.13% of canvas
                components.append((area, minx, miny, maxx, maxy))

    components.sort(reverse=True)
    warnings: list[str] = []

    if min(orig_w, orig_h) < 500:
        warnings.append(f"Low resolution ({orig_w}x{orig_h}px); >= 1200px studio image recommended.")

    if clean_border_ratio < 0.72 and not (top_clean_ratio >= 0.92 and clean_border_ratio >= 0.55):
        warnings.append(
            f"Non-white scene background detected (border clean ratio={clean_border_ratio}). "
            "Isolate product onto pure #FFFFFF studio background before 3D staging."
        )
    elif len(components) >= 2:
        main_area = components[0][0]
        extra_blobs = [c for c in components[1:] if c[0] >= max(18, int(main_area * 0.025))]
        if extra_blobs:
            warnings.append(
                f"Detected {len(extra_blobs)} separated secondary foreground blob(s) on white background "
                "(possible catalog swatches, inset thumbnails, or model text)."
            )

    # 3. Bed aspect check (catch beds photographed together with left/right nightstands)
    cat = (sku.get("category") or "").lower()
    dims = sku.get("dimensions_mm") or {}
    if cat == "bed" and components and float(dims.get("width", 1800)) <= 2050:
        _, minx, miny, maxx, maxy = components[0]
        fg_w_norm = (maxx - minx + 1) / gw
        fg_h_norm = (maxy - miny + 1) / gh
        if fg_h_norm > 0.05 and (fg_w_norm / fg_h_norm) > 2.35:
            warnings.append(
                "Bed foreground silhouette is unusually wide (aspect > 2.35:1); "
                "verify the photo does NOT include attached left/right nightstands."
            )

    return {
        "size_px": [orig_w, orig_h],
        "has_metadata_exif_xmp": has_exif,
        "clean_border_ratio": clean_border_ratio,
        "foreground_components": len(components),
        "warnings": warnings,
    }


def inspect_scene(scene_path: Path) -> dict[str, Any]:
    base_dir = scene_path.resolve().parent
    scene = json.loads(scene_path.read_text(encoding="utf-8"))

    errors: list[str] = []
    warnings: list[str] = []

    room = scene.get("room") or {}
    mode = (room.get("mode") or "furnished_render").strip()
    w_room = int(room.get("width_mm") or 0)
    d_room = int(room.get("depth_mm") or 0)
    h_room = int(room.get("ceiling_mm") or 2850)

    if w_room < 1500 or d_room < 1500:
        errors.append(f"Invalid room millimeter dimensions: width_mm={w_room}, depth_mm={d_room} (must be >= 1500 mm).")

    fp_rel = room.get("floorplan_image")
    orig_rel = room.get("original_render_image")
    empty_rel = room.get("empty_room_image")

    image_checks: dict[str, Any] = {}
    for key, rel in (("floorplan", fp_rel), ("original_render", orig_rel), ("empty_room", empty_rel)):
        if rel:
            p = (base_dir / rel).resolve()
            if not p.is_file():
                errors.append(f"Missing {key} image: {rel}")
            else:
                with Image.open(p) as im:
                    image_checks[key] = {
                        "path": rel,
                        "size_px": list(im.size),
                        "has_exif_xmp": bool(im.info.get("exif") or im.info.get("xmp")),
                    }

    if mode == "furnished_render" and not orig_rel and not empty_rel:
        errors.append("room.mode='furnished_render' requires 'original_render_image'.")
    if mode == "empty_room" and not empty_rel:
        errors.append("room.mode='empty_room' requires 'empty_room_image'.")

    # Zero-price check
    if (scene.get("price_policy") or "ZERO_PRICE").upper().startswith("ZERO"):
        price_leaks = _scan_price_leaks(scene)
        if price_leaks:
            errors.extend(price_leaks)

    # SKUs & Packages
    skus = scene.get("skus") or {}
    packages = scene.get("packages") or []
    if not skus:
        errors.append("No 'skus' defined in scene.json.")
    if not packages:
        errors.append("No 'packages' defined in scene.json (define 1 package for single-set or 2+ for Package A/B).")

    sku_reports: dict[str, Any] = {}
    cleanup_prompts: dict[str, str] = {}
    room_max_span = max(w_room, d_room)

    for sku_id, sku in skus.items():
        dims = sku.get("dimensions_mm") or {}
        sw, sd, sh = int(dims.get("width") or 0), int(dims.get("depth") or 0), int(dims.get("height") or 0)
        if min(sw, sd, sh) < 100 or max(sw, sd, sh) > 5500:
            errors.append(f"SKU '{sku_id}' has out-of-range dimensions_mm: {dims}")
        if room_max_span > 0 and sw > room_max_span - 200:
            warnings.append(
                f"SKU '{sku_id}' width ({sw}mm) nearly exceeds room max span ({room_max_span}mm); check clearance."
            )

        img_rel = sku.get("image")
        if not img_rel or not (base_dir / img_rel).is_file():
            errors.append(f"SKU '{sku_id}' missing image file: {img_rel}")
            continue

        rep = _analyze_sku_image(base_dir / img_rel, sku)
        sku_reports[sku_id] = rep
        if rep["warnings"]:
            for w in rep["warnings"]:
                warnings.append(f"[{sku_id}] {w}")
            cleanup_prompts[sku_id] = (
                f"Isolate ONLY the single main furniture piece ({sku.get('brand', '')} {sku.get('model', sku_id)}, "
                f"{sw}x{sd}x{sh} mm) centered on a pure #FFFFFF studio background with soft floor contact shadow only. "
                "Completely remove all side nightstands, coffee tables, corner thumbnails, color swatches, and text."
            )

    for pkg in packages:
        pid = pkg.get("package_id", "UNKNOWN")
        sels = pkg.get("selections") or {}
        if not sels:
            errors.append(f"Package '{pid}' has empty selections.")
        for slot, sid in sels.items():
            if sid not in skus:
                errors.append(f"Package '{pid}' slot '{slot}' references undefined SKU '{sid}'.")

    return {
        "ok": len(errors) == 0,
        "scene_id": scene.get("scene_id"),
        "room_type": scene.get("room_type"),
        "mode": mode,
        "packages_count": len(packages),
        "skus_count": len(skus),
        "room_images": image_checks,
        "sku_reports": sku_reports,
        "studio_cleanup_prompts": cleanup_prompts,
        "errors": errors,
        "warnings": warnings,
    }


def emit_uv_ruler_grid(room_img_path: Path, out_grid_path: Path) -> Path:
    """Overlay a 10% (u%, v%) percentage coordinate grid on the room reference image for 1-shot uv_anchors survey."""
    with Image.open(room_img_path) as im:
        base = ImageOps.exif_transpose(im).convert("RGBA")
    W, H = base.size
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for pct in range(10, 100, 10):
        x = int(round(W * pct / 100.0))
        y = int(round(H * pct / 100.0))
        col = (250, 204, 21, 175) if pct == 50 else (255, 255, 255, 115)
        dr.line([(x, 0), (x, H)], fill=col, width=2 if pct == 50 else 1)
        dr.line([(0, y), (W, y)], fill=col, width=2 if pct == 50 else 1)
        dr.rectangle([x + 3, 6, x + 46, 24], fill=(15, 23, 42, 195))
        dr.text((x + 6, 9), f"u={pct}%", fill=(255, 255, 255, 255))
        dr.rectangle([6, y + 3, 48, y + 21], fill=(15, 23, 42, 195))
        dr.text((9, y + 6), f"v={pct}%", fill=(255, 255, 255, 255))
    merged = Image.alpha_composite(base, ov).convert("RGB")
    out_grid_path.parent.mkdir(parents=True, exist_ok=True)
    merged.save(out_grid_path, format="JPEG", quality=88, optimize=True)
    return out_grid_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate SPACE CARD scene.json inputs and SKU studio hygiene.")
    ap.add_argument("--scene", required=True, help="Path to scene.json")
    ap.add_argument("--out", help="Optional path to write JSON inspection report")
    ap.add_argument("--emit-uv-grid", help="Optional path to output a 10% UV coordinate ruler overlay on the room image")
    args = ap.parse_args()

    scene_path = Path(args.scene).resolve()
    if not scene_path.is_file():
        print(f"[ERROR] scene.json not found: {scene_path}", file=sys.stderr)
        return 2

    report = inspect_scene(scene_path)
    if args.emit_uv_grid:
        sc_raw = json.loads(scene_path.read_text(encoding="utf-8"))
        rm = sc_raw.get("room") or {}
        ref_rel = rm.get("original_render_image") or rm.get("empty_room_image")
        if ref_rel and (scene_path.parent / ref_rel).is_file():
            gp = emit_uv_ruler_grid(scene_path.parent / ref_rel, Path(args.emit_uv_grid).resolve())
            print(f"[SPACE CARD UV Grid] Wrote 10% UV coordinate overlay -> {gp}")
    if args.out:
        out_p = Path(args.out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    status = "PASS" if report["ok"] else "FAIL"
    print(
        f"[SPACE CARD Inspect: {status}] scene={report['scene_id']} | mode={report['mode']} | "
        f"packages={report['packages_count']} | skus={report['skus_count']} | "
        f"errors={len(report['errors'])} | warnings={len(report['warnings'])}"
    )
    for err in report["errors"]:
        print(f"  [ERROR] {err}")
    for warn in report["warnings"]:
        print(f"  [WARN]  {warn}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
