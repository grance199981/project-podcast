from __future__ import annotations

import importlib.metadata
import importlib.util
from pathlib import Path

from project_podcast.models import BackendCapabilities, VoiceInfo
from project_podcast.runtime_paths import RuntimeLayout, configure_offline_environment
from project_podcast.tts.base import TTSBackend


KOKORO_VOICES = (
    VoiceInfo("zf_xiaobei", "Xiaobei", "zh", ("warm", "female"), True),
    VoiceInfo("zf_xiaoni", "Xiaoni", "zh", ("clear", "female"), True),
    VoiceInfo("zf_xiaoxiao", "Xiaoxiao", "zh", ("bright", "female"), True),
    VoiceInfo("zf_xiaoyi", "Xiaoyi", "zh", ("gentle", "female"), True),
    VoiceInfo("zm_yunxi", "Yunxi", "zh", ("friendly", "male"), True),
    VoiceInfo("zm_yunjian", "Yunjian", "zh", ("deep", "male"), True),
    VoiceInfo("zm_yunxia", "Yunxia", "zh", ("steady", "male"), True),
    VoiceInfo("zm_yunyang", "Yunyang", "zh", ("energetic", "male"), True),
)

ENGLISH_VOICES = (
    VoiceInfo("af_heart", "Heart", "en", ("clear", "female", "american"), True),
    VoiceInfo("af_bella", "Bella", "en", ("warm", "female", "american"), True),
    VoiceInfo("am_fenrir", "Fenrir", "en", ("steady", "male", "american"), True),
)


class KokoroBackend(TTSBackend):
    def __init__(self, *, language: str = "zh", pipeline: object | None = None) -> None:
        if language not in {"zh", "en"}:
            raise ValueError(f"unsupported Kokoro language: {language}")
        self._language = language
        self._layout = RuntimeLayout.resolve()
        configure_offline_environment(self._layout)
        if pipeline is not None:
            self._pipeline = pipeline
            return
        if importlib.util.find_spec("kokoro") is None:
            raise RuntimeError(
                "The shared Kokoro runtime is unavailable. Run runtime-status and "
                "request approval before setup-runtime; no project-local install was attempted."
            )
        if language == "en" and importlib.util.find_spec("en_core_web_sm") is None:
            raise RuntimeError(
                "The shared Kokoro English G2P model is unavailable. Request explicit "
                "approval before installing en_core_web_sm; no spaCy download was attempted."
            )
        try:
            from kokoro import KPipeline

            lang_code = "z" if language == "zh" else "a"
            self._pipeline = KPipeline(lang_code=lang_code, repo_id="hexgrad/Kokoro-82M")
        except Exception as exc:
            raise RuntimeError(
                "Shared Kokoro could not start offline. Run runtime-status; request explicit "
                "approval before repairing dependencies or obtaining model weights."
            ) from exc

    def capabilities(self) -> BackendCapabilities:
        return BackendCapabilities("kokoro", True, (self._language,), True, False)

    def list_voices(self, language: str) -> list[VoiceInfo]:
        if language != self._language:
            return []
        return list(KOKORO_VOICES if language == "zh" else ENGLISH_VOICES)

    def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        *,
        speed: float = 1.0,
    ) -> Path:
        selected_voices = voice_id.split(",")
        catalog = KOKORO_VOICES if self._language == "zh" else ENGLISH_VOICES
        allowed_voices = {voice.id for voice in catalog}
        if not selected_voices or any(voice not in allowed_voices for voice in selected_voices):
            raise ValueError(f"unknown Kokoro {self._language} voice: {voice_id}")
        configure_offline_environment(self._layout)
        try:
            import numpy as np
            import soundfile as sf

            chunks = [audio for _, _, audio in self._pipeline(text, voice=voice_id, speed=speed)]
            if not chunks:
                raise RuntimeError("Kokoro returned no audio")
            audio = np.concatenate(chunks)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(output_path, audio, 24_000)
        except Exception as exc:
            raise RuntimeError(
                "Kokoro synthesis failed offline. Verify that the selected voice weights "
                "were downloaded with explicit approval."
            ) from exc
        return output_path

    def version(self) -> str:
        return importlib.metadata.version("kokoro")
