from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from project_podcast.models import SourceRecord
from project_podcast.privacy import PrivacyPolicy


TEXT_SUFFIXES = {
    ".md", ".txt", ".toml", ".json", ".yaml", ".yml",
    ".py", ".js", ".ts", ".tsx", ".jsx", ".rs", ".go",
}
CONTROL_FILES = {".podcastignore", ".project-podcast.yml", ".podcast-pronunciations.yml"}


@dataclass(frozen=True)
class ScanBudget:
    max_files: int = 40
    max_bytes: int = 500_000

    def __post_init__(self) -> None:
        if self.max_files < 1 or self.max_bytes < 1:
            raise ValueError("scan budgets must be positive")


@dataclass(frozen=True)
class SkippedPath:
    relative_path: str
    reason: str


@dataclass(frozen=True)
class ScanResult:
    project_root: str
    sources: tuple[SourceRecord, ...]
    skipped: tuple[SkippedPath, ...]
    total_bytes: int

    def to_dict(self) -> dict[str, object]:
        return {
            "project_root": self.project_root,
            "sources": [source.to_dict() for source in self.sources],
            "skipped": [
                {"relative_path": item.relative_path, "reason": item.reason}
                for item in self.skipped
            ],
            "total_bytes": self.total_bytes,
        }


def candidate_rank(relative: str) -> tuple[int, str]:
    normalized = relative.replace("\\", "/")
    name = Path(normalized).name.lower()
    if name.startswith("readme"):
        return (0, normalized.lower())
    if name in {"architecture.md", "contributing.md", "changelog.md"}:
        return (1, normalized.lower())
    if name in {"pyproject.toml", "package.json", "cargo.toml"}:
        return (2, normalized.lower())
    if normalized.lower().startswith("docs/") and name.endswith((".md", ".txt")):
        return (3, normalized.lower())
    return (4, normalized.lower())


def _discover_candidates(root: Path, policy: PrivacyPolicy) -> tuple[list[Path], list[SkippedPath]]:
    candidates: list[Path] = []
    skipped: list[SkippedPath] = []
    for current, directory_names, file_names in os.walk(root, topdown=True):
        current_path = Path(current)
        kept_directories: list[str] = []
        for name in directory_names:
            directory = current_path / name
            relative = directory.relative_to(root).as_posix()
            if policy.is_excluded(directory / "__podcast_probe__"):
                skipped.append(SkippedPath(relative, "privacy_policy"))
            else:
                kept_directories.append(name)
        directory_names[:] = kept_directories

        for name in file_names:
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            if policy.is_excluded(path):
                skipped.append(SkippedPath(relative, "privacy_policy"))
                continue
            if name.lower() in CONTROL_FILES:
                skipped.append(SkippedPath(relative, "control_file"))
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES:
                skipped.append(SkippedPath(relative, "unsupported_type"))
                continue
            candidates.append(path)
    candidates.sort(key=lambda path: candidate_rank(path.relative_to(root).as_posix()))
    return candidates, skipped


def _read_source(path: Path) -> tuple[bytes, str, tuple[str, ...]] | None:
    data = path.read_bytes()
    if b"\x00" in data[:4096]:
        return None
    warnings: list[str] = []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
        warnings.append("invalid_utf8_replaced")
    return data, text.replace("\r\n", "\n"), tuple(warnings)


def scan_project(project_root: Path, budget: ScanBudget | None = None) -> ScanResult:
    root = project_root.resolve()
    if not root.is_dir():
        raise ValueError(f"project root is not a directory: {root}")
    active_budget = budget or ScanBudget()
    policy = PrivacyPolicy.for_project(root)
    candidates, skipped = _discover_candidates(root, policy)
    selected: list[SourceRecord] = []
    total_bytes = 0

    for path in candidates:
        relative = path.relative_to(root).as_posix()
        if len(selected) >= active_budget.max_files:
            skipped.append(SkippedPath(relative, "file_budget"))
            continue
        size = path.stat().st_size
        if total_bytes + size > active_budget.max_bytes:
            skipped.append(SkippedPath(relative, "byte_budget"))
            continue
        loaded = _read_source(path)
        if loaded is None:
            skipped.append(SkippedPath(relative, "binary_content"))
            continue
        data, text, warnings = loaded
        rank, _ = candidate_rank(relative)
        selected.append(
            SourceRecord(
                relative_path=relative,
                sha256=hashlib.sha256(data).hexdigest(),
                byte_count=len(data),
                rank=rank,
                excerpt=text,
                warnings=warnings,
            )
        )
        total_bytes += len(data)

    return ScanResult(str(root), tuple(selected), tuple(skipped), total_bytes)
