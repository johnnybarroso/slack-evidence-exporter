"""Write normalized conversation archives as UTF-8 JSON."""

from __future__ import annotations

import json
from pathlib import Path

from slack_evidence_exporter.domain.models import ConversationArchive


def export_json(archive: ConversationArchive, destination: str | Path) -> Path:
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(archive.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output
