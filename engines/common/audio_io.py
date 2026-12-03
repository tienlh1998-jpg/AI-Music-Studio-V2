"""Audio I/O helpers: probe + decode, with FFmpeg fallback for formats libsndfile lacks."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

SUPPORTED_EXTENSIONS = {".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aac", ".aiff", ".aif", ".opus", ".wma"}


class AudioDecodeError(RuntimeError):
    pass


@dataclass
class AudioInfo:
    sample_rate: int
    channels: int
    frames: int
    duration_s: float
    codec: str | None
    bit_depth: str | None
    via: str  # "soundfile" | "ffprobe"


def ffmpeg_bin(name: str = "ffmpeg") -> str | None:
    return shutil.which(name)


def probe(path: Path) -> AudioInfo:
    path = Path(path)
    if not path.is_file():
        raise AudioDecodeError(f"File not found: {path}")
    try:
        i = sf.info(str(path))
        return AudioInfo(i.samplerate, i.channels, int(i.frames), float(i.frames) / i.samplerate,
                         i.format, i.subtype, "soundfile")
    except Exception:
        pass
    fp = ffmpeg_bin("ffprobe")
    if not fp:
        raise AudioDecodeError(f"Unsupported by libsndfile and ffprobe not found: {path.suffix}")
    res = subprocess.run([fp, "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=sample_rate,channels,codec_name,duration,bits_per_raw_sample:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise AudioDecodeError(f"ffprobe failed: {res.stderr.strip()[:300]}")
    j = json.loads(res.stdout or "{}")
    streams = j.get("streams") or []
    if not streams:
        raise AudioDecodeError("No audio stream found")
    s = streams[0]
    sr = int(s.get("sample_rate", 0))
    dur = float(s.get("duration") or j.get("format", {}).get("duration") or 0.0)
    return AudioInfo(sr, int(s.get("channels", 0)), int(round(dur * sr)), dur, s.get("codec_name"),
                     s.get("bits_per_raw_sample"), "ffprobe")


def load(path: Path, sr: int | None = None, mono: bool = False) -> tuple[np.ndarray, int]:
    """Return float32 array shaped (frames, channels) (or (frames,) if mono) and sample rate."""
    path = Path(path)
    try:
        y, file_sr = sf.read(str(path), dtype="float32", always_2d=True)
    except Exception:
        y, file_sr = _ffmpeg_decode(path)
    if mono:
        y = y.mean(axis=1)
    if sr and sr != file_sr:
        from scipy.signal import resample_poly
        from math import gcd

        g = gcd(sr, file_sr)
        y = resample_poly(y, sr // g, file_sr // g, axis=0).astype(np.float32)
        file_sr = sr
    return y, file_sr


def _ffmpeg_decode(path: Path) -> tuple[np.ndarray, int]:
    info = probe(path)
    ff = ffmpeg_bin()
    if not ff:
        raise AudioDecodeError("ffmpeg not found")
    res = subprocess.run([ff, "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
                          "-ac", str(info.channels), "-ar", str(info.sample_rate), "-"],
                         capture_output=True, timeout=600)
    if res.returncode != 0:
        raise AudioDecodeError(f"ffmpeg decode failed: {res.stderr.decode(errors='ignore')[:300]}")
    y = np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, info.channels)
    return y.copy(), info.sample_rate


def save(path: Path, y: np.ndarray, sr: int, subtype: str = "PCM_24") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = path.suffix.lower().lstrip(".")
    if fmt in ("wav", "flac"):
        sf.write(str(path), y, sr, subtype=subtype if fmt == "wav" else ("PCM_24" if "24" in subtype else "PCM_16"))
    elif fmt == "mp3":
        tmp = path.with_suffix(".tmp.wav")
        sf.write(str(tmp), y, sr, subtype="PCM_24")
        ff = ffmpeg_bin()
        if not ff:
            raise AudioDecodeError("ffmpeg required for MP3 export")
        res = subprocess.run([ff, "-y", "-v", "error", "-i", str(tmp), "-codec:a", "libmp3lame", "-b:a", "320k",
                              str(path)], capture_output=True, timeout=600)
        tmp.unlink(missing_ok=True)
        if res.returncode != 0:
            raise AudioDecodeError(res.stderr.decode(errors="ignore")[:300])
    else:
        raise AudioDecodeError(f"Unsupported export format: {fmt}")
