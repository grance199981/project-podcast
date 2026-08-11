import json

from project_podcast.artifacts import RunArtifacts, fingerprint


def test_fingerprint_is_stable_and_order_independent_for_mappings():
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})


def test_episode_directory_and_latest_pointer(tmp_path):
    artifacts = RunArtifacts.create(tmp_path, "Tiny Weather Cache", "solo", "2026-08-11")
    artifacts.mark_latest()
    assert artifacts.root.name == "2026-08-11-tiny-weather-cache-solo"
    latest = tmp_path / "project-podcast" / "latest.txt"
    assert latest.read_text(encoding="utf-8").strip() == str(artifacts.root)


def test_stage_validity_depends_on_input_fingerprint(tmp_path):
    artifacts = RunArtifacts.create(tmp_path, "Demo", "solo", "2026-08-11")
    artifacts.write_stage("scan", {"ok": True}, input_fingerprint="abc")
    assert artifacts.stage_is_valid("scan", "abc")
    assert not artifacts.stage_is_valid("scan", "changed")


def test_stage_payload_uses_versioned_envelope(tmp_path):
    artifacts = RunArtifacts.create(tmp_path, "Demo", "solo", "2026-08-11")
    path = artifacts.write_stage("facts", {"count": 2}, input_fingerprint="input")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload == {
        "schema_version": 1,
        "input_fingerprint": "input",
        "payload": {"count": 2},
    }


def test_invalid_stage_name_is_rejected(tmp_path):
    artifacts = RunArtifacts.create(tmp_path, "Demo", "solo", "2026-08-11")
    try:
        artifacts.write_stage("../escape", {}, input_fingerprint="x")
    except ValueError as exc:
        assert "stage" in str(exc)
    else:
        raise AssertionError("unsafe stage names must be rejected")
