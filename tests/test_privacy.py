from pathlib import Path

from project_podcast.privacy import PrivacyPolicy


ROOT = Path(__file__).parent / "fixtures" / "privacy_project"


def test_sensitive_and_generated_paths_are_excluded():
    policy = PrivacyPolicy.for_project(ROOT)
    assert policy.is_excluded(ROOT / ".env")
    assert policy.is_excluded(ROOT / "data" / "subjects.csv")
    assert policy.is_excluded(ROOT / "node_modules" / "x.js")
    assert policy.is_excluded(ROOT / "project-podcast" / "old.mp3")


def test_podcastignore_is_applied_before_file_read():
    policy = PrivacyPolicy.for_project(ROOT)
    assert policy.is_excluded(ROOT / "docs" / "internal.md")
    assert not policy.is_excluded(ROOT / "docs" / "public.md")


def test_path_outside_project_is_rejected():
    policy = PrivacyPolicy.for_project(ROOT)
    assert policy.is_excluded(ROOT.parent / "outside.md")


def test_secret_extensions_and_model_weights_are_excluded():
    policy = PrivacyPolicy.for_project(ROOT)
    assert policy.is_excluded(ROOT / "certificate.pem")
    assert policy.is_excluded(ROOT / "weights.safetensors")
