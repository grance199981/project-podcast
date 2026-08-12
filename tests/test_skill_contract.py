from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skill" / "project-podcast" / "SKILL.md"
OPENAI_YAML = ROOT / "skill" / "project-podcast" / "agents" / "openai.yaml"


def test_skill_declares_privacy_and_choice_contract():
    text = SKILL.read_text(encoding="utf-8")
    required = [
        "睡前了解",
        "8–30",
        ".podcastignore",
        "不得自动切换到云端",
        "content",
        "style",
        "format",
        "音色试听",
        "facts.json",
    ]
    for phrase in required:
        assert phrase in text


def test_skill_records_selected_voice_defaults():
    text = SKILL.read_text(encoding="utf-8")
    assert "solo `zm_yunyang`" in text
    assert "blended solo `zm_yunxi,zm_yunjian`" in text
    assert "dialogue host `zf_xiaoyi` with guest `zm_yunyang`" in text


def test_skill_requires_validation_before_synthesis():
    text = SKILL.read_text(encoding="utf-8")
    assert text.index("validate-facts") < text.index("synthesize")
    assert text.index("validate-script") < text.index("synthesize")


def test_skill_frontmatter_has_only_required_keys():
    text = SKILL.read_text(encoding="utf-8")
    frontmatter = yaml.safe_load(text.split("---", 2)[1])
    assert set(frontmatter) == {"name", "description"}
    assert frontmatter["name"] == "project-podcast"


def test_openai_default_prompt_mentions_skill_name():
    payload = yaml.safe_load(OPENAI_YAML.read_text(encoding="utf-8"))
    assert "$project-podcast" in payload["interface"]["default_prompt"]


def test_skill_explains_subtitle_and_speed_choices():
    text = SKILL.read_text(encoding="utf-8")
    for phrase in ("MP3", "MP4", "烧录字幕", "0.80", "0.7", "1.2", "本地"):
        assert phrase in text
    assert "默认" in text
    assert "明确" in text
    assert text.index("选择") < text.index("默认")


def test_skill_uses_one_user_global_runtime_without_repeat_approval():
    text = SKILL.read_text(encoding="utf-8")
    for phrase in (
        "runtime-status",
        "%LOCALAPPDATA%\\ProjectPodcast",
        "所有项目复用",
        "不再重复请求批准",
        "不得安装到当前项目",
        "setup-runtime",
        "voice-previews",
    ):
        assert phrase in text
    assert text.index("runtime-status") < text.index("synthesize")


def test_skill_is_readable_utf8_and_uses_trigger_only_description():
    text = SKILL.read_text(encoding="utf-8")
    frontmatter = yaml.safe_load(text.split("---", 2)[1])
    assert frontmatter["description"].startswith("Use when ")
    assert "export" not in frontmatter["description"].lower()
    for phrase in (
        "先提醒用户拥有选择权",
        "睡前了解（默认）",
        "不得自动切换到云端",
        "所有项目复用",
    ):
        assert phrase in text
    for broken in ("鍏", "鐫", "涓嶅", "鈫", "脳"):
        assert broken not in text


def test_skill_exposes_bilingual_routing_choice_without_silent_fallback():
    text = SKILL.read_text(encoding="utf-8")

    for phrase in (
        "MeloTTS",
        "mixed Chinese-English",
        "maximum English clarity",
        "Kokoro bilingual",
        "no silent fallback",
        "speech_strategy",
        "english_voice",
        "melo_voice",
    ):
        assert phrase in text
