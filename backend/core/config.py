"""Application paths and settings.

Data root resolution order:
  1. env ``AMS_DATA_DIR``
  2. portable mode: ``<repo>/data`` if file ``<repo>/portable.flag`` exists
  3. ``%LOCALAPPDATA%/AMS_V2`` (Windows) or ``~/.ams_v2``
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_VERSION = "0.1.0"

DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "vi",
    "theme": "dark",
    "autosave_interval_s": 60,
    "max_parallel_light_jobs": 2,
    "max_parallel_heavy_jobs": 1,
    "cpu_threads": max(1, (os.cpu_count() or 4) - 2),
    "allow_cloud_upload_audio": False,
    "allow_cloud_upload_lyrics": False,
    "ai_monthly_budget_usd": 0.0,
    "agent_mode": "advisor",
    "ai_provider": "local_offline",
    "ai_model": "local-rule-advisor",
    "ai_endpoint": "",
    "reaper_path": None,
}


def data_root() -> Path:
    env = os.environ.get("AMS_DATA_DIR")
    if env:
        p = Path(env)
    elif (REPO_ROOT / "portable.flag").exists():
        p = REPO_ROOT / "data"
    elif os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        p = Path(os.environ["LOCALAPPDATA"]) / "AMS_V2"
    else:
        p = Path.home() / ".ams_v2"
    p.mkdir(parents=True, exist_ok=True)
    return p


def projects_root() -> Path:
    p = data_root() / "projects"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = data_root() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def models_dir() -> Path:
    p = Path(os.environ.get("AMS_MODELS_DIR") or (data_root() / "models"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def temp_dir() -> Path:
    p = data_root() / "tmp"
    p.mkdir(parents=True, exist_ok=True)
    return p


class Settings:
    """Thread-safe JSON settings store. Never stores secrets (see ai/providers/secrets.py)."""

    _lock = threading.Lock()

    def __init__(self, path: Path | None = None):
        self.path = path or (data_root() / "settings.json")
        self._data = dict(DEFAULT_SETTINGS)
        if self.path.exists():
            try:
                self._data.update(json.loads(self.path.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                pass

    def all(self) -> dict[str, Any]:
        return dict(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def update(self, values: dict[str, Any]) -> dict[str, Any]:
        unknown = set(values) - set(DEFAULT_SETTINGS)
        if unknown:
            raise ValueError(f"Unknown settings: {sorted(unknown)}")
        for k, v in values.items():
            if "key" in k.lower() and "api" in k.lower():
                raise ValueError("Secrets must not be stored in settings")
        with self._lock:
            self._data.update(values)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        return self.all()
