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
