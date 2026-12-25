# SPACE CARD Skill (`space-card`)

**Millimeter-Locked 3D Virtual Furniture Staging & Real-SKU Replacement Skill for AI Agents**

[简体中文文档](./README.zh-CN.md) · [SKILL.md](./SKILL.md) · [Input Spec](./references/input-spec.md) · [Providers Guide](./references/providers.md)

---

**SPACE CARD** is an open, cross-platform AI Agent Skill (compatible with **Gemini CLI / Antigravity**, **OpenAI Codex / GPT**, **WorkBuddy**, and **Claude Code**) that places **real, purchasable furniture SKUs** (`width × depth × height` in millimeters) into a residential room render or empty-room photo at **true 3D physical scale** — without altering walls, flooring, windows, or daylight, and with **zero wireframe residue**.

## Why SPACE CARD?

Ordinary "AI interior design" prompts invent fictional furniture that cannot be bought and severely distort physical scale (turning a 3.4m sofa into a loveseat, flipping a side-facing living room layout by 90°, or rendering 6 dining chairs around a 1.4m table).

SPACE CARD encodes battle-tested spatial staging engineering into a lightweight pure-Python pipeline (`Pillow` only; `numpy` optional):

1. **Anchor Before Erase (Joint Floorplan + Original Render Relocation)**
   When replacing furniture in an existing room render, SPACE CARD locks the room's millimeter span, 3D pinhole camera (`pos`, `target`, `fov_h_deg`), and primary furniture wall/facing orientation (`+X / -X / -Y / yaw_deg`) *before* erasing old movable furniture — preventing blind empty-room orientation flips.
2. **Backstage 8-Vertex Millimeter 3D Bounding Boxes + `300×300 mm` Scale Square**
   Projects exact millimeter furniture volumes onto a backstage guide (`02_3d_guide_<pkg>.jpg`) with dynamic physical rules (symmetric `bed_width/2 + nightstand_width/2 + 60 mm` nightstand spacing, `+450 mm` dining chair pull-out allowance) while feeding the clean empty plate (`01_empty_room.jpg`) in parallel so final photographs stay 100% free of guide marks.
3. **Zero-API-Key Client Built-in Tool Mode + 4 Headless API Providers (`host_builtin` / `gemini` / `seedream` / `openai` / `openai_compatible`)**
   Works **with ZERO API Key** inside **Antigravity (`agy`)**, **ChatGPT / GPT Desktop & Web**, and **WorkBuddy** (`--provider host_builtin`, where Python renders the exact 3D millimeter guide and the host Agent automatically invokes its own built-in image generator such as Nano Banana `image-generator` or built-in `gpt-image-1` to complete the pipeline seamlessly). For headless CLI / batch jobs, also supports Google Gemini (`GEMINI_API_KEY`), Volcengine Doubao `Seedream` (`ARK_API_KEY`), OpenAI (`OPENAI_API_KEY`), and any OpenAI-compatible multimodal endpoint.
4. **Button-Only In-Place Toggle Viewer (`preview.html`)**
   Generates a self-contained HTML viewer using clean instant toggle buttons (**`[Empty Room]`** / **`[Furnished · Package A]`** / **`[Furnished · Package B]`** — intentionally **no split-screen drag slider**) plus a zero-price millimeter SKU specification sheet.

---

## 1-Minute Installation (macOS / Linux / Windows)

### macOS & Linux
```bash
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
./install.sh
```
`install.sh` automatically links `space-card` into all detected agent hosts on your machine:
- **Gemini CLI / Antigravity**: `~/.agents/skills/space-card`
- **GPT / OpenAI Codex**: `~/.codex/skills/space-card`
- **WorkBuddy**: `~/.workbuddy/skills/space-card`
- **Claude Code**: `~/.claude/skills/space-card`

*(Pass `./install.sh --copy` if you prefer standalone directory copies instead of symlinks.)*

### Windows (PowerShell)
```powershell
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
.\install.ps1
```

---

## Quickstart with Bundled Desensitized Examples

Three real architectural cases (`105㎡` vertical living-dining, `128㎡` wide-span hall, `184㎡` master bedroom suite) with pre-verified Package A & Package B assets are bundled under [`examples/`](./examples/):

```bash
# 1. Pre-flight check inputs & SKU dimensions
uv run scripts/inspect_inputs.py --scene examples/case_01_105_vertical_living/scene.json

# 2. Solve/project 3D millimeter bounding boxes & dual-panel verification board
uv run scripts/relocate_and_guide_3d.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --out-dir /tmp/space_card_demo/work

# 3. Generate staging renders (or export zero-key handoff bundle)
uv run scripts/render_staging.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --provider handoff   # or gemini | seedream | openai | openai_compatible

# 4. Run pixel & wireframe-residue QA on rendered outputs
uv run scripts/qa_check.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work

# 5. Build zero-dependency button-toggle HTML viewer
uv run scripts/build_toggle_viewer.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --out /tmp/space_card_demo/preview.html
```

*(Don't use `uv`? Run `pip install -r requirements.txt` and replace `uv run` with `python3`.)*

---

## Repository Structure

```text
space-card-skill/
├── SKILL.md                      # Agent Skill entrypoint & 5-step workflow
├── install.sh / install.ps1      # One-click installer for Gemini / Codex / WorkBuddy / Claude
├── requirements.txt              # Minimal pure-Python dependencies (Pillow, optional numpy)
├── config.example.json           # Template for local API provider configuration
├── references/
│   ├── input-spec.md             # scene.json schema, 3 camera calibration modes & SKU rules
│   └── providers.md              # Gemini / Seedream / OpenAI / Compatible / Handoff setup
├── scripts/
│   ├── inspect_inputs.py         # Step 1: Input & SKU pitfall pre-flight validator
│   ├── relocate_and_guide_3d.py  # Step 2: Homography/pinhole 3D solver & mm wireframe engine
│   ├── render_staging.py         # Step 3: Single-set & Package A/B multi-image renderer
│   ├── qa_check.py               # Step 4: Wireframe residue & optional multimodal orientation QA
│   ├── build_toggle_viewer.py    # Step 5: Button-toggle HTML viewer generator (no slider)
│   └── providers/                # Pluggable 5-mode provider implementations
└── examples/
    ├── case_01_105_vertical_living/   # 105㎡ vertical living-dining (side sofa + rear dining, A/B)
    ├── case_02_128_wide_hall/         # 128㎡ wide-span hall (floating center sofa, A/B)
    └── case_03_184_suite_bedroom/     # 184㎡ master suite (side-wall bed + dynamic nightstands, A/B)
```

## License

Released under the [MIT License](./LICENSE). Built by the **SPACE CARD / 空间标尺 AI** team.
