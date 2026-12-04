import React, { useEffect, useRef, useState } from "react";
import { ApiClient, resolveConfig } from "./api";
import { EnergyChart, WaveformData, WaveformView } from "./components/WaveformView";

type NavKey =
  | "overview" | "library" | "music_intelligence" | "theory_doctor" | "stem_studio"
  | "vocal_doctor" | "vietnamese_vocal" | "composer" | "suno_studio" | "audio_editor"
  | "mixing" | "mastering" | "comparison_lab" | "music_lab" | "engine_manager" | "settings";

const IMPLEMENTED: Set<NavKey> = new Set([
  "overview", "library", "music_intelligence", "theory_doctor", "stem_studio",
  "vocal_doctor", "vietnamese_vocal", "composer", "suno_studio", "audio_editor",
  "mixing", "mastering", "comparison_lab", "music_lab", "engine_manager", "settings",
]);

const NAV_ITEMS: { key: NavKey; phase: string }[] = [
  { key: "overview", phase: "P1" },
  { key: "library", phase: "P1" },
  { key: "music_intelligence", phase: "P2" },
  { key: "theory_doctor", phase: "P4" },
  { key: "stem_studio", phase: "P3" },
  { key: "vocal_doctor", phase: "P3" },
  { key: "vietnamese_vocal", phase: "P6" },
  { key: "composer", phase: "P9" },
  { key: "suno_studio", phase: "P5" },
  { key: "audio_editor", phase: "P7" },
  { key: "mixing", phase: "P8" },
  { key: "mastering", phase: "P8" },
  { key: "comparison_lab", phase: "P5" },
  { key: "music_lab", phase: "P9" },
  { key: "engine_manager", phase: "P1" },
  { key: "settings", phase: "P1" },
];

export function App() {
  const [api, setApi] = useState<ApiClient | null>(null);
  const [backendOk, setBackendOk] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lang, setLang] = useState<"vi" | "en">("vi");
  const [t, setT] = useState<Record<string, string>>({});
  const [nav, setNav] = useState<NavKey>("overview");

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
  const [comparison, setComparison] = useState<any | null>(null);
  const [sunoGenre, setSunoGenre] = useState("vpop_ballad");
  const [sunoVocal, setSunoVocal] = useState("female_warm");
  const [sunoBuilt, setSunoBuilt] = useState<any | null>(null);
  const [sunoPlan, setSunoPlan] = useState<any | null>(null);
  const [agentMode, setAgentMode] = useState<"advisor" | "copilot" | "autopilot">("advisor");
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
  const [customProv, setCustomProv] = useState({ id: "", name: "", endpoint: "https://", default_model: "", kind: "openai_compatible", api_key: "" });
  const [viLyrics, setViLyrics] = useState("[Verse 1]\nChiều nay mưa rơi nhớ thương người");
  const [viReport, setViReport] = useState<any | null>(null);
  const [trimStart, setTrimStart] = useState(0);
  const [trimEnd, setTrimEnd] = useState(10);
  const [masterPreset, setMasterPreset] = useState("streaming_balanced_-14");
  const [dspReport, setDspReport] = useState<any | null>(null);
  const [reaperMsg, setReaperMsg] = useState<string | null>(null);
  const [composeResult, setComposeResult] = useState<any | null>(null);
  const [dnaSeq, setDnaSeq] = useState("ATCGATCGTTAGGCTA");
  const [labResult, setLabResult] = useState<any | null>(null);
  const [waveform, setWaveform] = useState<WaveformData | null>(null);
  const [midiExportMsg, setMidiExportMsg] = useState<string | null>(null);

  // Audio transport state
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [loop, setLoop] = useState(false);
  const [curTime, setCurTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(0.9);

  const tr = (k: string, fallback?: string) => t[k] || fallback || k;

  useEffect(() => {
    let mounted = true;
    resolveConfig().then(async (cfg) => {
      const client = new ApiClient(cfg);
      if (!mounted) return;
      setApi(client);
      // Poll backend health until ready (when spawned by Electron)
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

  const refreshAll = async (client: ApiClient, curLang: string) => {
    try {
      const [i18nRes, capsRes, setRes, projRes, engRes, jobRes, provRes] = await Promise.all([
        client.get<{ strings: Record<string, string> }>(`/i18n/${curLang}`),
        client.get<Record<string, unknown>>("/system/capabilities"),
        client.get<Record<string, unknown>>("/settings"),
        client.get<any[]>("/projects"),
        client.get<any[]>("/engines"),
        client.get<any[]>("/jobs?limit=20"),
        client.get<{ providers: any[]; configured_keys_masked: Record<string, string> }>("/ai/providers"),
      ]);
      setT(i18nRes.strings);
      setCaps(capsRes);
      setSettings(setRes);
      setProjects(projRes);
      setEngines(engRes);
      setJobs(jobRes);
      setAiProviders(provRes.providers || []);
      setMaskedKeys(provRes.configured_keys_masked || {});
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
    if (api && backendOk) refreshAll(api, lang);
  }, [api, backendOk, lang]);

  // Global live job poller: keeps progress bar, Recent Jobs & project stems/analyses synced automatically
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
          await openProject(activeProject.id);
        }
      } catch {
        // ignore transient poll errors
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

  const handleExportMidi = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/export-midi`);
      setMidiExportMsg(`Exported ${res.filename} (${res.tracks} tracks, ${res.chord_events} chords, ${res.melody_notes} melody notes)`);
      const dlUrl = `${api.cfg.apiUrl}${res.download_url}?token=${encodeURIComponent(api.cfg.apiToken)}`;
      window.open(dlUrl, "_blank");
    } catch (e: any) {
      setError(e.message);
    }
  };

  const openProject = async (id: string) => {
    if (!api) return;
    try {
      const p = await api.get<any>(`/projects/${id}`);
      setActiveProject(p);
      if (p.versions?.length) setActiveVersion(p.versions[0]);
      else setActiveVersion(null);
      const [an, chatRes] = await Promise.all([
        api.get<any[]>(`/projects/${id}/analyses`),
        api.get<any[]>(`/projects/${id}/chat`).catch(() => []),
      ]);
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

  const handleCreateProject = async () => {
    if (!api || !newProjName.trim()) return;
    try {
      const created = await api.post<any>("/projects", { name: newProjName.trim() });
      setNewProjName("");
      await refreshAll(api, lang);
      await openProject(created.id);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleUpload = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const file = ev.target.files?.[0];
    if (!api || !activeProject || !file) return;
    try {
      const ver = await api.uploadAudio(activeProject.id, file);
      await openProject(activeProject.id);
      setActiveVersion(ver);
    } catch (e: any) {
      setError(e.message);
    } finally {
      ev.target.value = "";
    }
  };

  const handleAnalyze = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const job = await api.post<any>(`/projects/${activeProject.id}/analyze`, {
        audio_version_id: activeVersion.id,
        config: { melody: true, bassline: true, structure: true },
      });
      setJobs((prev) => [job, ...prev]);
      for (let i = 0; i < 300; i++) {
        await new Promise((r) => setTimeout(r, 400));
        const cur = await api.get<any>(`/jobs/${job.id}`);
        setJobs((prev) => [cur, ...prev.filter((j) => j.id !== cur.id)]);
        if (cur.status === "succeeded") {
          setLatestAnalysis(cur.result?.analysis || null);
          await openProject(activeProject.id);
          break;
        }
        if (cur.status === "failed" || cur.status === "cancelled" || cur.status === "timeout") {
          setError(cur.error || cur.message);
          break;
        }
      }
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleTheoryAudit = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const job = await api.post<any>(`/projects/${activeProject.id}/theory-audit`, {
        audio_version_id: activeVersion.id,
        genre: theoryGenre,
      });
      setJobs((prev) => [job, ...prev]);
      for (let i = 0; i < 300; i++) {
        await new Promise((r) => setTimeout(r, 400));
        const cur = await api.get<any>(`/jobs/${job.id}`);
        setJobs((prev) => [cur, ...prev.filter((j) => j.id !== cur.id)]);
        if (cur.status === "succeeded") {
          setTheoryAudit(cur.result?.analysis || null);
          await openProject(activeProject.id);
          break;
        }
        if (cur.status === "failed" || cur.status === "cancelled" || cur.status === "timeout") {
          setError(cur.error || cur.message);
          break;
        }
      }
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleVocalAudit = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const job = await api.post<any>(`/projects/${activeProject.id}/vocal-audit`, { audio_version_id: activeVersion.id });
      setJobs((prev) => [job, ...prev]);
      for (let i = 0; i < 300; i++) {
        await new Promise((r) => setTimeout(r, 400));
        const cur = await api.get<any>(`/jobs/${job.id}`);
        setJobs((prev) => [cur, ...prev.filter((j) => j.id !== cur.id)]);
        if (cur.status === "succeeded") { setVocalAudit(cur.result?.analysis || null); break; }
        if (cur.status === "failed" || cur.status === "cancelled") { setError(cur.error || cur.message); break; }
      }
    } catch (e: any) { setError(e.message); }
  };

  const handleSeparateStems = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const job = await api.post<any>(`/projects/${activeProject.id}/separate`, {
        audio_version_id: activeVersion.id,
        model: "htdemucs",
      });
      setJobs((prev) => [job, ...prev.filter((j) => j.id !== job.id)]);
    } catch (e: any) { setError(e.message); }
  };

  const handleCancelJob = async (jobId: string) => {
    if (!api) return;
    try {
      const updated = await api.post<any>(`/jobs/${jobId}/cancel`);
      setJobs((prev) => [updated, ...prev.filter((j) => j.id !== updated.id)]);
    } catch (e: any) { setError(e.message); }
  };

  const handleCompare = async () => {
    if (!api || !activeProject) return;
    try { setComparison(await api.post<any>(`/projects/${activeProject.id}/compare`, {})); }
    catch (e: any) { setError(e.message); }
  };

  const handleBuildSuno = async () => {
    if (!api) return;
    try {
      setSunoBuilt(await api.post<any>("/suno/build-prompt", { genre: sunoGenre, vocal_style: sunoVocal }));
      if (activeProject && activeVersion) {
        setSunoPlan(await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/suno-plan`));
      }
    } catch (e: any) { setError(e.message); }
  };

  const handleSendChat = async (overrideMsg?: string) => {
    const text = (overrideMsg ?? chatInput).trim();
    if (!api || !activeProject || !text || chatSending) return;
    setChatSending(true);
    if (!overrideMsg) setChatInput("");
    setChatMessages((prev) => [...prev, { id: "pending", role: "user", content: text }]);
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/chat`, {
        message: text,
        mode: agentMode,
        version_id: activeVersion?.id,
        provider: selectedProvider,
        model: selectedModel,
        endpoint: selectedEndpoint || undefined,
      });
      setChatMessages(res.messages || []);
      if (res.refresh_project) {
        await openProject(activeProject.id);
      }
      setError(null);
      setTimeout(() => chatEndRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    } catch (e: any) {
      setChatMessages((prev) => prev.filter((m) => m.id !== "pending"));
      setError(e.message);
    } finally {
      setChatSending(false);
    }
  };

  const handleClearChat = async () => {
    if (!api || !activeProject) return;
    await api.del(`/projects/${activeProject.id}/chat`);
    setChatMessages([]);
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
      setProviderMsg(`Saved provider '${selectedProvider}' (${selectedModel})`);
    } catch (e: any) { setError(e.message); }
  };

  const handleTestProvider = async () => {
    if (!api) return;
    try {
      const res = await api.post<any>("/ai/providers/test", {
        provider: selectedProvider, model: selectedModel, endpoint: selectedEndpoint || undefined,
      });
      setProviderMsg(`${res.ok ? "OK" : "FAILED"}: ${res.detail}`);
    } catch (e: any) { setError(e.message); }
  };

  const handleAddCustomProvider = async () => {
    if (!api || !customProv.id.trim() || !customProv.endpoint.trim()) return;
    try {
      const res = await api.post<any>("/ai/providers/custom", customProv);
      setAiProviders(res.providers || []);
      setMaskedKeys(res.configured_keys_masked || {});
      handleSelectProvider(res.provider.id);
      setCustomProv({ id: "", name: "", endpoint: "https://", default_model: "", kind: "openai_compatible", api_key: "" });
      setProviderMsg(`Added custom provider '${res.provider.name}'`);
    } catch (e: any) { setError(e.message); }
  };

  const handleDeleteCustomProvider = async (pid: string) => {
    if (!api) return;
    try {
      const res = await api.del<any>(`/ai/providers/custom/${pid}`);
      setAiProviders(res.providers || []);
      if (selectedProvider === pid) handleSelectProvider("local_offline");
    } catch (e: any) { setError(e.message); }
  };

  const handleViAudit = async () => {
    if (!api || !activeProject) return;
    try {
      setViReport(await api.post<any>(`/projects/${activeProject.id}/vietnamese-audit`, {
        reference_lyrics: viLyrics, audio_version_id: activeVersion?.id, run_asr: false,
      }));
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

  const handleExportReaper = async () => {
    if (!api || !activeProject) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/export-reaper`, { include_theory_markers: true });
      setReaperMsg(`Exported ${res.filename} (${res.tracks} tracks, ${res.markers} Theory markers)`);
    } catch (e: any) { setError(e.message); }
  };

  const handleRenderMaster = async () => {
    if (!api || !activeProject || !activeVersion) return;
    try {
      const res = await api.post<any>(`/projects/${activeProject.id}/versions/${activeVersion.id}/master`, {
        preset: masterPreset, label: masterPreset,
      });
      setDspReport(res.dsp_report);
      await openProject(activeProject.id);
      setActiveVersion(res.version);
    } catch (e: any) { setError(e.message); }
  };

  const handleCompose = async () => {
    if (!api || !activeProject) return;
    try {
      setComposeResult(await api.post<any>(`/projects/${activeProject.id}/compose`, {
        tonic: "C", scale: "major", mood: "ballad", bpm: 96, bars: 8, seed: Math.floor(Math.random() * 10000),
      }));
    } catch (e: any) { setError(e.message); }
  };

  const handleMusicLab = async () => {
    if (!api || !activeProject) return;
    try {
      const [dna, euc] = await Promise.all([
        api.post<any>(`/projects/${activeProject.id}/music-lab/dna`, { sequence: dnaSeq, bpm: 112 }),
        api.post<any>("/music-lab/euclidean", { pulses: 5, steps: 8 }),
      ]);
      setLabResult({ dna, euc });
    } catch (e: any) { setError(e.message); }
  };

  const handleDiagnoseEngines = async () => {
    if (!api) return;
    try {
      setEngines(await api.post<any[]>("/engines/diagnose"));
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleToggleEngine = async (eid: string, enabled: boolean) => {
    if (!api) return;
    await api.post(`/engines/${eid}/toggle`, { enabled });
    setEngines(await api.get<any[]>("/engines"));
  };

  const handleSaveSetting = async (patch: Record<string, unknown>) => {
    if (!api) return;
    const updated = await api.patch<Record<string, unknown>>("/settings", patch);
    setSettings(updated);
    if (patch.language === "vi" || patch.language === "en") setLang(patch.language);
    if (patch.theme) document.documentElement.classList.toggle("light", patch.theme === "light");
  };

  const activeJob = jobs.find((j) => j.status === "running" || j.status === "queued");
  const audioSrc = api && activeProject && activeVersion ? api.audioUrl(activeProject.id, activeVersion.id) : undefined;

  return (
    <div className="shell">
      {/* TOP BAR */}
      <header className="topbar">
        <div className="row">
          <strong>AMS V2</strong>
          <span className="muted">|</span>
          <span>{activeProject ? activeProject.name : tr("app.title")}</span>
          <span className={`badge ${backendOk ? "ok" : "err"}`}>
            {backendOk ? tr("status.offline_local") : "Backend Offline"}
          </span>
        </div>
        <div className="row">
          {activeJob && (
            <span className="badge warn">
              {activeJob.kind}: {Math.round((activeJob.progress || 0) * 100)}%
            </span>
          )}
          <button className="btn" onClick={() => setLang(lang === "vi" ? "en" : "vi")}>
            {lang.toUpperCase()}
          </button>
        </div>
      </header>

      {/* MAIN WORKSPACE */}
      <div className="workspace">
        {/* LEFT SIDEBAR */}
        <aside className="sidebar">
          {NAV_ITEMS.map((item) => {
            const ready = IMPLEMENTED.has(item.key);
            return (
              <button
                key={item.key}
                className={`nav-btn ${nav === item.key ? "active" : ""}`}
                onClick={() => setNav(item.key)}
              >
                <span>{tr(`nav.${item.key}`, item.key)}</span>
                {!ready && <span className="badge">{item.phase}</span>}
              </button>
            );
          })}
        </aside>

        {/* CENTER WORKSPACE */}
        <main className="center">
          {error && (
            <div className="card" style={{ borderColor: "var(--err)" }}>
              <strong style={{ color: "var(--err)" }}>Error: </strong>
              {error}
            </div>
          )}

          {nav === "overview" && (
            <>
              <div className="card">
                <h3 style={{ marginTop: 0 }}>{tr("action.new_project")}</h3>
                <div className="row">
                  <input
                    value={newProjName}
                    onChange={(e) => setNewProjName(e.target.value)}
                    placeholder={lang === "vi" ? "Tên dự án bài hát..." : "Song project name..."}
                    style={{ minWidth: 260 }}
                  />
                  <button className="btn primary" onClick={handleCreateProject} disabled={!backendOk}>
                    {tr("action.new_project")}
                  </button>
                </div>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>{lang === "vi" ? "Dự án hiện có" : "Projects"} ({projects.length})</h3>
                {projects.length === 0 ? (
                  <p className="muted">{lang === "vi" ? "Chưa có dự án nào." : "No projects yet."}</p>
                ) : (
                  <table>
                    <thead><tr><th>Name</th><th>Updated</th><th>Action</th></tr></thead>
                    <tbody>
                      {projects.map((p) => (
                        <tr key={p.id}>
                          <td><strong>{p.name}</strong></td>
                          <td className="muted">{String(p.updated_at || "").slice(0, 19)}</td>
                          <td>
                            <button className="btn" onClick={() => { openProject(p.id); setNav("library"); }}>
                              {lang === "vi" ? "Mở" : "Open"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              {caps && (
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>{lang === "vi" ? "Phần cứng & Runtime (Đo thực tế)" : "Measured System Capabilities"}</h3>
                  <div className="grid-2">
                    <div><span className="muted">OS:</span> {String(caps.os)}</div>
                    <div><span className="muted">Python:</span> {String(caps.python)}</div>
                    <div><span className="muted">CPU:</span> {String(caps.cpu_cores_physical)}C / {String(caps.cpu_cores_logical)}T</div>
                    <div><span className="muted">RAM:</span> {String(caps.ram_available_gb)} / {String(caps.ram_total_gb)} GB</div>
                    <div><span className="muted">CUDA:</span> {caps.cuda_available ? "Yes" : "No (CPU-only)"}</div>
                    <div><span className="muted">FFmpeg:</span> {caps.ffmpeg_available ? "Available" : "Missing"}</div>
                  </div>
                </div>
              )}
            </>
          )}

          {nav === "library" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <h3 style={{ margin: 0 }}>{tr("nav.library")}</h3>
                {activeProject && (
                  <label className="btn primary">
                    {tr("action.import_audio")}
                    <input type="file" accept=".wav,.mp3,.flac,.m4a,.ogg" hidden onChange={handleUpload} />
                  </label>
                )}
              </div>
              {!activeProject ? (
                <p className="muted">{lang === "vi" ? "Hãy mở hoặc tạo dự án ở tab Tổng quan trước." : "Open or create a project in Overview first."}</p>
              ) : (
                <table style={{ marginTop: 12 }}>
                  <thead><tr><th>Asset</th><th>SR / Ch</th><th>Duration</th><th>Status</th><th>Action</th></tr></thead>
                  <tbody>
                    {(activeProject.versions || []).map((v: any) => {
                      const isCurrent = activeVersion?.id === v.id;
                      const dlHref = api ? api.audioUrl(activeProject.id, v.id) : "#";
                      return (
                        <tr key={v.id} style={isCurrent ? { background: "var(--accent-dim)" } : undefined}>
                          <td>
                            <strong>{v.asset_name}</strong> <span className="muted">({v.label})</span>{" "}
                            {isCurrent && <span className="badge ok">{playing ? (lang === "vi" ? "Đang phát" : "Playing") : (lang === "vi" ? "Đang chọn" : "Loaded")}</span>}
                          </td>
                          <td>{v.sample_rate} Hz / {v.channels}ch</td>
                          <td>{Number(v.duration_s || 0).toFixed(2)}s</td>
                          <td>{v.read_only ? <span className="badge ok">Read-only Original</span> : <span className="badge">Derived</span>}</td>
                          <td className="row">
                            <button className="btn primary" onClick={() => playVersionNow(v)}>
                              {lang === "vi" ? "▶ Nghe thử" : "▶ Play"}
                            </button>
                            <button className="btn" onClick={() => { setActiveVersion(v); setNav("music_intelligence"); }}>
                              Analyze
                            </button>
                            <a className="btn" href={dlHref} download={`${v.label || v.id}.${v.codec === "MP3" ? "mp3" : "wav"}`} style={{ textDecoration: "none" }}>
                              {lang === "vi" ? "⬇ Tải về" : "⬇ Download"}
                            </a>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {nav === "music_intelligence" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.music_intelligence")}</h3>
                <div className="row">
                  <button className="btn" disabled={!latestAnalysis} onClick={handleExportMidi}>
                    Export MIDI
                  </button>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob} onClick={handleAnalyze}>
                    {tr("action.analyze")}
                  </button>
                </div>
              </div>
              {midiExportMsg && <div className="muted" style={{ marginBottom: 8, color: "var(--ok)" }}>{midiExportMsg}</div>}
              {waveform && (
                <div style={{ marginBottom: 12 }}>
                  <WaveformView
                    waveform={waveform}
                    curTime={curTime}
                    duration={duration || activeVersion?.duration_s || 1}
                    chords={latestAnalysis?.data?.chords || []}
                    sections={latestAnalysis?.data?.sections || []}
                    onSeek={(sec) => seekAndPlay(sec, false)}
                  />
                </div>
              )}
              {activeJob && (
                <div>
                  <div className="progress-bar"><div style={{ width: `${Math.round((activeJob.progress || 0) * 100)}%` }} /></div>
                  <div className="muted">{activeJob.message} ({Math.round((activeJob.progress || 0) * 100)}%)</div>
                </div>
              )}
              {!latestAnalysis ? (
                <p className="muted" style={{ marginTop: 12 }}>
                  {lang === "vi" ? "Chưa có kết quả phân tích. Chọn bản nhạc và nhấn Phân tích âm nhạc." : "No analysis yet. Select an audio version and click Analyze Audio."}
                </p>
              ) : (
                <div style={{ marginTop: 14 }}>
                  <div className="grid-2">
                    <div className="card">
                      <div className="muted">Tempo (BPM)</div>
                      <h2>{latestAnalysis.data?.tempo?.global_bpm ?? "—"}</h2>
                      <div className="muted">Confidence: {latestAnalysis.data?.tempo?.confidence ?? "—"}</div>
                    </div>
                    <div className="card">
                      <div className="muted">Key</div>
                      <h2>{latestAnalysis.data?.key?.tonic} {latestAnalysis.data?.key?.mode}</h2>
                      <div className="muted">Confidence: {latestAnalysis.data?.key?.confidence ?? "—"}</div>
                    </div>
                    <div className="card">
                      <div className="muted">Integrated Loudness</div>
                      <h2>{latestAnalysis.data?.loudness?.integrated_lufs ?? "—"} LUFS</h2>
                      <div className="muted">Peak: {latestAnalysis.data?.loudness?.sample_peak_dbfs} dBFS | Clip: {latestAnalysis.data?.loudness?.clipped_samples}</div>
                    </div>
                    <div className="card">
                      <div className="muted">Provenance</div>
                      <div>{latestAnalysis.engine_id} v{latestAnalysis.engine_version}</div>
                      <div className="muted">Runtime: {latestAnalysis.duration_s}s</div>
                    </div>
                  </div>
                  {(latestAnalysis.data?.energy_curve?.rms_db || []).length > 0 && (
                    <div className="card">
                      <strong>Energy Curve (RMS dB)</strong>
                      <div style={{ marginTop: 6 }}>
                        <EnergyChart rmsDb={latestAnalysis.data.energy_curve.rms_db} />
                      </div>
                    </div>
                  )}
                  <div className="card">
                    <strong>Chords Timeline ({(latestAnalysis.data?.chords || []).length})</strong>{" "}
                    <span className="muted">(click to seek & audition)</span>
                    <div className="chord-strip">
                      {(latestAnalysis.data?.chords || []).slice(0, 64).map((c: any, idx: number) => (
                        <button key={idx} className="chord-pill" style={{ cursor: "pointer", color: "var(--text)" }}
                          onClick={() => seekAndPlay(c.start, true)} title={`${c.start}s - ${c.end}s`}>
                          {c.label} <span className="muted">{c.start}s</span>
                        </button>
                      ))}
                    </div>
                  </div>
                  {(latestAnalysis.warnings || []).length > 0 && (
                    <div className="card" style={{ borderColor: "var(--warn)" }}>
                      <strong>Warnings</strong>
                      <ul>{(latestAnalysis.warnings || []).map((w: string, i: number) => <li key={i}>{w}</li>)}</ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {nav === "theory_doctor" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.theory_doctor")}</h3>
                <div className="row">
                  <select value={theoryGenre} onChange={(e) => setTheoryGenre(e.target.value)}>
                    <option value="pop">Pop / Ballad</option>
                    <option value="jazz">Jazz / R&B</option>
                    <option value="rock">Rock / Indie</option>
                    <option value="edm">EDM</option>
                  </select>
                  <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob} onClick={handleTheoryAudit}>
                    {lang === "vi" ? "Kiểm định Nhạc lý" : "Run Theory Audit"}
                  </button>
                </div>
              </div>
              {waveform && (
                <div style={{ marginBottom: 12 }}>
                  <WaveformView
                    waveform={waveform}
                    curTime={curTime}
                    duration={duration || activeVersion?.duration_s || 1}
                    chords={latestAnalysis?.data?.chords || []}
                    markers={(theoryAudit?.data?.findings || []).map((f: any) => ({
                      start: f.start,
                      end: f.end,
                      label: f.title,
                      color: f.category === "intentional_musical_tension" ? "rgba(79,140,255,0.22)" : "rgba(231,76,60,0.32)",
                    }))}
                    onSeek={(sec) => seekAndPlay(sec, false)}
                  />
                </div>
              )}
              {!theoryAudit ? (
                <p className="muted">
                  {lang === "vi"
                    ? "Chưa có báo cáo nhạc lý. Chọn bài hát và nhấn Kiểm định Nhạc lý."
                    : "No theory audit yet. Select a track and click Run Theory Audit."}
                </p>
              ) : (
                <>
                  <div className="row" style={{ marginBottom: 10 }}>
                    <span className="badge">Key: {theoryAudit.data?.key?.tonic} {theoryAudit.data?.key?.mode}</span>
                    <span className="badge err">Technical Issues: {theoryAudit.data?.summary?.technical_issue_count ?? 0}</span>
                    <span className="badge ok">Intentional Tension: {theoryAudit.data?.summary?.by_category?.intentional_musical_tension ?? 0}</span>
                    <span className="badge warn">Needs Review: {theoryAudit.data?.summary?.by_category?.needs_human_review ?? 0}</span>
                  </div>
                  <div className="card">
                    <strong>Roman Progression</strong>
                    <div className="chord-strip">
                      {(theoryAudit.data?.roman_progression || []).slice(0, 48).map((r: any, i: number) => (
                        <button key={i} className="chord-pill" style={{ cursor: "pointer", color: "var(--text)" }}
                          onClick={() => seekAndPlay(r.start, true)}>
                          {r.roman} <span className="muted">({r.label})</span>
                        </button>
                      ))}
                    </div>
                  </div>
                  {(theoryAudit.data?.findings || []).length === 0 ? (
                    <div className="card" style={{ borderColor: "var(--ok)" }}>
                      {lang === "vi" ? "Không phát hiện xung đột hòa âm/giai điệu nào đáng lo ngại." : "No harmony or melody conflicts detected."}
                    </div>
                  ) : (
                    (theoryAudit.data?.findings || []).map((f: any) => (
                      <div key={f.id} className="card" style={{ borderColor: f.category === "intentional_musical_tension" ? "var(--accent)" : "var(--warn)" }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <div>
                            <strong>{f.title}</strong>{" "}
                            <span className={`badge ${f.category === "intentional_musical_tension" ? "ok" : f.severity === "high" ? "err" : "warn"}`}>
                              {f.category}
                            </span>{" "}
                            <span className="muted">
                              {f.start}s–{f.end}s {f.bar ? `(Bar ${f.bar})` : ""} | conf {f.confidence}
                            </span>
                          </div>
                          <button className="btn primary" onClick={() => seekAndPlay(f.start, true)}>
                            {lang === "vi" ? "Nghe đoạn này" : "Audition"}
                          </button>
                        </div>
                        <p style={{ margin: "6px 0" }}>{f.explanation}</p>
                        {(f.alternative_interpretations || []).length > 0 && (
                          <div className="muted" style={{ fontSize: 12 }}>
                            <strong>Alternatives:</strong> {f.alternative_interpretations.join(" • ")}
                          </div>
                        )}
                        {(f.repairs || []).map((rp: any, idx: number) => (
                          <div key={idx} style={{ marginTop: 6, fontSize: 12 }}>
                            <strong>Repair:</strong> {rp.description}
                            {rp.suno_suggestion && <div className="muted">Suno: {rp.suno_suggestion}</div>}
                          </div>
                        ))}
                      </div>
                    ))
                  )}
                </>
              )}
            </div>
          )}

          {nav === "vocal_doctor" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.vocal_doctor")}</h3>
                <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob} onClick={handleVocalAudit}>
                  {lang === "vi" ? "Phân tích Vocal" : "Run Vocal Doctor"}
                </button>
              </div>
              {!vocalAudit ? (
                <p className="muted">{lang === "vi" ? "Chọn track vocal hoặc bài hát rồi nhấn Phân tích Vocal." : "Select a track and run Vocal Doctor."}</p>
              ) : (
                <div className="grid-2">
                  <div className="card"><div className="muted">Vocal Range</div><h3>{vocalAudit.data?.vocal_range ? `${vocalAudit.data.vocal_range.min_note} – ${vocalAudit.data.vocal_range.max_note}` : "—"}</h3></div>
                  <div className="card"><div className="muted">Vibrato</div><h3>{vocalAudit.data?.vibrato?.mean_rate_hz ?? "—"} Hz (±{vocalAudit.data?.vibrato?.mean_extent_cents ?? "—"}c)</h3></div>
                  <div className="card"><div className="muted">Pitch Issues (&ge;25c)</div><h3>{(vocalAudit.data?.pitch_issues || []).length}</h3></div>
                  <div className="card"><div className="muted">Sibilance Ratio</div><h3>{vocalAudit.data?.sibilance_ratio ?? "—"}</h3></div>
                </div>
              )}
              {(vocalAudit?.data?.pitch_issues || []).map((pi: any, i: number) => (
                <div key={i} className="card" style={{ borderColor: "var(--warn)" }}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong>{pi.note_name} ({pi.cents_offset > 0 ? "+" : ""}{pi.cents_offset}c {pi.direction}) — {pi.start}s–{pi.end}s</strong>
                    <button className="btn primary" onClick={() => seekAndPlay(pi.start, true)}>Audition</button>
                  </div>
                  <div className="muted" style={{ marginTop: 4 }}>{pi.suggestion}</div>
                </div>
              ))}
            </div>
          )}

          {nav === "stem_studio" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.stem_studio")}</h3>
                <div className="row">
                  {activeJob?.kind === "separation.demucs" && (
                    <button className="btn" onClick={() => handleCancelJob(activeJob.id)}>
                      {lang === "vi" ? "Hủy tách stem" : "Cancel"}
                    </button>
                  )}
                  <button className="btn primary" disabled={!activeProject || !activeVersion || !!activeJob} onClick={handleSeparateStems}>
                    {lang === "vi" ? "Tách 4 Stems (Demucs CPU)" : "Separate 4 Stems (Demucs CPU)"}
                  </button>
                </div>
              </div>
              <p className="muted">
                Runs in isolated <code>envs/separation</code> worker with reconstruction SNR &amp; bleed audit. Note: Demucs on CPU takes ~3–6 min for a full 5-minute song.
              </p>
              {activeJob?.kind === "separation.demucs" && (
                <div className="card" style={{ borderColor: "var(--accent)" }}>
                  <div className="progress-bar"><div style={{ width: `${Math.round((activeJob.progress || 0) * 100)}%` }} /></div>
                  <div className="muted">{activeJob.message} ({Math.round((activeJob.progress || 0) * 100)}%)</div>
                </div>
              )}
              {stemReport?.data?.quality && (
                <div className="card">
                  <div className="row">
                    <strong>Stem Quality Audit</strong>
                    <span className="badge ok">Reconstruction SNR: {stemReport.data.quality.reconstruction_snr_db} dB</span>
                    <span className="badge">RMSE: {stemReport.data.quality.reconstruction_rmse}</span>
                    <span className="badge">Runtime: {stemReport.duration_s}s</span>
                  </div>
                </div>
              )}
              {(activeProject?.versions || []).filter((v: any) => v.asset_kind === "stem").length === 0 ? (
                <p className="muted">{lang === "vi" ? "Chưa có stem nào được tách cho dự án này." : "No separated stems yet."}</p>
              ) : (
                (activeProject?.versions || []).filter((v: any) => v.asset_kind === "stem").map((st: any) => (
                  <div key={st.id} className="row" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", justifyContent: "space-between" }}>
                    <span><strong>{st.asset_name}</strong> <span className="muted">({st.label} — {Number(st.duration_s || 0).toFixed(1)}s)</span></span>
                    <div className="row">
                      <button className="btn primary" onClick={() => { setActiveVersion(st); seekAndPlay(0, true); }}>Solo Play</button>
                      {st.label === "stem:vocals" && (
                        <button className="btn" onClick={() => { setActiveVersion(st); setNav("vocal_doctor"); }}>
                          {lang === "vi" ? "Mở Bác sĩ Vocal" : "Open Vocal Doctor"}
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {nav === "comparison_lab" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.comparison_lab")}</h3>
                <button className="btn primary" disabled={!activeProject} onClick={handleCompare}>
                  {lang === "vi" ? "So sánh tất cả phiên bản" : "Compare All Versions"}
                </button>
              </div>
              {comparison && (
                <>
                  <p className="muted">{comparison.disclaimer}</p>
                  <table>
                    <thead><tr><th>Version</th><th>BPM / Key</th><th>LUFS (A/B Gain)</th><th>Theory Issues</th><th>Rating</th><th>Rank</th></tr></thead>
                    <tbody>
                      {(comparison.versions || []).map((v: any) => (
                        <tr key={v.version_id}>
                          <td><strong>{v.asset_name}</strong></td>
                          <td>{v.objective_technical_metrics.bpm ?? "—"} / {v.objective_technical_metrics.key ?? "—"}</td>
                          <td>{v.objective_technical_metrics.integrated_lufs ?? "—"} ({v.loudness_match_gain_db ?? 0} dB)</td>
                          <td>{v.music_theory_findings.technical_issue_count ?? "—"}</td>
                          <td>{v.user_preference_score.rating_0_to_5 ?? "—"}/5</td>
                          <td><strong>{v.weighted_decision_score ?? "—"}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          )}

          {nav === "suno_studio" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.suno_studio")}</h3>
                <div className="row">
                  <select value={sunoGenre} onChange={(e) => setSunoGenre(e.target.value)}>
                    <option value="vpop_ballad">V-Pop Ballad</option>
                    <option value="indie_pop">Indie Pop</option>
                    <option value="rnb_soul">R&amp;B / Soul</option>
                    <option value="lofi_chill">Lo-Fi Chill</option>
                    <option value="pop_rock">Pop Rock</option>
                    <option value="edm_future_bass">Future Bass</option>
                  </select>
                  <select value={sunoVocal} onChange={(e) => setSunoVocal(e.target.value)}>
                    <option value="female_warm">Female Warm</option>
                    <option value="male_emotional">Male Emotional</option>
                    <option value="duet">Duet</option>
                    <option value="instrumental">Instrumental</option>
                  </select>
                  <button className="btn primary" onClick={handleBuildSuno}>Build Prompt &amp; Plan</button>
                </div>
              </div>
              {sunoBuilt && (
                <div className="card">
                  <strong>Style Prompt:</strong>
                  <div style={{ margin: "6px 0", fontFamily: "monospace" }}>{sunoBuilt.style_prompt}</div>
                  <strong>Negative:</strong> <span className="muted">{sunoBuilt.negative_prompt}</span>
                  <div className="muted" style={{ marginTop: 6, fontSize: 11.5 }}>{sunoBuilt.caveat}</div>
                </div>
              )}
              {sunoPlan && (
                <div className="card">
                  <strong>Grounded Regeneration Plan ({sunoPlan.overall_recommendation})</strong>
                  {(sunoPlan.proposals || []).map((p: any, i: number) => (
                    <div key={i} style={{ marginTop: 8, paddingTop: 6, borderTop: "1px solid var(--border)" }}>
                      <strong>{p.where}</strong> — <span className="badge warn">{p.impact}</span>
                      <div className="muted">{p.evidence}</div>
                      <div>Repair: {p.direct_repair}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {nav === "vietnamese_vocal" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.vietnamese_vocal")}</h3>
                <button className="btn primary" disabled={!activeProject} onClick={handleViAudit}>
                  {lang === "vi" ? "Phân tích Âm tiết & Thanh điệu" : "Analyze Vietnamese Lyrics"}
                </button>
              </div>
              <textarea
                value={viLyrics}
                onChange={(e) => setViLyrics(e.target.value)}
                rows={4}
                style={{ width: "100%", background: "var(--bg)", color: "var(--text)", border: "1px solid var(--border)", borderRadius: 6, padding: 8 }}
              />
              {viReport && (
                <div style={{ marginTop: 10 }}>
                  <div className="row">
                    <span className="badge">Syllables: {viReport.syllable_count}</span>
                    {Object.entries(viReport.tone_distribution || {}).map(([k, v]) => (
                      <span key={k} className="badge">{k}: {String(v)}</span>
                    ))}
                  </div>
                  {(viReport.tone_melody_risks || []).map((r: any, i: number) => (
                    <div key={i} className="card" style={{ marginTop: 8, borderColor: "var(--warn)" }}>
                      <strong>{r.syllable} ({r.tone})</strong> — <span className="badge warn">{r.category}</span>
                      <div>{r.explanation}</div>
                    </div>
                  ))}
                  <div className="muted" style={{ marginTop: 8, fontSize: 11.5 }}>{(viReport.limitations || []).join(" ")}</div>
                </div>
              )}
            </div>
          )}

          {nav === "audio_editor" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.audio_editor")} &amp; REAPER</h3>
                <button className="btn" disabled={!activeProject} onClick={handleExportReaper}>
                  Export REAPER (.rpp) + Markers
                </button>
              </div>
              {reaperMsg && <div style={{ color: "var(--ok)", marginBottom: 8 }}>{reaperMsg}</div>}
              {waveform && (
                <WaveformView waveform={waveform} curTime={curTime} duration={duration || activeVersion?.duration_s || 1} onSeek={(s) => seekAndPlay(s, false)} />
              )}
              <div className="row" style={{ marginTop: 12 }}>
                <label>Start (s): <input type="number" step="0.5" value={trimStart} onChange={(e) => setTrimStart(Number(e.target.value))} style={{ width: 80 }} /></label>
                <label>End (s): <input type="number" step="0.5" value={trimEnd} onChange={(e) => setTrimEnd(Number(e.target.value))} style={{ width: 80 }} /></label>
                <button className="btn primary" disabled={!activeProject || !activeVersion} onClick={handleApplyTrimEdit}>
                  Non-Destructive Trim + Fade + Normalize
                </button>
              </div>
            </div>
          )}

          {(nav === "mixing" || nav === "mastering") && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr(`nav.${nav}`)} (Permissive SciPy/NumPy DSP)</h3>
                <div className="row">
                  <select value={masterPreset} onChange={(e) => setMasterPreset(e.target.value)}>
                    <option value="streaming_balanced_-14">Streaming Balanced (-14 LUFS)</option>
                    <option value="ballad_dynamic_-16">Ballad Dynamic (-16 LUFS)</option>
                    <option value="vocal_clean_mix">Vocal Clean Mix</option>
                  </select>
                  <button className="btn primary" disabled={!activeProject || !activeVersion} onClick={handleRenderMaster}>
                    Render Non-Destructive
                  </button>
                </div>
              </div>
              {dspReport && (
                <div className="grid-2">
                  <div className="card">
                    <strong>Before</strong>
                    <div>LUFS: {dspReport.before?.integrated_lufs} | True Peak: {dspReport.before?.true_peak_dbtp} dBTP</div>
                    <div className="muted">Clip: {dspReport.before?.clipped_samples} | Stereo: {dspReport.before?.stereo_correlation}</div>
                  </div>
                  <div className="card" style={{ borderColor: "var(--ok)" }}>
                    <strong>After (Derived Version)</strong>
                    <div>LUFS: {dspReport.after?.integrated_lufs} | True Peak: {dspReport.after?.true_peak_dbtp} dBTP</div>
                    <div className="muted">Clip: {dspReport.after?.clipped_samples} | Stereo: {dspReport.after?.stereo_correlation}</div>
                  </div>
                </div>
              )}
            </div>
          )}

          {nav === "composer" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.composer")} (MIDI + MusicXML + Preview)</h3>
                <button className="btn primary" disabled={!activeProject} onClick={handleCompose}>
                  {lang === "vi" ? "Tạo ý tưởng MIDI & MusicXML" : "Generate MIDI & MusicXML"}
                </button>
              </div>
              {composeResult && (
                <div className="card">
                  <div><strong>{composeResult.tonic} {composeResult.scale}</strong> @ {composeResult.bpm} BPM — {composeResult.bars} bars, {composeResult.melody_notes} melody notes</div>
                  <div className="muted" style={{ marginTop: 4 }}>MIDI: {composeResult.midi_filename} | MusicXML: {composeResult.musicxml_filename}</div>
                </div>
              )}
            </div>
          )}

          {nav === "music_lab" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.music_lab")} (DNA-to-MIDI &amp; Euclidean Rhythm)</h3>
                <button className="btn primary" disabled={!activeProject} onClick={handleMusicLab}>Generate Lab MIDI</button>
              </div>
              <div className="row" style={{ marginBottom: 10 }}>
                <label>DNA Sequence: <input value={dnaSeq} onChange={(e) => setDnaSeq(e.target.value)} style={{ minWidth: 260 }} /></label>
              </div>
              {labResult && (
                <div className="card">
                  <div><strong>DNA-to-MIDI:</strong> {labResult.dna.filename} ({labResult.dna.notes} notes from {labResult.dna.bases} bases)</div>
                  <div style={{ marginTop: 6 }}><strong>Euclidean E(5,8):</strong> <code>{labResult.euc.notation}</code></div>
                </div>
              )}
            </div>
          )}

          {nav === "engine_manager" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>{tr("nav.engine_manager")}</h3>
                <button className="btn primary" onClick={handleDiagnoseEngines}>{tr("action.diagnose_engines")}</button>
              </div>
              <table>
                <thead><tr><th>Engine</th><th>Env</th><th>Code / Weight License</th><th>Health</th><th>Enabled</th></tr></thead>
                <tbody>
                  {engines.map((e) => (
                    <tr key={e.engine_id}>
                      <td>
                        <strong>{e.name}</strong>
                        <div className="muted">{e.engine_id} v{e.version}</div>
                        {e.license_warning && <div style={{ color: "var(--warn)", fontSize: 11 }}>{e.license_warning}</div>}
                      </td>
                      <td><code>{e.runtime_env}</code></td>
                      <td>{e.code_license}<div className="muted">Weights: {e.model_weight_license}</div></td>
                      <td>
                        <span className={`badge ${e.health_status === "healthy" ? "ok" : e.health_status === "unavailable" ? "err" : "warn"}`}>
                          {e.health_status}
                        </span>
                        <div className="muted" style={{ fontSize: 11 }}>{e.health_detail}</div>
                      </td>
                      <td>
                        <input type="checkbox" checked={!!e.enabled} onChange={(ev) => handleToggleEngine(e.engine_id, ev.target.checked)} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {nav === "settings" && settings && (
            <>
              <div className="card">
                <h3 style={{ marginTop: 0 }}>{tr("nav.settings")}</h3>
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
                  <label>
                    <input type="checkbox" checked={!!settings.allow_cloud_upload_audio}
                      onChange={(e) => handleSaveSetting({ allow_cloud_upload_audio: e.target.checked })} /> Allow Cloud Audio Upload (Default: Off)
                  </label>
                  <label>
                    <input type="checkbox" checked={!!settings.allow_cloud_upload_lyrics}
                      onChange={(e) => handleSaveSetting({ allow_cloud_upload_lyrics: e.target.checked })} /> Allow Cloud AI / Lyrics (Bật để dùng Cloud LLM)
                  </label>
                </div>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>
                  {lang === "vi" ? "Nhà cung cấp Model AI (AI Providers)" : "AI Model Providers"}
                </h3>
                {providerMsg && <div style={{ color: "var(--ok)", marginBottom: 8 }}>{providerMsg}</div>}
                <div className="grid-2" style={{ marginBottom: 10 }}>
                  <label>Provider<br />
                    <select value={selectedProvider} onChange={(e) => handleSelectProvider(e.target.value)} style={{ width: "100%" }}>
                      {aiProviders.map((p) => (
                        <option key={p.id} value={p.id}>{p.name} {maskedKeys[p.id] ? "✓" : ""}</option>
                      ))}
                    </select>
                  </label>
                  <label>Model ID<br />
                    <input value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)} style={{ width: "100%" }} placeholder="e.g. gpt-4o-mini, gemini-2.0-flash, deepseek-chat" />
                  </label>
                  <label>Base Endpoint URL<br />
                    <input value={selectedEndpoint} onChange={(e) => setSelectedEndpoint(e.target.value)} style={{ width: "100%" }} placeholder="https://api.openai.com/v1" />
                  </label>
                  <label>API Key {maskedKeys[selectedProvider] ? <span className="badge ok">Saved: {maskedKeys[selectedProvider]}</span> : ""}<br />
                    <input type="password" value={apiKeyInput} onChange={(e) => setApiKeyInput(e.target.value)} style={{ width: "100%" }} placeholder="Nhập API key mới (lưu riêng trong secrets.json)" />
                  </label>
                </div>
                <div className="row">
                  <button className="btn primary" onClick={handleSaveProviderConfig}>
                    {lang === "vi" ? "Lưu cấu hình AI" : "Save AI Config"}
                  </button>
                  <button className="btn" onClick={handleTestProvider}>
                    {lang === "vi" ? "Kiểm tra kết nối" : "Test Connection"}
                  </button>
                </div>
              </div>

              <div className="card">
                <h4 style={{ marginTop: 0 }}>
                  {lang === "vi" ? "+ Thêm nhà cung cấp AI tùy chỉnh (OpenAI-compatible / Ollama / Anthropic / Gemini)" : "+ Add Custom AI Provider"}
                </h4>
                <div className="grid-2" style={{ marginBottom: 10 }}>
                  <label>ID (ví dụ: together, siliconflow, vllm)<br />
                    <input value={customProv.id} onChange={(e) => setCustomProv({ ...customProv, id: e.target.value })} style={{ width: "100%" }} placeholder="together" />
                  </label>
                  <label>Tên hiển thị<br />
                    <input value={customProv.name} onChange={(e) => setCustomProv({ ...customProv, name: e.target.value })} style={{ width: "100%" }} placeholder="Together AI" />
                  </label>
                  <label>API Format<br />
                    <select value={customProv.kind} onChange={(e) => setCustomProv({ ...customProv, kind: e.target.value })} style={{ width: "100%" }}>
                      <option value="openai_compatible">OpenAI-Compatible (/chat/completions)</option>
                      <option value="ollama">Ollama (/api/chat)</option>
                      <option value="anthropic">Anthropic (/messages)</option>
                      <option value="gemini">Google Gemini</option>
                    </select>
                  </label>
                  <label>Base URL<br />
                    <input value={customProv.endpoint} onChange={(e) => setCustomProv({ ...customProv, endpoint: e.target.value })} style={{ width: "100%" }} placeholder="https://api.together.xyz/v1" />
                  </label>
                  <label>Default Model<br />
                    <input value={customProv.default_model} onChange={(e) => setCustomProv({ ...customProv, default_model: e.target.value })} style={{ width: "100%" }} placeholder="meta-llama/Llama-3.3-70B-Instruct-Turbo" />
                  </label>
                  <label>API Key (tùy chọn)<br />
                    <input type="password" value={customProv.api_key} onChange={(e) => setCustomProv({ ...customProv, api_key: e.target.value })} style={{ width: "100%" }} />
                  </label>
                </div>
                <button className="btn primary" onClick={handleAddCustomProvider}>
                  {lang === "vi" ? "Thêm nhà cung cấp" : "Add Provider"}
                </button>
                {aiProviders.filter((p) => p.custom).length > 0 && (
                  <div style={{ marginTop: 12 }}>
                    {aiProviders.filter((p) => p.custom).map((cp) => (
                      <div key={cp.id} className="row" style={{ justifyContent: "space-between", padding: "5px 0", borderTop: "1px solid var(--border)" }}>
                        <span><strong>{cp.name}</strong> <span className="muted">({cp.id} — {cp.default_endpoint})</span></span>
                        <button className="btn" onClick={() => handleDeleteCustomProvider(cp.id)}>Remove</button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}

          {!IMPLEMENTED.has(nav) && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>{tr(`nav.${nav}`, nav)} — <span className="badge warn">{tr("status.planned")}</span></h3>
              <p className="muted">
                {lang === "vi"
                  ? "Module này chưa triển khai ở Phase 1 (được đánh dấu Planned trung thực, không hiển thị dữ liệu giả). Xem MASTER_PLAN.md để theo dõi lộ trình."
                  : "This module is not yet implemented in Phase 1 (honestly marked Planned with zero fake data). See MASTER_PLAN.md for the roadmap."}
              </p>
            </div>
          )}
        </main>

        {/* RIGHT SIDEBAR: AI PRODUCER CHAT */}
        <aside className="rightbar">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
            <h4 style={{ margin: 0 }}>{tr("agent.title")}</h4>
            <div className="row" style={{ gap: 4 }}>
              <button className="btn" style={{ padding: "2px 6px", fontSize: 11 }} onClick={handleClearChat} disabled={!chatMessages.length} title="Clear chat">
                Clear
              </button>
              <button className="btn" style={{ padding: "2px 6px", fontSize: 11 }} onClick={() => setNav("settings")}>
                + Model
              </button>
            </div>
          </div>

          <div className="row" style={{ gap: 4, marginBottom: 4 }}>
            <select value={selectedProvider} onChange={(e) => handleSelectProvider(e.target.value)} style={{ flex: 1, minWidth: 0, fontSize: 11.5, padding: "4px 6px" }}>
              {aiProviders.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <select value={agentMode} onChange={(e) => setAgentMode(e.target.value as any)} style={{ width: 90, fontSize: 11.5, padding: "4px 6px" }}>
              <option value="advisor">ADVISOR</option>
              <option value="copilot">COPILOT</option>
              <option value="autopilot">AUTOPILOT</option>
            </select>
          </div>
          <input value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)} style={{ width: "100%", fontSize: 11.5, padding: "4px 6px" }} placeholder="Model ID" />

          {/* Multi-turn Chat Feed */}
          <div className="chat-feed">
            {!activeProject ? (
              <div className="muted" style={{ fontSize: 12, padding: 6 }}>
                {lang === "vi" ? "Mở một dự án để trò chuyện với AI Producer dựa trên dữ liệu đo thực tế." : "Open a project to chat with AI Producer grounded in real audio data."}
              </div>
            ) : chatMessages.length === 0 ? (
              <div className="muted" style={{ fontSize: 12, padding: 6 }}>
                {lang === "vi"
                  ? `Xin chào! Tôi đã sẵn sàng đọc dữ liệu phân tích của "${activeProject.name}". Hãy chọn câu hỏi nhanh bên dưới hoặc nhắn bất cứ điều gì về bài hát.`
                  : `Ready to discuss measured audio data for "${activeProject.name}". Pick a quick prompt below or ask anything.`}
              </div>
            ) : (
              chatMessages.map((m) => (
                <div key={m.id} className={`chat-bubble ${m.role}`}>
                  {m.role === "assistant" && m.model && (
                    <div style={{ fontSize: 10, opacity: 0.65, marginBottom: 3 }}>{m.provider} • {m.model}</div>
                  )}
                  {m.content}
                </div>
              ))
            )}
            {chatSending && <div className="chat-bubble assistant muted">Đang suy nghĩ...</div>}
            <div ref={chatEndRef} />
          </div>

          {/* Quick Prompt Chips */}
          {activeProject && (
            <div className="chat-chips">
              {[
                lang === "vi" ? "Tóm tắt bài hát" : "Summarize track",
                lang === "vi" ? "Giải thích lỗi nhạc lý" : "Explain theory issues",
                lang === "vi" ? "Kiểm tra vocal" : "Check vocal",
                lang === "vi" ? "Gợi ý prompt Suno" : "Suno prompt hints",
              ].map((chip) => (
                <button key={chip} className="chat-chip" disabled={chatSending} onClick={() => handleSendChat(chip)}>
                  {chip}
                </button>
              ))}
            </div>
          )}

          {/* Chat Composer */}
          <div className="row" style={{ gap: 4 }}>
            <input
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSendChat(); } }}
              placeholder={lang === "vi" ? "Hỏi AI Producer về bài hát..." : "Ask AI Producer about this track..."}
              disabled={!activeProject || chatSending}
              style={{ flex: 1, minWidth: 0 }}
            />
            <button className="btn primary" disabled={!activeProject || !chatInput.trim() || chatSending} onClick={() => handleSendChat()}>
              {lang === "vi" ? "Gửi" : "Send"}
            </button>
          </div>

          {/* Compact Recent Jobs */}
          {jobs.length > 0 && (
            <div style={{ marginTop: 8, paddingTop: 6, borderTop: "1px solid var(--border)", fontSize: 11 }}>
              <div className="muted" style={{ marginBottom: 3 }}>Recent Jobs ({jobs.length})</div>
              {jobs.slice(0, 3).map((j) => (
                <div key={j.id} style={{ display: "flex", justifyContent: "space-between", marginTop: 2 }}>
                  <code>{j.kind}</code>
                  <span className={`badge ${j.status === "succeeded" ? "ok" : j.status === "failed" ? "err" : "warn"}`}>{j.status}</span>
                </div>
              ))}
            </div>
          )}
        </aside>
      </div>

      {/* BOTTOM TRANSPORT */}
      <footer className="transport">
        <audio
          ref={audioRef}
          src={audioSrc}
          loop={loop}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onTimeUpdate={(e) => setCurTime(e.currentTarget.currentTime)}
          onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
        />
        <button className="btn primary" disabled={!audioSrc} onClick={() => (playing ? audioRef.current?.pause() : audioRef.current?.play())}>
          {playing ? "Pause" : "Play"}
        </button>
        <button className="btn" disabled={!audioSrc} onClick={() => { if (audioRef.current) { audioRef.current.pause(); audioRef.current.currentTime = 0; } }}>
          Stop
        </button>
        <button className={`btn ${loop ? "primary" : ""}`} disabled={!audioSrc} onClick={() => setLoop(!loop)}>
          Loop
        </button>
        {activeVersion && (
          <span className="badge ok" style={{ maxWidth: 220, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={`${activeVersion.asset_name} (${activeVersion.label})`}>
            {activeVersion.label || activeVersion.asset_name}
          </span>
        )}
        <span className="muted" style={{ minWidth: 90 }}>
          {curTime.toFixed(1)}s / {duration.toFixed(1)}s
        </span>
        <input
          type="range"
          min={0}
          max={duration || 1}
          step={0.1}
          value={curTime}
          disabled={!audioSrc}
          onChange={(e) => { if (audioRef.current) audioRef.current.currentTime = Number(e.target.value); }}
          style={{ flex: 1 }}
        />
        <span className="muted">Vol</span>
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={volume}
          onChange={(e) => {
            const v = Number(e.target.value);
            setVolume(v);
            if (audioRef.current) audioRef.current.volume = v;
          }}
          style={{ width: 80 }}
        />
      </footer>
    </div>
  );
}
