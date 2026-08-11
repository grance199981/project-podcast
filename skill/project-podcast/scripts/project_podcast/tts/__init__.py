from __future__ import annotations

from project_podcast.tts.base import TTSBackend
from project_podcast.tts.fake import FakeBackend


def get_backend(name: str) -> TTSBackend:
    if name == "fake":
        return FakeBackend()
    if name == "kokoro":
        from project_podcast.tts.kokoro import KokoroBackend

        return KokoroBackend()
    raise ValueError(f"unknown TTS backend: {name}; no fallback was attempted")


__all__ = ["TTSBackend", "get_backend"]
