"""Local secret storage outside settings.json and Git. Never exposes plaintext keys in APIs/logs."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from backend.core.config import data_root


def mask_secret(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return "***"
    return f"{val[:4]}...{val[-4:]}"


class SecretStore:
    _lock = threading.Lock()

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else (data_root() / "secrets.json")
        self._data: dict[str, str] = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self._data = {}

    def set(self, provider: str, api_key: str) -> None:
        with self._lock:
            self._data[provider] = api_key.strip()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)

    def get(self, provider: str) -> str | None:
        val = self._data.get(provider) or os.environ.get(f"AMS_{provider.upper()}_API_KEY")
        return val or None

    def list_masked(self) -> dict[str, str]:
        return {k: mask_secret(v) for k, v in self._data.items() if v}
