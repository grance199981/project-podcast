from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


class Serializable:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ResolvedConfig(Serializable):
    preset: str = "bedtime"
    content: str = "auto"
    style: str = "calm"
    format: str = "solo"
    min_minutes: int = 8
    max_minutes: int = 30
    tts_mode: str = "local"
    tts_engine: str = "kokoro"
    speech_strategy: str = "auto"
    voice: str | None = "zm_yunyang"
    english_voice: str | None = "af_heart"
    melo_voice: str | None = "ZH"
    blend_voice: str | None = "zm_yunxi,zm_yunjian"
    dialogue_host_voice: str | None = "zf_xiaoyi"
    dialogue_guest_voice: str | None = "zm_yunyang"
    speed: float = 1.0
    output_format: str = "mp3"


@dataclass(frozen=True)
class SourceRecord(Serializable):
    relative_path: str
    sha256: str
    byte_count: int
    rank: int
    excerpt: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FactCard(Serializable):
    claim: str
    sources: tuple[str, ...]
    confidence: str
    kind: str
    conflict_note: str | None = None


@dataclass(frozen=True)
class ScriptSegment(Serializable):
    ordinal: int
    speaker: str
    display_text: str
    spoken_text: str
    cache_key: str
    language_profile: str = "unspecified"


@dataclass(frozen=True)
class VoiceInfo(Serializable):
    id: str
    name: str
    language: str
    traits: tuple[str, ...] = ()
    local: bool = True


@dataclass(frozen=True)
class BackendCapabilities(Serializable):
    name: str
    local: bool
    languages: tuple[str, ...]
    supports_speed: bool = True
    supports_style: bool = False


@dataclass
class RunState(Serializable):
    root: Path
    completed_stages: list[str] = field(default_factory=list)
    invalidated_stages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["root"] = str(self.root)
        return payload
