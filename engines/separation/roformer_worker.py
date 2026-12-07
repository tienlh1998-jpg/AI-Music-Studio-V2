"""Isolated Kim Mel-Band RoFormer (MIT) ultra-clean vocal separator executed inside envs/separation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def emit(event: str, **data) -> None:
    print(json.dumps({"event": event, **data}), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="model_mel_band_roformer_ep_3005_sdr_11.4360.ckpt")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    emit("progress", progress=0.1, message=f"Loading Mel-Band RoFormer ({args.model}) on CPU")

    from audio_separator.separator import Separator

    sep = Separator(output_dir=str(out_dir), output_format="WAV")
    sep.load_model(model_filename=args.model)
    emit("progress", progress=0.35, message="Separating ultra-clean Vocals & Instrumental (RoFormer CPU)...")
    output_files = sep.separate(args.input)

    stems: dict[str, str] = {}
    for f in output_files:
        p = Path(f)
        if not p.is_absolute():
            p = out_dir / p
        low = p.name.lower()
        if "vocal" in low:
            stems["vocals"] = str(p)
        elif "instr" in low or "no_vocals" in low:
            stems["instrumental"] = str(p)
        else:
            stems[p.stem] = str(p)

    emit("done", stems=stems, model=args.model, device="cpu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
