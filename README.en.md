# SPACE CARD Skill (`space-card`)

**[简体中文图文教程 (Chinese Illustrated Guide)](./README.md)** · **[SKILL.md](./SKILL.md)** · **[Input Spec](./references/input-spec.md)** · **[Providers Guide](./references/providers.md)**

**SPACE CARD** is an open, cross-platform AI Agent Skill — compatible with **Antigravity (`agy`) / Gemini CLI**, **ChatGPT (Web & Desktop) / OpenAI Codex**, **WorkBuddy**, and **Claude Code** — that places **real, purchasable furniture SKUs** (`width × depth × height` in millimeters) into an existing interior render or empty-room photo at **true 3D physical scale**, without altering walls, flooring, windows, or daylight, and with **zero wireframe residue**.

![Button-toggle preview.html showcase](./assets/readme/04_viewer_toggle_showcase.jpg)

---

## 1. 3-Step Quickstart for Everyday Users (Zero Code · Zero API Key)

### Step 1: Install into Your AI Client (1 Minute)

- **Option A · Local AI Agents (Antigravity `agy` / Claude Code / Codex / WorkBuddy)**
  ```bash
  git clone https://github.com/yangplato/space-card-skill.git
  cd space-card-skill
  ./install.sh
  ```
  *(On Windows PowerShell, run `.\install.ps1`. Pass `--copy` if you prefer standalone copies instead of symlinks.)*

- **Option B · ChatGPT Web / Desktop Client (Plus / Team / Pro — No Terminal Needed)**
  1. Click **`Code` → `Download ZIP`** on GitHub;
  2. Upload the `.zip` archive directly into a ChatGPT conversation or ChatGPT Project (with **Code Interpreter** and **Image Generation** enabled). ChatGPT runs the pure-Python 3D geometry scripts inside its sandbox and calls its built-in `gpt-image-1` tool directly.

---

### Step 2: Prepare 3 Simple Inputs

You do **not** need to hand-write JSON or pre-erase old furniture — simply drop 3 things into a folder or chat:

![Prepare 3 Simple Inputs](./assets/readme/01_what_you_prepare.jpg)

1. **Floorplan or Room Dimensions (`mm`)**: Upload a floorplan image, *or* simply tell the AI the room's net `width × depth × ceiling height` in millimeters (e.g., `4090 × 6930 × 2940 mm`).
2. **One Room Photo (Furnished OR Empty)**: Upload an existing furnished render/photo (*Mode A: replace old furniture*) **or** a clean empty room photo (*Mode B: multi-package staging*).
3. **Real Product White-BG Images + Dimensions (`mm`)**: Clean single-item studio photos with outer `width × depth × height` in mm.

---

### Step 3: Drop Images into Chat & Copy-Paste One Prompt (Zero API Key)

Inside **Antigravity (`agy`)**, **ChatGPT**, or **WorkBuddy**, no external API key is needed:

#### Prompt Template A — Replace Old Furniture in an Existing Room Render
```text
Use the space-card skill:
1. Room span: 4090mm width × 6930mm depth × 2940mm ceiling (attached: floorplan.jpg and old_room.jpg);
2. Replace the old furniture with these 3 real products at exact millimeter scale:
   - Sofa: KUKA KZ.1070B (2690 × 920 × 900 mm, sofa.jpg)
   - Coffee table: Deshang E2-Y5 (900 × 600 × 355 mm, table.jpg)
   - 1-table-4-chairs dining set: Deshang C2-6621 (1300 × 800 × 750 mm, dining.jpg)
Erase the old furniture cleanly, lock 3D scale, and generate the Empty/Furnished button-toggle preview.html.
```

#### Prompt Template B — Stage Package A & Package B into an Empty Room
```text
Use the space-card skill on this empty master bedroom photo (3560mm × 4860mm × 2800mm ceiling):
- Package A: Bed AM1026 (1810×2100×1100 mm) + 2× Nightstand N01 (500×400×480 mm)
- Package B: Leather Bed B1096 (1970×2220×1060 mm) + 2× Nightstand N02 (500×420×480 mm)
Render both packages using the built-in image tool and build preview.html with [Empty / Package A / Package B] toggle buttons.
```

---

## 2. How SPACE CARD Works Under the Hood

### 2.1 Anchor Before Erase → Clean Empty Plate → 8-Vertex Millimeter 3D Boxes
Blindly erasing a room first causes models to flip side-facing sofas by 90° or block wardrobes and windows. SPACE CARD locks primary furniture wall/facing orientation against the original render + floorplan *first* (supporting explicit pinhole cameras, 4-point ground homography decomposition, and UV percentage anchors), erases movable furniture 1:1, and projects exact 8-vertex millimeter 3D bounding boxes (including dynamic `bed_w/2 + nightstand_w/2 + 60 mm` spacing and `+450 mm` dining chair pull-out depth):

![Anchor -> Erase -> 3D Millimeter Wireframe](./assets/readme/02_anchor_erase_and_3d_lock.jpg)

### 2.2 Color-Coded 3-Image Packing for Zero-API-Key Client Built-in Image Tools
Built-in client image tools (such as Antigravity's `image-generator` with `maxItems: 3`) cap reference attachments at 3 images per call. When no external API key is configured, `host_builtin` automatically packs multiple SKUs into a color-coded `03_sku_composite_sheet.jpg` (`PANEL 1` Green / `PANEL 2` Blue / `PANEL 3` Amber), keeping total inputs `≤ 3` so your client's built-in generator renders the entire room in **one single shot**, followed by automated pixel wireframe-residue QA (`qa_check.py`):

![Zero-API-Key 3-Image Built-in Execution](./assets/readme/03_zero_key_builtin_3img.jpg)

---

## 3. Try Instantly with 3 Bundled Desensitized Examples

[`examples/`](./examples/) includes 3 ready-to-open real-world architectural cases (double-click `examples/<case>/preview.html` right after cloning to test button switching in your browser):

![3 Bundled Desensitized Topologies](./assets/readme/05_three_topologies.jpg)

---

## 4. Headless CLI & 5-Mode Provider Matrix (For Developers)

| `--provider` | Target Environment | API Key Required? | Credentials / Mechanism |
| :--- | :--- | :--- | :--- |
| **`host_builtin`** (`auto` default without keys) | **Antigravity (`agy`), ChatGPT Client, WorkBuddy** | **No (Zero Key)** | Emits `≤ 3` image pack & drives the client's built-in image generator automatically |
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
