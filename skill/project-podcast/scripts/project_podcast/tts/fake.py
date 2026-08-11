from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from project_podcast.models import BackendCapabilities, VoiceInfo
from project_podcast.tts.base import TTSBackend


class FakeBackend(TTSBackend):
    def __init__(self) -> None:
        self.synthesis_texts: list[str] = []

    def capabilities(self) -> BackendCapabilities:
        return BackendCapabilities(
            name="fake",
            local=True,
            languages=("zh",),
            supports_speed=True,
            supports_style=False,
        )

    def list_voices(self, language: str) -> list[VoiceInfo]:
        if language != "zh":
            return []
        return [
            VoiceInfo("fake-warm", "Warm test voice", "zh", ("warm",), True),
            VoiceInfo("fake-clear", "Clear test voice", "zh", ("clear",), True),
        ]

    def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        *,
        speed: float = 1.0,
    ) -> Path:
        valid_ids = {voice.id for voice in self.list_voices("zh")}
        if voice_id not in valid_ids:
            raise ValueError(f"unknown fake voice: {voice_id}")
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.synthesis_texts.append(text)
        sample_rate = 24_000
        duration = min(2.0, max(0.1, len(text) / (40.0 * speed)))
        frame_count = int(sample_rate * duration)
        frequency = 220 if voice_id == "fake-warm" else 330
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output_path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(sample_rate)
            for index in range(frame_count):
                sample = int(4_000 * math.sin(2 * math.pi * frequency * index / sample_rate))
                output.writeframesraw(struct.pack("<h", sample))
        return output_path

    def version(self) -> str:
        return "fake-1"

