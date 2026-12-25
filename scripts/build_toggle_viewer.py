#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=10.0.0"]
# ///
"""
Step 5: Lightweight Button-Toggle HTML Viewer Generator (`build_toggle_viewer.py`).

Design Contract:
- Strictly button-based direct in-place switching (`[无家具空房]` / `[有家具 · A套包]` / `[有家具 · B套包]`,
  or `[无家具]` / `[有家具]` when only 1 package is configured).
- Intentionally NO drag/split slider (`<input type="range">` or drag divider is prohibited).
- Zero external CDN dependencies, zero price fields, CJK typesetting compliant (`measure-cjk` zero error / zero warn).
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import os
import sys
from pathlib import Path
from typing import Any

from PIL import Image

SLOT_CN_NAMES: dict[str, str] = {
    "sofa": "主沙发",
    "coffee_table": "茶几",
    "dining_set": "一桌四椅餐桌组",
    "master_bed": "主卧软床",
    "second_bed": "次卧软床",
    "bed": "软床",
    "nightstand": "配套床头柜（×2）",
}

ROOM_TYPE_CN: dict[str, str] = {
    "living_dining": "客餐厅空间",
    "master_bedroom": "主卧空间",
    "second_bedroom": "次卧空间",
    "bedroom": "卧室空间",
}


def _img_src(target_p: Path, html_dir: Path, embed_base64: bool, max_w: int = 1920) -> str:
    if not embed_base64:
        rel = os.path.relpath(target_p, html_dir).replace("\\", "/")
        return rel
    with Image.open(target_p) as im:
        rgb = im.convert("RGB")
        if rgb.width > max_w:
            nh = int(round(max_w * rgb.height / max(rgb.width, 1)))
            rgb = rgb.resize((max_w, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="WEBP", quality=84)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_html(
    scene: dict[str, Any],
    base_dir: Path,
    work_dir: Path,
    out_html_path: Path,
    embed_base64: bool = False,
) -> Path:
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    html_dir = out_html_path.parent

    empty_p = work_dir / "01_empty_room.jpg"
    if not empty_p.is_file() and (scene.get("room") or {}).get("empty_room_image"):
        empty_p = (base_dir / scene["room"]["empty_room_image"]).resolve()
    if not empty_p.is_file():
        raise FileNotFoundError(f"Empty room image not found: {empty_p}")

    packages = scene["packages"]
    skus_db = scene["skus"]
    single_mode = len(packages) == 1

    views: list[dict[str, Any]] = [
        {
            "id": "empty",
            "btn_label": "无家具" if single_mode else "无家具空房",
            "badge": "精装空房基准底图 · 零活动家具",
            "src": _img_src(empty_p, html_dir, embed_base64),
            "items": [],
        }
    ]

    for idx, pkg in enumerate(packages, start=1):
        pid = pkg["package_id"]
        pid_slug = pid.lower()
        cand_work = work_dir / "outputs" / f"rendered_{pid_slug}.jpg"
        pre_rel = pkg.get("pre_rendered_image")
        cand_pre = (base_dir / pre_rel).resolve() if pre_rel else None

        img_p = cand_work if cand_work.is_file() else cand_pre
        if not img_p or not img_p.is_file():
            continue

        pkg_name = pkg.get("name") or pid
        btn_lbl = "有家具" if single_mode else f"有家具 · {pkg_name.split('·')[0].strip()}"

        items = []
        for slot_k, sid in (pkg.get("selections") or {}).items():
            sku = skus_db.get(sid)
            if not sku:
                continue
            sku_img_p = (base_dir / sku["image"]).resolve()
            dims = sku["dimensions_mm"]
            items.append({
                "slot_label": SLOT_CN_NAMES.get(slot_k, slot_k),
                "brand": sku.get("brand", ""),
                "model": sku.get("model", sid),
                "material": sku.get("material", ""),
                "color": sku.get("color", ""),
                "dims_text": f"{dims['width']} × {dims['depth']} × {dims['height']} mm",
                "thumb": _img_src(sku_img_p, html_dir, embed_base64, max_w=480) if sku_img_p.is_file() else "",
            })

        views.append({
            "id": f"pkg_{idx}",
            "package_id": pid,
            "btn_label": btn_lbl,
            "badge": f"三维毫米锁尺实景 · {pkg_name}",
            "src": _img_src(img_p, html_dir, embed_base64),
            "items": items,
        })

    room = scene.get("room") or {}
    room_type_cn = ROOM_TYPE_CN.get(scene.get("room_type", ""), "室内空间")
    span_str = f"净开间 {room.get('width_mm')} × 进深 {room.get('depth_mm')} mm（层高 {room.get('ceiling_mm', 2850)} mm）"
    title_str = scene.get("title") or scene.get("scene_id") or "SPACE CARD 实景预览"

    fp_rel = room.get("floorplan_image")
    fp_p = (base_dir / fp_rel).resolve() if fp_rel else None
    fp_src = _img_src(fp_p, html_dir, embed_base64, max_w=960) if (fp_p and fp_p.is_file()) else ""

    default_idx = 1 if len(views) > 1 else 0
    views_json = json.dumps(views, ensure_ascii=False)

    buttons_html = []
    for idx, vw in enumerate(views):
        active_cls = " is-active" if idx == default_idx else ""
        pressed = "true" if idx == default_idx else "false"
        buttons_html.append(
            f'<button type="button" class="toggle-btn{active_cls}" data-idx="{idx}" '
            f'aria-pressed="{pressed}">{html.escape(vw["btn_label"])}</button>'
        )

    stage_imgs_html = []
    for idx, vw in enumerate(views):
        active_cls = " is-visible" if idx == default_idx else ""
        stage_imgs_html.append(
            f'<img class="stage-layer{active_cls}" data-idx="{idx}" '
            f'src="{html.escape(vw["src"])}" alt="{html.escape(vw["badge"])}" decoding="async" />'
        )

    fp_card_html = ""
    if fp_src:
        fp_card_html = f"""
      <aside class="plan-card" aria-label="户型平面参考">
        <div class="card-head">
          <h2 class="section-title">户型平面与物理尺度</h2>
          <span class="meta-pill">{html.escape(room_type_cn)}</span>
        </div>
        <div class="plan-frame">
          <img src="{html.escape(fp_src)}" alt="脱敏户型平面图" loading="lazy" />
        </div>
        <p class="plan-caption measure-prose">空间物理净尺寸：{html.escape(span_str)}。后台已按原厂毫米外径完成三维透视锁尺投影，前台成片零辅助线残留。</p>
      </aside>"""

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title_str)} — SPACE CARD</title>
  <style>
    @layer measure;
    @layer measure {{
      :where(:lang(zh)) {{
        line-break: strict;
        font-synthesis-style: none;
        text-emphasis-position: under right;
      }}
      :where(:lang(zh)) :where(p, li) {{
        line-height: 1.75;
      }}
      :where(:lang(zh)) :where(h1, h2, h3) {{
        line-height: 1.35;
      }}
      .measure-prose {{
        max-width: 36em;
      }}
      @supports (text-autospace: normal) {{
        :where(:lang(zh)) {{ text-autospace: normal; }}
      }}
    }}

    :root {{
      --bg-page: #F5F4EF;
      --bg-surface: #FFFFFF;
      --bg-studio: #F2F1EC;
      --ink-primary: #18181B;
      --ink-secondary: #52525B;
      --ink-muted: #71717A;
      --line-soft: #E4E2DA;
      --accent-dark: #18181B;
      --accent-on-dark: #FAFAF9;
      --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      background: var(--bg-page);
      color: var(--ink-primary);
      font-family: var(--font-sans);
      font-size: 15px;
      line-height: 1.7;
      -webkit-font-smoothing: antialiased;
    }}

    .shell {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 24px 20px 56px;
    }}

    .topbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--line-soft);
      margin-bottom: 20px;
    }}

    .brand-eyebrow {{
      font-size: 12px;
      color: var(--ink-muted);
      letter-spacing: 0.06em;
      display: block;
      margin-bottom: 4px;
    }}

    .page-title {{
      font-size: 22px;
      font-weight: 600;
      color: var(--ink-primary);
    }}

    .room-span {{
      font-size: 14px;
      color: var(--ink-secondary);
      margin-top: 4px;
    }}

    .toggle-group {{
      display: inline-flex;
      flex-wrap: wrap;
      gap: 6px;
      background: #EAE8E0;
      padding: 5px;
      border-radius: 10px;
    }}

    .toggle-btn {{
      appearance: none;
      border: 0;
      background: transparent;
      color: var(--ink-secondary);
      font-family: inherit;
      font-size: 14px;
      font-weight: 500;
      padding: 9px 18px;
      border-radius: 7px;
      cursor: pointer;
      transition: background-color 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
    }}

    .toggle-btn:hover {{
      color: var(--ink-primary);
    }}

    .toggle-btn.is-active {{
      background: var(--accent-dark);
      color: var(--accent-on-dark);
      box-shadow: 0 2px 8px rgba(24, 24, 27, 0.16);
    }}

    .stage-card {{
      background: var(--bg-surface);
      border: 1px solid var(--line-soft);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: 0 8px 28px rgba(24, 24, 27, 0.05);
    }}

    .stage-viewport {{
      position: relative;
      width: 100%;
      aspect-ratio: 16 / 9;
      background: #E7E5DD;
      overflow: hidden;
    }}

    .stage-layer {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.18s ease;
    }}

    .stage-layer.is-visible {{
      opacity: 1;
      pointer-events: auto;
    }}

    .stage-footer {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 18px;
      border-top: 1px solid var(--line-soft);
      background: var(--bg-surface);
      font-size: 14px;
      color: var(--ink-secondary);
    }}

    .kbd-hint {{
      font-size: 13px;
      color: var(--ink-muted);
    }}

    .bottom-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 20px;
      margin-top: 22px;
    }}

    @media (min-width: 980px) {{
      .bottom-grid.has-plan {{
        grid-template-columns: minmax(0, 1.85fr) minmax(300px, 1fr);
      }}
    }}

    .spec-card, .plan-card {{
      background: var(--bg-surface);
      border: 1px solid var(--line-soft);
      border-radius: 14px;
      padding: 20px;
    }}

    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
    }}

    .section-title {{
      font-size: 17px;
      font-weight: 600;
    }}

    .meta-pill {{
      font-size: 13px;
      color: var(--ink-secondary);
      background: var(--bg-studio);
      padding: 4px 10px;
      border-radius: 999px;
    }}

    .sku-list {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 14px;
    }}

    .sku-item {{
      display: flex;
      gap: 14px;
      padding: 12px;
      border: 1px solid var(--line-soft);
      border-radius: 10px;
      background: #FCFBF9;
    }}

    .sku-thumb-box {{
      flex: 0 0 84px;
      width: 84px;
      height: 68px;
      border-radius: 8px;
      background: var(--bg-studio);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 6px;
      overflow: hidden;
    }}

    .sku-thumb-box img {{
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      mix-blend-mode: multiply;
    }}

    .sku-meta {{
      min-width: 0;
      flex: 1;
    }}

    .sku-slot {{
      font-size: 12px;
      color: var(--ink-muted);
    }}

    .sku-name {{
      font-size: 15px;
      font-weight: 600;
      color: var(--ink-primary);
      margin-top: 2px;
    }}

    .sku-dims {{
      font-size: 13px;
      color: var(--ink-secondary);
      margin-top: 3px;
    }}

    .empty-note {{
      padding: 24px 16px;
      color: var(--ink-secondary);
      background: var(--bg-studio);
      border-radius: 10px;
      font-size: 14px;
    }}

    .plan-frame {{
      background: var(--bg-studio);
      border-radius: 10px;
      padding: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      margin-bottom: 12px;
    }}

    .plan-frame img {{
      max-width: 100%;
      max-height: 290px;
      object-fit: contain;
      border-radius: 6px;
    }}

    .plan-caption {{
      font-size: 14px;
      color: var(--ink-secondary);
    }}
  </style>
</head>
<body>
  <main class="shell">
    <header class="topbar">
      <div>
        <span class="brand-eyebrow">SPACE CARD · 空间标尺三维毫米锁尺预览</span>
        <h1 class="page-title">{html.escape(title_str)}</h1>
        <p class="room-span">{html.escape(room_type_cn)} · {html.escape(span_str)}</p>
      </div>
      <div class="toggle-group" role="group" aria-label="无家具与有家具方案切换">
        {"".join(buttons_html)}
      </div>
    </header>

    <section class="stage-card" aria-label="同机位实景对比视窗">
      <div class="stage-viewport">
        {"".join(stage_imgs_html)}
      </div>
      <div class="stage-footer">
        <span id="activeBadge">{html.escape(views[default_idx]["badge"])}</span>
        <span class="kbd-hint">点击右上按钮或按数字键 0 / 1 / 2 直接同机位切换</span>
      </div>
    </section>

    <section class="bottom-grid{' has-plan' if fp_src else ''}">
      <div class="spec-card">
        <div class="card-head">
          <h2 class="section-title">当前视图真品毫米配置清单</h2>
          <span class="meta-pill" id="skuCountPill">0 件入户单品</span>
        </div>
        <div id="skuContainer"></div>
      </div>
      {fp_card_html}
    </section>
  </main>

  <script>
    const VIEWS = {views_json};
    const _qView = new URLSearchParams(window.location.search).get("view");
    let activeIdx = (_qView !== null && !Number.isNaN(Number(_qView)) && Number(_qView) >= 0 && Number(_qView) < VIEWS.length)
      ? Number(_qView)
      : {default_idx};

    const btns = Array.from(document.querySelectorAll(".toggle-btn"));
    const layers = Array.from(document.querySelectorAll(".stage-layer"));
    const badgeEl = document.getElementById("activeBadge");
    const countEl = document.getElementById("skuCountPill");
    const containerEl = document.getElementById("skuContainer");

    function esc(str) {{
      const d = document.createElement("div");
      d.textContent = str || "";
      return d.innerHTML;
    }}

    function selectView(idx) {{
      if (idx < 0 || idx >= VIEWS.length) return;
      activeIdx = idx;
      btns.forEach((b, i) => {{
        b.classList.toggle("is-active", i === idx);
        b.setAttribute("aria-pressed", i === idx ? "true" : "false");
      }});
      layers.forEach((im, i) => {{
        im.classList.toggle("is-visible", i === idx);
      }});
      const v = VIEWS[idx];
      badgeEl.textContent = v.badge;
      if (!v.items || v.items.length === 0) {{
        countEl.textContent = "空房基准底图";
        containerEl.innerHTML = '<p class="empty-note measure-prose">当前为无活动家具的精装空房底图。点击上方“有家具”方案按钮，即可在同机位查看按原厂毫米尺寸锁尺落位的真品实景效果。</p>';
        return;
      }}
      countEl.textContent = v.items.length + " 组真品锁尺入户";
      containerEl.innerHTML = '<div class="sku-list">' + v.items.map((it) => {{
        const thumbHtml = it.thumb
          ? '<div class="sku-thumb-box"><img src="' + esc(it.thumb) + '" alt="' + esc(it.brand + " " + it.model) + '" /></div>'
          : '';
        const subMat = [it.color, it.material].filter(Boolean).join(" · ");
        return (
          '<article class="sku-item">' +
            thumbHtml +
            '<div class="sku-meta">' +
              '<div class="sku-slot">' + esc(it.slot_label) + '</div>' +
              '<div class="sku-name">' + esc((it.brand ? it.brand + " " : "") + it.model) + '</div>' +
              '<div class="sku-dims">外径：' + esc(it.dims_text) + '</div>' +
              (subMat ? '<div class="sku-dims">' + esc(subMat) + '</div>' : '') +
            '</div>' +
          '</article>'
        );
      }}).join("") + '</div>';
    }}

    btns.forEach((b) => {{
      b.addEventListener("click", () => selectView(Number(b.dataset.idx)));
    }});

    window.addEventListener("keydown", (e) => {{
      if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
      if (e.key >= "0" && e.key <= "9") {{
        const n = Number(e.key);
        if (n < VIEWS.length) selectView(n);
      }}
    }});

    selectView(activeIdx);
  </script>
</body>
</html>
"""
    out_html_path.write_text(doc, encoding="utf-8")
    return out_html_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build button-toggle 'Empty vs Furnished' HTML previewer (no slider).")
    ap.add_argument("--scene", required=True, help="Path to scene.json")
    ap.add_argument("--work-dir", required=True, help="Work directory containing 01_empty_room.jpg & outputs/")
    ap.add_argument("--out", required=True, help="Output path for preview.html")
    ap.add_argument("--embed-base64", action="store_true", help="Embed WebP images inline as data URIs for single-file sharing")
    args = ap.parse_args()

    scene_path = Path(args.scene).resolve()
    base_dir = scene_path.parent
    work_dir = Path(args.work_dir).resolve()
    out_p = Path(args.out).resolve()

    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    build_html(scene, base_dir, work_dir, out_p, embed_base64=args.embed_base64)
    print(f"[SPACE CARD Viewer: OK] Button-toggle preview written -> {out_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
