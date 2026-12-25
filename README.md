# SPACE CARD Skill (`space-card`)

**Millimeter-Locked 3D Virtual Furniture Staging & Real-SKU Replacement Skill for AI Agents**

[简体中文文档](./README.zh-CN.md) · [SKILL.md](./SKILL.md) · [Input Spec](./references/input-spec.md) · [Providers Guide](./references/providers.md)

![SPACE CARD 4-Stage 3D Millimeter-Locked Staging Pipeline](./assets/hero_pipeline.jpg)

**SPACE CARD** is an open, cross-platform AI Agent Skill — compatible out of the box with **Antigravity (`agy`) / Gemini CLI**, **ChatGPT / OpenAI Codex**, **WorkBuddy**, and **Claude Code** — that places **real, purchasable furniture SKUs** (`width × depth × height` in millimeters) into an existing interior render or empty-room photo at **true 3D physical scale**, without altering walls, flooring, windows, or daylight, and with **zero wireframe residue**.

---

## Why SPACE CARD?

Generic "AI interior design" prompts invent fictional furniture that cannot be purchased and routinely break physical geometry — shrinking a 3.4m sofa into a loveseat, flipping a side-facing living room layout by 90° to block walkways, or squeezing 6 chairs around a 1.3m dining table.

SPACE CARD encodes production-proven spatial staging engineering into a lightweight pure-Python engine (`Pillow` only; zero C++ compilation required):

1. **Anchor Before Erase (Joint Floorplan + Original Render Relocation)**
   Never blindly erase a room first and guess furniture placement later. Built-in 4-point ground homography decomposition (`Homography → Pinhole pos/target/fov`) locks room millimeter dimensions and primary furniture wall/facing orientation (`+X / -X / -Y / yaw_deg`) against the original render + floorplan *before* erasing old movable furniture into `01_empty_room.jpg`.
2. **Backstage 8-Vertex Millimeter 3D Bounding Boxes + `300×300 mm` Scale Square**
   Projects exact millimeter furniture volumes (with symmetric `bed_width/2 + nightstand_width/2 + 60 mm` nightstand spacing, `+450 mm` dining chair pull-out allowance, and floor front-facing orientation arrows) onto `02_3d_guide_<pkg>.jpg`, while passing the clean empty master plate (`01_empty_room.jpg`) in parallel so final photographs stay 100% free of guide marks.
3. **Zero-API-Key Client Built-in Tool Mode (`host_builtin`) + 4 Headless API Providers**
   - **Zero API Key inside Antigravity (`agy`), ChatGPT Desktop/Web, and WorkBuddy**: Automatically packs multi-item selections into a color-coded `03_sku_composite_sheet.jpg` (`≤ 3` total reference images, fitting single-call attachment limits such as Antigravity `image-generator` `maxItems=3`) and instructs the host Agent to invoke its own built-in image generator directly.
   - **Headless CLI / Batch APIs**: Native providers for Google Gemini (`GEMINI_API_KEY`), Volcengine Doubao `Seedream` (`ARK_API_KEY`, direct in mainland China), OpenAI (`OPENAI_API_KEY`), and any OpenAI-compatible multimodal endpoint.
4. **Button-Only In-Place Toggle Viewer (`preview.html`)**
   Generates a zero-dependency single-page HTML viewer using instant toggle buttons (**`[Empty Room]`** / **`[Furnished · Package A]`** / **`[Furnished · Package B]`** — intentionally **no split-screen drag slider**) plus a zero-price millimeter SKU specification sheet.

---

## 1-Minute Installation (macOS / Linux / Windows)

### macOS & Linux
```bash
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
./install.sh
```
Links `space-card` into all supported agent directories (pass `./install.sh --copy` for standalone copies):
- **Antigravity / Gemini CLI**: `~/.agents/skills/space-card`
- **OpenAI Codex / GPT**: `~/.codex/skills/space-card`
- **WorkBuddy**: `~/.workbuddy/skills/space-card`
- **Claude Code**: `~/.claude/skills/space-card`

### Windows (PowerShell)
```powershell
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
.\install.ps1
```

---

## Natural-Language Usage (Zero API Key in Antigravity / ChatGPT / WorkBuddy)

Once installed, simply drop your images into chat and ask in plain language — **no API key or manual CLI commands needed**:

- **Mode A · Replace Old Furniture in an Existing Render/Photo**
  > *"Here is my current living room render (`4090 × 6930 × 2940 mm`), floorplan, and 3 real furniture product photos (`2690×920×900 mm` sofa, `900×600×355 mm` coffee table, `1300×800×750 mm` 1-table-4-chairs dining set). Use `space-card` to replace the old furniture at exact millimeter scale and build an Empty/Furnished button-toggle preview HTML."*

- **Mode B · Stage Package A & Package B into an Empty Room**
  > *"Here is an empty master bedroom photo (`3560 × 4860 mm`) plus Package A and Package B bed + nightstand studio photos. Use `space-card` to stage both packages at true 3D scale and output `preview.html`."*

---

## Provider Matrix

| `--provider` | Target Environment | API Key Required? | Execution Path |
| :--- | :--- | :--- | :--- |
| **`host_builtin`** (`auto` default without keys) | **Antigravity (`agy`), ChatGPT Client, WorkBuddy** | **No (Zero Key)** | Python builds 3-image guide pack -> Host Agent calls its built-in image tool (`image-generator` / `gpt-image-1`) automatically |
| **`gemini`** | Headless CLI / 2K batch rendering | `GEMINI_API_KEY` (or `gemini-api` CLI) | Google Gemini Interactions API (`gemini-nano-banana-3`) |
| **`seedream`** | Mainland China direct headless CLI | `ARK_API_KEY` | Volcengine Ark Doubao `Seedream 4.0` multi-image API |
| **`openai`** | OpenAI headless CLI | `OPENAI_API_KEY` | OpenAI `/v1/images/edits` (`gpt-image-1`) |
| **`openai_compatible`** | OpenRouter / DashScope / custom gateways | `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` | Supports `chat_multimodal` and `images_edits` |

---

## CLI Quickstart with Bundled Desensitized Examples

Three real architectural cases (each including a pre-built `preview.html` you can open immediately in any browser) are bundled under [`examples/`](./examples/):
- [`examples/case_01_105_vertical_living/`](./examples/case_01_105_vertical_living/) — `105㎡` vertical living-dining room (side-facing sofa along right window + rear 1-table-4-chairs alcove, Package A/B)
- [`examples/case_02_128_wide_hall/`](./examples/case_02_128_wide_hall/) — `128㎡` wide-span hall (4-point ground homography camera decomposition + floating center sofa, Package A/B)
- [`examples/case_03_184_suite_bedroom/`](./examples/case_03_184_suite_bedroom/) — `184㎡` master bedroom suite (right-wall king bed + dynamic symmetric nightstands, Package A/B)

```bash
# 1. Pre-flight check inputs, SKU white-bg hygiene & optional 10% UV coordinate ruler
uv run scripts/inspect_inputs.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --emit-uv-grid /tmp/space_card_demo/00_uv_grid.jpg

# 2. Solve/project 3D millimeter bounding boxes & dual-panel verification board
uv run scripts/relocate_and_guide_3d.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --out-dir /tmp/space_card_demo/work

# 3. Render staged outputs (auto-uses configured API key, or emits 3-image zero-key host_builtin pack)
uv run scripts/render_staging.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --provider auto

# 4. Run pixel wireframe-residue & optional multimodal orientation QA
uv run scripts/qa_check.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work

# 5. Build zero-dependency button-toggle HTML viewer
uv run scripts/build_toggle_viewer.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --out /tmp/space_card_demo/preview.html
```

*(Without `uv`, run `pip install -r requirements.txt` and replace `uv run` with `python3`.)*

## Repository Structure

```text
space-card-skill/
├── SKILL.md                      # Agent Skill entrypoint & 5-step workflow
├── install.sh / install.ps1      # One-click installer for Gemini / Codex / WorkBuddy / Claude
├── requirements.txt              # Minimal pure-Python dependencies (Pillow, optional numpy)
├── config.example.json           # Optional template for external API providers
├── references/
│   ├── input-spec.md             # scene.json schema, 3 camera calibration modes & SKU rules
│   └── providers.md              # Zero-Key host_builtin & 4 headless API provider guide
├── scripts/
│   ├── inspect_inputs.py         # Step 1: Input validator, SKU pitfall detector & 10% UV grid
│   ├── relocate_and_guide_3d.py  # Step 2: Homography/pinhole 3D solver & mm wireframe engine
│   ├── render_staging.py         # Step 3: Single-set & Package A/B multi-mode renderer
│   ├── qa_check.py               # Step 4: Wireframe residue & multimodal orientation QA
│   ├── build_toggle_viewer.py    # Step 5: Button-toggle HTML viewer generator (no slider)
│   └── providers/                # host_builtin / gemini / seedream / openai / compatible
└── examples/                     # 3 desensitized benchmark cases (105㎡ / 128㎡ / 184㎡)
```

## License

Released under the [MIT License](./LICENSE). Built by the **SPACE CARD / 空间标尺 AI** team.
