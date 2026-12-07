"""SHA-256 helpers for generated evidence files.

A hash can help detect later changes to a file. It does not prove who created
the file, where the underlying Slack data came from, or that the capture is
complete or legally admissible.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


CHUNK_SIZE = 1024 * 1024


def sha256_file(path: str | Path) -> str:
    """Calculate SHA-256 incrementally without loading the whole file."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_manifest(paths: Iterable[str | Path]) -> dict[str, object]:
    """Build a deterministic file list with hashes and capture timestamp."""
    entries = []
    for value in sorted((Path(item) for item in paths), key=lambda item: str(item)):
        if not value.is_file():
            raise FileNotFoundError(value)
        entries.append(
            {
                "file_name": value.name,
                "relative_path": str(value),
                "size_bytes": value.stat().st_size,
                "sha256": sha256_file(value),
            }
        )

    return {
        "manifest_version": 1,
        "algorithm": "SHA-256",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": entries,
        "notice": (
            "Hashes detect file changes after manifest creation; they do not "
            "establish source authenticity, completeness, or legal admissibility."
        ),
    }


def write_manifest(paths: Iterable[str | Path], destination: str | Path) -> Path:
    """Write a UTF-8 JSON manifest and return its path."""
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = create_manifest(paths)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output
