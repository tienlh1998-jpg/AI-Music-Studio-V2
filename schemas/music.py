"""Unified Music Data Layer (UMDL) — canonical Pydantic models.

Time reference convention (applies to EVERY time-bearing field):
  * All times are in **seconds** (float) relative to sample 0 of the referenced
    ``AudioVersion`` (field ``audio_version_id`` / ``source_ref``).
  * Bar/beat positions are *derived* from a ``TempoMap`` and are optional
    because they may be unknown. Bars and beats are **1-based**.
  * Pitches are MIDI note numbers (float allowed for micro-tonal contours),
    frequencies in Hz, levels in dBFS / LUFS as named.

Every analysis output is wrapped in ``AnalysisResult`` that records provenance
(engine id/version, model version, config, input hash, timestamps, duration,
confidence, warnings, evidence).
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0.0"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Model(BaseModel):
    model_config = {"extra": "forbid"}


# --------------------------------------------------------------------------- media
class AudioAsset(Model):
    id: str
    project_id: str
    name: str
    kind: Literal["original", "suno_version", "reference", "stem", "render", "edit", "import"] = "original"
    created_at: datetime = Field(default_factory=utcnow)
    tags: list[str] = []
    notes: str = ""


class AudioVersion(Model):
    id: str
    asset_id: str
    parent_version_id: str | None = None
    relative_path: str  # relative to project root, never absolute
    sha256: str
    sample_rate: int
    channels: int
    duration_s: float
    frames: int
    codec: str | None = None
    bit_depth: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    processing: list[dict[str, Any]] = []  # DSP chain / operation history that produced it
    read_only: bool = True  # originals are always read-only


class Stem(Model):
    id: str
    source_version_id: str
    audio_version_id: str
    stem_type: Literal["vocals", "drums", "bass", "guitar", "piano", "other", "instrumental",
                       "backing_vocals", "dereverb", "denoised"]
    engine_id: str
    model_name: str


# --------------------------------------------------------------------------- time grid
class Beat(Model):
    time: float
    index: int  # 0-based sequential
    bar: int | None = None  # 1-based
    beat_in_bar: int | None = None  # 1-based
    is_downbeat: bool = False
    confidence: float | None = None


class TempoSegment(Model):
    start: float
    end: float
    bpm: float


class TimeSignature(Model):
    start: float
    numerator: int
    denominator: int
    confidence: float | None = None


class TempoMap(Model):
    global_bpm: float | None
    segments: list[TempoSegment] = []
    beats: list[Beat] = []
    time_signatures: list[TimeSignature] = []


# --------------------------------------------------------------------------- tonality
class KeyEstimate(Model):
    start: float
    end: float
    tonic: str  # e.g. "C", "F#"
    mode: Literal["major", "minor", "dorian", "phrygian", "lydian", "mixolydian", "aeolian",
                  "locrian", "unknown"]
    confidence: float | None = None
    alternatives: list[dict[str, Any]] = []


class ChordEvent(Model):
    start: float
    end: float
    label: str  # e.g. "C", "Am", "G7", "N" (no chord)
    root: str | None = None
    quality: str | None = None
    bass: str | None = None
    pitch_classes: list[int] = []
    confidence: float | None = None
    bar: int | None = None
    beat: float | None = None


class NoteEvent(Model):
    start: float
    end: float
    pitch: float  # MIDI number
    velocity: int | None = None
    confidence: float | None = None
    voice: str | None = None  # "melody", "bass", "vocal", ...


class PitchContour(Model):
    hop_s: float
    times: list[float]
    f0_hz: list[float | None]
    voiced_prob: list[float] | None = None


# --------------------------------------------------------------------------- lyrics
class WordAlignment(Model):
    word: str
    start: float | None
    end: float | None
    confidence: float | None = None


class SyllableAlignment(Model):
    syllable: str
    start: float | None
    end: float | None
    tone: str | None = None  # Vietnamese tone label (ngang, huyen, sac, hoi, nga, nang)
    confidence: float | None = None


class Lyrics(Model):
    id: str
    project_id: str
    version: int
    language: str = "vi"
    text: str
    created_at: datetime = Field(default_factory=utcnow)


class SongSection(Model):
    start: float
    end: float
    label: str  # "A","B" (cluster label) or functional "verse","chorus" when estimated
    functional_label: str | None = None
    confidence: float | None = None


# --------------------------------------------------------------------------- findings
class FindingCategory(str, Enum):
    CONFIRMED = "confirmed_technical_issue"
    LIKELY = "likely_issue"
    REVIEW = "needs_human_review"
    INTENTIONAL = "intentional_musical_tension"
    STYLISTIC = "stylistic_suggestion"
    INSUFFICIENT = "insufficient_evidence"


class Evidence(Model):
    kind: str  # e.g. "chord", "note", "measurement"
    description: str
    data: dict[str, Any] = {}


class RepairProposal(Model):
    description: str
    action: str | None = None  # machine-readable action id
    params: dict[str, Any] = {}
    suno_suggestion: str | None = None
    scope: Literal["section", "whole_song", "note", "mix", "unknown"] = "unknown"


class Finding(Model):
    id: str
    rule_id: str
    start: float
    end: float
    bar: int | None = None
    beat: float | None = None
    category: FindingCategory
    severity: Literal["info", "low", "medium", "high"]
    confidence: float
    title: str
    explanation: str
    evidence: list[Evidence] = []
    alternative_interpretations: list[str] = []
    repairs: list[RepairProposal] = []


# --------------------------------------------------------------------------- provenance
class AnalysisResult(Model):
    schema_version: str = SCHEMA_VERSION
    id: str
    audio_version_id: str | None
    analysis_type: str  # "music_intelligence", "loudness", "theory", "vocal", ...
    engine_id: str
    engine_version: str
    model_version: str | None = None
    config: dict[str, Any] = {}
    input_hash: str
    cache_key: str
    created_at: datetime = Field(default_factory=utcnow)
    duration_s: float
    status: Literal["ok", "partial", "failed"] = "ok"
    confidence: float | None = None  # None == unknown
    warnings: list[str] = []
    data: dict[str, Any] = {}


class DSPStep(Model):
    processor: str  # e.g. "gain", "eq_peak", "compressor", "limiter"
    params: dict[str, Any] = {}
    bypass: bool = False


class DSPChain(Model):
    id: str
    name: str
    steps: list[DSPStep] = []


class ExportArtifact(Model):
    id: str
    project_id: str
    relative_path: str
    format: str
    sample_rate: int | None = None
    bit_depth: str | None = None
    sha256: str
    source_version_id: str | None = None
    measurements: dict[str, Any] = {}
    created_at: datetime = Field(default_factory=utcnow)


class TaskExecutionRecord(Model):
    id: str
    kind: str
    status: Literal["queued", "running", "succeeded", "failed", "cancelled", "timeout"]
    progress: float = 0.0
    message: str = ""
    params: dict[str, Any] = {}
    result_ref: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    attempts: int = 0


ALL_MODELS = [AudioAsset, AudioVersion, Stem, Beat, TempoSegment, TimeSignature, TempoMap,
              KeyEstimate, ChordEvent, NoteEvent, PitchContour, WordAlignment, SyllableAlignment,
              Lyrics, SongSection, Evidence, RepairProposal, Finding, AnalysisResult, DSPStep,
              DSPChain, ExportArtifact, TaskExecutionRecord]
