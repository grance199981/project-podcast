from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from project_podcast.language import LanguageProfile


class SpeechStrategy(str, Enum):
    AUTO = "auto"
    MELO_MIXED = "melo-mixed"
    KOKORO_BILINGUAL = "kokoro-bilingual"
    KOKORO_ZH = "kokoro-zh"


@dataclass(frozen=True)
class SpeechRoute:
    strategy: SpeechStrategy
    backend: str
    voice: str | None
    zh_voice: str | None
    en_voice: str | None
    reason: str


def resolve_speech_route(
    strategy: SpeechStrategy | str,
    language_profile: LanguageProfile,
    *,
    zh_voice: str = "zm_yunyang",
    en_voice: str = "af_heart",
    melo_voice: str = "ZH",
) -> SpeechRoute:
    selected = SpeechStrategy(strategy)
    if selected is SpeechStrategy.AUTO:
        if language_profile is LanguageProfile.MIXED_ZH_EN:
            return SpeechRoute(
                selected,
                "melo",
                melo_voice,
                None,
                None,
                "auto-mixed-default",
            )
        if language_profile is LanguageProfile.ZH:
            return SpeechRoute(
                selected,
                "kokoro",
                zh_voice,
                zh_voice,
                None,
                "auto-chinese-default",
            )
        return SpeechRoute(
            selected,
            "kokoro",
            en_voice,
            None,
            en_voice,
            "auto-english-default",
        )

    if selected is SpeechStrategy.MELO_MIXED:
        if language_profile is LanguageProfile.EN:
            raise ValueError("melo-mixed requires Chinese-English mixed or Chinese text")
        return SpeechRoute(
            selected,
            "melo",
            melo_voice,
            None,
            None,
            "explicit-strategy",
        )

    if selected is SpeechStrategy.KOKORO_BILINGUAL:
        return SpeechRoute(
            selected,
            "kokoro-bilingual",
            None,
            zh_voice,
            en_voice,
            "explicit-strategy",
        )

    return SpeechRoute(
        selected,
        "kokoro",
        zh_voice,
        zh_voice,
        None,
        "explicit-strategy",
    )
