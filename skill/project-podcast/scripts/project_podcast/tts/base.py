from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from project_podcast.models import BackendCapabilities, VoiceInfo


PREVIEW_TEMPLATE = (
    "你好，这是项目播客音色试听。我们将介绍 {project_name}、API、JSON，"
    "以及版本二点一点零。"
)


class TTSBackend(ABC):
    @abstractmethod
    def capabilities(self) -> BackendCapabilities:
        raise NotImplementedError

    @abstractmethod
    def list_voices(self, language: str) -> list[VoiceInfo]:
        raise NotImplementedError

    @abstractmethod
    def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        *,
        speed: float = 1.0,
    ) -> Path:
        raise NotImplementedError

    @abstractmethod
    def version(self) -> str:
        raise NotImplementedError


def generate_voice_previews(
    backend: TTSBackend,
    project_name: str,
    output_directory: Path,
    *,
    language: str = "zh",
) -> list[dict[str, str]]:
    output_directory.mkdir(parents=True, exist_ok=True)
    sample = PREVIEW_TEMPLATE.format(project_name=project_name)
    previews: list[dict[str, str]] = []
    for index, voice in enumerate(backend.list_voices(language), start=1):
        trait = voice.traits[0] if voice.traits else "voice"
        filename = f"{index:02d}-{trait}-{voice.id}.wav"
        backend.synthesize(sample, voice.id, output_directory / filename)
        previews.append(
            {
                "voice_id": voice.id,
                "name": voice.name,
                "filename": filename,
            }
        )
    return previews

