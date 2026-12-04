"""AI Producer Agent — Observe -> Plan -> Execute -> Verify -> Report loop.

Modes:
  * ADVISOR:   read_only only (observes analyses & advises, never mutates or launches heavy jobs)
  * COPILOT:   read_only + compute_local (plans & runs safe local analyses, requests approval for edits)
  * AUTOPILOT: read_only + compute_local + modify_project (never destructive or unapproved cloud upload)
"""

from __future__ import annotations

from typing import Any

from ai.providers.base import CustomProviderStore, ProviderConfig, complete_text, is_local_provider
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
