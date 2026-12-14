"""Isolated Kim Mel-Band RoFormer (MIT) ultra-clean vocal separator executed inside envs/separation."""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path


def emit(event: str, **data) -> None:
    print(json.dumps({"event": event, **data}), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="Kim_Vocal_2.onnx")
    ap.add_argument("--model-dir", default="")
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()

    os.environ["TQDM_DISABLE"] = "1"
    import torch

    torch.set_num_threads(max(1, int(args.threads)))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir = Path(args.model_dir) if args.model_dir else (Path(__file__).resolve().parents[2] / "models" / "roformer")
    model_dir.mkdir(parents=True, exist_ok=True)

    ckpt_exists = (model_dir / args.model).is_file()
    if ckpt_exists:
        emit("progress", progress=0.12, message=f"Đang nạp model tách giọng ({args.model}) trên CPU...")
    else:
        emit("progress", progress=0.12, message=f"Lần đầu chạy: đang tải model {args.model} vào models/roformer/...")

    from audio_separator.separator import Separator

    sep = Separator(
        log_level=logging.WARNING,
        model_file_dir=str(model_dir),
        output_dir=str(out_dir),
        output_format="WAV",
    )
    sep.load_model(model_filename=args.model)
    emit("progress", progress=0.35, message=f"Đang tách Vocal siêu sạch & Beat không lời ({args.model})...")
    output_files = sep.separate(args.input)
    emit("progress", progress=0.88, message="Đang hoàn tất file WAV Vocals & Instrumental...")

    stems: dict[str, str] = {}
    for f in output_files:
        p = Path(f)
        if not p.is_absolute():
            p = out_dir / p
        low = p.name.lower()
        # Check instrumental / no_vocals FIRST (model name like Kim_Vocal_2 also contains 'vocal')
        if "(instrumental)" in low or "no_vocals" in low or "instrumental" in low or "instr" in low:
            stems["instrumental"] = str(p)
        elif "(vocals)" in low or "vocal" in low:
            stems["vocals"] = str(p)
        else:
            stems[p.stem] = str(p)

    emit("done", stems=stems, model=args.model, device="cpu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
