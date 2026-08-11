import json
import subprocess
import sys
from pathlib import Path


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


def test_preview_uses_fake_local_backend(tmp_path):
    result = run_cli(
        "preview",
        "--backend",
        "fake",
        "--project-name",
        "Demo",
        "--output-root",
        str(tmp_path),
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert len(payload["voices"]) == 2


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
