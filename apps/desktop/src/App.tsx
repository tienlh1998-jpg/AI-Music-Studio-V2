import React, { useEffect, useRef, useState } from "react";
import { ApiClient, resolveConfig } from "./api";
import { EnergyChart, WaveformData, WaveformView } from "./components/WaveformView";
import { VocalRecordingStudio } from "./components/VocalRecordingStudio";

type NavKey =
  | "projects"
  | "analysis"
  | "stems"
  | "vocal"
  | "mix_master"
  | "suno"
  | "settings"
  | "guide";

const WORKFLOW_TABS: { key: NavKey; vi: string; en: string }[] = [
  { key: "projects", vi: "1. Dự án & Media", en: "1. Projects & Media" },
  { key: "analysis", vi: "2. Phân tích & Nhạc lý", en: "2. Analysis & Theory" },
  { key: "stems", vi: "3. Tách Stem (AI)", en: "3. Stem Separation" },
  { key: "vocal", vi: "4. Thu âm & Studio Vocal", en: "4. Record & Vocal Studio" },
  { key: "mix_master", vi: "5. Khử AI, Sửa & Master", en: "5. De-Artifact, Mix & Master" },
  { key: "suno", vi: "6. Suno & So sánh A/B", en: "6. Suno & A/B Lab" },
  { key: "settings", vi: "7. Cài đặt & AI Models", en: "7. Settings & AI" },
  { key: "guide", vi: "8. Hướng dẫn mẫu", en: "8. Quick Guide" },
];

export function App() {
  const [api, setApi] = useState<ApiClient | null>(null);
  const [backendOk, setBackendOk] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lang, setLang] = useState<"vi" | "en">("vi");
  const [nav, setNav] = useState<NavKey>("projects");

  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [projects, setProjects] = useState<any[]>([]);
  const [activeProject, setActiveProject] = useState<any | null>(null);
  const [newProjName, setNewProjName] = useState("");
  const [engines, setEngines] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [activeVersion, setActiveVersion] = useState<any | null>(null);

  const [latestAnalysis, setLatestAnalysis] = useState<any | null>(null);
  const [theoryAudit, setTheoryAudit] = useState<any | null>(null);
  const [aiDetect, setAiDetect] = useState<any | null>(null);
  const [aiScanning, setAiScanning] = useState(false);
  const [theoryGenre, setTheoryGenre] = useState("pop");
  const [vocalAudit, setVocalAudit] = useState<any | null>(null);
  const [stemReport, setStemReport] = useState<any | null>(null);
  const [sepEngine, setSepEngine] = useState<"roformer" | "demucs">("roformer");

  const [reaperResult, setReaperResult] = useState<any | null>(null);

  const [comparison, setComparison] = useState<any | null>(null);
  const [sunoGenre, setSunoGenre] = useState("vpop_ballad");
  const [sunoVocal, setSunoVocal] = useState("female_warm");
  const [sunoBuilt, setSunoBuilt] = useState<any | null>(null);
  const [sunoPlan, setSunoPlan] = useState<any | null>(null);

  const [viLyrics, setViLyrics] = useState("[Verse 1]\nChiều nay mưa rơi nhớ thương người");
  const [viReport, setViReport] = useState<any | null>(null);

  const [trimStart, setTrimStart] = useState(0);
  const [trimEnd, setTrimEnd] = useState(30);
  const [masterPreset, setMasterPreset] = useState("suno_de_artifact_warm_-14");
  const [dspReport, setDspReport] = useState<any | null>(null);
  const [repairMsg, setRepairMsg] = useState<string | null>(null);
  const [mastering, setMastering] = useState(false);
  const [lastMasteredVersion, setLastMasteredVersion] = useState<any | null>(null);

  // AI Producer Multi-turn Chat
  const [agentMode, setAgentMode] = useState<"advisor" | "copilot" | "autopilot">("autopilot");
  const [chatMessages, setChatMessages] = useState<any[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatSending, setChatSending] = useState(false);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const [aiProviders, setAiProviders] = useState<any[]>([]);
  const [maskedKeys, setMaskedKeys] = useState<Record<string, string>>({});
  const [selectedProvider, setSelectedProvider] = useState("local_offline");
  const [selectedModel, setSelectedModel] = useState("local-rule-advisor");
  const [selectedEndpoint, setSelectedEndpoint] = useState("");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [providerMsg, setProviderMsg] = useState<string | null>(null);
  const [customProv, setCustomProv] = useState({
    id: "", name: "", endpoint: "https://", default_model: "", kind: "openai_compatible", api_key: "",
  });

  const [waveform, setWaveform] = useState<WaveformData | null>(null);
  const [midiExportMsg, setMidiExportMsg] = useState<string | null>(null);

  // Audio transport
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [loop, setLoop] = useState(false);
  const [curTime, setCurTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(0.9);

  const L = (vi: string, en: string) => (lang === "vi" ? vi : en);

  useEffect(() => {
    let mounted = true;
    resolveConfig().then(async (cfg) => {
      const client = new ApiClient(cfg);
      if (!mounted) return;
      setApi(client);
      for (let i = 0; i < 30; i++) {
        try {
          await client.get("/health");
          if (!mounted) return;
          setBackendOk(true);
          break;
        } catch {
          await new Promise((r) => setTimeout(r, 300));
        }
      }
    });
    return () => { mounted = false; };
  }, []);

  const refreshAll = async (client: ApiClient) => {
    try {
      const [capsRes, setRes, projRes, engRes, jobRes, provRes] = await Promise.all([
        client.get<Record<string, unknown>>("/system/capabilities"),
        client.get<Record<string, unknown>>("/settings"),
        client.get<any[]>("/projects"),
        client.get<any[]>("/engines"),
        client.get<any[]>("/jobs?limit=20"),
        client.get<{ providers: any[]; configured_keys_masked: Record<string, string> }>("/ai/providers"),
      ]);
      setCaps(capsRes);
      setSettings(setRes);
      setProjects(projRes);
      setEngines(engRes);
      setJobs(jobRes);
      setAiProviders(provRes.providers || []);
      setMaskedKeys(provRes.configured_keys_masked || {});
      if (setRes.language === "vi" || setRes.language === "en") setLang(setRes.language);
      if (setRes.ai_provider) setSelectedProvider(String(setRes.ai_provider));
      if (setRes.ai_model) setSelectedModel(String(setRes.ai_model));
      if (setRes.ai_endpoint !== undefined) setSelectedEndpoint(String(setRes.ai_endpoint || ""));
      document.documentElement.classList.toggle("light", setRes.theme === "light");
      setError(null);
    } catch (e: any) {
      setError(e.message || String(e));
    }
  };

  useEffect(() => {
    if (api && backendOk) refreshAll(api);
  }, [api, backendOk]);

  // Global live job poller
  useEffect(() => {
    if (!api || !backendOk) return;
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");
    if (!hasActive) return;
    const timer = setInterval(async () => {
      try {
        const latest = await api.get<any[]>("/jobs?limit=20");
        const stillActive = latest.some((j) => j.status === "queued" || j.status === "running");
        setJobs(latest);
        if (!stillActive && activeProject) {
          const finishedBp = latest.find((j) => j.kind === "transcription.basic_pitch" && j.status === "succeeded");
          if (finishedBp?.result?.filename) {
            setRepairMsg(`Polyphonic MIDI: ${finishedBp.result.filename} (${finishedBp.result.notes_count} notes)`);
          }
          await openProject(activeProject.id);
        }
      } catch {
        // ignore transient poll error
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [api, backendOk, jobs, activeProject]);

  useEffect(() => {
    if (!api || !activeProject || !activeVersion) {
      setWaveform(null);
      return;
    }
    api
      .get<WaveformData>(`/projects/${activeProject.id}/versions/${activeVersion.id}/waveform?bins=800`)
      .then(setWaveform)
      .catch(() => setWaveform(null));
  }, [api, activeProject, activeVersion]);

  const seekAndPlay = (sec: number, autoPlay = false) => {
    if (!audioRef.current) return;
    audioRef.current.currentTime = Math.max(0, sec);
    setCurTime(sec);
    if (autoPlay) audioRef.current.play().catch(() => {});
  };

  const playVersionNow = (v: any) => {
    setActiveVersion(v);
    setTimeout(() => {
      if (audioRef.current) {
        audioRef.current.currentTime = 0;
        audioRef.current.play().catch(() => {});
      }
    }, 120);
  };

  const openProject = async (id: string) => {
    if (!api) return;
    try {
      const [p, an, chatRes] = await Promise.all([
        api.get<any>(`/projects/${id}`),
        api.get<any[]>(`/projects/${id}/analyses`),
        api.get<any[]>(`/projects/${id}/chat`).catch(() => []),
      ]);
      setActiveProject(p);
      setActiveVersion((prev: any) => (prev && p.versions?.some((x: any) => x.id === prev.id) ? prev : p.versions?.[0] || null));
      setLatestAnalysis(an.find((a) => a.analysis_type === "music_intelligence") || null);
      setTheoryAudit(an.find((a) => a.analysis_type === "music_theory") || null);
      setAiDetect(an.find((a) => a.analysis_type === "ai_detection") || null);
      setVocalAudit(an.find((a) => a.analysis_type === "vocal") || null);
      setStemReport(an.find((a) => a.analysis_type === "stem_separation") || null);
      setChatMessages(chatRes || []);
      setError(null);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const submitJob = async (path: string, body: unknown) => {
    if (!api) return;
    try {
      const job = await api.post<any>(path, body);
      setJobs((prev) => [job, ...prev.filter((j) => j.id !== job.id)]);
      setError(null);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleCreateProject = async () => {
    if (!api || !newProjName.trim()) return;
    try {
      const created = await api.post<any>("/projects", { name: newProjName.trim() });
      setNewProjName("");
      await refreshAll(api);
      await openProject(created.id);
    } catch (e: any) { setError(e.message); }
  };

  const handleUpload = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const file = ev.target.files?.[0];
    if (!api || !activeProject || !file) return;
    try {
      const ver = await api.uploadAudio(activeProject.id, file);
      await openProject(activeProject.id);
      setActiveVersion(ver);
    } catch (e: any) { setError(e.message); }
    finally { ev.target.value = ""; }
  };

  const handleExportMidi = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/export-midi`);
      setMidiExportMsg(`Exported ${res.filename} (${res.tracks} tracks, ${res.chord_events} chords)`);
      window.open(`${api.cfg.apiUrl}${res.download_url}?token=${encodeURIComponent(api.cfg.apiToken)}`, "_blank");
    } catch (e: any) { setError(e.message); }
  };

  const handleExportReaper = async () => {
    if (!api || !activeProject) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/export-reaper`, { include_theory_markers: true });
      setReaperResult(res);
      setError(null);
    } catch (e: any) { setError(e.message); }
  };

  const handleOpenReaper = async () => {
    if (!api || !activeProject) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/open-reaper`, { include_theory_markers: true });
      setReaperResult(res);
      setError(null);
    } catch (e: any) { setError(e.message); }
  };

  const handleAutoRepairRemix = async () => {
    if (!api || !activeProject) return;
    const orig = (activeProject.versions || []).find((v: any) => v.read_only) || activeVersion;
    if (!orig) return;
    setMastering(true);
    setLastMasteredVersion(null);
    setRepairMsg(L("Đang sửa lỗi, ghép lại các stem gốc & chạy Master (chờ ~15–30 giây)...", "Repairing stems, remixing & mastering (~15-30s)..."));
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/repair-and-remix`, {
        source_version_id: orig.id,
        master_preset: masterPreset,
        label: `repaired_${masterPreset}`,
        export_format: "mp3",
      });
      setDspReport({ before: res.remix_report.before_master, after: res.remix_report.after_master });
      setLastMasteredVersion(res.version);
      setRepairMsg(L(
        `✅ Hoàn tất! Đã xuất '${res.version.label}' (${res.remix_report.after_master.integrated_lufs} LUFS, True Peak ${res.remix_report.after_master.true_peak_dbtp} dBTP, Clip ${res.remix_report.after_master.clipped_samples})`,
        `✅ Done! Created '${res.version.label}' (${res.remix_report.after_master.integrated_lufs} LUFS, True Peak ${res.remix_report.after_master.true_peak_dbtp} dBTP)`,
      ));
      await openProject(activeProject.id);
      setActiveVersion(res.version);
      setError(null);
    } catch (e: any) {
      setError(e.message);
      setRepairMsg(null);
    } finally {
      setMastering(false);
    }
  };

  const handleRenderMaster = async () => {
    if (!api || !activeProject || !activeVersion) return;
    setMastering(true);
    setLastMasteredVersion(null);
    setRepairMsg(L(`Đang chạy '${masterPreset}' trên '${activeVersion.asset_name}' (chờ ~15–30 giây)...`, `Running '${masterPreset}' on '${activeVersion.asset_name}' (~15-30s)...`));
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/master`, {
        preset: masterPreset, label: masterPreset, export_format: "mp3",
      });
      setDspReport(res.dsp_report);
      setLastMasteredVersion(res.version);
      const af = res.dsp_report?.after;
      setRepairMsg(L(
        `✅ Hoàn tất! Đã tạo bản mới '${res.version.label}' (${af?.integrated_lufs} LUFS, True Peak ${af?.true_peak_dbtp} dBTP, Clip ${af?.clipped_samples})`,
        `✅ Done! Created '${res.version.label}' (${af?.integrated_lufs} LUFS, True Peak ${af?.true_peak_dbtp} dBTP)`,
      ));
      await openProject(activeProject.id);
      setActiveVersion(res.version);
      setError(null);
    } catch (e: any) {
      setError(e.message);
      setRepairMsg(null);
    } finally {
      setMastering(false);
    }
  };

  const handleApplyTrimEdit = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/edit`, {
        ops: [
          { op: "trim", start_s: trimStart, end_s: trimEnd },
          { op: "fade", fade_in_s: 0.15, fade_out_s: 0.25 },
          { op: "normalize", target_dbfs: -1.0 },
        ],
        label: `trim_${trimStart}_${trimEnd}s`,
      });
      await openProject(activeProject.id);
      setActiveVersion(res.version);
    } catch (e: any) { setError(e.message); }
  };

  const handleCancelJob = async (jobId: string) => {
    if (!api) return;
    const updated = await api.post<any>(`/jobs/${jobId}/cancel`);
    setJobs((prev) => [updated, ...prev.filter((j) => j.id !== updated.id)]);
  };

  const handleSendChat = async (overrideMsg?: string) => {
    const text = (overrideMsg ?? chatInput).trim();
    if (!api || !activeProject || !text || chatSending) return;
    setChatSending(true);
    if (!overrideMsg) setChatInput("");
    setChatMessages((prev) => [...prev, { id: "pending", role: "user", content: text }]);
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/chat`, {
        message: text, mode: agentMode, version_id: activeVersion?.id,
        provider: selectedProvider, model: selectedModel, endpoint: selectedEndpoint || undefined,
      });
      setChatMessages(res.messages || []);
      if (res.refresh_project) await openProject(activeProject.id);
      setError(null);
      setTimeout(() => chatEndRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    } catch (e: any) {
      setChatMessages((prev) => prev.filter((m) => m.id !== "pending"));
      setError(e.message);
    } finally { setChatSending(false); }
  };

  const handleSaveSetting = async (patch: Record<string, unknown>) => {
    if (!api) return;
    const updated = await api.patch<Record<string, unknown>>("/settings", patch);
    setSettings(updated);
    if (patch.language === "vi" || patch.language === "en") setLang(patch.language);
    if (patch.theme) document.documentElement.classList.toggle("light", patch.theme === "light");
  };

  const handleSelectProvider = (pid: string) => {
    setSelectedProvider(pid);
    const meta = aiProviders.find((p) => p.id === pid);
    if (meta) {
      setSelectedModel(meta.default_model || "");
      setSelectedEndpoint(meta.default_endpoint || "");
    }
  };

  const handleSaveProviderConfig = async () => {
    if (!api) return;
    try {
      if (apiKeyInput.trim()) {
        const res = await api.post<any>("/ai/providers/key", { provider: selectedProvider, api_key: apiKeyInput.trim() });
        setMaskedKeys(res.configured_keys_masked || {});
        setApiKeyInput("");
      }
      await handleSaveSetting({ ai_provider: selectedProvider, ai_model: selectedModel, ai_endpoint: selectedEndpoint });
      setProviderMsg(`Saved '${selectedProvider}' (${selectedModel})`);
    } catch (e: any) { setError(e.message); }
  };

  const activeJob = jobs.find((j) => j.status === "running" || j.status === "queued");
  const audioSrc = api && activeProject && activeVersion ? api.audioUrl(activeProject.id, activeVersion.id) : undefined;
  const stemsList = (activeProject?.versions || []).filter((v: any) => v.asset_kind === "stem");

  return (
    <div className="shell">
      {/* TOP BAR */}
      <header className="topbar">
        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          <strong>AMS V2 Pro</strong>
          <span className="muted">|</span>
          <span>{activeProject ? activeProject.name : L("Trạm Phân Tích & Phối Khí Âm Nhạc", "Music Intelligence & Re-Production Studio")}</span>
          {activeProject && (activeProject.versions || []).length > 0 && (
            <>
              <span className="muted">›</span>
              <label className="row" style={{ gap: 5, fontSize: 12 }}>
                <span className="badge ok" style={{ fontWeight: 600 }}>{L("File đang chọn:", "Active File:")}</span>
                <select
                  value={activeVersion?.id || ""}
                  onChange={(e) => {
                    const found = (activeProject.versions || []).find((v: any) => v.id === e.target.value);
                    if (found) setActiveVersion(found);
                  }}
                  style={{ maxWidth: 320, borderColor: "var(--accent)", fontWeight: 600 }}
                >
                  {(activeProject.versions || []).map((v: any) => (
                    <option key={v.id} value={v.id}>
                      {v.read_only ? "★ [Gốc] " : ""}{v.asset_name} ({v.label})
                    </option>
                  ))}
                </select>
              </label>
            </>
          )}
          <span className={`badge ${backendOk ? "ok" : "err"}`}>{backendOk ? "Local-first" : "Offline"}</span>
        </div>
        <div className="row">
          {activeJob && (
            <>
              <span className="badge warn">{activeJob.kind}: {Math.round((activeJob.progress || 0) * 100)}%</span>
              <button className="btn" style={{ padding: "2px 7px", fontSize: 11 }} onClick={() => handleCancelJob(activeJob.id)}>Cancel</button>
            </>
          )}
          <button className="btn" onClick={() => handleSaveSetting({ language: lang === "vi" ? "en" : "vi" })}>
            {lang.toUpperCase()}
          </button>
        </div>
      </header>

      {/* MAIN 3-COLUMN WORKSPACE */}
      <div className="workspace">
        {/* LEFT SIDEBAR: 8-STEP PRO WORKFLOW */}
        <aside className="sidebar">
          <div className="muted" style={{ fontSize: 10.5, padding: "4px 8px", textTransform: "uppercase", letterSpacing: 0.6 }}>
            {L("Quy trình sản xuất", "Production Workflow")}
          </div>
          {WORKFLOW_TABS.map((tab) => (
            <button
              key={tab.key}
              className={`nav-btn ${nav === tab.key ? "active" : ""}`}
              onClick={() => setNav(tab.key)}
            >
              <span>{lang === "vi" ? tab.vi : tab.en}</span>
            </button>
          ))}
        </aside>

        {/* CENTER WORKSPACE */}
        <main className="center">
          {error && (
            <div className="card" style={{ borderColor: "var(--err)" }}>
              <strong style={{ color: "var(--err)" }}>Error: </strong>{error}
            </div>
          )}

          {/* 1. PROJECTS & MEDIA */}
          {nav === "projects" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="row">
                    <input value={newProjName} onChange={(e) => setNewProjName(e.target.value)}
                      placeholder={L("Tên bài hát / dự án mới...", "New song project name...")} style={{ minWidth: 240 }} />
                    <button className="btn primary" onClick={handleCreateProject} disabled={!backendOk}>
                      {L("+ Tạo dự án", "+ New Project")}
                    </button>
                  </div>
                  {activeProject && (
                    <label className="btn primary">
                      {L("+ Nhập file nhạc (WAV/MP3/FLAC)", "+ Import Audio")}
                      <input type="file" accept=".wav,.mp3,.flac,.m4a,.ogg" hidden onChange={handleUpload} />
                    </label>
                  )}
                </div>
                {projects.length > 0 && (
                  <div className="row" style={{ marginTop: 10 }}>
                    <span className="muted">{L("Dự án:", "Projects:")}</span>
                    {projects.map((p) => (
                      <button key={p.id} className={`btn ${activeProject?.id === p.id ? "primary" : ""}`} onClick={() => openProject(p.id)}>
                        {p.name}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {activeProject && (
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>{L("Thư viện Phiên bản & Stems", "Audio Versions & Stems")} ({(activeProject.versions || []).length})</h3>
                  <table>
                    <thead><tr><th>Track</th><th>Format</th><th>Duration</th><th>Type</th><th>Actions</th></tr></thead>
                    <tbody>
                      {(activeProject.versions || []).map((v: any) => {
                        const isCur = activeVersion?.id === v.id;
                        const dlHref = api ? api.audioUrl(activeProject.id, v.id) : "#";
                        return (
                          <tr
                            key={v.id}
                            onClick={() => setActiveVersion(v)}
                            style={{ cursor: "pointer", ...(isCur ? { background: "var(--accent-dim)" } : {}) }}
                          >
                            <td>
                              <strong>{v.asset_name}</strong> <span className="muted">({v.label})</span>{" "}
                              {isCur && <span className="badge ok">{playing ? L("Đang phát", "Playing") : L("Đang chọn", "Selected")}</span>}
                            </td>
                            <td>{v.sample_rate}Hz / {v.channels}ch</td>
                            <td>{Number(v.duration_s || 0).toFixed(1)}s</td>
                            <td>{v.read_only ? <span className="badge ok">Original</span> : <span className="badge">Derived</span>}</td>
                            <td className="row" onClick={(e) => e.stopPropagation()}>
                              <button className={`btn ${isCur ? "primary" : ""}`} onClick={() => setActiveVersion(v)}>
                                {isCur ? L("✓ Đang chọn", "✓ Selected") : L("Chọn làm việc", "Select")}
                              </button>
                              <button className="btn primary" onClick={() => playVersionNow(v)}>{L("▶ Nghe thử", "▶ Play")}</button>
                              <a className="btn" href={dlHref} download={`${v.label || v.id}.${v.codec === "MP3" ? "mp3" : "wav"}`} style={{ textDecoration: "none" }}>
                                {L("⬇ Tải về", "⬇ Save")}
                              </a>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {caps && (
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", fontSize: 12 }}>
                    <span className="muted">OS: {String(caps.os)} | Python {String(caps.python)}</span>
                    <span className="muted">CPU: {String(caps.cpu_cores_physical)}C/{String(caps.cpu_cores_logical)}T | RAM: {String(caps.ram_available_gb)}/{String(caps.ram_total_gb)} GB | FFmpeg: {caps.ffmpeg_available ? "OK" : "Missing"}</span>
                  </div>
                </div>
              )}
            </>
          )}

          {/* 2. ANALYSIS & THEORY DOCTOR */}
          {nav === "analysis" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>{L("Phân tích Âm nhạc & Bác sĩ Nhạc lý", "Music Intelligence & Theory Doctor")}</h3>
                  <div className="row">
                    <select value={theoryGenre} onChange={(e) => setTheoryGenre(e.target.value)}>
                      <option value="pop">Pop / Ballad</option>
                      <option value="jazz">Jazz / R&amp;B</option>
                      <option value="rock">Rock / Indie</option>
                      <option value="edm">EDM</option>
                    </select>
                    <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob}
                      onClick={() => submitJob(`/projects/${activeProject.id}/analyze`, { audio_version_id: activeVersion.id })}>
                      {L("1. Phân tích Âm nhạc", "1. Analyze Audio")}
                    </button>
                    <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob}
                      onClick={() => submitJob(`/projects/${activeProject.id}/theory-audit`, { audio_version_id: activeVersion.id, genre: theoryGenre })}>
                      {L("2. Kiểm định Nhạc lý", "2. Theory Audit")}
                    </button>
                    <button className="btn primary" style={{ background: "#8b5cf6", borderColor: "#8b5cf6" }}
                      disabled={!activeProject || !activeVersion || aiScanning}
                      onClick={async () => {
                        if (!api || !activeProject || !activeVersion) return;
                        setAiScanning(true);
                        try {
                          const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/detect-ai`, {});
                          setAiDetect(res);
                          setError(null);
                        } catch (e: any) { setError(e.message); }
                        finally { setAiScanning(false); }
                      }}>
                      {aiScanning ? L("Đang quét AI...", "Scanning AI...") : L("3. Quét AI vs Human (%)", "3. AI vs Human Scan")}
                    </button>
                    <button className="btn" disabled={!latestAnalysis} onClick={handleExportMidi}>Export MIDI</button>
                  </div>
                </div>
                {midiExportMsg && <div style={{ color: "var(--ok)", marginBottom: 8 }}>{midiExportMsg}</div>}
                {waveform && (
                  <WaveformView
                    waveform={waveform} curTime={curTime} duration={duration || activeVersion?.duration_s || 1}
                    chords={latestAnalysis?.data?.chords || []}
                    sections={latestAnalysis?.data?.sections || []}
                    markers={(theoryAudit?.data?.findings || [])
                      .filter((f: any) => f.category === "confirmed_technical_issue" || f.category === "likely_issue")
                      .map((f: any) => ({ start: f.start, end: f.end, label: f.title, color: "rgba(231,76,60,0.35)" }))}
                    onSeek={(sec) => seekAndPlay(sec, false)}
                  />
                )}
                {latestAnalysis && (
                  <div className="grid-2" style={{ marginTop: 12 }}>
                    <div className="card"><div className="muted">BPM</div><h3>{latestAnalysis.data?.tempo?.global_bpm}</h3><div className="muted">Stability: {latestAnalysis.data?.tempo?.stability}</div></div>
                    <div className="card"><div className="muted">Key</div><h3>{latestAnalysis.data?.key?.tonic} {latestAnalysis.data?.key?.mode}</h3><div className="muted">Conf: {latestAnalysis.data?.key?.confidence}</div></div>
                    <div className="card"><div className="muted">Loudness</div><h3>{latestAnalysis.data?.loudness?.integrated_lufs} LUFS</h3><div className="muted">Peak: {latestAnalysis.data?.loudness?.sample_peak_dbfs} dBFS | Clip: {latestAnalysis.data?.loudness?.clipped_samples}</div></div>
                    <div className="card"><div className="muted">Energy Curve</div><EnergyChart rmsDb={latestAnalysis.data?.energy_curve?.rms_db || []} /></div>
                  </div>
                )}
              </div>

              {aiDetect?.data && (
                <div className="card" style={{ borderColor: aiDetect.data.ai_probability_pct >= 70 ? "var(--err)" : aiDetect.data.ai_probability_pct >= 35 ? "var(--warn)" : "var(--ok)" }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                    <div>
                      <strong>{L("Kết quả Quét Dấu hiệu AI vs Human (SONICS SpecTTTra + Fakeprint)", "AI vs Human Signal Scan")}</strong>{" "}
                      <span className={`badge ${aiDetect.data.ai_probability_pct >= 70 ? "err" : aiDetect.data.ai_probability_pct >= 35 ? "warn" : "ok"}`}>
                        {aiDetect.data.verdict_vi}
                      </span>
                    </div>
                    <span className="muted" style={{ fontSize: 12 }}>Model: {aiDetect.data.model} ({aiDetect.data.duration_s}s)</span>
                  </div>
                  <div className="grid-2" style={{ marginBottom: 10 }}>
                    <div className="card">
                      <div className="muted">AI Signal (SONICS Neural)</div>
                      <h2 style={{ margin: "4px 0", color: aiDetect.data.ai_probability_pct >= 70 ? "var(--err)" : "var(--warn)" }}>
                        {aiDetect.data.ai_probability_pct}% AI
                      </h2>
                      <div style={{ height: 10, background: "var(--bg)", borderRadius: 5, overflow: "hidden", display: "flex" }}>
                        <div style={{ width: `${aiDetect.data.ai_probability_pct}%`, background: "#ef4444" }} />
                        <div style={{ width: `${aiDetect.data.human_probability_pct}%`, background: "#10b981" }} />
                      </div>
                      <div className="row" style={{ justifyContent: "space-between", fontSize: 11.5, marginTop: 4 }}>
                        <span style={{ color: "#ef4444" }}>AI: {aiDetect.data.ai_probability_pct}%</span>
                        <span style={{ color: "#10b981" }}>Human: {aiDetect.data.human_probability_pct}%</span>
                      </div>
                    </div>
                    <div className="card">
                      <div className="muted">Spectral Fakeprint (Phổ tần 5–16kHz)</div>
                      <h2 style={{ margin: "4px 0" }}>{aiDetect.data.spectral_fakeprint?.fakeprint_score_pct ?? "—"}%</h2>
                      <div className="muted" style={{ fontSize: 11.5 }}>
                        Periodicity: {aiDetect.data.spectral_fakeprint?.periodicity_index ?? "—"} | HF Fizz (&gt;14kHz): {aiDetect.data.spectral_fakeprint?.hf_fizz_ratio_db ?? "—"} dB
                      </div>
                      {(aiDetect.data.spectral_fakeprint?.notes || []).map((n: string, i: number) => (
                        <div key={i} className="muted" style={{ fontSize: 11.5, marginTop: 2 }}>• {n}</div>
                      ))}
                    </div>
                  </div>
                  {(aiDetect.data.timeline || []).length > 0 && (
                    <div style={{ marginBottom: 8 }}>
                      <div className="muted" style={{ fontSize: 11.5, marginBottom: 4 }}>{L("Chi tiết từng đoạn thời gian:", "Segment Timeline:")}</div>
                      {aiDetect.data.timeline.map((seg: any, idx: number) => (
                        <div key={idx} className="row" style={{ justifyContent: "space-between", padding: "4px 0", borderBottom: "1px solid var(--border)", fontSize: 12 }}>
                          <span>{seg.start_s}s – {seg.end_s}s</span>
                          <span><strong>{seg.ai_pct}% AI</strong> / <span style={{ color: "var(--ok)" }}>{seg.human_pct}% Human</span></span>
                          <button className="btn" onClick={() => seekAndPlay(seg.start_s, true)}>{L("Nghe đoạn này", "Audition")}</button>
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="muted" style={{ fontSize: 11 }}>{aiDetect.data.disclaimer}</div>
                </div>
              )}

              {theoryAudit && (
                <div className="card">
                  <div className="row" style={{ marginBottom: 10 }}>
                    <strong>{L("Bác sĩ Nhạc lý", "Theory Findings")}</strong>
                    <span className="badge err">Issues: {theoryAudit.data?.summary?.technical_issue_count ?? 0}</span>
                    <span className="badge ok">Intentional Tension: {theoryAudit.data?.summary?.by_category?.intentional_musical_tension ?? 0}</span>
                    <span className="badge warn">Review: {theoryAudit.data?.summary?.by_category?.needs_human_review ?? 0}</span>
                  </div>
                  {(theoryAudit.data?.findings || [])
                    .filter((f: any) => f.category !== "intentional_musical_tension")
                    .slice(0, 15)
                    .map((f: any) => (
                      <div key={f.id} className="card" style={{ borderColor: f.severity === "high" ? "var(--err)" : "var(--warn)" }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <div>
                            <strong>{f.title}</strong> <span className="badge warn">{f.category}</span>{" "}
                            <span className="muted">{f.start}s–{f.end}s {f.bar ? `(Bar ${f.bar})` : ""}</span>
                          </div>
                          <button className="btn primary" onClick={() => seekAndPlay(f.start, true)}>{L("Nghe đoạn này", "Audition")}</button>
                        </div>
                        <div className="muted" style={{ marginTop: 4 }}>{f.explanation}</div>
                      </div>
                    ))}
                </div>
              )}
            </>
          )}

          {/* 3. STEM SEPARATION (ROFORMER & DEMUCS) */}
          {nav === "stems" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{L("Tách Stem Siêu Sạch (RoFormer & Demucs)", "Stem Separation Studio")}</h3>
                <div className="row">
                  <select value={sepEngine} onChange={(e) => setSepEngine(e.target.value as any)}>
                    <option value="roformer">Kim Vocal 2 ONNX (Vocal &amp; Beat không lời siêu sạch — Nhanh trên CPU)</option>
                    <option value="demucs">Demucs 4-Stem (Vocals, Drums, Bass, Other)</option>
                  </select>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob}
                    onClick={() => submitJob(`/projects/${activeProject.id}/separate`, { audio_version_id: activeVersion.id, engine: sepEngine })}>
                    {L("Bắt đầu Tách Stem", "Separate Stems")}
                  </button>
                </div>
              </div>
              {activeJob && activeJob.kind.startsWith("separation.") && (
                <div className="card" style={{ borderColor: "var(--accent)" }}>
                  <div className="progress-bar"><div style={{ width: `${Math.round((activeJob.progress || 0) * 100)}%` }} /></div>
                  <div className="muted">{activeJob.message} ({Math.round((activeJob.progress || 0) * 100)}%)</div>
                </div>
              )}
              {stemReport?.data?.quality && (
                <div className="row" style={{ marginBottom: 10 }}>
                  <span className="badge ok">Reconstruction SNR: {stemReport.data.quality.reconstruction_snr_db} dB</span>
                  <span className="badge">Engine: {stemReport.engine_id}</span>
                  <span className="badge">Runtime: {stemReport.duration_s}s</span>
                </div>
              )}
              {stemsList.length === 0 ? (
                <p className="muted">{L("Chưa có stem nào. Chọn Kim Mel-Band RoFormer để tách giọng hát sạch nhất hoặc Demucs để tách đủ 4 nhạc cụ.", "No stems yet. Pick RoFormer for ultra-clean vocals or Demucs for 4-stem split.")}</p>
              ) : (
                stemsList.map((st: any) => (
                  <div key={st.id} className="row" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", justifyContent: "space-between" }}>
                    <span><strong>{st.asset_name}</strong> <span className="muted">({st.label})</span></span>
                    <div className="row">
                      <button className="btn primary" onClick={() => playVersionNow(st)}>▶ Solo</button>
                      <button className="btn" disabled={!!activeJob}
                        onClick={() => submitJob(`/projects/${activeProject.id}/versions/${st.id}/transcribe-midi`, {})}>
                        Polyphonic MIDI
                      </button>
                      {String(st.label).includes("vocal") && (
                        <button className="btn" onClick={() => { setActiveVersion(st); setNav("vocal"); }}>
                          {L("Bác sĩ Vocal", "Vocal Doctor")}
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* 4. RECORDING, KARAOKE, VOCAL STUDIO & DIAGNOSTICS */}
          {nav === "vocal" && (
            <>
              <VocalRecordingStudio
                api={api}
                project={activeProject}
                versions={activeProject?.versions || []}
                activeVersion={activeVersion}
                onPlayVersion={playVersionNow}
                onRefreshProject={async () => { if (activeProject) await openProject(activeProject.id); }}
                onError={(msg) => setError(msg)}
                L={L}
              />

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>{L("Bác sĩ Vocal (Khuyên chạy trên stem Vocals)", "Vocal Doctor")}</h3>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob}
                    onClick={() => submitJob(`/projects/${activeProject.id}/vocal-audit`, { audio_version_id: activeVersion.id })}>
                    {L("Chẩn đoán Vocal", "Run Vocal Doctor")}
                  </button>
                </div>
                {vocalAudit && (
                  <>
                    <div className="grid-2">
                      <div className="card"><div className="muted">Range</div><h3>{vocalAudit.data?.vocal_range ? `${vocalAudit.data.vocal_range.min_note} – ${vocalAudit.data.vocal_range.max_note}` : "—"}</h3></div>
                      <div className="card"><div className="muted">Vibrato</div><h3>{vocalAudit.data?.vibrato?.mean_rate_hz ?? "—"} Hz (±{vocalAudit.data?.vibrato?.mean_extent_cents ?? "—"}c)</h3></div>
                      <div className="card"><div className="muted">Pitch Issues (&ge;25c)</div><h3>{(vocalAudit.data?.pitch_issues || []).length}</h3></div>
                      <div className="card"><div className="muted">Sibilance</div><h3>{vocalAudit.data?.sibilance_ratio ?? "—"}</h3></div>
                    </div>
                    {(vocalAudit.data?.pitch_issues || []).slice(0, 10).map((pi: any, i: number) => (
                      <div key={i} className="row" style={{ justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
                        <span><strong>{pi.note_name}</strong> ({pi.cents_offset > 0 ? "+" : ""}{pi.cents_offset}c {pi.direction}) — {pi.start}s–{pi.end}s</span>
                        <button className="btn primary" onClick={() => seekAndPlay(pi.start, true)}>{L("Nghe", "Audition")}</button>
                      </div>
                    ))}
                  </>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                  <h4 style={{ margin: 0 }}>{L("Kiểm tra Thanh điệu Tiếng Việt (6 dấu)", "Vietnamese 6-Tone Lyrics Check")}</h4>
                  <button className="btn" disabled={!activeProject} onClick={async () => {
                    if (!api || !activeProject) return;
                    setViReport(await api.post<any>(`/projects/${activeProject.id}/vietnamese-audit`, { reference_lyrics: viLyrics, audio_version_id: activeVersion?.id }));
                  }}>{L("Phân tích lời Việt", "Analyze Lyrics")}</button>
                </div>
                <textarea value={viLyrics} onChange={(e) => setViLyrics(e.target.value)} rows={3}
                  style={{ width: "100%", background: "var(--bg)", color: "var(--text)", border: "1px solid var(--border)", borderRadius: 6, padding: 8 }} />
                {viReport && (
                  <div className="row" style={{ marginTop: 8 }}>
                    <span className="badge">Syllables: {viReport.syllable_count}</span>
                    {Object.entries(viReport.tone_distribution || {}).map(([k, v]) => <span key={k} className="badge">{k}: {String(v)}</span>)}
                  </div>
                )}
              </div>
            </>
          )}

          {/* 6. SUNO & COMPARISON LAB */}
          {nav === "suno" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>{L("So sánh Phiên bản (A/B cân bằng âm lượng)", "Comparison Lab (Loudness-Matched A/B)")}</h3>
                  <button className="btn primary" disabled={!activeProject} onClick={async () => {
                    if (!api || !activeProject) return;
                    setComparison(await api.post<any>(`/projects/${activeProject.id}/compare`, {}));
                  }}>{L("So sánh tất cả", "Compare All")}</button>
                </div>
                {comparison && (
                  <table>
                    <thead><tr><th>Version</th><th>BPM / Key</th><th>LUFS (A/B Gain)</th><th>Theory Issues</th><th>Rank</th></tr></thead>
                    <tbody>
                      {(comparison.versions || []).map((v: any) => (
                        <tr key={v.version_id}>
                          <td><strong>{v.asset_name}</strong> ({v.label})</td>
                          <td>{v.objective_technical_metrics.bpm ?? "—"} / {v.objective_technical_metrics.key ?? "—"}</td>
                          <td>{v.objective_technical_metrics.integrated_lufs ?? "—"} ({v.loudness_match_gain_db ?? 0} dB)</td>
                          <td>{v.music_theory_findings.technical_issue_count ?? "—"}</td>
                          <td><strong>{v.weighted_decision_score ?? "—"}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>Suno Prompt Builder &amp; Regeneration Plan</h3>
                  <div className="row">
                    <select value={sunoGenre} onChange={(e) => setSunoGenre(e.target.value)}>
                      <option value="vpop_ballad">V-Pop Ballad</option>
                      <option value="indie_pop">Indie Pop</option>
                      <option value="rnb_soul">R&amp;B / Soul</option>
                      <option value="pop_rock">Pop Rock</option>
                    </select>
                    <select value={sunoVocal} onChange={(e) => setSunoVocal(e.target.value)}>
                      <option value="female_warm">Female Warm</option>
                      <option value="male_emotional">Male Emotional</option>
                      <option value="duet">Duet</option>
                    </select>
                    <button className="btn primary" onClick={async () => {
                      if (!api) return;
                      setSunoBuilt(await api.post<any>("/suno/build-prompt", { genre: sunoGenre, vocal_style: sunoVocal }));
                      if (activeProject && activeVersion) {
                        setSunoPlan(await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/suno-plan`));
                      }
                    }}>Build Prompt &amp; Plan</button>
                  </div>
                </div>
                {sunoBuilt && <div className="card"><code>{sunoBuilt.style_prompt}</code><div className="muted" style={{ marginTop: 4 }}>Negative: {sunoBuilt.negative_prompt}</div></div>}
                {sunoPlan && <div className="muted">Recommendation: <strong>{sunoPlan.overall_recommendation}</strong> ({sunoPlan.issue_count} items) — {sunoPlan.improved_style_prompt}</div>}
              </div>
            </>
          )}

          {/* 5. SUNO DE-ARTIFACT, SURGICAL REPAIR, MASTERING & REAPER */}
          {nav === "mix_master" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                  <div>
                    <h3 style={{ margin: 0 }}>{L("Khử Tạp Âm Suno, Làm Ấm Analog & Master (Giữ 100% Giai Điệu Gốc)", "Suno De-Artifact, Analog Warmth & Mastering")}</h3>
                    <div className="muted" style={{ fontSize: 12, marginTop: 3 }}>
                      {L("Loại bỏ tiếng rít nhựa kim loại (6–10.5kHz) & xì số (>16kHz), làm ấm analog tự nhiên, sửa lỗi stem và Master chuẩn phát hành mà không làm lệch bản gốc.",
                         "Removes metallic AI harshness (6-10.5kHz) & digital fizz (>16kHz), adds subtle analog tape warmth, repairs stems, and masters cleanly.")}
                    </div>
                  </div>
                </div>
                <div className="row" style={{ flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
                  <select value={masterPreset} onChange={(e) => setMasterPreset(e.target.value)}>
                    <option value="suno_de_artifact_warm_-14">{L("★ Khử tạp âm Suno + Làm ấm Analog (-14 LUFS)", "★ Suno De-Artifact + Analog Warmth (-14 LUFS)")}</option>
                    <option value="suno_de_artifact_ballad_-16">{L("★ Khử tạp âm Suno + Ballad Giàu Độ Động (-16 LUFS)", "★ Suno De-Artifact Ballad Dynamic (-16 LUFS)")}</option>
                    <option value="streaming_balanced_-14">Streaming Balanced (-14 LUFS)</option>
                    <option value="ballad_dynamic_-16">Ballad Dynamic (-16 LUFS)</option>
                    <option value="vocal_clean_mix">Vocal Clean Mix</option>
                  </select>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || mastering} onClick={handleRenderMaster}>
                    {mastering ? L("⏳ Đang khử AI & Master...", "⏳ Processing...") : L("Khử AI & Master bản đang chọn", "De-Artifact & Master Track")}
                  </button>
                  <button className="btn primary" disabled={!activeProject || stemsList.length === 0 || mastering} onClick={handleAutoRepairRemix}>
                    {mastering ? L("⏳ Đang xử lý...", "⏳ Processing...") : L("Sửa lỗi + Re-Mix 4 Stems gốc + Master", "Repair & Re-Mix 4 Stems + Master")}
                  </button>
                </div>
                {mastering && (
                  <div className="card" style={{ borderColor: "var(--warn)", marginBottom: 8 }}>
                    <div className="row" style={{ gap: 8 }}>
                      <span className="badge warn">{L("Đang chạy", "Running")}</span>
                      <span>{repairMsg}</span>
                    </div>
                  </div>
                )}
                {!mastering && repairMsg && (
                  <div className="card" style={{ borderColor: "var(--ok)", marginBottom: 8 }}>
                    <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                      <span style={{ color: "var(--ok)", fontWeight: 600 }}>{repairMsg}</span>
                      {lastMasteredVersion && (
                        <button className="btn primary" onClick={() => playVersionNow(lastMasteredVersion)}>
                          ▶ {L("Nghe thử ngay", "Play Now")}
                        </button>
                      )}
                    </div>
                  </div>
                )}
                {dspReport && (
                  <div className="grid-2">
                    <div className="card">
                      <strong>Before</strong>
                      <div>LUFS: {dspReport.before?.integrated_lufs} | True Peak: {dspReport.before?.true_peak_dbtp} dBTP | Clip: {dspReport.before?.clipped_samples}</div>
                    </div>
                    <div className="card" style={{ borderColor: "var(--ok)" }}>
                      <strong>After (Derived MP3)</strong>
                      <div>LUFS: {dspReport.after?.integrated_lufs} | True Peak: {dspReport.after?.true_peak_dbtp} dBTP | Clip: {dspReport.after?.clipped_samples}</div>
                    </div>
                  </div>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <h4 style={{ margin: 0 }}>{L("Mở Dự án trong Phòng Thu REAPER (.rpp)", "Open Project Directly in REAPER DAW (.rpp)")}</h4>
                    <div className="muted" style={{ fontSize: 12, marginTop: 3 }}>
                      {L("Mở toàn bộ Stem gốc + Giọng bạn tự thu + Marker lỗi nhạc lý trong REAPER để đắp thêm lớp nhạc cụ thật (Layer) hoặc chỉnh tay sâu hơn.",
                         "Opens all stems, your vocal recordings, and Theory Doctor markers directly in REAPER for layering or detailed editing.")}
                    </div>
                  </div>
                  <div className="row">
                    <button className="btn primary" disabled={!activeProject} onClick={handleOpenReaper}>
                      {L("Mở thẳng trong REAPER", "Open Directly in REAPER")}
                    </button>
                    <button className="btn" disabled={!activeProject} onClick={handleExportReaper}>
                      {L("Chỉ xuất file .rpp", "Export .rpp")}
                    </button>
                  </div>
                </div>
                {reaperResult && (
                  <div className="card" style={{ marginTop: 10, borderColor: "var(--ok)" }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <span>
                        <strong>{reaperResult.filename}</strong> — {reaperResult.tracks} audio tracks, {reaperResult.markers} markers
                        {reaperResult.launched && <span className="badge ok" style={{ marginLeft: 8 }}>{L("Đã mở REAPER!", "Launched REAPER!")}</span>}
                      </span>
                      <a className="btn" href={`${api?.cfg.apiUrl}${reaperResult.download_url}?token=${encodeURIComponent(api?.cfg.apiToken || "")}`} download style={{ textDecoration: "none" }}>
                        ⬇ Tải file .rpp
                      </a>
                    </div>
                    {reaperResult.rpp_path && (
                      <div className="muted" style={{ fontSize: 11.5, marginTop: 6, wordBreak: "break-all" }}>
                        {L("Đường dẫn dự án:", "Project file:")} <code>{reaperResult.rpp_path}</code>
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="card">
                <h4 style={{ marginTop: 0 }}>{L("Cắt / Fade / Normalize không phá hủy", "Non-Destructive Trim & Fade")}</h4>
                <div className="row">
                  <label>Start (s): <input type="number" step="0.5" value={trimStart} onChange={(e) => setTrimStart(Number(e.target.value))} style={{ width: 80 }} /></label>
                  <label>End (s): <input type="number" step="0.5" value={trimEnd} onChange={(e) => setTrimEnd(Number(e.target.value))} style={{ width: 80 }} /></label>
                  <button className="btn" disabled={!activeProject || !activeVersion} onClick={handleApplyTrimEdit}>Apply Trim + Fade</button>
                </div>
              </div>
            </>
          )}

          {/* 8. SETTINGS, AI MODELS & ENGINE HEALTH */}
          {nav === "settings" && settings && (
            <>
              <div className="card">
                <h3 style={{ marginTop: 0 }}>{L("Cài đặt chung & Quyền Cloud", "General Settings & Privacy")}</h3>
                <div className="grid-2">
                  <label>Language<br />
                    <select value={String(settings.language)} onChange={(e) => handleSaveSetting({ language: e.target.value })}>
                      <option value="vi">Tiếng Việt</option>
                      <option value="en">English</option>
                    </select>
                  </label>
                  <label>Theme<br />
                    <select value={String(settings.theme)} onChange={(e) => handleSaveSetting({ theme: e.target.value })}>
                      <option value="dark">Dark (Workstation)</option>
                      <option value="light">Light</option>
                    </select>
                  </label>
                  <label><input type="checkbox" checked={!!settings.allow_cloud_upload_lyrics}
                    onChange={(e) => handleSaveSetting({ allow_cloud_upload_lyrics: e.target.checked })} /> Allow Cloud AI / Lyrics</label>
                  <label><input type="checkbox" checked={!!settings.allow_cloud_upload_audio}
                    onChange={(e) => handleSaveSetting({ allow_cloud_upload_audio: e.target.checked })} /> Allow Cloud Audio Upload</label>
                </div>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>{L("Nhà cung cấp Model AI", "AI Model Providers")}</h3>
                {providerMsg && <div style={{ color: "var(--ok)", marginBottom: 8 }}>{providerMsg}</div>}
                <div className="grid-2" style={{ marginBottom: 10 }}>
                  <label>Provider<br />
                    <select value={selectedProvider} onChange={(e) => handleSelectProvider(e.target.value)} style={{ width: "100%" }}>
                      {aiProviders.map((p) => <option key={p.id} value={p.id}>{p.name} {maskedKeys[p.id] ? "✓" : ""}</option>)}
                    </select>
                  </label>
                  <label>Model ID<br /><input value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)} style={{ width: "100%" }} /></label>
                  <label>Endpoint<br /><input value={selectedEndpoint} onChange={(e) => setSelectedEndpoint(e.target.value)} style={{ width: "100%" }} /></label>
                  <label>API Key {maskedKeys[selectedProvider] ? <span className="badge ok">{maskedKeys[selectedProvider]}</span> : ""}<br />
                    <input type="password" value={apiKeyInput} onChange={(e) => setApiKeyInput(e.target.value)} style={{ width: "100%" }} placeholder="Lưu cục bộ trong secrets.json" />
                  </label>
                </div>
                <div className="row">
                  <button className="btn primary" onClick={handleSaveProviderConfig}>{L("Lưu cấu hình AI", "Save AI Config")}</button>
                  <button className="btn" onClick={async () => {
                    if (!api) return;
                    const r = await api.post<any>("/ai/providers/test", { provider: selectedProvider, model: selectedModel, endpoint: selectedEndpoint || undefined });
                    setProviderMsg(`${r.ok ? "OK" : "FAILED"}: ${r.detail}`);
                  }}>{L("Kiểm tra kết nối", "Test")}</button>
                </div>
              </div>

              <div className="card">
                <h4 style={{ marginTop: 0 }}>{L("+ Thêm nhà cung cấp AI tùy chỉnh", "+ Add Custom Provider")}</h4>
                <div className="grid-2" style={{ marginBottom: 8 }}>
                  <input value={customProv.id} onChange={(e) => setCustomProv({ ...customProv, id: e.target.value })} placeholder="ID (vd: river, together)" />
                  <input value={customProv.name} onChange={(e) => setCustomProv({ ...customProv, name: e.target.value })} placeholder="Tên hiển thị" />
                  <input value={customProv.endpoint} onChange={(e) => setCustomProv({ ...customProv, endpoint: e.target.value })} placeholder="https://.../v1" />
                  <input value={customProv.default_model} onChange={(e) => setCustomProv({ ...customProv, default_model: e.target.value })} placeholder="Default Model ID" />
                  <input type="password" value={customProv.api_key} onChange={(e) => setCustomProv({ ...customProv, api_key: e.target.value })} placeholder="API Key" />
                  <button className="btn primary" onClick={async () => {
                    if (!api || !customProv.id.trim()) return;
                    const r = await api.post<any>("/ai/providers/custom", customProv);
                    setAiProviders(r.providers || []);
                    setMaskedKeys(r.configured_keys_masked || {});
                    handleSelectProvider(r.provider.id);
                    setCustomProv({ id: "", name: "", endpoint: "https://", default_model: "", kind: "openai_compatible", api_key: "" });
                  }}>{L("Thêm", "Add")}</button>
                </div>
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                  <h4 style={{ margin: 0 }}>{L("Trạng thái Audio/ML Engines", "Engine Registry & Health")}</h4>
                  <button className="btn" onClick={async () => api && setEngines(await api.post<any[]>("/engines/diagnose"))}>{L("Kiểm tra tất cả", "Diagnose All")}</button>
                </div>
                <table>
                  <thead><tr><th>Engine</th><th>Env</th><th>License</th><th>Health</th></tr></thead>
                  <tbody>
                    {engines.map((e) => (
                      <tr key={e.engine_id}>
                        <td><strong>{e.name}</strong></td>
                        <td><code>{e.runtime_env}</code></td>
                        <td className="muted">{e.code_license}</td>
                        <td><span className={`badge ${e.health_status === "healthy" ? "ok" : e.health_status === "unavailable" ? "err" : "warn"}`}>{e.health_status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {/* 8. BUILT-IN QUICK WORKFLOW GUIDE */}
          {nav === "guide" && (
            <>
              <div className="card" style={{ borderColor: "var(--accent)" }}>
                <h3 style={{ marginTop: 0 }}>{L("Hướng dẫn Quy trình Mẫu — AMS V2 Pro", "Quick Workflow Guide — AMS V2 Pro")}</h3>
                <p className="muted" style={{ marginBottom: 12 }}>
                  {L("File nhạc gốc nhập vào luôn được khóa chỉ đọc (Read-only), không bao giờ bị ghi đè. Mở mục này bất cứ lúc nào bạn cần xem lại quy trình chuẩn:",
                     "Original imported audio is always read-only. Open this guide anytime you need a quick refresher:")}
                </p>

                <div className="card" style={{ marginBottom: 10 }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <strong>{L("Kịch bản 1 — Thu Giọng Hát Thật đè lên Beat Suno + Karaoke (Khuyên dùng)", "Workflow 1 — Record Your Real Vocal Over Suno Beat + Karaoke")}</strong>
                    <button className="btn primary" onClick={() => setNav("stems")}>{L("Bắt đầu từ Tab 3 →", "Go to Tab 3 →")}</button>
                  </div>
                  <ol style={{ margin: "4px 0", paddingLeft: 20, lineHeight: 1.7, fontSize: 13 }}>
                    <li><strong>Tab 1:</strong> Tạo dự án &amp; nhập file nhạc Suno gốc.</li>
                    <li><strong>Tab 3 (Tách Stem):</strong> Chọn <code>Kim Mel-Band RoFormer</code> → bấm Tách Stem để lấy beat không lời siêu sạch (<code>no_vocals</code>) giữ nguyên 100% bản phối gốc.</li>
                    <li><strong>Tab 4 (Thu âm &amp; Studio Vocal):</strong> Chọn nguồn bóc lời (ưu tiên <code>stem:vocals</code>), dán lời tiếng Việt chuẩn từ Suno vào ô bên dưới → bấm <strong>Tạo lời Karaoke (Whisper)</strong>.</li>
                    <li>Đeo tai nghe → chọn <strong>Nhạc Beat nền</strong> là <code>no_vocals</code> → bấm <strong>● Bắt đầu Thu âm</strong> hát theo chữ chạy Karaoke → bấm <strong>■ Dừng &amp; Lưu</strong>.</li>
                    <li>Kéo xuống mục <strong>Làm đẹp Giọng hát &amp; Ghép Beat</strong>: chọn chỉnh cao độ tự nhiên (<code>40–55%</code>), màu giọng (<code>Sáng phòng thu</code>), Reverb (<code>Ballad Hall</code>), bù trễ micro (<code>-60ms</code>) → bấm <strong>Làm đẹp Vocal + Ghép Beat + Master 1 Chạm</strong>.</li>
                    <li><strong>Tab 2:</strong> Bấm <strong>3. Quét AI vs Human (%)</strong> để kiểm tra tỷ lệ Human tăng lên bao nhiêu, rồi sang <strong>Tab 1</strong> nghe &amp; tải về!</li>
                  </ol>
                </div>

                <div className="card" style={{ marginBottom: 10 }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <strong>{L("Kịch bản 2 — Khử Tạp Âm Nhựa Suno & Làm Ấm Analog (1 phút, giữ nguyên bài gốc)", "Workflow 2 — Suno De-Artifact & Analog Warmth Master (1 min)")}</strong>
                    <button className="btn primary" onClick={() => setNav("mix_master")}>{L("Mở Tab 5 →", "Go to Tab 5 →")}</button>
                  </div>
                  <ol style={{ margin: "4px 0", paddingLeft: 20, lineHeight: 1.7, fontSize: 13 }}>
                    <li><strong>Tab 1:</strong> Chọn bản gốc Suno cần làm sạch.</li>
                    <li><strong>Tab 5 (Khử AI, Sửa &amp; Master):</strong> Chọn preset <code>★ Khử tạp âm Suno + Làm ấm Analog (-14 LUFS)</code> (hoặc <code>Ballad -16 LUFS</code>).</li>
                    <li>Bấm <strong>Khử AI &amp; Master bản đang chọn</strong> → cắt tiếng rít kim loại dải 6–10.5kHz &amp; xì số &gt;16kHz, thêm độ ấm băng từ, chuẩn hóa -14 LUFS / 0 clip.</li>
                    <li><strong>Tab 1:</strong> Bấm <strong>▶ Nghe thử</strong> so sánh A/B với bản gốc &amp; tải về.</li>
                  </ol>
                </div>

                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <strong>{L("Kịch bản 3 — Sửa lỗi Vocal/Bass tự động bằng AI Producer Autopilot", "Workflow 3 — Automatic Vocal/Bass Repair via AI Producer Autopilot")}</strong>
                    <button className="btn" onClick={() => setNav("analysis")}>{L("Mở Tab 2 →", "Go to Tab 2 →")}</button>
                  </div>
                  <ol style={{ margin: "4px 0", paddingLeft: 20, lineHeight: 1.7, fontSize: 13 }}>
                    <li><strong>Tab 2:</strong> Bấm <strong>1. Phân tích Âm nhạc</strong> &amp; <strong>2. Kiểm định Nhạc lý</strong>.</li>
                    <li><strong>Tab 3:</strong> Tách <code>Demucs 4-Stem</code> (Vocals, Drums, Bass, Other).</li>
                    <li>Ở khung <strong>AI Producer Agent bên phải</strong> (chế độ <code>AUTOPILOT</code>): nhắn <em>&quot;Tự sửa lỗi vocal, bass và master bài này giúp mình&quot;</em> → AI tự chạy công cụ sửa trên stem &amp; xuất bản mới.</li>
                    <li><em>(Nâng cao):</em> Muốn đắp thêm nhạc cụ thật (Piano/Strings) hoặc chỉnh tay sâu hơn → vào <strong>Tab 5</strong> bấm <strong>Mở thẳng trong REAPER</strong>.</li>
                  </ol>
                </div>
              </div>

              <div className="card">
                <h4 style={{ marginTop: 0 }}>{L("Tóm tắt chức năng 7 Tab & Mẹo nhanh", "7-Tab Cheat Sheet & Quick Tips")}</h4>
                <table>
                  <thead><tr><th>Tab</th><th>{L("Chức năng chính", "Main Purpose")}</th><th>{L("Đi tới", "Go")}</th></tr></thead>
                  <tbody>
                    <tr><td><strong>1. Dự án &amp; Media</strong></td><td>Tạo dự án, nhập nhạc, nghe thử 1 chạm &amp; tải về tất cả các phiên bản</td><td><button className="btn" onClick={() => setNav("projects")}>Mở</button></td></tr>
                    <tr><td><strong>2. Phân tích &amp; Nhạc lý</strong></td><td>Đo BPM, Key, Hợp âm, Bác sĩ Nhạc lý &amp; Quét tỷ lệ AI vs Human (%)</td><td><button className="btn" onClick={() => setNav("analysis")}>Mở</button></td></tr>
                    <tr><td><strong>3. Tách Stem (AI)</strong></td><td>Tách Vocal/Beat siêu sạch (RoFormer) hoặc 4 đường nhạc cụ (Demucs)</td><td><button className="btn" onClick={() => setNav("stems")}>Mở</button></td></tr>
                    <tr><td><strong>4. Thu âm &amp; Studio Vocal</strong></td><td>Lời chạy Karaoke, thu giọng thật, làm đẹp giọng &amp; ghép Beat 1 chạm</td><td><button className="btn" onClick={() => setNav("vocal")}>Mở</button></td></tr>
                    <tr><td><strong>5. Khử AI, Sửa &amp; Master</strong></td><td>Khử tiếng nhựa AI, làm ấm Analog, Master -14/-16 LUFS &amp; mở REAPER</td><td><button className="btn" onClick={() => setNav("mix_master")}>Mở</button></td></tr>
                    <tr><td><strong>6. Suno &amp; So sánh A/B</strong></td><td>So sánh điểm số/âm lượng giữa các bản &amp; tạo Prompt Suno chuẩn</td><td><button className="btn" onClick={() => setNav("suno")}>Mở</button></td></tr>
                    <tr><td><strong>7. Cài đặt &amp; AI Models</strong></td><td>Kiểm tra sức khỏe Engine offline &amp; cấu hình API Key / Model AI</td><td><button className="btn" onClick={() => setNav("settings")}>Mở</button></td></tr>
                  </tbody>
                </table>
                <div className="muted" style={{ fontSize: 12, marginTop: 10, lineHeight: 1.6 }}>
                  <strong>Mẹo phòng thu nhanh:</strong> (1) Luôn đeo tai nghe khi thu âm để tiếng Beat không lọt vào micro. (2) Nếu thu xong nghe giọng bị trễ nhẹ so với nhạc, chỉnh <strong>Bù trễ micro</strong> sang <code>-60ms</code> đến <code>-100ms</code> rồi bấm Ghép Beat lại. (3) Dán lời gốc trước khi tạo Karaoke để không bị sai chính tả tiếng Việt.
                </div>
              </div>
            </>
          )}
        </main>

        {/* RIGHT SIDEBAR: AI PRODUCER CHAT */}
        <aside className="rightbar">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
            <h4 style={{ margin: 0 }}>AI Producer Agent</h4>
            <div className="row" style={{ gap: 4 }}>
              <button className="btn" style={{ padding: "2px 6px", fontSize: 11 }} disabled={!chatMessages.length}
                onClick={async () => { if (api && activeProject) { await api.del(`/projects/${activeProject.id}/chat`); setChatMessages([]); } }}>Clear</button>
              <button className="btn" style={{ padding: "2px 6px", fontSize: 11 }} onClick={() => setNav("settings")}>+ Model</button>
            </div>
          </div>
          <div className="row" style={{ gap: 4, marginBottom: 4 }}>
            <select value={selectedProvider} onChange={(e) => handleSelectProvider(e.target.value)} style={{ flex: 1, minWidth: 0, fontSize: 11.5, padding: "4px 6px" }}>
              {aiProviders.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <select value={agentMode} onChange={(e) => setAgentMode(e.target.value as any)} style={{ width: 90, fontSize: 11.5, padding: "4px 6px" }}>
              <option value="advisor">ADVISOR</option>
              <option value="copilot">COPILOT</option>
              <option value="autopilot">AUTOPILOT</option>
            </select>
          </div>
          <input value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)} style={{ width: "100%", fontSize: 11.5, padding: "4px 6px" }} placeholder="Model ID" />

          <div className="chat-feed">
            {!activeProject ? (
              <div className="muted" style={{ fontSize: 12, padding: 6 }}>{L("Mở dự án để chat với AI Producer.", "Open a project to chat.")}</div>
            ) : chatMessages.length === 0 ? (
              <div className="muted" style={{ fontSize: 12, padding: 6 }}>{L(`Sẵn sàng phân tích & điều khiển công cụ cho "${activeProject.name}".`, `Ready for "${activeProject.name}".`)}</div>
            ) : (
              chatMessages.map((m) => (
                <div key={m.id} className={`chat-bubble ${m.role}`}>
                  {m.role === "assistant" && m.model && <div style={{ fontSize: 10, opacity: 0.65, marginBottom: 3 }}>{m.provider} • {m.model}</div>}
                  {m.content}
                </div>
              ))
            )}
            {chatSending && <div className="chat-bubble assistant muted">Đang xử lý...</div>}
            <div ref={chatEndRef} />
          </div>

          {activeProject && (
            <div className="chat-chips">
              {["Tóm tắt bài hát", "Giải thích lỗi nhạc lý", "Kiểm tra vocal", "Tự sửa & Master (Autopilot)"].map((chip) => (
                <button key={chip} className="chat-chip" disabled={chatSending}
                  onClick={() => handleSendChat(chip === "Tự sửa & Master (Autopilot)" ? "Dùng công cụ repair_and_remix để tự sửa lỗi vocal, bass và master bài hát giúp mình" : chip)}>
                  {chip}
                </button>
              ))}
            </div>
          )}

          <div className="row" style={{ gap: 4 }}>
            <input value={chatInput} onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSendChat(); } }}
              placeholder={L("Hỏi hoặc ra lệnh cho AI Producer...", "Ask or instruct AI Producer...")}
              disabled={!activeProject || chatSending} style={{ flex: 1, minWidth: 0 }} />
            <button className="btn primary" disabled={!activeProject || !chatInput.trim() || chatSending} onClick={() => handleSendChat()}>
              {L("Gửi", "Send")}
            </button>
          </div>
        </aside>
      </div>

      {/* BOTTOM TRANSPORT */}
      <footer className="transport">
        <audio
          ref={audioRef} src={audioSrc} loop={loop}
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
          onTimeUpdate={(e) => setCurTime(e.currentTarget.currentTime)}
          onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
        />
        <button className="btn primary" disabled={!audioSrc} onClick={() => (playing ? audioRef.current?.pause() : audioRef.current?.play())}>
          {playing ? "Pause" : "Play"}
        </button>
        <button className="btn" disabled={!audioSrc} onClick={() => { if (audioRef.current) { audioRef.current.pause(); audioRef.current.currentTime = 0; } }}>Stop</button>
        <button className={`btn ${loop ? "primary" : ""}`} disabled={!audioSrc} onClick={() => setLoop(!loop)}>Loop</button>
        {activeVersion && (
          <span className="badge ok" style={{ maxWidth: 220, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {activeVersion.label || activeVersion.asset_name}
          </span>
        )}
        <span className="muted" style={{ minWidth: 90 }}>{curTime.toFixed(1)}s / {duration.toFixed(1)}s</span>
        <input type="range" min={0} max={duration || 1} step={0.1} value={curTime} disabled={!audioSrc}
          onChange={(e) => { if (audioRef.current) audioRef.current.currentTime = Number(e.target.value); }} style={{ flex: 1 }} />
        <span className="muted">Vol</span>
        <input type="range" min={0} max={1} step={0.05} value={volume}
          onChange={(e) => { const v = Number(e.target.value); setVolume(v); if (audioRef.current) audioRef.current.volume = v; }} style={{ width: 80 }} />
      </footer>
    </div>
  );
}
