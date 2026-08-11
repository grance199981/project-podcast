from pathlib import Path

from project_podcast.scanner import ScanBudget, scan_project


ROOT = Path(__file__).parent / "fixtures" / "small_project"
PRIVACY_ROOT = Path(__file__).parent / "fixtures" / "privacy_project"


def test_readme_is_selected_before_metadata_and_source():
    result = scan_project(ROOT, ScanBudget(max_files=3, max_bytes=30_000))
    paths = [item.relative_path for item in result.sources]
    assert paths[0] == "README.md"
    assert "pyproject.toml" in paths


def test_budget_is_never_exceeded():
    result = scan_project(ROOT, ScanBudget(max_files=1, max_bytes=500))
    assert len(result.sources) <= 1
    assert result.total_bytes <= 500


def test_scanner_records_skipped_reasons():
    result = scan_project(ROOT, ScanBudget(max_files=1, max_bytes=500))
    assert any(item.reason == "file_budget" for item in result.skipped)


def test_scanner_never_returns_private_fixture_content():
    result = scan_project(PRIVACY_ROOT, ScanBudget(max_files=20, max_bytes=30_000))
    paths = {item.relative_path for item in result.sources}
    assert ".env" not in paths
    assert "data/subjects.csv" not in paths
    assert "docs/internal.md" not in paths
    assert "docs/public.md" in paths


def test_scan_fingerprints_and_decodes_text():
    result = scan_project(ROOT, ScanBudget(max_files=3, max_bytes=30_000))
    readme = result.sources[0]
    assert len(readme.sha256) == 64
    assert "Tiny Weather Cache" in readme.excerpt
