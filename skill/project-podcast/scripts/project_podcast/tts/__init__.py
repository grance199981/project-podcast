from __future__ import annotations

from project_podcast.tts.base import TTSBackend
from project_podcast.tts.fake import FakeBackend


def get_backend(name: str) -> TTSBackend:
    if name == "fake":
        return FakeBackend()
    if name == "kokoro":
        from project_podcast.tts.kokoro import KokoroBackend

        return KokoroBackend()
    if name == "kokoro-bilingual":
        from project_podcast.tts.kokoro_bilingual import KokoroBilingualBackend

        return KokoroBilingualBackend()
    if name == "melo":
        from project_podcast.tts.melo import MeloBackend

        return MeloBackend()
    raise ValueError(f"unknown TTS backend: {name}; no fallback was attempted")


__all__ = ["TTSBackend", "get_backend"]
