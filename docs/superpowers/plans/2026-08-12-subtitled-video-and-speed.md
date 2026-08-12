# Subtitled Video and Speed Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an opt-in, single-file MP4 export with burned Chinese subtitles and make narration speed preset-aware and user-overridable.

**Architecture:** A new pure subtitle module converts synthesis-manifest text plus measured WAV durations into deterministic cues and UTF-8 SRT. The existing audio module remains the FFmpeg boundary and gains a separate static-cover H.264/AAC exporter, while configuration and CLI layers select MP3 or MP4 without changing the default MP3 path.

**Tech Stack:** Python 3.12, dataclasses, `wave`, Pillow, FFmpeg/libass via `imageio-ffmpeg`, argparse, pytest

---

## File map

- Create `skill/project-podcast/scripts/project_podcast/subtitles.py`: caption splitting, timing, wrapping, SRT serialization.
- Create `tests/test_subtitles.py`: deterministic unit coverage for subtitle timing and text.
- Modify `skill/project-podcast/scripts/project_podcast/audio.py`: FFmpeg MP4 command construction, Chinese-font validation, and export.
- Modify `skill/project-podcast/scripts/project_podcast/models.py`: add resolved narration speed.
- Modify `skill/project-podcast/scripts/project_podcast/config.py`: preset speed defaults, MP4 allowance, range validation.
- Modify `skill/project-podcast/scripts/project_podcast/cli.py`: advertise MP4, choose exporter, and expose the chosen final file.
- Modify `tests/test_audio.py`, `tests/test_config.py`, and `tests/test_cli_e2e.py`: integration and regression coverage.
- Modify `skill/project-podcast/SKILL.md` and `skill/project-podcast/references/file-formats.md`: user-facing choices and run artifacts.
- Modify `README.md`: development and acceptance commands.

### Task 1: Deterministic subtitle timeline

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/subtitles.py`
- Create: `tests/test_subtitles.py`

- [ ] **Step 1: Write failing tests for splitting, timing, and SRT output**

```python
from project_podcast.subtitles import CaptionCue, build_caption_cues, render_srt


def test_build_caption_cues_are_monotonic_and_cover_audio():
    cues = build_caption_cues(
        [("第一句。第二句更长一些。", 4.0), ("最后一句。", 2.0)],
        max_chars_per_line=8,
        min_duration=0.6,
    )
    assert cues[0].start_seconds == 0.0
    assert cues[-1].end_seconds == 6.0
    assert all(left.end_seconds <= right.start_seconds for left, right in zip(cues, cues[1:]))
    assert all(len(line) <= 8 for cue in cues for line in cue.text.splitlines())


def test_render_srt_contains_utf8_text_and_millisecond_timestamps():
    text = render_srt([CaptionCue(0.0, 1.25, "你好，项目。")])
    assert "00:00:00,000 --> 00:00:01,250" in text
    assert "你好，项目。" in text
```

- [ ] **Step 2: Run the focused tests and verify the missing module failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_subtitles.py -q`

Expected: FAIL during collection with `ModuleNotFoundError: project_podcast.subtitles`.

- [ ] **Step 3: Implement the pure subtitle module**

Create `subtitles.py` with this implementation, preserving punctuation and exact segment endpoints:

```python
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


def split_caption_text(text: str, *, max_chars_per_line: int = 18, max_lines: int = 2) -> list[str]:
    if max_chars_per_line < 1 or max_lines < 1:
        raise ValueError("caption dimensions must be positive")
    clauses = [part.strip() for part in re.findall(r"[^。！？；!?;]+[。！？；!?;]?", text) if part.strip()]
    lines: list[str] = []
    for clause in clauses:
        lines.extend(clause[index:index + max_chars_per_line] for index in range(0, len(clause), max_chars_per_line))
    return ["\n".join(lines[index:index + max_lines]) for index in range(0, len(lines), max_lines)]


def _visible_length(text: str) -> int:
    return max(1, len("".join(text.split())))


def _merge_short_units(units: list[str], duration: float, min_duration: float) -> list[str]:
    merged = list(units)
    while len(merged) > 1:
        weights = [_visible_length(unit) for unit in merged]
        projected = [duration * weight / sum(weights) for weight in weights]
        short_index = next((index for index, value in enumerate(projected) if value < min_duration), None)
        if short_index is None:
            return merged
        if short_index < len(merged) - 1:
            merged[short_index:short_index + 2] = [merged[short_index] + "\n" + merged[short_index + 1]]
        else:
            merged[-2:] = [merged[-2] + "\n" + merged[-1]]
    return merged


def build_caption_cues(
    items: Sequence[tuple[str, float]],
    *,
    max_chars_per_line: int = 18,
    min_duration: float = 0.8,
) -> list[CaptionCue]:
    cues: list[CaptionCue] = []
    offset = 0.0
    for text, duration in items:
        if duration <= 0:
            raise ValueError("caption audio duration must be positive")
        units = split_caption_text(text, max_chars_per_line=max_chars_per_line)
        if not units:
            offset += duration
            continue
        units = _merge_short_units(units, duration, min_duration)
        weights = [_visible_length(unit) for unit in units]
        cursor = offset
        segment_end = offset + duration
        for index, (unit, weight) in enumerate(zip(units, weights)):
            end = segment_end if index == len(units) - 1 else cursor + duration * weight / sum(weights)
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
```

Split first at `。！？；!?;` boundaries, then wrap overlong text without dropping punctuation. Allocate each WAV segment's exact duration among its caption units in proportion to non-whitespace character counts. Merge a unit into an adjacent unit when its proportional duration would be shorter than `min_duration`. Clamp the final cue of each segment to the segment end so cumulative floating-point error cannot create overlap.

- [ ] **Step 4: Run focused tests and verify they pass**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_subtitles.py -q`

Expected: all tests in `tests/test_subtitles.py` pass.

- [ ] **Step 5: Commit the subtitle timeline unit**

```powershell
git add skill/project-podcast/scripts/project_podcast/subtitles.py tests/test_subtitles.py
git commit -m "feat: generate timed subtitle tracks"
```

### Task 2: Burned-subtitle MP4 exporter

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/audio.py`
- Modify: `tests/test_audio.py`

- [ ] **Step 1: Write failing command and integration tests**

Add tests that assert the MP4 command contains `subtitles`, `libx264`, `yuv420p`, `aac`, `+faststart`, and `1280:720`. Add an integration test that synthesizes two fake WAV files under a 中文路径-and-space directory, generates a cover and SRT, exports `episode.mp4`, then runs the bundled FFmpeg with `-v error -i episode.mp4 -f null NUL` and expects exit code zero.

```python
def test_mp4_command_burns_subtitles_and_uses_phone_compatible_codecs(tmp_path):
    command = build_mp4_command(
        concat_file=tmp_path / "segments.txt",
        cover_file=tmp_path / "cover.png",
        subtitle_file=tmp_path / "captions.srt",
        output_file=tmp_path / "episode.mp4",
        ffmpeg_path="ffmpeg",
    )
    joined = " ".join(command)
    assert "subtitles" in joined
    assert "libx264" in joined
    assert "yuv420p" in joined
    assert "aac" in joined
    assert "1280:720" in joined
```

- [ ] **Step 2: Run the focused tests and verify undefined-symbol failures**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_audio.py -q`

Expected: FAIL because `build_mp4_command` and `export_subtitled_mp4` do not exist.

- [ ] **Step 3: Implement font discovery and MP4 export**

Add the following functions to `audio.py`; reuse the existing `_bundled_ffmpeg`, `validate_wav`, and `write_concat_manifest` helpers:

```python
def find_chinese_font() -> Path:
    candidates = (
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyhbd.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("no supported Chinese font was found for burned subtitles")


def build_mp4_command(
    *,
    concat_file: Path,
    cover_file: Path,
    subtitle_file: Path,
    output_file: Path,
    ffmpeg_path: str | None = None,
    font_name: str = "Microsoft YaHei",
) -> list[str]:
    executable = ffmpeg_path or shutil.which("ffmpeg") or _bundled_ffmpeg()
    if not executable:
        raise RuntimeError("FFmpeg is not installed; WAV and subtitle files were preserved")
    subtitle_name = subtitle_file.name.replace("'", r"\'")
    video_filter = (
        "[0:v]scale=720:720:force_original_aspect_ratio=decrease,"
        "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x111827,"
        f"subtitles=filename='{subtitle_name}':"
        f"force_style='FontName={font_name},FontSize=30,MarginV=42,Outline=2,Shadow=1,Alignment=2'[v];"
        "[1:a]loudnorm=I=-18:LRA=7:TP=-1.5[a]"
    )
    return [
        executable, "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-i", str(cover_file),
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-filter_complex", video_filter,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "25",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest",
        str(output_file),
    ]


def export_subtitled_mp4(
    segment_paths: Sequence[Path],
    output_file: Path,
    *,
    cover_path: Path,
    subtitle_path: Path,
    ffmpeg_path: str | None = None,
) -> Path:
    for path in segment_paths:
        validation = validate_wav(path)
        if not validation.ok:
            raise ValueError(f"invalid segment {path}: {validation.reason}")
    if not cover_path.is_file() or not subtitle_path.is_file():
        raise ValueError("cover and subtitle files are required for MP4 export")
    font_path = find_chinese_font()
    font_name = "SimHei" if font_path.stem.lower() == "simhei" else "Microsoft YaHei"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    local_subtitle = output_file.with_name("captions.srt")
    if subtitle_path.resolve() != local_subtitle.resolve():
        shutil.copy2(subtitle_path, local_subtitle)
    manifest = write_concat_manifest(segment_paths, output_file.with_suffix(".segments.txt"))
    command = build_mp4_command(
        concat_file=manifest,
        cover_file=cover_path.resolve(),
        subtitle_file=local_subtitle,
        output_file=output_file.resolve(),
        ffmpeg_path=ffmpeg_path,
        font_name=font_name,
    )
    completed = subprocess.run(command, cwd=output_file.parent, text=True, capture_output=True, check=False)
    manifest.unlink(missing_ok=True)
    if completed.returncode != 0:
        raise RuntimeError(f"FFmpeg MP4 export failed: {completed.stderr.strip()}")
    if not output_file.is_file() or output_file.stat().st_size == 0:
        raise RuntimeError("FFmpeg reported success but did not create an MP4")
    return output_file
```

Validate every WAV with `validate_wav`. Require one of `msyh.ttc`, `msyhbd.ttc`, or `simhei.ttf`. Run FFmpeg from the output directory and refer to the copied/local SRT by a relative filename so Windows drive-colon escaping cannot corrupt the libass filter. Use a filter graph equivalent to:

```text
[0:v]scale=720:720:force_original_aspect_ratio=decrease,
pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x111827,
subtitles='captions.srt':force_style='FontName=Microsoft YaHei,FontSize=30,MarginV=42,Outline=2,Shadow=1,Alignment=2'[v];
[1:a]loudnorm=I=-18:LRA=7:TP=-1.5[a]
```

Encode with `-c:v libx264 -pix_fmt yuv420p -r 25 -c:a aac -b:a 128k -movflags +faststart -shortest`. Raise a clear `RuntimeError` on missing libass/font, nonzero FFmpeg status, or an empty output.

- [ ] **Step 4: Run focused tests and decode the generated MP4**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_audio.py -q`

Expected: all audio tests pass and the integration MP4 decodes with no FFmpeg errors.

- [ ] **Step 5: Commit the video exporter**

```powershell
git add skill/project-podcast/scripts/project_podcast/audio.py tests/test_audio.py
git commit -m "feat: export burned-subtitle mp4"
```

### Task 3: Preset speed and CLI format selection

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/models.py`
- Modify: `skill/project-podcast/scripts/project_podcast/config.py`
- Modify: `skill/project-podcast/scripts/project_podcast/cli.py`
- Modify: `tests/test_config.py`
- Modify: `tests/test_cli_e2e.py`

- [ ] **Step 1: Write failing configuration tests**

```python
def test_bedtime_uses_slower_default_speed():
    assert resolve_config().speed == 0.88


def test_other_presets_keep_normal_speed():
    assert resolve_config(request_overrides={"preset": "handoff"}).speed == 1.0


@pytest.mark.parametrize("speed", [0.69, 1.21, "fast"])
def test_invalid_speed_is_rejected(speed):
    with pytest.raises(ValueError, match="speed"):
        resolve_config(request_overrides={"speed": speed})


def test_subtitle_request_can_select_mp4():
    assert resolve_config(request_overrides={"output_format": "mp4"}).output_format == "mp4"
```

Add CLI expectations that `options` returns `output_formats == ["mp3", "mp4"]`, MP3 remains the export default, and `export --output-format mp4` returns one `final_file` ending in `.mp4` plus the SRT audit path.

- [ ] **Step 2: Run config and CLI tests and verify failures**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_config.py tests/test_cli_e2e.py -q`

Expected: FAIL because speed is absent and MP4 is not allowed or advertised.

- [ ] **Step 3: Implement configuration defaults and validation**

Add `speed: float = 1.0` to `ResolvedConfig`. Add `"speed": 0.88` to the bedtime preset and `"speed": 1.0` to every other preset. Change `ALLOWED_OUTPUT` to `{"mp3", "mp4"}` and validate that speed is an `int` or `float`, excluding booleans, within `0.7 <= speed <= 1.2`.

- [ ] **Step 4: Implement CLI selection and SRT generation**

Update `options` to advertise both output formats. Extend `export` with `--output-format {mp3,mp4}` defaulting to `mp3`. For MP4, read each manifest item's `display_text` and WAV duration, build cues, write `captions.srt`, and invoke `export_subtitled_mp4`. Reject an output extension that does not match the chosen format. Return:

```json
{
  "output_format": "mp4",
  "final_file": "<absolute episode.mp4>",
  "cover": "<absolute cover.png>",
  "subtitles": "<absolute captions.srt>"
}
```

For MP3 return the same schema without `subtitles`, while retaining the legacy `mp3` field for compatibility. Extend `status` to list MP3 and MP4 final files.

- [ ] **Step 5: Run focused config and CLI tests**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_config.py tests/test_cli_e2e.py -q`

Expected: all focused tests pass.

- [ ] **Step 6: Commit configuration and CLI integration**

```powershell
git add skill/project-podcast/scripts/project_podcast/models.py skill/project-podcast/scripts/project_podcast/config.py skill/project-podcast/scripts/project_podcast/cli.py tests/test_config.py tests/test_cli_e2e.py
git commit -m "feat: add subtitle format and preset speed choices"
```

### Task 4: Skill contract, documentation, and real acceptance artifact

**Files:**
- Modify: `skill/project-podcast/SKILL.md`
- Modify: `skill/project-podcast/references/file-formats.md`
- Modify: `README.md`
- Modify: `tests/test_skill_contract.py`

- [ ] **Step 1: Write a failing skill-contract test**

Require `SKILL.md` to state all of: MP3 remains default, an explicit subtitle/video request selects a single burned-subtitle MP4, bedtime speed is `0.88`, speed can be overridden from `0.7–1.2`, and processing remains local.

```python
def test_skill_explains_subtitle_and_speed_choices():
    text = SKILL_PATH.read_text(encoding="utf-8")
    for phrase in ("MP3", "MP4", "烧录字幕", "0.88", "0.7", "1.2", "本地"):
        assert phrase in text
```

- [ ] **Step 2: Run the skill-contract test and verify failure**

Run: `D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest tests/test_skill_contract.py -q`

Expected: FAIL because the new format and speed behavior is not documented.

- [ ] **Step 3: Update workflow and reference documentation**

Document the choice reminder before defaults, the subtitle intent triggers, the single-final-file rule, the internal `captions.srt` audit artifact, the MP4 command example, bedtime `0.88`, other presets `1.0`, and explicit `0.7–1.2` override. Keep cloud TTS opt-in only and keep the selected voice defaults unchanged.

- [ ] **Step 4: Run the complete automated verification suite**

Run:

```powershell
D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -m pytest -q
D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe -X utf8 C:\Users\zijia\.codex\skills\.system\skill-creator\scripts\quick_validate.py skill\project-podcast
git diff --check
```

Expected: pytest reports zero failures, the official validator prints `Skill is valid!`, and `git diff --check` prints nothing.

- [ ] **Step 5: Generate and inspect a real local Kokoro subtitle sample**

Synthesize the existing Tiny Weather Cache acceptance script with `zm_yunyang` at speed `0.88`, export a burned-subtitle MP4, decode it with FFmpeg, and extract a frame during a subtitle interval. Confirm the MP4 is 1280×720, its audio/video duration matches within one second, the extracted frame visibly contains Chinese subtitles, and no network access was used.

- [ ] **Step 6: Commit docs and contract tests**

```powershell
git add skill/project-podcast/SKILL.md skill/project-podcast/references/file-formats.md README.md tests/test_skill_contract.py
git commit -m "docs: explain subtitle video and speed controls"
```

- [ ] **Step 7: Install the approved global Skill and verify the installed copy**

Copy `skill/project-podcast` to `C:\Users\zijia\.codex\skills\project-podcast` only after the repository tests pass. Do not copy development tests, worktree metadata, model weights, previews, or acceptance-run artifacts. Run the official `quick_validate.py` against the installed directory and compare a recursive SHA-256 manifest of source and installed files; both must pass before reporting installation success.

- [ ] **Step 8: Finish the feature branch checkpoint**

Run `git status --short --branch` and `git log -8 --oneline`. The worktree must be clean and each logical batch must have a focused commit before invoking `superpowers:finishing-a-development-branch` for the final integration choice.
