import React, { useEffect, useRef, useState } from "react";
import { ApiClient } from "../api";

export interface KaraokeWord {
  word: string;
  start: number;
  end: number;
}

export interface KaraokeLine {
  start: number;
  end: number;
  text: string;
  words?: KaraokeWord[];
}

interface Props {
  api: ApiClient | null;
  project: any | null;
  versions: any[];
  activeVersion: any | null;
  onPlayVersion: (v: any) => void;
  onRefreshProject: () => Promise<void>;
  onError: (msg: string) => void;
  L: (vi: string, en: string) => string;
}

export function VocalRecordingStudio({
  api,
  project,
  versions,
  activeVersion,
  onPlayVersion,
  onRefreshProject,
  onError,
  L,
}: Props) {
  // Beat & Vocal selectors
  const [beatId, setBeatId] = useState<string>("");
  const [vocalId, setVocalId] = useState<string>("");
  const [asrSourceId, setAsrSourceId] = useState<string>("");

  // Karaoke teleprompter state
  const [lines, setLines] = useState<KaraokeLine[]>([]);
  const [refLyrics, setRefLyrics] = useState("");
  const [asrModel, setAsrModel] = useState("tiny");
  const [syncingKaraoke, setSyncingKaraoke] = useState(false);
  const [editingLines, setEditingLines] = useState(false);
  const [karaokeMsg, setKaraokeMsg] = useState<string | null>(null);

  // Recording state
  const [recState, setRecState] = useState<"idle" | "countdown" | "recording" | "uploading">("idle");
  const [countdown, setCountdown] = useState(3);
  const [recTime, setRecTime] = useState(0);
  const [micLevel, setMicLevel] = useState(0);
  const [takeLabel, setTakeLabel] = useState("my_vocal_take");

  const beatAudioRef = useRef<HTMLAudioElement | null>(null);
  const mediaRecRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const rafRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);

  // Studio Vocal Chain parameters
  const [pitchStrength, setPitchStrength] = useState(0.55);
  const [eqPreset, setEqPreset] = useState("bright_studio");
  const [reverbPreset, setReverbPreset] = useState("ballad_hall");
  const [compPreset, setCompPreset] = useState("balanced");
  const [noiseGateDb, setNoiseGateDb] = useState(-42);
  const [deEssAmount, setDeEssAmount] = useState(0.45);
  const [syncShiftMs, setSyncShiftMs] = useState(-60);
  const [vocalGainDb, setVocalGainDb] = useState(0.5);
  const [beatGainDb, setBeatGainDb] = useState(-1.5);
  const [masterPreset, setMasterPreset] = useState("streaming_balanced_-14");
  const [processingVocal, setProcessingVocal] = useState(false);
  const [studioResult, setStudioResult] = useState<any | null>(null);

  // Auto-select sensible defaults when project/versions change
  useEffect(() => {
    if (!versions.length) return;
    if (!beatId || !versions.some((v) => v.id === beatId)) {
      const inst = versions.find((v) => /no_vocals|instrumental|arrange:/i.test(String(v.label || "")));
      setBeatId((inst || activeVersion || versions[0]).id);
    }
    if (!vocalId || !versions.some((v) => v.id === vocalId)) {
      const voc = versions.find((v) => /my_vocal|vocal/i.test(String(v.label || "")));
      setVocalId((voc || activeVersion || versions[0]).id);
    }
    if (!asrSourceId || !versions.some((v) => v.id === asrSourceId)) {
      const voc = versions.find((v) => /stem:vocals|roformer.*vocal/i.test(String(v.label || "")));
      setAsrSourceId((voc || activeVersion || versions[0]).id);
    }
  }, [versions, activeVersion?.id]);

  // Load saved karaoke lyrics for current project
  useEffect(() => {
    if (!api || !project) {
      setLines([]);
      return;
    }
    api.get<{ lines: KaraokeLine[] }>(`/projects/${project.id}/karaoke-lyrics`)
      .then((res) => setLines(res.lines || []))
      .catch(() => setLines([]));
  }, [api, project?.id]);

  // Cleanup audio resources on unmount
  useEffect(() => {
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
      audioCtxRef.current?.close().catch(() => {});
    };
  }, []);

  const handleGenerateKaraoke = async () => {
    if (!api || !project || !asrSourceId) return;
    setSyncingKaraoke(true);
    setKaraokeMsg(L("Đang chạy Whisper bóc mốc thời gian từng câu hát...", "Running Whisper to extract Karaoke timestamps..."));
    try {
      const res = await api.post<{ lines: KaraokeLine[] }>(`/projects/${project.id}/karaoke-lyrics/generate`, {
        audio_version_id: asrSourceId,
        asr_model: asrModel,
        language: "vi",
        reference_lyrics: refLyrics,
      });
      setLines(res.lines || []);
      setKaraokeMsg(L(`Đã tạo ${res.lines?.length || 0} dòng lời Karaoke!`, `Generated ${res.lines?.length || 0} Karaoke lines!`));
    } catch (e: any) {
      onError(e.message);
      setKaraokeMsg(null);
    } finally {
      setSyncingKaraoke(false);
    }
  };

  const handleSaveKaraoke = async () => {
    if (!api || !project) return;
    try {
      await api.put(`/projects/${project.id}/karaoke-lyrics`, { lines });
      setEditingLines(false);
      setKaraokeMsg(L("Đã lưu lời Karaoke đã chỉnh sửa.", "Saved edited Karaoke lyrics."));
    } catch (e: any) {
      onError(e.message);
    }
  };

  const startRecordingFlow = async () => {
    if (!api || !project || !beatId) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
      streamRef.current = stream;

      // Setup live mic VU meter
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const buf = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        analyser.getByteTimeDomainData(buf);
        let peak = 0;
        for (let i = 0; i < buf.length; i++) {
          const v = Math.abs(buf[i] - 128) / 128;
          if (v > peak) peak = v;
        }
        setMicLevel(Math.min(1, peak * 2.2));
        if (beatAudioRef.current) setRecTime(beatAudioRef.current.currentTime);
        rafRef.current = requestAnimationFrame(tick);
      };
      rafRef.current = requestAnimationFrame(tick);

      // 3-2-1 Countdown before beat + recording starts
      setRecState("countdown");
      for (let c = 3; c >= 1; c--) {
        setCountdown(c);
        await new Promise((r) => setTimeout(r, 750));
      }

      chunksRef.current = [];
      const mr = new MediaRecorder(stream, { mimeType: MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm" });
      mediaRecRef.current = mr;
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = async () => {
        setRecState("uploading");
        try {
          const blob = new Blob(chunksRef.current, { type: "audio/webm" });
          const cleanLabel = `${takeLabel.trim() || "my_vocal"}_${new Date().toTimeString().slice(0, 5).replace(":", "")}`;
          const saved = await api.uploadRecording(project.id, blob, cleanLabel);
          await onRefreshProject();
          if (saved?.version?.id) setVocalId(saved.version.id);
          setKaraokeMsg(L(`Đã lưu bản thu "${cleanLabel}" vào dự án!`, `Saved vocal take "${cleanLabel}"!`));
        } catch (e: any) {
          onError(e.message);
        } finally {
          setRecState("idle");
          setMicLevel(0);
        }
      };

      // Start beat playback & recording together
      if (beatAudioRef.current) {
        beatAudioRef.current.currentTime = 0;
        await beatAudioRef.current.play();
      }
      mr.start(250);
      setRecState("recording");
    } catch (e: any) {
      onError(L("Không mở được micro: ", "Mic error: ") + e.message);
      setRecState("idle");
    }
  };

  const stopRecordingFlow = () => {
    if (beatAudioRef.current) {
      beatAudioRef.current.pause();
    }
    if (mediaRecRef.current && mediaRecRef.current.state !== "inactive") {
      mediaRecRef.current.stop();
    }
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    audioCtxRef.current?.close().catch(() => {});
  };

  const handlePolishOnly = async () => {
    if (!api || !project || !vocalId) return;
    setProcessingVocal(true);
    try {
      const res = await api.post<any>(`/projects/${project.id}/vocal-studio/polish`, {
        audio_version_id: vocalId,
        noise_gate_db: noiseGateDb,
        pitch_strength: pitchStrength,
        eq_preset: eqPreset,
        de_ess_amount: deEssAmount,
        comp_preset: compPreset,
        reverb_preset: reverbPreset,
        label: "vocal_studio_polished",
      });
      setStudioResult(res);
      await onRefreshProject();
    } catch (e: any) {
      onError(e.message);
    } finally {
      setProcessingVocal(false);
    }
  };

  const handleMixOverBeat = async () => {
    if (!api || !project || !vocalId || !beatId) return;
    setProcessingVocal(true);
    try {
      const res = await api.post<any>(`/projects/${project.id}/vocal-studio/mix-over-beat`, {
        vocal_version_id: vocalId,
        beat_version_id: beatId,
        vocal_gain_db: vocalGainDb,
        beat_gain_db: beatGainDb,
        sync_shift_ms: syncShiftMs,
        polish_vocal: true,
        noise_gate_db: noiseGateDb,
        pitch_strength: pitchStrength,
        eq_preset: eqPreset,
        de_ess_amount: deEssAmount,
        comp_preset: compPreset,
        reverb_preset: reverbPreset,
        master_preset: masterPreset,
        label: "my_vocal_master",
        export_format: "mp3",
      });
      setStudioResult(res);
      await onRefreshProject();
    } catch (e: any) {
      onError(e.message);
    } finally {
      setProcessingVocal(false);
    }
  };

  // Determine active karaoke line index based on recTime
  const activeIdx = lines.findIndex((ln, idx) => {
    const nextStart = idx + 1 < lines.length ? lines[idx + 1].start : ln.end + 1.5;
    return recTime >= ln.start - 0.15 && recTime < Math.max(ln.end, nextStart);
  });
  const displayIdx = activeIdx >= 0 ? activeIdx : lines.findIndex((ln) => ln.start > recTime);
  const currentLine = activeIdx >= 0 ? lines[activeIdx] : null;
  const nextLine1 = lines[activeIdx >= 0 ? activeIdx + 1 : Math.max(0, displayIdx)] || null;
  const nextLine2 = lines[(activeIdx >= 0 ? activeIdx + 2 : Math.max(0, displayIdx) + 1)] || null;

  return (
    <>
      {/* SECTION A: MINI RECORDING BOOTH + KARAOKE TELEPROMPTER */}
      <div className="card" style={{ borderColor: recState === "recording" ? "var(--err)" : "var(--accent)" }}>
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
          <div>
            <h3 style={{ margin: 0 }}>{L("Phòng Thu Mini + Lời Chạy Karaoke", "Vocal Recording Booth & Karaoke Teleprompter")}</h3>
            <div className="muted" style={{ fontSize: 12 }}>
              {L("Đeo tai nghe để tiếng Beat không lọt vào micro. Bấm Thu âm để hát theo lời chạy thời gian thực.",
                 "Wear headphones to avoid beat bleed. Press Record to sing along with real-time Karaoke lyrics.")}
            </div>
          </div>
          <div className="row">
            {recState === "idle" ? (
              <button className="btn primary" style={{ background: "#e74c3c", borderColor: "#e74c3c" }}
                disabled={!project || !beatId} onClick={startRecordingFlow}>
                ● {L("Bắt đầu Thu âm", "Start Recording")}
              </button>
            ) : recState === "countdown" ? (
              <button className="btn" disabled style={{ fontWeight: 700, fontSize: 15 }}>
                {L(`Chuẩn bị hát... ${countdown}`, `Get ready... ${countdown}`)}
              </button>
            ) : recState === "recording" ? (
              <button className="btn primary" onClick={stopRecordingFlow}>
                ■ {L(`Dừng & Lưu (${recTime.toFixed(1)}s)`, `Stop & Save (${recTime.toFixed(1)}s)`)}
              </button>
            ) : (
              <button className="btn" disabled>{L("Đang lưu bản thu...", "Saving take...")}</button>
            )}
          </div>
        </div>

        {/* Beat & Take Label row */}
        <div className="row" style={{ marginBottom: 10, flexWrap: "wrap" }}>
          <span className="muted">{L("Nhạc Beat nền:", "Backing Beat:")}</span>
          <select value={beatId} onChange={(e) => setBeatId(e.target.value)} style={{ minWidth: 220 }}>
            {versions.map((v) => (
              <option key={v.id} value={v.id}>{v.asset_name} ({v.label})</option>
            ))}
          </select>
          <span className="muted">{L("Tên bản thu:", "Take label:")}</span>
          <input value={takeLabel} onChange={(e) => setTakeLabel(e.target.value)} style={{ width: 150 }} />
          {recState === "recording" && (
            <div className="row" style={{ flex: 1, minWidth: 120 }}>
              <span className="badge err">REC</span>
              <div style={{ flex: 1, height: 8, background: "var(--bg)", borderRadius: 4, overflow: "hidden" }}>
                <div style={{ width: `${Math.round(micLevel * 100)}%`, height: "100%", background: micLevel > 0.85 ? "var(--err)" : "var(--ok)", transition: "width 60ms" }} />
              </div>
            </div>
          )}
        </div>

        {/* Hidden Beat Audio element for recording & karaoke preview */}
        {api && project && beatId && (
          <audio
            ref={beatAudioRef}
            src={api.audioUrl(project.id, beatId)}
            controls
            onTimeUpdate={() => setRecTime(beatAudioRef.current?.currentTime || 0)}
            onEnded={() => { if (recState === "recording") stopRecordingFlow(); }}
            style={{ width: "100%", height: 34, marginBottom: 10 }}
          />
        )}

        {/* KARAOKE TELEPROMPTER SCREEN */}
        <div style={{
          background: "#0d1117", border: "1px solid var(--border)", borderRadius: 10,
          padding: "18px 20px", textAlign: "center", minHeight: 130, marginBottom: 10,
          display: "flex", flexDirection: "column", justifyContent: "center", gap: 8,
        }}>
          {recState === "countdown" ? (
            <div style={{ fontSize: 44, fontWeight: 800, color: "#f59e0b" }}>{countdown}</div>
          ) : lines.length === 0 ? (
            <div className="muted">
              {L("Chưa có lời Karaoke. Bấm 'Tạo lời Karaoke (Whisper)' bên dưới để tự động bóc mốc thời gian từ bản gốc Suno.",
                 "No Karaoke lyrics yet. Click 'Generate Karaoke (Whisper)' below to sync lyrics from your song.")}
            </div>
          ) : (
            <>
              <div style={{ fontSize: 22, fontWeight: 700, color: "#34d399", lineHeight: 1.35, minHeight: 32 }}>
                {currentLine ? (
                  currentLine.words && currentLine.words.length > 0 ? (
                    currentLine.words.map((w, wi) => (
                      <span key={wi} style={{
                        color: recTime >= w.start ? "#34d399" : "#94a3b8",
                        marginRight: 6, transition: "color 80ms",
                      }}>{w.word}</span>
                    ))
                  ) : currentLine.text
                ) : (
                  <span style={{ color: "#64748b", fontSize: 16 }}>♪ {L("Nhạc dạo...", "Instrumental...")} ♪</span>
                )}
              </div>
              {nextLine1 && (
                <div style={{ fontSize: 15, color: "#cbd5e1", opacity: 0.85 }}>{nextLine1.text}</div>
              )}
              {nextLine2 && (
                <div style={{ fontSize: 13, color: "#64748b", opacity: 0.7 }}>{nextLine2.text}</div>
              )}
            </>
          )}
        </div>

        {/* KARAOKE GENERATOR & INLINE EDITOR */}
        <div className="row" style={{ flexWrap: "wrap", justifyContent: "space-between", gap: 8 }}>
          <div className="row" style={{ flexWrap: "wrap" }}>
            <span className="muted" style={{ fontSize: 12 }}>{L("Nguồn bóc lời:", "ASR Source:")}</span>
            <select value={asrSourceId} onChange={(e) => setAsrSourceId(e.target.value)}>
              {versions.map((v) => (
                <option key={v.id} value={v.id}>{v.asset_name} ({v.label})</option>
              ))}
            </select>
            <select value={asrModel} onChange={(e) => setAsrModel(e.target.value)}>
              <option value="tiny">Whisper Tiny (Nhanh ~10s)</option>
              <option value="base">Whisper Base (Chính xác hơn)</option>
              <option value="small">Whisper Small (Chuẩn tiếng Việt)</option>
            </select>
            <button className="btn primary" disabled={!project || !asrSourceId || syncingKaraoke} onClick={handleGenerateKaraoke}>
              {syncingKaraoke ? L("Đang bóc lời...", "Syncing...") : L("Tạo lời Karaoke (Whisper)", "Generate Karaoke")}
            </button>
          </div>
          {lines.length > 0 && (
            <button className="btn" onClick={() => setEditingLines((e) => !e)}>
              {editingLines ? L("Đóng sửa lời", "Close Editor") : L("Sửa chữ tiếng Việt", "Edit Lyrics")}
            </button>
          )}
        </div>

        <textarea
          value={refLyrics}
          onChange={(e) => setRefLyrics(e.target.value)}
          rows={2}
          placeholder={L("(Tùy chọn) Dán lời bài hát chuẩn từ Suno vào đây trước khi bấm 'Tạo lời Karaoke' để giữ đúng 100% chính tả tiếng Việt...",
                         "(Optional) Paste clean reference lyrics here before generating Karaoke to keep exact spelling...")}
          style={{ width: "100%", marginTop: 8, background: "var(--bg)", color: "var(--text)", border: "1px solid var(--border)", borderRadius: 6, padding: 8, fontSize: 12 }}
        />
        {karaokeMsg && <div style={{ color: "var(--ok)", marginTop: 6, fontSize: 12 }}>{karaokeMsg}</div>}

        {editingLines && lines.length > 0 && (
          <div style={{ marginTop: 10, maxHeight: 220, overflowY: "auto", border: "1px solid var(--border)", borderRadius: 6, padding: 8 }}>
            {lines.map((ln, idx) => (
              <div key={idx} className="row" style={{ marginBottom: 4 }}>
                <span className="muted" style={{ width: 78, fontSize: 11 }}>{ln.start.toFixed(1)}s–{ln.end.toFixed(1)}s</span>
                <input
                  value={ln.text}
                  onChange={(e) => {
                    const copy = [...lines];
                    copy[idx] = { ...copy[idx], text: e.target.value, words: [] };
                    setLines(copy);
                  }}
                  style={{ flex: 1 }}
                />
              </div>
            ))}
            <button className="btn primary" style={{ marginTop: 6 }} onClick={handleSaveKaraoke}>
              {L("Lưu lời Karaoke", "Save Karaoke Lyrics")}
            </button>
          </div>
        )}
      </div>

      {/* SECTION B: STUDIO VOCAL CHAIN & MIX OVER BEAT */}
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
          <div>
            <h3 style={{ margin: 0 }}>{L("Làm đẹp Giọng hát & Ghép Beat (Studio Vocal Chain)", "Studio Vocal Polish & Mix-Over-Beat")}</h3>
            <div className="muted" style={{ fontSize: 12 }}>
              {L("Dọn ồn phòng • Chỉnh cao độ tự nhiên • EQ sáng giọng • De-Esser giảm chói s/x • Nén đều câu hát • Reverb phòng thu",
                 "Room Noise Gate • Smart Pitch Tune • Studio EQ • De-Esser • Vocal Comp • Studio Reverb")}
            </div>
          </div>
        </div>

        <div className="grid-2" style={{ gap: 10, marginBottom: 10 }}>
          <div>
            <div className="muted" style={{ fontSize: 11, marginBottom: 3 }}>{L("Track Giọng hát (Vocal):", "Vocal Track:")}</div>
            <select value={vocalId} onChange={(e) => setVocalId(e.target.value)} style={{ width: "100%" }}>
              {versions.map((v) => <option key={v.id} value={v.id}>{v.asset_name} ({v.label})</option>)}
            </select>
          </div>
          <div>
            <div className="muted" style={{ fontSize: 11, marginBottom: 3 }}>{L("Chỉnh cao độ (Smart Pitch Tune):", "Smart Pitch Tune:")}</div>
            <select value={pitchStrength} onChange={(e) => setPitchStrength(Number(e.target.value))} style={{ width: "100%" }}>
              <option value={0}>{L("Tắt (Giữ nguyên giọng gốc 0%)", "Off (0%)")}</option>
              <option value={0.4}>{L("Nhẹ tự nhiên (40% — Ballad/Acoustic)", "Natural (40%)")}</option>
              <option value={0.55}>{L("Cân bằng phòng thu (55% — Khuyên dùng)", "Studio Balanced (55%)")}</option>
              <option value={0.85}>{L("Chặt chuẩn Pop (85%)", "Pop Tight (85%)")}</option>
            </select>
          </div>
          <div>
            <div className="muted" style={{ fontSize: 11, marginBottom: 3 }}>{L("Màu giọng (Studio EQ):", "Vocal EQ:")}</div>
            <select value={eqPreset} onChange={(e) => setEqPreset(e.target.value)} style={{ width: "100%" }}>
              <option value="bright_studio">{L("Sáng phòng thu (Giảm ù + Sáng rõ chữ)", "Bright Studio")}</option>
              <option value="warm_ballad">{L("Ấm áp Ballad (Dày giọng)", "Warm Ballad")}</option>
              <option value="pop_presence">{L("Nổi bật Pop (Rõ nét cắt beat)", "Pop Presence")}</option>
            </select>
          </div>
          <div>
            <div className="muted" style={{ fontSize: 11, marginBottom: 3 }}>{L("Độ vang phòng thu (Reverb):", "Studio Reverb:")}</div>
            <select value={reverbPreset} onChange={(e) => setReverbPreset(e.target.value)} style={{ width: "100%" }}>
              <option value="dry">{L("Khô hoàn toàn (Dry)", "Dry")}</option>
              <option value="small_room">{L("Phòng nhỏ tự nhiên (Small Room)", "Small Room")}</option>
              <option value="ballad_hall">{L("Ballad Hall mượt (Khuyên dùng)", "Ballad Hall")}</option>
              <option value="wide_stage">{L("Sân khấu rộng (Wide Stage)", "Wide Stage")}</option>
            </select>
          </div>
        </div>

        <div className="row" style={{ flexWrap: "wrap", gap: 12, marginBottom: 12, fontSize: 12 }}>
          <label className="row">
            <span className="muted">{L("Bù trễ micro (ms):", "Mic Sync (ms):")}</span>
            <input type="number" step={10} value={syncShiftMs} onChange={(e) => setSyncShiftMs(Number(e.target.value))} style={{ width: 72 }} />
          </label>
          <label className="row">
            <span className="muted">Vocal (dB):</span>
            <input type="number" step={0.5} value={vocalGainDb} onChange={(e) => setVocalGainDb(Number(e.target.value))} style={{ width: 64 }} />
          </label>
          <label className="row">
            <span className="muted">Beat (dB):</span>
            <input type="number" step={0.5} value={beatGainDb} onChange={(e) => setBeatGainDb(Number(e.target.value))} style={{ width: 64 }} />
          </label>
          <label className="row">
            <span className="muted">Gate (dB):</span>
            <input type="number" step={2} value={noiseGateDb} onChange={(e) => setNoiseGateDb(Number(e.target.value))} style={{ width: 64 }} />
          </label>
          <label className="row">
            <span className="muted">De-Esser:</span>
            <select value={deEssAmount} onChange={(e) => setDeEssAmount(Number(e.target.value))}>
              <option value={0}>Off</option>
              <option value={0.45}>Medium (45%)</option>
              <option value={0.75}>Strong (75%)</option>
            </select>
          </label>
          <label className="row">
            <span className="muted">Comp:</span>
            <select value={compPreset} onChange={(e) => setCompPreset(e.target.value)}>
              <option value="gentle">Gentle</option>
              <option value="balanced">Balanced</option>
              <option value="tight">Tight</option>
            </select>
          </label>
          <label className="row">
            <span className="muted">Master:</span>
            <select value={masterPreset} onChange={(e) => setMasterPreset(e.target.value)}>
              <option value="streaming_balanced_-14">-14 LUFS</option>
              <option value="ballad_dynamic_-16">-16 LUFS</option>
            </select>
          </label>
        </div>

        <div className="row">
          <button className="btn" disabled={!project || !vocalId || processingVocal} onClick={handlePolishOnly}>
            {processingVocal ? L("Đang xử lý...", "Processing...") : L("Chỉ Làm đẹp Vocal", "Polish Vocal Only")}
          </button>
          <button className="btn primary" disabled={!project || !vocalId || !beatId || processingVocal} onClick={handleMixOverBeat}>
            {processingVocal ? L("Đang xử lý & Master...", "Mixing & Mastering...") : L("Làm đẹp Vocal + Ghép Beat + Master 1 Chạm", "Polish + Mix Over Beat + Master")}
          </button>
        </div>

        {studioResult && (
          <div className="card" style={{ marginTop: 10, borderColor: "var(--ok)" }}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div>
                <strong>{studioResult.version?.label}</strong>{" "}
                {studioResult.report?.after_master ? (
                  <span className="muted">
                    — {studioResult.report.after_master.integrated_lufs} LUFS | True Peak {studioResult.report.after_master.true_peak_dbtp} dBTP | Clip {studioResult.report.after_master.clipped_samples}
                  </span>
                ) : studioResult.report?.after ? (
                  <span className="muted">
                    — {studioResult.report.after.integrated_lufs} LUFS | Pitch fixes: {studioResult.report.pitch_fixes_applied}
                  </span>
                ) : null}
              </div>
              {studioResult.version && (
                <button className="btn primary" onClick={() => onPlayVersion(studioResult.version)}>
                  ▶ {L("Nghe thử ngay", "Play Now")}
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
