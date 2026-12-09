"""Local FastAPI Backend for AI Music Studio V2.

Security defaults:
  - Loopback binding only (127.0.0.1)
  - Per-session bearer token authentication (Authorization header or ?token= for media streaming)
  - Path traversal protection via Project.path() / safe_join()
"""

from __future__ import annotations

import os
import platform
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Any

import psutil
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from backend.core.config import APP_VERSION, Settings, data_root, logs_dir
from backend.core.i18n import get_translations
from backend.core.utils import PathSecurityError, setup_logging
from backend.engine_registry import EngineRegistry, build_default_registry
from backend.project_manager.manager import ProjectError, ProjectManager
from backend.services.analysis_service import register_default_jobs
from backend.task_manager import JobManager


class CreateProjectReq(BaseModel):
    name: str
    description: str = ""


class RenameProjectReq(BaseModel):
    name: str


class DuplicateProjectReq(BaseModel):
    name: str


class ArchiveProjectReq(BaseModel):
    archived: bool


class ImportPathReq(BaseModel):
    file_path: str
    kind: str = "original"
    name: str | None = None
    tags: list[str] = []


class AnalyzeReq(BaseModel):
    audio_version_id: str
    config: dict[str, Any] = {"melody": True, "bassline": True, "structure": True}
    force: bool = False


class TheoryAuditReq(BaseModel):
    audio_version_id: str
    genre: str = "pop"
    force: bool = False


class VocalAuditReq(BaseModel):
    audio_version_id: str
    force: bool = False


class SeparateReq(BaseModel):
    audio_version_id: str
    engine: str = "demucs"  # "demucs" | "roformer"
    model: str | None = None


class ArrangeMidiReq(BaseModel):
    style: str = "auto"
    follow_energy: bool = True
    suno_style_hint: str = ""
    create_preview_wav: bool = True
    keys_program: int | None = None
    guitar_program: int | None = None
    bass_program: int | None = None
    drums_enabled: bool = True
    soundfont: str | None = None


class KaraokeSyncReq(BaseModel):
    audio_version_id: str
    asr_model: str = "tiny"
    language: str = "vi"
    reference_lyrics: str = ""


class KaraokeSaveReq(BaseModel):
    lines: list[dict[str, Any]]


class VocalPolishReq(BaseModel):
    audio_version_id: str
    noise_gate_db: float = -42.0
    pitch_strength: float = 0.55
    eq_preset: str = "bright_studio"
    de_ess_amount: float = 0.45
    comp_preset: str = "balanced"
    reverb_preset: str = "ballad_hall"
    label: str = "vocal_studio_polished"


class VocalMixOverBeatReq(BaseModel):
    vocal_version_id: str
    beat_version_id: str
    vocal_gain_db: float = 0.5
    beat_gain_db: float = -1.5
    sync_shift_ms: float = -60.0
    polish_vocal: bool = True
    noise_gate_db: float = -42.0
    pitch_strength: float = 0.55
    eq_preset: str = "bright_studio"
    de_ess_amount: float = 0.45
    comp_preset: str = "balanced"
    reverb_preset: str = "ballad_hall"
    master_preset: str = "streaming_balanced_-14"
    label: str = "my_vocal_master"
    export_format: str = "mp3"


class CompareReq(BaseModel):
    version_ids: list[str] | None = None
    weights: dict[str, float] | None = None
    target_lufs: float = -14.0


class LyricsReq(BaseModel):
    text: str
    language: str = "vi"
    note: str = ""


class PromptReq(BaseModel):
    kind: str = "suno_style"
    text: str
    data: dict[str, Any] = {}


class LinkVersionReq(BaseModel):
    lyrics_id: str | None = None
    prompt_id: str | None = None
    user_rating: int | None = None
    user_notes: str | None = None


class SunoBuildReq(BaseModel):
    genre: str = "vpop_ballad"
    vocal_style: str = "female_warm"
    mood: str = "nostalgic, heartfelt"
    bpm: int | None = None
    key: str | None = None
    instruments: list[str] | None = None
    negative_instructions: list[str] | None = None
    structure: list[str] | None = None


class AgentRunReq(BaseModel):
    project_id: str
    goal: str
    mode: str = "advisor"
    version_id: str | None = None
    provider: str = "local_offline"
    model: str = "local-rule-advisor"
    endpoint: str | None = None


class ChatReq(BaseModel):
    message: str
    mode: str = "advisor"
    version_id: str | None = None
    provider: str = "local_offline"
    model: str = "local-rule-advisor"
    endpoint: str | None = None


class SetProviderKeyReq(BaseModel):
    provider: str
    api_key: str


class CustomProviderReq(BaseModel):
    id: str
    name: str
    endpoint: str
    default_model: str
    kind: str = "openai_compatible"
    requires_key: bool = True
    api_key: str | None = None


class TestProviderReq(BaseModel):
    provider: str
    model: str = ""
    endpoint: str | None = None


class VietnameseAuditReq(BaseModel):
    reference_lyrics: str
    audio_version_id: str | None = None
    run_asr: bool = False
    asr_model: str = "tiny"


class AudioEditReq(BaseModel):
    ops: list[dict[str, Any]]
    label: str = "edit"


class MasterRenderReq(BaseModel):
    preset: str | None = None
    steps: list[dict[str, Any]] | None = None
    label: str = "master"
    export_format: str = "wav"


class SurgicalRepairReq(BaseModel):
    source_version_id: str
    vocal_fixes: list[dict[str, Any]] = []
    bass_clash_regions: list[dict[str, Any]] = []
    bass_attenuation_db: float = -6.0
    stem_gains_db: dict[str, float] = {"vocals": 0.5, "drums": 0.0, "bass": -0.5, "other": 0.0}
    polish_vocals: bool = True
    master_preset: str = "streaming_balanced_-14"
    label: str = "repaired_master"
    export_format: str = "wav"


class ReaperExportReq(BaseModel):
    version_ids: list[str] | None = None
    include_theory_markers: bool = True


class ComposeReq(BaseModel):
    tonic: str = "C"
    scale: str = "major"
    mood: str = "ballad"
    bpm: float = 96.0
    bars: int = 8
    seed: int = 42


class DnaMidiReq(BaseModel):
    sequence: str = "ATCGATCGTTAG"
    bpm: float = 110.0


class EuclideanReq(BaseModel):
    pulses: int = 5
    steps: int = 8


class ToggleEngineReq(BaseModel):
    enabled: bool


def create_app(
    data_dir: Path | None = None,
    api_token: str | None = None,
) -> FastAPI:
    root = Path(data_dir) if data_dir else data_root()
    root.mkdir(parents=True, exist_ok=True)
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    setup_logging(log_dir)

    token = api_token or os.environ.get("AMS_API_TOKEN") or secrets.token_urlsafe(24)
    settings = Settings(root / "settings.json")
    pm = ProjectManager(root / "projects")
    registry: EngineRegistry = build_default_registry()
    jm = JobManager(
        db_path=root / "jobs.sqlite",
        max_light=int(settings.get("max_parallel_light_jobs", 2)),
        max_heavy=int(settings.get("max_parallel_heavy_jobs", 1)),
    )
    register_default_jobs(jm, pm)

    app = FastAPI(title="AI Music Studio V2 Local API", version=APP_VERSION)
    app.state.api_token = token
    app.state.settings = settings
    app.state.project_manager = pm
    app.state.engine_registry = registry
    app.state.job_manager = jm

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
            "app://.",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def require_auth(
        authorization: str | None = Header(default=None),
        token_q: str | None = Query(default=None, alias="token"),
    ) -> None:
        supplied = None
        if authorization and authorization.lower().startswith("bearer "):
            supplied = authorization[7:].strip()
        elif token_q:
            supplied = token_q.strip()
        if not supplied or not secrets.compare_digest(supplied, token):
            raise HTTPException(status_code=401, detail="Unauthorized: invalid or missing session token")

    @app.exception_handler(ProjectError)
    async def _project_err(_req, exc: ProjectError):
        code = 404 if "Unknown" in str(exc) else 400
        return JSONResponse(status_code=code, content={"detail": str(exc)})

    @app.exception_handler(PathSecurityError)
    async def _path_err(_req, exc: PathSecurityError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(KeyError)
    async def _key_err(_req, exc: KeyError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def _val_err(_req, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    # ------------------------------------------------------------------ health & system
    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "app": "AI Music Studio V2", "version": APP_VERSION, "mode": "local-first"}

    @app.get("/system/capabilities", dependencies=[Depends(require_auth)])
    def system_capabilities() -> dict[str, Any]:
        vm = psutil.virtual_memory()
        return {
            "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "python": platform.python_version(),
            "cpu_cores_physical": psutil.cpu_count(logical=False),
            "cpu_cores_logical": psutil.cpu_count(logical=True),
            "ram_total_gb": round(vm.total / 1e9, 2),
            "ram_available_gb": round(vm.available / 1e9, 2),
            "cuda_available": False,
            "ffmpeg_available": shutil.which("ffmpeg") is not None,
        }

    @app.get("/i18n/{lang}", dependencies=[Depends(require_auth)])
    def i18n(lang: str) -> dict[str, Any]:
        return {"lang": lang, "strings": get_translations(lang)}

    # ------------------------------------------------------------------ settings
    @app.get("/settings", dependencies=[Depends(require_auth)])
    def get_settings() -> dict[str, Any]:
        return settings.all()

    @app.patch("/settings", dependencies=[Depends(require_auth)])
    def patch_settings(payload: dict[str, Any]) -> dict[str, Any]:
        return settings.update(payload)

    # ------------------------------------------------------------------ engines
    @app.get("/engines", dependencies=[Depends(require_auth)])
    def list_engines(capability: str | None = None) -> list[dict[str, Any]]:
        return registry.list(capability=capability)

    @app.post("/engines/diagnose", dependencies=[Depends(require_auth)])
    def diagnose_engines() -> list[dict[str, Any]]:
        return registry.diagnose_all()

    @app.post("/engines/{engine_id}/toggle", dependencies=[Depends(require_auth)])
    def toggle_engine(engine_id: str, req: ToggleEngineReq) -> dict[str, Any]:
        return registry.set_enabled(engine_id, req.enabled)

    # ------------------------------------------------------------------ projects
    @app.get("/projects", dependencies=[Depends(require_auth)])
    def list_projects(include_archived: bool = False) -> list[dict[str, Any]]:
        return pm.list(include_archived=include_archived)

    @app.post("/projects", status_code=201, dependencies=[Depends(require_auth)])
    def create_project(req: CreateProjectReq) -> dict[str, Any]:
        return pm.create(req.name, req.description).summary()

    @app.get("/projects/{project_id}", dependencies=[Depends(require_auth)])
    def get_project(project_id: str) -> dict[str, Any]:
        p = pm.get(project_id)
        return {**p.summary(), "versions": p.list_versions(), "analyses": p.list_analyses()}

    @app.post("/projects/{project_id}/rename", dependencies=[Depends(require_auth)])
    def rename_project(project_id: str, req: RenameProjectReq) -> dict[str, Any]:
        p = pm.get(project_id)
        p.rename(req.name)
        return p.summary()

    @app.post("/projects/{project_id}/duplicate", status_code=201, dependencies=[Depends(require_auth)])
    def duplicate_project(project_id: str, req: DuplicateProjectReq) -> dict[str, Any]:
        return pm.duplicate(project_id, req.name).summary()

    @app.post("/projects/{project_id}/archive", dependencies=[Depends(require_auth)])
    def archive_project(project_id: str, req: ArchiveProjectReq) -> dict[str, Any]:
        pm.set_archived(project_id, req.archived)
        return pm.get(project_id).summary()

    @app.post("/projects/{project_id}/backup", dependencies=[Depends(require_auth)])
    def backup_project(project_id: str) -> dict[str, Any]:
        bk = pm.get(project_id).backup()
        return {"backup_path": str(bk), "size_bytes": bk.stat().st_size}

    # ------------------------------------------------------------------ assets & audio
    @app.post("/projects/{project_id}/assets/import-path", status_code=201, dependencies=[Depends(require_auth)])
    def import_asset_path(project_id: str, req: ImportPathReq) -> dict[str, Any]:
        return pm.get(project_id).import_audio(Path(req.file_path), kind=req.kind, name=req.name, tags=req.tags)

    @app.post("/projects/{project_id}/assets/upload", status_code=201, dependencies=[Depends(require_auth)])
    async def import_asset_upload(project_id: str, file: UploadFile = File(...), kind: str = "original") -> dict[str, Any]:
        suffix = Path(file.filename or "upload.wav").suffix.lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp_path = Path(tmp.name)
            shutil.copyfileobj(file.file, tmp)
        try:
            return pm.get(project_id).import_audio(tmp_path, kind=kind, name=Path(file.filename or "upload").stem)
        finally:
            tmp_path.unlink(missing_ok=True)

    @app.get("/projects/{project_id}/versions/{version_id}/audio", dependencies=[Depends(require_auth)])
    def stream_audio(project_id: str, version_id: str):
        p = pm.get(project_id)
        v = p.get_version(version_id)
        fp = p.path(v["relative_path"])
        return FileResponse(fp, filename=fp.name)

    @app.get("/projects/{project_id}/versions/{version_id}/waveform", dependencies=[Depends(require_auth)])
    def get_waveform(project_id: str, version_id: str, bins: int = 800) -> dict[str, Any]:
        import json
        from engines.common import audio_io
        from engines.music_intelligence.librosa_engine import compute_waveform_peaks

        bins = max(64, min(2000, int(bins)))
        p = pm.get(project_id)
        v = p.get_version(version_id)
        cache_p = p.path(f"analysis/waveform_{v['sha256'][:16]}_{bins}.json")
        if cache_p.exists():
            return json.loads(cache_p.read_text(encoding="utf-8"))
        y, sr = audio_io.load(p.path(v["relative_path"]), mono=True)
        wf = compute_waveform_peaks(y, sr, n_bins=bins)
        cache_p.parent.mkdir(parents=True, exist_ok=True)
        cache_p.write_text(json.dumps(wf), encoding="utf-8")
        return wf

    @app.post("/projects/{project_id}/versions/{version_id}/export-midi", dependencies=[Depends(require_auth)])
    def export_midi(project_id: str, version_id: str) -> dict[str, Any]:
        from engines.music_intelligence.midi_export import export_analysis_to_midi

        p = pm.get(project_id)
        v = p.get_version(version_id)
        an = p.latest_analysis(version_id, "music_intelligence")
        if not an:
            raise HTTPException(status_code=400, detail="No music_intelligence analysis found for this version")
        fname = f"{v['id']}_analysis.mid"
        dest = p.path(f"exports/{fname}")
        meta = export_analysis_to_midi(an["data"], dest)
        meta["download_url"] = f"/projects/{project_id}/exports/{fname}"
        return meta

    @app.get("/projects/{project_id}/exports/{filename}", dependencies=[Depends(require_auth)])
    def download_export(project_id: str, filename: str):
        p = pm.get(project_id)
        fp = p.path(f"exports/{filename}")
        if not fp.is_file():
            raise HTTPException(status_code=404, detail="Export file not found")
        return FileResponse(fp, filename=fp.name)

    @app.get("/projects/{project_id}/analyses", dependencies=[Depends(require_auth)])
    def list_analyses(project_id: str, audio_version_id: str | None = None) -> list[dict[str, Any]]:
        p = pm.get(project_id)
        rows = p.list_analyses(audio_version_id=audio_version_id)
        return [p.cached_analysis(r["cache_key"]) or r for r in rows]

    @app.post("/projects/{project_id}/analyze", status_code=202, dependencies=[Depends(require_auth)])
    def start_analysis(project_id: str, req: AnalyzeReq) -> dict[str, Any]:
        pm.get(project_id).get_version(req.audio_version_id)  # validate existence upfront
        return jm.submit(
            "music_intelligence.analyze",
            params={"project_id": project_id, "audio_version_id": req.audio_version_id,
                    "config": req.config, "force": req.force},
        )

    @app.post("/projects/{project_id}/theory-audit", status_code=202, dependencies=[Depends(require_auth)])
    def start_theory_audit(project_id: str, req: TheoryAuditReq) -> dict[str, Any]:
        pm.get(project_id).get_version(req.audio_version_id)
        return jm.submit(
            "music_theory.audit",
            params={"project_id": project_id, "audio_version_id": req.audio_version_id,
                    "genre": req.genre, "force": req.force},
        )

    @app.post("/projects/{project_id}/versions/{version_id}/detect-ai", dependencies=[Depends(require_auth)])
    def detect_ai_for_version(project_id: str, version_id: str, force: bool = False) -> dict[str, Any]:
        from backend.core.utils import new_id, stable_hash
        from engines.ai_detector import ENGINE_ID, ENGINE_VERSION, detect_ai_music

        p = pm.get(project_id)
        v = p.get_version(version_id)
        ck = stable_hash({"sha": v.get("sha256"), "engine": ENGINE_ID, "ver": ENGINE_VERSION})
        if not force:
            cached = p.cached_analysis(ck)
            if cached:
                return cached
        audio_p = p.path(v["relative_path"])
        try:
            res = detect_ai_music(audio_p, threads=int(settings.get("cpu_threads", 8)))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"AI Music Detector error: {exc}")
        record = {
            "id": new_id("an_"),
            "audio_version_id": version_id,
            "analysis_type": "ai_detection",
            "engine_id": ENGINE_ID,
            "engine_version": ENGINE_VERSION,
            "model_version": str(res.get("model") or ""),
            "config": {},
            "input_hash": str(v.get("sha256") or ""),
            "cache_key": ck,
            "duration_s": float(res.get("duration_s") or 0.0),
            "confidence": None,
            "warnings": [],
            "data": res,
        }
        p.store_analysis(record)
        return record

    @app.post("/projects/{project_id}/vocal-audit", status_code=202, dependencies=[Depends(require_auth)])
    def start_vocal_audit(project_id: str, req: VocalAuditReq) -> dict[str, Any]:
        pm.get(project_id).get_version(req.audio_version_id)
        return jm.submit(
            "vocal.analyze",
            params={"project_id": project_id, "audio_version_id": req.audio_version_id, "force": req.force},
        )

    @app.post("/projects/{project_id}/separate", status_code=202, dependencies=[Depends(require_auth)])
    def start_separation(project_id: str, req: SeparateReq) -> dict[str, Any]:
        pm.get(project_id).get_version(req.audio_version_id)
        if req.engine == "roformer":
            return jm.submit(
                "separation.roformer",
                params={"project_id": project_id, "audio_version_id": req.audio_version_id,
                        "model": req.model or "model_mel_band_roformer_ep_3005_sdr_11.4360.ckpt",
                        "threads": int(settings.get("cpu_threads", 8))},
            )
        return jm.submit(
            "separation.demucs",
            params={"project_id": project_id, "audio_version_id": req.audio_version_id,
                    "model": req.model or "htdemucs", "threads": int(settings.get("cpu_threads", 8))},
        )

    @app.post("/projects/{project_id}/versions/{version_id}/transcribe-midi", status_code=202, dependencies=[Depends(require_auth)])
    def start_polyphonic_midi(project_id: str, version_id: str) -> dict[str, Any]:
        pm.get(project_id).get_version(version_id)
        return jm.submit(
            "transcription.basic_pitch",
            params={"project_id": project_id, "audio_version_id": version_id},
        )

    @app.get("/instruments/catalog", dependencies=[Depends(require_auth)])
    def get_instrument_catalog() -> dict[str, Any]:
        from engines.composition.soundfont_renderer import INSTRUMENT_CATALOG, find_fluidsynth_exe, list_soundfonts

        exe = find_fluidsynth_exe()
        sfs = list_soundfonts()
        return {
            "fluidsynth_ready": exe is not None and len(sfs) > 0,
            "fluidsynth_exe": str(exe) if exe else None,
            "soundfonts": sfs,
            "catalog": INSTRUMENT_CATALOG,
        }

    @app.post("/projects/{project_id}/versions/{version_id}/arrange-midi", status_code=201, dependencies=[Depends(require_auth)])
    def arrange_midi(project_id: str, version_id: str, req: ArrangeMidiReq) -> dict[str, Any]:
        from engines.composition.arranger import generate_arrangement_midi

        p = pm.get(project_id)
        v = p.get_version(version_id)
        an = p.latest_analysis(version_id, "music_intelligence")
        if not an:
            raise HTTPException(status_code=400, detail="Chạy Phân tích Âm nhạc trước để có hợp âm & BPM.")
        # Auto-pick Suno style prompt hint from project if caller did not pass one
        hint = req.suno_style_hint
        if not hint:
            prompts = p.list_prompts()
            if prompts:
                hint = str(prompts[0].get("text") or "")
        fname = f"{v['id']}_arrangement_{req.style}.mid"
        dest_mid = p.path(f"exports/{fname}")
        prev_wav = p.derived_path(f"{v['id']}_arrangement_{req.style}_studio.wav") if req.create_preview_wav else None
        res = generate_arrangement_midi(
            an["data"], dest_mid, style=req.style, preview_wav=prev_wav,
            suno_style_hint=hint, follow_energy=req.follow_energy,
            keys_program=req.keys_program,
            guitar_program=req.guitar_program,
            bass_program=req.bass_program,
            drums_enabled=req.drums_enabled,
            soundfont=req.soundfont,
        )
        res["download_url"] = f"/projects/{project_id}/exports/{fname}"
        if prev_wav and prev_wav.exists():
            sf_tag = "sf2" if (res.get("soundfont_render") or {}).get("used_soundfont") else "synth"
            pv = p.add_derived_version(
                version_id, prev_wav,
                processing=[{"op": "smart_arranger", "style": res["style"], "render": sf_tag, "follow_energy": req.follow_energy}],
                label=f"beat:{res['style']}_{sf_tag}",
            )
            res["preview_version"] = pv
        return res

    # ------------------------------------------------------------------ jobs
    @app.get("/jobs", dependencies=[Depends(require_auth)])
    def list_jobs(limit: int = 50, status: str | None = None) -> list[dict[str, Any]]:
        return jm.list(limit=limit, status=status)

    @app.get("/jobs/{job_id}", dependencies=[Depends(require_auth)])
    def get_job(job_id: str) -> dict[str, Any]:
        return jm.get(job_id)

    @app.post("/jobs/{job_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_job(job_id: str) -> dict[str, Any]:
        return jm.cancel(job_id)

    # ------------------------------------------------------------------ Phase 5: Comparison Lab, Suno Studio & AI Producer
    @app.post("/projects/{project_id}/compare", dependencies=[Depends(require_auth)])
    def compare_versions(project_id: str, req: CompareReq) -> dict[str, Any]:
        from engines.comparison import compare_project_versions

        return compare_project_versions(
            pm.get(project_id), version_ids=req.version_ids, weights=req.weights, target_lufs=req.target_lufs
        )

    @app.get("/projects/{project_id}/lyrics", dependencies=[Depends(require_auth)])
    def list_lyrics(project_id: str) -> list[dict[str, Any]]:
        return pm.get(project_id).list_lyrics()

    @app.post("/projects/{project_id}/lyrics", status_code=201, dependencies=[Depends(require_auth)])
    def add_lyrics(project_id: str, req: LyricsReq) -> dict[str, Any]:
        return pm.get(project_id).add_lyrics(req.text, language=req.language, note=req.note)

    @app.get("/projects/{project_id}/prompts", dependencies=[Depends(require_auth)])
    def list_prompts(project_id: str) -> list[dict[str, Any]]:
        return pm.get(project_id).list_prompts()

    @app.post("/projects/{project_id}/prompts", status_code=201, dependencies=[Depends(require_auth)])
    def add_prompt(project_id: str, req: PromptReq) -> dict[str, Any]:
        return pm.get(project_id).add_prompt(req.kind, req.text, data=req.data)

    @app.post("/projects/{project_id}/versions/{version_id}/link", dependencies=[Depends(require_auth)])
    def link_version(project_id: str, version_id: str, req: LinkVersionReq) -> dict[str, Any]:
        return pm.get(project_id).link_version(
            version_id, lyrics_id=req.lyrics_id, prompt_id=req.prompt_id,
            user_rating=req.user_rating, user_notes=req.user_notes,
        )

    @app.get("/suno/presets", dependencies=[Depends(require_auth)])
    def suno_presets() -> dict[str, Any]:
        from integrations.suno import GENRE_PRESETS, VOCAL_PRESETS

        return {"genres": GENRE_PRESETS, "vocals": VOCAL_PRESETS}

    @app.post("/suno/build-prompt", dependencies=[Depends(require_auth)])
    def suno_build_prompt(req: SunoBuildReq) -> dict[str, Any]:
        from integrations.suno import build_suno_prompt

        return build_suno_prompt(**req.model_dump())

    @app.post("/projects/{project_id}/versions/{version_id}/suno-plan", dependencies=[Depends(require_auth)])
    def suno_regen_plan(project_id: str, version_id: str, current_prompt: str = "") -> dict[str, Any]:
        from integrations.suno import build_regeneration_plan

        p = pm.get(project_id)
        p.get_version(version_id)
        mi = p.latest_analysis(version_id, "music_intelligence")
        th = p.latest_analysis(version_id, "music_theory")
        voc = p.latest_analysis(version_id, "vocal")
        return build_regeneration_plan(
            mi_data=(mi or {}).get("data"),
            theory_data=(th or {}).get("data"),
            vocal_data=(voc or {}).get("data"),
            current_style_prompt=current_prompt,
        )

    from ai.providers.base import CustomProviderStore, all_providers, test_connectivity
    from ai.providers.secrets import SecretStore
    from ai.tools.registry import AIToolRegistry, ToolDef

    secret_store = SecretStore(root / "secrets.json")
    custom_providers = CustomProviderStore(root / "custom_providers.json")
    ai_tools = AIToolRegistry()
    ai_tools.register(ToolDef(
        name="analyze_audio",
        description="Submit local Music Intelligence analysis job",
        permission="compute_local",
        fn=lambda a: jm.submit("music_intelligence.analyze", params={"project_id": a["project_id"], "audio_version_id": a["audio_version_id"]}),
    ))
    ai_tools.register(ToolDef(
        name="analyze_music_theory",
        description="Submit Music Theory Doctor audit job",
        permission="compute_local",
        fn=lambda a: jm.submit("music_theory.audit", params={"project_id": a["project_id"], "audio_version_id": a["audio_version_id"], "genre": a.get("genre", "pop")}),
    ))
    ai_tools.register(ToolDef(
        name="analyze_vocal",
        description="Submit Vocal Doctor pitch/vibrato audit job",
        permission="compute_local",
        fn=lambda a: jm.submit("vocal.analyze", params={"project_id": a["project_id"], "audio_version_id": a["audio_version_id"]}),
    ))
    ai_tools.register(ToolDef(
        name="diagnose_engines",
        description="Run health checks on registered local engines",
        permission="read_only",
        fn=lambda _a: {"engines": registry.diagnose_all(), "summary": f"Diagnosed {len(registry.list())} engines"},
    ))

    def _tool_master_audio(a: dict[str, Any]) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp import PRESETS, render_dsp_chain

        p = pm.get(a["project_id"])
        vid = a["audio_version_id"]
        v = p.get_version(vid)
        preset = str(a.get("preset") or "streaming_balanced_-14")
        steps = PRESETS.get(preset, PRESETS["streaming_balanced_-14"])
        dst = p.derived_path(f"{new_id('ms_')}.mp3")
        rep = render_dsp_chain(p.path(v["relative_path"]), dst, steps)
        nv = p.add_derived_version(vid, dst, processing=steps, label=str(a.get("label") or f"ai_{preset}"))
        af = rep["after"]
        return {"version_id": nv["id"], "label": nv["label"], "summary": f"Mastered '{nv['label']}' -> {af['integrated_lufs']} LUFS, True Peak {af['true_peak_dbtp']} dBTP, Clip {af['clipped_samples']}"}

    def _tool_repair_and_remix(a: dict[str, Any]) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp.repair import attenuate_clash_regions, remix_stems_and_master, repair_vocal_pitch_segments

        p = pm.get(a["project_id"])
        src_vid = a.get("source_version_id") or a["audio_version_id"]
        all_v = p.list_versions()
        stems: dict[str, Path] = {}
        for v in all_v:
            if v.get("parent_version_id") == src_vid and str(v.get("label", "")).startswith("stem:") and not str(v.get("label")).endswith("_repaired"):
                stems[v["label"].split(":", 1)[1]] = p.path(v["relative_path"])
        if not stems:
            raise RuntimeError("Chưa có stem tách sẵn cho phiên bản này. Hãy chạy Tách 4 Stems trước.")

        # Auto-derive fixes from latest Vocal Doctor (on vocals stem) & Theory Doctor if requested
        vocal_fixes = list(a.get("vocal_fixes") or [])
        bass_regions = list(a.get("bass_clash_regions") or [])
        if a.get("auto_from_analyses", True) and not vocal_fixes:
            vs = next((v for v in all_v if v.get("parent_version_id") == src_vid and v.get("label") == "stem:vocals"), None)
            van = p.latest_analysis(vs["id"], "vocal") if vs else p.latest_analysis(src_vid, "vocal")
            for pi in ((van or {}).get("data") or {}).get("pitch_issues", [])[:8]:
                vocal_fixes.append({"start": pi["start"], "end": pi["end"], "cents_shift": -float(pi["cents_offset"])})
        if a.get("auto_from_analyses", True) and not bass_regions:
            tan = p.latest_analysis(src_vid, "music_theory")
            for f in ((tan or {}).get("data") or {}).get("findings", []):
                if f.get("rule_id") == "harmony.bass_chord_conflict" and f.get("category") in ("confirmed_technical_issue", "likely_issue"):
                    bass_regions.append({"start": f["start"], "end": f["end"]})

        if vocal_fixes and "vocals" in stems:
            vdst = p.derived_path(f"{new_id('vfix_')}.wav")
            repair_vocal_pitch_segments(stems["vocals"], vdst, vocal_fixes)
            p.add_derived_version(src_vid, vdst, processing=[{"op": "ai_vocal_pitch_repair"}], label="stem:vocals_repaired")
            stems["vocals"] = vdst
        if bass_regions and "bass" in stems:
            bdst = p.derived_path(f"{new_id('bfix_')}.wav")
            attenuate_clash_regions(stems["bass"], bdst, bass_regions, attenuation_db=-6.0)
            p.add_derived_version(src_vid, bdst, processing=[{"op": "ai_bass_attenuate"}], label="stem:bass_repaired")
            stems["bass"] = bdst

        out_p = p.derived_path(f"{new_id('rmx_')}.mp3")
        preset = str(a.get("master_preset") or "streaming_balanced_-14")
        rep = remix_stems_and_master(stems, out_p, stem_gains_db={"vocals": 0.5, "drums": 0.0, "bass": -0.5, "other": 0.0}, polish_vocals=True, master_preset=preset)
        lbl = str(a.get("label") or "AI_Autopilot_Repaired")
        nv = p.add_derived_version(src_vid, out_p, processing=[{"op": "ai_autopilot_repair_remix", "preset": preset}], label=lbl)
        af = rep["after_master"]
        return {"version_id": nv["id"], "label": lbl, "summary": f"Đã sửa {len(vocal_fixes)} điểm vocal + {len(bass_regions)} điểm bass & xuất '{lbl}' ({af['integrated_lufs']} LUFS, True Peak {af['true_peak_dbtp']} dBTP, Clip {af['clipped_samples']})"}

    ai_tools.register(ToolDef(
        name="master_audio",
        description="Render non-destructive Mastering DSP chain (streaming_balanced_-14 / ballad_dynamic_-16)",
        permission="modify_project",
        fn=_tool_master_audio,
    ))
    ai_tools.register(ToolDef(
        name="repair_and_remix",
        description="Surgically fix vocal pitch issues + attenuate bass clashes on separated stems, remix all 4 stems & master to MP3",
        permission="modify_project",
        fn=_tool_repair_and_remix,
    ))

    @app.get("/ai/providers", dependencies=[Depends(require_auth)])
    def list_ai_providers() -> dict[str, Any]:
        return {
            "providers": all_providers(custom_providers),
            "configured_keys_masked": secret_store.list_masked(),
            "tools": ai_tools.list(),
        }

    @app.post("/ai/providers/key", dependencies=[Depends(require_auth)])
    def set_provider_key(req: SetProviderKeyReq) -> dict[str, Any]:
        secret_store.set(req.provider, req.api_key)
        return {"ok": True, "configured_keys_masked": secret_store.list_masked()}

    @app.post("/ai/providers/custom", status_code=201, dependencies=[Depends(require_auth)])
    def add_custom_provider(req: CustomProviderReq) -> dict[str, Any]:
        rec = custom_providers.upsert(
            pid=req.id, name=req.name, endpoint=req.endpoint,
            default_model=req.default_model, kind=req.kind, requires_key=req.requires_key,
        )
        if req.api_key and req.api_key.strip():
            secret_store.set(rec["id"], req.api_key.strip())
        return {"provider": rec, "providers": all_providers(custom_providers),
                "configured_keys_masked": secret_store.list_masked()}

    @app.delete("/ai/providers/custom/{provider_id}", dependencies=[Depends(require_auth)])
    def delete_custom_provider(provider_id: str) -> dict[str, Any]:
        custom_providers.delete(provider_id)
        return {"ok": True, "providers": all_providers(custom_providers)}

    @app.post("/ai/providers/test", dependencies=[Depends(require_auth)])
    def test_provider(req: TestProviderReq) -> dict[str, Any]:
        from ai.providers.base import ProviderConfig

        return test_connectivity(
            ProviderConfig(provider=req.provider, model=req.model, endpoint=req.endpoint),
            secret_store,
            custom_providers,
        )

    @app.post("/ai/agent/run", dependencies=[Depends(require_auth)])
    def run_agent(req: AgentRunReq) -> dict[str, Any]:
        from ai.agents.producer import run_producer_agent
        from ai.providers.base import ProviderConfig

        try:
            return run_producer_agent(
                project=pm.get(req.project_id),
                goal=req.goal,
                mode=req.mode,
                version_id=req.version_id,
                provider_cfg=ProviderConfig(provider=req.provider, model=req.model, endpoint=req.endpoint),
                secrets=secret_store,
                tools=ai_tools,
                allow_cloud=bool(settings.get("allow_cloud_upload_lyrics", False)),
                custom_store=custom_providers,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    @app.get("/projects/{project_id}/chat", dependencies=[Depends(require_auth)])
    def get_project_chat(project_id: str) -> list[dict[str, Any]]:
        return pm.get(project_id).list_chat_messages(limit=50)

    @app.post("/projects/{project_id}/chat", dependencies=[Depends(require_auth)])
    def send_project_chat(project_id: str, req: ChatReq) -> dict[str, Any]:
        from ai.agents.producer import chat_with_producer
        from ai.providers.base import ProviderConfig

        try:
            return chat_with_producer(
                project=pm.get(project_id),
                user_message=req.message,
                mode=req.mode,
                version_id=req.version_id,
                provider_cfg=ProviderConfig(provider=req.provider, model=req.model, endpoint=req.endpoint),
                secrets=secret_store,
                tools=ai_tools,
                allow_cloud=bool(settings.get("allow_cloud_upload_lyrics", False)),
                custom_store=custom_providers,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    @app.delete("/projects/{project_id}/chat", dependencies=[Depends(require_auth)])
    def clear_project_chat(project_id: str) -> dict[str, Any]:
        pm.get(project_id).clear_chat_messages()
        return {"ok": True}

    # ------------------------------------------------------------------ Phase 6, 7, 8: Vietnamese, Audio Editor, REAPER, DSP Mixing/Mastering
    @app.post("/projects/{project_id}/vietnamese-audit", dependencies=[Depends(require_auth)])
    def vietnamese_audit(project_id: str, req: VietnameseAuditReq) -> dict[str, Any]:
        from engines.vietnamese import analyze_vietnamese_vocal

        p = pm.get(project_id)
        mel_notes: list[dict[str, Any]] = []
        audio_p = None
        if req.audio_version_id:
            v = p.get_version(req.audio_version_id)
            audio_p = p.path(v["relative_path"])
            mi = p.latest_analysis(req.audio_version_id, "music_intelligence")
            if mi:
                mel_notes = mi["data"].get("melody_notes") or []
        return analyze_vietnamese_vocal(
            reference_lyrics=req.reference_lyrics,
            melody_notes=mel_notes,
            audio_path=audio_p,
            run_asr=req.run_asr,
            asr_model=req.asr_model,
            threads=int(settings.get("cpu_threads", 8)),
        )

    @app.post("/projects/{project_id}/versions/{version_id}/edit", status_code=201, dependencies=[Depends(require_auth)])
    def edit_audio_version(project_id: str, version_id: str, req: AudioEditReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.editing import render_edit_chain

        p = pm.get(project_id)
        v = p.get_version(version_id)
        dst = p.derived_path(f"{new_id('ed_')}.wav")
        meta = render_edit_chain(p.path(v["relative_path"]), dst, req.ops)
        new_v = p.add_derived_version(version_id, dst, processing=req.ops, label=req.label)
        return {"version": new_v, "edit_meta": meta}

    @app.get("/reaper/detect", dependencies=[Depends(require_auth)])
    def reaper_detect() -> dict[str, Any]:
        from integrations.reaper import detect_reaper

        return detect_reaper()

    def _build_reaper_session(project_id: str, req: ReaperExportReq) -> dict[str, Any]:
        import pretty_midi
        from integrations.reaper import export_reaper_project

        p = pm.get(project_id)
        all_v = p.list_versions()
        selected = [v for v in all_v if not req.version_ids or v["id"] in req.version_ids]
        tracks = [
            {"name": f"{v['asset_name']} ({v['label']})", "file_path": str(p.path(v["relative_path"])),
             "duration_s": v["duration_s"]}
            for v in selected
        ]
        markers: list[dict[str, Any]] = []
        tempo_bpm = 120.0
        if selected:
            mi = p.latest_analysis(selected[0]["id"], "music_intelligence")
            if mi and mi["data"].get("tempo", {}).get("global_bpm"):
                tempo_bpm = float(mi["data"]["tempo"]["global_bpm"])
            if req.include_theory_markers:
                th = p.latest_analysis(selected[0]["id"], "music_theory")
                for f in (th or {}).get("data", {}).get("findings", []):
                    markers.append({"time": f["start"], "label": f["title"], "category": f["category"]})

        # Auto-include exported MIDI files, exploding multi-track arrangements into separate per-instrument MIDI tracks
        exports_dir = p.path("exports")
        split_dir = exports_dir / "midi_tracks"
        midi_tracks: list[dict[str, Any]] = []
        if exports_dir.is_dir():
            dur_ref = float(selected[0]["duration_s"]) if selected else 180.0
            for mf in sorted(exports_dir.glob("*.mid")):
                exploded = False
                if "_arrangement_" in mf.name:
                    try:
                        pm_obj = pretty_midi.PrettyMIDI(str(mf))
                        if len(pm_obj.instruments) > 1:
                            split_dir.mkdir(parents=True, exist_ok=True)
                            for idx_i, inst in enumerate(pm_obj.instruments):
                                if not inst.notes:
                                    continue
                                single = pretty_midi.PrettyMIDI(initial_tempo=tempo_bpm)
                                single.instruments.append(inst)
                                clean_name = (inst.name or f"Track_{idx_i + 1}").replace(" ", "_")
                                out_m = split_dir / f"{mf.stem}_{clean_name}.mid"
                                single.write(str(out_m))
                                midi_tracks.append({"name": clean_name, "file_path": str(out_m), "duration_s": dur_ref})
                            exploded = True
                    except Exception:
                        exploded = False
                if not exploded:
                    midi_tracks.append({"name": mf.stem, "file_path": str(mf), "duration_s": dur_ref})

        fname = f"{p.id}_studio_session.rpp"
        res = export_reaper_project(
            p.path(f"exports/{fname}"), tracks=tracks, markers=markers,
            tempo_bpm=tempo_bpm, midi_tracks=midi_tracks,
        )
        res["download_url"] = f"/projects/{project_id}/exports/{fname}"
        return res

    @app.post("/projects/{project_id}/export-reaper", dependencies=[Depends(require_auth)])
    def reaper_export(project_id: str, req: ReaperExportReq) -> dict[str, Any]:
        return _build_reaper_session(project_id, req)

    @app.post("/projects/{project_id}/open-reaper", dependencies=[Depends(require_auth)])
    def reaper_open(project_id: str, req: ReaperExportReq) -> dict[str, Any]:
        from integrations.reaper import launch_reaper_project

        res = _build_reaper_session(project_id, req)
        try:
            launch = launch_reaper_project(Path(res["rpp_path"]))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {**res, **launch}

    @app.get("/dsp/presets", dependencies=[Depends(require_auth)])
    def dsp_presets() -> dict[str, Any]:
        from engines.dsp import PRESETS

        return {"presets": PRESETS}

    @app.post("/projects/{project_id}/versions/{version_id}/master", status_code=201, dependencies=[Depends(require_auth)])
    def render_master(project_id: str, version_id: str, req: MasterRenderReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp import PRESETS, render_dsp_chain

        p = pm.get(project_id)
        v = p.get_version(version_id)
        steps = req.steps if req.steps is not None else PRESETS.get(req.preset or "streaming_balanced_-14")
        if not steps:
            raise HTTPException(status_code=400, detail=f"Unknown preset: {req.preset}")
        ext = req.export_format.lower().lstrip(".")
        if ext not in ("wav", "flac", "mp3"):
            raise HTTPException(status_code=400, detail=f"Unsupported export format: {ext}")
        dst = p.derived_path(f"{new_id('ms_')}.{ext}")
        report = render_dsp_chain(p.path(v["relative_path"]), dst, steps)
        new_v = p.add_derived_version(version_id, dst, processing=steps, label=req.label)
        return {"version": new_v, "dsp_report": report}

    @app.post("/projects/{project_id}/repair-and-remix", status_code=201, dependencies=[Depends(require_auth)])
    def repair_and_remix(project_id: str, req: SurgicalRepairReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp.repair import attenuate_clash_regions, remix_stems_and_master, repair_vocal_pitch_segments

        p = pm.get(project_id)
        p.get_version(req.source_version_id)
        # Collect latest stems derived from source_version_id
        stems: dict[str, Path] = {}
        for v in p.list_versions():
            if v.get("parent_version_id") == req.source_version_id and str(v.get("label", "")).startswith("stem:"):
                sname = v["label"].split(":", 1)[1]
                stems[sname] = p.path(v["relative_path"])
        if not stems:
            raise HTTPException(status_code=400, detail="No separated stems found for source_version_id. Run Stem Separation first.")

        vocal_rep = None
        if req.vocal_fixes and "vocals" in stems:
            v_dst = p.derived_path(f"{new_id('vfix_')}.wav")
            vocal_rep = repair_vocal_pitch_segments(stems["vocals"], v_dst, req.vocal_fixes)
            p.add_derived_version(req.source_version_id, v_dst, processing=[{"op": "vocal_pitch_repair", "fixes": req.vocal_fixes}], label="stem:vocals_repaired")
            stems["vocals"] = v_dst

        bass_rep = None
        if req.bass_clash_regions and "bass" in stems:
            b_dst = p.derived_path(f"{new_id('bfix_')}.wav")
            bass_rep = attenuate_clash_regions(stems["bass"], b_dst, req.bass_clash_regions, attenuation_db=req.bass_attenuation_db)
            p.add_derived_version(req.source_version_id, b_dst, processing=[{"op": "bass_clash_attenuate", "regions": req.bass_clash_regions}], label="stem:bass_repaired")
            stems["bass"] = b_dst

        ext = req.export_format.lower().lstrip(".")
        if ext not in ("wav", "flac", "mp3"):
            raise HTTPException(status_code=400, detail=f"Unsupported export format: {ext}")
        out_p = p.derived_path(f"{new_id('rmx_')}.{ext}")
        rmx_rep = remix_stems_and_master(
            stems, out_p, stem_gains_db=req.stem_gains_db,
            polish_vocals=req.polish_vocals, master_preset=req.master_preset,
        )
        final_v = p.add_derived_version(
            req.source_version_id, out_p,
            processing=[{"op": "surgical_repair_and_remix", "preset": req.master_preset}],
            label=req.label,
        )
        return {"version": final_v, "vocal_repair": vocal_rep, "bass_repair": bass_rep, "remix_report": rmx_rep}

    # ------------------------------------------------------------------ Recording, Karaoke Teleprompter & Studio Vocal Chain
    @app.post("/projects/{project_id}/record-vocal", status_code=201, dependencies=[Depends(require_auth)])
    async def upload_recorded_vocal(
        project_id: str,
        file: UploadFile = File(...),
        label: str = "my_vocal_take",
    ) -> dict[str, Any]:
        import subprocess
        from backend.core.utils import new_id

        p = pm.get(project_id)
        raw_ext = Path(file.filename or "take.webm").suffix.lower() or ".webm"
        tmp_raw = p.path(f"temp/{new_id('rec_')}{raw_ext}")
        tmp_raw.parent.mkdir(parents=True, exist_ok=True)
        with tmp_raw.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                f.write(chunk)

        wav_dst = p.path(f"temp/{new_id('rec_')}.wav")
        try:
            if raw_ext == ".wav":
                wav_dst = tmp_raw
            else:
                res = subprocess.run(
                    ["ffmpeg", "-y", "-i", str(tmp_raw), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(wav_dst)],
                    capture_output=True, text=True, timeout=120, check=False,
                )
                if res.returncode != 0 or not wav_dst.exists():
                    raise HTTPException(status_code=400, detail=f"FFmpeg decode recording failed: {res.stderr[-250:]}")
            imported = p.import_audio(wav_dst, name=f"{label}.wav", label=label)
            return imported
        finally:
            if tmp_raw.exists():
                tmp_raw.unlink(missing_ok=True)
            if wav_dst != tmp_raw and wav_dst.exists():
                wav_dst.unlink(missing_ok=True)

    @app.get("/projects/{project_id}/karaoke-lyrics", dependencies=[Depends(require_auth)])
    def get_karaoke_lyrics(project_id: str) -> dict[str, Any]:
        import json

        p = pm.get(project_id)
        kf = p.path("karaoke_lyrics.json")
        if not kf.exists():
            return {"lines": [], "source": None}
        return json.loads(kf.read_text(encoding="utf-8"))

    @app.put("/projects/{project_id}/karaoke-lyrics", dependencies=[Depends(require_auth)])
    def save_karaoke_lyrics(project_id: str, req: KaraokeSaveReq) -> dict[str, Any]:
        import json

        p = pm.get(project_id)
        payload = {"lines": req.lines, "source": "user_edited"}
        p.path("karaoke_lyrics.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload

    @app.post("/projects/{project_id}/karaoke-lyrics/generate", dependencies=[Depends(require_auth)])
    def generate_karaoke_lyrics(project_id: str, req: KaraokeSyncReq) -> dict[str, Any]:
        import json
        from engines.vietnamese.analyzer import run_asr_subprocess

        p = pm.get(project_id)
        v = p.get_version(req.audio_version_id)
        audio_p = p.path(v["relative_path"])
        try:
            asr = run_asr_subprocess(
                audio_p, model=req.asr_model, language=req.language,
                threads=int(settings.get("cpu_threads", 8)),
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Whisper ASR error: {exc}")
        segs = asr.get("segments") or []
        lines: list[dict[str, Any]] = []
        ref_lines = [ln.strip() for ln in (req.reference_lyrics or "").splitlines() if ln.strip() and not ln.strip().startswith("[")]
        if ref_lines and segs:
            # Map user's clean Vietnamese lyrics across actual sung Whisper segments (skips intro/guitar solos automatically!)
            seg_durs = [max(0.25, float(s["end"]) - float(s["start"])) for s in segs]
            total_sung = sum(seg_durs)
            cum = [0.0]
            for d in seg_durs:
                cum.append(cum[-1] + d)

            def _sung_to_wall(pos: float) -> float:
                pos = max(0.0, min(total_sung, pos))
                for idx_s, d in enumerate(seg_durs):
                    if pos <= cum[idx_s + 1] or idx_s == len(seg_durs) - 1:
                        frac = (pos - cum[idx_s]) / max(d, 1e-6)
                        return float(segs[idx_s]["start"]) + frac * (float(segs[idx_s]["end"]) - float(segs[idx_s]["start"]))
                return float(segs[-1]["end"])

            weights = [max(1, len(ln.split())) for ln in ref_lines]
            total_w = float(sum(weights))
            acc_w = 0.0
            for txt, w in zip(ref_lines, weights):
                ls = round(_sung_to_wall((acc_w / total_w) * total_sung), 2)
                acc_w += w
                le = round(_sung_to_wall((acc_w / total_w) * total_sung), 2)
                lines.append({"start": ls, "end": max(ls + 0.5, le), "text": txt, "words": []})
        else:
            for s in segs:
                lines.append({
                    "start": float(s["start"]),
                    "end": float(s["end"]),
                    "text": str(s["text"]).strip(),
                    "words": s.get("words") or [],
                })
        payload = {"lines": lines, "source": f"whisper:{req.asr_model}", "audio_version_id": req.audio_version_id}
        p.path("karaoke_lyrics.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload

    @app.post("/projects/{project_id}/vocal-studio/polish", status_code=201, dependencies=[Depends(require_auth)])
    def vocal_studio_polish(project_id: str, req: VocalPolishReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp.vocal_studio import polish_vocal_track

        p = pm.get(project_id)
        v = p.get_version(req.audio_version_id)
        # Auto-detect project key for scale-aware pitch tune
        key_root_pc = None
        key_mode = "minor"
        for ver in p.list_versions():
            mi = p.latest_analysis(ver["id"], "music_intelligence")
            if mi and (mi.get("data") or {}).get("key"):
                k = mi["data"]["key"]
                key_root_pc = k.get("tonic_pc")
                key_mode = str(k.get("mode") or "minor")
                break
        dst = p.derived_path(f"{new_id('vp_')}.wav")
        rep = polish_vocal_track(
            p.path(v["relative_path"]), dst,
            noise_gate_db=req.noise_gate_db,
            pitch_strength=req.pitch_strength,
            key_root_pc=key_root_pc,
            key_mode=key_mode,
            eq_preset=req.eq_preset,
            de_ess_amount=req.de_ess_amount,
            comp_preset=req.comp_preset,
            reverb_preset=req.reverb_preset,
        )
        nv = p.add_derived_version(req.audio_version_id, dst, processing=[{"op": "vocal_studio_polish", **rep["settings"]}], label=req.label)
        return {"version": nv, "report": rep}

    @app.post("/projects/{project_id}/vocal-studio/mix-over-beat", status_code=201, dependencies=[Depends(require_auth)])
    def vocal_studio_mix(project_id: str, req: VocalMixOverBeatReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.dsp.vocal_studio import mix_vocal_with_beat

        p = pm.get(project_id)
        vv = p.get_version(req.vocal_version_id)
        bv = p.get_version(req.beat_version_id)
        key_root_pc = None
        key_mode = "minor"
        for ver in p.list_versions():
            mi = p.latest_analysis(ver["id"], "music_intelligence")
            if mi and (mi.get("data") or {}).get("key"):
                k = mi["data"]["key"]
                key_root_pc = k.get("tonic_pc")
                key_mode = str(k.get("mode") or "minor")
                break
        ext = req.export_format.lower().lstrip(".")
        if ext not in ("wav", "flac", "mp3"):
            raise HTTPException(status_code=400, detail=f"Unsupported export format: {ext}")
        dst = p.derived_path(f"{new_id('vmix_')}.{ext}")
        rep = mix_vocal_with_beat(
            p.path(vv["relative_path"]), p.path(bv["relative_path"]), dst,
            vocal_gain_db=req.vocal_gain_db,
            beat_gain_db=req.beat_gain_db,
            sync_shift_ms=req.sync_shift_ms,
            master_preset=req.master_preset,
            polish_vocal=req.polish_vocal,
            polish_kwargs={
                "noise_gate_db": req.noise_gate_db,
                "pitch_strength": req.pitch_strength,
                "key_root_pc": key_root_pc,
                "key_mode": key_mode,
                "eq_preset": req.eq_preset,
                "de_ess_amount": req.de_ess_amount,
                "comp_preset": req.comp_preset,
                "reverb_preset": req.reverb_preset,
            },
        )
        nv = p.add_derived_version(req.vocal_version_id, dst, processing=[{"op": "vocal_studio_mix", "beat_id": req.beat_version_id, "preset": req.master_preset}], label=req.label)
        return {"version": nv, "report": rep}

    # ------------------------------------------------------------------ Phase 9: AI Composer & Experimental Music Lab
    @app.post("/projects/{project_id}/compose", status_code=201, dependencies=[Depends(require_auth)])
    def compose_idea(project_id: str, req: ComposeReq) -> dict[str, Any]:
        from engines.composition import compose_song_idea

        p = pm.get(project_id)
        out = compose_song_idea(
            out_dir=p.path("exports"),
            tonic=req.tonic, scale=req.scale, mood=req.mood, bpm=req.bpm, bars=req.bars, seed=req.seed,
        )
        out["midi_download_url"] = f"/projects/{project_id}/exports/{out['midi_filename']}"
        if out.get("musicxml_filename"):
            out["musicxml_download_url"] = f"/projects/{project_id}/exports/{out['musicxml_filename']}"
        return out

    @app.post("/projects/{project_id}/music-lab/dna", status_code=201, dependencies=[Depends(require_auth)])
    def music_lab_dna(project_id: str, req: DnaMidiReq) -> dict[str, Any]:
        from backend.core.utils import new_id
        from engines.experimental import dna_to_midi

        p = pm.get(project_id)
        fname = f"{new_id('dna_')}.mid"
        res = dna_to_midi(req.sequence, p.path(f"exports/{fname}"), bpm=req.bpm)
        res["download_url"] = f"/projects/{project_id}/exports/{fname}"
        return res

    @app.post("/music-lab/euclidean", dependencies=[Depends(require_auth)])
    def music_lab_euclidean(req: EuclideanReq) -> dict[str, Any]:
        from engines.experimental import euclidean_rhythm

        pat = euclidean_rhythm(req.pulses, req.steps)
        return {"pulses": req.pulses, "steps": req.steps, "pattern": pat, "notation": "".join("x" if b else "." for b in pat)}

    return app


def run_server(host: str = "127.0.0.1", port: int = 18765) -> None:
    import uvicorn

    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("Local backend must bind to loopback (127.0.0.1) only")
    app = create_app()
    print(f"AMS_V2_BACKEND_READY http://{host}:{port} TOKEN={app.state.api_token}", flush=True)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_server(port=int(os.environ.get("AMS_API_PORT", "18765")))
