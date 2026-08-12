from pathlib import Path


ROOT = Path(__file__).parents[1]
ENGLISH = ROOT / "README.md"
CHINESE = ROOT / "README.zh-CN.md"
NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_bilingual_readmes_exist_and_link_to_each_other():
    assert ENGLISH.is_file()
    assert CHINESE.is_file()
    assert "README.zh-CN.md" in _text(ENGLISH)
    assert "README.md" in _text(CHINESE)


def test_both_readmes_cover_public_user_workflow():
    english = _text(ENGLISH)
    chinese = _text(CHINESE)
    for phrase in (
        "Quick start",
        "Speech strategies",
        "Privacy",
        "Installation",
        "Troubleshooting",
        "THIRD_PARTY_NOTICES.md",
    ):
        assert phrase in english
    for phrase in (
        "快速开始",
        "语音策略",
        "隐私",
        "安装",
        "故障排查",
        "THIRD_PARTY_NOTICES.md",
    ):
        assert phrase in chinese


def test_both_readmes_expose_choices_and_safe_installation():
    for document in (_text(ENGLISH), _text(CHINESE)):
        for strategy in ("auto", "melo-mixed", "kokoro-bilingual", "kokoro-zh"):
            assert f"`{strategy}`" in document
        for phrase in (
            "%LOCALAPPDATA%\\ProjectPodcast",
            "skill/project-podcast",
            ".podcastignore",
            "MP3",
            "MP4",
            "0.80",
        ):
            assert phrase in document
        assert "C:\\Users\\zijia" not in document
        assert "D:\\Doctor" not in document


def test_readmes_state_windows_first_and_no_silent_cloud_fallback():
    english = _text(ENGLISH)
    chinese = _text(CHINESE)
    assert "Windows-first" in english
    assert "no silent fallback" in english.lower()
    assert "Windows 优先" in chinese
    assert "不会静默" in chinese


def test_both_readmes_disclose_model_sources_sizes_and_licenses():
    for document in (_text(ENGLISH), _text(CHINESE)):
        for phrase in (
            "hexgrad/Kokoro-82M",
            "331 MB",
            "myshell-ai/MeloTTS-Chinese",
            "208 MB",
            "google-bert/bert-base-multilingual-uncased",
            "675 MB",
            "Apache-2.0",
            "MIT",
        ):
            assert phrase in document


def test_third_party_notices_name_runtime_models_and_license_boundary():
    text = _text(NOTICES)
    for phrase in (
        "hexgrad/Kokoro-82M",
        "myshell-ai/MeloTTS-Chinese",
        "google-bert/bert-base-multilingual-uncased",
        "FFmpeg",
        "MIT",
        "Apache-2.0",
    ):
        assert phrase in text
    assert "retain their own licenses" in text


def test_gitignore_explicitly_excludes_publication_artifacts():
    text = _text(ROOT / ".gitignore")
    for pattern in (
        ".models/",
        "voice-previews/",
        "*.wav",
        "*.mp3",
        "*.mp4",
        "captions.srt",
    ):
        assert pattern in text
