from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class CaptionCue:
    start_seconds: float
    end_seconds: float
    text: str


def split_caption_text(
    text: str,
    *,
    max_chars_per_line: int = 18,
    max_lines: int = 2,
) -> list[str]:
    if max_chars_per_line < 1 or max_lines < 1:
        raise ValueError("caption dimensions must be positive")
    clauses = [
        part.strip()
        for part in re.findall(r"[^。！？；!?;]+[。！？；!?;]?", text)
        if part.strip()
    ]
    lines: list[str] = []
    for clause in clauses:
        remaining = clause
        while len(remaining) > max_chars_per_line:
            cut = max_chars_per_line
            if remaining[cut - 1].isascii() and remaining[cut - 1].isalnum() and remaining[cut].isascii() and remaining[cut].isalnum():
                whitespace = remaining.rfind(" ", 0, cut)
                if whitespace > 0:
                    cut = whitespace
            lines.append(remaining[:cut].rstrip())
            remaining = remaining[cut:].lstrip()
        if remaining:
            lines.append(remaining)
    return [
        "\n".join(lines[index : index + max_lines])
        for index in range(0, len(lines), max_lines)
    ]


def _visible_length(text: str) -> int:
    return max(1, len("".join(text.split())))


def _try_merge_short_units(
    units: list[str],
    duration: float,
    min_duration: float,
    *,
    max_chars_per_line: int,
    max_lines: int,
) -> list[str]:
    merged = list(units)
    while len(merged) > 1:
        weights = [_visible_length(unit) for unit in merged]
        projected = [duration * weight / sum(weights) for weight in weights]
        short_index = next(
            (index for index, value in enumerate(projected) if value < min_duration),
            None,
        )
        if short_index is None:
            break

        neighbor_indexes = (
            [short_index + 1, short_index - 1]
            if short_index < len(merged) - 1
            else [short_index - 1]
        )
        did_merge = False
        for neighbor_index in neighbor_indexes:
            left = min(short_index, neighbor_index)
            right = max(short_index, neighbor_index)
            combined_text = merged[left].replace("\n", "") + merged[right].replace("\n", "")
            reflowed = split_caption_text(
                combined_text,
                max_chars_per_line=max_chars_per_line,
                max_lines=max_lines,
            )
            if len(reflowed) == 1:
                merged[left : right + 1] = reflowed
                did_merge = True
                break
        if not did_merge:
            break
    return merged


def build_caption_cues(
    items: Sequence[tuple[str, float]],
    *,
    max_chars_per_line: int = 18,
    max_lines: int = 2,
    min_duration: float = 0.8,
) -> list[CaptionCue]:
    cues: list[CaptionCue] = []
    offset = 0.0
    for text, duration in items:
        if duration <= 0:
            raise ValueError("caption audio duration must be positive")
        units = split_caption_text(
            text,
            max_chars_per_line=max_chars_per_line,
            max_lines=max_lines,
        )
        if not units:
            offset += duration
            continue
        units = _try_merge_short_units(
            units,
            duration,
            min_duration,
            max_chars_per_line=max_chars_per_line,
            max_lines=max_lines,
        )
        weights = [_visible_length(unit) for unit in units]
        weight_total = sum(weights)
        cursor = offset
        segment_end = offset + duration
        for index, (unit, weight) in enumerate(zip(units, weights)):
            end = (
                segment_end
                if index == len(units) - 1
                else cursor + duration * weight / weight_total
            )
            cues.append(CaptionCue(cursor, end, unit))
            cursor = end
        offset = segment_end
    return cues


def _timestamp(seconds: float) -> str:
    milliseconds = round(max(0.0, seconds) * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{milliseconds:03d}"


def render_srt(cues: Sequence[CaptionCue]) -> str:
    blocks = [
        f"{index}\n{_timestamp(cue.start_seconds)} --> {_timestamp(cue.end_seconds)}\n{cue.text}"
        for index, cue in enumerate(cues, start=1)
    ]
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def write_srt(cues: Sequence[CaptionCue], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_srt(cues), encoding="utf-8")
    return output_path
