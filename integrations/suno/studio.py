"""Suno Production Studio — structured prompt builder & evidence-grounded regeneration planner.

Operates 100% locally via manual prompt copy + audio import workflow (no unauthorized Suno APIs).
Honestly states that Suno does not guarantee exact BPM, key, or note-level compliance.
"""

from __future__ import annotations

from typing import Any

GENRE_PRESETS: dict[str, str] = {
    "vpop_ballad": "Vietnamese pop ballad, emotional piano, warm acoustic guitar, lush strings, gentle drums",
    "indie_pop": "Dreamy indie pop, clean chorus electric guitar, warm analog bass, crisp live drums, intimate mix",
    "rnb_soul": "Modern R&B neo-soul, Rhodes electric piano, deep sub bass, tight rimshot groove, silky pads",
    "lofi_chill": "Lo-fi chillhop, dusty vinyl Rhodes chords, mellow jazz guitar, soft boom-bap drums",
    "pop_rock": "Anthemic pop rock, driving rhythm guitars, punchy bass, energetic live drum kit, wide chorus",
    "edm_future_bass": "Melodic future bass, supersaw synth chords, tight sidechain, punchy kick, bright vocal chops",
}

VOCAL_PRESETS: dict[str, str] = {
    "female_warm": "clear warm female vocal, natural vibrato, intimate close-mic phrasing",
    "male_emotional": "expressive tenor male vocal, controlled breathy verses, soaring chorus",
    "duet": "male and female vocal duet, alternating verses, harmonized chorus",
    "instrumental": "instrumental only, no vocals",
}


def build_suno_prompt(
    genre: str = "vpop_ballad",
    vocal_style: str = "female_warm",
    mood: str = "nostalgic, heartfelt",
    bpm: int | None = None,
    key: str | None = None,
    instruments: list[str] | None = None,
    negative_instructions: list[str] | None = None,
    structure: list[str] | None = None,
) -> dict[str, Any]:
    parts: list[str] = []
    parts.append(GENRE_PRESETS.get(genre, genre))
    parts.append(VOCAL_PRESETS.get(vocal_style, vocal_style))
    if mood:
        parts.append(mood)
    if bpm:
        parts.append(f"{bpm} BPM")
    if key:
        parts.append(f"key of {key}")
    if instruments:
        parts.append(", ".join(instruments))

    style_prompt = ", ".join(p.strip() for p in parts if p and p.strip())
    neg = ", ".join(negative_instructions or ["muddy bass", "harsh sibilance", "clipping distortion"])
    tags = structure or ["Intro", "Verse 1", "Pre-Chorus", "Chorus", "Verse 2", "Chorus", "Bridge", "Outro"]
    lyrics_skeleton = "\n\n".join(f"[{s}]\n..." for s in tags)

    return {
        "style_prompt": style_prompt,
        "negative_prompt": neg,
        "structure_tags": tags,
        "lyrics_skeleton": lyrics_skeleton,
        "caveat": (
            "Suno treats BPM, key, and chord hints as soft stylistic guidance and does not guarantee exact compliance. "
            "Always import the generated audio and verify with Music Intelligence & Theory Doctor."
        ),
    }


def build_regeneration_plan(
    mi_data: dict[str, Any] | None = None,
    theory_data: dict[str, Any] | None = None,
    vocal_data: dict[str, Any] | None = None,
    current_style_prompt: str = "",
) -> dict[str, Any]:
    """Generate grounded 7-point repair & Suno regeneration proposals from real analysis evidence."""
    proposals: list[dict[str, Any]] = []
    prompt_additions: list[str] = []
    neg_additions: list[str] = []

    mi = mi_data or {}
    th = theory_data or {}
    voc = vocal_data or {}

    # 1. Theory technical issues
    for f in (th.get("findings") or []):
        if f.get("category") in ("confirmed_technical_issue", "likely_issue"):
            proposals.append({
                "where": f"{f['start']}s–{f['end']}s" + (f" (Bar {f['bar']})" if f.get("bar") else ""),
                "evidence": f.get("explanation", ""),
                "possible_cause": f.get("rule_id"),
                "impact": f.get("severity", "medium"),
                "direct_repair": (f.get("repairs") or [{}])[0].get("description", "Edit note or bass in DAW/REAPER."),
                "improved_prompt_hint": (f.get("repairs") or [{}])[0].get("suno_suggestion") or "clear harmonic foundation",
                "recommended_scope": "section_inpaint" if (f["end"] - f["start"]) < 12.0 else "whole_song_regen",
            })
            if "bass" in str(f.get("rule_id")):
                prompt_additions.append("clean root-focused bassline, clear chord progression")
                neg_additions.append("dissonant bass")
            else:
                prompt_additions.append("clean consonant vocal melody")

    # 2. Loudness / clipping / stereo phase
    loud = mi.get("loudness") or {}
    if isinstance(loud.get("clipped_samples"), int) and loud["clipped_samples"] > 10:
        proposals.append({
            "where": "Full track",
            "evidence": f"Detected {loud['clipped_samples']} clipped samples (peak {loud.get('sample_peak_dbfs')} dBFS).",
            "possible_cause": "Over-compressed or hot AI master output",
            "impact": "high",
            "direct_repair": "Reduce gain (-1 to -2 dB) or regenerate with cleaner dynamic mix.",
            "improved_prompt_hint": "clean dynamic master, balanced headroom, no distortion",
            "recommended_scope": "whole_song_regen",
        })
        prompt_additions.append("clean dynamic mix, crisp mastering")
        neg_additions.append("clipping, overcompressed, harsh distortion")

    if isinstance(loud.get("stereo_correlation"), (int, float)) and loud["stereo_correlation"] < 0.0:
        proposals.append({
            "where": "Full track (Stereo field)",
            "evidence": f"Negative stereo correlation ({loud['stereo_correlation']}).",
            "possible_cause": "Phase-inverted stereo widening artifacts",
            "impact": "high",
            "direct_repair": "Check mono compatibility in Mixing Studio or narrow low frequencies to mono.",
            "improved_prompt_hint": "mono-compatible bass, centered vocal, natural stereo width",
            "recommended_scope": "whole_song_regen",
        })

    # 3. Vocal pitch & sibilance
    for pi in (voc.get("pitch_issues") or [])[:5]:
        proposals.append({
            "where": f"{pi['start']}s–{pi['end']}s ({pi['note_name']})",
            "evidence": f"Pitch offset {pi['cents_offset']:+.0f} cents ({pi['direction']}).",
            "possible_cause": "Vocal intonation drift in AI singing synthesis",
            "impact": pi.get("severity", "medium"),
            "direct_repair": pi.get("suggestion", "Apply gentle pitch correction on vocal stem."),
            "improved_prompt_hint": "accurate pitch, steady controlled vocal delivery",
            "recommended_scope": "section_inpaint",
        })
        prompt_additions.append("steady on-pitch vocal performance")

    if isinstance(voc.get("sibilance_ratio"), (int, float)) and voc["sibilance_ratio"] > 0.35:
        proposals.append({
            "where": "Vocal high frequencies (5–10 kHz)",
            "evidence": f"Elevated sibilance energy ratio ({voc['sibilance_ratio']}).",
            "possible_cause": "Harsh vocal top-end synthesis",
            "impact": "medium",
            "direct_repair": "Apply gentle de-esser around 6–8 kHz on vocal stem.",
            "improved_prompt_hint": "smooth warm vocal top-end",
            "recommended_scope": "direct_dsp_fix",
        })
        neg_additions.append("harsh sibilance")

    base = current_style_prompt.strip()
    dedup_add = sorted(set(prompt_additions))
    improved_prompt = ", ".join([p for p in [base, *dedup_add] if p])
    overall_scope = (
        "no_regen_needed" if not proposals
        else "whole_song_regen" if any(p["recommended_scope"] == "whole_song_regen" for p in proposals) or len(proposals) >= 4
        else "section_inpaint"
    )
    return {
        "overall_recommendation": overall_scope,
        "issue_count": len(proposals),
        "proposals": proposals,
        "improved_style_prompt": improved_prompt,
        "suggested_negative_tags": sorted(set(neg_additions)),
    }
