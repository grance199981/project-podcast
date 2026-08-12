import importlib.util
import wave

import pytest

from project_podcast.tts import get_backend
from project_podcast.tts.base import generate_voice_previews
from project_podcast.tts.fake import FakeBackend
from project_podcast.tts.kokoro import KOKORO_VOICES, KokoroBackend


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


def test_preview_uses_same_text_for_every_voice(tmp_path):
    backend = FakeBackend()
    previews = generate_voice_previews(backend, "Demo API", tmp_path)
    assert [item["voice_id"] for item in previews] == ["fake-warm", "fake-clear"]
    assert all((tmp_path / item["filename"]).is_file() for item in previews)
    assert backend.synthesis_texts[0] == backend.synthesis_texts[1]


def test_kokoro_missing_extra_has_actionable_error(monkeypatch):
    original = importlib.util.find_spec

    def fake_find_spec(name: str):
        if name == "kokoro":
            return None
        return original(name)

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    with pytest.raises(RuntimeError, match=r"\.\[kokoro\]"):
        KokoroBackend()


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
