"""
Unified 5-Mode Image Staging Provider Architecture:
1. gemini             — Google Gemini Interactions API (gemini-nano-banana-3) or local gemini-api CLI
2. seedream           — Volcengine Ark Doubao Seedream multi-image reference API (domestic China direct)
3. openai             — OpenAI Images Edits API (gpt-image-1 multipart multi-image)
4. openai_compatible  — Custom base_url + key + model (chat_multimodal or images_edits)
5. handoff            — Zero-API-Key local handoff pack generator for host Agent built-in image tools
"""

from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps


def _save_clean_image_bytes(raw_bytes: bytes, out_path: Path) -> Path:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        im_fixed = ImageOps.exif_transpose(im).convert("RGB")
        clean = Image.new("RGB", im_fixed.size)
        clean.paste(im_fixed)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        clean.save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path


def _download_url_bytes(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "space-card-skill/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


class ImageStagingProvider(ABC):
    name: str = "base"

    def __init__(self, cfg: dict[str, Any] | None = None):
        self.cfg = cfg or {}

    @abstractmethod
    def is_available(self) -> tuple[bool, str]:
        """Return (available, reason_or_source)."""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute multi-image locked staging or emit a zero-key handoff pack."""


# ---------------------------------------------------------------------------
# 1. Gemini Provider (Google Gemini Interactions API / gemini-api CLI)
# ---------------------------------------------------------------------------

def _extract_gemini_image_bytes(obj: Any) -> bytes | None:
    if isinstance(obj, dict):
        if obj.get("type") == "image" and isinstance(obj.get("data"), str) and len(obj["data"]) > 100:
            return base64.b64decode(obj["data"])
        inline = obj.get("inline_data") or obj.get("inlineData")
        if isinstance(inline, dict) and isinstance(inline.get("data"), str) and len(inline["data"]) > 100:
            return base64.b64decode(inline["data"])
        for val in obj.values():
            found = _extract_gemini_image_bytes(val)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _extract_gemini_image_bytes(item)
            if found:
                return found
    return None


class GeminiProvider(ImageStagingProvider):
    name = "gemini"

    def _api_key(self) -> str:
        env_name = self.cfg.get("api_key_env", "GEMINI_API_KEY")
        return (os.environ.get(env_name) or self.cfg.get("api_key") or "").strip()

    def is_available(self) -> tuple[bool, str]:
        if self._api_key():
            return True, "GEMINI_API_KEY"
        return False, "GEMINI_API_KEY not set (pass --provider host_builtin for client built-in image tool, or set GEMINI_API_KEY)"

    def can_use_cli_fallback(self) -> bool:
        return bool(shutil.which("gemini-api"))

    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        model = (
            os.environ.get("GEMINI_IMAGE_MODEL")
            or self.cfg.get("model")
            or "gemini-nano-banana-3"
        ).strip()
        api_key = self._api_key()

        if api_key:
            content_items: list[dict[str, Any]] = []
            for p in image_paths:
                mime, _ = mimetypes.guess_type(str(p))
                content_items.append({
                    "type": "image",
                    "mime_type": mime or "image/jpeg",
                    "data": base64.b64encode(p.read_bytes()).decode("ascii"),
                })
            content_items.append({"type": "text", "text": prompt})

            body = json.dumps({
                "input": [{"type": "user_input", "content": content_items}],
                "model": model,
                "response_format": {
                    "type": "image",
                    "aspect_ratio": aspect_ratio,
                    "image_size": image_size,
                    "mime_type": "image/jpeg",
                },
                "stream": False,
            }).encode("utf-8")

            url = "https://generativelanguage.googleapis.com/v1beta/interactions"
            last_err = ""
            for att in range(4):
                req = urllib.request.Request(
                    url,
                    data=body,
                    method="POST",
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "x-goog-api-key": api_key,
                    },
                )
                try:
                    with urllib.request.urlopen(req, timeout=180) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    img_bytes = _extract_gemini_image_bytes(data)
                    if not img_bytes:
                        raise RuntimeError(f"Gemini Interactions response contained no image payload.")
                    _save_clean_image_bytes(img_bytes, out_path)
                    return {"status": "rendered", "provider": self.name, "model": model, "output": str(out_path)}
                except urllib.error.HTTPError as exc:
                    err_body = exc.read().decode("utf-8", errors="replace")[:400]
                    last_err = f"HTTP {exc.code}: {err_body}"
                    if exc.code in (400, 401, 403):
                        break
                except Exception as exc:
                    last_err = str(exc)
                time.sleep(2.5 * (att + 1))
            raise RuntimeError(f"Gemini Interactions API failed: {last_err}")

        cli_bin = shutil.which("gemini-api")
        if not cli_bin:
            raise RuntimeError("GEMINI_API_KEY not set and gemini-api CLI not installed.")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [cli_bin, "image", prompt, "-m", model]
        for p in image_paths:
            cmd.extend(["-i", str(p)])
        cmd.extend([
            "--aspect-ratio", aspect_ratio,
            "--image-size", image_size,
            "--output-mime-type", "image/jpeg",
            "--out", str(out_path),
        ])
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not out_path.is_file():
            raise RuntimeError(f"gemini-api CLI failed: {(res.stderr or res.stdout)[-400:]}")
        _save_clean_image_bytes(out_path.read_bytes(), out_path)
        return {"status": "rendered", "provider": f"{self.name}:cli", "model": model, "output": str(out_path)}


# ---------------------------------------------------------------------------
# 2. Seedream Provider (Volcengine Ark / 火山方舟豆包 Seedream)
# ---------------------------------------------------------------------------

class SeedreamProvider(ImageStagingProvider):
    name = "seedream"

    def _api_key(self) -> str:
        env_name = self.cfg.get("api_key_env", "ARK_API_KEY")
        return (os.environ.get(env_name) or self.cfg.get("api_key") or "").strip()

    def is_available(self) -> tuple[bool, str]:
        if self._api_key():
            return True, "ARK_API_KEY"
        return False, "Missing ARK_API_KEY"

    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        api_key = self._api_key()
        if not api_key:
            raise RuntimeError("ARK_API_KEY is required for provider 'seedream'.")
        base_url = (
            os.environ.get("ARK_BASE_URL")
            or self.cfg.get("base_url")
            or "https://ark.cn-beijing.volces.com/api/v3"
        ).rstrip("/")
        model = (
            os.environ.get("SEEDREAM_MODEL")
            or self.cfg.get("model")
            or "doubao-seedream-4-0-250828"
        ).strip()
        size = (
            os.environ.get("SEEDREAM_SIZE")
            or self.cfg.get("size")
            or ("2560x1440" if aspect_ratio == "16:9" else "2048x2048")
        ).strip()

        data_uris: list[str] = []
        for p in image_paths:
            mime, _ = mimetypes.guess_type(str(p))
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            data_uris.append(f"data:{mime or 'image/jpeg'};base64,{b64}")

        payload = {
            "model": model,
            "prompt": prompt,
            "image": data_uris,
            "size": size,
            "response_format": "b64_json",
            "watermark": False,
        }
        req = urllib.request.Request(
            f"{base_url}/images/generations",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_txt = exc.read().decode("utf-8", errors="replace")[:450]
            raise RuntimeError(f"Seedream Ark API HTTP {exc.code}: {err_txt}") from exc

        item = (data.get("data") or [{}])[0]
        if item.get("b64_json"):
            img_bytes = base64.b64decode(item["b64_json"])
        elif item.get("url"):
            img_bytes = _download_url_bytes(item["url"])
        else:
            raise RuntimeError(f"Seedream response missing image data: {str(data)[:350]}")

        _save_clean_image_bytes(img_bytes, out_path)
        return {"status": "rendered", "provider": self.name, "model": model, "output": str(out_path)}


# ---------------------------------------------------------------------------
# 3. OpenAI Provider (gpt-image-1 Multi-Image Edits)
# ---------------------------------------------------------------------------

def _build_multipart_edits(
    fields: list[tuple[str, str]],
    files: list[tuple[str, str, str, bytes]],
) -> tuple[bytes, str]:
    boundary = f"----SpaceCardBoundary{uuid.uuid4().hex}"
    buf = io.BytesIO()
    for name, val in fields:
        buf.write(f"--{boundary}\r\n".encode("ascii"))
        buf.write(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        buf.write(f"{val}\r\n".encode("utf-8"))
    for field_name, filename, content_type, raw in files:
        buf.write(f"--{boundary}\r\n".encode("ascii"))
        buf.write(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        buf.write(f"Content-Type: {content_type}\r\n\r\n".encode("ascii"))
        buf.write(raw)
        buf.write(b"\r\n")
    buf.write(f"--{boundary}--\r\n".encode("ascii"))
    return buf.getvalue(), f"multipart/form-data; boundary={boundary}"


class OpenAIProvider(ImageStagingProvider):
    name = "openai"

    def _api_key(self) -> str:
        env_name = self.cfg.get("api_key_env", "OPENAI_API_KEY")
        return (os.environ.get(env_name) or self.cfg.get("api_key") or "").strip()

    def is_available(self) -> tuple[bool, str]:
        if self._api_key():
            return True, "OPENAI_API_KEY"
        return False, "Missing OPENAI_API_KEY"

    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        api_key = self._api_key()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for provider 'openai'.")
        base_url = (
            os.environ.get("OPENAI_BASE_URL")
            or self.cfg.get("base_url")
            or "https://api.openai.com/v1"
        ).rstrip("/")
        model = (
            os.environ.get("OPENAI_IMAGE_MODEL")
            or self.cfg.get("model")
            or "gpt-image-1"
        ).strip()
        size = self.cfg.get("size") or ("1536x1024" if aspect_ratio == "16:9" else "1024x1024")

        fields = [("model", model), ("prompt", prompt), ("size", size)]
        files = []
        for p in image_paths:
            mime, _ = mimetypes.guess_type(str(p))
            files.append(("image[]", p.name, mime or "image/jpeg", p.read_bytes()))

        body, content_type = _build_multipart_edits(fields, files)
        req = urllib.request.Request(
            f"{base_url}/images/edits",
            data=body,
            method="POST",
            headers={
                "Content-Type": content_type,
                "Authorization": f"Bearer {api_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_txt = exc.read().decode("utf-8", errors="replace")[:450]
            raise RuntimeError(f"OpenAI Images Edits HTTP {exc.code}: {err_txt}") from exc

        item = (data.get("data") or [{}])[0]
        if item.get("b64_json"):
            img_bytes = base64.b64decode(item["b64_json"])
        elif item.get("url"):
            img_bytes = _download_url_bytes(item["url"])
        else:
            raise RuntimeError(f"OpenAI Images Edits returned no image: {str(data)[:350]}")

        _save_clean_image_bytes(img_bytes, out_path)
        return {"status": "rendered", "provider": self.name, "model": model, "output": str(out_path)}


# ---------------------------------------------------------------------------
# 4. OpenAI-Compatible Generic Provider (OpenRouter / DashScope / Custom)
# ---------------------------------------------------------------------------

def _extract_compatible_chat_image(data: dict[str, Any]) -> bytes | None:
    msg = ((data.get("choices") or [{}])[0]).get("message") or {}
    # OpenRouter / multimodal `images` list format
    for img_entry in msg.get("images") or []:
        url_val = ""
        if isinstance(img_entry, dict):
            url_val = (img_entry.get("image_url") or {}).get("url") or img_entry.get("url") or ""
        elif isinstance(img_entry, str):
            url_val = img_entry
        if url_val.startswith("data:image/") and "," in url_val:
            return base64.b64decode(url_val.split(",", 1)[1])
        if url_val.startswith("http"):
            return _download_url_bytes(url_val)

    content = msg.get("content")
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict):
                u = (part.get("image_url") or {}).get("url") or ""
                if u.startswith("data:image/") and "," in u:
                    return base64.b64decode(u.split(",", 1)[1])
                if u.startswith("http"):
                    return _download_url_bytes(u)
    elif isinstance(content, str):
        m_b64 = re.search(r"data:image/[a-zA-Z0-9.+-]+;base64,([A-Za-z0-9+/=]+)", content)
        if m_b64:
            return base64.b64decode(m_b64.group(1))
        m_url = re.search(r"https?://[^\s)\"']+\.(?:png|jpg|jpeg|webp)(?:\?[^\s)\"']*)?", content, re.I)
        if m_url:
            return _download_url_bytes(m_url.group(0))
    return None


class OpenAICompatibleProvider(ImageStagingProvider):
    name = "openai_compatible"

    def _creds(self) -> tuple[str, str, str, str]:
        base_url = (
            os.environ.get(self.cfg.get("base_url_env", "IMAGE_API_BASE_URL"))
            or self.cfg.get("base_url")
            or ""
        ).rstrip("/")
        api_key = (
            os.environ.get(self.cfg.get("api_key_env", "IMAGE_API_KEY"))
            or self.cfg.get("api_key")
            or ""
        ).strip()
        model = (
            os.environ.get(self.cfg.get("model_env", "IMAGE_MODEL"))
            or self.cfg.get("model")
            or ""
        ).strip()
        mode = (os.environ.get("IMAGE_API_MODE") or self.cfg.get("mode") or "chat_multimodal").strip()
        return base_url, api_key, model, mode

    def is_available(self) -> tuple[bool, str]:
        base_url, api_key, model, _ = self._creds()
        if base_url and api_key and model:
            return True, f"{base_url} ({model})"
        return False, "Requires IMAGE_API_BASE_URL, IMAGE_API_KEY, and IMAGE_MODEL"

    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        base_url, api_key, model, mode = self._creds()
        if not (base_url and api_key and model):
            raise RuntimeError("IMAGE_API_BASE_URL, IMAGE_API_KEY, and IMAGE_MODEL must all be configured.")

        if mode == "images_edits":
            proxy = OpenAIProvider({
                "api_key": api_key,
                "base_url": base_url,
                "model": model,
                "size": self.cfg.get("size") or "1536x1024",
            })
            res = proxy.generate(prompt, image_paths, out_path, task_id=task_id, aspect_ratio=aspect_ratio)
            res["provider"] = self.name
            return res

        parts: list[dict[str, Any]] = []
        for p in image_paths:
            mime, _ = mimetypes.guess_type(str(p))
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime or 'image/jpeg'};base64,{b64}"},
            })
        parts.append({"type": "text", "text": prompt})

        payload = {
            "model": model,
            "messages": [{"role": "user", "content": parts}],
            "modalities": ["image", "text"],
        }
        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_txt = exc.read().decode("utf-8", errors="replace")[:450]
            raise RuntimeError(f"Compatible API HTTP {exc.code}: {err_txt}") from exc

        img_bytes = _extract_compatible_chat_image(data)
        if not img_bytes:
            raise RuntimeError(f"Compatible endpoint returned no extractable image: {str(data)[:350]}")
        _save_clean_image_bytes(img_bytes, out_path)
        return {"status": "rendered", "provider": self.name, "model": model, "output": str(out_path)}


# ---------------------------------------------------------------------------
# 5. Zero-API-Key Host Built-in / Handoff Provider (`host_builtin` / `handoff`)
# ---------------------------------------------------------------------------

def _build_sku_composite_sheet(sku_paths: list[Path], out_sheet_path: Path) -> Path:
    """
    Pack 2..N studio SKU images into a single crisp 2400px-wide numbered studio reference board
    (`PANEL 1`, `PANEL 2`, ...) so built-in client image tools with a 3-image attachment limit
    (such as Antigravity's `generate_image` maxItems=3 or web chat UIs) can stage an entire room
    in ONE single call using `[01_empty_room.jpg, 02_3d_guide_mm.jpg, 03_sku_composite_sheet.jpg]`.
    """
    n = len(sku_paths)
    cols = min(n, 3)
    rows = (n + cols - 1) // cols
    cell_w, cell_h = 800, 720
    canvas = Image.new("RGB", (cols * cell_w, rows * cell_h), (255, 255, 255))
    dr = ImageDraw.Draw(canvas)

    font = ImageFont.load_default()
    for fp in (
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(fp).is_file():
            try:
                font = ImageFont.truetype(fp, 24)
                break
            except Exception:
                continue

    panel_colors = [
        (22, 163, 74),   # Panel 1 (typically Green box: Sofa / Bed)
        (37, 99, 235),   # Panel 2 (typically Blue/Purple box: Coffee Table / Nightstand)
        (217, 119, 6),   # Panel 3 (typically Amber box: Dining Set)
        (147, 51, 234),  # Panel 4
    ]

    for idx, sp in enumerate(sku_paths):
        gx, gy = idx % cols, idx // cols
        x0, y0 = gx * cell_w, gy * cell_h
        col = panel_colors[idx % len(panel_colors)]
        dr.rectangle([x0 + 10, y0 + 10, x0 + cell_w - 10, y0 + cell_h - 10], outline=col, width=4)
        dr.rectangle([x0 + 10, y0 + 10, x0 + cell_w - 10, y0 + 62], fill=col)
        dr.text((x0 + 26, y0 + 22), f"PANEL {idx + 1}  |  {sp.stem}", fill=(255, 255, 255), font=font)

        with Image.open(sp) as im:
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            rgb.thumbnail((cell_w - 64, cell_h - 104), Image.Resampling.LANCZOS)
            px = x0 + (cell_w - rgb.width) // 2
            py = y0 + 68 + (cell_h - 84 - rgb.height) // 2
            canvas.paste(rgb, (px, py))

    out_sheet_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_sheet_path, format="JPEG", quality=92, optimize=True)
    return out_sheet_path


def _rewrite_prompt_for_composite_sheet(prompt: str, sku_count: int) -> str:
    """Rewrite `- Image 3 is ...`, `- Image 4 is ...` to reference PANEL 1..K inside Image 3."""
    rewritten = prompt
    for k in range(sku_count - 1, -1, -1):
        orig_img_idx = 3 + k
        panel_idx = k + 1
        rewritten = re.sub(
            rf"-\s*Image {orig_img_idx}\b",
            f"- In __COMPOSITE_SHEET__ (Composite Product Sheet), PANEL {panel_idx}",
            rewritten,
        )
        rewritten = re.sub(
            rf"\bImage {orig_img_idx}\b",
            f"__COMPOSITE_SHEET__ PANEL {panel_idx}",
            rewritten,
        )
    return rewritten.replace("__COMPOSITE_SHEET__", "Image 3")


class HostBuiltinProvider(ImageStagingProvider):
    name = "host_builtin"

    def is_available(self) -> tuple[bool, str]:
        return True, "Zero-API-Key client built-in image tool / handoff bundle"

    def generate(
        self,
        prompt: str,
        image_paths: list[Path],
        out_path: Path,
        *,
        task_id: str = "staging",
        aspect_ratio: str = "16:9",
        image_size: str = "2K",
        handoff_dir: Path | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pack_dir = handoff_dir or (out_path.parent.parent / f"handoff_{task_id}")
        pack_dir.mkdir(parents=True, exist_ok=True)

        # Always keep individual SKUs under raw_skus/ for inspection, while capping ordered_inputs to <= 3 images!
        staged_files: list[str] = []
        effective_prompt = prompt

        if len(image_paths) <= 3:
            for idx, src in enumerate(image_paths, start=1):
                if idx == 1:
                    dst_name = (
                        f"01_reference_room{src.suffix.lower() or '.jpg'}"
                        if len(image_paths) == 1
                        else f"01_empty_room{src.suffix.lower() or '.jpg'}"
                    )
                elif idx == 2:
                    dst_name = f"02_3d_guide_mm{src.suffix.lower() or '.jpg'}"
                else:
                    dst_name = f"03_sku_{src.stem}{src.suffix.lower() or '.jpg'}"
                shutil.copy2(src, pack_dir / dst_name)
                staged_files.append(dst_name)
        else:
            # Pack Image 1 (empty), Image 2 (3D guide), and Image 3 (Composite SKU Board of Image 3..N) -> strictly 3 images!
            emp_name = f"01_empty_room{image_paths[0].suffix.lower() or '.jpg'}"
            gui_name = f"02_3d_guide_mm{image_paths[1].suffix.lower() or '.jpg'}"
            shutil.copy2(image_paths[0], pack_dir / emp_name)
            shutil.copy2(image_paths[1], pack_dir / gui_name)

            raw_sku_dir = pack_dir / "raw_skus"
            raw_sku_dir.mkdir(parents=True, exist_ok=True)
            sku_paths = image_paths[2:]
            for idx, sp in enumerate(sku_paths, start=1):
                shutil.copy2(sp, raw_sku_dir / f"panel_{idx:02d}_{sp.name}")

            comp_name = "03_sku_composite_sheet.jpg"
            _build_sku_composite_sheet(sku_paths, pack_dir / comp_name)
            staged_files = [emp_name, gui_name, comp_name]
            effective_prompt = _rewrite_prompt_for_composite_sheet(prompt, len(sku_paths))

        prompt_md = pack_dir / "locked_prompt.md"
        md_lines = [
            f"# SPACE CARD Zero-Key Built-in Tool Bundle (`{task_id}`)",
            "",
            "Pass the ordered reference images below (capped at <= 3 images for 1-shot compatibility with Antigravity `image-generator` and GPT client built-in image tools) together with the locked prompt, and save the generated 16:9 image to:",
            f"`{out_path}`",
            "",
            "## Ordered Input Images (Max 3)",
        ]
        for idx, fn in enumerate(staged_files, start=1):
            md_lines.append(f"{idx}. `{fn}`")
        md_lines.extend([
            "",
            "## Locked Millimeter-Scale Prompt",
            "",
            "```text",
            effective_prompt,
            "```",
            "",
        ])
        prompt_md.write_text("\n".join(md_lines), encoding="utf-8")

        manifest = {
            "task_id": task_id,
            "provider": self.name,
            "aspect_ratio": aspect_ratio,
            "recommended_image_size": image_size,
            "agent_instruction": (
                "ZERO-API-KEY BUILT-IN EXECUTION: Ordered inputs are pre-packed to <= 3 images so built-in client "
                "tools (Antigravity `image-generator` with maxItems=3, ChatGPT `gpt-image-1`, WorkBuddy) can render "
                "the entire room in ONE single call. Immediately invoke your built-in image tool with `ordered_inputs` "
                "and `prompt`, copy/save the generated 16:9 image to `target_output_path`, and proceed directly to "
                "qa_check.py and build_toggle_viewer.py without asking the user for any API key."
            ),
            "ordered_inputs": [str(pack_dir / fn) for fn in staged_files],
            "target_output_path": str(out_path),
            "prompt": effective_prompt,
            "metadata": metadata or {},
        }
        manifest_path = pack_dir / "handoff_manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        return {
            "status": "handoff_ready",
            "provider": self.name,
            "handoff_dir": str(pack_dir),
            "prompt_file": str(prompt_md),
            "manifest_file": str(manifest_path),
            "target_output": str(out_path),
        }


class HandoffProvider(HostBuiltinProvider):
    """Backward-compatible alias for `host_builtin`."""
    name = "handoff"
