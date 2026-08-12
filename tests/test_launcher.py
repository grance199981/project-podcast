import json
import os
import subprocess
import sys
from pathlib import Path

from project_podcast.launcher import ExecutionPlan, choose_execution
from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import RuntimeStatus


ROOT = Path(__file__).parents[1]
WRAPPER = ROOT / "skill" / "project-podcast" / "scripts" / "project_podcast.py"


def _status(value: str) -> RuntimeStatus:
    return RuntimeStatus(value, "C:/shared", (), False, "action")


def test_status_command_is_always_handled_locally(tmp_path):
    plan = choose_execution(
        ["runtime-status"],
        RuntimeLayout.from_root(tmp_path),
        _status("missing"),
    )

    assert plan == ExecutionPlan("local", ())


def test_setup_command_is_always_handled_locally(tmp_path):
    plan = choose_execution(
        ["setup-runtime", "--allow-network"],
        RuntimeLayout.from_root(tmp_path),
        _status("missing"),
    )

    assert plan == ExecutionPlan("local", ())


def test_melo_setup_command_is_always_handled_locally(tmp_path):
    plan = choose_execution(
        ["setup-melo-runtime"],
        RuntimeLayout.from_root(tmp_path),
        _status("ready"),
    )

    assert plan == ExecutionPlan("local", ())


def test_normal_command_delegates_when_ready(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)

    plan = choose_execution(["options"], layout, _status("ready"))

    assert plan.kind == "delegate"
    assert plan.command[0] == str(layout.python)
    assert plan.command[-2:] == ("--shared-runtime", "options")


def test_normal_command_stops_without_project_local_install(tmp_path):
    plan = choose_execution(["synthesize"], RuntimeLayout.from_root(tmp_path), _status("missing"))

    assert plan.kind == "error"
    assert "setup-runtime" in plan.message
    assert "pip install" not in plan.message


def test_wrapper_reports_missing_global_runtime_as_json(tmp_path):
    environment = {
        **os.environ,
        "PROJECT_PODCAST_HOME": str(tmp_path / "missing global runtime"),
        "PYTHONPATH": str(ROOT / "skill" / "project-podcast" / "scripts"),
    }

    result = subprocess.run(
        [sys.executable, str(WRAPPER), "runtime-status"],
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "missing"
    assert payload["root"] == str((tmp_path / "missing global runtime").resolve())


def test_wrapper_refuses_normal_command_without_global_runtime(tmp_path):
    environment = {
        **os.environ,
        "PROJECT_PODCAST_HOME": str(tmp_path / "missing global runtime"),
        "PYTHONPATH": str(ROOT / "skill" / "project-podcast" / "scripts"),
    }

    result = subprocess.run(
        [sys.executable, str(WRAPPER), "options"],
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 4
    assert "setup-runtime" in result.stderr
    assert "pip install -e" not in result.stderr
