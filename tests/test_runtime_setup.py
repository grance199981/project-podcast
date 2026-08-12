import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_setup import (
    SetupLock,
    build_install_commands,
    build_model_download_command,
    import_model_cache,
    import_voice_previews,
    installation_manifest,
    setup_main,
    setup_runtime,
    validate_model_repo,
)
from project_podcast.runtime_status import (
    REQUIRED_MANDARIN_VOICES,
    RuntimeStatus,
    read_state,
)


def _make_model_repo(root: Path, revision: str = "revision") -> Path:
    snapshot = root / "snapshots" / revision
    voices = snapshot / "voices"
    voices.mkdir(parents=True)
    (root / "refs").mkdir(parents=True)
    (root / "refs" / "main").write_text(revision, encoding="utf-8")
    (snapshot / "config.json").write_text("{}", encoding="utf-8")
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"weights")
    for voice in REQUIRED_MANDARIN_VOICES:
        (voices / f"{voice}.pt").write_bytes(f"voice:{voice}".encode())
    return root


def _ready(layout: RuntimeLayout) -> RuntimeStatus:
    return RuntimeStatus("ready", str(layout.root), (), False, "ready")


def test_install_requires_explicit_network_flag(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    with pytest.raises(PermissionError, match="allow-network"):
        build_install_commands(
            layout,
            tmp_path / "python.exe",
            tmp_path / "requirements.txt",
            allow_network=False,
        )


def test_install_commands_use_argument_arrays_and_shared_venv(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "含 空格")
    base_python = tmp_path / "Python 3.12" / "python.exe"
    requirements = tmp_path / "requirements.txt"

    commands = build_install_commands(
        layout,
        base_python,
        requirements,
        allow_network=True,
    )

    assert commands[0] == [str(base_python), "-m", "venv", str(layout.runtime)]
    assert commands[1] == [
        str(layout.python),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "-r",
        str(requirements),
    ]


def test_model_download_requires_separate_explicit_flag(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    with pytest.raises(PermissionError, match="allow-model-download"):
        build_model_download_command(layout, allow_model_download=False)


def test_model_download_is_pinned_to_approved_repo_and_revision(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    command = build_model_download_command(layout, allow_model_download=True)

    assert command[:2] == [str(layout.python), "-c"]
    assert "hexgrad/Kokoro-82M" in command[2]
    assert "f3ff3571791e39611d31c381e3a41a3af07b4987" in command[2]


def test_import_model_cache_validates_and_atomically_copies(tmp_path):
    source = _make_model_repo(tmp_path / "source")
    source_files = {path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()}
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    result = import_model_cache(source, layout)

    assert result.revision == "revision"
    assert result.bytes > 0
    assert validate_model_repo(layout.model_repo)[0] == "revision"
    assert not layout.model_repo.with_name(layout.model_repo.name + ".importing").exists()
    assert {path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()} == source_files


def test_invalid_model_source_is_rejected_before_copy(tmp_path):
    source = tmp_path / "invalid"
    source.mkdir()
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    with pytest.raises(ValueError, match="refs/main"):
        import_model_cache(source, layout)

    assert not layout.model_repo.exists()


def test_preview_import_copies_only_top_level_wav_files(tmp_path):
    source = tmp_path / "previews"
    source.mkdir()
    (source / "01.wav").write_bytes(b"wav")
    (source / "notes.txt").write_text("private note", encoding="utf-8")
    (source / "nested").mkdir()
    (source / "nested" / "02.wav").write_bytes(b"nested")
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    count = import_voice_previews(source, layout)

    assert count == 1
    assert [path.name for path in layout.previews.iterdir()] == ["01.wav"]


def test_setup_lock_rejects_a_live_second_owner(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)

    with SetupLock(layout.lock, stale_after_seconds=300):
        with pytest.raises(RuntimeError, match="already in progress"):
            with SetupLock(layout.lock, stale_after_seconds=300):
                pass


def test_setup_lock_recovers_dead_stale_owner(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.root.mkdir(parents=True, exist_ok=True)
    layout.lock.write_text(
        json.dumps({"pid": 999_999_999, "created": time.time() - 600}),
        encoding="utf-8",
    )

    with SetupLock(layout.lock, stale_after_seconds=300):
        assert json.loads(layout.lock.read_text(encoding="utf-8"))["pid"] == os.getpid()

    assert not layout.lock.exists()


def test_setup_records_runtime_model_voices_and_previews(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    source = _make_model_repo(tmp_path / "model")
    previews = tmp_path / "previews"
    previews.mkdir()
    (previews / "sample.wav").write_bytes(b"wav")
    commands = []

    def runner(command, **kwargs):
        commands.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

    status = setup_runtime(
        layout,
        base_python=tmp_path / "python.exe",
        requirements=tmp_path / "requirements.txt",
        model_source=source,
        preview_source=previews,
        allow_network=True,
        allow_model_download=False,
        runner=runner,
        inspector=_ready,
        runtime_probe=lambda _: {
            "python": "3.12.13",
            "kokoro": "0.9.4",
            "ffmpeg": "C:/shared/ffmpeg.exe",
        },
    )

    state = read_state(layout)
    assert status.status == "ready"
    assert len(commands) == 2
    assert state["model"]["revision"] == "revision"
    assert state["preview_count"] == 1
    assert state["runtime"]["kokoro"] == "0.9.4"
    assert state["voices"] == list(REQUIRED_MANDARIN_VOICES)
    assert state["source"] == "local-model-import"


def test_setup_failure_preserves_redacted_diagnostic_log(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    private_source = _make_model_repo(tmp_path / "private project" / "model")

    def failing_runner(command, **kwargs):
        return subprocess.CompletedProcess(
            command,
            1,
            stdout="",
            stderr=f"failure at {private_source}",
        )

    with pytest.raises(RuntimeError, match="dependency installation failed"):
        setup_runtime(
            layout,
            base_python=tmp_path / "python.exe",
            requirements=tmp_path / "requirements.txt",
            model_source=private_source,
            preview_source=None,
            allow_network=True,
            allow_model_download=False,
            runner=failing_runner,
            inspector=_ready,
            runtime_probe=lambda _: {},
        )

    logs = list((layout.root / "logs").glob("setup-*.log"))
    assert len(logs) == 1
    text = logs[0].read_text(encoding="utf-8")
    assert str(private_source) not in text
    assert "<model-source>" in text


def test_installation_manifest_names_artifacts_licenses_and_destinations(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    requirements = tmp_path / "requirements.txt"
    requirements.write_text("kokoro==0.9.4\nmutagen==1.48.1\n", encoding="utf-8")

    manifest = installation_manifest(layout, requirements)

    assert manifest["packages"] == ["kokoro==0.9.4", "mutagen==1.48.1"]
    assert manifest["licenses"]["kokoro"] == "Apache-2.0"
    assert manifest["runtime_destination"] == str(layout.runtime)
    assert manifest["model"]["approximate_bytes"] == 331_421_971
    assert manifest["model"]["destination"] == str(layout.model_repo)


def test_setup_main_prints_manifest_and_refuses_unapproved_network(tmp_path, capsys):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    result = setup_main(
        ["--base-python", str(tmp_path / "python.exe"), "--model-source", str(tmp_path / "model")],
        layout,
    )

    captured = capsys.readouterr()
    assert result == 2
    assert json.loads(captured.out)["package_source"] == "PyPI"
    assert "--allow-network" in captured.err
    assert not layout.runtime.exists()


def test_setup_main_requires_local_model_or_separate_download_approval(tmp_path, capsys):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    result = setup_main(
        ["--base-python", str(tmp_path / "python.exe"), "--allow-network"],
        layout,
    )

    captured = capsys.readouterr()
    assert result == 2
    assert "--model-source" in captured.err
    assert "--allow-model-download" in captured.err
