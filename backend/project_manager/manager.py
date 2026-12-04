"""Project & media management.

Layout of a project folder (portable — copy the folder to move a project)::

    <projects_root>/<slug>-<id>/
        project.json            # manifest (name, id, created, schema version)
        project.sqlite          # per-project DB: assets, versions, lyrics, prompts, analyses, findings
        media/originals/        # imported originals (read-only copies, never modified)
        media/derived/          # renders, edits, stems (new files only)
        analysis/               # analysis JSON cache (keyed by cache_key)
        exports/
        backups/

All file references stored in DB are *relative* to the project root.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import stat
import threading
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.core.config import projects_root
from backend.core.utils import new_id, safe_join, sha256_file, slugify
from engines.common import audio_io

PROJECT_SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, tags TEXT DEFAULT '[]',
  notes TEXT DEFAULT '', created_at TEXT NOT NULL, archived INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS audio_versions (
  id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id), parent_version_id TEXT,
  relative_path TEXT NOT NULL, sha256 TEXT NOT NULL, sample_rate INTEGER, channels INTEGER,
  duration_s REAL, frames INTEGER, codec TEXT, bit_depth TEXT, processing TEXT DEFAULT '[]',
  read_only INTEGER DEFAULT 1, label TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lyrics (
  id TEXT PRIMARY KEY, version INTEGER NOT NULL, language TEXT, text TEXT NOT NULL,
  note TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prompts (
  id TEXT PRIMARY KEY, version INTEGER NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL,
  data TEXT DEFAULT '{}', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS version_links (
  audio_version_id TEXT PRIMARY KEY, lyrics_id TEXT, prompt_id TEXT, user_rating INTEGER,
  user_notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS analyses (
  cache_key TEXT PRIMARY KEY, id TEXT NOT NULL, audio_version_id TEXT, analysis_type TEXT NOT NULL,
  engine_id TEXT NOT NULL, engine_version TEXT NOT NULL, relative_path TEXT NOT NULL,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, data TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chat_messages (
  id TEXT PRIMARY KEY, role TEXT NOT NULL, content TEXT NOT NULL, provider TEXT DEFAULT '',
  model TEXT DEFAULT '', created_at TEXT NOT NULL);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectError(RuntimeError):
    pass


class Project:
    def __init__(self, root: Path):
        self.root = Path(root)
        mf = self.root / "project.json"
        if not mf.exists():
            raise ProjectError(f"Not a project folder: {root}")
        self.manifest = json.loads(mf.read_text(encoding="utf-8"))
        self.id: str = self.manifest["id"]
        self._lock = threading.RLock()
        self._init_db()

    # ------------------------------------------------------------------ db
    @contextmanager
    def db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            con = sqlite3.connect(self.root / "project.sqlite", timeout=30)
            con.row_factory = sqlite3.Row
            try:
                yield con
                con.commit()
            finally:
                con.close()

    def _init_db(self) -> None:
        with self.db() as con:
            con.executescript(_SCHEMA)
            con.execute("INSERT OR IGNORE INTO meta(key,value) VALUES('schema_version',?)",
                        (str(PROJECT_SCHEMA_VERSION),))

    def log(self, action: str, data: dict | None = None) -> None:
        with self.db() as con:
            con.execute("INSERT INTO history(action,data,created_at) VALUES(?,?,?)",
                        (action, json.dumps(data or {}), _now()))

    @property
    def name(self) -> str:
        return self.manifest["name"]

    def path(self, relative: str) -> Path:
        return safe_join(self.root, relative)

    def summary(self) -> dict[str, Any]:
        with self.db() as con:
            n_assets = con.execute("SELECT COUNT(*) FROM assets WHERE archived=0").fetchone()[0]
            n_versions = con.execute("SELECT COUNT(*) FROM audio_versions").fetchone()[0]
        return {**self.manifest, "root": str(self.root), "asset_count": n_assets,
                "version_count": n_versions}

    def _save_manifest(self) -> None:
        self.manifest["updated_at"] = _now()
        tmp = self.root / "project.json.tmp"
        tmp.write_text(json.dumps(self.manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.root / "project.json")

    def rename(self, new_name: str) -> None:
        if not new_name.strip():
            raise ProjectError("Name must not be empty")
        self.manifest["name"] = new_name.strip()
        self._save_manifest()
        self.log("rename", {"name": new_name})

    # ------------------------------------------------------------------ media
    def import_audio(self, src: Path, kind: str = "original", name: str | None = None,
                     tags: list[str] | None = None) -> dict[str, Any]:
        src = Path(src)
        if not src.is_file():
            raise ProjectError(f"File not found: {src}")
        if src.suffix.lower() not in audio_io.SUPPORTED_EXTENSIONS:
            raise ProjectError(f"Unsupported audio format: {src.suffix}")
        info = audio_io.probe(src)  # validates decodability
        digest = sha256_file(src)
        with self.db() as con:
            dup = con.execute("SELECT v.id, v.asset_id FROM audio_versions v WHERE sha256=? AND parent_version_id IS NULL",
                              (digest,)).fetchone()
        if dup:
            return {**self.get_version(dup["id"]), "duplicate": True}
        asset_id, version_id = new_id("as_"), new_id("av_")
        rel = f"media/originals/{version_id}{src.suffix.lower()}"
        dst = self.path(rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        os.chmod(dst, stat.S_IREAD)  # originals are read-only
        if sha256_file(dst) != digest:
            dst.unlink(missing_ok=True)
            raise ProjectError("Integrity check failed after copy")
        with self.db() as con:
            con.execute("INSERT INTO assets(id,name,kind,tags,created_at) VALUES(?,?,?,?,?)",
                        (asset_id, name or src.stem, kind, json.dumps(tags or []), _now()))
            con.execute("""INSERT INTO audio_versions(id,asset_id,relative_path,sha256,sample_rate,channels,
                           duration_s,frames,codec,bit_depth,read_only,label,created_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,1,?,?)""",
                        (version_id, asset_id, rel, digest, info.sample_rate, info.channels, info.duration_s,
                         info.frames, info.codec, info.bit_depth, "original", _now()))
        self.log("import_audio", {"asset_id": asset_id, "version_id": version_id, "source_name": src.name})
        return self.get_version(version_id)

    def add_derived_version(self, parent_version_id: str, file_path: Path, processing: list[dict],
                            label: str = "", asset_kind: str | None = None, asset_name: str | None = None) -> dict:
        """Register a new derived file (already written under media/derived/)."""
        parent = self.get_version(parent_version_id)
        rel = Path(file_path).resolve().relative_to(self.root.resolve()).as_posix()
        self.path(rel)
        info = audio_io.probe(file_path)
        vid = new_id("av_")
        asset_id = parent["asset_id"]
        with self.db() as con:
            if asset_kind:  # derived file is a new asset (e.g. stem)
                asset_id = new_id("as_")
                con.execute("INSERT INTO assets(id,name,kind,created_at) VALUES(?,?,?,?)",
                            (asset_id, asset_name or label, asset_kind, _now()))
            con.execute("""INSERT INTO audio_versions(id,asset_id,parent_version_id,relative_path,sha256,sample_rate,
                           channels,duration_s,frames,codec,bit_depth,processing,read_only,label,created_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,?,?)""",
                        (vid, asset_id, parent_version_id, rel, sha256_file(file_path), info.sample_rate,
                         info.channels, info.duration_s, info.frames, info.codec, info.bit_depth,
                         json.dumps(processing), label, _now()))
        self.log("derived_version", {"parent": parent_version_id, "version_id": vid, "label": label})
        return self.get_version(vid)

    def derived_path(self, filename: str) -> Path:
        p = self.path(f"media/derived/{filename}")
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def get_version(self, version_id: str) -> dict[str, Any]:
        with self.db() as con:
            r = con.execute("""SELECT v.*, a.name AS asset_name, a.kind AS asset_kind, a.tags AS tags
                               FROM audio_versions v JOIN assets a ON a.id=v.asset_id WHERE v.id=?""",
                            (version_id,)).fetchone()
        if not r:
            raise ProjectError(f"Unknown audio version: {version_id}")
        d = dict(r)
        d["processing"] = json.loads(d["processing"] or "[]")
        d["tags"] = json.loads(d["tags"] or "[]")
        d["read_only"] = bool(d["read_only"])
        return d

    def list_versions(self, query: str | None = None, include_archived: bool = False) -> list[dict]:
        sql = """SELECT v.id FROM audio_versions v JOIN assets a ON a.id=v.asset_id WHERE 1=1"""
        args: list[Any] = []
        if not include_archived:
            sql += " AND a.archived=0"
        if query:
            sql += " AND (a.name LIKE ? OR a.tags LIKE ? OR v.label LIKE ?)"
            args += [f"%{query}%"] * 3
        sql += " ORDER BY v.created_at"
        with self.db() as con:
            ids = [r[0] for r in con.execute(sql, args).fetchall()]
        return [self.get_version(i) for i in ids]

    def set_tags(self, asset_id: str, tags: list[str]) -> None:
        with self.db() as con:
            con.execute("UPDATE assets SET tags=? WHERE id=?", (json.dumps(sorted(set(tags))), asset_id))

    def verify_integrity(self) -> list[dict[str, Any]]:
        problems = []
        for v in self.list_versions(include_archived=True):
            p = self.path(v["relative_path"])
            if not p.exists():
                problems.append({"version_id": v["id"], "problem": "missing"})
            elif sha256_file(p) != v["sha256"]:
                problems.append({"version_id": v["id"], "problem": "hash_mismatch"})
        return problems

    # ------------------------------------------------------------------ lyrics / prompts
    def add_lyrics(self, text: str, language: str = "vi", note: str = "") -> dict:
        with self.db() as con:
            v = (con.execute("SELECT MAX(version) FROM lyrics").fetchone()[0] or 0) + 1
            lid = new_id("ly_")
            con.execute("INSERT INTO lyrics(id,version,language,text,note,created_at) VALUES(?,?,?,?,?,?)",
                        (lid, v, language, text, note, _now()))
        return {"id": lid, "version": v, "language": language, "text": text, "note": note}

    def list_lyrics(self) -> list[dict]:
        with self.db() as con:
            return [dict(r) for r in con.execute("SELECT * FROM lyrics ORDER BY version")]

    def add_prompt(self, kind: str, text: str, data: dict | None = None) -> dict:
        with self.db() as con:
            v = (con.execute("SELECT MAX(version) FROM prompts WHERE kind=?", (kind,)).fetchone()[0] or 0) + 1
            pid = new_id("pr_")
            con.execute("INSERT INTO prompts(id,version,kind,text,data,created_at) VALUES(?,?,?,?,?,?)",
                        (pid, v, kind, text, json.dumps(data or {}), _now()))
        return {"id": pid, "version": v, "kind": kind, "text": text, "data": data or {}}

    def list_prompts(self) -> list[dict]:
        with self.db() as con:
            rows = [dict(r) for r in con.execute("SELECT * FROM prompts ORDER BY kind, version")]
        for r in rows:
            r["data"] = json.loads(r["data"] or "{}")
        return rows

    def link_version(self, audio_version_id: str, lyrics_id: str | None = None, prompt_id: str | None = None,
                     user_rating: int | None = None, user_notes: str | None = None) -> dict:
        self.get_version(audio_version_id)
        if user_rating is not None and not (0 <= user_rating <= 5):
            raise ProjectError("user_rating must be 0..5")
        with self.db() as con:
            cur = con.execute("SELECT * FROM version_links WHERE audio_version_id=?", (audio_version_id,)).fetchone()
            d = dict(cur) if cur else {"audio_version_id": audio_version_id, "lyrics_id": None, "prompt_id": None,
                                       "user_rating": None, "user_notes": ""}
            for k, v in (("lyrics_id", lyrics_id), ("prompt_id", prompt_id), ("user_rating", user_rating),
                         ("user_notes", user_notes)):
                if v is not None:
                    d[k] = v
            con.execute("INSERT OR REPLACE INTO version_links VALUES(:audio_version_id,:lyrics_id,:prompt_id,"
                        ":user_rating,:user_notes)", d)
        return d

    def get_link(self, audio_version_id: str) -> dict | None:
        with self.db() as con:
            r = con.execute("SELECT * FROM version_links WHERE audio_version_id=?", (audio_version_id,)).fetchone()
        return dict(r) if r else None

    # ------------------------------------------------------------------ analysis cache
    def store_analysis(self, result: dict[str, Any]) -> str:
        rel = f"analysis/{result['analysis_type']}_{result['cache_key'][:24]}.json"
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
        with self.db() as con:
            con.execute("INSERT OR REPLACE INTO analyses VALUES(?,?,?,?,?,?,?,?)",
                        (result["cache_key"], result["id"], result.get("audio_version_id"), result["analysis_type"],
                         result["engine_id"], result["engine_version"], rel, _now()))
        return rel

    def cached_analysis(self, cache_key: str) -> dict[str, Any] | None:
        with self.db() as con:
            r = con.execute("SELECT relative_path FROM analyses WHERE cache_key=?", (cache_key,)).fetchone()
        if not r:
            return None
        p = self.path(r[0])
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def list_analyses(self, audio_version_id: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM analyses", []
        if audio_version_id:
            sql += " WHERE audio_version_id=?"
            args.append(audio_version_id)
        with self.db() as con:
            return [dict(r) for r in con.execute(sql + " ORDER BY created_at DESC", args)]

    def latest_analysis(self, audio_version_id: str, analysis_type: str) -> dict | None:
        with self.db() as con:
            r = con.execute("SELECT cache_key FROM analyses WHERE audio_version_id=? AND analysis_type=? "
                            "ORDER BY created_at DESC LIMIT 1", (audio_version_id, analysis_type)).fetchone()
        return self.cached_analysis(r[0]) if r else None

    # ------------------------------------------------------------------ AI Producer chat history
    def add_chat_message(self, role: str, content: str, provider: str = "", model: str = "") -> dict[str, Any]:
        mid = new_id("cm_")
        ts = _now()
        with self.db() as con:
            con.execute(
                "INSERT INTO chat_messages(id, role, content, provider, model, created_at) VALUES(?,?,?,?,?,?)",
                (mid, role, content, provider, model, ts),
            )
        return {"id": mid, "role": role, "content": content, "provider": provider, "model": model, "created_at": ts}

    def list_chat_messages(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.db() as con:
            rows = con.execute(
                "SELECT * FROM chat_messages ORDER BY created_at ASC LIMIT ?", (int(limit),)
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_chat_messages(self) -> None:
        with self.db() as con:
            con.execute("DELETE FROM chat_messages")

    # ------------------------------------------------------------------ backup / package
    def backup(self) -> Path:
        """Zip project metadata (DB, manifest, analysis). Media originals are included only in package()."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = self.path(f"backups/backup_{stamp}.zip")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            snap = self.root / "backups" / f".snap_{stamp}.sqlite"
            src = sqlite3.connect(self.root / "project.sqlite")
            dstc = sqlite3.connect(snap)
            src.backup(dstc)
            src.close()
            dstc.close()
            z.write(snap, "project.sqlite")
            snap.unlink()
            z.write(self.root / "project.json", "project.json")
            for f in (self.root / "analysis").glob("*.json") if (self.root / "analysis").exists() else []:
                z.write(f, f"analysis/{f.name}")
        return dst

    def package(self, dest_zip: Path) -> Path:
        """Full portable package including media (for moving to another machine)."""
        with self._lock, zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as z:
            for f in self.root.rglob("*"):
                if f.is_file() and "backups" not in f.relative_to(self.root).parts:
                    z.write(f, f.relative_to(self.root).as_posix())
        return dest_zip


class ProjectManager:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else projects_root()
        self.root.mkdir(parents=True, exist_ok=True)
        self._open: dict[str, Project] = {}
        self._lock = threading.Lock()

    def create(self, name: str, description: str = "") -> Project:
        if not name or not name.strip():
            raise ProjectError("Project name must not be empty")
        pid = new_id("pj_")
        folder = self.root / f"{slugify(name)}-{pid[3:11]}"
        for sub in ("media/originals", "media/derived", "analysis", "exports", "backups"):
            (folder / sub).mkdir(parents=True, exist_ok=True)
        manifest = {"id": pid, "name": name.strip(), "description": description, "created_at": _now(),
                    "updated_at": _now(), "schema_version": PROJECT_SCHEMA_VERSION, "archived": False,
                    "app": "AI Music Studio V2"}
        (folder / "project.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        p = Project(folder)
        p.log("create", {"name": name})
        with self._lock:
            self._open[pid] = p
        return p

    def list(self, include_archived: bool = False) -> list[dict[str, Any]]:
        out = []
        for mf in sorted(self.root.glob("*/project.json")):
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if m.get("archived") and not include_archived:
                continue
            out.append({**m, "root": str(mf.parent)})
        return sorted(out, key=lambda m: m.get("updated_at", ""), reverse=True)

    def get(self, project_id: str) -> Project:
        with self._lock:
            if project_id in self._open:
                return self._open[project_id]
        for m in self.list(include_archived=True):
            if m["id"] == project_id:
                p = Project(Path(m["root"]))
                with self._lock:
                    self._open[project_id] = p
                return p
        raise ProjectError(f"Unknown project: {project_id}")

    def duplicate(self, project_id: str, new_name: str) -> Project:
        src = self.get(project_id)
        pid = new_id("pj_")
        folder = self.root / f"{slugify(new_name)}-{pid[3:11]}"
        shutil.copytree(src.root, folder, ignore=shutil.ignore_patterns("backups"))
        (folder / "backups").mkdir(exist_ok=True)
        m = json.loads((folder / "project.json").read_text(encoding="utf-8"))
        m.update({"id": pid, "name": new_name, "created_at": _now(), "duplicated_from": project_id})
        (folder / "project.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
        return self.get(pid)

    def set_archived(self, project_id: str, archived: bool) -> None:
        p = self.get(project_id)
        p.manifest["archived"] = archived
        p._save_manifest()
