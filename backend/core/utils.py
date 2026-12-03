"""Small shared utilities: hashing, ids, safe paths, logging setup."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)(api[_-]?key|authorization|x-api-key)([\"'\s:=]+)([^\s\"',]+)"),
]


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:16]}"


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def stable_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def cache_key(input_hash: str, engine_id: str, engine_version: str, config: dict) -> str:
    return stable_hash({"in": input_hash, "e": engine_id, "v": engine_version, "c": config})


class PathSecurityError(ValueError):
    pass


def safe_join(root: Path, relative: str | Path) -> Path:
    """Join ``relative`` under ``root`` rejecting traversal / absolute paths."""
    rel = Path(relative)
    if rel.is_absolute() or rel.drive or any(p == ".." for p in rel.parts):
        raise PathSecurityError(f"Unsafe relative path: {relative}")
    root_r = root.resolve()
    p = (root_r / rel).resolve()
    if p != root_r and root_r not in p.parents:
        raise PathSecurityError(f"Path escapes root: {relative}")
    return p


_SLUG_RE = re.compile(r"[^A-Za-z0-9_\-]+")


def slugify(name: str, max_len: int = 48) -> str:
    import unicodedata

    s = name.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = _SLUG_RE.sub("-", s).strip("-").lower()
    return (s or "project")[:max_len]


def redact(text: str) -> str:
    for pat in _SECRET_PATTERNS:
        if pat.groups >= 3:
            text = pat.sub(lambda m: f"{m.group(1)}{m.group(2)}***REDACTED***", text)
        else:
            text = pat.sub("***REDACTED***", text)
    return text


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def setup_logging(log_dir: Path, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("ams")
    if logger.handlers:
        return logger
    logger.setLevel(level)
    fmt = RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = RotatingFileHandler(log_dir / "backend.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger
