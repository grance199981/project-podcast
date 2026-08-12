import importlib.util
import os
import sys
import types
import wave
from pathlib import Path

import pytest

from project_podcast.tts import get_backend
from project_podcast.tts.base import PREVIEW_TEMPLATES, generate_voice_previews
from project_podcast.tts.fake import FakeBackend
from project_podcast.tts.kokoro import ENGLISH_VOICES, KOKORO_VOICES, KokoroBackend


def test_fake_backend_lists_two_local_voices():
    voices = FakeBackend().list_voices("zh")
    assert [voice.id for voice in voices] == ["fake-warm", "fake-clear"]
    assert all(voice.local for voice in voices)


def test_fake_backend_writes_valid_wav(tmp_path):
    output = tmp_path / "preview.wav"
    FakeBackend().synthesize("你好，项目播客。", "fake-warm", output)
    with wave.open(str(output), "rb") as wav:
        assert wav.getnframes() > 0
        assert wav.getframerate() == 24_000
        assert wav.getnchannels() == 1


def test_unknown_backend_does_not_fall_back_to_cloud():
    with pytest.raises(ValueError, match="missing"):
        get_backend("missing")


def test_melo_backend_is_registered(monkeypatch):
    from project_podcast.tts import melo

    sentinel = object()
    monkeypatch.setattr(melo, "MeloBackend", lambda: sentinel)

    assert get_backend("melo") is sentinel


def test_preview_uses_same_text_for_every_voice(tmp_path):
    backend = FakeBackend()
    previews = generate_voice_previews(backend, "Demo API", tmp_path)
    assert [item["voice_id"] for item in previews] == ["fake-warm", "fake-clear"]
    assert all((tmp_path / item["filename"]).is_file() for item in previews)
    assert backend.synthesis_texts[0] == backend.synthesis_texts[1]


def test_mixed_preview_contains_representative_project_terms():
    sample = PREVIEW_TEMPLATES["mixed-zh-en"]

    for phrase in ("OverLock Spiking Transformer", "Temporal Query", "Q/K/V"):
        assert phrase in sample


def test_kokoro_missing_extra_points_to_global_setup(monkeypatch, tmp_path):
    original = importlib.util.find_spec
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(tmp_path / "shared"))

    def fake_find_spec(name: str):
        if name == "kokoro":
            return None
        return original(name)

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    with pytest.raises(RuntimeError, match="setup-runtime"):
        KokoroBackend()


def test_kokoro_configures_shared_offline_cache_before_pipeline(monkeypatch, tmp_path):
    root = tmp_path / "共享 模型"
    observed = {}

    class FakePipeline:
        pass

    def make_pipeline(**kwargs):
        observed.update(
            {
                "HF_HOME": os.environ.get("HF_HOME"),
                "HF_HUB_CACHE": os.environ.get("HF_HUB_CACHE"),
                "HF_HUB_OFFLINE": os.environ.get("HF_HUB_OFFLINE"),
                "TRANSFORMERS_OFFLINE": os.environ.get("TRANSFORMERS_OFFLINE"),
                "kwargs": kwargs,
            }
        )
        return FakePipeline()

    original = importlib.util.find_spec
    fake_module = types.ModuleType("kokoro")
    fake_module.KPipeline = make_pipeline
    monkeypatch.setitem(sys.modules, "kokoro", fake_module)
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name: object() if name == "kokoro" else original(name),
    )
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(root))
    monkeypatch.setenv("HF_HOME", "old-home")
    monkeypatch.setenv("HF_HUB_CACHE", "old-cache")
    monkeypatch.setenv("HF_HUB_OFFLINE", "0")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "0")

    KokoroBackend()

    expected_hf_home = str((root / "models" / "huggingface").resolve())
    assert observed["HF_HOME"] == expected_hf_home
    assert observed["HF_HUB_CACHE"] == str(Path(expected_hf_home) / "hub")
    assert observed["HF_HUB_OFFLINE"] == "1"
    assert observed["TRANSFORMERS_OFFLINE"] == "1"
    assert observed["kwargs"] == {"lang_code": "z", "repo_id": "hexgrad/Kokoro-82M"}
    assert os.environ["HF_HUB_OFFLINE"] == "1"


def test_kokoro_catalog_contains_all_eight_mandarin_voices():
    assert [voice.id for voice in KOKORO_VOICES] == [
        "zf_xiaobei",
        "zf_xiaoni",
        "zf_xiaoxiao",
        "zf_xiaoyi",
        "zm_yunxi",
        "zm_yunjian",
        "zm_yunxia",
        "zm_yunyang",
    ]


def test_kokoro_english_catalog_starts_with_recommended_voice():
    assert [voice.id for voice in ENGLISH_VOICES] == [
        "af_heart",
        "af_bella",
        "am_fenrir",
    ]


def test_kokoro_english_refuses_to_trigger_spacy_download(monkeypatch, tmp_path):
    original = importlib.util.find_spec
    monkeypatch.setenv("PROJECT_PODCAST_HOME", str(tmp_path / "shared"))

    def fake_find_spec(name: str):
        if name == "kokoro":
            return object()
        if name == "en_core_web_sm":
            return None
        return original(name)

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)

    with pytest.raises(RuntimeError, match="English G2P"):
        KokoroBackend(language="en")
