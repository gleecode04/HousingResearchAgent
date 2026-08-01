"""Persist raw/enriched/ranked results per search run as JSON.

Keeps search runs re-rankable without re-searching (CLAUDE.md Tech Notes).
"""

import json
from pathlib import Path

from backend.models import Listing

DATA_DIR = Path(__file__).parent / "data" / "raw"


def persist_raw_listings(search_id: str, listings: list[Listing]) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{search_id}.json"
    path.write_text(json.dumps([listing.model_dump() for listing in listings], indent=2))
    return path


def load_raw_listings(search_id: str) -> list[Listing]:
    path = DATA_DIR / f"{search_id}.json"
    raw = json.loads(path.read_text())
    return [Listing(**item) for item in raw]
