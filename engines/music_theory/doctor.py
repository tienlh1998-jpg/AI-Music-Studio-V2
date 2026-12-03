"""Music Theory Doctor — context-aware harmony, melody & bass auditor.

Strict Guardrails (AGENTS.md):
  * NEVER equate out-of-scale notes, chromatic passing tones, jazz tensions (7/9/11/13),
    syncopation, modal interchange, or modulation with "errors".
  * Always weigh genre, note duration, beat position, resolution, and input confidence.
  * Classify findings into the 6 UMDL FindingCategory buckets.
"""

from __future__ import annotations

from typing import Any

import music21

from backend.core.utils import new_id
from schemas.music import Evidence, Finding, FindingCategory, RepairProposal

ENGINE_ID = "theory.doctor_rules"
ENGINE_VERSION = "0.1.0"

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NAME_TO_PC = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
    "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}
MAJOR_SCALE = {0, 2, 4, 5, 7, 9, 11}
MINOR_SCALE = {0, 2, 3, 5, 7, 8, 10}


def _pc_name(pc: int) -> str:
    return NOTE_NAMES[pc % 12]


def _bar_beat_at(t: float, beats: list[dict[str, Any]]) -> tuple[int | None, float | None]:
    if not beats:
        return None, None
    best = min(beats, key=lambda b: abs(float(b["time"]) - t))
    return best.get("bar"), float(best.get("beat_in_bar")) if best.get("beat_in_bar") is not None else None


def _chord_at(t: float, chords: list[dict[str, Any]]) -> dict[str, Any] | None:
    for c in chords:
        if float(c["start"]) <= t < float(c["end"]):
            return c
    return None


def _analyze_roman(chords: list[dict[str, Any]], tonic: str, mode: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    k = music21.key.Key(tonic, mode if mode in ("major", "minor") else "major")
    tonic_pc = NAME_TO_PC.get(tonic, 0)
    scale_pcs = {(tonic_pc + i) % 12 for i in (MAJOR_SCALE if mode == "major" else MINOR_SCALE)}
    parallel_pcs = {(tonic_pc + i) % 12 for i in (MINOR_SCALE if mode == "major" else MAJOR_SCALE)}

    roman_list: list[dict[str, Any]] = []
    for c in chords:
        lab = c.get("label", "N")
        pcs = c.get("pitch_classes") or []
        if lab == "N" or not pcs:
            continue
        root_pc = NAME_TO_PC.get(c.get("root") or "", pcs[0] % 12)
        pitches = [music21.pitch.Pitch(60 + root_pc + ((int(pc) - root_pc) % 12)) for pc in pcs]
        rn = music21.roman.romanNumeralFromChord(music21.chord.Chord(pitches), k)
        fig = rn.figure
        diatonic = all((pc % 12) in scale_pcs for pc in pcs)
        borrowed = (not diatonic) and all((pc % 12) in parallel_pcs for pc in pcs)
        deg = rn.scaleDegree
        func = (
            "Tonic" if deg in (1, 3, 6)
            else "Subdominant" if deg in (2, 4)
            else "Dominant" if deg in (5, 7)
            else "Other"
        )
        roman_list.append({
            "start": c["start"],
            "end": c["end"],
            "label": lab,
            "roman": fig,
            "scale_degree": deg,
            "function": func,
            "diatonic": diatonic,
            "borrowed": borrowed,
            "confidence": c.get("confidence"),
        })

    # Cadence detection on consecutive roman chords
    cadences: list[dict[str, Any]] = []
    for prev, cur in zip(roman_list[:-1], roman_list[1:]):
        p_deg, c_deg = prev["scale_degree"], cur["scale_degree"]
        kind = None
        if p_deg == 5 and c_deg == 1:
            kind = "authentic"
        elif p_deg == 4 and c_deg == 1:
            kind = "plagal"
        elif p_deg == 5 and c_deg == 6:
            kind = "deceptive"
        elif c_deg == 5 and p_deg in (1, 2, 4):
            kind = "half"
        if kind:
            cadences.append({"time": cur["start"], "kind": kind, "chords": [prev["label"], cur["label"]],
                             "romans": [prev["roman"], cur["roman"]]})
    return roman_list, cadences


def audit_music_theory(
    mi_data: dict[str, Any],
    genre: str = "pop",
) -> dict[str, Any]:
    """Run context-aware Music Theory Doctor rules on Music Intelligence UMDL data."""
    key_info = mi_data.get("key") or {"tonic": "C", "mode": "major", "confidence": 0.5}
    tonic = key_info.get("tonic") or "C"
    mode = key_info.get("mode") or "major"
    key_conf = float(key_info.get("confidence") if key_info.get("confidence") is not None else 0.5)

    chords = mi_data.get("chords") or []
    beats = mi_data.get("beats") or []
    bpm = float((mi_data.get("tempo") or {}).get("global_bpm") or 120.0)
    spb = 60.0 / max(30.0, min(280.0, bpm))
    melody_notes = mi_data.get("melody_notes") or []
    bass_notes = mi_data.get("bass_notes") or []
    local_keys = mi_data.get("local_keys") or []

    roman_prog, cadences = _analyze_roman(chords, tonic, mode)
    findings: list[Finding] = []
    is_jazz = genre.lower() in ("jazz", "neo-soul", "rnb", "fusion")

    # 1. Borrowed chords / modal interchange -> explicitly marked INTENTIONAL (never error!)
    for r in roman_prog:
        if r["borrowed"]:
            bar, beat = _bar_beat_at(r["start"], beats)
            findings.append(Finding(
                id=new_id("fd_"),
                rule_id="harmony.modal_interchange",
                start=float(r["start"]),
                end=float(r["end"]),
                bar=bar,
                beat=beat,
                category=FindingCategory.INTENTIONAL,
                severity="info",
                confidence=round(float(r.get("confidence") or 0.7), 3),
                title=f"Modal interchange / borrowed chord ({r['label']} = {r['roman']})",
                explanation=(
                    f"Chord {r['label']} ({r['roman']}) borrows color from the parallel mode of {tonic} {mode}. "
                    "This is a standard expressive harmony technique, not a musical error."
                ),
                evidence=[Evidence(kind="chord", description=f"{r['label']} ({r['roman']})", data=r)],
                alternative_interpretations=["Intentional modal color", "Brief tonicization"],
                repairs=[],
            ))

    # 2. Bass–Chord compatibility
    for idx, bn in enumerate(bass_notes):
        start, end = float(bn["start"]), float(bn["end"])
        dur = end - start
        mid = (start + end) / 2.0
        ch = _chord_at(mid, chords)
        if not ch or ch.get("label") == "N" or not ch.get("pitch_classes"):
            continue
        bass_pc = int(round(float(bn["pitch"]))) % 12
        chord_pcs = {int(pc) % 12 for pc in ch["pitch_classes"]}
        if bass_pc in chord_pcs:
            continue

        # Short passing bass moving stepwise to next bass note -> NOT an error
        next_bn = bass_notes[idx + 1] if idx + 1 < len(bass_notes) else None
        stepwise_resolve = next_bn is not None and abs(int(round(next_bn["pitch"])) - int(round(bn["pitch"]))) <= 2
        if dur < 0.75 * spb and stepwise_resolve:
            continue

        root_pc = NAME_TO_PC.get(ch.get("root") or "", min(chord_pcs))
        interval = (bass_pc - root_pc) % 12
        ch_conf = float(ch.get("confidence") if ch.get("confidence") is not None else 0.7)
        bar, beat = _bar_beat_at(start, beats)

        # Semitone (1, 11) or tritone (6) sustained in the bass under a triad is a strong conflict signal
        harsh = interval in (1, 6, 11)
        if ch_conf < 0.22:
            cat = FindingCategory.INSUFFICIENT
            sev = "info"
        elif harsh and dur >= 1.0 * spb:
            cat = FindingCategory.CONFIRMED if ch_conf >= 0.42 else FindingCategory.LIKELY
            sev = "high" if dur >= 1.8 * spb else "medium"
        else:
            cat = FindingCategory.REVIEW
            sev = "low"

        findings.append(Finding(
            id=new_id("fd_"),
            rule_id="harmony.bass_chord_conflict",
            start=round(start, 3),
            end=round(end, 3),
            bar=bar,
            beat=beat,
            category=cat,
            severity=sev,
            confidence=round(min(0.95, ch_conf * (0.95 if harsh else 0.7)), 3),
            title=f"Bass note {_pc_name(bass_pc)} conflicts with chord {ch['label']}",
            explanation=(
                f"Sustained bass note {_pc_name(bass_pc)} ({dur:.2f}s) is outside chord {ch['label']} "
                f"(interval {interval} semitones from root {ch.get('root')})."
            ),
            evidence=[
                Evidence(kind="bass_note", description=f"Bass {_pc_name(bass_pc)} (MIDI {bn['pitch']})", data=bn),
                Evidence(kind="chord", description=f"Chord {ch['label']}", data=ch),
            ],
            alternative_interpretations=[
                "Intentional slash chord or pedal point",
                "Chord inversion / upper-structure voicing misread by template detector",
            ],
            repairs=[
                RepairProposal(
                    description=f"Move bass note to chord root {ch.get('root')} or 3rd/5th of {ch['label']}",
                    action="edit_bass_note",
                    params={"target_pc": root_pc, "start": start, "end": end},
                    suno_suggestion=f"Clarify bass foundation on {ch['label']} around {start:.1f}s (e.g., 'clean root bassline, tight low-end').",
                    scope="section",
                )
            ],
        ))

    # 3. Melody/Vocal–Chord compatibility & dissonance resolution
    for idx, mn in enumerate(melody_notes):
        start, end = float(mn["start"]), float(mn["end"])
        dur = end - start
        mid = (start + end) / 2.0
        ch = _chord_at(mid, chords)
        if not ch or ch.get("label") == "N" or not ch.get("pitch_classes"):
            continue
        mel_pc = int(round(float(mn["pitch"]))) % 12
        chord_pcs = {int(pc) % 12 for pc in ch["pitch_classes"]}
        if mel_pc in chord_pcs:
            continue

        root_pc = NAME_TO_PC.get(ch.get("root") or "", min(chord_pcs))
        interval = (mel_pc - root_pc) % 12
        next_mn = melody_notes[idx + 1] if idx + 1 < len(melody_notes) else None
        resolves_stepwise = (
            next_mn is not None
            and abs(int(round(next_mn["pitch"])) - int(round(mn["pitch"]))) <= 2
            and (int(round(next_mn["pitch"])) % 12) in chord_pcs
        )

        # Short passing/neighbor tone -> valid musical motion (do NOT flag as error!)
        if dur < 1.15 * spb and resolves_stepwise:
            continue

        bar, beat = _bar_beat_at(start, beats)
        ch_conf = float(ch.get("confidence") if ch.get("confidence") is not None else 0.7)

        # Standard lush extensions (M2/9th=2, P4/11th=5, M6/13th=9, m7=10, M7=11 on major)
        is_minor_chord = ch.get("quality") == "minor"
        is_common_tension = interval in (2, 9, 10) or (interval == 11 and not is_minor_chord) or (interval == 5 and is_minor_chord)
        is_avoid_clash = interval in (1, 6) or (interval == 11 and is_minor_chord) or (interval == 8 and not is_minor_chord)

        if is_common_tension or (is_jazz and not (interval == 1 and dur >= 2.0 * spb)):
            if dur >= 1.5 * spb:
                findings.append(Finding(
                    id=new_id("fd_"),
                    rule_id="melody.chord_extension",
                    start=round(start, 3),
                    end=round(end, 3),
                    bar=bar,
                    beat=beat,
                    category=FindingCategory.INTENTIONAL,
                    severity="info",
                    confidence=round(ch_conf * 0.85, 3),
                    title=f"Expressive melody tension {_pc_name(mel_pc)} over {ch['label']}",
                    explanation=(
                        f"Note {_pc_name(mel_pc)} creates a color tone (interval {interval} st) over {ch['label']}. "
                        "Common in pop/ballad/jazz phrasing; not a technical error."
                    ),
                    evidence=[Evidence(kind="note", description=f"Melody {_pc_name(mel_pc)}", data=mn)],
                    alternative_interpretations=["Intentional 7th/9th/13th extension"],
                    repairs=[],
                ))
            continue

        # Sustained unresolved clash (e.g., b9 / tritone held >= 1.25 beats)
        if is_avoid_clash and dur >= 1.25 * spb:
            cat = (
                FindingCategory.INSUFFICIENT if ch_conf < 0.35
                else (FindingCategory.CONFIRMED if ch_conf >= 0.7 and dur >= 2.0 * spb else FindingCategory.LIKELY)
            )
            findings.append(Finding(
                id=new_id("fd_"),
                rule_id="melody.sustained_dissonance",
                start=round(start, 3),
                end=round(end, 3),
                bar=bar,
                beat=beat,
                category=cat,
                severity="high" if dur >= 2.0 * spb else "medium",
                confidence=round(min(0.95, ch_conf * 0.9), 3),
                title=f"Sustained unresolved clash: {_pc_name(mel_pc)} over {ch['label']}",
                explanation=(
                    f"Melody holds {_pc_name(mel_pc)} for {dur:.2f}s ({dur / spb:.1f} beats) against chord {ch['label']} "
                    f"(minor 2nd/b9 or tritone interval = {interval} st) without stepwise resolution."
                ),
                evidence=[
                    Evidence(kind="melody_note", description=f"Melody {_pc_name(mel_pc)} (MIDI {mn['pitch']})", data=mn),
                    Evidence(kind="chord", description=f"Chord {ch['label']}", data=ch),
                ],
                alternative_interpretations=[
                    "Deliberate dark/blues/chromatic tension",
                    "Vocal pitch tracker artifact on dense accompaniment",
                ],
                repairs=[
                    RepairProposal(
                        description=f"Shift sustained note by ±1 semitone onto a chord tone of {ch['label']} ({', '.join(_pc_name(p) for p in chord_pcs)})",
                        action="pitch_correct_note",
                        params={"start": start, "end": end, "allowed_pcs": sorted(chord_pcs)},
                        suno_suggestion=f"Inpaint or regenerate section around {start:.1f}s–{end:.1f}s with cleaner vocal melody alignment.",
                        scope="section",
                    )
                ],
            ))

    # 4. Large vocal leap singability check (never hard error — needs_human_review)
    for prev, cur in zip(melody_notes[:-1], melody_notes[1:]):
        leap = abs(int(round(cur["pitch"])) - int(round(prev["pitch"])))
        gap = float(cur["start"]) - float(prev["end"])
        if leap >= 14 and gap < 0.5:
            bar, beat = _bar_beat_at(float(cur["start"]), beats)
            findings.append(Finding(
                id=new_id("fd_"),
                rule_id="melody.large_leap",
                start=round(float(prev["start"]), 3),
                end=round(float(cur["end"]), 3),
                bar=bar,
                beat=beat,
                category=FindingCategory.REVIEW,
                severity="low",
                confidence=0.65,
                title=f"Wide melodic leap ({leap} semitones)",
                explanation="Sudden vocal jump larger than an octave may be difficult to sing or indicate an octave-tracking jump.",
                evidence=[Evidence(kind="interval", description=f"MIDI {prev['pitch']} -> {cur['pitch']}", data={"semitones": leap})],
                alternative_interpretations=["Intentional falsetto / dramatic leap", "pYIN octave error"],
                repairs=[RepairProposal(description="Audition leap; if unnatural, smooth melody contour or check octave tracking", scope="note")],
            ))

    # 5. Key modulation notice (informational, never error)
    if len(local_keys) >= 2:
        for lk in local_keys[1:]:
            bar, beat = _bar_beat_at(float(lk["start"]), beats)
            findings.append(Finding(
                id=new_id("fd_"),
                rule_id="tonality.modulation",
                start=round(float(lk["start"]), 3),
                end=round(float(lk["end"]), 3),
                bar=bar,
                beat=beat,
                category=FindingCategory.INTENTIONAL,
                severity="info",
                confidence=round(float(lk.get("confidence") or 0.5), 3),
                title=f"Local tonal shift detected -> {lk['tonic']} {lk['mode']}",
                explanation="Tonal center shifted in this section. Modulations are expressive compositional devices unless unintended.",
                evidence=[Evidence(kind="local_key", description=f"{lk['tonic']} {lk['mode']}", data=lk)],
                alternative_interpretations=["Intentional key change / bridge modulation", "Temporary tonicization"],
                repairs=[],
            ))

    counts = {cat.value: 0 for cat in FindingCategory}
    for f in findings:
        counts[f.category.value] += 1

    return {
        "key": {"tonic": tonic, "mode": mode, "confidence": round(key_conf, 3)},
        "genre": genre,
        "roman_progression": roman_prog,
        "cadences": cadences,
        "findings": [f.model_dump(mode="json") for f in findings],
        "summary": {
            "total_findings": len(findings),
            "by_category": counts,
            "technical_issue_count": counts[FindingCategory.CONFIRMED.value] + counts[FindingCategory.LIKELY.value],
            "note": "Objective harmony & compatibility checks only; musical tension is separated from technical issues.",
        },
    }
