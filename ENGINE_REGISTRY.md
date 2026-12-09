# ENGINE_REGISTRY.md — AI Music Studio V2

Every engine declares: `engine_id`, `version`, `capabilities`, `runtime_env`, `hardware`, `code_license`, `model_weight_license`, `status`, and `health_check`.

| Engine ID | Version | Capabilities | Runtime Env | Hardware | Code License | Model Weight License | Phase | Status |
|---|---|---|---|---|---|---|---|---|
| `io.soundfile_ffmpeg` | `0.1.0` | `audio_probe`, `audio_decode`, `audio_export` | `.venv` + external `ffmpeg` | CPU | BSD-3 + LGPL DLL | N/A | P0 | **Implemented & Verified** |
| `mi.librosa_baseline` | `0.1.0` | `tempo`, `beats`, `key`, `local_key`, `chords`, `chroma`, `spectrogram`, `energy`, `structure`, `melody_pyin`, `bass_pyin` | `.venv` | CPU | ISC | N/A | P0/P2 | **Implemented & Verified** |
| `meter.pyloudnorm` | `0.1.0` | `lufs_integrated`, `true_peak`, `clipping`, `stereo_correlation` | `.venv` | CPU | MIT | N/A | P0/P8 | **Smoke-tested** |
| `midi.music21_pretty` | `0.1.0` | `midi_read_write`, `roman_numerals`, `musicxml` | `.venv` | CPU | BSD-3 / MIT | N/A | P0/P4 | **Smoke-tested** |
| `sep.demucs` | `4.1.0` | `stem_separation_4stem` | `envs/separation` | CPU (CUDA opt) | MIT | **Unclear / Research-restricted (warn user)** | P3 | **Implemented & Verified** |
| `sep.roformer_vocal` | `0.1.0` | `stem_separation_roformer` (Kim Mel-Band RoFormer 2-stem ultra-clean vocal) | `envs/separation` | CPU (CUDA opt) | MIT | MIT (`model_mel_band_roformer_ep_3005_sdr_11.4360.ckpt`) | P11 | **Implemented & Env Ready** |
| `midi.basic_pitch_onnx` | `0.4.0` | `polyphonic_audio_to_midi` (multi-note MIDI + pitch bend) | `envs/transcription` | CPU (ONNX) | Apache-2.0 | Apache-2.0 (`nmp.onnx`) | P11 | **Implemented & Verified** |
| `detect.ai_music_sonics` | `0.1.0` | `ai_music_detection`, `spectral_fakeprint` | `envs/separation` | CPU (PyTorch) | MIT | MIT (`awsaf49/sonics-spectttra-alpha-120s`) | P12 | **Implemented & Verified** |
| `asr.faster_whisper` | `1.2.1` | `asr_multilingual`, `word_timestamps` | `envs/asr` | CPU int8 | MIT | MIT / Apache-2.0 | P3/P6 | **Implemented & Verified** |
| `asr.phowhisper_vi` | Planned | `asr_vietnamese` | `envs/asr` | CPU int8 | BSD-3 | BSD-3 | P6 | **Planned** |
| `theory.doctor_rules` | `0.1.0` | `roman_numerals`, `cadences`, `harmony_audit`, `melody_chord_compat`, `bass_compat`, `dissonance_classify` | `.venv` | CPU | MIT (internal) + BSD-3 (`music21`) | N/A | P4 | **Implemented & Verified** |
| `dsp.scipy_chain` | `0.1.0` | `eq`, `compressor`, `limiter`, `gain`, `stereo_width`, `normalize`, `stem_repair` | `.venv` | CPU | BSD (SciPy/NumPy) | N/A | P8 | **Implemented & Verified** |
| `daw.reaper_bridge` | `0.2.0` | `reaper_tracks`, `reaper_midi_tracks`, `reaper_markers`, `reaper_render` | External REAPER 7.x | Local IPC | MIT (ported V1) | N/A | P7/P11 | **Implemented & Verified (REAPER 7.86)** |
