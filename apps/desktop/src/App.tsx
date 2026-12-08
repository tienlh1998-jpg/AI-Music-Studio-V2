import React, { useEffect, useRef, useState } from "react";
import { ApiClient, resolveConfig } from "./api";
import { EnergyChart, WaveformData, WaveformView } from "./components/WaveformView";
import { VocalRecordingStudio } from "./components/VocalRecordingStudio";

type NavKey =
  | "projects"
  | "analysis"
  | "stems"
  | "vocal"
  | "arrange"
  | "suno"
  | "mix_master"
  | "settings";

const WORKFLOW_TABS: { key: NavKey; vi: string; en: string }[] = [
  { key: "projects", vi: "1. Dự án & Media", en: "1. Projects & Media" },
  { key: "analysis", vi: "2. Phân tích & Nhạc lý", en: "2. Analysis & Theory" },
  { key: "stems", vi: "3. Tách Stem (AI)", en: "3. Stem Separation" },
  { key: "vocal", vi: "4. Thu âm & Studio Vocal", en: "4. Record & Vocal Studio" },
  { key: "arrange", vi: "5. Phối khí & REAPER", en: "5. Arrange & REAPER" },
  { key: "suno", vi: "6. Suno & So sánh A/B", en: "6. Suno & A/B Lab" },
  { key: "mix_master", vi: "7. Sửa, Mix & Master", en: "7. Repair, Mix & Master" },
  { key: "settings", vi: "8. Cài đặt & AI Models", en: "8. Settings & AI" },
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
  const [theoryGenre, setTheoryGenre] = useState("pop");
  const [vocalAudit, setVocalAudit] = useState<any | null>(null);
  const [stemReport, setStemReport] = useState<any | null>(null);
  const [sepEngine, setSepEngine] = useState<"roformer" | "demucs">("roformer");

  const [arrangeStyle, setArrangeStyle] = useState("auto");
  const [followEnergy, setFollowEnergy] = useState(true);
  const [instCatalog, setInstCatalog] = useState<any | null>(null);
  const [keysProg, setKeysProg] = useState<number>(0);
  const [guitarProg, setGuitarProg] = useState<number>(25);
  const [bassProg, setBassProg] = useState<number>(33);
  const [drumsEnabled, setDrumsEnabled] = useState<boolean>(true);
  const [arranging, setArranging] = useState(false);
  const [arrangeResult, setArrangeResult] = useState<any | null>(null);
  const [polyMidiMsg, setPolyMidiMsg] = useState<string | null>(null);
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
  const [masterPreset, setMasterPreset] = useState("streaming_balanced_-14");
  const [dspReport, setDspReport] = useState<any | null>(null);
  const [repairMsg, setRepairMsg] = useState<string | null>(null);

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
      const [capsRes, setRes, projRes, engRes, jobRes, provRes, instRes] = await Promise.all([
        client.get<Record<string, unknown>>("/system/capabilities"),
        client.get<Record<string, unknown>>("/settings"),
        client.get<any[]>("/projects"),
        client.get<any[]>("/engines"),
        client.get<any[]>("/jobs?limit=20"),
        client.get<{ providers: any[]; configured_keys_masked: Record<string, string> }>("/ai/providers"),
        client.get<any>("/instruments/catalog").catch(() => null),
      ]);
      setCaps(capsRes);
      setSettings(setRes);
      setProjects(projRes);
      setEngines(engRes);
      setJobs(jobRes);
      setAiProviders(provRes.providers || []);
      setMaskedKeys(provRes.configured_keys_masked || {});
      if (instRes) setInstCatalog(instRes);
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
            setPolyMidiMsg(`Polyphonic MIDI: ${finishedBp.result.filename} (${finishedBp.result.notes_count} notes)`);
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

  const handleArrangeMidi = async () => {
    if (!api || !activeProject || !activeVersion) return;
    setArranging(true);
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/arrange-midi`, {
        style: arrangeStyle,
        follow_energy: followEnergy,
        create_preview_wav: true,
        keys_program: keysProg,
        guitar_program: guitarProg,
        bass_program: bassProg,
        drums_enabled: drumsEnabled,
      });
      setArrangeResult(res);
      await openProject(activeProject.id);
      setError(null);
    } catch (e: any) { setError(e.message); }
    finally { setArranging(false); }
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
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/repair-and-remix`, {
        source_version_id: orig.id,
        master_preset: masterPreset,
        label: `repaired_${masterPreset}`,
        export_format: "mp3",
      });
      setDspReport({ before: res.remix_report.before_master, after: res.remix_report.after_master });
      setRepairMsg(`Created '${res.version.label}' (${res.remix_report.after_master.integrated_lufs} LUFS, True Peak ${res.remix_report.after_master.true_peak_dbtp} dBTP)`);
      await openProject(activeProject.id);
      setActiveVersion(res.version);
    } catch (e: any) { setError(e.message); }
  };

  const handleRenderMaster = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/master`, {
        preset: masterPreset, label: masterPreset, export_format: "mp3",
      });
      setDspReport(res.dsp_report);
      await openProject(activeProject.id);
      setActiveVersion(res.version);
    } catch (e: any) { setError(e.message); }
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
        <div className="row">
          <strong>AMS V2 Pro</strong>
          <span className="muted">|</span>
          <span>{activeProject ? activeProject.name : L("Trạm Phân Tích & Phối Khí Âm Nhạc", "Music Intelligence & Re-Production Studio")}</span>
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
                          <tr key={v.id} style={isCur ? { background: "var(--accent-dim)" } : undefined}>
                            <td>
                              <strong>{v.asset_name}</strong> <span className="muted">({v.label})</span>{" "}
                              {isCur && <span className="badge ok">{playing ? L("Đang phát", "Playing") : L("Đang chọn", "Loaded")}</span>}
                            </td>
                            <td>{v.sample_rate}Hz / {v.channels}ch</td>
                            <td>{Number(v.duration_s || 0).toFixed(1)}s</td>
                            <td>{v.read_only ? <span className="badge ok">Original</span> : <span className="badge">Derived</span>}</td>
                            <td className="row">
                              <button className="btn primary" onClick={() => playVersionNow(v)}>{L("▶ Nghe thử", "▶ Play")}</button>
                              <button className="btn" onClick={() => { setActiveVersion(v); setNav("analysis"); }}>{L("Phân tích", "Analyze")}</button>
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
                    <option value="roformer">Kim Mel-Band RoFormer (MIT — Vocal siêu sạch)</option>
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

          {/* 5. SMART MIDI ARRANGER, BASIC PITCH & REAPER STUDIO */}
          {nav === "arrange" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                  <h3 style={{ margin: 0 }}>{L("Phối lại Nhạc cụ Sạch 100% trên Máy tính (Tích hợp Nhạc cụ Ảo)", "Studio Virtual Instrument Re-Arrangement")}</h3>
                  {instCatalog?.fluidsynth_ready ? (
                    <span className="badge ok">
                      SoundFont Studio: {instCatalog.soundfonts?.[0]?.filename} ({instCatalog.soundfonts?.[0]?.size_mb} MB)
                    </span>
                  ) : (
                    <span className="badge warn">Fallback Synth</span>
                  )}
                </div>
                <p className="muted" style={{ marginTop: 4 }}>
                  {L("Chọn dàn nhạc cụ ảo bạn muốn (Piano, Strings, Guitar thùng/điện/Rock, Bass, Trống phòng thu) → AMS V2 tự viết MIDI khớp hợp âm & xuất thẳng file Beat nhạc cụ thật để hát đè ở Tab 4 hoặc mở REAPER.",
                     "Pick your virtual studio instruments (Piano, Strings, Acoustic/Rock Guitar, Bass, Studio Drums) to render a real-instrument backing WAV + MIDI.")}
                </p>

                {/* VIRTUAL INSTRUMENT RACK */}
                <div className="grid-2" style={{ gap: 8, marginBottom: 10 }}>
                  <div>
                    <div className="muted" style={{ fontSize: 11, marginBottom: 2 }}>{L("Nhạc cụ Phím / Dàn dây (Keys):", "Keys / Strings:")}</div>
                    <select value={keysProg} onChange={(e) => setKeysProg(Number(e.target.value))} style={{ width: "100%" }}>
                      {(instCatalog?.catalog?.keys || [
                        { program: 0, vi: "Grand Piano (Cổ điển/Ballad)" },
                        { program: 4, vi: "Rhodes Electric Piano" },
                        { program: 48, vi: "Dàn Dây Strings" },
                      ]).map((it: any) => <option key={it.program} value={it.program}>{lang === "vi" ? it.vi : it.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <div className="muted" style={{ fontSize: 11, marginBottom: 2 }}>{L("Nhạc cụ Guitar (Acoustic / Rock):", "Guitar:")}</div>
                    <select value={guitarProg} onChange={(e) => setGuitarProg(Number(e.target.value))} style={{ width: "100%" }}>
                      {(instCatalog?.catalog?.guitar || [
                        { program: 25, vi: "Guitar Thùng Dây Sắt" },
                        { program: 24, vi: "Guitar Cổ Điển Nylon" },
                        { program: 29, vi: "Guitar Điện Rock (Overdrive)" },
                      ]).map((it: any) => <option key={it.program} value={it.program}>{lang === "vi" ? it.vi : it.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <div className="muted" style={{ fontSize: 11, marginBottom: 2 }}>{L("Nhạc cụ Bass:", "Bass:")}</div>
                    <select value={bassProg} onChange={(e) => setBassProg(Number(e.target.value))} style={{ width: "100%" }}>
                      {(instCatalog?.catalog?.bass || [
                        { program: 33, vi: "Bass Điện Ngón" },
                        { program: 34, vi: "Bass Điện Rock (Pick)" },
                        { program: 32, vi: "Bass Thùng (Upright)" },
                      ]).map((it: any) => <option key={it.program} value={it.program}>{lang === "vi" ? it.vi : it.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <div className="muted" style={{ fontSize: 11, marginBottom: 2 }}>{L("Bộ Trống Phòng Thu (Studio Drums):", "Studio Drums:")}</div>
                    <select value={drumsEnabled ? "on" : "off"} onChange={(e) => setDrumsEnabled(e.target.value === "on")} style={{ width: "100%" }}>
                      <option value="on">{L("Bật Trống Phòng Thu (Tự bung ở điệp khúc)", "Studio Drum Kit ON")}</option>
                      <option value="off">{L("Tắt Trống (Chỉ chơi Acoustic Mộc)", "Drums OFF (Unplugged)")}</option>
                    </select>
                  </div>
                </div>

                <div className="row" style={{ flexWrap: "wrap", gap: 8 }}>
                  <select value={arrangeStyle} onChange={(e) => setArrangeStyle(e.target.value)}>
                    <option value="auto">{L("★ Tự động theo bản gốc Suno (Auto-Detect)", "★ Auto-Detect from Original Suno")}</option>
                    <option value="ballad_piano_arpeggio">Ballad Piano Arpeggio + Soft Guitar</option>
                    <option value="acoustic_guitar_strum">Acoustic Guitar Strumming + Pad</option>
                    <option value="pop_groove">Pop Keys + Tight Bass + Pop Drums</option>
                    <option value="rnb_rhodes">R&amp;B Rhodes + Sub Bass + Rimshot</option>
                  </select>
                  <label className="row" style={{ fontSize: 12 }}>
                    <input type="checkbox" checked={followEnergy} onChange={(e) => setFollowEnergy(e.target.checked)} />
                    <span>{L("Bám cao trào bản gốc (Intro/Verse êm → Chorus bung)", "Follow original dynamics (Soft Verse → Full Chorus)")}</span>
                  </label>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || arranging} onClick={handleArrangeMidi}>
                    {arranging ? L("Đang render nhạc cụ thật...", "Rendering studio instruments...") : L("Tạo Bản Phối & Xuất Beat Nhạc Cụ Thật", "Generate MIDI & Real-Instrument Beat")}
                  </button>
                  <button className="btn" disabled={!activeProject || !activeVersion || !!activeJob}
                    onClick={() => submitJob(`/projects/${activeProject.id}/versions/${activeVersion.id}/transcribe-midi`, {})}>
                    {L("Chuyển Audio → MIDI Đa âm (Basic Pitch ONNX)", "Polyphonic Audio-to-MIDI (Basic Pitch)")}
                  </button>
                </div>
                {polyMidiMsg && <div style={{ color: "var(--ok)", marginTop: 8 }}>{polyMidiMsg}</div>}
                {arrangeResult && (
                  <div className="card" style={{ marginTop: 10, borderColor: "var(--ok)" }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>{arrangeResult.filename} ({arrangeResult.bpm} BPM • {arrangeResult.style})</strong>
                      <div className="row">
                        {arrangeResult.preview_version && (
                          <button className="btn primary" onClick={() => playVersionNow(arrangeResult.preview_version)}>▶ Nghe bản phối thử</button>
                        )}
                        <a className="btn" href={`${api?.cfg.apiUrl}${arrangeResult.download_url}?token=${encodeURIComponent(api?.cfg.apiToken || "")}`} download style={{ textDecoration: "none" }}>
                          ⬇ Tải MIDI
                        </a>
                      </div>
                    </div>
                    {arrangeResult.style_reason && (
                      <div style={{ color: "var(--accent)", fontSize: 12, marginTop: 4 }}>{arrangeResult.style_reason}</div>
                    )}
                    <div className="muted" style={{ marginTop: 4 }}>
                      Tracks: Piano ({arrangeResult.tracks?.Keys_Piano}), Guitar ({arrangeResult.tracks?.Acoustic_Guitar}), Bass ({arrangeResult.tracks?.Electric_Bass}), Drums ({arrangeResult.tracks?.Studio_Drums})
                    </div>
                  </div>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div>
                    <h3 style={{ margin: 0 }}>{L("Xuất Dự án Studio sang REAPER (.rpp)", "Export Full Studio Project to REAPER (.rpp)")}</h3>
                    <div className="muted" style={{ marginTop: 4 }}>
                      {L("Tự động đóng gói: Track Vocal sạch + Toàn bộ các Track MIDI (Phối khí + Đa âm) + Tempo Map + Marker Bác sĩ Nhạc lý.",
                         "Bundles Clean Vocal Audio + All MIDI Tracks + Tempo Map + Music Theory Markers in one .rpp file.")}
                    </div>
                  </div>
                  <div className="row">
                    <button className="btn primary" disabled={!activeProject} onClick={handleOpenReaper}>
                      {L("Mở thẳng trong REAPER", "Open Directly in REAPER")}
                    </button>
                    <button className="btn" disabled={!activeProject} onClick={handleExportReaper}>
                      {L("Chỉ xuất file .rpp", "Export .rpp Only")}
                    </button>
                  </div>
                </div>
                {reaperResult && (
                  <div className="card" style={{ marginTop: 10, borderColor: "var(--ok)" }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <span>
                        <strong>{reaperResult.filename}</strong> — {reaperResult.tracks} audio tracks, {reaperResult.midi_tracks} MIDI tracks, {reaperResult.markers} markers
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
                <div className="muted" style={{ marginTop: 10, fontSize: 12 }}>
                  <strong>Gợi ý VST3 miễn phí chuẩn phòng thu gắn vào track MIDI trong REAPER:</strong> Spitfire LABS (Piano/Strings) • Ample Guitar M Lite • Ample Bass P Lite • Steven Slate Drums 5 Free (SSD5) • Vital Synth.
                </div>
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

          {/* 7. SURGICAL REPAIR, MIXING & MASTERING */}
          {nav === "mix_master" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>{L("Sửa lỗi Stem, Mixing & Mastering (Permissive DSP)", "Surgical Repair, Mixing & Mastering")}</h3>
                  <div className="row">
                    <select value={masterPreset} onChange={(e) => setMasterPreset(e.target.value)}>
                      <option value="streaming_balanced_-14">Streaming Balanced (-14 LUFS)</option>
                      <option value="ballad_dynamic_-16">Ballad Dynamic (-16 LUFS)</option>
                      <option value="vocal_clean_mix">Vocal Clean Mix</option>
                    </select>
                    <button className="btn primary" disabled={!activeProject || !activeVersion} onClick={handleRenderMaster}>
                      {L("Master bản đang chọn", "Master Track")}
                    </button>
                    <button className="btn primary" disabled={!activeProject || stemsList.length === 0} onClick={handleAutoRepairRemix}>
                      {L("Re-Mix 4 Stems + Master", "Re-Mix Stems + Master")}
                    </button>
                  </div>
                </div>
                {repairMsg && <div style={{ color: "var(--ok)", marginBottom: 8 }}>{repairMsg}</div>}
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
