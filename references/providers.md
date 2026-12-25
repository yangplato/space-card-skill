# Pluggable Image Providers & Zero-Key Handoff Configuration

`scripts/render_staging.py` and `scripts/relocate_and_guide_3d.py` (when auto-erasing a furnished render into `01_empty_room.jpg`) share a unified `ImageStagingProvider` interface under `scripts/providers/`.

You can select a provider via `--provider <name>`, environment variable `SPACE_CARD_PROVIDER`, or a local `config.json` file (copied from `config.example.json`, which is gitignored so keys never leak).

## Quick Provider Matrix

| Provider ID | Best For | Required Credentials | How Image Generation Runs |
| :--- | :--- | :--- | :--- |
| **`host_builtin`** (alias `handoff`) | **Antigravity (`agy`), ChatGPT/GPT Client, WorkBuddy (Recommended for Zero-Key Users)** | **Zero API Key** (uses client's normal account sign-in) | Python renders exact 3D millimeter guide -> Host Agent automatically calls its built-in image tool (`image-generator` / `gpt-image-1`) and saves to `target_output_path` |
| `gemini` | Headless CLI / batch rendering with highest 2K multi-image fidelity | `GEMINI_API_KEY` (or `gemini-api` CLI) | `gemini-nano-banana-3` via Interactions API |
| `seedream` | Headless CLI in mainland China without VPN (Volcengine Ark) | `ARK_API_KEY` | `doubao-seedream-4-0-250828` (override via `SEEDREAM_MODEL`) |
| `openai` | Headless CLI via OpenAI API | `OPENAI_API_KEY` | `gpt-image-1` via `/v1/images/edits` |
| `openai_compatible` | OpenRouter, Bailian/DashScope, Fal, custom gateways | `IMAGE_API_BASE_URL`, `IMAGE_API_KEY`, `IMAGE_MODEL` | User-specified `IMAGE_MODEL` |

When `--provider auto` is passed (default), SPACE CARD checks `SPACE_CARD_PROVIDER` / `config.json`, checks `GEMINI_API_KEY`, `ARK_API_KEY`, `OPENAI_API_KEY`, `IMAGE_API_KEY` in order, and automatically enters **`host_builtin`** when no external API key is present so Antigravity / ChatGPT / WorkBuddy agents immediately invoke their built-in image tool without prompting for any key.

---

## 1. `gemini` (Google Gemini Interactions API)

Uses Google's modern `/v1beta/interactions` multi-image endpoint (`gemini-nano-banana-3`, `16:9`, `2K`).

```bash
export GEMINI_API_KEY="AIza..."
# Optional override:
export GEMINI_IMAGE_MODEL="gemini-nano-banana-3"

uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --provider gemini
```
- If `GEMINI_API_KEY` is not exported in the shell, the provider also checks whether the official `gemini-api` CLI is installed and authenticated on `PATH`.
- Also unlocks optional `gemini-decision-1` zero-output-token orientation & chair-count QA in `scripts/qa_check.py --vision-check`.

---

## 2. `seedream` (Volcengine Ark / 火山方舟豆包 Seedream)

Calls Volcengine Ark's multi-image generation endpoint (`https://ark.cn-beijing.volces.com/api/v3/images/generations`), passing `[Empty Room, 3D Wireframe Guide, SKU_1, SKU_2, ...]` as base64 data URIs in the `image` array.

```bash
export ARK_API_KEY="your-volcengine-ark-api-key"
export SEEDREAM_MODEL="doubao-seedream-4-0-250828"   # or your ep-2026xxxx Ark Endpoint ID
# Optional base URL / size override:
export ARK_BASE_URL="https://ark.cn-beijing.volces.com/api/v3"
export SEEDREAM_SIZE="2560x1440"

uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --provider seedream
```

---

## 3. `openai` (OpenAI `gpt-image-1` Multi-Image Edit)

Calls OpenAI `POST https://api.openai.com/v1/images/edits` with `multipart/form-data` (`image[]` array carrying the empty room master plate, the 3D wireframe guide, and each selected SKU reference image).

```bash
export OPENAI_API_KEY="sk-..."
export OPENAI_IMAGE_MODEL="gpt-image-1"

uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --provider openai
```

---

## 4. `openai_compatible` (Generic Multi-Image API Gateway)

Supports two common wire protocols (`IMAGE_API_MODE`):
1. `chat_multimodal` (default — works with OpenRouter `google/gemini-*`, OpenAI-compatible multimodal chat gateways returning base64 images or markdown image URLs via `/chat/completions`);
2. `images_edits` (multipart `/images/edits` compatible with OpenAI Images v1 proxies).

```bash
export IMAGE_API_BASE_URL="https://openrouter.ai/api/v1"
export IMAGE_API_KEY="sk-or-..."
export IMAGE_MODEL="google/gemini-2.5-flash-image-preview"
export IMAGE_API_MODE="chat_multimodal"   # or images_edits

uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --provider openai_compatible
```

---

## 5. `handoff` (Zero-API-Key Mode)

No API key? No problem. `--provider handoff` generates a self-contained execution bundle inside `<WORK_DIR>/handoff_<pkg>/`:
- `01_empty_room.jpg` — Clean empty room master plate
- `02_3d_guide_mm.jpg` — Exact 8-vertex millimeter 3D wireframe & `300×300 mm` floor scale guide
- `03_sku_01_<SKU_ID>.jpg ...` — Numbered clean studio SKU reference images matching the prompt indices
- `04_locked_prompt.md` — Copy-paste / agent-ready prompt with dual start-and-end `CRITICAL ORIENTATION LOCK`, `1-table-4-chairs` constraint, and explicit wireframe removal rules
- `handoff_manifest.json` — Machine-readable manifest so host agents (Antigravity, Gemini, Claude, Codex, WorkBuddy) with a built-in image generator subagent/tool can read the manifest, generate the image directly into `outputs/rendered_<pkg>.jpg`, and immediately run `qa_check.py` + `build_toggle_viewer.py`!
