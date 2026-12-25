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

from PIL import Image, ImageOps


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
        if shutil.which("gemini-api"):
            return True, "gemini-api CLI"
        return False, "Missing GEMINI_API_KEY (and gemini-api CLI not found on PATH)"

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
# 5. Zero-API-Key Handoff Provider
# ---------------------------------------------------------------------------

class HandoffProvider(ImageStagingProvider):
    name = "handoff"

    def is_available(self) -> tuple[bool, str]:
        return True, "Zero-API-Key local bundle mode"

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

        staged_files: list[str] = []
        for idx, src in enumerate(image_paths, start=1):
            if idx == 1:
                dst_name = f"01_empty_room{src.suffix.lower() or '.jpg'}"
            elif idx == 2:
                dst_name = f"02_3d_guide_mm{src.suffix.lower() or '.jpg'}"
            else:
                dst_name = f"{idx:02d}_sku_{src.stem}{src.suffix.lower() or '.jpg'}"
            dst = pack_dir / dst_name
            shutil.copy2(src, dst)
            staged_files.append(dst_name)

        prompt_md = pack_dir / "locked_prompt.md"
        md_lines = [
            f"# SPACE CARD Zero-Key Handoff Bundle (`{task_id}`)",
            "",
            "Pass the ordered reference images below together with the locked prompt to your host Agent's built-in image generator or web chat dialog, and save the generated 16:9 image to:",
            f"`{out_path}`",
            "",
            "## Ordered Input Images",
        ]
        for idx, fn in enumerate(staged_files, start=1):
            md_lines.append(f"{idx}. `{fn}`")
        md_lines.extend([
            "",
            "## Locked Millimeter-Scale Prompt",
            "",
            "```text",
            prompt,
            "```",
            "",
        ])
        prompt_md.write_text("\n".join(md_lines), encoding="utf-8")

        manifest = {
            "task_id": task_id,
            "provider": "handoff",
            "aspect_ratio": aspect_ratio,
            "recommended_image_size": image_size,
            "ordered_inputs": [str(pack_dir / fn) for fn in staged_files],
            "target_output_path": str(out_path),
            "prompt": prompt,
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
