# LICENSE MATRIX — AI Music Studio V2

Per `ADR-0003`, core `.venv` and desktop frontend use **permissive licenses only** (MIT, BSD, ISC, Apache-2.0) plus dynamically linked LGPL (`libsndfile`).

| Component | Code License | Model Weights License | Distribution Risk | Policy |
|---|---|---|---|---|
| `librosa`, `numba`, `numpy`, `scipy` | ISC / BSD | N/A | Low (Permissive) | **Core Approved** |
| `soundfile` + `libsndfile` | BSD-3 + LGPL-2.1 (DLL) | N/A | Low (Dynamic LGPL) | **Core Approved** (include LGPL notice) |
| `pyloudnorm`, `pretty-midi`, `mido`, `music21` | MIT / BSD-3 | N/A | Low (Permissive) | **Core Approved** |
| `fastapi`, `uvicorn`, `pydantic`, `React`, `Vite`, `Electron`, `WaveSurfer.js`, `ECharts`, `OSMD` | MIT / BSD-3 / Apache-2.0 | N/A | Low (Permissive) | **Core Approved** |
| `faster-whisper`, `ctranslate2`, `onnxruntime` | MIT | Whisper: MIT / Apache-2.0 | Low | **Isolated Approved** |
| `VinAI/PhoWhisper` | BSD-3 | BSD-3 | Low | **Isolated Approved** (Vietnamese ASR) |
| `CPJKU/beat_this` | MIT | MIT | Low | **Isolated Approved** |
| `KimberleyJSN/melbandroformer` | MIT | MIT (HF tag) | Low | **Isolated Approved** |
| `demucs` (`adefossez/demucs`) | MIT | **Unclear / possibly NC** (MusDB research data) | **Medium** | **Optional Isolated Only** — warn user; do not bundle weights |
| `spotify/pedalboard`, `sergree/matchering`, `Parselmouth` | **GPL-3.0** | N/A | **High (Copyleft)** | **Excluded from Core** |
| `MTG/essentia` | **AGPL-3.0** | **CC BY-NC-SA 4.0** | **High** | **Rejected** |
| `CPJKU/madmom` | BSD | **CC BY-NC-SA 4.0** | **High** | **Rejected** |
| `torchaudio MMS_FA`, `nguyenvulebinh/wav2vec2-vi` | BSD / Apache | **CC BY-NC 4.0** | **High (NC)** | **Rejected for default** |
| `FFmpeg` (system CLI) | GPL/LGPL depending on build | N/A | Low (External OS process) | Invoke as external CLI; recommend LGPL build for distribution |
| `REAPER` (user-installed DAW) | Commercial / Proprietary | N/A | None (Independent app) | Optional external integration via official ReaScript API |
