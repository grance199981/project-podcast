import pytest

from project_podcast.language import LanguageProfile
from project_podcast.routing import SpeechStrategy, resolve_speech_route


def test_auto_routes_mixed_to_melo_and_chinese_to_kokoro():
    mixed = resolve_speech_route(SpeechStrategy.AUTO, LanguageProfile.MIXED_ZH_EN)
    chinese = resolve_speech_route(SpeechStrategy.AUTO, LanguageProfile.ZH)

    assert mixed.backend == "melo"
    assert mixed.voice == "ZH"
    assert mixed.reason == "auto-mixed-default"
    assert chinese.backend == "kokoro"
    assert chinese.voice == "zm_yunyang"
    assert chinese.reason == "auto-chinese-default"


def test_explicit_kokoro_bilingual_overrides_mixed_default():
    route = resolve_speech_route(
        SpeechStrategy.KOKORO_BILINGUAL,
        LanguageProfile.MIXED_ZH_EN,
    )

    assert route.backend == "kokoro-bilingual"
    assert route.zh_voice == "zm_yunyang"
    assert route.en_voice == "af_heart"
    assert route.reason == "explicit-strategy"


def test_explicit_voices_are_preserved():
    route = resolve_speech_route(
        SpeechStrategy.KOKORO_BILINGUAL,
        LanguageProfile.MIXED_ZH_EN,
        zh_voice="zf_xiaoyi",
        en_voice="af_bella",
    )

    assert route.zh_voice == "zf_xiaoyi"
    assert route.en_voice == "af_bella"


def test_melo_mixed_rejects_pure_english_episode():
    with pytest.raises(ValueError, match="Chinese-English mixed"):
        resolve_speech_route(SpeechStrategy.MELO_MIXED, LanguageProfile.EN)
