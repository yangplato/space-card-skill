"""Provider registry & auto-detection for SPACE CARD."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .base import (
    GeminiProvider,
    HandoffProvider,
    HostBuiltinProvider,
    ImageStagingProvider,
    OpenAICompatibleProvider,
    OpenAIProvider,
    SeedreamProvider,
)

AVAILABLE_PROVIDERS: dict[str, type[ImageStagingProvider]] = {
    "host_builtin": HostBuiltinProvider,
    "gemini": GeminiProvider,
    "seedream": SeedreamProvider,
    "openai": OpenAIProvider,
    "openai_compatible": OpenAICompatibleProvider,
    "handoff": HandoffProvider,
}

AUTO_PRIORITY = ("gemini", "seedream", "openai", "openai_compatible", "host_builtin")


def load_provider_config(config_path: Path | None = None) -> dict[str, Any]:
    candidates = []
    if config_path:
        candidates.append(config_path)
    env_cfg = os.environ.get("SPACE_CARD_CONFIG", "").strip()
    if env_cfg:
        candidates.append(Path(env_cfg))
    skill_root = Path(__file__).resolve().parent.parent.parent
    candidates.append(skill_root / "config.json")

    for p in candidates:
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
    return {}


def get_provider(name: str = "auto", config_path: Path | None = None) -> ImageStagingProvider:
    cfg = load_provider_config(config_path)
    req = (name or os.environ.get("SPACE_CARD_PROVIDER") or cfg.get("provider") or "auto").strip().lower()

    if req == "auto":
        for pname in AUTO_PRIORITY:
            inst = AVAILABLE_PROVIDERS[pname](cfg.get(pname))
            ok, _ = inst.is_available()
            if ok:
                return inst
        return HandoffProvider(cfg.get("handoff"))

    if req not in AVAILABLE_PROVIDERS:
        valid = ", ".join(["auto", *AVAILABLE_PROVIDERS.keys()])
        raise ValueError(f"Unknown provider '{req}'. Expected one of: {valid}")

    return AVAILABLE_PROVIDERS[req](cfg.get(req))
