from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_setup import SetupLock
from project_podcast.runtime_status import (
    inspect_runtime,
    probe_melo_runtime,
    read_state,
    write_state,
)


MELO_COMMIT = "abf885acf7c8322af07e6584099748cba09e3909"
MELO_MODEL_REPOSITORY = "myshell-ai/MeloTTS-Chinese"
MELO_MODEL_REVISION = "af5d207a364ea4208c6f589c89f57f88414bdd16"
MELO_CHECKPOINT_SHA256 = "a74e9eadffff065c75eb6dfa040efa72cad23e72cfea70d39190bc174fb97093"
MULTILINGUAL_BERT_REPOSITORY = "google-bert/bert-base-multilingual-uncased"
MULTILINGUAL_BERT_REVISION = "d11aae01352cff41b1deab96882a87b9e4d13862"


@dataclass(frozen=True)
class MeloSetupPlan:
    commands: tuple[tuple[str, ...], ...]
    dependency_source: str
    runtime_destination: str


def _requirements_path() -> Path:
    return Path(__file__).parents[1] / "melo-runtime-requirements.txt"


def build_melo_setup_plan(
    layout: RuntimeLayout,
    *,
    allow_dependencies: bool,
    allow_models: bool,
    conda_executable: str = "conda",
) -> MeloSetupPlan:
    commands: list[tuple[str, ...]] = []
    if allow_dependencies:
        commands.extend(
            [
                (
                    conda_executable,
                    "create",
                    "--prefix",
                    str(layout.melo_runtime),
                    "python=3.9.18",
                    "-y",
                ),
                (
                    str(layout.melo_python),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    f"git+https://github.com/myshell-ai/MeloTTS.git@{MELO_COMMIT}",
                ),
            ]
        )
    if allow_models:
        commands.extend(build_melo_model_commands(layout, allow_model_download=True))
    return MeloSetupPlan(
        commands=tuple(commands),
        dependency_source=f"github.com/myshell-ai/MeloTTS@{MELO_COMMIT}",
        runtime_destination=str(layout.melo_runtime),
    )


def _snapshot_command(
    layout: RuntimeLayout,
    repository: str,
    revision: str,
    destination: Path,
    allow_patterns: tuple[str, ...],
) -> tuple[str, ...]:
    code = (
        "from huggingface_hub import snapshot_download; "
        f"snapshot_download(repo_id={repository!r}, revision={revision!r}, "
        f"local_dir={str(destination)!r}, allow_patterns={list(allow_patterns)!r})"
    )
    return (str(layout.melo_python), "-c", code)


def build_melo_model_commands(
    layout: RuntimeLayout,
    *,
    allow_model_download: bool,
) -> tuple[tuple[str, ...], ...]:
    if not allow_model_download:
        raise PermissionError(
            "MeloTTS model download requires explicit --allow-model-download approval"
        )
    return (
        _snapshot_command(
            layout,
            MELO_MODEL_REPOSITORY,
            MELO_MODEL_REVISION,
            layout.melo_models / "MeloTTS-Chinese",
            ("config.json", "checkpoint.pth"),
        ),
        _snapshot_command(
            layout,
            MULTILINGUAL_BERT_REPOSITORY,
            MULTILINGUAL_BERT_REVISION,
            layout.melo_models / "bert-base-multilingual-uncased",
            (
                "config.json",
                "pytorch_model.bin",
                "tokenizer.json",
                "tokenizer_config.json",
                "special_tokens_map.json",
                "vocab.txt",
                "added_tokens.json",
            ),
        ),
    )


def melo_installation_manifest(layout: RuntimeLayout) -> dict[str, object]:
    return {
        "action": "one-time current-user MeloTTS runtime installation",
        "windows_note": (
            "Upstream tests Ubuntu/Python 3.9 and recommends Docker on Windows; "
            "this setup performs a native isolated compatibility smoke test and "
            "does not install Docker."
        ),
        "runtime_destination": str(layout.melo_runtime),
        "model_destination": str(layout.melo_models),
        "dependencies": {
            "package": "melotts 0.1.2",
            "source": f"https://github.com/myshell-ai/MeloTTS@{MELO_COMMIT}",
            "python": "3.9.18 isolated Conda prefix",
            "download_size": "resolver-dependent",
            "license": "MIT",
            "transitive_licenses": "reported by the package resolver during approved setup",
        },
        "models": [
            {
                "repository": MELO_MODEL_REPOSITORY,
                "revision": MELO_MODEL_REVISION,
                "approximate_bytes": 208_000_000,
                "license": "MIT",
                "format": "PyTorch pickle checkpoint",
                "sha256": MELO_CHECKPOINT_SHA256,
            },
            {
                "repository": MULTILINGUAL_BERT_REPOSITORY,
                "revision": MULTILINGUAL_BERT_REVISION,
                "approximate_bytes": 675_000_000,
                "license": "Apache-2.0",
                "format": "PyTorch pickle checkpoint plus tokenizer files",
            },
        ],
    }


def _run_commands(
    commands: tuple[tuple[str, ...], ...],
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]],
    allow_huggingface_network: bool,
) -> None:
    environment = {
        **os.environ,
        "HF_HUB_OFFLINE": "0" if allow_huggingface_network else "1",
        "TRANSFORMERS_OFFLINE": "0" if allow_huggingface_network else "1",
    }
    for command in commands:
        completed = runner(
            list(command),
            env=environment,
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or "no installer diagnostics"
            raise RuntimeError(f"MeloTTS setup command failed: {detail}")


def _validate_melo_models(layout: RuntimeLayout) -> None:
    checkpoint = layout.melo_models / "MeloTTS-Chinese" / "checkpoint.pth"
    multilingual_bert = layout.melo_models / "bert-base-multilingual-uncased"
    required = (
        checkpoint,
        multilingual_bert / "config.json",
        multilingual_bert / "pytorch_model.bin",
        multilingual_bert / "tokenizer_config.json",
        multilingual_bert / "vocab.txt",
    )
    if not all(path.is_file() for path in required):
        raise RuntimeError("approved MeloTTS model download is incomplete")
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    if digest != MELO_CHECKPOINT_SHA256:
        raise RuntimeError("MeloTTS Chinese checkpoint SHA-256 validation failed")


def setup_melo_runtime(
    layout: RuntimeLayout,
    *,
    allow_dependencies: bool,
    allow_model_download: bool,
    conda_executable: str = "conda",
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, object]:
    if not allow_dependencies and not allow_model_download:
        raise PermissionError("MeloTTS setup requires an explicit approval flag")
    with SetupLock(layout.lock, stale_after_seconds=1800):
        if allow_dependencies:
            dependency_plan = build_melo_setup_plan(
                layout,
                allow_dependencies=True,
                allow_models=False,
                conda_executable=conda_executable,
            )
            _run_commands(
                dependency_plan.commands,
                runner=runner,
                allow_huggingface_network=False,
            )
            probe = probe_melo_runtime(layout.melo_python)
            if "error" in probe:
                raise RuntimeError(f"native Windows MeloTTS smoke test failed: {probe['error']}")
        if allow_model_download:
            if not layout.melo_python.is_file():
                raise RuntimeError("install and approve MeloTTS dependencies before models")
            _run_commands(
                build_melo_model_commands(layout, allow_model_download=True),
                runner=runner,
                allow_huggingface_network=True,
            )
            _validate_melo_models(layout)

        status = inspect_runtime(layout)
        melo = status.engines["melo"]
        state = read_state(layout) or {"schema": 2}
        engines = dict(state.get("engines", {}))
        engines["melo"] = {
            "status": melo.status,
            "runtime": str(layout.melo_runtime),
            "models": str(layout.melo_models),
            "dependency_source": f"myshell-ai/MeloTTS@{MELO_COMMIT}",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        state["engines"] = engines
        write_state(layout, state)
        return melo.to_dict()


def setup_melo_main(argv: list[str], layout: RuntimeLayout) -> int:
    parser = argparse.ArgumentParser(prog="project-podcast setup-melo-runtime")
    parser.add_argument("--allow-dependencies", action="store_true")
    parser.add_argument("--allow-model-download", action="store_true")
    parser.add_argument("--conda-executable", default="conda")
    args = parser.parse_args(argv)
    if not args.allow_dependencies and not args.allow_model_download:
        print(json.dumps(melo_installation_manifest(layout), ensure_ascii=False, indent=2))
        print(
            "Refusing setup without --allow-dependencies or --allow-model-download approval.",
            file=sys.stderr,
        )
        return 2
    try:
        result = setup_melo_runtime(
            layout,
            allow_dependencies=args.allow_dependencies,
            allow_model_download=args.allow_model_download,
            conda_executable=args.conda_executable,
        )
    except (OSError, PermissionError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 4
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
