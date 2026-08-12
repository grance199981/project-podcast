from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class LanguageProfile(str, Enum):
    ZH = "zh"
    EN = "en"
    MIXED_ZH_EN = "mixed-zh-en"


@dataclass(frozen=True)
class LanguageAnalysis:
    profile: LanguageProfile
    english_terms: tuple[str, ...]
    has_han: bool


@dataclass(frozen=True)
class LanguageSpan:
    language: LanguageProfile
    text: str


_HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_ENGLISH_ATOM = (
    r"(?:[A-Za-z](?:/[A-Za-z])+|"
    r"[A-Za-z][A-Za-z0-9]*(?:[-'][A-Za-z0-9]+)*)"
)
_ENGLISH_PHRASE = re.compile(
    rf"{_ENGLISH_ATOM}(?:[ \t]+{_ENGLISH_ATOM})*"
)
_NON_SPOKEN = (
    re.compile(r"https?://\S+", re.IGNORECASE),
    re.compile(r"(?<!\w)[A-Za-z]:[\\/]\S+"),
    re.compile(r"(?<!\w)/(?:[^\s/]+/)*[^\s/]+"),
    re.compile(r"(?<!\w)\.[A-Za-z0-9]{1,8}\b"),
)


def _mask_non_spoken(text: str) -> str:
    masked = text
    for pattern in _NON_SPOKEN:
        masked = pattern.sub(lambda match: " " * len(match.group(0)), masked)
    return masked


def _english_matches(text: str) -> list[re.Match[str]]:
    return list(_ENGLISH_PHRASE.finditer(_mask_non_spoken(text)))


def analyze_language(text: str) -> LanguageAnalysis:
    has_han = _HAN.search(text) is not None
    terms = tuple(text[match.start():match.end()] for match in _english_matches(text))
    if has_han and terms:
        profile = LanguageProfile.MIXED_ZH_EN
    elif has_han:
        profile = LanguageProfile.ZH
    else:
        profile = LanguageProfile.EN
    return LanguageAnalysis(profile=profile, english_terms=terms, has_han=has_han)


def split_language_spans(text: str) -> list[LanguageSpan]:
    analysis = analyze_language(text)
    if not text:
        return []
    if analysis.profile is not LanguageProfile.MIXED_ZH_EN:
        return [LanguageSpan(analysis.profile, text)]

    spans: list[LanguageSpan] = []
    cursor = 0
    for match in _english_matches(text):
        if match.start() > cursor:
            spans.append(LanguageSpan(LanguageProfile.ZH, text[cursor:match.start()]))
        spans.append(LanguageSpan(LanguageProfile.EN, text[match.start():match.end()]))
        cursor = match.end()
    if cursor < len(text):
        spans.append(LanguageSpan(LanguageProfile.ZH, text[cursor:]))

    merged: list[LanguageSpan] = []
    for span in spans:
        if not span.text:
            continue
        if merged and merged[-1].language is span.language:
            previous = merged[-1]
            merged[-1] = LanguageSpan(previous.language, previous.text + span.text)
        else:
            merged.append(span)
    return merged
