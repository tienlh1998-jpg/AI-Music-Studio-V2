"""Unit tests for the Engine Registry (T-101)."""

from __future__ import annotations

import pytest

from backend.engine_registry import EngineRegistry, EngineSpec, build_default_registry


def test_default_registry_discovers_and_diagnoses_real_engines() -> None:
    reg = build_default_registry()
    engines = reg.list()
    ids = {e["engine_id"] for e in engines}
    assert {"io.soundfile_ffmpeg", "mi.librosa_baseline", "meter.pyloudnorm",
            "midi.music21_pretty", "sep.demucs", "asr.faster_whisper",
            "ext.ffmpeg", "daw.reaper_bridge"}.issubset(ids)

    # Core engines must diagnose healthy in .venv
    for core_id in ("io.soundfile_ffmpeg", "mi.librosa_baseline", "meter.pyloudnorm", "midi.music21_pretty"):
        diag = reg.diagnose(core_id)
        assert diag["health_status"] == "healthy", diag

    # Demucs carries explicit model weight license warning
    demucs = reg.get("sep.demucs")
    assert demucs.license_warning and "unclear" in demucs.license_warning.lower()

    # Capability filtering + toggle
    chords_engines = reg.list(capability="chords")
    assert [e["engine_id"] for e in chords_engines] == ["mi.librosa_baseline"]
    toggled = reg.set_enabled("mi.librosa_baseline", False)
    assert toggled["enabled"] is False
    reg.set_enabled("mi.librosa_baseline", True)

    with pytest.raises(KeyError):
        reg.get("nonexistent.engine")
