from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence

from project_podcast.models import ScriptSegment
from project_podcast.language import analyze_language
from project_podcast.pronunciation import PronunciationMap, to_spoken_text


SENTENCES = re.compile(r".+?[。！？!?](?:[”’\"])?|.+$", re.DOTALL)


def _hard_chunks(text: str, max_chars: int) -> list[str]:
    return [text[index:index + max_chars] for index in range(0, len(text), max_chars)]


def _split_paragraph(paragraph: str, max_chars: int) -> list[str]:
    sentences = [match.group(0) for match in SENTENCES.finditer(paragraph) if match.group(0)]
    output: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                output.append(current)
                current = ""
            output.extend(_hard_chunks(sentence, max_chars))
            continue
        if current and len(current) + len(sentence) > max_chars:
            output.append(current)
            current = sentence
        else:
            current += sentence
    if current:
        output.append(current)
    return output


def _cache_key(payload: dict[str, object]) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def segment_script(
    script: Sequence[Mapping[str, str]],
    *,
    max_chars: int = 800,
    voice_map: Mapping[str, str] | None = None,
    pronunciation_version: str = "0",
    pronunciations: PronunciationMap | None = None,
    backend: str = "unspecified",
    backend_version: str = "0",
    speed: float = 1.0,
    speech_strategy: str = "auto",
    language_profile: str = "unspecified",
) -> list[ScriptSegment]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    voices = dict(voice_map or {})
    output: list[ScriptSegment] = []
    ordinal = 0
    for block in script:
        speaker = block["speaker"]
        text = block["text"]
        paragraphs = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
        for paragraph in paragraphs:
            for display_text in _split_paragraph(paragraph, max_chars):
                spoken_text = to_spoken_text(display_text, pronunciations)
                segment_language = analyze_language(spoken_text).profile.value
                voice = voices.get(speaker, speaker)
                cache_key = _cache_key(
                    {
                        "spoken_text": spoken_text,
                        "backend": backend,
                        "backend_version": backend_version,
                        "voice": voice,
                        "speed": speed,
                        "pronunciation_version": pronunciation_version,
                        "speech_strategy": speech_strategy,
                        "language_profile": language_profile,
                        "segment_language_profile": segment_language,
                    }
                )
                output.append(
                    ScriptSegment(
                        ordinal=ordinal,
                        speaker=speaker,
                        display_text=display_text,
                        spoken_text=spoken_text,
                        cache_key=cache_key,
                        language_profile=segment_language,
                    )
                )
                ordinal += 1
    return output
