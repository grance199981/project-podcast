from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

import yaml


DIGITS = str.maketrans("0123456789", "零一二三四五六七八九")
BUILT_INS = {
    "README.md": "项目说明",
    "README": "项目说明",
    "API": "A P I",
    "GPU": "G P U",
    "CPU": "C P U",
    "JSON": "J S O N",
}


@dataclass(frozen=True)
class PronunciationMap:
    replacements: Mapping[str, str]

    @classmethod
    def from_file(cls, path: Path) -> "PronunciationMap":
        if not path.is_file():
            return cls({})
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(payload, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in payload.items()
        ):
            raise ValueError("pronunciation file must contain a string-to-string mapping")
        return cls(payload)


def _speak_version(match: re.Match[str]) -> str:
    return "点".join(part.translate(DIGITS) for part in match.group(1).split("."))


def _speak_inline_code(match: re.Match[str]) -> str:
    value = match.group(1)
    if "/" in value or "\\" in value:
        stem = Path(value.replace("\\", "/")).stem
        return f"{stem} 模块"
    return value


def to_spoken_text(text: str, pronunciations: PronunciationMap | None = None) -> str:
    spoken = text
    active = pronunciations or PronunciationMap({})
    for written, replacement in sorted(active.replacements.items(), key=lambda item: len(item[0]), reverse=True):
        spoken = spoken.replace(written, replacement)

    spoken = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", spoken)
    spoken = re.sub(r"`([^`]+)`", _speak_inline_code, spoken)
    spoken = re.sub(r"\bv(\d+(?:\.\d+)+)\b", _speak_version, spoken, flags=re.IGNORECASE)
    for written, replacement in BUILT_INS.items():
        spoken = re.sub(rf"\b{re.escape(written)}\b", replacement, spoken, flags=re.IGNORECASE)
    spoken = spoken.replace("/", " ").replace("\\", " ")
    spoken = re.sub(r"https?://\S+", "链接", spoken)
    spoken = re.sub(r"[ \t]+", " ", spoken)
    return spoken.strip()

