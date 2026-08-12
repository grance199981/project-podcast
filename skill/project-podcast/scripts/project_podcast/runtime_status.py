from __future__ import annotations

import json
import os
import subprocess
from dataclasses import asdict, dataclass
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
            timeout=30,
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


def inspect_runtime(
    layout: RuntimeLayout,
    *,
    probe: Callable[[Path], dict[str, str] | None] = probe_runtime,
) -> RuntimeStatus:
    python_ok = layout.python.is_file()
    python_component = ComponentStatus("python", python_ok, str(layout.python))

    probe_result = probe(layout.python) if python_ok else None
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
    any_present = layout.python.exists() or layout.model_repo.exists() or layout.state.exists()
    status = "ready" if required_ok else ("broken" if any_present else "missing")
    action = (
        "All projects can reuse this runtime; no installation approval is needed."
        if status == "ready"
        else "Run setup-runtime only after explicit approval."
    )
    return RuntimeStatus(
        status=status,
        root=str(layout.root),
        components=components,
        requires_network=False,
        action=action,
    )
