from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RuntimeLayout:
    root: Path
    runtime: Path
    python: Path
    huggingface: Path
    model_repo: Path
    previews: Path
    state: Path
    lock: Path
    kokoro_runtime: Path
    kokoro_python: Path
    melo_runtime: Path
    melo_python: Path
    melo_models: Path
    kokoro_previews: Path
    melo_previews: Path

    @classmethod
    def from_root(cls, root: Path) -> "RuntimeLayout":
        resolved_root = root.expanduser().resolve()
        runtime = resolved_root / "runtime"
        runtimes = resolved_root / "runtimes"
        huggingface = resolved_root / "models" / "huggingface"
        previews = resolved_root / "voice-previews"
        return cls(
            root=resolved_root,
            runtime=runtime,
            python=runtime / "Scripts" / "python.exe",
            huggingface=huggingface,
            model_repo=huggingface / "hub" / "models--hexgrad--Kokoro-82M",
            previews=previews,
            state=resolved_root / "state.json",
            lock=resolved_root / "setup.lock",
            kokoro_runtime=runtimes / "kokoro",
            kokoro_python=runtimes / "kokoro" / "Scripts" / "python.exe",
            melo_runtime=runtimes / "melo",
            melo_python=runtimes / "melo" / "python.exe",
            melo_models=resolved_root / "models" / "melo",
            kokoro_previews=previews / "kokoro",
            melo_previews=previews / "melo",
        )

    @property
    def active_kokoro_python(self) -> Path:
        if self.python.is_file() or not self.kokoro_python.is_file():
            return self.python
        return self.kokoro_python

    @classmethod
    def resolve(cls) -> "RuntimeLayout":
        override = os.environ.get("PROJECT_PODCAST_HOME")
        if override:
            return cls.from_root(Path(override))
        local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            raise RuntimeError(
                "LOCALAPPDATA is unavailable; set PROJECT_PODCAST_HOME explicitly"
            )
        return cls.from_root(Path(local_app_data) / "ProjectPodcast")


def configure_offline_environment(layout: RuntimeLayout) -> None:
    os.environ["HF_HOME"] = str(layout.huggingface)
    os.environ["HF_HUB_CACHE"] = str(layout.huggingface / "hub")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
