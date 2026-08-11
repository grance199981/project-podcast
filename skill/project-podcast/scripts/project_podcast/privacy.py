from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pathspec


DEFAULT_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.pfx",
    "*.p12",
    "secrets/**",
    "**/secrets/**",
    "credentials/**",
    "**/credentials/**",
    "data/**",
    "**/data/**",
    "datasets/**",
    "**/datasets/**",
    "uploads/**",
    "**/uploads/**",
    "node_modules/**",
    "**/node_modules/**",
    ".venv/**",
    "**/.venv/**",
    "venv/**",
    "**/venv/**",
    "__pycache__/**",
    "**/__pycache__/**",
    ".git/**",
    "**/.git/**",
    "dist/**",
    "**/dist/**",
    "build/**",
    "**/build/**",
    ".cache/**",
    "**/.cache/**",
    "project-podcast/**",
    "**/project-podcast/**",
    "*.db",
    "*.sqlite*",
    "*.onnx",
    "*.pt",
    "*.pth",
    "*.safetensors",
    "*.zip",
    "*.7z",
)


@dataclass(frozen=True)
class PrivacyPolicy:
    project_root: Path
    spec: pathspec.PathSpec

    @classmethod
    def for_project(cls, project_root: Path) -> "PrivacyPolicy":
        root = project_root.resolve()
        custom_patterns: list[str] = []
        ignore_file = root / ".podcastignore"
        if ignore_file.is_file():
            custom_patterns = [
                line.lower()
                for line in ignore_file.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            ]
        patterns = [pattern.lower() for pattern in DEFAULT_PATTERNS]
        patterns.extend(custom_patterns)
        return cls(root, pathspec.PathSpec.from_lines("gitwildmatch", patterns))

    def relative_path(self, candidate: Path) -> str | None:
        resolved = candidate.resolve()
        try:
            relative = resolved.relative_to(self.project_root)
        except ValueError:
            return None
        return relative.as_posix()

    def is_excluded(self, candidate: Path) -> bool:
        relative = self.relative_path(candidate)
        if relative is None:
            return True
        return self.spec.match_file(relative.lower())
