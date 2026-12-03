"""Vietnamese Vocal Intelligence package (baseline + honest uncertainty)."""

from engines.vietnamese.analyzer import ENGINE_ID, ENGINE_VERSION, analyze_vietnamese_vocal
from engines.vietnamese.phonetics import extract_tone, segment_vietnamese_syllables

__all__ = ["ENGINE_ID", "ENGINE_VERSION", "analyze_vietnamese_vocal", "extract_tone", "segment_vietnamese_syllables"]
