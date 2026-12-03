"""Isolated Demucs CPU/CUDA worker script.

Invoked ONLY inside ``envs/separation/Scripts/python.exe`` by ``runner.py``.
Prints newline-delimited JSON progress events to stdout.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch


def emit(event: str, **data) -> None:
    print(json.dumps({"event": event, **data}), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="htdemucs")
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()

    torch.set_num_threads(max(1, args.threads))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    emit("progress", progress=0.05, message=f"Loading Demucs model {args.model} on {device}")

    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    model = get_model(args.model)
    model.to(device)
    model.eval()
    sr_target = int(model.samplerate)

    emit("progress", progress=0.20, message="Loading & preparing input audio")
    wav, sr = sf.read(args.input, dtype="float32", always_2d=True)
    if wav.shape[1] == 1:
        wav = np.repeat(wav, 2, axis=1)
    elif wav.shape[1] > 2:
        wav = wav[:, :2]

    tensor = torch.from_numpy(wav.T)  # (2, frames)
    if sr != sr_target:
        import torchaudio

        tensor = torchaudio.functional.resample(tensor, sr, sr_target)

    ref = tensor.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    norm_tensor = (tensor - mean) / std

    emit("progress", progress=0.35, message=f"Separating stems ({device}, {args.threads} threads)...")
    with torch.no_grad():
        sources = apply_model(model, norm_tensor[None], device=device, split=True, overlap=0.25, progress=False)[0]
    sources = sources * std + mean

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem_files: dict[str, str] = {}
    for idx, name in enumerate(model.sources):
        emit("progress", progress=0.80 + 0.18 * ((idx + 1) / len(model.sources)), message=f"Writing stem: {name}")
        arr = sources[idx].cpu().numpy().T  # (frames, 2)
        p = out_dir / f"{name}.wav"
        sf.write(str(p), arr, sr_target, subtype="PCM_24")
        stem_files[name] = str(p)

    emit("done", stems=stem_files, sample_rate=sr_target, device=device, model=args.model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
