"""AI Producer Agent — Observe -> Plan -> Execute -> Verify -> Report loop.

Modes:
  * ADVISOR:   read_only only (observes analyses & advises, never mutates or launches heavy jobs)
  * COPILOT:   read_only + compute_local (plans & runs safe local analyses, requests approval for edits)
  * AUTOPILOT: read_only + compute_local + modify_project (never destructive or unapproved cloud upload)
"""

from __future__ import annotations

from typing import Any

from ai.providers.base import CustomProviderStore, ProviderConfig, complete_chat, complete_text, is_local_provider
from ai.providers.secrets import SecretStore
from ai.tools.registry import AIToolRegistry
from backend.project_manager.manager import Project
from engines.comparison import compare_project_versions
from integrations.suno import build_regeneration_plan

MODE_PERMISSIONS: dict[str, set[str]] = {
    "advisor": {"read_only"},
    "copilot": {"read_only", "compute_local"},
    "autopilot": {"read_only", "compute_local", "modify_project"},
}


def run_producer_agent(
    project: Project,
    goal: str,
    mode: str = "advisor",
    version_id: str | None = None,
    provider_cfg: ProviderConfig | None = None,
    secrets: SecretStore | None = None,
    tools: AIToolRegistry | None = None,
    allow_cloud: bool = False,
    custom_store: CustomProviderStore | None = None,
) -> dict[str, Any]:
    """Execute Observe -> Plan -> Execute -> Verify -> Report grounded in real project evidence."""
    mode = mode.lower()
    if mode not in MODE_PERMISSIONS:
        raise ValueError(f"Invalid agent mode: {mode}")
    allowed = MODE_PERMISSIONS[mode]
    cfg = provider_cfg or ProviderConfig(provider="local_offline")
    sec = secrets or SecretStore()

    if not is_local_provider(cfg.provider, cfg.endpoint, custom_store) and not allow_cloud:
        raise PermissionError("Cloud LLM provider blocked because cloud opt-in is disabled.")

    # 1. OBSERVE
    versions = project.list_versions()
    target_v = next((v for v in versions if v["id"] == version_id), versions[0] if versions else None)
    mi = project.latest_analysis(target_v["id"], "music_intelligence") if target_v else None
    th = project.latest_analysis(target_v["id"], "music_theory") if target_v else None
    voc = project.latest_analysis(target_v["id"], "vocal") if target_v else None
    observation = {
        "project_name": project.name,
        "version_count": len(versions),
        "target_version": target_v["asset_name"] if target_v else None,
        "has_music_intelligence": mi is not None,
        "has_music_theory": th is not None,
        "has_vocal": voc is not None,
    }

    # 2. PLAN
    plan: list[dict[str, Any]] = []
    if len(versions) >= 2:
        plan.append({"step": "compare_versions", "permission": "read_only", "reason": "Rank and compare all imported versions"})
    if target_v and (mi or th or voc):
        plan.append({"step": "build_regeneration_plan", "permission": "read_only", "reason": "Derive grounded repair & Suno prompt improvements"})
    if target_v and not mi:
        plan.append({"step": "analyze_audio", "permission": "compute_local", "reason": "Missing Music Intelligence baseline"})

    # 3. EXECUTE (strictly respecting permission boundaries)
    executed: list[dict[str, Any]] = []
    pending_approval: list[dict[str, Any]] = []
    comparison = None
    regen_plan = None

    for item in plan:
        step = item["step"]
        if item["permission"] not in allowed:
            pending_approval.append(item)
            continue
        if step == "compare_versions":
            comparison = compare_project_versions(project)
            executed.append({"step": step, "status": "ok", "versions_compared": len(comparison["versions"])})
        elif step == "build_regeneration_plan":
            regen_plan = build_regeneration_plan(
                mi_data=(mi or {}).get("data"),
                theory_data=(th or {}).get("data"),
                vocal_data=(voc or {}).get("data"),
            )
            executed.append({"step": step, "status": "ok", "issue_count": regen_plan["issue_count"]})
        elif step == "analyze_audio" and tools:
            out = tools.execute("analyze_audio", {"project_id": project.id, "audio_version_id": target_v["id"]}, allowed)
            executed.append({"step": step, "status": "submitted", "job_id": out.get("id")})

    # 4. VERIFY & 5. REPORT
    evidence_lines: list[str] = []
    if mi:
        d = mi["data"]
        evidence_lines.append(
            f"BPM: {d.get('tempo', {}).get('global_bpm')} | Key: {d.get('key', {}).get('tonic')} {d.get('key', {}).get('mode')} | "
            f"LUFS: {d.get('loudness', {}).get('integrated_lufs')}"
        )
    if th:
        s = th["data"].get("summary", {})
        evidence_lines.append(f"Theory Doctor: {s.get('technical_issue_count', 0)} technical issue(s), {s.get('by_category', {}).get('intentional_musical_tension', 0)} intentional tension note(s).")
    if voc:
        evidence_lines.append(f"Vocal Doctor: {len(voc['data'].get('pitch_issues') or [])} pitch issue(s), range {voc['data'].get('vocal_range')}.")

    llm_summary = None
    usage = {"total_tokens": 0}
    if cfg.provider != "local_offline":
        sys_p = "You are AMS V2 AI Producer. Base advice strictly on the measured audio evidence provided. Never fabricate metrics."
        usr_p = f"Goal: {goal}\nEvidence:\n" + "\n".join(evidence_lines or ["No analyses yet."])
        resp = complete_text(cfg, sys_p, usr_p, sec, custom_store=custom_store)
        llm_summary = resp.get("text")
        usage = resp.get("usage") or {}

    if not llm_summary:
        if not target_v:
            llm_summary = "Chưa có file âm thanh nào trong dự án. Hãy nhập ít nhất một phiên bản bài hát trước khi phân tích."
        elif not evidence_lines:
            llm_summary = f"Đã quan sát phiên bản '{target_v['asset_name']}' nhưng chưa có kết quả phân tích. Hãy chạy Music Intelligence & Theory Doctor."
        else:
            rec = regen_plan["overall_recommendation"] if regen_plan else "review"
            llm_summary = (
                f"[Local Advisor — {mode.upper()}] Mục tiêu: {goal}\n"
                + "\n".join(f"• {ln}" for ln in evidence_lines)
                + f"\n• Đề xuất tổng thể: {rec}."
            )

    return {
        "mode": mode,
        "provider": cfg.provider,
        "goal": goal,
        "observe": observation,
        "plan": plan,
        "executed": executed,
        "pending_approval": pending_approval,
        "comparison": comparison,
        "regeneration_plan": regen_plan,
        "report": llm_summary,
        "usage": usage,
    }


def _fmt_time(sec: float) -> str:
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}:{s:04.1f}"


def _build_evidence_context(project: Project, version_id: str | None) -> tuple[str, dict[str, Any]]:
    versions = project.list_versions()
    target = next((v for v in versions if v["id"] == version_id), versions[0] if versions else None)
    if not target:
        return "Dự án chưa có file âm thanh nào.", {"has_audio": False}

    mi = project.latest_analysis(target["id"], "music_intelligence")
    th = project.latest_analysis(target["id"], "music_theory")
    voc = project.latest_analysis(target["id"], "vocal")
    # Also look for vocal analysis on separated vocals stem if available
    voc_stem = next((v for v in versions if v.get("label") == "stem:vocals"), None)
    voc_stem_an = project.latest_analysis(voc_stem["id"], "vocal") if voc_stem else None
    best_voc = voc_stem_an or voc

    lines = [
        f"Project: {project.name} | Track: {target['asset_name']} ({target['label']}, {target['duration_s']:.1f}s, {target['sample_rate']} Hz)",
        f"Total versions/stems in project: {len(versions)}",
    ]
    if mi:
        d = mi["data"]
        loud = d.get("loudness") or {}
        lines.append(
            f"- Music Intelligence: BPM={d.get('tempo', {}).get('global_bpm')} (stability={d.get('tempo', {}).get('stability')}), "
            f"Key={d.get('key', {}).get('tonic')} {d.get('key', {}).get('mode')} (conf={d.get('key', {}).get('confidence')}), "
            f"LUFS={loud.get('integrated_lufs')}, Peak={loud.get('sample_peak_dbfs')} dBFS, Clip={loud.get('clipped_samples')}, "
            f"Stereo={loud.get('stereo_correlation')}, Chords={len(d.get('chords') or [])}."
        )
    if th:
        td = th["data"]
        s = td.get("summary") or {}
        issues = [f for f in (td.get("findings") or []) if f.get("category") in ("confirmed_technical_issue", "likely_issue")]
        lines.append(
            f"- Music Theory Doctor: {s.get('technical_issue_count', 0)} technical issues, "
            f"{(s.get('by_category') or {}).get('intentional_musical_tension', 0)} intentional tension notes (not errors)."
        )
        for f in issues[:6]:
            lines.append(f"  * [{_fmt_time(f['start'])}–{_fmt_time(f['end'])}] {f['title']} — {f['explanation']}")
    if best_voc:
        vd = best_voc["data"]
        vr = vd.get("vocal_range") or {}
        vib = vd.get("vibrato") or {}
        p_issues = vd.get("pitch_issues") or []
        src_note = "isolated vocals stem" if best_voc is voc_stem_an else "full mix"
        lines.append(
            f"- Vocal Doctor ({src_note}): Range={vr.get('min_note')}–{vr.get('max_note')}, "
            f"Vibrato={vib.get('mean_rate_hz')} Hz (±{vib.get('mean_extent_cents')}c), "
            f"Sibilance={vd.get('sibilance_ratio')}, Pitch issues={len(p_issues)}."
        )
        for pi in p_issues[:5]:
            lines.append(f"  * [{_fmt_time(pi['start'])}–{_fmt_time(pi['end'])}] {pi['note_name']} ({pi['cents_offset']:+.0f}c {pi['direction']})")

    regen = build_regeneration_plan(
        mi_data=(mi or {}).get("data"),
        theory_data=(th or {}).get("data"),
        vocal_data=(best_voc or {}).get("data"),
    )
    if regen["improved_style_prompt"]:
        lines.append(f"- Suggested Suno prompt hints: {regen['improved_style_prompt']}")

    return "\n".join(lines), {"has_audio": True, "mi": mi, "th": th, "voc": best_voc, "regen": regen}


def _offline_chat_reply(message: str, ctx_text: str, raw: dict[str, Any]) -> str:
    q = message.lower()
    if not raw.get("has_audio"):
        return "Dự án hiện chưa có file âm thanh nào. Bạn hãy nhập nhạc ở tab **Thư viện Media** rồi chạy **Phân tích Âm nhạc** trước nhé."

    if any(k in q for k in ("suno", "prompt", "tạo lại", "regen")):
        rg = raw.get("regen") or {}
        return (
            f"Dựa trên dữ liệu đo thực tế ({rg.get('issue_count', 0)} điểm cần lưu ý, khuyến nghị: **{rg.get('overall_recommendation')}**):\n"
            f"• **Gợi ý bổ sung Style Prompt Suno:** `{rg.get('improved_style_prompt') or 'giữ nguyên cấu trúc hiện tại, âm thanh đã cân bằng'}`\n"
            f"• **Negative tags gợi ý:** `{', '.join(rg.get('suggested_negative_tags') or ['clipping distortion', 'muddy bass'])}`"
        )
    if any(k in q for k in ("nhạc lý", "hợp âm", "theory", "lỗi", "bass", "1:36")):
        th = raw.get("th")
        if not th:
            return "Chưa có kết quả **Bác sĩ Nhạc lý** cho phiên bản này. Bạn vào tab **Bác sĩ Nhạc lý** bấm **Kiểm định Nhạc lý** nhé."
        issues = [f for f in th["data"].get("findings", []) if f.get("category") in ("confirmed_technical_issue", "likely_issue")]
        if not issues:
            return "Bác sĩ Nhạc lý không phát hiện xung đột kỹ thuật nào đáng lo ngại (các nốt màu sắc/hợp âm mượn đều là tension hợp lệ)."
        bullets = "\n".join(f"• **{_fmt_time(f['start'])}–{_fmt_time(f['end'])}**: {f['title']} — {(f.get('repairs') or [{}])[0].get('description', '')}" for f in issues[:6])
        return f"Có **{len(issues)} điểm nhạc lý đáng nghe lại** (đã tách biệt với tension nghệ thuật):\n{bullets}"
    if any(k in q for k in ("vocal", "giọng", "cao độ", "hát", "phô", "vibrato")):
        voc = raw.get("voc")
        if not voc:
            return "Chưa có kết quả **Bác sĩ Vocal**. Bạn vào tab **Bác sĩ Vocal** (tốt nhất là chạy trên stem `vocals` sau khi tách) rồi hỏi lại tôi nhé!"
        vd = voc["data"]
        vr = vd.get("vocal_range") or {}
        vib = vd.get("vibrato") or {}
        pi = vd.get("pitch_issues") or []
        top = "\n".join(f"• **{_fmt_time(p['start'])}**: nốt {p['note_name']} lệch {p['cents_offset']:+.0f} cents ({p['direction']})" for p in pi[:5])
        return (
            f"**Chẩn đoán Vocal thực tế:**\n"
            f"• Dải giọng: **{vr.get('min_note')} – {vr.get('max_note')}** | Vibrato: **{vib.get('mean_rate_hz')} Hz** (±{vib.get('mean_extent_cents')}c) | Sibilance: `{vd.get('sibilance_ratio')}`\n"
            f"• Có **{len(pi)}** điểm lệch cao độ ≥25c:\n{top or '• Không có nốt nào lệch đáng kể.'}"
        )
    if any(k in q for k in ("master", "lufs", "to", "nhỏ", "clip", "mix")):
        mi = raw.get("mi")
        if not mi:
            return "Chưa có dữ liệu loudness. Hãy chạy **Phân tích Âm nhạc** trước."
        ld = mi["data"].get("loudness") or {}
        return (
            f"**Thông số Mix/Master đo thật:**\n"
            f"• Integrated LUFS: **{ld.get('integrated_lufs')} LUFS** (mục tiêu streaming phổ biến: `-14 LUFS`, ballad dynamic: `-16 LUFS`)\n"
            f"• Peak: **{ld.get('sample_peak_dbfs')} dBFS** | Clipping: **{ld.get('clipped_samples')}** | Stereo correlation: **{ld.get('stereo_correlation')}**\n"
            f"• Bạn có thể vào tab **Mastering AI** chọn preset phù hợp để render bản mới an toàn True Peak ≤ `-1.0 dBTP`."
        )

    return f"**Tóm tắt dữ liệu đo thật của dự án (Local Offline Advisor):**\n{ctx_text}\n\n*Mẹo: Bạn có thể hỏi cụ thể về 'lỗi nhạc lý', 'vocal', 'mastering', hoặc 'prompt Suno' — hoặc chọn OpenAI/Claude/Gemini/Ollama trong Cài đặt để trò chuyện tự do hơn.*"


def _parse_tool_calls(text: str) -> list[dict[str, Any]]:
    import json
    import re

    calls: list[dict[str, Any]] = []
    for m in re.finditer(r"```tool\s*(\{.*?\})\s*```", text, flags=re.DOTALL):
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict) and isinstance(obj.get("tool"), str):
                calls.append({"tool": obj["tool"], "args": obj.get("args") if isinstance(obj.get("args"), dict) else {}})
        except json.JSONDecodeError:
            continue
    return calls


def chat_with_producer(
    project: Project,
    user_message: str,
    mode: str = "advisor",
    version_id: str | None = None,
    provider_cfg: ProviderConfig | None = None,
    secrets: SecretStore | None = None,
    tools: AIToolRegistry | None = None,
    allow_cloud: bool = False,
    custom_store: CustomProviderStore | None = None,
) -> dict[str, Any]:
    """Multi-turn AI Producer chat persisted per project, grounded in real evidence, with permission-bounded tool execution."""
    msg = user_message.strip()
    if not msg:
        raise ValueError("Message must not be empty")
    mode = mode.lower()
    if mode not in MODE_PERMISSIONS:
        raise ValueError(f"Invalid agent mode: {mode}")
    allowed = MODE_PERMISSIONS[mode]
    cfg = provider_cfg or ProviderConfig(provider="local_offline")
    sec = secrets or SecretStore()

    if not is_local_provider(cfg.provider, cfg.endpoint, custom_store) and not allow_cloud:
        raise PermissionError("Cloud LLM provider blocked. Enable 'Allow Cloud AI / Lyrics' in Settings or switch to Local Offline / Ollama.")

    project.add_chat_message("user", msg, provider=cfg.provider, model=cfg.model)
    history = project.list_chat_messages(limit=24)
    ctx_text, raw = _build_evidence_context(project, version_id)

    versions = project.list_versions()
    target_v = next((v for v in versions if v["id"] == version_id), versions[0] if versions else None)
    target_vid = target_v["id"] if target_v else ""

    tool_guide = ""
    if tools and mode in ("copilot", "autopilot"):
        avail = [t for t in tools.list() if t["permission"] in allowed]
        if avail:
            tool_lines = "\n".join(f"- {t['name']} ({t['permission']}): {t['description']}" for t in avail)
            tool_guide = (
                f"\n\n=== ACTIVE MODE: {mode.upper()} — REAL TOOL EXECUTION ENABLED ===\n"
                "You CAN directly execute non-destructive audio tools in this app (originals are NEVER overwritten; "
                "all edits create a new derived version). When the user asks you to fix, master, analyze, or export, "
                "include one or more fenced ```tool JSON blocks in your reply:\n"
                "```tool\n{\"tool\": \"<tool_name>\", \"args\": {\"project_id\": \"" + project.id + "\", \"audio_version_id\": \"" + target_vid + "\"}}\n```\n"
                "Available tools in this mode:\n" + tool_lines + "\n"
                "For `repair_and_remix`, you may pass `args`: `{\"project_id\": \"...\", \"source_version_id\": \"...\", \"auto_from_analyses\": true, \"master_preset\": \"streaming_balanced_-14\", \"label\": \"AI_Autopilot_Repaired\"}`.\n"
                "For `master_audio`, pass `args`: `{\"project_id\": \"...\", \"audio_version_id\": \"...\", \"preset\": \"streaming_balanced_-14\"}`."
            )

    usage: dict[str, Any] = {"total_tokens": 0}
    if cfg.provider == "local_offline":
        reply_text = _offline_chat_reply(msg, ctx_text, raw)
    else:
        sys_prompt = (
            "You are the AI Producer Agent inside AI Music Studio V2 (AMS V2). "
            "Respond concisely in the same language as the user (Vietnamese by default). "
            "Base ALL technical advice strictly on the REAL measured audio evidence below. "
            "Never fabricate numbers, never equate intentional musical tension with errors, "
            "and always cite exact timestamps when mentioning issues.\n\n"
            f"=== MEASURED PROJECT EVIDENCE ===\n{ctx_text}{tool_guide}"
        )
        resp = complete_chat(cfg, sys_prompt, history, sec, custom_store=custom_store)
        reply_text = resp.get("text") or _offline_chat_reply(msg, ctx_text, raw)
        usage = resp.get("usage") or {}

    # Execute any allowlisted tool blocks emitted by the agent
    executed_tools: list[dict[str, Any]] = []
    if tools and mode in ("copilot", "autopilot"):
        for call in _parse_tool_calls(reply_text):
            tname = call["tool"]
            targs = {"project_id": project.id, "audio_version_id": target_vid, "source_version_id": target_vid, **call["args"]}
            try:
                res = tools.execute(tname, targs, allowed)
                executed_tools.append({"tool": tname, "status": "ok", "result": res})
            except Exception as exc:
                executed_tools.append({"tool": tname, "status": "error", "error": str(exc)})

    if executed_tools:
        summary_lines = ["\n\n---", "**[AMS V2 Autopilot — Kết quả thực thi công cụ thật]:**"]
        for ex in executed_tools:
            if ex["status"] == "ok":
                r = ex["result"]
                detail = r.get("summary") or r.get("filename") or r.get("id") or "Done"
                summary_lines.append(f"✅ `{ex['tool']}` → {detail}")
            else:
                summary_lines.append(f"❌ `{ex['tool']}` → {ex['error']}")
        reply_text = reply_text + "\n".join(summary_lines)

    saved_reply = project.add_chat_message("assistant", reply_text, provider=cfg.provider, model=cfg.model)
    return {
        "reply": saved_reply,
        "messages": project.list_chat_messages(limit=50),
        "mode": mode,
        "provider": cfg.provider,
        "model": cfg.model,
        "executed_tools": executed_tools,
        "refresh_project": any(e["status"] == "ok" for e in executed_tools),
        "usage": usage,
    }
