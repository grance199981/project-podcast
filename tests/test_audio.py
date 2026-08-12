import shutil
import subprocess

import pytest
from mutagen.id3 import ID3

from project_podcast.audio import (
    build_ffmpeg_command,
    build_mp4_command,
    export_mp3,
    export_subtitled_mp4,
    generate_cover,
    validate_wav,
    write_concat_manifest,
)
from project_podcast.subtitles import build_caption_cues, write_srt
from project_podcast.tts.fake import FakeBackend


def test_zero_length_wav_is_rejected(tmp_path):
    path = tmp_path / "empty.wav"
    path.write_bytes(b"")
    result = validate_wav(path)
    assert result.ok is False
    assert result.reason


def test_valid_fake_wav_is_accepted(tmp_path):
    path = tmp_path / "voice.wav"
    FakeBackend().synthesize("你好", "fake-warm", path)
    result = validate_wav(path)
    assert result.ok is True
    assert result.sample_rate == 24_000


def test_ffmpeg_command_has_spoken_word_output_settings(tmp_path):
    command = build_ffmpeg_command(
        concat_file=tmp_path / "segments.txt",
        output_file=tmp_path / "episode.mp3",
        ffmpeg_path="ffmpeg",
    )
    joined = " ".join(command)
    assert "-b:a 112k" in joined
    assert "loudnorm" in joined
    assert command[-1].endswith("episode.mp3")


def test_ffmpeg_command_uses_bundled_runtime_when_path_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr("project_podcast.audio.shutil.which", lambda _: None)
    command = build_ffmpeg_command(
        concat_file=tmp_path / "segments.txt",
        output_file=tmp_path / "episode.mp3",
    )
    assert "imageio_ffmpeg" in command[0].lower()


def test_concat_manifest_uses_absolute_paths(tmp_path):
    first = tmp_path / "one.wav"
    second = tmp_path / "two.wav"
    first.write_bytes(b"x")
    second.write_bytes(b"y")
    manifest = write_concat_manifest([first, second], tmp_path / "segments.txt")
    text = manifest.read_text(encoding="utf-8")
    assert str(first.resolve()).replace("\\", "/") in text
    assert str(second.resolve()).replace("\\", "/") in text


def test_cover_is_created_at_podcast_size(tmp_path):
    cover = generate_cover("Tiny Weather Cache", "睡前了解", "2026-08-11", tmp_path / "cover.png")
    from PIL import Image

    with Image.open(cover) as image:
        assert image.size == (1400, 1400)


def test_export_creates_mp3_with_title_and_cover(tmp_path):
    backend = FakeBackend()
    segments = []
    for index, text in enumerate(("第一段。", "第二段。")):
        path = tmp_path / f"{index}.wav"
        backend.synthesize(text, "fake-warm", path)
        segments.append(path)
    cover = generate_cover("Demo", "睡前了解", "2026-08-11", tmp_path / "cover.png")
    output = export_mp3(
        segments,
        tmp_path / "episode.mp3",
        title="Demo Podcast",
        project_name="Demo",
        preset="bedtime",
        date="2026-08-11",
        cover_path=cover,
    )
    assert output.stat().st_size > 1_000
    tags = ID3(output)
    assert str(tags["TIT2"]) == "Demo Podcast"
    assert tags.getall("APIC")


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
    assert "+faststart" in joined
    assert "1280:720" in joined
    assert "BorderStyle=3" in joined
    assert "BackColour=&H80000000" in joined


def test_export_subtitled_mp4_decodes_from_unicode_space_path(tmp_path):
    run_root = tmp_path / "中文路径 with space"
    run_root.mkdir()
    backend = FakeBackend()
    segment_paths = []
    caption_items = []
    for index, text in enumerate(("第一段字幕。", "第二段字幕。")):
        path = run_root / f"{index}.wav"
        backend.synthesize(text, "fake-warm", path)
        validation = validate_wav(path)
        segment_paths.append(path)
        caption_items.append((text, validation.frames / validation.sample_rate))
    cover = generate_cover("演示项目", "睡前了解", "2026-08-12", run_root / "cover.png")
    subtitles = write_srt(build_caption_cues(caption_items), run_root / "captions.srt")

    output = export_subtitled_mp4(
        segment_paths,
        run_root / "episode.mp4",
        cover_path=cover,
        subtitle_path=subtitles,
    )

    assert output.stat().st_size > 1_000
    import imageio_ffmpeg

    decoded = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(output), "-f", "null", "NUL"],
        text=True,
        capture_output=True,
        check=False,
    )
    assert decoded.returncode == 0, decoded.stderr
