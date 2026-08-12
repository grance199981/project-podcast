from project_podcast.language import (
    LanguageProfile,
    analyze_language,
    split_language_spans,
)


def test_language_profiles_cover_chinese_english_and_mixed():
    assert analyze_language("这是项目说明。").profile is LanguageProfile.ZH
    assert analyze_language("This is the project overview.").profile is LanguageProfile.EN

    result = analyze_language("这个模块使用 Temporal Query 处理事件。")

    assert result.profile is LanguageProfile.MIXED_ZH_EN
    assert result.english_terms == ("Temporal Query",)
    assert result.has_han is True


def test_url_and_extension_do_not_trigger_mixed_by_themselves():
    result = analyze_language("访问 https://example.com/readme.md 查看说明。")

    assert result.profile is LanguageProfile.ZH
    assert result.english_terms == ()


def test_technical_tokens_are_english_terms():
    result = analyze_language("模型会计算 Q/K/V，并调用 OverLock-v2 API。")

    assert result.profile is LanguageProfile.MIXED_ZH_EN
    assert result.english_terms == ("Q/K/V", "OverLock-v2 API")


def test_split_keeps_english_phrases_together():
    spans = split_language_spans("我们使用 OverLock Spiking Transformer 处理数据。")

    assert [(item.language.value, item.text) for item in spans] == [
        ("zh", "我们使用 "),
        ("en", "OverLock Spiking Transformer"),
        ("zh", " 处理数据。"),
    ]


def test_split_returns_one_span_for_single_language_text():
    spans = split_language_spans("这是项目说明。")

    assert [(item.language.value, item.text) for item in spans] == [
        ("zh", "这是项目说明。"),
    ]
