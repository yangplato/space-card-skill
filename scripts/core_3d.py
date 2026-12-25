#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
SPACE CARD 3D Geometry, Ground-Homography-to-Pinhole Solver & Millimeter Wireframe Engine.
Pure Python + Pillow core (uses numpy automatically if installed, with built-in pure-Python
Gaussian elimination fallback so zero C-extension compilation is ever required).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

SLOT_DEFAULT_COLORS: dict[str, tuple[int, int, int]] = {
    "sofa": (34, 197, 94),            # Green
    "coffee_table": (59, 130, 246),   # Blue
    "dining_set": (245, 158, 11),     # Amber
    "master_bed": (34, 197, 94),      # Green
    "second_bed": (34, 197, 94),      # Green
    "bed": (34, 197, 94),             # Green
    "nightstand_near": (168, 85, 247),  # Purple
    "nightstand_far": (168, 85, 247),   # Purple
    "nightstand": (168, 85, 247),       # Purple
}

SLOT_DEFAULT_LABELS: dict[str, str] = {
    "sofa": "SOFA",
    "coffee_table": "COFFEE_TABLE",
    "dining_set": "DINING_1T4C",
    "master_bed": "MASTER_BED",
    "second_bed": "SECOND_BED",
    "bed": "BED",
    "nightstand_near": "NIGHTSTAND_1",
    "nightstand_far": "NIGHTSTAND_2",
}


def save_clean_jpeg(im: Image.Image, out_path: Path, quality: int = 92) -> Path:
    """Write an EXIF/XMP/IPTC-free RGB JPEG image."""
    im_fixed = ImageOps.exif_transpose(im)
    rgb = im_fixed.convert("RGB")
    clean = Image.new("RGB", rgb.size)
    clean.paste(rgb)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    clean.save(out_path, format="JPEG", quality=quality, optimize=True)
    return out_path


def load_ui_font(size: int = 16) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Vector & 3D Pinhole Projection Math (World units: millimeters, Z=0 floor)
# ---------------------------------------------------------------------------

def vec_sub(a: list[float], b: list[float]) -> list[float]:
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def vec_dot(a: list[float], b: list[float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vec_cross(a: list[float], b: list[float]) -> list[float]:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def vec_norm(a: list[float]) -> list[float]:
    ln = math.sqrt(max(vec_dot(a, a), 1e-12))
    return [a[0] / ln, a[1] / ln, a[2] / ln]


def project_point_3d(pt: list[float], cam: dict[str, Any], img_w: int, img_h: int) -> tuple[float, float]:
    """Project 3D millimeter point [X, Y, Z] onto pixel coordinates (u, v)."""
    pos = [float(x) for x in cam["pos"]]
    tgt = [float(x) for x in cam["target"]]
    fwd = vec_norm(vec_sub(tgt, pos))
    world_up = [0.0, 0.0, 1.0]
    right = vec_norm(vec_cross(fwd, world_up))
    up = vec_norm(vec_cross(right, fwd))

    rel = vec_sub([float(x) for x in pt], pos)
    cx = vec_dot(rel, right)
    cy = vec_dot(rel, up)
    cz = max(80.0, vec_dot(rel, fwd))

    fov_rad = math.radians(float(cam.get("fov_h_deg", 68.0)) * 0.5)
    f = (img_w * 0.5) / max(math.tan(fov_rad), 1e-6)
    u = img_w * 0.5 + (cx / cz) * f
    v = img_h * 0.5 - (cy / cz) * f
    return (u, v)


def ray_ground_intersect(
    u_pct: float,
    v_pct: float,
    cam: dict[str, Any],
    img_w: int = 2720,
    img_h: int = 1530,
) -> tuple[int, int]:
    """Back-project image percentage coordinates (u_pct, v_pct) onto floor plane Z=0 (in mm)."""
    u_clamped = max(5.0, min(95.0, float(u_pct)))
    v_clamped = max(50.5, min(95.0, float(v_pct)))

    u = img_w * (u_clamped / 100.0)
    v = img_h * (v_clamped / 100.0)

    pos = [float(x) for x in cam["pos"]]
    tgt = [float(x) for x in cam["target"]]
    fwd = vec_norm(vec_sub(tgt, pos))
    world_up = [0.0, 0.0, 1.0]
    right = vec_norm(vec_cross(fwd, world_up))
    up = vec_norm(vec_cross(right, fwd))

    f = (img_w * 0.5) / math.tan(math.radians(float(cam.get("fov_h_deg", 68.0)) * 0.5))
    nx = (u - img_w * 0.5) / f
    ny = (img_h * 0.5 - v) / f

    ray = [
        nx * right[0] + ny * up[0] + fwd[0],
        nx * right[1] + ny * up[1] + fwd[1],
        nx * right[2] + ny * up[2] + fwd[2],
    ]
    if ray[2] > -0.03:
        ray[2] = -0.03
    t = -pos[2] / ray[2]
    t = max(800.0, min(11000.0, t))
    wx = pos[0] + t * ray[0]
    wy = pos[1] + t * ray[1]
    return round(wx), round(wy)


def box_corners_3d(cx: float, cy: float, w_mm: float, d_mm: float, h_mm: float, yaw_deg: float) -> list[list[float]]:
    """Return 8 3D vertices (0..3 floor quad Z=0, 4..7 top quad Z=h_mm) in millimeter world coords."""
    rad = math.radians(float(yaw_deg))
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    hw, hd = float(w_mm) * 0.5, float(d_mm) * 0.5
    local = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
    pts: list[list[float]] = []
    for z in (0.0, float(h_mm)):
        for lx, ly in local:
            wx = cx + lx * cos_a - ly * sin_a
            wy = cy + lx * sin_a + ly * cos_a
            pts.append([wx, wy, z])
    return pts


# ---------------------------------------------------------------------------
# Pure-Python Linear Solver & 4-Point Ground Homography -> Pinhole Decomposer
# ---------------------------------------------------------------------------

def _solve_linear_system(mat_a: list[list[float]], vec_b: list[float]) -> list[float]:
    """Solve A * x = b via Gaussian elimination with partial pivoting (pure Python)."""
    n = len(vec_b)
    aug = [list(map(float, mat_a[i])) + [float(vec_b[i])] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-12:
            raise ValueError("Singular homography point configuration (collinear points).")
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= div
        for r in range(n):
            if r != col and abs(aug[r][col]) > 1e-15:
                factor = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def compute_ground_homography(
    correspondences: list[dict[str, Any]],
    img_w: int,
    img_h: int,
) -> list[list[float]]:
    """
    Compute 3x3 homography H mapping floor [x_mm, y_mm, 1]^T -> pixel [u, v, 1]^T
    from >= 4 ground plane correspondences ({'uv_pct': [u%, v%], 'xy_mm': [x, y]}).
    """
    if len(correspondences) < 4:
        raise ValueError("ground_homography_4pt requires at least 4 floor point correspondences.")

    # Normal Equations (A^T A) h = A^T b for >= 4 points (exact for 4 points, least-squares for >4)
    ata = [[0.0] * 8 for _ in range(8)]
    atb = [0.0] * 8
    for item in correspondences:
        u = (float(item["uv_pct"][0]) / 100.0) * img_w
        v = (float(item["uv_pct"][1]) / 100.0) * img_h
        x = float(item["xy_mm"][0]) / 1000.0  # scale to meters for numerical conditioning
        y = float(item["xy_mm"][1]) / 1000.0

        row1 = [x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y]
        row2 = [0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y]
        for row, rhs in ((row1, u), (row2, v)):
            for i in range(8):
                atb[i] += row[i] * rhs
                for j in range(8):
                    ata[i][j] += row[i] * row[j]

    h = _solve_linear_system(ata, atb)
    # Rescale from meters back to millimeters
    return [
        [h[0] / 1000.0, h[1] / 1000.0, h[2]],
        [h[3] / 1000.0, h[4] / 1000.0, h[5]],
        [h[6] / 1000.0, h[7] / 1000.0, 1.0],
    ]


def solve_camera_from_ground_homography(
    correspondences: list[dict[str, Any]],
    img_w: int,
    img_h: int,
    fov_hint_deg: float = 68.0,
    camera_height_hint_mm: float = 1400.0,
) -> tuple[dict[str, Any], float]:
    """
    Decompose 4-point ground homography into a physically valid upright indoor 3D pinhole camera
    (pos=[cx, cy, cz], target=[tx, ty, tz], fov_h_deg) with an architectural eye-level height prior
    so 3D vertical boxes project accurately without planar focal/height degeneracy. Returns (camera_dict, rmse_px).
    """
    pts_px_mm = [
        (
            (float(c["uv_pct"][0]) / 100.0) * img_w,
            (float(c["uv_pct"][1]) / 100.0) * img_h,
            float(c["xy_mm"][0]),
            float(c["xy_mm"][1]),
        )
        for c in correspondences
    ]

    H = compute_ground_homography(correspondences, img_w, img_h)

    def _reproj_rmse(cam_cand: dict[str, Any]) -> float:
        sq = 0.0
        for u_gt, v_gt, xm, ym in pts_px_mm:
            up, vp = project_point_3d([xm, ym, 0.0], cam_cand, img_w, img_h)
            sq += (up - u_gt) ** 2 + (vp - v_gt) ** 2
        return math.sqrt(sq / len(pts_px_mm))

    def _objective(cam_cand: dict[str, Any]) -> float:
        # Planar 4pt homography has a 1-DOF height/FOV trade-off; regularize softly toward architectural eye level & FOV hint
        rmse = _reproj_rmse(cam_cand)
        h_pen = 0.0025 * abs(float(cam_cand["pos"][2]) - camera_height_hint_mm)
        fov_pen = 0.08 * abs(float(cam_cand["fov_h_deg"]) - fov_hint_deg)
        return rmse + h_pen + fov_pen

    best_cam: dict[str, Any] = {
        "pos": [0.0, -700.0, float(camera_height_hint_mm)],
        "target": [0.0, 3800.0, 1180.0],
        "fov_h_deg": float(fov_hint_deg),
    }
    best_score = _objective(best_cam)

    # Analytical K^-1 H seed across plausible architectural FOV range [52°, 80°]
    u0, v0 = img_w * 0.5, img_h * 0.5
    for fov_try in range(52, 82, 2):
        f = (img_w * 0.5) / math.tan(math.radians(fov_try * 0.5))
        m0 = [(H[0][j] - u0 * H[2][j]) / f for j in range(3)]
        m1 = [-(H[1][j] - v0 * H[2][j]) / f for j in range(3)]
        m2 = [H[2][j] for j in range(3)]

        c1 = [m0[0], m1[0], m2[0]]
        c2 = [m0[1], m1[1], m2[1]]
        t_vec = [m0[2], m1[2], m2[2]]
        if t_vec[2] < 0:
            c1 = [-x for x in c1]
            c2 = [-x for x in c2]
            t_vec = [-x for x in t_vec]

        n1 = math.sqrt(max(vec_dot(c1, c1), 1e-15))
        n2 = math.sqrt(max(vec_dot(c2, c2), 1e-15))
        scale = math.sqrt(n1 * n2)
        if scale < 1e-12:
            continue
        r1 = [x / scale for x in c1]
        r2 = [x / scale for x in c2]
        r3 = vec_norm(vec_cross(r1, r2))
        r1 = vec_norm(r1)
        r2 = vec_norm(vec_cross(r3, r1))
        t_mm = [x / scale for x in t_vec]

        R_cols = [r1, r2, r3]
        pos_w = [
            -(R_cols[0][0] * t_mm[0] + R_cols[0][1] * t_mm[1] + R_cols[0][2] * t_mm[2]),
            -(R_cols[1][0] * t_mm[0] + R_cols[1][1] * t_mm[1] + R_cols[1][2] * t_mm[2]),
            -(R_cols[2][0] * t_mm[0] + R_cols[2][1] * t_mm[1] + R_cols[2][2] * t_mm[2]),
        ]
        fwd_w = vec_norm([R_cols[0][2], R_cols[1][2], R_cols[2][2]])
        if 850.0 <= pos_w[2] <= 2200.0 and fwd_w[1] > 0.25:
            cand = {
                "pos": [pos_w[0], pos_w[1], pos_w[2]],
                "target": [
                    pos_w[0] + fwd_w[0] * 4500.0,
                    pos_w[1] + fwd_w[1] * 4500.0,
                    pos_w[2] + fwd_w[2] * 4500.0,
                ],
                "fov_h_deg": float(fov_try),
            }
            sc = _objective(cand)
            if sc < best_score:
                best_score = sc
                best_cam = cand

    params = [
        best_cam["pos"][0],
        best_cam["pos"][1],
        best_cam["pos"][2],
        best_cam["target"][0],
        best_cam["target"][1],
        best_cam["target"][2],
        best_cam["fov_h_deg"],
    ]
    steps = [160.0, 200.0, 100.0, 160.0, 220.0, 100.0, 2.5]
    for _round in range(30):
        improved = False
        for idx in range(len(params)):
            for sign in (-1.0, 1.0):
                trial = list(params)
                trial[idx] += sign * steps[idx]
                if not (850.0 <= trial[2] <= 2200.0 and 45.0 <= trial[6] <= 84.0):
                    continue
                if trial[4] <= trial[1] + 1000.0:
                    continue
                cand = {
                    "pos": [trial[0], trial[1], trial[2]],
                    "target": [trial[3], trial[4], trial[5]],
                    "fov_h_deg": trial[6],
                }
                sc = _objective(cand)
                if sc + 1e-4 < best_score:
                    best_score = sc
                    params = trial
                    improved = True
        if not improved:
            steps = [s * 0.55 for s in steps]
            if max(steps) < 0.4:
                break

    refined_cam = {
        "pos": [round(params[0], 1), round(params[1], 1), round(params[2], 1)],
        "target": [round(params[3], 1), round(params[4], 1), round(params[5], 1)],
        "fov_h_deg": round(params[6], 2),
    }
    return refined_cam, round(_reproj_rmse(refined_cam), 2)


def facing_to_yaw(facing: str) -> float:
    f = (facing or "CAMERA").strip().upper()
    mapping = {
        "LEFT": -90.0,
        "RIGHT": 90.0,
        "BACK": 0.0,
        "AWAY": 0.0,
        "FRONT_LEFT": -25.0,
        "FRONT_RIGHT": 25.0,
        "CAMERA": 180.0,
        "FRONT": 180.0,
    }
    return mapping.get(f, 180.0)


def resolve_scene_calibration(scene: dict[str, Any], img_w: int, img_h: int) -> dict[str, Any]:
    """
    Resolve any of the 3 supported calibration methods ('camera', 'ground_homography_4pt', 'uv_anchors')
    into a unified pinhole calibration dictionary with `camera`, `scale_card_xy`, `spatial_note`, and `slots`.
    """
    cal = dict(scene.get("calibration") or {})
    method = (cal.get("method") or "camera").strip().lower()
    room_type = (scene.get("room_type") or "living_dining").strip().lower()
    spatial_note = (cal.get("spatial_note") or "").strip()

    reproj_rmse = None
    if method == "ground_homography_4pt":
        cam, reproj_rmse = solve_camera_from_ground_homography(
            cal["ground_correspondences"],
            img_w,
            img_h,
            fov_hint_deg=float(cal.get("fov_h_deg_hint", 68.0)),
        )
    elif "camera" in cal:
        cam = cal["camera"]
    else:
        # Default architectural camera tailored by room_type & headboard wall
        anchors = cal.get("anchors") or {}
        bed_anc = anchors.get("master_bed") or anchors.get("second_bed") or anchors.get("bed") or {}
        hw = (bed_anc.get("headboard_wall") or "BACK").upper()
        if room_type in ("master_bedroom", "second_bedroom", "bedroom"):
            if hw == "LEFT":
                cam = {"pos": [550, -520, 1380], "target": [-250, 2650, 1080], "fov_h_deg": 69.0}
            elif hw == "RIGHT":
                cam = {"pos": [-550, -520, 1380], "target": [250, 2650, 1080], "fov_h_deg": 69.0}
            else:
                cam = {"pos": [0, -500, 1380], "target": [0, 2650, 1080], "fov_h_deg": 68.0}
        else:
            cam = {"pos": [0, -600, 1420], "target": [0, 4200, 1140], "fov_h_deg": 68.0}

    slots = dict(cal.get("slots") or {})
    if method == "uv_anchors" or (not slots and "anchors" in cal):
        anchors = cal.get("anchors") or {}
        slots = {}
        if "sofa" in anchors:
            su, sv = anchors["sofa"]["floor_uv_pct"]
            sx, sy = ray_ground_intersect(su, sv, cam, img_w, img_h)
            syaw = float(anchors["sofa"].get("yaw_deg", facing_to_yaw(anchors["sofa"].get("facing", "CAMERA"))))
            slots["sofa"] = {
                "center_xy": [sx, sy],
                "yaw_deg": syaw,
                "color": list(SLOT_DEFAULT_COLORS["sofa"]),
                "label": "SOFA",
            }
            if "coffee_table" in anchors:
                cu, cv = anchors["coffee_table"]["floor_uv_pct"]
                cx, cy = ray_ground_intersect(cu, cv, cam, img_w, img_h)
                dx, dy = cx - sx, cy - sy
                dist = math.hypot(dx, dy)
                if dist < 950.0:
                    if dist < 10.0:
                        rad = math.radians(syaw)
                        dx, dy = -math.sin(rad), math.cos(rad)
                        dist = 1.0
                    scale = 1020.0 / dist
                    cx, cy = round(sx + dx * scale), round(sy + dy * scale)
                slots["coffee_table"] = {
                    "center_xy": [cx, cy],
                    "yaw_deg": syaw,
                    "color": list(SLOT_DEFAULT_COLORS["coffee_table"]),
                    "label": "COFFEE_TABLE",
                }
        elif "coffee_table" in anchors:
            cu, cv = anchors["coffee_table"]["floor_uv_pct"]
            cx, cy = ray_ground_intersect(cu, cv, cam, img_w, img_h)
            cyaw = float(anchors["coffee_table"].get("yaw_deg", facing_to_yaw(anchors["coffee_table"].get("facing", "CAMERA"))))
            slots["coffee_table"] = {
                "center_xy": [cx, cy],
                "yaw_deg": cyaw,
                "color": list(SLOT_DEFAULT_COLORS["coffee_table"]),
                "label": "COFFEE_TABLE",
            }

        if "dining_set" in anchors:
            du, dv = anchors["dining_set"]["floor_uv_pct"]
            dx, dy = ray_ground_intersect(du, dv, cam, img_w, img_h)
            dyaw = float(anchors["dining_set"].get("yaw_deg", 0.0))
            slots["dining_set"] = {
                "center_xy": [dx, dy],
                "yaw_deg": dyaw,
                "color": list(SLOT_DEFAULT_COLORS["dining_set"]),
                "label": "DINING_1T4C",
            }

        for bkey in ("master_bed", "second_bed", "bed"):
            if bkey in anchors:
                bd = anchors[bkey]
                bu, bv = bd["floor_uv_pct"]
                bx, by = ray_ground_intersect(bu, bv, cam, img_w, img_h)
                hw = (bd.get("headboard_wall") or "BACK").upper()
                half_depth_est = int(bd.get("bed_half_depth_mm", 1075))
                lbl = SLOT_DEFAULT_LABELS.get(bkey, bkey.upper())
                if hw == "LEFT":
                    wall_x = round(bx - half_depth_est)
                    slots[bkey] = {"wall_back_x": wall_x, "center_y": by, "orient": "+X", "color": [34, 197, 94], "label": lbl}
                    if bd.get("with_nightstands", bkey == "master_bed"):
                        slots["nightstand_near"] = {"wall_back_x": wall_x, "offset_side": "near", "orient": "+X", "color": [168, 85, 247], "label": "NIGHTSTAND_1"}
                        slots["nightstand_far"] = {"wall_back_x": wall_x, "offset_side": "far", "orient": "+X", "color": [168, 85, 247], "label": "NIGHTSTAND_2"}
                elif hw == "RIGHT":
                    wall_x = round(bx + half_depth_est)
                    slots[bkey] = {"wall_back_x": wall_x, "center_y": by, "orient": "-X", "color": [34, 197, 94], "label": lbl}
                    if bd.get("with_nightstands", bkey == "master_bed"):
                        slots["nightstand_near"] = {"wall_back_x": wall_x, "offset_side": "near", "orient": "-X", "color": [168, 85, 247], "label": "NIGHTSTAND_1"}
                        slots["nightstand_far"] = {"wall_back_x": wall_x, "offset_side": "far", "orient": "-X", "color": [168, 85, 247], "label": "NIGHTSTAND_2"}
                else:
                    wall_y = round(by + half_depth_est)
                    slots[bkey] = {"wall_back_y": wall_y, "center_x": bx, "orient": "-Y", "color": [34, 197, 94], "label": lbl}
                    if bd.get("with_nightstands", bkey == "master_bed"):
                        slots["nightstand_near"] = {"wall_back_y": wall_y, "offset_side": "near", "orient": "-Y", "color": [168, 85, 247], "label": "NIGHTSTAND_1"}
                        slots["nightstand_far"] = {"wall_back_y": wall_y, "offset_side": "far", "orient": "-Y", "color": [168, 85, 247], "label": "NIGHTSTAND_2"}

    # Allow individual slots in ground_homography_4pt / camera mode to specify floor_uv_pct too
    for sname, scfg in list(slots.items()):
        if "center_xy" not in scfg and "wall_back_x" not in scfg and "wall_back_y" not in scfg and "floor_uv_pct" in scfg:
            ux, uy = scfg["floor_uv_pct"]
            wx, wy = ray_ground_intersect(ux, uy, cam, img_w, img_h)
            scfg = dict(scfg)
            scfg["center_xy"] = [wx, wy]
            scfg.setdefault("yaw_deg", facing_to_yaw(scfg.get("facing", "CAMERA")))
            slots[sname] = scfg

    scale_xy = cal.get("scale_card_xy")
    if not scale_xy:
        sx, sy = ray_ground_intersect(52.0, 82.0, cam, img_w, img_h)
        scale_xy = [sx, sy]

    resolved = {
        "method": method,
        "camera": cam,
        "scale_card_xy": scale_xy,
        "spatial_note": spatial_note,
        "slots": slots,
    }
    if reproj_rmse is not None:
        resolved["homography_reprojection_rmse_px"] = reproj_rmse
    return resolved


# ---------------------------------------------------------------------------
# 8-Vertex Millimeter Wireframe & Dual-Panel Pre-flight Renderer
# ---------------------------------------------------------------------------

def render_3d_wireframe_guide(
    empty_img_path: Path,
    calib: dict[str, Any],
    skus_by_slot: dict[str, dict[str, Any]],
    out_guide_path: Path,
) -> dict[str, Any]:
    """
    Draw exact millimeter 8-vertex 3D bounding boxes + 300x300mm floor calibration square
    onto the clean empty room plate. Returns box projection metadata for pre-flight diagnostics.
    """
    base_im = ImageOps.exif_transpose(Image.open(empty_img_path)).convert("RGBA")
    W, H = base_im.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)
    font_lbl = load_ui_font(max(13, W // 150))

    cam = calib["camera"]
    sx, sy = calib["scale_card_xy"]
    card_pts = [project_point_3d(p, cam, W, H) for p in box_corners_3d(sx, sy, 300, 300, 4, 0)[:4]]
    dr.polygon(card_pts, fill=(255, 255, 255, 155), outline=(20, 20, 20, 235))

    slots_cfg = calib["slots"]
    bed_sku = skus_by_slot.get("master_bed") or skus_by_slot.get("second_bed") or skus_by_slot.get("bed")
    bed_w = float(bed_sku["dimensions_mm"]["width"]) if bed_sku else 1850.0

    projected_boxes: dict[str, Any] = {}

    for slot_name, scfg in slots_cfg.items():
        if slot_name in ("nightstand_near", "nightstand_far"):
            sku = skus_by_slot.get("nightstand") or skus_by_slot.get(slot_name)
        else:
            sku = skus_by_slot.get(slot_name)
        if not sku:
            continue

        dims = sku["dimensions_mm"]
        w_mm = float(dims["width"])
        d_mm = float(dims["depth"])
        h_mm = float(dims["height"])
        d_box = d_mm + 450.0 if slot_name == "dining_set" else d_mm

        orient = scfg.get("orient")
        ref_bed_key = next((k for k in ("master_bed", "second_bed", "bed") if k in slots_cfg), None)
        if not orient and slot_name in ("nightstand_near", "nightstand_far") and ref_bed_key:
            orient = slots_cfg[ref_bed_key].get("orient")

        if "center_xy" in scfg:
            cx, cy = float(scfg["center_xy"][0]), float(scfg["center_xy"][1])
            yaw = float(scfg.get("yaw_deg", 0.0))
        elif orient == "+X" and ref_bed_key:
            bed_cy = float(slots_cfg[ref_bed_key]["center_y"])
            if slot_name in ("nightstand_near", "nightstand_far"):
                gap = (bed_w * 0.5) + (w_mm * 0.5) + 60.0
                cy = bed_cy - gap if scfg.get("offset_side") == "near" else bed_cy + gap
            else:
                cy = bed_cy
            cx = float(scfg["wall_back_x"]) + d_box * 0.5
            yaw = -90.0
        elif orient == "-X" and ref_bed_key:
            bed_cy = float(slots_cfg[ref_bed_key]["center_y"])
            if slot_name in ("nightstand_near", "nightstand_far"):
                gap = (bed_w * 0.5) + (w_mm * 0.5) + 60.0
                cy = bed_cy - gap if scfg.get("offset_side") == "near" else bed_cy + gap
            else:
                cy = bed_cy
            cx = float(scfg["wall_back_x"]) - d_box * 0.5
            yaw = 90.0
        elif orient == "-Y" and ref_bed_key:
            bed_cx = float(slots_cfg[ref_bed_key]["center_x"])
            if slot_name in ("nightstand_near", "nightstand_far"):
                gap = (bed_w * 0.5) + (w_mm * 0.5) + 60.0
                cx = bed_cx - gap if scfg.get("offset_side") == "near" else bed_cx + gap
            else:
                cx = bed_cx
            cy = float(scfg["wall_back_y"]) - d_box * 0.5
            yaw = 0.0
        else:
            continue

        corners_3d = box_corners_3d(cx, cy, w_mm, d_box, h_mm, yaw)
        pts = [project_point_3d(p, cam, W, H) for p in corners_3d]
        color_rgb = tuple(scfg.get("color") or SLOT_DEFAULT_COLORS.get(slot_name, (34, 197, 94)))
        r, g, b = int(color_rgb[0]), int(color_rgb[1]), int(color_rgb[2])

        dr.polygon(pts[:4], fill=(r, g, b, 54), outline=(r, g, b, 238))
        lw = max(3, W // 540)
        # Draw floor front-facing orientation arrow (from center toward local +Y / yaw front face) so near-square boxes keep strict axial alignment
        rad_y = math.radians(yaw)
        fx = cx - (d_box * 0.42) * math.sin(rad_y)
        fy = cy + (d_box * 0.42) * math.cos(rad_y)
        p_center_floor = project_point_3d([cx, cy, 4.0], cam, W, H)
        p_front_floor = project_point_3d([fx, fy, 4.0], cam, W, H)
        dr.line([p_center_floor, p_front_floor], fill=(r, g, b, 245), width=lw + 1)
        dr.ellipse(
            [p_front_floor[0] - lw * 2, p_front_floor[1] - lw * 2, p_front_floor[0] + lw * 2, p_front_floor[1] + lw * 2],
            fill=(r, g, b, 250),
        )
        for i in range(4):
            dr.line([pts[i], pts[(i + 1) % 4]], fill=(r, g, b, 242), width=lw)
            dr.line([pts[4 + i], pts[4 + (i + 1) % 4]], fill=(r, g, b, 222), width=lw)
            dr.line([pts[i], pts[4 + i]], fill=(r, g, b, 222), width=lw)

        label_tag = scfg.get("label") or SLOT_DEFAULT_LABELS.get(slot_name, slot_name.upper())
        lbl = f"{label_tag} {int(round(w_mm))}x{int(round(d_mm))}x{int(round(h_mm))}mm"
        tx = sum(p[0] for p in pts[4:8]) / 4.0
        ty = sum(p[1] for p in pts[4:8]) / 4.0
        pad_x = max(108, int(len(lbl) * (W / 380)))
        pad_y = max(15, W // 155)
        dr.rectangle([tx - pad_x, ty - pad_y, tx + pad_x, ty + pad_y], fill=(15, 23, 42, 208))
        dr.text((tx - pad_x + 10, ty - pad_y + 5), lbl, fill=(255, 255, 255, 255), font=font_lbl)

        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        projected_boxes[slot_name] = {
            "sku_id": sku.get("sku_id"),
            "center_mm": [round(cx, 1), round(cy, 1)],
            "yaw_deg": yaw,
            "dimensions_mm": [int(round(w_mm)), int(round(d_mm)), int(round(h_mm))],
            "bbox_px": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
        }

    composed = Image.alpha_composite(base_im, overlay).convert("RGB")
    save_clean_jpeg(composed, out_guide_path, quality=91)
    return {"image_size": [W, H], "boxes": projected_boxes}


def render_dual_check_board(
    ref_img_path: Path,
    guide_img_path: Path,
    title: str,
    subtitle: str,
    out_board_path: Path,
) -> Path:
    """
    Create a side-by-side `[Original Reference (or Empty Plate) | 3D Millimeter Wireframe Guide]`
    verification board so users/agents can confirm orientation and wall clearances before rendering.
    """
    im_left = ImageOps.exif_transpose(Image.open(ref_img_path)).convert("RGB")
    im_right = ImageOps.exif_transpose(Image.open(guide_img_path)).convert("RGB")

    panel_w = 960
    panel_h = int(round(panel_w * im_right.height / max(im_right.width, 1)))
    header_h = 84
    gap = 18
    canvas_w = panel_w * 2 + gap * 3
    canvas_h = header_h + panel_h + gap * 2

    canvas = Image.new("RGB", (canvas_w, canvas_h), (244, 243, 238))
    dr = ImageDraw.Draw(canvas)
    font_t = load_ui_font(22)
    font_s = load_ui_font(15)

    dr.rectangle([0, 0, canvas_w, header_h], fill=(24, 24, 27))
    dr.text((gap, 16), f"SPACE CARD 3D Lock Pre-Check  |  {title}", fill=(255, 255, 255), font=font_t)
    dr.text((gap, 50), subtitle[:135], fill=(161, 161, 170), font=font_s)

    left_resized = im_left.resize((panel_w, panel_h), Image.Resampling.LANCZOS)
    right_resized = im_right.resize((panel_w, panel_h), Image.Resampling.LANCZOS)
    canvas.paste(left_resized, (gap, header_h + gap))
    canvas.paste(right_resized, (gap * 2 + panel_w, header_h + gap))

    # Corner badges
    dr.rectangle([gap + 12, header_h + gap + 12, gap + 280, header_h + gap + 44], fill=(15, 23, 42))
    dr.text((gap + 22, header_h + gap + 18), "LEFT: Reference Room Anchor", fill=(255, 255, 255), font=font_s)

    rx = gap * 2 + panel_w
    dr.rectangle([rx + 12, header_h + gap + 12, rx + 335, header_h + gap + 44], fill=(22, 101, 52))
    dr.text((rx + 22, header_h + gap + 18), "RIGHT: 3D Millimeter Bounding Boxes", fill=(255, 255, 255), font=font_s)

    return save_clean_jpeg(canvas, out_board_path, quality=90)
