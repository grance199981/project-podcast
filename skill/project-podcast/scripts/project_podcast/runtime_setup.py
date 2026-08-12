from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import (
    REQUIRED_MANDARIN_VOICES,
    RuntimeStatus,
    inspect_runtime,
    probe_runtime,
    write_state,
)


MODEL_REPOSITORY = "hexgrad/Kokoro-82M"
MODEL_REVISION = "f3ff3571791e39611d31c381e3a41a3af07b4987"


@dataclass(frozen=True)
class ImportedModel:
    revision: str
    bytes: int
    destination: str


def build_install_commands(
    layout: RuntimeLayout,
    base_python: Path,
    requirements: Path,
    allow_network: bool,
) -> list[list[str]]:
    if not allow_network:
        raise PermissionError(
            "dependency installation requires explicit --allow-network approval"
        )
    return [
        [str(base_python), "-m", "venv", str(layout.runtime)],
        [
            str(layout.python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(requirements),
        ],
    ]


def build_model_download_command(
    layout: RuntimeLayout,
    allow_model_download: bool,
) -> list[str]:
    if not allow_model_download:
        raise PermissionError(
            "model download requires explicit --allow-model-download approval"
        )
    code = (
        "from pathlib import Path; "
        "from huggingface_hub import snapshot_download; "
        f"revision='{MODEL_REVISION}'; "
        f"snapshot=Path(snapshot_download(repo_id='{MODEL_REPOSITORY}', revision=revision)); "
        "refs=snapshot.parents[1]/'refs'; "
        "refs.mkdir(parents=True, exist_ok=True); "
        "(refs/'main').write_text(revision, encoding='utf-8')"
    )
    return [str(layout.python), "-c", code]


def _pid_is_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class SetupLock:
    def __init__(self, path: Path, *, stale_after_seconds: int) -> None:
        self.path = path
        self.stale_after_seconds = stale_after_seconds
        self._owned = False

    def _recover_stale_lock(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            pid = int(payload["pid"])
            created = float(payload["created"])
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"cannot inspect existing setup lock: {exc}") from exc
        age = time.time() - created
        if age <= self.stale_after_seconds or _pid_is_running(pid):
            raise RuntimeError("runtime setup is already in progress")
        self.path.unlink()

    def __enter__(self) -> "SetupLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self._recover_stale_lock()
        try:
            descriptor = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            )
        except FileExistsError as exc:
            raise RuntimeError("runtime setup is already in progress") from exc
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "created": time.time()}, handle)
        self._owned = True
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if not self._owned:
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if payload.get("pid") == os.getpid():
            self.path.unlink(missing_ok=True)
        self._owned = False


def validate_model_repo(source: Path) -> tuple[str, int]:
    reference = source / "refs" / "main"
    if not reference.is_file():
        raise ValueError(f"invalid Kokoro cache: missing refs/main at {reference}")
    revision = reference.read_text(encoding="utf-8").strip()
    if not revision:
        raise ValueError("invalid Kokoro cache: refs/main is empty")
    snapshot = source / "snapshots" / revision
    required = [
        snapshot / "config.json",
        snapshot / "kokoro-v1_0.pth",
        *(snapshot / "voices" / f"{voice}.pt" for voice in REQUIRED_MANDARIN_VOICES),
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise ValueError("invalid Kokoro cache; missing: " + ", ".join(missing))
    total = sum(path.stat().st_size for path in source.rglob("*") if path.is_file())
    return revision, total


def import_model_cache(source: Path, layout: RuntimeLayout) -> ImportedModel:
    revision, total = validate_model_repo(source)
    destination = layout.model_repo
    importing = destination.with_name(destination.name + ".importing")
    if destination.exists():
        installed_revision, installed_total = validate_model_repo(destination)
        return ImportedModel(installed_revision, installed_total, str(destination))
    if importing.exists():
        raise RuntimeError(
            f"incomplete prior model import requires inspection: {importing}"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, importing)
    validate_model_repo(importing)
    importing.replace(destination)
    return ImportedModel(revision, total, str(destination))


def import_voice_previews(source: Path, layout: RuntimeLayout) -> int:
    files = sorted(path for path in source.glob("*.wav") if path.is_file())
    if not files:
        raise ValueError("preview source contains no top-level WAV files")
    layout.previews.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.copy2(path, layout.previews / path.name)
    return len(files)


def _write_failure_log(
    layout: RuntimeLayout,
    message: str,
    *,
    model_source: Path | None,
) -> Path:
    redacted = message
    replacements = [(Path.cwd(), "<working-directory>")]
    if model_source is not None:
        replacements.append((model_source, "<model-source>"))
    for path, label in replacements:
        redacted = redacted.replace(str(path), label)
    logs = layout.root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = logs / f"setup-{timestamp}.log"
    output.write_text(redacted + "\n", encoding="utf-8")
    return output


def setup_runtime(
    layout: RuntimeLayout,
    *,
    base_python: Path,
    requirements: Path,
    model_source: Path | None,
    preview_source: Path | None,
    allow_network: bool,
    allow_model_download: bool,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    inspector: Callable[[RuntimeLayout], RuntimeStatus] = inspect_runtime,
    runtime_probe: Callable[[Path], dict[str, str]] = probe_runtime,
) -> RuntimeStatus:
    try:
        with SetupLock(layout.lock, stale_after_seconds=1800):
            commands = build_install_commands(
                layout,
                base_python,
                requirements,
                allow_network,
            )
            for command in commands:
                completed = runner(
                    command,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if completed.returncode != 0:
                    detail = completed.stderr.strip() or "no installer diagnostics"
                    raise RuntimeError(
                        f"runtime dependency installation failed: {detail}"
                    )

            if model_source is not None:
                imported = import_model_cache(model_source, layout)
                model_source_kind = "local-model-import"
            else:
                command = build_model_download_command(
                    layout,
                    allow_model_download,
                )
                environment = {
                    **os.environ,
                    "HF_HOME": str(layout.huggingface),
                    "HF_HUB_CACHE": str(layout.huggingface / "hub"),
                    "HF_HUB_OFFLINE": "0",
                    "TRANSFORMERS_OFFLINE": "0",
                }
                completed = runner(
                    command,
                    env=environment,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if completed.returncode != 0:
                    detail = completed.stderr.strip() or "no download diagnostics"
                    raise RuntimeError(f"approved model download failed: {detail}")
                revision, total = validate_model_repo(layout.model_repo)
                imported = ImportedModel(revision, total, str(layout.model_repo))
                model_source_kind = "approved-model-download"

            preview_count = (
                import_voice_previews(preview_source, layout)
                if preview_source is not None
                else 0
            )
            status = inspector(layout)
            if status.status != "ready":
                raise RuntimeError(
                    "shared runtime failed its health check: "
                    + json.dumps(status.to_dict(), ensure_ascii=False)
                )
            now = datetime.now(timezone.utc).isoformat()
            write_state(
                layout,
                {
                    "schema": 1,
                    "status": "ready",
                    "runtime": runtime_probe(layout.python),
                    "model": asdict(imported),
                    "model_repository": MODEL_REPOSITORY,
                    "model_license": "Apache-2.0",
                    "voices": list(REQUIRED_MANDARIN_VOICES),
                    "preview_count": preview_count,
                    "installed_at": now,
                    "last_health_check_at": now,
                    "source": model_source_kind,
                },
            )
            return status
    except Exception as exc:
        _write_failure_log(layout, str(exc), model_source=model_source)
        raise


def installation_manifest(
    layout: RuntimeLayout,
    requirements: Path,
) -> dict[str, object]:
    packages = [
        line.strip()
        for line in requirements.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return {
        "action": "one-time current-user runtime installation",
        "packages": packages,
        "package_source": "PyPI",
        "package_download_size": "resolver-dependent",
        "licenses": {
            "imageio-ffmpeg": "BSD-2-Clause",
            "mutagen": "GPL-2.0-or-later",
            "pathspec": "MPL-2.0",
            "Pillow": "HPND",
            "PyYAML": "MIT",
            "kokoro": "Apache-2.0",
            "misaki": "Apache-2.0",
            "soundfile": "BSD-3-Clause",
            "huggingface-hub": "Apache-2.0",
        },
        "runtime_destination": str(layout.runtime),
        "model": {
            "repository": MODEL_REPOSITORY,
            "revision": MODEL_REVISION,
            "approximate_bytes": 331_421_971,
            "license": "Apache-2.0",
            "destination": str(layout.model_repo),
        },
    }


def setup_main(argv: list[str], layout: RuntimeLayout) -> int:
    parser = argparse.ArgumentParser(prog="project-podcast setup-runtime")
    parser.add_argument("--base-python", type=Path, required=True)
    parser.add_argument("--model-source", type=Path)
    parser.add_argument("--preview-source", type=Path)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--allow-model-download", action="store_true")
    args = parser.parse_args(argv)
    requirements = Path(__file__).parents[1] / "runtime-requirements.txt"
    if not args.allow_network:
        print(
            json.dumps(
                installation_manifest(layout, requirements),
                ensure_ascii=False,
                indent=2,
            )
        )
        print(
            "Refusing installation without explicit --allow-network approval.",
            file=sys.stderr,
        )
        return 2
    if args.model_source is None and not args.allow_model_download:
        print(
            json.dumps(
                installation_manifest(layout, requirements),
                ensure_ascii=False,
                indent=2,
            )
        )
        print(
            "Provide --model-source for a local import or explicitly approve "
            "--allow-model-download.",
            file=sys.stderr,
        )
        return 2
    try:
        status = setup_runtime(
            layout,
            base_python=args.base_python,
            requirements=requirements,
            model_source=args.model_source,
            preview_source=args.preview_source,
            allow_network=args.allow_network,
            allow_model_download=args.allow_model_download,
        )
    except (OSError, PermissionError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 4
    print(json.dumps(status.to_dict(), ensure_ascii=False, indent=2))
    return 0
