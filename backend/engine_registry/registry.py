"""Modular Engine Registry for AI Music Studio V2.

Every engine declares ID, version, capabilities, I/O schemas, hardware/runtime requirements,
supported platforms, code & model weight licenses, and an executable health check.
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from backend.core.config import REPO_ROOT


@dataclass
class EngineSpec:
    engine_id: str
    name: str
    version: str
    capabilities: list[str]
    input_schema: str
    output_schema: str
    hardware_requirements: str
    runtime_requirements: str
    supported_platforms: list[str]
    code_license: str
    model_weight_license: str = "N/A"
    runtime_env: str = ".venv"
    enabled: bool = True
    license_warning: str | None = None
    health_check: Callable[[], tuple[str, str]] | None = field(default=None, repr=False)

    def to_dict(self, health_status: str = "unknown", health_detail: str = "") -> dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "name": self.name,
            "version": self.version,
            "capabilities": list(self.capabilities),
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "hardware_requirements": self.hardware_requirements,
            "runtime_requirements": self.runtime_requirements,
            "supported_platforms": list(self.supported_platforms),
            "code_license": self.code_license,
            "model_weight_license": self.model_weight_license,
            "runtime_env": self.runtime_env,
            "enabled": self.enabled,
            "license_warning": self.license_warning,
            "health_status": health_status,
            "health_detail": health_detail,
        }


def _check_import(module_name: str) -> Callable[[], tuple[str, str]]:
    def _fn() -> tuple[str, str]:
        try:
            mod = importlib.import_module(module_name)
            ver = getattr(mod, "__version__", "installed")
            return "healthy", f"{module_name} ({ver})"
        except Exception as exc:
            return "unavailable", f"Import failed: {exc}"
    return _fn


def _check_env_python(rel_env: str, import_name: str) -> Callable[[], tuple[str, str]]:
    def _fn() -> tuple[str, str]:
        py = REPO_ROOT / rel_env / "Scripts" / "python.exe"
        if not py.exists():
            return "unavailable", f"Isolated env not found: {rel_env}"
        try:
            res = subprocess.run(
                [str(py), "-c", f"import {import_name}; print(getattr({import_name}, '__version__', 'ok'))"],
                capture_output=True, text=True, timeout=20, check=False,
            )
            if res.returncode == 0:
                return "healthy", f"{import_name} ({res.stdout.strip() or 'ok'}) in {rel_env}"
            return "degraded", res.stderr.strip()[:200]
        except Exception as exc:
            return "degraded", str(exc)
    return _fn


def _check_external_bin(cmd: str) -> Callable[[], tuple[str, str]]:
    def _fn() -> tuple[str, str]:
        p = shutil.which(cmd)
        if p:
            return "healthy", p
        return "unavailable", f"{cmd} not found on PATH"
    return _fn


def _check_reaper() -> tuple[str, str]:
    candidates = [
        Path(r"C:\Program Files\REAPER (x64)\reaper.exe"),
        Path(r"C:\Program Files\REAPER\reaper.exe"),
        Path.home() / "AppData" / "Local" / "REAPER" / "reaper.exe",
    ]
    for c in candidates:
        if c.is_file():
            return "healthy", str(c)
    return "unavailable", "REAPER not detected (optional external DAW)"


class EngineRegistry:
    def __init__(self) -> None:
        self._engines: dict[str, EngineSpec] = {}
        self._health_cache: dict[str, tuple[str, str]] = {}

    def register(self, spec: EngineSpec) -> None:
        self._engines[spec.engine_id] = spec

    def get(self, engine_id: str) -> EngineSpec:
        if engine_id not in self._engines:
            raise KeyError(f"Unknown engine: {engine_id}")
        return self._engines[engine_id]

    def set_enabled(self, engine_id: str, enabled: bool) -> dict[str, Any]:
        spec = self.get(engine_id)
        spec.enabled = bool(enabled)
        st, detail = self._health_cache.get(engine_id, ("unknown", ""))
        return spec.to_dict(st, detail)

    def diagnose(self, engine_id: str) -> dict[str, Any]:
        spec = self.get(engine_id)
        if spec.health_check is None:
            st, detail = "unknown", "No health check defined"
        else:
            st, detail = spec.health_check()
        self._health_cache[engine_id] = (st, detail)
        return spec.to_dict(st, detail)

    def diagnose_all(self) -> list[dict[str, Any]]:
        return [self.diagnose(eid) for eid in sorted(self._engines)]

    def list(self, capability: str | None = None) -> list[dict[str, Any]]:
        out = []
        for eid in sorted(self._engines):
            spec = self._engines[eid]
            if capability and capability not in spec.capabilities:
                continue
            st, detail = self._health_cache.get(eid, ("unknown", ""))
            out.append(spec.to_dict(st, detail))
        return out


def build_default_registry() -> EngineRegistry:
    reg = EngineRegistry()
    reg.register(EngineSpec(
        engine_id="io.soundfile_ffmpeg",
        name="SoundFile + FFmpeg Audio I/O",
        version="0.1.0",
        capabilities=["audio_probe", "audio_decode", "audio_export"],
        input_schema="AudioFilePath",
        output_schema="Float32AudioArray",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv) + optional ffmpeg CLI",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="BSD-3 + LGPL-2.1 (libsndfile DLL)",
        health_check=_check_import("soundfile"),
    ))
    reg.register(EngineSpec(
        engine_id="mi.librosa_baseline",
        name="Librosa Music Intelligence Baseline",
        version="0.1.0",
        capabilities=["tempo", "beats", "key", "local_key", "chords", "chroma",
                      "spectrogram", "energy", "structure", "melody_pyin", "bass_pyin"],
        input_schema="AudioVersion",
        output_schema="AnalysisResult[music_intelligence]",
        hardware_requirements="CPU (>=2 cores, ~300 MB RAM)",
        runtime_requirements="Python 3.12 (.venv), librosa 1.0.x",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="ISC",
        health_check=_check_import("librosa"),
    ))
    reg.register(EngineSpec(
        engine_id="meter.pyloudnorm",
        name="ITU-R BS.1770 Loudness & Stereo Meter",
        version="0.1.0",
        capabilities=["lufs_integrated", "clipping", "stereo_correlation"],
        input_schema="AudioVersion",
        output_schema="AnalysisResult[loudness]",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv), pyloudnorm",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT",
        health_check=_check_import("pyloudnorm"),
    ))
    reg.register(EngineSpec(
        engine_id="theory.doctor_rules",
        name="Music Theory Doctor (Context-Aware Harmony & Melody Auditor)",
        version="0.1.0",
        capabilities=["roman_numerals", "cadences", "harmony_audit", "melody_chord_compat", "bass_compat", "dissonance_classify"],
        input_schema="AnalysisResult[music_intelligence]",
        output_schema="AnalysisResult[music_theory]",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv), music21",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT (Internal) + BSD-3 (music21)",
        health_check=_check_import("engines.music_theory.doctor"),
    ))
    reg.register(EngineSpec(
        engine_id="vocal.pyin_doctor",
        name="Vocal Doctor (pYIN Pitch, Vibrato & Sibilance Analyzer)",
        version="0.1.0",
        capabilities=["vocal_f0", "pitch_stability", "vibrato", "vocal_range", "sibilance"],
        input_schema="AudioVersion",
        output_schema="AnalysisResult[vocal]",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv), librosa + scipy",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="ISC / BSD",
        health_check=_check_import("engines.vocal.doctor"),
    ))
    reg.register(EngineSpec(
        engine_id="vi.vocal_baseline",
        name="Vietnamese Vocal Intelligence Baseline (Tone & ASR Alignment)",
        version="0.1.0",
        capabilities=["vietnamese_syllables", "vietnamese_tones", "lyrics_asr_align", "tone_melody_risk"],
        input_schema="Lyrics + Melody/ASR",
        output_schema="AnalysisResult[vietnamese_vocal]",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv) + optional envs/asr",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT (Internal)",
        health_check=_check_import("engines.vietnamese.analyzer"),
    ))
    reg.register(EngineSpec(
        engine_id="dsp.scipy_chain",
        name="Permissive SciPy/NumPy Mixing & Mastering DSP Chain",
        version="0.1.0",
        capabilities=["eq", "highpass", "lowpass", "compressor", "stereo_width", "loudness_normalize", "true_peak_limiter"],
        input_schema="AudioVersion + DSPChain",
        output_schema="DerivedAudioVersion + BeforeAfterMetrics",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv), scipy + numpy + pyloudnorm",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="BSD-3 / MIT",
        health_check=_check_import("engines.dsp.chain"),
    ))
    reg.register(EngineSpec(
        engine_id="midi.music21_pretty",
        name="Music21 & PrettyMIDI Symbolic Engine",
        version="0.1.0",
        capabilities=["midi_read_write", "roman_numerals", "musicxml"],
        input_schema="NoteEvent[] / ChordEvent[]",
        output_schema="MIDI / MusicXML / RomanNumeral[]",
        hardware_requirements="CPU",
        runtime_requirements="Python 3.12 (.venv), music21 + pretty_midi",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="BSD-3 / MIT",
        health_check=_check_import("music21"),
    ))
    reg.register(EngineSpec(
        engine_id="midi.basic_pitch_onnx",
        name="Basic Pitch Polyphonic Audio-to-MIDI (Isolated ONNX CPU)",
        version="0.4.0",
        capabilities=["polyphonic_audio_to_midi", "note_transcription"],
        input_schema="AudioVersion",
        output_schema="MIDI (.mid)",
        hardware_requirements="CPU (ONNX Runtime)",
        runtime_requirements="envs/transcription (basic-pitch + onnxruntime)",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="Apache-2.0",
        model_weight_license="Apache-2.0 (Spotify ICASSP 2022)",
        runtime_env="envs/transcription",
        health_check=_check_env_python("envs/transcription", "basic_pitch"),
    ))
    reg.register(EngineSpec(
        engine_id="sep.roformer_vocal",
        name="Kim Mel-Band RoFormer Ultra-Clean Vocal Separator (Isolated)",
        version="0.49.1",
        capabilities=["vocal_separation_roformer", "instrumental_extraction"],
        input_schema="AudioVersion",
        output_schema="Stem[] (vocals, instrumental)",
        hardware_requirements="CPU (~2 GB RAM) or CUDA",
        runtime_requirements="envs/separation (audio-separator + torch)",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT",
        model_weight_license="MIT (KimberleyJSN Mel-Band RoFormer)",
        runtime_env="envs/separation",
        health_check=_check_env_python("envs/separation", "audio_separator"),
    ))
    reg.register(EngineSpec(
        engine_id="sep.demucs",
        name="Demucs 4-Stem Separator (Isolated CPU Worker)",
        version="4.1.0",
        capabilities=["stem_separation_4stem"],
        input_schema="AudioVersion",
        output_schema="Stem[]",
        hardware_requirements="CPU (10+ cores recommended, ~2 GB RAM) or CUDA",
        runtime_requirements="envs/separation (PyTorch CPU + demucs)",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT",
        model_weight_license="UNCLEAR / Research-restricted (per upstream README)",
        runtime_env="envs/separation",
        license_warning="Demucs pretrained weights have unclear commercial clearance (MusDB research data). Use for personal/research workflows unless cleared.",
        health_check=_check_env_python("envs/separation", "demucs"),
    ))
    reg.register(EngineSpec(
        engine_id="asr.faster_whisper",
        name="Faster-Whisper ASR (Isolated CTranslate2 CPU)",
        version="1.2.1",
        capabilities=["asr_multilingual", "word_timestamps"],
        input_schema="AudioVersion",
        output_schema="WordAlignment[]",
        hardware_requirements="CPU int8 (~1-2 GB RAM)",
        runtime_requirements="envs/asr (faster-whisper + ctranslate2)",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT",
        model_weight_license="MIT / Apache-2.0 (OpenAI Whisper)",
        runtime_env="envs/asr",
        health_check=_check_env_python("envs/asr", "faster_whisper"),
    ))
    reg.register(EngineSpec(
        engine_id="ext.ffmpeg",
        name="FFmpeg External CLI",
        version="system",
        capabilities=["transcode_mp3", "transcode_m4a", "ffprobe"],
        input_schema="AudioFilePath",
        output_schema="AudioFilePath",
        hardware_requirements="CPU",
        runtime_requirements="System PATH ffmpeg/ffprobe",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="External OS Process (GPL/LGPL build)",
        runtime_env="system",
        health_check=_check_external_bin("ffmpeg"),
    ))
    reg.register(EngineSpec(
        engine_id="daw.reaper_bridge",
        name="REAPER Optional External DAW Bridge",
        version="planned-v2",
        capabilities=["reaper_tracks", "reaper_markers", "reaper_render"],
        input_schema="Project / Finding[]",
        output_schema="REAPER Session",
        hardware_requirements="Installed REAPER 7.x",
        runtime_requirements="External REAPER + Lua ReaScript",
        supported_platforms=["win32", "darwin", "linux"],
        code_license="MIT (Bridge) / Proprietary (REAPER)",
        runtime_env="external",
        enabled=False,
        health_check=_check_reaper,
    ))
    reg.register(EngineSpec(
        engine_id="detect.ai_music_sonics",
        name="SONICS SpecTTTra + Spectral Fakeprint AI Music Detector",
        version="0.1.0",
        capabilities=["ai_music_detection", "spectral_fakeprint"],
        input_schema="AudioVersion",
        output_schema="AnalysisResult[ai_detection]",
        hardware_requirements="CPU (PyTorch)",
        runtime_requirements="Python 3.12 (envs/separation), sonics, timm",
        supported_platforms=["win32", "linux", "darwin"],
        code_license="MIT",
        model_weight_license="MIT (awsaf49/sonics-spectttra-alpha-120s)",
        runtime_env="envs/separation",
        health_check=_check_env_python("envs/separation", "sonics"),
    ))
    return reg
