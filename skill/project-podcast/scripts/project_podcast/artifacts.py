from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any


STAGE_NAME = re.compile(r"^[a-z][a-z0-9-]*$")


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def fingerprint(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug or "project"


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


@dataclass(frozen=True)
class RunArtifacts:
    project_root: Path
    output_root: Path
    root: Path

    @classmethod
    def create(
        cls,
        project_root: Path,
        project_name: str,
        format_name: str,
        date: str,
    ) -> "RunArtifacts":
        resolved_project = project_root.resolve()
        output_root = (resolved_project / "project-podcast").resolve()
        if not output_root.is_relative_to(resolved_project):
            raise ValueError("podcast output must remain inside the project")
        run_name = f"{date}-{_slugify(project_name)}-{_slugify(format_name)}"
        root = (output_root / run_name).resolve()
        if not root.is_relative_to(output_root):
            raise ValueError("episode path must remain inside project-podcast")
        (root / "segments").mkdir(parents=True, exist_ok=True)
        return cls(resolved_project, output_root, root)

    def stage_path(self, stage: str) -> Path:
        if not STAGE_NAME.fullmatch(stage):
            raise ValueError(f"invalid stage name: {stage}")
        return self.root / f"{stage}.json"

    def write_stage(
        self,
        stage: str,
        payload: dict[str, Any],
        *,
        input_fingerprint: str,
    ) -> Path:
        path = self.stage_path(stage)
        envelope = {
            "schema_version": 1,
            "input_fingerprint": input_fingerprint,
            "payload": payload,
        }
        _atomic_write_text(path, json.dumps(envelope, ensure_ascii=False, indent=2) + "\n")
        return path

    def stage_is_valid(self, stage: str, input_fingerprint: str) -> bool:
        path = self.stage_path(stage)
        if not path.is_file():
            return False
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        return (
            envelope.get("schema_version") == 1
            and envelope.get("input_fingerprint") == input_fingerprint
            and isinstance(envelope.get("payload"), dict)
        )

    def mark_latest(self) -> Path:
        latest = self.output_root / "latest.txt"
        _atomic_write_text(latest, f"{self.root}\n")
        return latest
