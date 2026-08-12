import pytest

from project_podcast.subtitles import CaptionCue, build_caption_cues, render_srt, split_caption_text


def test_build_caption_cues_are_monotonic_and_cover_audio():
    cues = build_caption_cues(
        [("第一句。第二句更长一些。", 4.0), ("最后一句。", 2.0)],
        max_chars_per_line=8,
        min_duration=0.6,
    )
    assert cues[0].start_seconds == 0.0
    assert cues[-1].end_seconds == 6.0
    assert all(left.end_seconds <= right.start_seconds for left, right in zip(cues, cues[1:]))
    assert all(len(line) <= 8 for cue in cues for line in cue.text.splitlines())


def test_short_caption_merging_never_exceeds_two_lines():
    cues = build_caption_cues(
        [("一二三四五六。七八九十甲乙。丙丁戊己庚辛。", 1.2)],
        max_chars_per_line=4,
        min_duration=0.8,
    )
    assert all(len(cue.text.splitlines()) <= 2 for cue in cues)
    assert "".join(cue.text.replace("\n", "") for cue in cues) == "一二三四五六。七八九十甲乙。丙丁戊己庚辛。"


def test_render_srt_contains_utf8_text_and_millisecond_timestamps():
    text = render_srt([CaptionCue(0.0, 1.25, "你好，项目。")])
    assert "00:00:00,000 --> 00:00:01,250" in text
    assert "你好，项目。" in text


def test_empty_text_produces_no_cue_but_advances_following_offset():
    cues = build_caption_cues([("", 1.5), ("下一句。", 2.0)])
    assert len(cues) == 1
    assert cues[0].start_seconds == 1.5
    assert cues[0].end_seconds == 3.5


@pytest.mark.parametrize("duration", [0.0, -1.0])
def test_non_positive_audio_duration_is_rejected(duration):
    with pytest.raises(ValueError, match="duration"):
        build_caption_cues([("内容", duration)])


def test_caption_dimensions_must_be_positive():
    with pytest.raises(ValueError, match="positive"):
        split_caption_text("内容", max_chars_per_line=0)


def test_latin_word_is_not_split_across_caption_lines():
    units = split_caption_text(
        "今天介绍 Tiny Weather Cache，一个项目。",
        max_chars_per_line=12,
    )
    lines = [line for unit in units for line in unit.splitlines()]
    assert not any(line.endswith("We") for line in lines)
    assert any("Weather" in line for line in lines)
