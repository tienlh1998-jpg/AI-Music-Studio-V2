"""Isolated Basic Pitch ONNX worker executed inside envs/transcription."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output-mid", required=True)
    ap.add_argument("--onset-threshold", type=float, default=0.5)
    ap.add_argument("--frame-threshold", type=float, default=0.3)
    ap.add_argument("--min-note-ms", type=float, default=58.0)
    args = ap.parse_args()

    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import Model, predict

    # Force bundled ONNX model path for CPU execution on Python 3.12 (no TensorFlow)
    model_path = Path(ICASSP_2022_MODEL_PATH)
    onnx_candidate = model_path.with_suffix(".onnx")
    if onnx_candidate.exists():
        model_path = onnx_candidate
    elif model_path.is_dir():
        found = list(model_path.parent.glob("*.onnx"))
        if found:
            model_path = found[0]

    model = Model(model_path)
    _, midi_data, note_events = predict(
        args.input,
        model,
        onset_threshold=args.onset_threshold,
        frame_threshold=args.frame_threshold,
        minimum_note_length=args.min_note_ms,
    )
    out = Path(args.output_mid)
    out.parent.mkdir(parents=True, exist_ok=True)
    midi_data.write(str(out))
    print(json.dumps({
        "midi_path": str(out),
        "filename": out.name,
        "notes_count": len(note_events),
        "size_bytes": out.stat().st_size,
        "model": model_path.name,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
