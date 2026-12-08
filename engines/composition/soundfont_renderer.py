"""Studio SoundFont (.sf2) Instrument Renderer using external FluidSynth CLI (ADR-0003).

Invokes FluidSynth strictly as a separate OS process (like FFmpeg) to synthesize
multi-track MIDI arrangements into real sampled studio instruments (Grand Piano,
Acoustic/Electric/Rock Guitars, Electric Bass, Strings, Studio Drum Kits).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from backend.core.config import REPO_ROOT

INSTRUMENT_CATALOG: dict[str, list[dict[str, Any]]] = {
    "keys": [
        {"program": 0, "name": "Acoustic Grand Piano", "vi": "Grand Piano (Cổ điển/Ballad)"},
        {"program": 1, "name": "Bright Acoustic Piano", "vi": "Bright Piano (Pop sáng)"},
        {"program": 4, "name": "Electric Piano 1 (Rhodes)", "vi": "Rhodes Electric Piano (R&B/Chill)"},
        {"program": 48, "name": "String Ensemble 1", "vi": "Dàn Dây Strings (Cảm xúc/Điện ảnh)"},
        {"program": 89, "name": "Warm Synth Pad", "vi": "Warm Pad (Mềm mượt)"},
    ],
    "guitar": [
        {"program": 25, "name": "Acoustic Guitar (Steel)", "vi": "Guitar Thùng Dây Sắt (Acoustic)"},
        {"program": 24, "name": "Acoustic Guitar (Nylon)", "vi": "Guitar Cổ Điển Dây Nylon"},
        {"program": 27, "name": "Electric Guitar (Clean)", "vi": "Guitar Điện Sạch (Clean)"},
        {"program": 29, "name": "Overdriven Guitar", "vi": "Guitar Điện Rock (Overdrive)"},
        {"program": 30, "name": "Distortion Guitar", "vi": "Guitar Điện Rock Mạnh (Distortion)"},
    ],
    "bass": [
        {"program": 33, "name": "Electric Bass (Finger)", "vi": "Bass Điện Ngón (Ấm áp)"},
        {"program": 34, "name": "Electric Bass (Pick)", "vi": "Bass Điện Phím Gảy (Rock/Pop)"},
        {"program": 32, "name": "Acoustic Upright Bass", "vi": "Bass Thùng (Acoustic/Jazz)"},
        {"program": 38, "name": "Synth Bass 1", "vi": "Synth Sub Bass (R&B/Hiện đại)"},
    ],
}


def find_fluidsynth_exe() -> Path | None:
    """Locate bundled local FluidSynth CLI or system PATH executable."""
    tools_dir = REPO_ROOT / "tools" / "fluidsynth"
    if tools_dir.is_dir():
        for exe in tools_dir.rglob("fluidsynth.exe"):
            if exe.is_file():
                return exe
    found = shutil.which("fluidsynth")
    return Path(found) if found else None


def list_soundfonts() -> list[dict[str, Any]]:
    """Discover all installed .sf2 SoundFont banks in models/soundfonts/."""
    sf_dir = REPO_ROOT / "models" / "soundfonts"
    out: list[dict[str, Any]] = []
    if sf_dir.is_dir():
        for sf in sorted(sf_dir.glob("*.sf2")):
            out.append({
                "name": sf.stem,
                "filename": sf.name,
                "path": str(sf),
                "size_mb": round(sf.stat().st_size / (1024 * 1024), 2),
            })
    return out


def render_midi_with_soundfont(
    midi_path: Path,
    wav_path: Path,
    soundfont_name: str | None = None,
    sample_rate: int = 44100,
    gain: float = 0.85,
) -> dict[str, Any]:
    """Render a multi-track MIDI file to stereo studio WAV via FluidSynth + .sf2 SoundFont."""
    exe = find_fluidsynth_exe()
    sfs = list_soundfonts()
    if exe is None or not sfs:
        return {"used_soundfont": False, "reason": "FluidSynth or SoundFont (.sf2) not installed"}

    sf_entry = next((s for s in sfs if s["name"] == soundfont_name or s["filename"] == soundfont_name), sfs[0])
    wav_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(exe),
        "-ni",
        "-g", str(max(0.2, min(2.0, float(gain)))),
        "-r", str(int(sample_rate)),
        "-F", str(wav_path),
        str(sf_entry["path"]),
        str(midi_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    if res.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size < 1024:
        return {
            "used_soundfont": False,
            "reason": f"FluidSynth exit {res.returncode}: {(res.stderr or res.stdout)[-300:]}",
        }
    return {
        "used_soundfont": True,
        "soundfont": sf_entry["filename"],
        "fluidsynth_exe": str(exe),
        "wav_path": str(wav_path),
        "sample_rate": sample_rate,
    }
