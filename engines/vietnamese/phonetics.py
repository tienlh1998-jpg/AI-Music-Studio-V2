"""Vietnamese syllable segmentation, Unicode lexical tone extraction, and lyrics alignment."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any

# Unicode combining diacritics for the 5 marked Vietnamese tones (+ unmarked = ngang)
TONE_MARKS = {
    "\u0300": "huyen",  # grave (à)
    "\u0301": "sac",    # acute (á)
    "\u0309": "hoi",    # hook above (ả)
    "\u0303": "nga",    # tilde (ã)
    "\u0323": "nang",   # dot below (ạ)
}

# Expected natural relative pitch direction for each tone in sung Vietnamese (research heuristic)
TONE_DIRECTION = {
    "ngang": "level",
    "huyen": "low_falling",
    "sac": "high_rising",
    "hoi": "dipping",
    "nga": "rising_glottal",
    "nang": "low_short",
}

_TOKEN_RE = re.compile(r"[A-Za-zÀ-ỹà-ỹđĐ]+", re.UNICODE)


def extract_tone(syllable: str) -> str:
    """Return canonical Vietnamese lexical tone: ngang, huyen, sac, hoi, nga, nang."""
    nfd = unicodedata.normalize("NFD", syllable.lower())
    for ch in nfd:
        if ch in TONE_MARKS:
            return TONE_MARKS[ch]
    return "ngang"


def strip_tone(syllable: str) -> str:
    """Remove only the 5 tone marks while keeping base vowel modifiers (ă, â, ê, ô, ơ, ư, đ)."""
    nfd = unicodedata.normalize("NFD", syllable.lower())
    filtered = "".join(ch for ch in nfd if ch not in TONE_MARKS)
    return unicodedata.normalize("NFC", filtered)


def segment_vietnamese_syllables(text: str) -> list[dict[str, Any]]:
    """Split Vietnamese lyrics (ignoring [Section] tags) into syllables with tone metadata."""
    cleaned = re.sub(r"\[[^\]]*\]", " ", text)
    out: list[dict[str, Any]] = []
    for idx, m in enumerate(_TOKEN_RE.finditer(cleaned)):
        syl = m.group(0)
        tone = extract_tone(syl)
        out.append({
            "index": idx,
            "syllable": syl,
            "lower": syl.lower(),
            "base": strip_tone(syl),
            "tone": tone,
            "expected_contour": TONE_DIRECTION[tone],
        })
    return out


def align_lyrics_to_asr(reference_lyrics: str, asr_words: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare reference lyrics against ASR word list to detect missing/wrong/extra syllables.

    Note: ASR output on singing voice is NOT ground truth; mismatches are flagged for review.
    """
    ref_syls = segment_vietnamese_syllables(reference_lyrics)
    hyp_syls: list[dict[str, Any]] = []
    for w in asr_words:
        for s in segment_vietnamese_syllables(str(w.get("word", ""))):
            hyp_syls.append({**s, "start": w.get("start"), "end": w.get("end"), "confidence": w.get("confidence")})

    ref_tokens = [s["lower"] for s in ref_syls]
    hyp_tokens = [s["lower"] for s in hyp_syls]
    sm = difflib.SequenceMatcher(a=ref_tokens, b=hyp_tokens)

    matched, missing, wrong, extra = [], [], [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                matched.append({
                    "syllable": ref_syls[i]["syllable"],
                    "tone": ref_syls[i]["tone"],
                    "start": hyp_syls[j].get("start"),
                    "end": hyp_syls[j].get("end"),
                    "confidence": hyp_syls[j].get("confidence"),
                })
        elif tag == "delete":
            for i in range(i1, i2):
                missing.append({"index": i, "syllable": ref_syls[i]["syllable"], "tone": ref_syls[i]["tone"]})
        elif tag == "insert":
            for j in range(j1, j2):
                extra.append({"syllable": hyp_syls[j]["syllable"], "start": hyp_syls[j].get("start")})
        elif tag == "replace":
            n_pair = min(i2 - i1, j2 - j1)
            for k in range(n_pair):
                r_item, h_item = ref_syls[i1 + k], hyp_syls[j1 + k]
                tone_only = r_item["base"] == h_item["base"] and r_item["tone"] != h_item["tone"]
                wrong.append({
                    "expected": r_item["syllable"],
                    "heard": h_item["syllable"],
                    "expected_tone": r_item["tone"],
                    "heard_tone": h_item["tone"],
                    "tone_mismatch_only": tone_only,
                    "start": h_item.get("start"),
                    "end": h_item.get("end"),
                })
            for i in range(i1 + n_pair, i2):
                missing.append({"index": i, "syllable": ref_syls[i]["syllable"], "tone": ref_syls[i]["tone"]})
            for j in range(j1 + n_pair, j2):
                extra.append({"syllable": hyp_syls[j]["syllable"], "start": hyp_syls[j].get("start")})

    total_ref = max(1, len(ref_tokens))
    match_ratio = round(len(matched) / total_ref, 3)
    return {
        "reference_syllable_count": len(ref_tokens),
        "asr_syllable_count": len(hyp_tokens),
        "matched_count": len(matched),
        "match_ratio": match_ratio,
        "matched": matched,
        "missing_words": missing,
        "wrong_words": wrong,
        "extra_words": extra,
        "uncertainty_note": (
            "ASR on sung Vietnamese is sensitive to accompaniment, reverb, melisma, and regional accents. "
            "Treat mismatches as review candidates, not absolute pronunciation errors."
        ),
    }
