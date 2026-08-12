from __future__ import annotations

import json
import os
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from project_podcast.runtime_paths import RuntimeLayout


REQUIRED_MANDARIN_VOICES = (
    "zf_xiaobei",
    "zf_xiaoni",
    "zf_xiaoxiao",
    "zf_xiaoyi",
    "zm_yunxi",
    "zm_yunjian",
    "zm_yunxia",
    "zm_yunyang",
)

RUNTIME_PROBE_TIMEOUT_SECONDS = 90


@dataclass(frozen=True)
class ComponentStatus:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class EngineStatus:
    status: str
    components: tuple[ComponentStatus, ...]
    action: str

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "components": [asdict(item) for item in self.components],
            "action": self.action,
        }


@dataclass(frozen=True)
class RuntimeStatus:
    status: str
    root: str
    components: tuple[ComponentStatus, ...]
    requires_network: bool
    action: str
    engines: dict[str, EngineStatus] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "root": self.root,
            "components": [asdict(item) for item in self.components],
            "requires_network": self.requires_network,
            "action": self.action,
            "engines": {
                name: engine.to_dict()
                for name, engine in sorted(self.engines.items())
            },
        }


def read_state(layout: RuntimeLayout) -> dict[str, object] | None:
    if not layout.state.is_file():
        return None
    try:
        payload = json.loads(layout.state.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid runtime state: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("invalid runtime state: top-level value must be an object")
    return payload


def write_state(layout: RuntimeLayout, payload: dict[str, object]) -> None:
    layout.root.mkdir(parents=True, exist_ok=True)
    temporary = layout.state.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(layout.state)


def probe_runtime(python: Path) -> dict[str, str]:
    code = (
        "import json,sys,importlib.metadata as m; "
        "import kokoro,imageio_ffmpeg; "
        "print(json.dumps({'python':sys.version.split()[0],"
        "'kokoro':m.version('kokoro'),'ffmpeg':imageio_ffmpeg.get_ffmpeg_exe()}))"
    )
    environment = {
        **os.environ,
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
    try:
        completed = subprocess.run(
            [str(python), "-c", code],
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            timeout=RUNTIME_PROBE_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}
    if completed.returncode != 0:
        return {"error": completed.stderr.strip() or "runtime probe failed"}
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"error": "runtime probe returned invalid JSON"}
    if not isinstance(payload, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in payload.items()
    ):
        return {"error": "runtime probe returned an invalid payload"}
    return payload


def probe_melo_runtime(python: Path) -> dict[str, str]:
    code = (
        "import json,sys,importlib.metadata as m; "
        "import melo,torch,transformers,soundfile; "
        "print(json.dumps({'python':sys.version.split()[0],"
        "'melotts':m.version('melotts'),'torch':m.version('torch')}))"
    )
    environment = {
        **os.environ,
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
    try:
        completed = subprocess.run(
            [str(python), "-c", code],
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            timeout=RUNTIME_PROBE_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}
    if completed.returncode != 0:
        return {"error": completed.stderr.strip() or "Melo runtime probe failed"}
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"error": "Melo runtime probe returned invalid JSON"}
    if not isinstance(payload, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in payload.items()
    ):
        return {"error": "Melo runtime probe returned an invalid payload"}
    return payload


def _state_component(layout: RuntimeLayout) -> ComponentStatus:
    try:
        payload = read_state(layout)
    except ValueError as exc:
        return ComponentStatus("state", False, str(exc))
    if payload is None:
        return ComponentStatus("state", True, "not present; physical checks are authoritative")
    return ComponentStatus("state", True, f"schema={payload.get('schema', 'unknown')}")


def _model_component(layout: RuntimeLayout) -> ComponentStatus:
    reference = layout.model_repo / "refs" / "main"
    if not reference.is_file():
        return ComponentStatus("model", False, f"missing {reference}")
    try:
        revision = reference.read_text(encoding="utf-8").strip()
    except OSError as exc:
        return ComponentStatus("model", False, f"cannot read {reference}: {exc}")
    snapshot = layout.model_repo / "snapshots" / revision
    required = [
        snapshot / "config.json",
        snapshot / "kokoro-v1_0.pth",
        *(snapshot / "voices" / f"{voice}.pt" for voice in REQUIRED_MANDARIN_VOICES),
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        return ComponentStatus("model", False, "missing " + ", ".join(missing))
    return ComponentStatus("model", True, f"hexgrad/Kokoro-82M@{revision}")


def _melo_model_component(layout: RuntimeLayout) -> ComponentStatus:
    required = [
        layout.melo_models / "MeloTTS-Chinese" / "config.json",
        layout.melo_models / "MeloTTS-Chinese" / "checkpoint.pth",
        layout.melo_models / "bert-base-multilingual-uncased" / "config.json",
        layout.melo_models / "bert-base-multilingual-uncased" / "pytorch_model.bin",
        layout.melo_models / "bert-base-multilingual-uncased" / "tokenizer_config.json",
        layout.melo_models / "bert-base-multilingual-uncased" / "vocab.txt",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        return ComponentStatus("models", False, "missing " + ", ".join(missing))
    return ComponentStatus("models", True, str(layout.melo_models))


def _inspect_melo(
    layout: RuntimeLayout,
    probe: Callable[[Path], dict[str, str] | None],
) -> EngineStatus:
    python_ok = layout.melo_python.is_file()
    python_component = ComponentStatus("python", python_ok, str(layout.melo_python))
    probe_result = probe(layout.melo_python) if python_ok else None
    dependencies_ok = bool(probe_result and "error" not in probe_result)
    if probe_result and "error" in probe_result:
        dependencies_detail = probe_result["error"]
    elif probe_result:
        dependencies_detail = json.dumps(probe_result, ensure_ascii=False, sort_keys=True)
    else:
        dependencies_detail = "not probed because Melo Python is missing"
    dependencies_component = ComponentStatus(
        "dependencies",
        dependencies_ok,
        dependencies_detail,
    )
    model_component = _melo_model_component(layout)
    components = (python_component, dependencies_component, model_component)
    ready = all(item.ok for item in components)
    any_present = layout.melo_runtime.exists() or layout.melo_models.exists()
    status = "ready" if ready else ("broken" if any_present else "missing")
    action = (
        "MeloTTS is ready for all projects."
        if status == "ready"
        else "Run setup-melo-runtime only after explicit dependency and model approvals."
    )
    return EngineStatus(status, components, action)


def inspect_runtime(
    layout: RuntimeLayout,
    *,
    probe: Callable[[Path], dict[str, str] | None] = probe_runtime,
    melo_probe: Callable[[Path], dict[str, str] | None] = probe_melo_runtime,
) -> RuntimeStatus:
    kokoro_python = layout.active_kokoro_python
    python_ok = kokoro_python.is_file()
    python_component = ComponentStatus("python", python_ok, str(kokoro_python))

    probe_result = probe(kokoro_python) if python_ok else None
    dependencies_ok = bool(probe_result and "error" not in probe_result)
    if probe_result and "error" in probe_result:
        dependencies_detail = probe_result["error"]
    elif probe_result:
        dependencies_detail = json.dumps(probe_result, ensure_ascii=False, sort_keys=True)
    else:
        dependencies_detail = "not probed because shared Python is missing"
    dependencies_component = ComponentStatus(
        "dependencies",
        dependencies_ok,
        dependencies_detail,
    )
    model_component = _model_component(layout)
    state_component = _state_component(layout)
    components = (
        python_component,
        dependencies_component,
        model_component,
        state_component,
    )

    required_ok = all(item.ok for item in components)
    any_present = kokoro_python.exists() or layout.model_repo.exists() or layout.state.exists()
    status = "ready" if required_ok else ("broken" if any_present else "missing")
    action = (
        "All projects can reuse this runtime; no installation approval is needed."
        if status == "ready"
        else "Run setup-runtime only after explicit approval."
    )
    kokoro_engine = EngineStatus(status, components, action)
    melo_engine = _inspect_melo(layout, melo_probe)
    return RuntimeStatus(
        status=status,
        root=str(layout.root),
        components=components,
        requires_network=False,
        action=action,
        engines={"kokoro": kokoro_engine, "melo": melo_engine},
    )
