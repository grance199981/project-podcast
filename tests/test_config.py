import pytest

from project_podcast.config import resolve_config


def test_defaults_resolve_to_bedtime_local_solo():
    resolved = resolve_config()
    assert resolved.preset == "bedtime"
    assert resolved.content == "auto"
    assert resolved.style == "calm"
    assert resolved.format == "solo"
    assert resolved.tts_mode == "local"
    assert resolved.tts_engine == "kokoro"
    assert resolved.min_minutes == 8
    assert resolved.max_minutes == 30
    assert resolved.voice == "zm_yunyang"
    assert resolved.blend_voice == "zm_yunxi,zm_yunjian"
    assert resolved.dialogue_host_voice == "zf_xiaoyi"
    assert resolved.dialogue_guest_voice == "zm_yunyang"
    assert resolved.speech_strategy == "auto"
    assert resolved.english_voice == "af_heart"
    assert resolved.melo_voice == "ZH"


def test_explicit_dimension_override_preserves_other_defaults():
    resolved = resolve_config(request_overrides={"format": "dialogue"})
    assert resolved.format == "dialogue"
    assert resolved.style == "calm"
    assert resolved.content == "auto"


def test_precedence_request_over_project_over_user():
    resolved = resolve_config(
        user_config={"style": "friendly", "format": "solo"},
        project_config={"style": "documentary"},
        request_overrides={"style": "rigorous"},
    )
    assert resolved.style == "rigorous"
    assert resolved.format == "solo"


def test_speech_strategy_precedence_request_over_project_over_user():
    resolved = resolve_config(
        user_config={"speech_strategy": "kokoro-zh"},
        project_config={"speech_strategy": "melo-mixed"},
        request_overrides={"speech_strategy": "kokoro-bilingual"},
    )

    assert resolved.speech_strategy == "kokoro-bilingual"


def test_unknown_speech_strategy_is_rejected():
    with pytest.raises(ValueError, match="speech strategy"):
        resolve_config(request_overrides={"speech_strategy": "guess"})


def test_preset_expands_before_explicit_overrides():
    resolved = resolve_config(
        project_config={"preset": "deep-dive"},
        request_overrides={"style": "documentary"},
    )
    assert resolved.content == "professional"
    assert resolved.format == "dialogue"
    assert resolved.style == "documentary"


def test_cloud_requires_explicit_request_flag():
    with pytest.raises(ValueError, match="explicit"):
        resolve_config(project_config={"tts_mode": "cloud"})


def test_invalid_duration_is_rejected():
    with pytest.raises(ValueError, match="duration"):
        resolve_config(request_overrides={"min_minutes": 31, "max_minutes": 30})


def test_bedtime_uses_slower_default_speed():
    assert resolve_config().speed == 0.80


def test_other_presets_keep_normal_speed():
    assert resolve_config(request_overrides={"preset": "handoff"}).speed == 1.0


@pytest.mark.parametrize("speed", [0.69, 1.21, "fast", True])
def test_invalid_speed_is_rejected(speed):
    with pytest.raises(ValueError, match="speed"):
        resolve_config(request_overrides={"speed": speed})


def test_explicit_speed_override_is_used():
    assert resolve_config(request_overrides={"speed": 0.75}).speed == 0.75


def test_subtitle_request_can_select_mp4():
    assert resolve_config(request_overrides={"output_format": "mp4"}).output_format == "mp4"
