"""Model-agnostic AI provider adapters (Local Offline, Ollama, LM Studio, OpenAI, Anthropic, Gemini,
OpenRouter, DeepSeek, Groq, xAI, and user-defined custom OpenAI-compatible providers).
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from ai.providers.secrets import SecretStore
from backend.core.config import data_root


@dataclass
class ProviderConfig:
    provider: str
    model: str = "local-rule-advisor"
    endpoint: str | None = None
    timeout_s: float = 45.0
    max_tokens: int = 1024


BUILTIN_PROVIDERS: list[dict[str, Any]] = [
    {"id": "local_offline", "name": "Local Offline Advisor (0 API Key)", "kind": "local", "requires_key": False, "default_model": "local-rule-advisor", "default_endpoint": ""},
    {"id": "ollama", "name": "Ollama (Local LLM)", "kind": "ollama", "requires_key": False, "default_model": "llama3.1", "default_endpoint": "http://127.0.0.1:11434"},
    {"id": "lmstudio", "name": "LM Studio (Local OpenAI-Compatible)", "kind": "openai_compatible", "requires_key": False, "default_model": "local-model", "default_endpoint": "http://127.0.0.1:1234/v1"},
    {"id": "openai", "name": "OpenAI API", "kind": "openai", "requires_key": True, "default_model": "gpt-4o-mini", "default_endpoint": "https://api.openai.com/v1"},
    {"id": "anthropic", "name": "Anthropic Claude API", "kind": "anthropic", "requires_key": True, "default_model": "claude-3-5-sonnet-latest", "default_endpoint": "https://api.anthropic.com/v1"},
    {"id": "gemini", "name": "Google Gemini API", "kind": "gemini", "requires_key": True, "default_model": "gemini-2.0-flash", "default_endpoint": "https://generativelanguage.googleapis.com/v1beta"},
    {"id": "openrouter", "name": "OpenRouter (Multi-Model Gateway)", "kind": "openai_compatible", "requires_key": True, "default_model": "anthropic/claude-3.5-sonnet", "default_endpoint": "https://openrouter.ai/api/v1"},
    {"id": "deepseek", "name": "DeepSeek API", "kind": "openai_compatible", "requires_key": True, "default_model": "deepseek-chat", "default_endpoint": "https://api.deepseek.com/v1"},
    {"id": "groq", "name": "Groq Cloud (Fast Inference)", "kind": "openai_compatible", "requires_key": True, "default_model": "llama-3.3-70b-versatile", "default_endpoint": "https://api.groq.com/openai/v1"},
    {"id": "xai", "name": "xAI (Grok API)", "kind": "openai_compatible", "requires_key": True, "default_model": "grok-2-latest", "default_endpoint": "https://api.x.ai/v1"},
    {"id": "openai_compatible", "name": "Custom OpenAI-Compatible Endpoint", "kind": "openai_compatible", "requires_key": False, "default_model": "custom-model", "default_endpoint": "http://127.0.0.1:8000/v1"},
]

SUPPORTED_PROVIDERS = BUILTIN_PROVIDERS


class CustomProviderStore:
    """Thread-safe persistence for user-added AI model providers."""

    _lock = threading.Lock()

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else (data_root() / "custom_providers.json")
        self._items: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            try:
                self._items = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self._items = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._items, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def list(self) -> list[dict[str, Any]]:
        return list(self._items.values())

    def upsert(self, pid: str, name: str, endpoint: str, default_model: str, kind: str = "openai_compatible", requires_key: bool = True) -> dict[str, Any]:
        pid = pid.strip().lower().replace(" ", "_")
        if not pid or any(p["id"] == pid for p in BUILTIN_PROVIDERS):
            raise ValueError(f"Invalid or reserved provider id: {pid}")
        if not endpoint.startswith(("http://", "https://")):
            raise ValueError("Endpoint must start with http:// or https://")
        rec = {
            "id": pid,
            "name": name.strip() or pid,
            "kind": kind if kind in ("openai_compatible", "openai_responses", "ollama", "anthropic", "gemini") else "openai_compatible",
            "requires_key": bool(requires_key),
            "default_model": default_model.strip() or "default",
            "default_endpoint": endpoint.strip(),
            "custom": True,
        }
        with self._lock:
            self._items[pid] = rec
            self._save()
        return rec

    def delete(self, pid: str) -> None:
        with self._lock:
            if pid not in self._items:
                raise KeyError(f"Unknown custom provider: {pid}")
            del self._items[pid]
            self._save()


def all_providers(custom_store: CustomProviderStore | None = None) -> list[dict[str, Any]]:
    return list(BUILTIN_PROVIDERS) + (custom_store.list() if custom_store else [])


def resolve_provider_meta(provider_id: str, custom_store: CustomProviderStore | None = None) -> dict[str, Any]:
    for p in all_providers(custom_store):
        if p["id"] == provider_id:
            return p
    return {"id": provider_id, "name": provider_id, "kind": "openai_compatible", "requires_key": False, "default_model": "custom", "default_endpoint": ""}


def is_local_provider(provider_id: str, endpoint: str | None = None, custom_store: CustomProviderStore | None = None) -> bool:
    if provider_id in ("local_offline", "ollama", "lmstudio"):
        return True
    ep = (endpoint or resolve_provider_meta(provider_id, custom_store).get("default_endpoint") or "").lower()
    return ep.startswith(("http://127.0.0.1", "http://localhost"))


def test_connectivity(cfg: ProviderConfig, secrets: SecretStore, custom_store: CustomProviderStore | None = None) -> dict[str, Any]:
    meta = resolve_provider_meta(cfg.provider, custom_store)
    kind = meta["kind"]
    endpoint = (cfg.endpoint or meta.get("default_endpoint") or "").rstrip("/")
    if kind == "local":
        return {"ok": True, "provider": cfg.provider, "detail": "Offline rule-based advisor always ready"}
    if kind == "ollama":
        try:
            r = httpx.get(f"{endpoint}/api/tags", timeout=5.0)
            return {"ok": r.status_code == 200, "provider": cfg.provider, "detail": f"Ollama HTTP {r.status_code}"}
        except Exception as exc:
            return {"ok": False, "provider": cfg.provider, "detail": str(exc)}
    if is_local_provider(cfg.provider, endpoint, custom_store):
        try:
            r = httpx.get(f"{endpoint}/models", timeout=5.0)
            return {"ok": r.status_code < 500, "provider": cfg.provider, "detail": f"Local endpoint HTTP {r.status_code}"}
        except Exception as exc:
            return {"ok": False, "provider": cfg.provider, "detail": str(exc)}
    key = secrets.get(cfg.provider)
    if meta.get("requires_key") and not key:
        return {"ok": False, "provider": cfg.provider, "detail": "API key not configured"}
    return {"ok": True, "provider": cfg.provider, "detail": f"Configured for {endpoint} (no paid test tokens spent)"}


def _extract_responses_text(j: dict[str, Any]) -> str:
    if isinstance(j.get("output_text"), str) and j["output_text"]:
        return j["output_text"]
    parts: list[str] = []
    for item in j.get("output") or []:
        if isinstance(item, dict):
            if isinstance(item.get("text"), str):
                parts.append(item["text"])
            for c in item.get("content") or []:
                if isinstance(c, dict) and isinstance(c.get("text"), str):
                    parts.append(c["text"])
    return "\n".join(p for p in parts if p).strip()


def _call_openai_responses(
    endpoint: str,
    headers: dict[str, str],
    cfg: ProviderConfig,
    system_prompt: str,
    clean_msgs: list[dict[str, str]],
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": cfg.model,
        "instructions": system_prompt,
        "input": clean_msgs,
    }
    r = httpx.post(f"{endpoint}/responses", headers=headers, json=payload, timeout=cfg.timeout_s)
    if r.status_code >= 400:
        raise RuntimeError(f"Provider '{cfg.provider}' Responses API HTTP {r.status_code}: {r.text[:300]}")
    j = r.json()
    return {
        "provider": cfg.provider,
        "model": cfg.model,
        "text": _extract_responses_text(j),
        "usage": j.get("usage", {}),
    }


def complete_chat(
    cfg: ProviderConfig,
    system_prompt: str,
    messages: list[dict[str, str]],
    secrets: SecretStore,
    custom_store: CustomProviderStore | None = None,
) -> dict[str, Any]:
    """Multi-turn chat completion across Ollama, OpenAI-compatible, OpenAI Responses API, Anthropic, and Gemini."""
    meta = resolve_provider_meta(cfg.provider, custom_store)
    kind = meta["kind"]
    endpoint = (cfg.endpoint or meta.get("default_endpoint") or "").rstrip("/")

    if kind == "local":
        return {"provider": cfg.provider, "model": cfg.model, "text": None, "usage": {"total_tokens": 0}}

    clean_msgs = [{"role": m["role"], "content": m["content"]} for m in messages if m.get("role") in ("user", "assistant")]

    if kind == "ollama":
        r = httpx.post(
            f"{endpoint}/api/chat",
            json={"model": cfg.model, "stream": False,
                  "messages": [{"role": "system", "content": system_prompt}, *clean_msgs]},
            timeout=cfg.timeout_s,
        )
        r.raise_for_status()
        j = r.json()
        return {"provider": cfg.provider, "model": cfg.model, "text": j.get("message", {}).get("content", ""), "usage": {}}

    key = secrets.get(cfg.provider)
    if meta.get("requires_key") and not key:
        raise RuntimeError(f"Missing API key for provider '{cfg.provider}'. Configure it in Settings or use 'local_offline'.")

    if kind == "openai_responses":
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        return _call_openai_responses(endpoint, headers, cfg, system_prompt, clean_msgs)

    if kind in ("openai", "openai_compatible"):
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        payload: dict[str, Any] = {
            "model": cfg.model,
            "messages": [{"role": "system", "content": system_prompt}, *clean_msgs],
        }
        r = httpx.post(f"{endpoint}/chat/completions", headers=headers, json=payload, timeout=cfg.timeout_s)
        if r.status_code >= 400:
            # Auto-fallback to /v1/responses when gateway disables /v1/chat/completions (e.g. xingchiapi.com)
            if "responses" in r.text.lower() or "chat_completions_disabled" in r.text.lower():
                return _call_openai_responses(endpoint, headers, cfg, system_prompt, clean_msgs)
            raise RuntimeError(f"Provider '{cfg.provider}' HTTP {r.status_code}: {r.text[:300]}")
        j = r.json()
        return {"provider": cfg.provider, "model": cfg.model,
                "text": j["choices"][0]["message"]["content"], "usage": j.get("usage", {})}

    if kind == "anthropic":
        r = httpx.post(
            f"{endpoint}/messages",
            headers={"x-api-key": key or "", "anthropic-version": "2023-06-01"},
            json={"model": cfg.model, "max_tokens": cfg.max_tokens, "system": system_prompt, "messages": clean_msgs},
            timeout=cfg.timeout_s,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Provider '{cfg.provider}' HTTP {r.status_code}: {r.text[:300]}")
        j = r.json()
        txt = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
        return {"provider": cfg.provider, "model": cfg.model, "text": txt, "usage": j.get("usage", {})}

    if kind == "gemini":
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in clean_msgs
        ]
        r = httpx.post(
            f"{endpoint}/models/{cfg.model}:generateContent?key={key}",
            json={"system_instruction": {"parts": [{"text": system_prompt}]}, "contents": contents},
            timeout=cfg.timeout_s,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Provider '{cfg.provider}' HTTP {r.status_code}: {r.text[:300]}")
        j = r.json()
        txt = j["candidates"][0]["content"]["parts"][0]["text"]
        return {"provider": cfg.provider, "model": cfg.model, "text": txt, "usage": j.get("usageMetadata", {})}

    raise ValueError(f"Unsupported provider kind: {kind}")


def complete_text(
    cfg: ProviderConfig,
    system_prompt: str,
    user_prompt: str,
    secrets: SecretStore,
    custom_store: CustomProviderStore | None = None,
) -> dict[str, Any]:
    """Single-turn wrapper over complete_chat."""
    return complete_chat(cfg, system_prompt, [{"role": "user", "content": user_prompt}], secrets, custom_store)
