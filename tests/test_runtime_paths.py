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


def test_layout_separates_kokoro_and_melo_runtime(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)

    assert layout.kokoro_runtime == tmp_path.resolve() / "runtimes" / "kokoro"
    assert layout.melo_runtime == tmp_path.resolve() / "runtimes" / "melo"
    assert layout.melo_python == layout.melo_runtime / "python.exe"
    assert layout.melo_models == tmp_path.resolve() / "models" / "melo"
    assert layout.melo_previews == layout.previews / "melo"


def test_legacy_kokoro_runtime_remains_active_when_present(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    layout.python.parent.mkdir(parents=True)
    layout.python.write_bytes(b"python")

    assert layout.active_kokoro_python == layout.python


def test_explicit_home_supports_chinese_and_spaces(monkeypatch, tmp_path):
    root = tmp_path / "播客 模型"
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(root))

    assert RuntimeLayout.resolve().root == root.resolve()


def test_offline_environment_points_to_shared_cache(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    configure_offline_environment(layout)

    assert layout.huggingface == Path(os.environ["HF_HOME"])
    assert os.environ["HF_HUB_CACHE"] == str(layout.huggingface / "hub")
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
