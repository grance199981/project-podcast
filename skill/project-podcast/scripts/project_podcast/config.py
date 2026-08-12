from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields
from typing import Any

from project_podcast.models import ResolvedConfig


PRESETS: dict[str, dict[str, Any]] = {
    "bedtime": {"content": "auto", "style": "calm", "format": "solo", "speed": 0.80},
    "commute": {"content": "quick", "style": "energetic", "format": "dialogue", "speed": 1.0},
    "handoff": {"content": "complete", "style": "rigorous", "format": "solo", "speed": 1.0},
    "deep-dive": {"content": "professional", "style": "rigorous", "format": "dialogue", "speed": 1.0},
    "light-tour": {"content": "accessible", "style": "humorous", "format": "dialogue", "speed": 1.0},
}

ALLOWED_CONTENT = {"auto", "quick", "accessible", "complete", "professional"}
ALLOWED_STYLE = {"calm", "friendly", "humorous", "rigorous", "energetic", "documentary"}
ALLOWED_FORMAT = {"solo", "dialogue"}
ALLOWED_TTS_MODE = {"local", "cloud"}
ALLOWED_OUTPUT = {"mp3", "mp4"}
ALLOWED_SPEECH_STRATEGY = {
    "auto",
    "melo-mixed",
    "kokoro-bilingual",
    "kokoro-zh",
}


def _copy_values(values: Mapping[str, Any] | None) -> dict[str, Any]:
    return dict(values or {})


def resolve_config(
    *,
    user_config: Mapping[str, Any] | None = None,
    project_config: Mapping[str, Any] | None = None,
    request_overrides: Mapping[str, Any] | None = None,
) -> ResolvedConfig:
    user = _copy_values(user_config)
    project = _copy_values(project_config)
    request = _copy_values(request_overrides)

    selected_preset = request.get("preset", project.get("preset", user.get("preset", "bedtime")))
    if selected_preset not in PRESETS:
        raise ValueError(f"unknown preset: {selected_preset}")

    resolved = ResolvedConfig().to_dict()
    resolved.update(PRESETS[selected_preset])
    resolved["preset"] = selected_preset
    valid_fields = {item.name for item in fields(ResolvedConfig)}
    for layer in (user, project, request):
        unknown = set(layer) - valid_fields
        if unknown:
            raise ValueError(f"unknown configuration fields: {sorted(unknown)}")
        resolved.update(layer)

    if resolved["content"] not in ALLOWED_CONTENT:
        raise ValueError(f"invalid content depth: {resolved['content']}")
    if resolved["style"] not in ALLOWED_STYLE:
        raise ValueError(f"invalid presentation style: {resolved['style']}")
    if resolved["format"] not in ALLOWED_FORMAT:
        raise ValueError(f"invalid program format: {resolved['format']}")
    if resolved["tts_mode"] not in ALLOWED_TTS_MODE:
        raise ValueError(f"invalid TTS mode: {resolved['tts_mode']}")
    if resolved["output_format"] not in ALLOWED_OUTPUT:
        raise ValueError(f"invalid output format: {resolved['output_format']}")
    if resolved["speech_strategy"] not in ALLOWED_SPEECH_STRATEGY:
        raise ValueError(f"invalid speech strategy: {resolved['speech_strategy']}")
    if resolved["tts_mode"] == "cloud" and request.get("tts_mode") != "cloud":
        raise ValueError("cloud TTS requires an explicit request for this run")

    speed = resolved["speed"]
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        raise ValueError("speed must be a number between 0.7 and 1.2")
    if not 0.7 <= speed <= 1.2:
        raise ValueError("speed must satisfy 0.7 <= speed <= 1.2")
    resolved["speed"] = float(speed)

    minimum = resolved["min_minutes"]
    maximum = resolved["max_minutes"]
    if not isinstance(minimum, int) or not isinstance(maximum, int):
        raise ValueError("duration values must be integers")
    if not 1 <= minimum <= maximum <= 180:
        raise ValueError("duration must satisfy 1 <= min_minutes <= max_minutes <= 180")

    return ResolvedConfig(**resolved)
