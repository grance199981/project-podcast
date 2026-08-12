import json
import subprocess
import sys
from pathlib import Path

from project_podcast.audio import generate_cover, validate_wav
from project_podcast.tts.fake import FakeBackend


FIXTURE = Path(__file__).parent / "fixtures" / "small_project"


def run_cli(*args: str):
    return subprocess.run(
        [sys.executable, "-m", "project_podcast", *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_scan_emits_machine_readable_manifest(tmp_path):
    result = run_cli("scan", "--project-root", str(FIXTURE), "--output-root", str(tmp_path))
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["sources"][0]["relative_path"] == "README.md"
    assert (tmp_path / "scan.json").is_file()


def test_options_lists_defaults_and_all_choice_dimensions():
    result = run_cli("options")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["default_preset"] == "bedtime"
    assert "professional" in payload["content"]
    assert "documentary" in payload["styles"]
    assert payload["formats"] == ["solo", "dialogue"]
    assert payload["output_formats"] == ["mp3", "mp4"]
    assert payload["user_can_choose"] is True
    strategies = {item["id"]: item for item in payload["speech_strategies"]}
    assert set(strategies) == {
        "auto",
        "melo-mixed",
        "kokoro-bilingual",
        "kokoro-zh",
    }
    assert strategies["auto"]["default_for"] == "automatic language routing"
    assert "trade_off" in strategies["melo-mixed"]
    assert set(payload["engines"]) == {"kokoro", "melo"}


def test_preview_uses_fake_local_backend(tmp_path):
    result = run_cli(
        "preview",
        "--backend",
        "fake",
        "--project-name",
        "Demo",
        "--output-root",
        str(tmp_path),
        "--language",
        "zh",
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert len(payload["voices"]) == 2
    assert payload["language"] == "zh"


def test_validate_facts_returns_exit_five_for_unscanned_source(tmp_path):
    scan = tmp_path / "scan.json"
    facts = tmp_path / "facts.json"
    scan.write_text(json.dumps({"sources": [{"relative_path": "README.md"}]}), encoding="utf-8")
    facts.write_text(
        json.dumps(
            [
                {
                    "claim": "Unsupported",
                    "sources": ["missing.md"],
                    "confidence": "high",
                    "kind": "verified",
                }
            ]
        ),
        encoding="utf-8",
    )
    result = run_cli("validate-facts", "--scan", str(scan), "--facts", str(facts))
    assert result.returncode == 5
    assert "missing.md" in result.stderr


def test_fake_synthesis_writes_segment_manifest(tmp_path):
    script = tmp_path / "script.json"
    script.write_text(
        json.dumps([{"speaker": "narrator", "text": "你好，项目播客。"}], ensure_ascii=False),
        encoding="utf-8",
    )
    result = run_cli(
        "synthesize",
        "--script",
        str(script),
        "--format",
        "solo",
        "--backend",
        "fake",
        "--voice",
        "fake-warm",
        "--output-root",
        str(tmp_path / "run"),
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert len(payload["segments"]) == 1
    assert Path(payload["segments"][0]["audio_path"]).is_file()
    assert payload["requested_strategy"] == "auto"
    assert payload["resolved_strategy"] == "auto"
    assert payload["language_profile"] == "zh"
    assert payload["route_reason"] == "explicit-backend"
    assert payload["segments"][0]["display_text"] == "你好，项目播客。"
    assert payload["segments"][0]["language_profile"] == "zh"


def test_cloud_backend_cannot_be_selected_indirectly(tmp_path):
    script = tmp_path / "script.json"
    script.write_text(json.dumps([{"speaker": "narrator", "text": "你好"}]), encoding="utf-8")
    result = run_cli(
        "synthesize",
        "--script",
        str(script),
        "--format",
        "solo",
        "--backend",
        "cloud-example",
        "--voice",
        "voice",
        "--output-root",
        str(tmp_path / "run"),
    )
    assert result.returncode != 0
    assert "fallback" in result.stderr.lower() or "cloud" in result.stderr.lower()


def _write_synthesis_manifest(tmp_path: Path) -> Path:
    audio_path = tmp_path / "segment.wav"
    FakeBackend().synthesize("字幕导出测试。", "fake-warm", audio_path)
    assert validate_wav(audio_path).ok
    manifest = tmp_path / "synthesis.json"
    manifest.write_text(
        json.dumps(
            {
                "segments": [
                    {
                        "display_text": "字幕导出测试。",
                        "spoken_text": "字幕导出测试。",
                        "audio_path": str(audio_path),
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return manifest


def test_export_defaults_to_mp3_and_reports_single_final_file(tmp_path):
    manifest = _write_synthesis_manifest(tmp_path)
    cover = generate_cover("演示", "睡前了解", "2026-08-12", tmp_path / "cover.png")
    output = tmp_path / "episode.mp3"
    result = run_cli(
        "export",
        "--manifest",
        str(manifest),
        "--output",
        str(output),
        "--title",
        "演示播客",
        "--project-name",
        "演示",
        "--preset",
        "bedtime",
        "--preset-label",
        "睡前了解",
        "--date",
        "2026-08-12",
        "--cover",
        str(cover),
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["output_format"] == "mp3"
    assert payload["final_file"].endswith("episode.mp3")
    assert "subtitles" not in payload


def test_export_mp4_reports_video_and_srt_audit_path(tmp_path):
    manifest = _write_synthesis_manifest(tmp_path)
    cover = generate_cover("演示", "睡前了解", "2026-08-12", tmp_path / "cover.png")
    output = tmp_path / "episode.mp4"
    result = run_cli(
        "export",
        "--manifest",
        str(manifest),
        "--output",
        str(output),
        "--output-format",
        "mp4",
        "--title",
        "演示播客",
        "--project-name",
        "演示",
        "--preset",
        "bedtime",
        "--preset-label",
        "睡前了解",
        "--date",
        "2026-08-12",
        "--cover",
        str(cover),
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["output_format"] == "mp4"
    assert payload["final_file"].endswith("episode.mp4")
    assert payload["subtitles"].endswith("captions.srt")
    assert output.is_file()


def test_export_rejects_extension_that_disagrees_with_format(tmp_path):
    manifest = _write_synthesis_manifest(tmp_path)
    result = run_cli(
        "export",
        "--manifest",
        str(manifest),
        "--output",
        str(tmp_path / "wrong.mp3"),
        "--output-format",
        "mp4",
        "--title",
        "演示播客",
        "--project-name",
        "演示",
        "--preset",
        "bedtime",
        "--date",
        "2026-08-12",
    )
    assert result.returncode == 7
    assert "extension" in result.stderr.lower()
