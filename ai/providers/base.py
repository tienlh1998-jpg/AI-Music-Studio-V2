"""Model-agnostic AI provider adapters (Local Offline, OpenAI, Anthropic, Gemini, Ollama, OpenAI-compatible)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from ai.providers.secrets import SecretStore


@dataclass
class ProviderConfig:
    provider: str  # "local_offline" | "openai" | "anthropic" | "gemini" | "ollama" | "openai_compatible"
    model: str = "local-rule-advisor"
    endpoint: str | None = None
    timeout_s: float = 45.0
    max_tokens: int = 1024


SUPPORTED_PROVIDERS = [
    {"id": "local_offline", "name": "Local Offline Advisor (Zero API Key)", "requires_key": False, "default_model": "local-rule-advisor"},
    {"id": "ollama", "name": "Ollama (Local LLM)", "requires_key": False, "default_model": "llama3.1", "default_endpoint": "http://127.0.0.1:11434"},
    {"id": "openai", "name": "OpenAI API", "requires_key": True, "default_model": "gpt-4o-mini", "default_endpoint": "https://api.openai.com/v1"},
    {"id": "anthropic", "name": "Anthropic API", "requires_key": True, "default_model": "claude-3-5-sonnet-latest", "default_endpoint": "https://api.anthropic.com/v1"},
    {"id": "gemini", "name": "Google Gemini API", "requires_key": True, "default_model": "gemini-2.0-flash", "default_endpoint": "https://generativelanguage.googleapis.com/v1beta"},
    {"id": "openai_compatible", "name": "OpenAI-Compatible Endpoint", "requires_key": False, "default_model": "custom", "default_endpoint": "http://127.0.0.1:8000/v1"},
]


def test_connectivity(cfg: ProviderConfig, secrets: SecretStore) -> dict[str, Any]:
    if cfg.provider == "local_offline":
        return {"ok": True, "provider": "local_offline", "detail": "Offline rule-based advisor always ready"}
    if cfg.provider == "ollama":
        url = (cfg.endpoint or "http://127.0.0.1:11434").rstrip("/") + "/api/tags"
        try:
            r = httpx.get(url, timeout=5.0)
            return {"ok": r.status_code == 200, "provider": "ollama", "detail": f"HTTP {r.status_code}"}
        except Exception as exc:
            return {"ok": False, "provider": "ollama", "detail": str(exc)}
    key = secrets.get(cfg.provider)
    if not key:
        return {"ok": False, "provider": cfg.provider, "detail": "API key not configured"}
    return {"ok": True, "provider": cfg.provider, "detail": "API key configured (live call skipped to avoid cost)"}


def complete_text(
    cfg: ProviderConfig,
    system_prompt: str,
    user_prompt: str,
    secrets: SecretStore,
) -> dict[str, Any]:
    """Send prompt to configured provider. Never assumes ChatGPT/Claude subscription grants API access."""
    if cfg.provider == "local_offline":
        return {"provider": "local_offline", "model": cfg.model, "text": None, "usage": {"total_tokens": 0}}

    if cfg.provider == "ollama":
        url = (cfg.endpoint or "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
        r = httpx.post(
            url,
            json={"model": cfg.model, "stream": False,
                  "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]},
            timeout=cfg.timeout_s,
        )
        r.raise_for_status()
        j = r.json()
        return {"provider": "ollama", "model": cfg.model, "text": j.get("message", {}).get("content", ""), "usage": {}}

    key = secrets.get(cfg.provider)
    if not key and cfg.provider in ("openai", "anthropic", "gemini"):
        raise RuntimeError(f"Missing API key for provider '{cfg.provider}'. Configure it in Settings or use 'local_offline'.")

    if cfg.provider in ("openai", "openai_compatible"):
        base = (cfg.endpoint or "https://api.openai.com/v1").rstrip("/")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        r = httpx.post(
            f"{base}/chat/completions",
            headers=headers,
            json={"model": cfg.model, "max_tokens": cfg.max_tokens,
                  "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]},
            timeout=cfg.timeout_s,
        )
        r.raise_for_status()
        j = r.json()
        return {"provider": cfg.provider, "model": cfg.model,
                "text": j["choices"][0]["message"]["content"], "usage": j.get("usage", {})}

    if cfg.provider == "anthropic":
        base = (cfg.endpoint or "https://api.anthropic.com/v1").rstrip("/")
        r = httpx.post(
            f"{base}/messages",
            headers={"x-api-key": key or "", "anthropic-version": "2023-06-01"},
            json={"model": cfg.model, "max_tokens": cfg.max_tokens, "system": system_prompt,
                  "messages": [{"role": "user", "content": user_prompt}]},
            timeout=cfg.timeout_s,
        )
        r.raise_for_status()
        j = r.json()
        txt = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
        return {"provider": "anthropic", "model": cfg.model, "text": txt, "usage": j.get("usage", {})}

    if cfg.provider == "gemini":
        base = (cfg.endpoint or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        r = httpx.post(
            f"{base}/models/{cfg.model}:generateContent?key={key}",
            json={"contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}]},
            timeout=cfg.timeout_s,
        )
        r.raise_for_status()
        j = r.json()
        txt = j["candidates"][0]["content"]["parts"][0]["text"]
        return {"provider": "gemini", "model": cfg.model, "text": txt, "usage": j.get("usageMetadata", {})}

    raise ValueError(f"Unsupported provider: {cfg.provider}")
