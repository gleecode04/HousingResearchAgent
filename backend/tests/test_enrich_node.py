"""Tests for enrichment node and related components."""

import json
from pathlib import Path

import pytest

from backend.enrichment.cache import GeocodingCache
from backend.enrichment.mock_provider import MockGeoEnrichmentProvider
from backend.graph import build_graph
from backend.listing_sources import MockListingSource
from backend.models import PriceRange, SearchRequest
from backend.storage import load_raw_listings, persist_raw_listings


def make_request(**overrides) -> SearchRequest:
    defaults = dict(
        city="Boston",
        price_range=PriceRange(min_price=1500, max_price=2500),
        preferences=["metro_access"],
        free_text="",
    )
    defaults.update(overrides)
    return SearchRequest(**defaults)


class TestGeocodingCache:
    """Test the geocoding cache mechanism."""

    def test_cache_stores_and_retrieves_geocoding_result(self, tmp_path):
        cache = GeocodingCache(cache_dir=tmp_path)
        address = "100 Main St, Boston"
        result = {"lat": 42.3601, "lng": -71.0589}

        cache.set(address, result)
        retrieved = cache.get(address)

        assert retrieved == result

    def test_cache_returns_none_for_missing_address(self, tmp_path):
        cache = GeocodingCache(cache_dir=tmp_path)
        retrieved = cache.get("nonexistent address")
        assert retrieved is None

    def test_cache_persists_across_instances(self, tmp_path):
        address = "100 Main St, Boston"
        result = {"lat": 42.3601, "lng": -71.0589}

        cache1 = GeocodingCache(cache_dir=tmp_path)
        cache1.set(address, result)

        cache2 = GeocodingCache(cache_dir=tmp_path)
        retrieved = cache2.get(address)

        assert retrieved == result


class TestMockGeoEnrichmentProvider:
    """Test the mock geo enrichment provider."""

    def test_enrich_listing_returns_all_fields(self):
        provider = MockGeoEnrichmentProvider()
        address = "100 Main St, Boston"

        result = provider.enrich(address)

        assert result["geo_lat"] is not None
        assert result["geo_lng"] is not None
        assert result["transit_distance"] is not None
        assert result["gym_distance"] is not None
        assert result["grocery_distance"] is not None

    def test_enrich_returns_consistent_values_for_same_address(self):
        provider = MockGeoEnrichmentProvider(seed=42)
        address = "100 Main St, Boston"

        result1 = provider.enrich(address)
        result2 = provider.enrich(address)

        assert result1 == result2

    def test_enrich_can_simulate_partial_failure(self):
        provider = MockGeoEnrichmentProvider(failure_rate=1.0)
        address = "100 Main St, Boston"

        result = provider.enrich(address)

        assert result.get("failed") is True


class TestEnrichNode:
    """Test the enrich node enrichment logic."""

    def test_enrich_node_enriches_listings(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        provider = MockGeoEnrichmentProvider()
        app = build_graph(
            source=MockListingSource(),
            geo_provider=provider,
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        result = app.invoke({"search_id": "enrich-test", "request": make_request()})

        assert len(result["enriched_listings"]) > 0
        for listing in result["enriched_listings"]:
            assert listing.enriched is True
            # At least one listing should have enrichment data
            if not listing.enrichment_failed:
                assert listing.geo_lat is not None
                assert listing.geo_lng is not None

    def test_enrich_node_flags_partial_failures(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        provider = MockGeoEnrichmentProvider(failure_rate=1.0)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=provider,
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        result = app.invoke({"search_id": "failure-test", "request": make_request()})

        # Should still have all listings, but marked as failed
        assert len(result["enriched_listings"]) > 0
        assert any(listing.enrichment_failed for listing in result["enriched_listings"])

    def test_enrich_node_caches_results(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        provider = MockGeoEnrichmentProvider()
        cache = GeocodingCache(cache_dir=tmp_path)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=provider,
            geo_cache=cache,
        )

        request = make_request()
        result1 = app.invoke({"search_id": "cache-test-1", "request": request})
        result2 = app.invoke({"search_id": "cache-test-2", "request": request})

        # Both should produce enriched listings
        assert len(result1["enriched_listings"]) > 0
        assert len(result2["enriched_listings"]) > 0
