"""File-based cache for geocoding results.

Indexed by address; stores EnrichmentResult as JSON.
Cache is per-search run, in a simple file-based format.
"""

import json
from pathlib import Path
from typing import Any

from backend.enrichment.base import EnrichmentResult


class GeocodingCache:
    """Simple file-based cache for geocoding results.

    Uses a JSON file per search; keyed by address hash to avoid filesystem issues.
    """

    def __init__(self, cache_dir: Path | None = None):
        self.cache_dir = cache_dir or (Path(__file__).parent.parent / "data" / "geocoding_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "cache.json"
        self._load_cache()

    def _load_cache(self) -> None:
        """Load cache from disk."""
        if self.cache_file.exists():
            try:
                self._cache: dict[str, Any] = json.loads(self.cache_file.read_text())
            except (json.JSONDecodeError, IOError):
                self._cache = {}
        else:
            self._cache = {}

    def _save_cache(self) -> None:
        """Persist cache to disk."""
        self.cache_file.write_text(json.dumps(self._cache, indent=2))

    def get(self, address: str) -> EnrichmentResult | None:
        """Retrieve cached enrichment result for an address, if present."""
        return self._cache.get(address)

    def set(self, address: str, result: EnrichmentResult) -> None:
        """Cache an enrichment result by address."""
        self._cache[address] = result
        self._save_cache()
