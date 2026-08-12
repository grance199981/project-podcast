# Project Podcast User-Global Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make one approved, offline Kokoro runtime and model cache available to every project owned by the current Windows user without repeated installation prompts.

**Architecture:** Keep the installed Skill as the code source and add a standard-library launcher that discovers `%LOCALAPPDATA%\ProjectPodcast`, handles status/setup commands before third-party imports, and re-executes normal commands with the dedicated shared Python. Split path/state resolution, health probing, setup/migration, and process dispatch into focused modules; keep project inputs and generated episodes in their project directories.

**Tech Stack:** Python 3.12 standard library, `venv`, subprocess argument arrays, atomic JSON writes, Kokoro 0.9.4, Hugging Face offline cache, imageio-ffmpeg, pytest, Git

---

## File map

- Create `skill/project-podcast/scripts/project_podcast/runtime_paths.py`: resolve the per-user layout and configure shared offline cache variables.
- Create `skill/project-podcast/scripts/project_podcast/runtime_status.py`: define structured component/status records, read/write state, and probe the real runtime.
- Create `skill/project-podcast/scripts/project_podcast/runtime_setup.py`: enforce the setup lock, create the venv, install pinned dependencies, and atomically import a local Kokoro cache.
- Create `skill/project-podcast/scripts/project_podcast/launcher.py`: parse bootstrap commands and choose local handling, shared-runtime delegation, or an actionable failure.
- Create `skill/project-podcast/scripts/runtime-requirements.txt`: pin the approved direct runtime dependencies.
- Modify `skill/project-podcast/scripts/project_podcast.py`: remain standard-library-only until delegation is complete.
- Modify `skill/project-podcast/scripts/project_podcast/tts/kokoro.py`: configure the shared cache before importing Kokoro and improve global-runtime errors.
- Modify `skill/project-podcast/SKILL.md`: require `runtime-status`, describe one-time approval, and forbid project-local reinstallation.
- Modify `skill/project-podcast/references/file-formats.md`: document the shared state schema and directory boundary.
- Modify `README.md`: document development and user-global setup commands.
- Create `tests/test_runtime_paths.py`, `tests/test_runtime_status.py`, `tests/test_runtime_setup.py`, and `tests/test_launcher.py`.
- Modify `tests/test_tts.py`, `tests/test_cli_e2e.py`, and `tests/test_skill_contract.py` for regression coverage.

## Batch 1: Read-only runtime discovery

### Task 1: Resolve the current-user runtime layout

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/runtime_paths.py`
- Test: `tests/test_runtime_paths.py`

- [ ] **Step 1: Write the failing path and environment tests**

```python
import os
from pathlib import Path

from project_podcast.runtime_paths import RuntimeLayout, configure_offline_environment


def test_layout_defaults_to_current_users_local_app_data(monkeypatch, tmp_path):
    monkeypatch.delenv("PROJECT_PODCAST_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local Data"))
    layout = RuntimeLayout.resolve()
    assert layout.root == (tmp_path / "Local Data" / "ProjectPodcast").resolve()
    assert layout.python == layout.runtime / "Scripts" / "python.exe"
    assert layout.model_repo.name == "models--hexgrad--Kokoro-82M"


def test_explicit_home_supports_chinese_and_spaces(monkeypatch, tmp_path):
    root = tmp_path / "播客 模型"
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(root))
    assert RuntimeLayout.resolve().root == root.resolve()


def test_offline_environment_points_to_shared_cache(monkeypatch, tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    configure_offline_environment(layout)
    assert layout.huggingface == Path(os.environ["HF_HOME"])
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
```

- [ ] **Step 2: Run the focused test and confirm the module is missing**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_paths.py -q`

Expected: FAIL during collection with `ModuleNotFoundError: project_podcast.runtime_paths`.

- [ ] **Step 3: Implement the immutable layout and offline environment function**

```python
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
        root = root.expanduser().resolve()
        runtime = root / "runtime"
        huggingface = root / "models" / "huggingface"
        return cls(
            root=root,
            runtime=runtime,
            python=runtime / "Scripts" / "python.exe",
            huggingface=huggingface,
            model_repo=huggingface / "hub" / "models--hexgrad--Kokoro-82M",
            previews=root / "voice-previews",
            state=root / "state.json",
            lock=root / "setup.lock",
        )

    @classmethod
    def resolve(cls) -> "RuntimeLayout":
        override = os.environ.get("PROJECT_PODCAST_HOME")
        if override:
            return cls.from_root(Path(override))
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            raise RuntimeError("LOCALAPPDATA is unavailable; set PROJECT_PODCAST_HOME explicitly")
        return cls.from_root(Path(local) / "ProjectPodcast")


def configure_offline_environment(layout: RuntimeLayout) -> None:
    os.environ["HF_HOME"] = str(layout.huggingface)
    os.environ["HF_HUB_CACHE"] = str(layout.huggingface / "hub")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
```

- [ ] **Step 4: Run the focused test and commit**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_paths.py -q`

Expected: `3 passed`.

```powershell
git add skill/project-podcast/scripts/project_podcast/runtime_paths.py tests/test_runtime_paths.py
git commit -m "feat: resolve shared podcast runtime paths"
```

### Task 2: Report trustworthy runtime health

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/runtime_status.py`
- Test: `tests/test_runtime_status.py`

- [ ] **Step 1: Write failing tests for missing, ready, broken, and atomic state behavior**

```python
import json

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import inspect_runtime, write_state


def test_missing_runtime_lists_python_and_model(tmp_path):
    status = inspect_runtime(RuntimeLayout.from_root(tmp_path), probe=lambda _: None)
    assert status.status == "missing"
    assert {item.name for item in status.components if not item.ok} >= {"python", "model"}
    assert status.requires_network is False


def test_ready_requires_real_probe_and_model_files(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    snapshot = layout.model_repo / "snapshots" / "revision"
    (snapshot / "voices").mkdir(parents=True)
    (snapshot / "config.json").write_text("{}", encoding="utf-8")
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"weights")
    (snapshot / "voices" / "zm_yunyang.pt").write_bytes(b"voice")
    probe = lambda _: {"python": "3.12.13", "kokoro": "0.9.4", "ffmpeg": "bundled"}
    assert inspect_runtime(layout, probe=probe).status == "ready"


def test_failed_probe_marks_existing_runtime_broken(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    assert inspect_runtime(layout, probe=lambda _: {"error": "cannot import kokoro"}).status == "broken"


def test_state_write_is_valid_json_and_leaves_no_temporary_file(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    write_state(layout, {"schema": 1, "status": "ready"})
    assert json.loads(layout.state.read_text(encoding="utf-8"))["status"] == "ready"
    assert not layout.state.with_suffix(".json.tmp").exists()
```

- [ ] **Step 2: Run tests and verify failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_status.py -q`

Expected: FAIL with the missing `runtime_status` module.

- [ ] **Step 3: Implement status records, subprocess probing, model validation, and atomic state writes**

Implement these public interfaces exactly:

```python
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from project_podcast.runtime_paths import RuntimeLayout


@dataclass(frozen=True)
class ComponentStatus:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class RuntimeStatus:
    status: str
    root: str
    components: tuple[ComponentStatus, ...]
    requires_network: bool
    action: str

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "root": self.root,
            "components": [asdict(item) for item in self.components],
            "requires_network": self.requires_network,
            "action": self.action,
        }


def probe_runtime(python: Path) -> dict[str, str]:
    code = (
        "import json,sys,importlib.metadata as m; import kokoro,imageio_ffmpeg; "
        "print(json.dumps({'python':sys.version.split()[0],"
        "'kokoro':m.version('kokoro'),'ffmpeg':imageio_ffmpeg.get_ffmpeg_exe()}))"
    )
    completed = subprocess.run([str(python), "-c", code], text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        return {"error": completed.stderr.strip() or "runtime probe failed"}
    return json.loads(completed.stdout)


def inspect_runtime(
    layout: RuntimeLayout,
    *,
    probe: Callable[[Path], dict[str, str] | None] = probe_runtime,
) -> RuntimeStatus:
    components: list[ComponentStatus] = []
    python_exists = layout.python.is_file()
    components.append(ComponentStatus("python", python_exists, str(layout.python)))

    probe_result = probe(layout.python) if python_exists else None
    probe_ok = bool(probe_result and "error" not in probe_result)
    probe_detail = json.dumps(probe_result, ensure_ascii=False) if probe_result else "not probed"
    components.append(ComponentStatus("dependencies", probe_ok, probe_detail))

    snapshots = sorted((layout.model_repo / "snapshots").glob("*"))
    snapshot = snapshots[0] if len(snapshots) == 1 else None
    required = (
        snapshot / "config.json" if snapshot else None,
        snapshot / "kokoro-v1_0.pth" if snapshot else None,
        snapshot / "voices" / "zm_yunyang.pt" if snapshot else None,
    )
    model_ok = snapshot is not None and all(path and path.is_file() for path in required)
    components.append(ComponentStatus("model", model_ok, str(snapshot or layout.model_repo)))

    all_ok = all(item.ok for item in components)
    any_present = python_exists or layout.model_repo.exists() or layout.state.exists()
    value = "ready" if all_ok else ("broken" if any_present else "missing")
    action = (
        "All projects can reuse this runtime; no installation approval is needed."
        if value == "ready"
        else "Run setup-runtime only after explicit approval."
    )
    return RuntimeStatus(value, str(layout.root), tuple(components), False, action)


def write_state(layout: RuntimeLayout, payload: dict[str, object]) -> None:
    layout.root.mkdir(parents=True, exist_ok=True)
    temporary = layout.state.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(layout.state)
```

`inspect_runtime` must validate `config.json`, `kokoro-v1_0.pth`, `voices/zm_yunyang.pt`, one snapshot directory, the Python probe, and optional `state.json`. Return `missing` when no runtime exists, `broken` when files exist but a check fails, and `ready` only when every required component is usable. Do not report network as required merely because repair may later choose a download.

- [ ] **Step 4: Run discovery tests and commit Batch 1**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_paths.py tests/test_runtime_status.py -q`

Expected: all tests pass.

```powershell
git add skill/project-podcast/scripts/project_podcast/runtime_status.py tests/test_runtime_status.py
git commit -m "feat: inspect shared podcast runtime health"
```

## Batch 2: Launcher and one-time setup

### Task 3: Route every project through the shared runtime

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/launcher.py`
- Modify: `skill/project-podcast/scripts/project_podcast.py`
- Test: `tests/test_launcher.py`
- Modify: `tests/test_cli_e2e.py`

- [ ] **Step 1: Write failing launcher selection tests**

```python
from project_podcast.launcher import ExecutionPlan, choose_execution
from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import RuntimeStatus


def status(value: str) -> RuntimeStatus:
    return RuntimeStatus(value, "C:/shared", (), False, "action")


def test_status_command_is_always_handled_locally(tmp_path):
    plan = choose_execution(["runtime-status"], RuntimeLayout.from_root(tmp_path), status("missing"))
    assert plan == ExecutionPlan("local", ())


def test_normal_command_delegates_when_ready(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    plan = choose_execution(["options"], layout, status("ready"))
    assert plan.kind == "delegate"
    assert plan.command[0] == str(layout.python)
    assert plan.command[-1] == "options"


def test_normal_command_stops_without_project_local_install(tmp_path):
    plan = choose_execution(["synthesize"], RuntimeLayout.from_root(tmp_path), status("missing"))
    assert plan.kind == "error"
    assert "setup-runtime" in plan.message
```

- [ ] **Step 2: Run tests and verify the missing launcher failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_launcher.py -q`

Expected: FAIL during import.

- [ ] **Step 3: Implement pure dispatch selection and the standard-library wrapper**

Expose:

```python
@dataclass(frozen=True)
class ExecutionPlan:
    kind: str
    command: tuple[str, ...]
    message: str = ""


def choose_execution(argv: list[str], layout: RuntimeLayout, status: RuntimeStatus) -> ExecutionPlan:
    command = argv[0] if argv else ""
    if command in {"runtime-status", "setup-runtime"}:
        return ExecutionPlan("local", ())
    if status.status != "ready":
        return ExecutionPlan("error", (), "Shared runtime is not ready; run runtime-status, then setup-runtime after approval")
    script = Path(__file__).parents[1] / "project_podcast.py"
    return ExecutionPlan("delegate", (str(layout.python), str(script), "--shared-runtime", *argv))
```

Make `scripts/project_podcast.py` import only `launcher.main` at process start. `launcher.main` must:

- parse and remove internal `--shared-runtime`;
- handle `runtime-status` locally and print UTF-8 JSON;
- reserve `setup-runtime` for Task 4;
- when delegated, call `configure_offline_environment(layout)` before importing `project_podcast.cli`;
- use `subprocess.run(list(plan.command), check=False)` and return the child exit code;
- print status/actionable failures to stderr without mentioning `pip install` in the current project.

- [ ] **Step 4: Add an end-to-end test proving a missing global runtime does not inspect current Python**

```python
def test_wrapper_reports_global_runtime_instead_of_current_python(tmp_path):
    env = {**os.environ, "PROJECT_PODCAST_HOME": str(tmp_path / "missing")}
    script = Path(__file__).parents[1] / "skill" / "project-podcast" / "scripts" / "project_podcast.py"
    result = subprocess.run([sys.executable, str(script), "options"], env=env, text=True, capture_output=True)
    assert result.returncode == 4
    assert "setup-runtime" in result.stderr
    assert "pip install -e" not in result.stderr
```

- [ ] **Step 5: Run launcher and CLI tests, then commit**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_launcher.py tests/test_cli_e2e.py -q`

Expected: all tests pass.

```powershell
git add skill/project-podcast/scripts/project_podcast/launcher.py skill/project-podcast/scripts/project_podcast.py tests/test_launcher.py tests/test_cli_e2e.py
git commit -m "feat: route podcast commands through shared runtime"
```

### Task 4: Create and populate the runtime only after approval

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/runtime_setup.py`
- Create: `skill/project-podcast/scripts/runtime-requirements.txt`
- Modify: `skill/project-podcast/scripts/project_podcast/launcher.py`
- Test: `tests/test_runtime_setup.py`

- [ ] **Step 1: Add exact direct dependency pins**

```text
imageio-ffmpeg==0.6.0
mutagen==1.48.1
pathspec==0.12.1
Pillow==12.3.0
PyYAML==6.0.3
kokoro==0.9.4
misaki[zh]==0.9.4
soundfile==0.14.0
huggingface-hub==1.27.0
```

- [ ] **Step 2: Write failing setup, cache validation, atomic copy, and locking tests**

```python
import pytest

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_setup import SetupLock, build_install_commands, import_model_cache


def test_install_requires_explicit_network_flag(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    with pytest.raises(PermissionError, match="allow-network"):
        build_install_commands(layout, tmp_path / "python.exe", tmp_path / "requirements.txt", False)


def test_install_commands_use_argument_arrays_and_shared_venv(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "含 空格")
    commands = build_install_commands(layout, tmp_path / "python.exe", tmp_path / "requirements.txt", True)
    assert commands[0] == [str(tmp_path / "python.exe"), "-m", "venv", str(layout.runtime)]
    assert commands[1][:4] == [str(layout.python), "-m", "pip", "install"]


def test_model_download_requires_a_separate_explicit_flag(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    with pytest.raises(PermissionError, match="allow-model-download"):
        build_model_download_command(layout, False)


def test_import_model_cache_validates_and_atomically_copies(tmp_path):
    source = make_model_repo(tmp_path / "source")
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    result = import_model_cache(source, layout)
    assert result.revision == "revision"
    assert (layout.model_repo / "snapshots" / "revision" / "kokoro-v1_0.pth").is_file()
    assert not layout.model_repo.with_name(layout.model_repo.name + ".importing").exists()


def make_model_repo(root):
    snapshot = root / "snapshots" / "revision"
    (snapshot / "voices").mkdir(parents=True)
    (root / "refs").mkdir(parents=True)
    (root / "refs" / "main").write_text("revision", encoding="utf-8")
    (snapshot / "config.json").write_text("{}", encoding="utf-8")
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"weights")
    (snapshot / "voices" / "zm_yunyang.pt").write_bytes(b"voice")
    return root


def test_setup_lock_rejects_live_second_owner(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    with SetupLock(layout.lock, stale_after_seconds=300):
        with pytest.raises(RuntimeError, match="already in progress"):
            with SetupLock(layout.lock, stale_after_seconds=300):
                pass
```

- [ ] **Step 3: Run tests and verify failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_setup.py -q`

Expected: FAIL because `runtime_setup` does not exist.

- [ ] **Step 4: Implement guarded setup primitives**

Expose these interfaces:

```python
import json
import os
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import RuntimeStatus, inspect_runtime, probe_runtime, write_state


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
        raise PermissionError("dependency installation requires explicit --allow-network approval")
    return [
        [str(base_python), "-m", "venv", str(layout.runtime)],
        [str(layout.python), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(requirements)],
    ]


def build_model_download_command(layout: RuntimeLayout, allow_model_download: bool) -> list[str]:
    if not allow_model_download:
        raise PermissionError("model download requires explicit --allow-model-download approval")
    revision = "f3ff3571791e39611d31c381e3a41a3af07b4987"
    code = (
        "from pathlib import Path; from huggingface_hub import snapshot_download; "
        f"revision='{revision}'; "
        "snapshot=Path(snapshot_download(repo_id='hexgrad/Kokoro-82M', revision=revision)); "
        "refs=snapshot.parents[1]/'refs'; refs.mkdir(parents=True, exist_ok=True); "
        "(refs/'main').write_text(revision, encoding='utf-8')"
    )
    return [str(layout.python), "-c", code]


class SetupLock:
    def __init__(self, path: Path, *, stale_after_seconds: int) -> None:
        self.path = path
        self.stale_after_seconds = stale_after_seconds

    def __enter__(self) -> "SetupLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            age = time.time() - float(payload["created"])
            if age <= self.stale_after_seconds or _pid_is_running(int(payload["pid"])):
                raise RuntimeError("runtime setup is already in progress")
            self.path.unlink()
        descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "created": time.time()}, handle)
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.path.unlink(missing_ok=True)


def _pid_is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def validate_model_repo(source: Path) -> tuple[str, int]:
    revision = (source / "refs" / "main").read_text(encoding="utf-8").strip()
    snapshot = source / "snapshots" / revision
    required = (
        snapshot / "config.json",
        snapshot / "kokoro-v1_0.pth",
        snapshot / "voices" / "zm_yunyang.pt",
    )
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
        raise RuntimeError(f"incomplete prior model import requires inspection: {importing}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, importing)
    validate_model_repo(importing)
    importing.replace(destination)
    return ImportedModel(revision, total, str(destination))


def import_voice_previews(source: Path, layout: RuntimeLayout) -> int:
    files = sorted(source.glob("*.wav"))
    if not files:
        raise ValueError("preview source contains no WAV files")
    layout.previews.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.copy2(path, layout.previews / path.name)
    return len(files)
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
) -> RuntimeStatus:
    with SetupLock(layout.lock, stale_after_seconds=1800):
        for command in build_install_commands(layout, base_python, requirements, allow_network):
            completed = runner(command, text=True, capture_output=True, check=False)
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr.strip() or "runtime dependency installation failed")
        if model_source is not None:
            imported = import_model_cache(model_source, layout)
            model_source_kind = "local-model-import"
        else:
            command = build_model_download_command(layout, allow_model_download)
            environment = {**os.environ, "HF_HOME": str(layout.huggingface), "HF_HUB_OFFLINE": "0"}
            completed = runner(command, env=environment, text=True, capture_output=True, check=False)
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr.strip() or "approved model download failed")
            revision, total = validate_model_repo(layout.model_repo)
            imported = ImportedModel(revision, total, str(layout.model_repo))
            model_source_kind = "approved-model-download"
        preview_count = import_voice_previews(preview_source, layout) if preview_source else 0
        status = inspect_runtime(layout)
        if status.status != "ready":
            raise RuntimeError(json.dumps(status.to_dict(), ensure_ascii=False))
        now = datetime.now(timezone.utc).isoformat()
        write_state(
            layout,
            {
                "schema": 1,
                "status": "ready",
                "runtime": probe_runtime(layout.python),
                "model": asdict(imported),
                "model_repository": "hexgrad/Kokoro-82M",
                "model_license": "Apache-2.0",
                "voices": [
                    "zf_xiaobei", "zf_xiaoni", "zf_xiaoxiao", "zf_xiaoyi",
                    "zm_yunxi", "zm_yunjian", "zm_yunxia", "zm_yunyang",
                ],
                "preview_count": preview_count,
                "installed_at": now,
                "last_health_check_at": now,
                "source": model_source_kind,
            },
        )
        return status
```

Use exclusive file creation for the lock and store PID plus UTC timestamp. Treat the lock as stale only after the configured age and when its PID is not running. Copy the model repository to `<name>.importing`, validate the copy, then rename it to the final destination. Never delete or modify the source cache. Run both install commands with `check=False`, stop on nonzero status, run `inspect_runtime`, and write `state.json` only when the result is `ready`.

- [ ] **Step 5: Wire `setup-runtime` into the launcher with explicit arguments**

Support:

```text
setup-runtime --base-python <python.exe> [--model-source <models--hexgrad--Kokoro-82M> | --allow-model-download] --preview-source <wav-directory> --allow-network
```

Without `--allow-network`, print the exact dependency list, PyPI as source, approximate dependency download size as unknown/resolver-dependent, licenses from the approved design context, destination, and a refusal message. Do not invoke pip. `--model-source` and `--preview-source` perform local-only imports and never enable a download. If no `--model-source` is provided, require the independent `--allow-model-download` flag and report `hexgrad/Kokoro-82M`, revision `f3ff3571791e39611d31c381e3a41a3af07b4987`, approximately 331 MB, Apache-2.0, Hugging Face, and the shared destination before approval. Extend the tests to assert that `import_voice_previews` copies only top-level `.wav` files into `layout.previews`.

- [ ] **Step 6: Run setup tests and commit Batch 2**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_runtime_setup.py tests/test_launcher.py tests/test_cli_e2e.py -q`

Expected: all tests pass.

```powershell
git add skill/project-podcast/scripts/project_podcast/runtime_setup.py skill/project-podcast/scripts/project_podcast/launcher.py skill/project-podcast/scripts/runtime-requirements.txt tests/test_runtime_setup.py
git commit -m "feat: install and migrate shared podcast runtime"
```

## Batch 3: Offline backend contract and Skill behavior

### Task 5: Enforce the shared cache at the Kokoro boundary

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/tts/kokoro.py`
- Modify: `tests/test_tts.py`

- [ ] **Step 1: Write failing environment and error-contract tests**

```python
def test_kokoro_configures_shared_offline_cache_before_pipeline(monkeypatch, tmp_path):
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(tmp_path / "shared"))
    observed = {}
    fake_module = types.SimpleNamespace(KPipeline=lambda **_: observed.update(os.environ) or FakePipeline())
    monkeypatch.setitem(sys.modules, "kokoro", fake_module)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object() if name == "kokoro" else None)
    KokoroBackend()
    assert observed["HF_HOME"] == str((tmp_path / "shared" / "models" / "huggingface").resolve())
    assert observed["HF_HUB_OFFLINE"] == "1"


def test_kokoro_missing_extra_points_to_global_setup(monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda _: None)
    with pytest.raises(RuntimeError, match="setup-runtime"):
        KokoroBackend()
```

- [ ] **Step 2: Run the focused tests and verify the old error contract fails**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_tts.py -q`

Expected: FAIL because the backend currently suggests project-local `pip install -e` and does not configure the shared root itself.

- [ ] **Step 3: Configure the shared offline environment before importing `KPipeline`**

At the beginning of `KokoroBackend.__init__`, resolve `RuntimeLayout`, call `configure_offline_environment`, then check/import Kokoro. Replace the old project-local installation message with:

```text
The shared Kokoro runtime is unavailable. Run runtime-status and request approval before setup-runtime; no project-local install was attempted.
```

Keep `HF_HUB_OFFLINE=1` throughout pipeline construction and synthesis instead of restoring a possibly online value after initialization.

- [ ] **Step 4: Run TTS and privacy regressions, then commit**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_tts.py tests/test_privacy.py -q`

Expected: all tests pass.

```powershell
git add skill/project-podcast/scripts/project_podcast/tts/kokoro.py tests/test_tts.py
git commit -m "fix: keep shared Kokoro synthesis offline"
```

### Task 6: Teach future Codex runs to reuse the global runtime

**Files:**
- Modify: `skill/project-podcast/SKILL.md`
- Modify: `skill/project-podcast/references/file-formats.md`
- Modify: `README.md`
- Modify: `tests/test_skill_contract.py`

- [ ] **Step 1: Add failing contract assertions**

```python
def test_skill_uses_one_user_global_runtime_without_repeat_approval():
    text = SKILL.read_text(encoding="utf-8")
    for phrase in (
        "runtime-status",
        "%LOCALAPPDATA%\\ProjectPodcast",
        "所有项目复用",
        "不再重复请求批准",
        "不得安装到当前项目",
        "setup-runtime",
    ):
        assert phrase in text
    assert text.index("runtime-status") < text.index("synthesize")
```

- [ ] **Step 2: Run the contract test and verify failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_skill_contract.py -q`

Expected: FAIL because the global runtime contract is not documented.

- [ ] **Step 3: Update the Skill workflow and references**

Add a concise “Shared local runtime” section before synthesis:

```markdown
Run `runtime-status` before requesting any TTS installation. The current-user runtime lives at `%LOCALAPPDATA%\ProjectPodcast` and is reused by all projects. When status is `ready`, proceed offline without asking again. When it is `missing` or `broken`, report the exact components and request approval before `setup-runtime`. Never install Kokoro or its model into the current project as a fallback.
```

Document the `state.json` fields and shared/project data boundary in `file-formats.md`. Tell the Skill to reuse `%LOCALAPPDATA%\ProjectPodcast\voice-previews` for voice selection and regenerate it only when the user requests new voices. Replace README project-local production installation directions with the launcher commands, while retaining the repository venv only for development/tests.

- [ ] **Step 4: Run contract tests and commit Batch 3**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_skill_contract.py -q`

Expected: all tests pass.

```powershell
git add skill/project-podcast/SKILL.md skill/project-podcast/references/file-formats.md README.md tests/test_skill_contract.py
git commit -m "docs: reuse one local podcast runtime"
```

## Batch 4: Verification, installation, and two-project acceptance

### Task 7: Complete automated verification and sync the installed Skill

**Files:**
- Modify only files required by failing regressions.
- Install from: `skill/project-podcast/`
- Install to: `C:\Users\zijia\.codex\skills\project-podcast\`

- [ ] **Step 1: Run all tests**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest -q`

Expected: the original 81 tests plus all new runtime tests pass.

- [ ] **Step 2: Run the official Skill validator**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -X utf8 C:\Users\zijia\.codex\skills\.system\skill-creator\scripts\quick_validate.py skill\project-podcast`

Expected: `Skill is valid!`.

- [ ] **Step 3: Sync only installable Skill files after requesting filesystem approval**

Copy `skill/project-podcast` to `C:\Users\zijia\.codex\skills\project-podcast`. Exclude `__pycache__` and `.pyc`; do not copy `.models`, tests, development docs, generated episodes, worktrees, or repository previews.

- [ ] **Step 4: Validate and hash-compare the installed copy**

Run `quick_validate.py` against the installed directory, then compare recursive SHA-256 manifests of source and installed files while excluding only `__pycache__` and `.pyc`.

Expected: both validations pass and hash differences equal zero.

- [ ] **Step 5: Commit any verification fixes**

```powershell
git add skill tests README.md
git commit -m "test: verify shared podcast runtime"
```

Skip this commit when no tracked file changed.

### Task 8: Perform the one-time approved setup and cross-project acceptance

**External state:**
- Create: `%LOCALAPPDATA%\ProjectPodcast\`
- Read-only source: `D:\Doctor\杂七杂八\project-podcast-skill\.models\huggingface\hub\models--hexgrad--Kokoro-82M\`
- Preserve: `D:\Doctor\杂七杂八\.venv_pp312\` and the source `.models` directory

- [ ] **Step 1: Show the exact one-time installation action and request approval**

Report:

- dependencies from `runtime-requirements.txt`, downloaded from PyPI under their published licenses;
- base Python `C:\Users\zijia\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe` (Python 3.12);
- destination `%LOCALAPPDATA%\ProjectPodcast\runtime`;
- local Kokoro source cache, 331,421,971 bytes, Apache-2.0 model repository;
- destination `%LOCALAPPDATA%\ProjectPodcast\models\huggingface`;
- local curated preview source `D:\Doctor\杂七杂八\project-podcast-skill\voice-previews\kokoro-expanded`;
- destination `%LOCALAPPDATA%\ProjectPodcast\voice-previews`;
- no model download is planned.

Do not run setup until the user explicitly approves this action.

- [ ] **Step 2: Run setup with the approved network flag and local model source**

```powershell
python C:\Users\zijia\.codex\skills\project-podcast\scripts\project_podcast.py setup-runtime `
  --base-python C:\Users\zijia\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe `
  --model-source D:\Doctor\杂七杂八\project-podcast-skill\.models\huggingface\hub\models--hexgrad--Kokoro-82M `
  --preview-source D:\Doctor\杂七杂八\project-podcast-skill\voice-previews\kokoro-expanded `
  --allow-network
```

Expected: final JSON status is `ready`; the source model cache remains unchanged.

- [ ] **Step 3: Verify status from two unrelated working directories**

Create two temporary directories, each with a small README. From each directory run the installed Skill's `runtime-status` and `options` commands with ordinary system/Codex Python.

Expected: both report the same `%LOCALAPPDATA%\ProjectPodcast` root, list `kokoro`, and contain no installation or download prompt.

- [ ] **Step 4: Verify offline synthesis and both final formats**

With `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`, synthesize one short Chinese solo script from project A with `zm_yunyang` at speed `0.80`, export MP3, and export a burned-subtitle MP4 from project B. Decode both with bundled FFmpeg using `-v error -i <file> -f null NUL`.

Expected: both decode with no errors; the MP4 is H.264/AAC 1280×720 and contains visibly burned Chinese subtitles.

- [ ] **Step 5: Verify the privacy boundary**

Recursively list `%LOCALAPPDATA%\ProjectPodcast` and assert it contains only runtime packages, model cache, previews, `state.json`, and setup diagnostics. Confirm neither test README, script text, fact cards, nor final MP3/MP4 exists under the shared root.

- [ ] **Step 6: Set the batch checkpoint**

Report shared root, Python/Kokoro/FFmpeg versions, model revision `f3ff3571791e39611d31c381e3a41a3af07b4987`, automated test count, Skill hash comparison, two-project reuse result, and final acceptance media paths. Preserve the original project-local environment and model cache until the user separately asks to remove them.

## Final branch integration

After all four batches pass, use `superpowers:finishing-a-development-branch`. Offer local merge, push/PR, keep branch, or discard. If the user chooses local merge, fast-forward or merge into `main`, rerun the complete automated verification on merged `main`, resync the installed Skill from merged source, and remove only the exact feature worktree and merged feature branch.
