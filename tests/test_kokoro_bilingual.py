from project_podcast.audio import validate_wav
from project_podcast.tts.fake import FakeBackend
from project_podcast.tts.kokoro_bilingual import KokoroBilingualBackend


class RecordingBackend(FakeBackend):
    def __init__(self, test_voice: str) -> None:
        super().__init__()
        self.test_voice = test_voice
        self.requested_voices: list[str] = []

    def synthesize(self, text, voice_id, output_path, *, speed=1.0):
        self.requested_voices.append(voice_id)
        return super().synthesize(
            text,
            self.test_voice,
            output_path,
            speed=speed,
        )


def test_bilingual_backend_sends_phrases_to_matching_pipeline(tmp_path):
    zh = RecordingBackend("fake-warm")
    en = RecordingBackend("fake-clear")
    backend = KokoroBilingualBackend(zh_backend=zh, en_backend=en)

    output = backend.synthesize(
        "使用 Temporal Query 处理数据。",
        "zm_yunyang|af_heart",
        tmp_path / "out.wav",
        speed=0.80,
    )

    assert zh.synthesis_texts == ["使用 ", " 处理数据。"]
    assert en.synthesis_texts == ["Temporal Query"]
    assert zh.requested_voices == ["zm_yunyang", "zm_yunyang"]
    assert en.requested_voices == ["af_heart"]
    assert validate_wav(output).ok


def test_bilingual_backend_rejects_incomplete_voice_pair(tmp_path):
    backend = KokoroBilingualBackend(
        zh_backend=RecordingBackend("fake-warm"),
        en_backend=RecordingBackend("fake-clear"),
    )

    try:
        backend.synthesize("中 English", "zm_yunyang", tmp_path / "out.wav")
    except ValueError as exc:
        assert "voice pair" in str(exc)
    else:
        raise AssertionError("incomplete voice pair was accepted")


def test_bilingual_backend_reports_both_backend_versions():
    backend = KokoroBilingualBackend(
        zh_backend=RecordingBackend("fake-warm"),
        en_backend=RecordingBackend("fake-clear"),
    )

    assert backend.version() == "zh=fake-1;en=fake-1"
