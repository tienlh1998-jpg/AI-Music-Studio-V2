# ENGINE COMPARISON MATRIX — AI Music Studio V2

| Capability | Primary Engine (Adopt) | Fallback / Upgrade Engine | Rejected / Excluded | Selection Rationale |
|---|---|---|---|---|
| **Audio I/O & Probing** | `soundfile` (BSD-3 + LGPL DLL) | `ffmpeg` / `ffprobe` (external CLI subprocess) | `pydub` (legacy) | Lossless WAV/FLAC direct in-process; FFmpeg handles MP3/M4A/AAC/OPUS cleanly. |
| **BPM, Beats, Chroma, Key, Chords, Features** | `mi.librosa_baseline` (`librosa 1.0.1`, ISC) | `CPJKU/beat_this` (MIT, torch) for beats/downbeats; `BTC-ISMIR19` (MIT) for ML chords | `essentia` (no Win wheels, AGPL + NC), `madmom` (2018 source-only, CC-BY-NC-SA) | `librosa 1.0.1` installs cleanly on Win/Py3.12, fast on CPU, permissive ISC. |
| **Audio-to-MIDI (Polyphonic)** | Monophonic `pYIN` baseline (`librosa`) | `spotify/basic-pitch` (Apache-2.0, ONNX via `--no-deps` isolated env) | `Omnizart` (TF + madmom + vamp) | `basic-pitch` default pip fails on Py3.12; isolated ONNX env is viable Phase 2/3 upgrade. |
| **Music Theory Engine** | Custom rule engine + `music21 10.5.2` (BSD-3) | — | `harmonic-analysis`, `Chromalyze`, `music-analysis` (0-star reference only) | Full control over musical context, confidence, and non-error tension classification. |
| **Stem Separation** | `audio-separator` (MIT) + Kim Mel-Band RoFormer (MIT weights) | `demucs 4.1.0` (`htdemucs`, MIT code, weights license unclear — flagged) | Unlicensed community UVR checkpoints | Isolated in `envs/separation`; explicit weight license warnings in Engine Registry. |
| **Vocal Pitch Tracking** | `librosa.pyin` (ISC) | `torchcrepe` (MIT) / `RMVPE` (Apache-2.0 code) | `Parselmouth` (GPL-3.0) | Permissive, CPU-ready, verified on synthetic vibrato/detune fixtures. |
| **ASR / Lyrics Alignment** | `faster-whisper 1.2.1` (MIT, CTranslate2 int8 CPU) | `VinAI/PhoWhisper` (BSD-3, CT2-converted) for Vietnamese | `torchaudio MMS_FA` (NC), `wav2vec2-vi` (NC), `WhisperX` (torch 2.8 pin + gated pyannote) | `faster-whisper` runs int8 on CPU natively with Windows wheels; PhoWhisper is BSD-3. |
| **Loudness & Metering** | `pyloudnorm 0.2.0` (MIT) + NumPy/SciPy true-peak oversampling | — | — | Exact ITU-R BS.1770-4 LUFS verified against ground-truth fixtures. |
| **DSP Mixing / Mastering** | Native `SciPy` + `NumPy` (BSD) DSP chain | Optional isolated GPL plugin (opt-in only, not bundled) | `pedalboard` (GPL-3.0), `matchering` (GPL-3.0), `Rubber Band` (GPL-2.0+) | Preserves permissive core license (`ADR-0003`) while delivering deterministic, testable DSP. |
| **MIDI / Score / Synth** | `pretty-midi` (MIT) + `mido` (MIT) + `music21` (MusicXML) | `FluidSynth` (LGPL DLL) + `FluidR3_GM` (MIT) | `seq2music` (unrelated Codex plugin) | Clean MIT stack; Web Audio / FluidSynth for preview. |
| **Frontend Visualization** | `WaveSurfer.js` (BSD-3) + `ECharts` (Apache-2.0) + Canvas | `OpenSheetMusicDisplay` (BSD-3, Phase 9) | — | Mature, permissive, high-performance web audio & chart libraries. |
| **External DAW Bridge** | REAPER File-IPC + Lua ReaScript Bridge (ported from V1, MIT) | Standalone (REAPER strictly optional) | Unofficial/undocumented hooks | Proven 26/26 live tests on REAPER 7.86/x64 in V1. |
