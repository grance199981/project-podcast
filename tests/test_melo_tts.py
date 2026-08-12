from __future__ import annotations

import json
import os
import pickle
import subprocess
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from melo_runtime_worker import (
    build_mixed_frontend_stubs,
    install_packaged_nltk_compatibility,
    load_packaged_cmudict,
)
from project_podcast.audio import validate_wav
from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.tts.melo import MeloBackend


class FakeMeloModel:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int, float]] = []

    def tts_to_file(
        self,
        text: str,
        speaker_id: int,
        output_path: str,
        *,
        speed: float,
        quiet: bool,
    ) -> None:
        self.calls.append((text, speaker_id, speed))
        with wave.open(output_path, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(44_100)
            audio.writeframes(b"\x00\x00" * 4_410)


def test_worker_stubs_only_frontends_unused_by_chinese_english_mode():
    stubs = build_mixed_frontend_stubs()

    assert set(stubs) == {
        "melo.text.japanese",
        "melo.text.korean",
        "melo.text.french",
        "melo.text.spanish",
        "melo.text.japanese_bert",
        "melo.text.english_bert",
        "melo.text.french_bert",
        "melo.text.spanish_bert",
    }
    assert stubs["melo.text.japanese"].distribute_phone(5, 2) == [3, 2]
    assert "melo.text.chinese_mix" not in stubs
    assert "melo.text.chinese_bert" not in stubs


def test_worker_reuses_packaged_cmudict_and_blocks_nltk_download(tmp_path):
    cache = tmp_path / "cmudict_cache.pickle"
    expected = {"query": [["K", "W", "IH1", "R", "IY0"]]}
    cache.write_bytes(pickle.dumps(expected))
    nltk = SimpleNamespace(
        data=SimpleNamespace(find=lambda _name: (_ for _ in ()).throw(LookupError())),
        download=lambda _name: (_ for _ in ()).throw(AssertionError("network")),
        pos_tag=None,
    )
    corpus = SimpleNamespace(cmudict=None)

    loaded = load_packaged_cmudict(cache)
    install_packaged_nltk_compatibility(
        loaded,
        nltk,
        corpus,
        resource_root=cache.parent,
    )

    assert corpus.cmudict.dict() == expected
    assert nltk.pos_tag(["OverLock", "query"]) == [
        ("OverLock", "NN"),
        ("query", "NN"),
    ]
    assert nltk.data.find("corpora/cmudict.zip") == cache.parent


def test_melo_lists_only_verified_mixed_voice():
    backend = MeloBackend(model=FakeMeloModel())

    voices = backend.list_voices("mixed-zh-en")

    assert [voice.id for voice in voices] == ["ZH"]
    assert "mixed-zh-en" in backend.capabilities().languages
    assert backend.list_voices("en") == []


def test_melo_writes_valid_wav_and_keeps_offline(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.delenv("TRANSFORMERS_OFFLINE", raising=False)
    model = FakeMeloModel()
    backend = MeloBackend(model=model)

    output = backend.synthesize(
        "我使用 Temporal Query。",
        "ZH",
        tmp_path / "mixed.wav",
        speed=0.80,
    )

    assert validate_wav(output).ok
    assert model.calls == [("我使用 Temporal Query。", 1, 0.80)]
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"


def test_production_backend_uses_isolated_worker_and_local_models(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path / "shared")
    layout.melo_python.parent.mkdir(parents=True)
    layout.melo_python.write_bytes(b"python")
    model_root = layout.melo_models
    (model_root / "MeloTTS-Chinese").mkdir(parents=True)
    (model_root / "bert-base-multilingual-uncased").mkdir(parents=True)
    calls: list[dict[str, object]] = []

    def runner(command, **kwargs):
        payload = json.loads(kwargs["input"])
        calls.append({"command": command, "payload": payload, "env": kwargs["env"]})
        output = Path(payload["output_path"])
        with wave.open(str(output), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(44_100)
            audio.writeframes(b"\x00\x00" * 4_410)
        return subprocess.CompletedProcess(command, 0, stdout='{"ok": true}', stderr="")

    backend = MeloBackend(layout=layout, runner=runner)
    output = backend.synthesize("中英 mixed。", "ZH", tmp_path / "out.wav", speed=0.8)

    assert validate_wav(output).ok
    assert calls[0]["command"][0] == str(layout.melo_python)
    worker = Path(calls[0]["command"][1])
    assert worker.name == "melo_runtime_worker.py"
    assert worker.parent.name == "scripts"
    assert calls[0]["payload"]["bert_path"] == str(
        model_root / "bert-base-multilingual-uncased"
    )
    assert calls[0]["env"]["TRANSFORMERS_OFFLINE"] == "1"


def test_melo_rejects_unknown_voice_and_invalid_speed(tmp_path):
    backend = MeloBackend(model=FakeMeloModel())

    with pytest.raises(ValueError, match="unknown MeloTTS voice"):
        backend.synthesize("text", "other", tmp_path / "out.wav")
    with pytest.raises(ValueError, match="speed"):
        backend.synthesize("text", "ZH", tmp_path / "out.wav", speed=0)
