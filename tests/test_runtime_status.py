import json
import subprocess

from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import (
    REQUIRED_MANDARIN_VOICES,
    inspect_runtime,
    probe_melo_runtime,
    probe_runtime,
    read_state,
    write_state,
)


def _make_model_repo(layout: RuntimeLayout, revision: str = "revision"):
    snapshot = layout.model_repo / "snapshots" / revision
    voices = snapshot / "voices"
    voices.mkdir(parents=True)
    (layout.model_repo / "refs").mkdir(parents=True)
    (layout.model_repo / "refs" / "main").write_text(revision, encoding="utf-8")
    (snapshot / "config.json").write_text("{}", encoding="utf-8")
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"weights")
    for voice in REQUIRED_MANDARIN_VOICES:
        (voices / f"{voice}.pt").write_bytes(b"voice")
    return snapshot


def _make_melo_runtime(layout: RuntimeLayout):
    layout.melo_python.parent.mkdir(parents=True)
    layout.melo_python.write_bytes(b"python")
    chinese = layout.melo_models / "MeloTTS-Chinese"
    multilingual_bert = layout.melo_models / "bert-base-multilingual-uncased"
    chinese.mkdir(parents=True)
    multilingual_bert.mkdir(parents=True)
    (chinese / "config.json").write_text("{}", encoding="utf-8")
    (chinese / "checkpoint.pth").write_bytes(b"weights")
    (multilingual_bert / "config.json").write_text("{}", encoding="utf-8")
    (multilingual_bert / "pytorch_model.bin").write_bytes(b"weights")
    (multilingual_bert / "tokenizer_config.json").write_text("{}", encoding="utf-8")
    (multilingual_bert / "vocab.txt").write_text("token\n", encoding="utf-8")


def test_runtime_probes_allow_slow_windows_cold_imports(monkeypatch, tmp_path):
    observed_timeouts = []

    def fake_run(command, **kwargs):
        observed_timeouts.append(kwargs["timeout"])
        payload = (
            {"python": "3.12.13", "kokoro": "0.9.4", "ffmpeg": "ffmpeg"}
            if "import kokoro" in command[-1]
            else {"python": "3.9.18", "melotts": "0.1.2", "torch": "2.8.0"}
        )
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(payload),
            stderr="",
        )

    monkeypatch.setattr("project_podcast.runtime_status.subprocess.run", fake_run)

    assert "error" not in probe_runtime(tmp_path / "python.exe")
    assert "error" not in probe_melo_runtime(tmp_path / "python.exe")
    assert observed_timeouts == [90, 90]


def test_missing_runtime_lists_python_model_and_dependencies(tmp_path):
    status = inspect_runtime(RuntimeLayout.from_root(tmp_path), probe=lambda _: None)

    assert status.status == "missing"
    assert {item.name for item in status.components if not item.ok} >= {
        "python",
        "dependencies",
        "model",
    }
    assert status.requires_network is False
    assert "setup-runtime" in status.action


def test_ready_requires_real_probe_and_all_voice_files(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    _make_model_repo(layout)
    probe = lambda _: {
        "python": "3.12.13",
        "kokoro": "0.9.4",
        "ffmpeg": "C:/shared/ffmpeg.exe",
    }

    status = inspect_runtime(layout, probe=probe)

    assert status.status == "ready"
    assert all(item.ok for item in status.components)
    assert "no installation approval" in status.action


def test_missing_melo_does_not_break_ready_kokoro(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    _make_model_repo(layout)

    status = inspect_runtime(
        layout,
        probe=lambda _: {"python": "3.12.13", "kokoro": "0.9.4", "ffmpeg": "ffmpeg"},
        melo_probe=lambda _: None,
    )

    assert status.status == "ready"
    assert status.engines["kokoro"].status == "ready"
    assert status.engines["melo"].status == "missing"


def test_melo_is_ready_only_with_dependencies_and_both_models(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    _make_melo_runtime(layout)

    status = inspect_runtime(
        layout,
        probe=lambda _: None,
        melo_probe=lambda _: {"python": "3.9.18", "melotts": "0.1.2"},
    )

    assert status.engines["melo"].status == "ready"
    assert all(item.ok for item in status.engines["melo"].components)


def test_chinese_roberta_does_not_satisfy_melo_mixed_frontend(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.melo_python.parent.mkdir(parents=True)
    layout.melo_python.write_bytes(b"python")
    chinese = layout.melo_models / "MeloTTS-Chinese"
    obsolete = layout.melo_models / "chinese-roberta-wwm-ext-large"
    chinese.mkdir(parents=True)
    obsolete.mkdir(parents=True)
    (chinese / "config.json").write_text("{}", encoding="utf-8")
    (chinese / "checkpoint.pth").write_bytes(b"weights")
    (obsolete / "config.json").write_text("{}", encoding="utf-8")
    (obsolete / "pytorch_model.bin").write_bytes(b"weights")

    status = inspect_runtime(
        layout,
        probe=lambda _: None,
        melo_probe=lambda _: {"python": "3.9.18", "melotts": "0.1.2"},
    )

    assert status.engines["melo"].status == "broken"
    model = next(
        item for item in status.engines["melo"].components if item.name == "models"
    )
    assert "bert-base-multilingual-uncased" in model.detail


def test_missing_one_voice_marks_existing_runtime_broken(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    snapshot = _make_model_repo(layout)
    (snapshot / "voices" / "zm_yunyang.pt").unlink()

    status = inspect_runtime(
        layout,
        probe=lambda _: {"python": "3.12.13", "kokoro": "0.9.4", "ffmpeg": "ffmpeg"},
    )

    assert status.status == "broken"
    model = next(item for item in status.components if item.name == "model")
    assert not model.ok
    assert "zm_yunyang.pt" in model.detail


def test_failed_probe_marks_existing_runtime_broken(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")
    _make_model_repo(layout)

    status = inspect_runtime(layout, probe=lambda _: {"error": "cannot import kokoro"})

    assert status.status == "broken"
    dependencies = next(item for item in status.components if item.name == "dependencies")
    assert dependencies.detail == "cannot import kokoro"


def test_state_file_cannot_make_missing_components_ready(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    write_state(layout, {"schema": 1, "status": "ready"})

    status = inspect_runtime(layout, probe=lambda _: None)

    assert status.status == "broken"


def test_state_write_is_atomic_and_round_trips_utf8(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    write_state(layout, {"schema": 1, "status": "ready", "label": "全局语音"})

    assert read_state(layout)["label"] == "全局语音"
    assert json.loads(layout.state.read_text(encoding="utf-8"))["status"] == "ready"
    assert not layout.state.with_suffix(".json.tmp").exists()


def test_invalid_state_is_reported_as_broken_instead_of_crashing(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.state.parent.mkdir(parents=True, exist_ok=True)
    layout.state.write_text("not json", encoding="utf-8")

    status = inspect_runtime(layout, probe=lambda _: None)

    assert status.status == "broken"
    state = next(item for item in status.components if item.name == "state")
    assert not state.ok
