"""Fixture-backed GeoEnrichmentProvider for testing.

Stands in for a real API (Google Places, OpenStreetMap, etc.) until
one is selected for v1. Behind the same interface, so swapping is a one-file change.
"""

import hashlib
import random

from backend.enrichment.base import EnrichmentResult, GeoEnrichmentProvider


class MockGeoEnrichmentProvider(GeoEnrichmentProvider):
    """Mock provider returning fixture-based POI/geocoding data.

    Uses address hash as seed for deterministic randomness across calls.
    Supports failure simulation via failure_rate parameter.
    """

    def __init__(self, seed: int | None = None, failure_rate: float = 0.0):
        """Initialize mock provider.

        Args:
            seed: Random seed for deterministic fixtures (default: address-based)
            failure_rate: Probability of simulating enrichment failure (0.0 - 1.0)
        """
        self.seed = seed
        self.failure_rate = failure_rate

    def enrich(self, address: str) -> EnrichmentResult:
        """Return mock enrichment data for an address."""
        # Use address hash or provided seed for deterministic randomness
        if self.seed is not None:
            random.seed(self.seed)
        else:
            addr_hash = hashlib.md5(address.encode()).digest()
            seed_value = int.from_bytes(addr_hash[:4], byteorder="big")
            random.seed(seed_value)

        # Simulate failure
        if random.random() < self.failure_rate:
            return {"failed": True}

        # Return plausible fixture data
        base_lat = 42.3601 + random.uniform(-0.05, 0.05)
        base_lng = -71.0589 + random.uniform(-0.05, 0.05)

        return {
            "geo_lat": round(base_lat, 6),
            "geo_lng": round(base_lng, 6),
            "transit_distance": random.randint(100, 2000),  # meters
            "gym_distance": random.randint(200, 1500),
            "grocery_distance": random.randint(300, 1200),
        }
