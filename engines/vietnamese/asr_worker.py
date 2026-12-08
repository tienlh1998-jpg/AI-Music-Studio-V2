"""Isolated Faster-Whisper / PhoWhisper (CT2) worker executed inside envs/asr."""

from __future__ import annotations

import argparse
import json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--model", default="tiny")
    ap.add_argument("--language", default="vi")
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()

    import numpy as np
    import soundfile as sf
    from faster_whisper import WhisperModel

    # Decode via soundfile (bypasses PyAV >=14 metadata_errors incompatibility) and resample to 16kHz mono float32
    y, sr = sf.read(args.input, dtype="float32", always_2d=True)
    mono = np.mean(y, axis=1)
    if sr != 16000:
        n_out = max(1, int(round(len(mono) * 16000.0 / sr)))
        x_old = np.linspace(0.0, 1.0, len(mono), endpoint=False)
        x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
        mono = np.interp(x_new, x_old, mono).astype(np.float32)

    model = WhisperModel(args.model, device="cpu", compute_type="int8", cpu_threads=max(1, args.threads))
    segments, info = model.transcribe(mono, language=args.language, word_timestamps=True, vad_filter=True)
    words = []
    segs_out = []
    full_text = []
    for seg in segments:
        txt = seg.text.strip()
        full_text.append(txt)
        seg_words = []
        for w in seg.words or []:
            item = {
                "word": w.word.strip(),
                "start": round(float(w.start), 3),
                "end": round(float(w.end), 3),
                "confidence": round(float(w.probability), 3),
            }
            words.append(item)
            seg_words.append(item)
        if txt:
            segs_out.append({
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": txt,
                "words": seg_words,
            })
    print(json.dumps({
        "language": info.language,
        "language_probability": round(float(info.language_probability), 3),
        "text": " ".join(full_text).strip(),
        "segments": segs_out,
        "words": words,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
