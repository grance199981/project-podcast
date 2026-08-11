from project_podcast.pronunciation import PronunciationMap, to_spoken_text


def test_markdown_paths_and_versions_become_spoken_text():
    spoken = to_spoken_text("See `src/api.py` in v2.1.0 via README.md", PronunciationMap({}))
    assert "`" not in spoken
    assert "/" not in spoken
    assert "二点一点零" in spoken
    assert "项目说明" in spoken


def test_project_override_wins_for_special_term():
    spoken = to_spoken_text("SCTFormer", PronunciationMap({"SCTFormer": "S C T Former"}))
    assert spoken == "S C T Former"


def test_common_acronyms_are_spoken_consistently():
    spoken = to_spoken_text("API reads JSON on GPU", PronunciationMap({}))
    assert "A P I" in spoken
    assert "J S O N" in spoken
    assert "G P U" in spoken


def test_markdown_link_keeps_label_and_drops_url():
    spoken = to_spoken_text("See [guide](https://example.test/a)", PronunciationMap({}))
    assert "guide" in spoken
    assert "https" not in spoken

