# SPACE CARD Skill (`space-card`)

**[简体中文图文指南](./README.md)** · **[SKILL.md](./SKILL.md)** · **[Input Spec](./references/input-spec.md)** · **[Providers Guide](./references/providers.md)**

An open, cross-platform AI Agent Skill for **Antigravity (`agy`) / Gemini CLI**, **ChatGPT (Web & Desktop) / OpenAI Codex**, **WorkBuddy**, and **Claude Code**.

Place **real, purchasable furniture SKUs** (`width × depth × height` in millimeters) into an existing interior render or empty-room photo at **true 3D physical scale** — keeping walls, flooring, windows, and daylight unchanged — and output a zero-dependency **Empty / Package A / Package B button-toggle HTML viewer (`preview.html`)**.

![Same camera angle: Empty Room / Package A / Package B toggle](./assets/readme/hero_toggle.webp)
<sub>128㎡ wide-span hall (4450 × 6900 × 2900 mm): in-place toggle across Empty Room, Package A (cream-white & walnut), and Package B (cognac leather).</sub>

---

## 1. 3-Step Quickstart (Zero Code · Zero API Key)

### Step 1: Install into Your AI Client

- **Local AI Agents (Antigravity `agy` / Claude Code / Codex / WorkBuddy)**
  ```bash
  git clone https://github.com/yangplato/space-card-skill.git
  cd space-card-skill
  ./install.sh
  ```
  *(On Windows PowerShell, run `.\install.ps1`. Pass `--copy` for standalone copies.)*

- **ChatGPT Web / Desktop Client (Plus / Team / Pro — No Terminal Needed)**
  Click **`Code` → `Download ZIP`** on GitHub and upload the `.zip` archive into a ChatGPT chat or Project with **Code Interpreter** and **Image Generation** enabled.

---

### Step 2: Prepare 3 Simple Inputs

No hand-written JSON and no pre-erased empty room required:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/inputs_dark.png">
  <img src="./assets/readme/inputs.png" alt="Three inputs: floorplan or millimeter room dimensions, room photograph, and white-background product SKUs with dimensions">
</picture>

1. **Floorplan or Room Span (`mm`)**: Upload a floorplan image, or simply type the room's net `width × depth × ceiling height` in millimeters (e.g., `4090 × 6930 × 2940 mm`).
2. **One Room Photo (Furnished or Empty)**: Upload an existing furnished render/photo (*Mode A: replace old furniture*) or a clean empty room photo (*Mode B: multi-package staging*).
3. **Real Product Studio Images + Dimensions (`mm`)**: Clean single-piece white-background photos with outer `width × depth × height` in mm.

---

### Step 3: Drop Images into Chat & Send One Prompt (Zero API Key)

Inside **Antigravity (`agy`)**, **ChatGPT**, or **WorkBuddy**, no external API key is needed:

- **Template A · Replace Old Furniture in an Existing Render**
  ```text
  Use the space-card skill:
  Room span: 4090 × 6930 × 2940 mm (attached: floorplan.jpg and old_room.jpg).
  Replace the old furniture at exact millimeter scale with these 3 products and build preview.html:
  - Sofa: KUKA KZ.1070B (2690 × 920 × 900 mm, sofa.jpg)
  - Coffee table: Deshang E2-Y5 (900 × 600 × 355 mm, table.jpg)
  - 1-table-4-chairs dining set: Deshang C2-6621 (1300 × 800 × 750 mm, dining.jpg)
  ```

- **Template B · Stage Package A & Package B into an Empty Room**
  ```text
  Use the space-card skill on this empty master bedroom photo (3560 × 4860 × 2800 mm):
  - Package A: Bed AM1026 (1810×2100×1100 mm) + 2× Nightstand N01 (500×400×480 mm)
  - Package B: Leather Bed B1096 (1970×2220×1060 mm) + 2× Nightstand N02 (500×420×480 mm)
  Render both packages with the built-in image tool and generate preview.html.
  ```

---

## 2. How Millimeter 3D Scale Locking Works

Erasing a room blindly before staging causes generative models to flip side-facing sofas by 90° or shrink 3-meter sofas into loveseats. SPACE CARD enforces **"Lock Original Furniture Placement & Orientation First → Erase Movable Furniture → Project 8-Vertex Millimeter 3D Boxes"**:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/pipeline_dark.png">
  <img src="./assets/readme/pipeline.png" alt="4-step geometric pipeline and real 3D millimeter bounding-box projection from relocate_and_guide_3d.py (green sofa, blue coffee table, amber dining set) matched to studio SKUs">
</picture>

- **Anchor Before Erase**: Solves 3D perspective (via pinhole parameters, 4-point ground homography decomposition, or UV floor anchors) to lock original furniture placement and orientation (`02`) before restoring `01_empty_room.jpg` (`03`).
- **Color-Keyed Millimeter Proof**: Uses `relocate_and_guide_3d.py` to project exact outer dimensions (including dynamic `bed_w/2 + nightstand_w/2 + 60 mm` spacing and `+450 mm` dining chair pull-out allowance) onto real backstage 3D boxes — Green `2690` for the window-side sofa, Blue `900 × 600 × 355 mm` for the low coffee table, Amber `1300` for the rear pendant-aligned 1-table-4-chairs set — verified post-render by `qa_check.py` for zero guide residue.
- **Zero-API-Key 3-Image Packing (`host_builtin`)**: When no external API key is set, multiple SKUs are packed into a color-coded composite board (`≤ 3` total input images, fitting single-call attachment limits like Antigravity `image-generator` `maxItems=3`) so the host Agent calls its built-in image tool in one shot.

<details>
<summary>View sample 3-in-1 color-coded SKU sheet generated in Zero-API-Key mode (03_sku_composite_sheet.jpg)</summary>
<br>
<img src="./assets/readme/sku_sheet.jpg" alt="Auto-composed 3-panel SKU reference sheet">
</details>

---

## 3. 3 Bundled Desensitized Benchmark Cases

[`examples/`](./examples/) ships with 3 desensitized, EXIF-clean architectural cases (open `examples/<case>/preview.html` directly in your browser):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/cases_dark.png">
  <img src="./assets/readme/cases.png" alt="Three bundled benchmark spaces: 128㎡ wide hall, 105㎡ vertical living room, and 184㎡ master bedroom suite">
</picture>

| Case | Space | Net Span (`W × D × H`) | Calibration Method | Spatial Topology Verified | Folder |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CASE 01** | `128㎡` Wide Hall | `4450 × 6900 × 2900 mm` | `ground_homography_4pt` | Floating center sofa facing camera + rear bookshelf dining A/B | [`case_02_128_wide_hall`](./examples/case_02_128_wide_hall/) |
| **CASE 02** | `105㎡` Vertical Living | `4090 × 6930 × 2940 mm` | `camera` | Side-placed sofa along right window + rear 1-table-4-chairs A/B | [`case_01_105_vertical_living`](./examples/case_01_105_vertical_living/) |
| **CASE 03** | `184㎡` Master Suite | `3560 × 4860 × 2800 mm` | `camera` (`-X` wall lock) | Right-wall king bed + dynamic symmetric dual nightstands A/B | [`case_03_184_suite_bedroom`](./examples/case_03_184_suite_bedroom/) |

---

## 4. Headless CLI & 5-Mode Provider Matrix

| `--provider` | Environment | API Key Required? | Credentials / Notes |
| :--- | :--- | :--- | :--- |
| **`host_builtin`** (`auto` default without keys) | **Antigravity (`agy`), ChatGPT Client, WorkBuddy** | **No (Zero Key)** | Emits `≤ 3` image pack & drives the client's built-in image tool |
| **`gemini`** | Headless CLI / 2K batch + `decision-1` vision QA | Yes | `GEMINI_API_KEY` (or signed-in `gemini-api` CLI) |
| **`seedream`** | Mainland China direct headless CLI (Volcengine Ark) | Yes | `ARK_API_KEY` (optional `SEEDREAM_MODEL`) |
| **`openai`** | OpenAI `/v1/images/edits` (`gpt-image-1`) | Yes | `OPENAI_API_KEY` |
| **`openai_compatible`** | OpenRouter / DashScope / custom gateways | Yes | `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` + `IMAGE_MODEL` |

```bash
uv run scripts/inspect_inputs.py --scene examples/case_01_105_vertical_living/scene.json --emit-uv-grid /tmp/demo/00_uv_grid.jpg
uv run scripts/relocate_and_guide_3d.py --scene examples/case_01_105_vertical_living/scene.json --out-dir /tmp/demo/work
uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work --provider auto
uv run scripts/qa_check.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work
uv run scripts/build_toggle_viewer.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work --out /tmp/demo/preview.html
```

## License

Released under the [MIT License](./LICENSE). Built by **Achieve Studio**.
