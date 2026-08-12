from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Callable, Protocol

from project_podcast.audio import validate_wav
from project_podcast.models import BackendCapabilities, VoiceInfo
from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.tts.base import TTSBackend


class MeloModel(Protocol):
    def tts_to_file(
        self,
        text: str,
        speaker_id: int,
        output_path: str,
        *,
        speed: float,
        quiet: bool,
    ) -> None: ...


class MeloBackend(TTSBackend):
    def __init__(
        self,
        *,
        model: MeloModel | None = None,
        layout: RuntimeLayout | None = None,
        runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self._model = model
        self._layout = layout or RuntimeLayout.resolve()
        self._runner = runner

    def capabilities(self) -> BackendCapabilities:
        return BackendCapabilities(
            name="melo",
            local=True,
            languages=("mixed-zh-en",),
            supports_speed=True,
            supports_style=False,
        )

    def list_voices(self, language: str) -> list[VoiceInfo]:
        if language != "mixed-zh-en":
            return []
        return [VoiceInfo("ZH", "MeloTTS Chinese-English", language, ("mixed",), True)]

    def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        *,
        speed: float = 1.0,
    ) -> Path:
        if voice_id != "ZH":
            raise ValueError(f"unknown MeloTTS voice: {voice_id}")
        if speed <= 0:
            raise ValueError("speed must be positive")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if self._model is not None:
            self._model.tts_to_file(
                text,
                1,
                str(output_path),
                speed=speed,
                quiet=True,
            )
        else:
            self._synthesize_with_worker(text, output_path, speed)
        validation = validate_wav(output_path)
        if not validation.ok:
            raise RuntimeError(f"MeloTTS produced an invalid WAV: {validation.reason}")
        return output_path

    def _synthesize_with_worker(self, text: str, output_path: Path, speed: float) -> None:
        layout = self._layout
        if not layout.melo_python.is_file():
            raise RuntimeError(f"MeloTTS runtime is missing: {layout.melo_python}")
        worker = Path(__file__).parents[2] / "melo_runtime_worker.py"
        payload = {
            "text": text,
            "speed": speed,
            "output_path": str(output_path.resolve()),
            "config_path": str(layout.melo_models / "MeloTTS-Chinese" / "config.json"),
            "checkpoint_path": str(
                layout.melo_models / "MeloTTS-Chinese" / "checkpoint.pth"
            ),
            "bert_path": str(layout.melo_models / "bert-base-multilingual-uncased"),
        }
        environment = {
            **os.environ,
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
        }
        completed = self._runner(
            [str(layout.melo_python), str(worker)],
            input=json.dumps(payload, ensure_ascii=False),
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            timeout=600,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip() or "no diagnostics"
            raise RuntimeError(f"MeloTTS worker failed: {detail}")

    def version(self) -> str:
        return "melotts-0.1.2"
