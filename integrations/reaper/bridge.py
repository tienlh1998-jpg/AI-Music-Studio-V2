"""Optional REAPER DAW Integration — detector + native .RPP generator with Theory Doctor markers.

Core app NEVER depends on REAPER. Uses only documented REAPER project format (.rpp) and
official local executable detection (reusing V1's proven Windows portable detection paths).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

STANDARD_REAPER_PATHS = [
    Path(r"C:\Program Files\REAPER (x64)\reaper.exe"),
    Path(r"C:\Program Files\REAPER\reaper.exe"),
    Path(r"C:\Program Files (x86)\REAPER\reaper.exe"),
    Path.home() / "AppData" / "Local" / "REAPER" / "reaper.exe",
    Path(r"D:\REAPER\reaper.exe"),
]


def detect_reaper() -> dict[str, Any]:
    for p in STANDARD_REAPER_PATHS:
        if p.is_file():
            ver = None
            if os.name == "nt":
                try:
                    r = subprocess.run(
                        ["powershell", "-NoProfile", "-Command",
                         f"(Get-Item -LiteralPath '{p}').VersionInfo.ProductVersion"],
                        capture_output=True, text=True, timeout=5, check=False,
                    )
                    ver = r.stdout.strip() or None
                except Exception:
                    ver = None
            return {
                "installed": True,
                "executable_path": str(p),
                "version": ver,
                "is_portable": (p.parent / "reaper.ini").exists(),
            }
    return {"installed": False, "executable_path": None, "version": None, "is_portable": False}


def _rpp_escape(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ").strip()[:120]


def export_reaper_project(
    dest_rpp: Path,
    tracks: list[dict[str, Any]],
    markers: list[dict[str, Any]] | None = None,
    tempo_bpm: float = 120.0,
    midi_tracks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a valid REAPER .RPP project file containing audio tracks, MIDI tracks, and Theory Doctor markers.

    Each audio track dict: ``{"name": str, "file_path": str, "duration_s": float, "gain": 1.0, "pan": 0.0}``
    Each midi track dict: ``{"name": str, "file_path": str, "duration_s": float}``
    Each marker dict: ``{"time": float, "label": str, "category": str}``
    """
    lines = [
        '<REAPER_PROJECT 0.1 "7.0/win64" 1700000000',
        f"  TEMPO {float(tempo_bpm):.3f} 4 4",
        "  SAMPLERATE 44100 0 0",
    ]

    # Add timestamp markers (e.g., from Music Theory Doctor findings)
    # REAPER color format: 0x01BBGGRR
    color_map = {
        "confirmed_technical_issue": 0x010000FF,  # Red
        "likely_issue": 0x010066FF,               # Orange
        "needs_human_review": 0x0100CCFF,         # Yellow
        "intentional_musical_tension": 0x01FF8800,# Blue
    }
    for idx, m in enumerate(markers or [], start=1):
        t = max(0.0, float(m.get("time", 0.0)))
        lab = _rpp_escape(str(m.get("label", f"Marker {idx}")))
        col = color_map.get(str(m.get("category", "")), 0)
        lines.append(f'  MARKER {idx} {t:.4f} "{lab}" 0 {col} 1 R')

    # Add audio tracks
    for tr in tracks:
        tname = _rpp_escape(str(tr.get("name", "Track")))
        fpath = str(Path(tr["file_path"]).resolve())
        dur = max(0.1, float(tr.get("duration_s", 10.0)))
        gain = float(tr.get("gain", 1.0))
        pan = max(-1.0, min(1.0, float(tr.get("pan", 0.0))))
        ext = Path(fpath).suffix.lower()
        src_type = "WAVE" if ext == ".wav" else ("FLAC" if ext == ".flac" else "MP3")
        lines.extend([
            "  <TRACK",
            f'    NAME "{tname}"',
            f"    VOLPAN {gain:.6f} {pan:.6f} -1 -1 1",
            "    <ITEM",
            "      POSITION 0.0",
            f"      LENGTH {dur:.6f}",
            f'      NAME "{tname}"',
            f"      <SOURCE {src_type}",
            f'        FILE "{fpath}"',
            "      >",
            "    >",
            "  >",
        ])

    # Add MIDI tracks (ready for VST3 virtual instruments: Spitfire LABS, Ample Guitar, SSD5, etc.)
    for mt in midi_tracks or []:
        tname = _rpp_escape(str(mt.get("name", "MIDI Track")))
        fpath = str(Path(mt["file_path"]).resolve())
        dur = max(0.1, float(mt.get("duration_s", 10.0)))
        lines.extend([
            "  <TRACK",
            f'    NAME "[MIDI] {tname}"',
            "    VOLPAN 1.000000 0.000000 -1 -1 1",
            "    <ITEM",
            "      POSITION 0.0",
            f"      LENGTH {dur:.6f}",
            f'      NAME "{tname}"',
            "      <SOURCE MIDI",
            f'        FILE "{fpath}"',
            "      >",
            "    >",
            "  >",
        ])

    lines.append(">")
    dest_rpp.parent.mkdir(parents=True, exist_ok=True)
    dest_rpp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "rpp_path": str(dest_rpp),
        "filename": dest_rpp.name,
        "tracks": len(tracks),
        "midi_tracks": len(midi_tracks or []),
        "markers": len(markers or []),
        "tempo_bpm": tempo_bpm,
        "size_bytes": dest_rpp.stat().st_size,
    }


def launch_reaper_project(rpp_path: Path) -> dict[str, Any]:
    """Launch local REAPER DAW directly with the exported .rpp project file as a separate OS process."""
    info = detect_reaper()
    if not info.get("installed") or not info.get("executable_path"):
        raise RuntimeError("Không tìm thấy REAPER trên máy. Hãy cài REAPER hoặc kiểm tra đường dẫn cài đặt.")
    rpp = Path(rpp_path).resolve()
    if not rpp.is_file():
        raise FileNotFoundError(f"REAPER project file not found: {rpp}")
    exe = str(info["executable_path"])
    creationflags = 0x00000008 if os.name == "nt" else 0  # DETACHED_PROCESS on Windows
    subprocess.Popen([exe, str(rpp)], creationflags=creationflags)
    return {
        "launched": True,
        "reaper_exe": exe,
        "reaper_version": info.get("version"),
        "rpp_path": str(rpp),
    }
