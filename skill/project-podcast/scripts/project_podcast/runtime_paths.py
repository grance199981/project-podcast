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

    @classmethod
    def from_root(cls, root: Path) -> "RuntimeLayout":
        resolved_root = root.expanduser().resolve()
        runtime = resolved_root / "runtime"
        huggingface = resolved_root / "models" / "huggingface"
        return cls(
            root=resolved_root,
            runtime=runtime,
            python=runtime / "Scripts" / "python.exe",
            huggingface=huggingface,
            model_repo=huggingface / "hub" / "models--hexgrad--Kokoro-82M",
            previews=resolved_root / "voice-previews",
            state=resolved_root / "state.json",
            lock=resolved_root / "setup.lock",
        )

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
