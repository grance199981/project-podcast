from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from project_podcast.language import LanguageProfile, split_language_spans
from project_podcast.models import BackendCapabilities, VoiceInfo
from project_podcast.tts.base import TTSBackend
from project_podcast.tts.kokoro import KokoroBackend


class KokoroBilingualBackend(TTSBackend):
    def __init__(
        self,
        *,
        zh_backend: TTSBackend | None = None,
        en_backend: TTSBackend | None = None,
    ) -> None:
        self._zh_backend = zh_backend or KokoroBackend(language="zh")
        self._en_backend = en_backend or KokoroBackend(language="en")

    def capabilities(self) -> BackendCapabilities:
        return BackendCapabilities(
            "kokoro-bilingual",
            True,
            ("zh", "en", "mixed-zh-en"),
            True,
            False,
        )

    def list_voices(self, language: str) -> list[VoiceInfo]:
        if language != "mixed-zh-en":
            return []
        return [
            VoiceInfo(
                "zm_yunyang|af_heart",
                "Yunyang + Heart",
                "mixed-zh-en",
                ("bilingual", "maximum-english-clarity"),
                True,
            )
        ]

    def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        *,
        speed: float = 1.0,
    ) -> Path:
        voice_parts = voice_id.split("|", maxsplit=1)
        if len(voice_parts) != 2 or not all(voice_parts):
            raise ValueError("Kokoro bilingual synthesis requires a zh|en voice pair")
        zh_voice, en_voice = voice_parts
        output_path.parent.mkdir(parents=True, exist_ok=True)

        import numpy as np
        import soundfile as sf

        target_rate = 24_000
        arrays: list[object] = []
        previous_language: LanguageProfile | None = None
        with TemporaryDirectory(prefix="podcast-bilingual-", dir=output_path.parent) as temp:
            temporary = Path(temp)
            for index, span in enumerate(split_language_spans(text)):
                backend = (
                    self._en_backend
                    if span.language is LanguageProfile.EN
                    else self._zh_backend
                )
                voice = en_voice if span.language is LanguageProfile.EN else zh_voice
                span_path = temporary / f"{index:04d}.wav"
                backend.synthesize(span.text, voice, span_path, speed=speed)
                audio, sample_rate = sf.read(span_path, dtype="float32", always_2d=False)
                if getattr(audio, "ndim", 1) > 1:
                    audio = audio.mean(axis=1)
                if sample_rate != target_rate:
                    source_positions = np.arange(len(audio), dtype=np.float64)
                    target_length = max(1, round(len(audio) * target_rate / sample_rate))
                    target_positions = np.linspace(
                        0,
                        max(0, len(audio) - 1),
                        target_length,
                    )
                    audio = np.interp(target_positions, source_positions, audio).astype("float32")
                if previous_language is not None and previous_language is not span.language:
                    arrays.append(np.zeros(round(target_rate * 0.06), dtype="float32"))
                arrays.append(audio)
                previous_language = span.language

        if not arrays:
            raise RuntimeError("Kokoro bilingual synthesis produced no audio")
        combined = np.concatenate(arrays).astype("float32")
        peak = float(np.max(np.abs(combined)))
        if peak > 0:
            combined *= 0.95 / peak
        sf.write(output_path, combined, target_rate)
        return output_path

    def version(self) -> str:
        return f"zh={self._zh_backend.version()};en={self._en_backend.version()}"
