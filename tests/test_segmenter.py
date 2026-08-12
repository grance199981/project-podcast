from project_podcast.segmenter import segment_script


def test_segments_preserve_speaker_and_sentence_boundaries():
    script = [{"speaker": "host", "text": "第一句。第二句。第三句。"}]
    segments = segment_script(script, max_chars=8)
    assert all(segment.speaker == "host" for segment in segments)
    assert "".join(segment.display_text for segment in segments).replace(" ", "") == script[0]["text"]


def test_cache_key_changes_with_voice_or_pronunciation():
    script = [{"speaker": "narrator", "text": "API 服务。"}]
    a = segment_script(
        script,
        max_chars=100,
        voice_map={"narrator": "warm"},
        pronunciation_version="1",
    )
    b = segment_script(
        script,
        max_chars=100,
        voice_map={"narrator": "clear"},
        pronunciation_version="1",
    )
    assert a[0].cache_key != b[0].cache_key


def test_cache_key_changes_with_strategy_and_language_profile():
    script = [{"speaker": "narrator", "text": "使用 Temporal Query。"}]
    melo = segment_script(
        script,
        speech_strategy="melo-mixed",
        language_profile="mixed-zh-en",
    )
    bilingual = segment_script(
        script,
        speech_strategy="kokoro-bilingual",
        language_profile="mixed-zh-en",
    )
    chinese = segment_script(
        script,
        speech_strategy="melo-mixed",
        language_profile="zh",
    )

    assert melo[0].cache_key != bilingual[0].cache_key
    assert melo[0].cache_key != chinese[0].cache_key


def test_display_text_is_not_replaced_by_engine_input():
    [segment] = segment_script(
        [{"speaker": "narrator", "text": "使用 Temporal Query。"}],
        speech_strategy="melo-mixed",
        language_profile="mixed-zh-en",
    )

    assert segment.display_text == "使用 Temporal Query。"
    assert segment.language_profile == "mixed-zh-en"


def test_paragraphs_are_split_before_hard_character_chunks():
    script = [{"speaker": "narrator", "text": "第一段。\n\n第二段。"}]
    segments = segment_script(script, max_chars=100)
    assert [segment.display_text for segment in segments] == ["第一段。", "第二段。"]


def test_single_long_sentence_is_split_without_losing_text():
    text = "这是一条没有任何停顿而且长度超过限制的句子"
    segments = segment_script([{"speaker": "narrator", "text": text}], max_chars=8)
    assert "".join(segment.display_text for segment in segments) == text
    assert all(len(segment.display_text) <= 8 for segment in segments)
