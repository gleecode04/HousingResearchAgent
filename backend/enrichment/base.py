"""Abstract interface for geo enrichment providers.

Swapping providers (e.g., Google Places API, OpenStreetMap, etc.)
should only require a new class implementing this interface.
"""

from abc import ABC, abstractmethod
from typing import TypedDict


class EnrichmentResult(TypedDict, total=False):
    """Result of enriching an address with POI data."""

    geo_lat: float
    geo_lng: float
    transit_distance: int  # distance in meters
    gym_distance: int
    grocery_distance: int
    failed: bool  # True if enrichment partially/fully failed


class GeoEnrichmentProvider(ABC):
    """Abstract base for POI and geocoding lookups."""

    @abstractmethod
    def enrich(self, address: str) -> EnrichmentResult:
        """Return geocoding and POI proximity data for an address.

        If enrichment fails (e.g., API error), result may be partial
        or contain failed=True. Caller is responsible for handling
        partial results gracefully (flagging listing, not dropping it).
        """
        raise NotImplementedError
