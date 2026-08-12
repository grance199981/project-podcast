import json

import pytest

from project_podcast.melo_setup import (
    MELO_COMMIT,
    MELO_MODEL_REVISION,
    MULTILINGUAL_BERT_REVISION,
    build_melo_model_commands,
    build_melo_setup_plan,
    melo_installation_manifest,
    setup_melo_main,
)
from project_podcast.runtime_paths import RuntimeLayout


def test_melo_dependency_plan_is_read_only_without_approval(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    plan = build_melo_setup_plan(
        layout,
        allow_dependencies=False,
        allow_models=False,
    )

    assert plan.commands == ()
    assert plan.dependency_source == (
        "github.com/myshell-ai/MeloTTS@"
        "abf885acf7c8322af07e6584099748cba09e3909"
    )
    assert plan.runtime_destination == str(layout.melo_runtime)
    assert not layout.melo_runtime.exists()


def test_dependency_approval_does_not_authorize_models(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    plan = build_melo_setup_plan(
        layout,
        allow_dependencies=True,
        allow_models=False,
        conda_executable="conda.exe",
    )

    assert plan.commands[0] == (
        "conda.exe",
        "create",
        "--prefix",
        str(layout.melo_runtime),
        "python=3.9.18",
        "-y",
    )
    assert "pip" in plan.commands[1]
    assert MELO_COMMIT in plan.commands[1][-1]
    assert all("snapshot_download" not in " ".join(command) for command in plan.commands)


def test_model_download_needs_separate_flag(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    with pytest.raises(PermissionError, match="model download"):
        build_melo_model_commands(layout, allow_model_download=False)


def test_model_commands_pin_melo_and_multilingual_bert_repositories(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    commands = build_melo_model_commands(layout, allow_model_download=True)

    rendered = "\n".join(" ".join(command) for command in commands)
    assert "myshell-ai/MeloTTS-Chinese" in rendered
    assert MELO_MODEL_REVISION in rendered
    assert "google-bert/bert-base-multilingual-uncased" in rendered
    assert MULTILINGUAL_BERT_REVISION in rendered
    assert "hfl/chinese-roberta-wwm-ext-large" not in rendered


def test_manifest_names_sizes_licenses_pickle_and_destinations(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    manifest = melo_installation_manifest(layout)

    assert manifest["dependencies"]["license"] == "MIT"
    assert manifest["dependencies"]["download_size"] == "resolver-dependent"
    assert manifest["models"][0]["approximate_bytes"] == 208_000_000
    assert manifest["models"][0]["format"] == "PyTorch pickle checkpoint"
    assert manifest["models"][1]["approximate_bytes"] == 675_000_000
    assert manifest["models"][1]["license"] == "Apache-2.0"
    assert manifest["models"][1]["repository"] == (
        "google-bert/bert-base-multilingual-uncased"
    )
    assert manifest["model_destination"] == str(layout.melo_models)


def test_setup_melo_main_prints_manifest_without_writing(tmp_path, capsys):
    layout = RuntimeLayout.from_root(tmp_path / "shared")

    result = setup_melo_main([], layout)

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert result == 2
    assert payload["runtime_destination"] == str(layout.melo_runtime)
    assert "--allow-dependencies" in captured.err
    assert not layout.melo_runtime.exists()
