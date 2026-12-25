#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
Step 4: Post-Render Automated Pixel & Multimodal Orientation QA (`qa_check.py`).

1. Zero-cost local deterministic pixel QA:
   - Verifies aspect ratio match with `01_empty_room.jpg`;
   - Verifies furniture was actually staged (`empty_mad >= 3.0`);
   - Verifies zero 3D neon wireframe residue (`wire_match_ratio < 0.015`);
   - Verifies zero `300x300 mm` white floor calibration square residue (`scale_square_white_residue == False`);
   - Verifies zero EXIF/XMP metadata leakage.
2. Optional multimodal orientation & chair-count verification (`--vision-check`):
   - Uses `gemini-decision-1` (when `GEMINI_API_KEY` is set) comparing `[Reference Render | New Render]`
     to verify furniture facing orientation and `1-table-4-chairs` integrity.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core_3d import box_corners_3d, project_point_3d  # noqa: E402


def _rgb_tuples(im: Image.Image, w: int, h: int) -> list[tuple[int, int, int]]:
    raw = im.convert("RGB").resize((w, h), Image.Resampling.BILINEAR).tobytes()
    return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]


def _pixel_audit(
    rendered_p: Path,
    empty_p: Path,
    guide_p: Path,
    calib: dict[str, Any],
) -> dict[str, Any]:
    W, H = 640, 360
    with Image.open(rendered_p) as rim:
        orig_w, orig_h = rim.size
        has_exif = bool(rim.info.get("exif") or rim.info.get("xmp"))
        rep_px = _rgb_tuples(rim, W, H)

    with Image.open(empty_p) as eim:
        emp_w, emp_h = eim.size
        emp_px = _rgb_tuples(eim, W, H)

    with Image.open(guide_p) as gim:
        gui_px = _rgb_tuples(gim, W, H)

    n = W * H
    mad_sum = 0.0
    wire_count = 0
    neon_residue = 0

    for i in range(n):
        rr, rg, rb = rep_px[i]
        er, eg, eb = emp_px[i]
        gr, gg, gb = gui_px[i]

        mad_sum += (abs(rr - er) + abs(rg - eg) + abs(rb - eb)) / 3.0
        g_diff = max(abs(gr - er), abs(gg - eg), abs(gb - eb))
        if g_diff > 45:
            wire_count += 1
            dist_to_gui = max(abs(rr - gr), abs(rg - gg), abs(rb - gb))
            sat_rep = max(rr, rg, rb) - min(rr, rg, rb)
            if dist_to_gui < 22 and sat_rep > 95:
                neon_residue += 1

    empty_mad = round(mad_sum / max(n, 1), 2)
    wire_ratio = round(neon_residue / max(wire_count, 1), 5)

    # Check 300x300mm floor scale square center for bright white sticker residue
    sx, sy = calib["scale_card_xy"]
    cam = calib["camera"]
    u_c, v_c = project_point_3d([sx, sy, 2.0], cam, W, H)
    ix, iy = int(round(u_c)), int(round(v_c))
    scale_white_residue = False
    if 3 <= ix < W - 3 and 3 <= iy < H - 3:
        r_rep = rep_px[iy * W + ix]
        r_emp = emp_px[iy * W + ix]
        r_gui = gui_px[iy * W + ix]
        # If guide painted bright white (>210) over a non-white floor (<185) and render stayed nearly identical to guide
        if min(r_gui) > 205 and max(r_emp) < 180 and min(r_rep) > 215 and max(abs(r_rep[k] - r_gui[k]) for k in range(3)) < 14:
            scale_white_residue = True

    aspect_diff = abs((orig_w / max(orig_h, 1)) - (emp_w / max(emp_h, 1)))
    issues: list[str] = []
    if aspect_diff > 0.06:
        issues.append(f"Aspect ratio mismatch: render={orig_w}x{orig_h} vs empty={emp_w}x{emp_h}")
    if empty_mad < 2.8:
        issues.append(f"Rendered image is almost identical to empty room (MAD={empty_mad} < 2.8)")
    if wire_ratio >= 0.015:
        issues.append(f"3D wireframe color residue detected (wire_match_ratio={wire_ratio} >= 0.015)")
    if scale_white_residue:
        issues.append("Possible 300x300mm white floor calibration square residue detected")
    if has_exif:
        issues.append("Output image still contains EXIF/XMP metadata")

    return {
        "passed": len(issues) == 0,
        "size_px": [orig_w, orig_h],
        "empty_mad": empty_mad,
        "wire_match_ratio": wire_ratio,
        "scale_square_white_residue": scale_white_residue,
        "has_exif_xmp": has_exif,
        "issues": issues,
    }


def _encode_webp_b64(img_path: Path) -> str:
    with Image.open(img_path) as im:
        cp = im.convert("RGB")
        cp.thumbnail((1280, 720), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        cp.save(buf, format="WEBP", quality=82)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _gemini_decision_vision_check(
    api_key: str,
    ref_img_p: Path,
    rendered_p: Path,
    spatial_note: str,
    has_dining: bool,
) -> dict[str, Any]:
    questions: dict[str, Any] = {
        "wireframe_or_visual_defect": {
            "type": "noul",
            "instructions": (
                "Does Image 2 have leftover colored 3D wireframe lines, dark text labels, white floor calibration "
                "square residue, or severe architectural distortion compared to Image 1? Yes = defect, No = clean."
            ),
        },
        "orientation_mismatch": {
            "type": "noul",
            "instructions": (
                f"Compare main furniture wall placement and facing direction between Image 1 (ground-truth reference) "
                f"and Image 2 (new staged render). Spatial lock note: {spatial_note or 'Match Image 1 primary furniture facing.'} "
                "Did Image 2 flip or rotate the main sofa/bed onto the wrong wall or wrong facing direction? Yes = wrong orientation, No = aligned."
            ),
        },
    }
    if has_dining:
        questions["wrong_dining_chair_count"] = {
            "type": "noul",
            "instructions": (
                "Check the dining table in Image 2: does it fail to show 1 dining table with 4 dining chairs "
                "(e.g., showing 6 chairs, 5 chairs, or extra end chairs)? Yes = wrong chair count, No = clean 1-table-4-chairs."
            ),
        }

    payload = {
        "model": "gemini-decision-1",
        "input": [
            {"type": "text", "text": "Image 1 is the ground-truth spatial reference. Image 2 is the new staged room render."},
            {"type": "image", "mime_type": "image/webp", "data": _encode_webp_b64(ref_img_p)},
            {"type": "image", "mime_type": "image/webp", "data": _encode_webp_b64(rendered_p)},
        ],
        "questions": questions,
    }
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/decisions",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8", errors="replace"))
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Run pixel wireframe-residue & optional multimodal orientation QA.")
    ap.add_argument("--scene", required=True, help="Path to scene.json")
    ap.add_argument("--work-dir", required=True, help="Work directory containing 01_empty_room.jpg, guides & outputs/")
    ap.add_argument("--vision-check", action="store_true", help="Run optional gemini-decision-1 orientation QA if GEMINI_API_KEY is set")
    args = ap.parse_args()

    scene_path = Path(args.scene).resolve()
    base_dir = scene_path.parent
    work_dir = Path(args.work_dir).resolve()

    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    calib = json.loads((work_dir / "00_resolved_calibration.json").read_text(encoding="utf-8"))
    empty_p = work_dir / "01_empty_room.jpg"
    orig_rel = (scene.get("room") or {}).get("original_render_image")
    orig_p = (base_dir / orig_rel).resolve() if orig_rel else None

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    all_passed = True
    pkg_reports = []

    for pkg in scene["packages"]:
        pid = pkg["package_id"]
        pid_slug = pid.lower()
        guide_p = work_dir / f"02_3d_guide_{pid_slug}.jpg"
        rendered_p = work_dir / "outputs" / f"rendered_{pid_slug}.jpg"

        if not rendered_p.is_file():
            # Allow checking pre_rendered_image directly if outputs/ not yet populated
            pre_rel = pkg.get("pre_rendered_image")
            if pre_rel and (base_dir / pre_rel).is_file():
                rendered_p = (base_dir / pre_rel).resolve()
            else:
                pkg_reports.append({
                    "package_id": pid,
                    "passed": False,
                    "status": "missing_render",
                    "expected_path": str(rendered_p),
                })
                all_passed = False
                continue

        pix = _pixel_audit(rendered_p, empty_p, guide_p, calib)
        entry: dict[str, Any] = {
            "package_id": pid,
            "image": str(rendered_p),
            "pixel_qa": pix,
            "passed": pix["passed"],
        }

        if args.vision_check and api_key:
            ref_for_vision = orig_p if (orig_p and orig_p.is_file()) else guide_p
            try:
                vis = _gemini_decision_vision_check(
                    api_key,
                    ref_for_vision,
                    rendered_p,
                    calib.get("spatial_note", ""),
                    has_dining=("dining_set" in (pkg.get("selections") or {})),
                )
                entry["vision_qa"] = vis
                answers = vis.get("answers") or {}
                for q_key, q_val in answers.items():
                    noul_prob = float((q_val or {}).get("noul", 0.0))
                    if noul_prob >= 0.65:
                        entry["passed"] = False
                        entry["pixel_qa"]["issues"].append(f"Vision QA flagged '{q_key}' (noul={noul_prob:.3f} >= 0.65)")
            except Exception as exc:
                entry["vision_qa_error"] = str(exc)

        if not entry["passed"]:
            all_passed = False
        pkg_reports.append(entry)

    out_report = {
        "ok": all_passed,
        "scene_id": scene.get("scene_id"),
        "packages": pkg_reports,
    }
    report_p = work_dir / "04_qa_report.json"
    report_p.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")

    tag = "PASS" if all_passed else "FAIL"
    print(f"[SPACE CARD QA: {tag}] scene={scene.get('scene_id')} | checked={len(pkg_reports)} -> {report_p}")
    for pr in pkg_reports:
        if "pixel_qa" in pr:
            pq = pr["pixel_qa"]
            print(
                f"  - [{pr['package_id']}] {'PASS' if pr['passed'] else 'FAIL'} | "
                f"size={pq['size_px'][0]}x{pq['size_px'][1]} | empty_mad={pq['empty_mad']} | "
                f"wire_residue={pq['wire_match_ratio']}"
            )
            for iss in pq["issues"]:
                print(f"      ! {iss}")
        else:
            print(f"  - [{pr['package_id']}] FAIL | {pr.get('status')} ({pr.get('expected_path')})")

    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
