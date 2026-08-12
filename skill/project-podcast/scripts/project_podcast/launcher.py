from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from project_podcast.runtime_paths import RuntimeLayout, configure_offline_environment
from project_podcast.runtime_status import RuntimeStatus, inspect_runtime


@dataclass(frozen=True)
class ExecutionPlan:
    kind: str
    command: tuple[str, ...]
    message: str = ""


def choose_execution(
    argv: list[str],
    layout: RuntimeLayout,
    status: RuntimeStatus,
) -> ExecutionPlan:
    command = argv[0] if argv else ""
    if command in {"runtime-status", "setup-runtime", "setup-melo-runtime"}:
        return ExecutionPlan("local", ())
    if status.status != "ready":
        return ExecutionPlan(
            "error",
            (),
            "Shared Project Podcast runtime is not ready. Run runtime-status, then "
            "request approval before setup-runtime; no project-local install was attempted.",
        )
    wrapper = Path(__file__).parents[1] / "project_podcast.py"
    return ExecutionPlan(
        "delegate",
        (str(layout.python), str(wrapper), "--shared-runtime", *argv),
    )


def _run_shared(argv: list[str], layout: RuntimeLayout) -> int:
    configure_offline_environment(layout)
    from project_podcast.cli import main as cli_main

    return cli_main(argv)


def _handle_setup(argv: list[str], layout: RuntimeLayout) -> int:
    try:
        from project_podcast.runtime_setup import setup_main
    except ImportError:
        print(
            "setup-runtime is not available in this build; no installation was attempted.",
            file=sys.stderr,
        )
        return 4
    return setup_main(argv, layout)


def _handle_melo_setup(argv: list[str], layout: RuntimeLayout) -> int:
    try:
        from project_podcast.melo_setup import setup_melo_main
    except ImportError:
        print(
            "setup-melo-runtime is not available in this build; no installation was attempted.",
            file=sys.stderr,
        )
        return 4
    return setup_melo_main(argv, layout)


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    layout = RuntimeLayout.resolve()

    if arguments and arguments[0] == "--shared-runtime":
        return _run_shared(arguments[1:], layout)

    status = inspect_runtime(layout)
    plan = choose_execution(arguments, layout, status)
    if plan.kind == "local":
        if arguments and arguments[0] == "runtime-status":
            print(json.dumps(status.to_dict(), ensure_ascii=False, indent=2))
            return 0
        if arguments and arguments[0] == "setup-melo-runtime":
            return _handle_melo_setup(arguments[1:], layout)
        return _handle_setup(arguments[1:], layout)
    if plan.kind == "error":
        print(plan.message, file=sys.stderr)
        return 4
    try:
        completed = subprocess.run(list(plan.command), check=False)
    except OSError as exc:
        print(f"could not start shared runtime: {exc}", file=sys.stderr)
        return 4
    return completed.returncode
