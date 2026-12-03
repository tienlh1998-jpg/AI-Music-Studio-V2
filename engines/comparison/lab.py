"""Reference & Comparison Lab — multi-version side-by-side analysis & loudness-matched A/B.

Strict Guardrails (AGENTS.md):
  * Separate Objective Technical Metrics, Music Theory Findings, User Preference Score,
    and Analysis Confidence.
  * Never present subjective ratings or heuristic ranks as objective artistic truth.
  * Never automatically delete or discard versions.
"""

from __future__ import annotations

from typing import Any

from backend.project_manager.manager import Project

DEFAULT_WEIGHTS = {
    "technical": 0.35,
    "theory": 0.35,
    "vocal": 0.15,
    "user_preference": 0.15,
}


def compare_project_versions(
    project: Project,
    version_ids: list[str] | None = None,
    weights: dict[str, float] | None = None,
    target_lufs: float = -14.0,
) -> dict[str, Any]:
    """Compare multiple audio versions in a project with loudness-match offsets & separated scores."""
    all_versions = project.list_versions()
    if version_ids:
        vmap = {v["id"]: v for v in all_versions}
        versions = [vmap[vid] for vid in version_ids if vid in vmap]
    else:
        versions = all_versions

    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    w_sum = sum(max(0.0, float(v)) for v in w.values()) or 1.0
    w = {k: max(0.0, float(v)) / w_sum for k, v in w.items()}

    rows: list[dict[str, Any]] = []
    lufs_values: list[float] = []

    for v in versions:
        vid = v["id"]
        mi = project.latest_analysis(vid, "music_intelligence")
        th = project.latest_analysis(vid, "music_theory")
        voc = project.latest_analysis(vid, "vocal")
        link = project.get_link(vid) or {}

        mi_d = (mi or {}).get("data") or {}
        th_d = (th or {}).get("data") or {}
        voc_d = (voc or {}).get("data") or {}
        loud = mi_d.get("loudness") or {}

        lufs = loud.get("integrated_lufs")
        if isinstance(lufs, (int, float)):
            lufs_values.append(float(lufs))

        # 1. Objective technical metrics
        clipped = loud.get("clipped_samples")
        stereo_corr = loud.get("stereo_correlation")
        tech_score = None
        if mi:
            s = 1.0
            if isinstance(clipped, int) and clipped > 10:
                s -= min(0.4, clipped / 5000.0)
            if isinstance(stereo_corr, (int, float)) and stereo_corr < 0.0:
                s -= 0.35
            if isinstance(lufs, (int, float)) and abs(lufs - target_lufs) > 6.0:
                s -= 0.15
            tech_score = round(max(0.0, s), 3)

        # 2. Music theory findings (only confirmed/likely technical issues penalize; intentional tension does NOT!)
        th_issues = (th_d.get("summary") or {}).get("technical_issue_count") if th else None
        th_score = round(max(0.0, 1.0 - 0.2 * int(th_issues)), 3) if th_issues is not None else None

        # 3. Vocal metrics
        voc_issues = len(voc_d.get("pitch_issues") or []) if voc else None
        voc_score = round(max(0.0, 1.0 - 0.15 * int(voc_issues)), 3) if voc_issues is not None else None

        # 4. User preference (strictly separate!)
        user_rating = link.get("user_rating")
        user_score = round(float(user_rating) / 5.0, 3) if isinstance(user_rating, (int, float)) else None

        # Weighted composite only over available components
        parts = [
            ("technical", tech_score),
            ("theory", th_score),
            ("vocal", voc_score),
            ("user_preference", user_score),
        ]
        avail = [(k, sc) for k, sc in parts if sc is not None]
        if avail:
            denom = sum(w[k] for k, _ in avail) or 1.0
            weighted_rank = round(sum(w[k] * sc for k, sc in avail) / denom, 3)
        else:
            weighted_rank = None

        rows.append({
            "version_id": vid,
            "asset_name": v["asset_name"],
            "label": v["label"],
            "duration_s": round(float(v["duration_s"]), 2),
            "objective_technical_metrics": {
                "bpm": (mi_d.get("tempo") or {}).get("global_bpm"),
                "key": f"{mi_d['key']['tonic']} {mi_d['key']['mode']}" if mi_d.get("key") else None,
                "chord_count": len(mi_d.get("chords") or []) if mi else None,
                "integrated_lufs": lufs,
                "sample_peak_dbfs": loud.get("sample_peak_dbfs"),
                "clipped_samples": clipped,
                "stereo_correlation": stereo_corr,
                "technical_health_index": tech_score,
            },
            "music_theory_findings": {
                "technical_issue_count": th_issues,
                "intentional_tension_count": ((th_d.get("summary") or {}).get("by_category") or {}).get("intentional_musical_tension"),
                "needs_review_count": ((th_d.get("summary") or {}).get("by_category") or {}).get("needs_human_review"),
                "cadence_count": len(th_d.get("cadences") or []) if th else None,
                "theory_compatibility_index": th_score,
            },
            "vocal_metrics": {
                "vocal_range": voc_d.get("vocal_range"),
                "pitch_issues_count": voc_issues,
                "pitch_stability_cents_std": voc_d.get("pitch_stability_cents_std"),
                "sibilance_ratio": voc_d.get("sibilance_ratio"),
                "vocal_stability_index": voc_score,
            },
            "user_preference_score": {
                "rating_0_to_5": user_rating,
                "notes": link.get("user_notes", ""),
                "normalized": user_score,
            },
            "analysis_confidence": {
                "tempo_confidence": (mi_d.get("tempo") or {}).get("confidence"),
                "key_confidence": (mi_d.get("key") or {}).get("confidence"),
                "has_music_intelligence": mi is not None,
                "has_music_theory": th is not None,
                "has_vocal": voc is not None,
            },
            "loudness_match_gain_db": None,  # filled below
            "weighted_decision_score": weighted_rank,
        })

    # Loudness-matched A/B gain offset (normalize playback to quietest track or target_lufs to avoid clipping)
    ref_lufs = min(lufs_values) if lufs_values else target_lufs
    for r in rows:
        lufs = r["objective_technical_metrics"]["integrated_lufs"]
        if isinstance(lufs, (int, float)):
            r["loudness_match_gain_db"] = round(ref_lufs - float(lufs), 2)

    ranked = sorted(rows, key=lambda r: (r["weighted_decision_score"] is not None, r["weighted_decision_score"] or -1.0), reverse=True)
    return {
        "project_id": project.id,
        "reference_lufs_for_ab": round(ref_lufs, 2),
        "weights": w,
        "versions": ranked,
        "disclaimer": (
            "Weighted decision score combines only measured metrics and user ratings; "
            "it is NOT an objective measure of artistic quality. Always audition loudness-matched A/B before deciding."
        ),
    }
