"""AI Composer & Songwriting Studio package."""

from engines.composition.composer import ENGINE_ID, ENGINE_VERSION, analyze_lyrics_singability, compose_song_idea

__all__ = ["ENGINE_ID", "ENGINE_VERSION", "analyze_lyrics_singability", "compose_song_idea"]
