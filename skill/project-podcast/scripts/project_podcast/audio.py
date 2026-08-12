from __future__ import annotations

import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from mutagen.id3 import APIC, COMM, TALB, TDRC, TIT2, TPE1, ID3, ID3NoHeaderError
from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class AudioValidation:
    ok: bool
    reason: str = ""
    frames: int = 0
    sample_rate: int = 0
    channels: int = 0


def validate_wav(path: Path) -> AudioValidation:
    if not path.is_file() or path.stat().st_size == 0:
        return AudioValidation(False, "WAV file is missing or empty")
    try:
        with wave.open(str(path), "rb") as audio:
            frames = audio.getnframes()
            sample_rate = audio.getframerate()
            channels = audio.getnchannels()
    except (OSError, EOFError, wave.Error) as exc:
        return AudioValidation(False, f"WAV is unreadable: {exc}")
    if frames <= 0:
        return AudioValidation(False, "WAV contains no frames")
    if channels not in {1, 2}:
        return AudioValidation(False, f"unsupported channel count: {channels}")
    if not 16_000 <= sample_rate <= 48_000:
        return AudioValidation(False, f"unsupported sample rate: {sample_rate}")
    return AudioValidation(True, frames=frames, sample_rate=sample_rate, channels=channels)


def build_ffmpeg_command(
    *,
    concat_file: Path,
    output_file: Path,
    ffmpeg_path: str | None = None,
) -> list[str]:
    executable = ffmpeg_path or shutil.which("ffmpeg") or _bundled_ffmpeg()
    if not executable:
        raise RuntimeError("FFmpeg is not installed; WAV segments were preserved")
    return [
        executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-af",
        "loudnorm=I=-18:LRA=7:TP=-1.5",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "112k",
        str(output_file),
    ]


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
        f"force_style='FontName={font_name},FontSize=30,MarginV=42,Outline=1,Shadow=0,Alignment=2,"
        "BorderStyle=3,BackColour=&H80000000'[v];"
        "[1:a]loudnorm=I=-18:LRA=7:TP=-1.5[a]"
    )
    return [
        executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-loop",
        "1",
        "-i",
        str(cover_file),
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-filter_complex",
        video_filter,
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "25",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_file),
    ]


def _bundled_ffmpeg() -> str | None:
    try:
        import imageio_ffmpeg

        executable = imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError, OSError):
        return None
    return executable if Path(executable).is_file() else None


def write_concat_manifest(paths: Sequence[Path], manifest_path: Path) -> Path:
    if not paths:
        raise ValueError("at least one audio segment is required")
    lines: list[str] = []
    for path in paths:
        normalized = str(path.resolve()).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{normalized}'")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest_path


def _font(size: int) -> ImageFont.ImageFont:
    candidates = (
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyhbd.ttc"),
        Path("C:/Windows/Fonts/arial.ttf"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default(size=max(10, size // 3))


def _fit_title(draw: ImageDraw.ImageDraw, title: str, max_width: int) -> tuple[str, ImageFont.ImageFont]:
    for size in range(110, 45, -5):
        font = _font(size)
        if draw.textbbox((0, 0), title, font=font)[2] <= max_width:
            return title, font
    midpoint = max(1, len(title) // 2)
    return f"{title[:midpoint]}\n{title[midpoint:]}", _font(58)


def generate_cover(
    project_name: str,
    preset_label: str,
    date: str,
    output_path: Path,
) -> Path:
    image = Image.new("RGB", (1400, 1400), "#111827")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((90, 90, 1310, 1310), radius=55, fill="#172554", outline="#60A5FA", width=8)
    draw.text((150, 170), "PROJECT PODCAST", font=_font(44), fill="#93C5FD")
    title, title_font = _fit_title(draw, project_name, 1100)
    draw.multiline_text((150, 430), title, font=title_font, fill="white", spacing=24)
    draw.text((150, 1060), preset_label, font=_font(54), fill="#BFDBFE")
    draw.text((150, 1160), date, font=_font(38), fill="#93C5FD")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")
    return output_path


def write_mp3_metadata(
    output_file: Path,
    *,
    title: str,
    project_name: str,
    preset: str,
    date: str,
    cover_path: Path,
) -> None:
    try:
        tags = ID3(output_file)
    except ID3NoHeaderError:
        tags = ID3()
    tags.delall("TIT2")
    tags.delall("TALB")
    tags.delall("TPE1")
    tags.delall("TDRC")
    tags.delall("COMM")
    tags.delall("APIC")
    tags.add(TIT2(encoding=3, text=title))
    tags.add(TALB(encoding=3, text="Project Podcast"))
    tags.add(TPE1(encoding=3, text="Codex"))
    tags.add(TDRC(encoding=3, text=date))
    tags.add(COMM(encoding=3, lang="eng", desc="preset", text=f"{project_name}; preset={preset}"))
    tags.add(
        APIC(
            encoding=3,
            mime="image/png",
            type=3,
            desc="Cover",
            data=cover_path.read_bytes(),
        )
    )
    tags.save(output_file)


def export_mp3(
    segment_paths: Sequence[Path],
    output_file: Path,
    *,
    title: str,
    project_name: str,
    preset: str,
    date: str,
    cover_path: Path,
    ffmpeg_path: str | None = None,
) -> Path:
    for path in segment_paths:
        validation = validate_wav(path)
        if not validation.ok:
            raise ValueError(f"invalid segment {path}: {validation.reason}")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    manifest = write_concat_manifest(segment_paths, output_file.with_suffix(".segments.txt"))
    command = build_ffmpeg_command(
        concat_file=manifest,
        output_file=output_file,
        ffmpeg_path=ffmpeg_path,
    )
    completed = subprocess.run(command, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"FFmpeg export failed: {completed.stderr.strip()}")
    if not output_file.is_file() or output_file.stat().st_size == 0:
        raise RuntimeError("FFmpeg reported success but did not create an MP3")
    write_mp3_metadata(
        output_file,
        title=title,
        project_name=project_name,
        preset=preset,
        date=date,
        cover_path=cover_path,
    )
    manifest.unlink(missing_ok=True)
    return output_file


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
    completed = subprocess.run(
        command,
        cwd=output_file.parent,
        text=True,
        capture_output=True,
        check=False,
    )
    manifest.unlink(missing_ok=True)
    if completed.returncode != 0:
        raise RuntimeError(f"FFmpeg MP4 export failed: {completed.stderr.strip()}")
    if not output_file.is_file() or output_file.stat().st_size == 0:
        raise RuntimeError("FFmpeg reported success but did not create an MP4")
    return output_file
