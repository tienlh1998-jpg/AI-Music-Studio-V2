# PRODUCT_REQUIREMENTS.md — AI Music Studio V2

## 1. Product Goal

AI Music Studio V2 (`AMS V2`) is a local-first Windows desktop **Music Intelligence Workstation** designed for creators who produce music with AI tools (especially Suno) without needing deep formal training in music theory, arrangement, mixing, or mastering.

## 2. Core User Workflow (MVP = Phases 0–5)

1. Create a portable project and import one or more Suno audio versions (WAV/MP3/FLAC/M4A) — originals preserved read-only.
2. Run local **Music Intelligence** analysis (BPM, beats, key, chords, melody, bassline, structure, loudness, stereo health) with hash-based caching.
3. Run **Music Theory Doctor** to flag potential technical issues (sustained melody-chord clashes, bass-chord conflicts, abrupt transitions) while **never** mislabeling legitimate musical tension, passing tones, chromaticism, or jazz harmony as errors. Audition exact timestamps.
4. Separate stems (optional CPU worker) and inspect vocal pitch/vibrato/timing (**Vocal Doctor**).
5. Compare multiple Suno versions side-by-side (**Comparison Lab**, loudness-matched A/B) separating objective metrics, theory findings, artistic notes, and user ratings.
6. Use **Suno Studio + AI Producer Agent** (optional cloud/local LLM via user's own API key/Ollama) to generate grounded repair plans and improved Suno prompts based on real measured evidence.

## 3. Post-MVP Modules (Phases 6–10)

- **Vietnamese Vocal Intelligence (P2):** Honest baseline + benchmark for Vietnamese singing ASR, syllable/tone analysis, and intelligibility.
- **Audio Editor & REAPER Bridge (P2):** Non-destructive trim/split/fade/markers + round-trip export of stems & theory markers to REAPER 7.x.
- **AI Mixing & Mastering Studio (P2):** Permissive SciPy/NumPy DSP chain, LUFS/true-peak metering, A/B bypass/rollback.
- **AI Composer & Experimental Music Lab (P3):** Lyric/chord/melody tools, MIDI/MusicXML/OSMD, procedural music.

## 4. Non-Functional Requirements

- **Offline-first:** All P0/P1 analysis and DSP work without internet or API keys.
- **UI Languages:** Vietnamese (`vi`) and English (`en`).
- **Safety:** Zero modification of original audio; zero secret leakage; zero unconsented cloud uploads.
- **Honesty:** No fake progress bars, no demo data presented as real analysis, unimplemented views labeled `Planned`.
