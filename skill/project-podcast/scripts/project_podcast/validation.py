from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any


FACT_KINDS = {"verified", "documentation_claim", "inference", "conflict"}
CONFIDENCE_VALUES = {"high", "medium", "low"}
INFERENCE_QUALIFIER = re.compile(r"(可能|似乎|从.+看|may\b|might\b|appears?\b|likely\b)", re.IGNORECASE)
SECRET_LIKE = re.compile(
    r"\b[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\s*[:=]\s*\S+",
    re.IGNORECASE,
)


def validate_fact_cards(
    cards: Iterable[Mapping[str, Any]],
    *,
    scanned_paths: set[str],
) -> list[str]:
    errors: list[str] = []
    for index, card in enumerate(cards):
        prefix = f"fact[{index}]"
        claim = card.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            errors.append(f"{prefix} requires a non-empty claim")
        sources = card.get("sources")
        if not isinstance(sources, list) or not sources:
            errors.append(f"{prefix} requires at least one source")
        else:
            for source in sources:
                if not isinstance(source, str) or source not in scanned_paths:
                    errors.append(f"{prefix} references an unscanned source: {source}")
        kind = card.get("kind")
        if kind not in FACT_KINDS:
            errors.append(f"{prefix} has invalid kind: {kind}")
        confidence = card.get("confidence")
        if confidence not in CONFIDENCE_VALUES:
            errors.append(f"{prefix} has invalid confidence: {confidence}")
        if kind == "inference" and isinstance(claim, str) and not INFERENCE_QUALIFIER.search(claim):
            errors.append(f"{prefix} inference requires an uncertainty qualifier")
        if kind == "conflict":
            note = card.get("conflict_note")
            if not isinstance(note, str) or not note.strip():
                errors.append(f"{prefix} conflict requires conflict_note")
    return errors


def validate_script(
    segments: Iterable[Mapping[str, Any]],
    *,
    format: str,
) -> list[str]:
    segment_list = list(segments)
    errors: list[str] = []
    if format not in {"solo", "dialogue"}:
        return [f"unknown script format: {format}"]
    allowed = {"narrator"} if format == "solo" else {"host", "guest"}
    observed: set[str] = set()
    if not segment_list:
        errors.append("script requires at least one segment")

    for index, segment in enumerate(segment_list):
        prefix = f"segment[{index}]"
        speaker = segment.get("speaker")
        text = segment.get("text")
        if speaker not in allowed:
            errors.append(f"{prefix} has invalid speaker for {format}: {speaker}")
        elif isinstance(speaker, str):
            observed.add(speaker)
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{prefix} requires non-empty text")
            continue
        if len(text) > 2_500:
            errors.append(f"{prefix} exceeds the 2500-character pre-segmentation limit")
        if SECRET_LIKE.search(text):
            errors.append(f"{prefix} contains secret-like assignment text")

    if format == "dialogue" and observed != {"host", "guest"}:
        errors.append("dialogue requires both host and guest speakers")
    return errors
