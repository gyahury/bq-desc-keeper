"""Write descriptions to a file."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULT_DIR = "descriptions"


def default_path(table_id: str) -> Path:
    return Path(DEFAULT_DIR) / f"{table_id}.yaml"


def write_descriptions(data: dict[str, Any], path: Path | None = None) -> Path:
    path = Path(path) if path else default_path(data["table"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=1000)
    return path
