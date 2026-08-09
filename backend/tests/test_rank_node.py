"""Tests for ranking node and ranking engine."""

import math

import pytest

from backend.enrichment.cache import GeocodingCache
from backend.enrichment.mock_provider import MockGeoEnrichmentProvider
from backend.graph import build_graph
from backend.listing_sources import MockListingSource
from backend.models import Listing, PriceRange, SearchRequest
from backend.ranking import (
    ListingRanker,
    RankingWeights,
    composite_score,
    distance_score,
    price_score,
)


def make_request(**overrides) -> SearchRequest:
    defaults = dict(
        city="Boston",
        price_range=PriceRange(min_price=1500, max_price=2500),
        preferences=["metro_access", "gym_nearby"],
        free_text="",
    )
    defaults.update(overrides)
    return SearchRequest(**defaults)


def make_listing(
    id: str = "test-1",
    address: str = "100 Main St",
    price: int = 2000,
    **overrides,
) -> Listing:
    """Helper to create a test listing."""
    defaults = dict(
        id=id,
        address=address,
        price=price,
        source_url="http://example.com/listing",
        enriched=True,
        enrichment_failed=False,
        geo_lat=42.3601,
        geo_lng=-71.0589,
        transit_distance=500,
        gym_distance=300,
        grocery_distance=200,
        score=None,
        rationale=None,
    )
    defaults.update(overrides)
    return Listing(**defaults)


class TestRankingWeights:
    """Test RankingWeights model and normalization."""

    def test_ranking_weights_has_reasonable_defaults(self):
        weights = RankingWeights()
        assert weights.price_weight == 0.4
        assert weights.transit_weight == 0.2
        assert weights.gym_weight == 0.2
        assert weights.grocery_weight == 0.2

    def test_ranking_weights_normalize_to_sum_one(self):
        weights = RankingWeights(
            price_weight=2.0,
            transit_weight=1.0,
            gym_weight=1.0,
            grocery_weight=1.0,
        ).normalize()
        total = (
            weights.price_weight
            + weights.transit_weight
            + weights.gym_weight
            + weights.grocery_weight
        )
        assert abs(total - 1.0) < 0.001

    def test_ranking_weights_normalize_zero_weights_to_equal(self):
        weights = RankingWeights(
            price_weight=0,
            transit_weight=0,
            gym_weight=0,
            grocery_weight=0,
        ).normalize()
        assert abs(weights.price_weight - 0.25) < 0.001
        assert abs(weights.transit_weight - 0.25) < 0.001
        assert abs(weights.gym_weight - 0.25) < 0.001
        assert abs(weights.grocery_weight - 0.25) < 0.001


class TestPriceScore:
    """Test price scoring function."""

    def test_price_score_perfect_at_range_midpoint(self):
        price_range = PriceRange(min_price=1000, max_price=2000)
        listing = make_listing(price=1500)  # midpoint
        score = price_score(listing, price_range)
        assert score == 1.0

    def test_price_score_within_range_away_from_midpoint(self):
        price_range = PriceRange(min_price=1000, max_price=2000)
        listing = make_listing(price=1000)  # at min
        score = price_score(listing, price_range)
        assert 0.7 < score < 1.0

    def test_price_score_outside_range_penalized(self):
        price_range = PriceRange(min_price=1000, max_price=2000)
        listing = make_listing(price=500)  # below min
        score = price_score(listing, price_range)
        assert score < 0.7

    def test_price_score_far_outside_range_low(self):
        price_range = PriceRange(min_price=1000, max_price=2000)
        listing_low = make_listing(price=100)
        listing_high = make_listing(price=5000)
        assert price_score(listing_low, price_range) < 0.5
        assert price_score(listing_high, price_range) < 0.5

    def test_price_score_handles_zero_range(self):
        price_range = PriceRange(min_price=2000, max_price=2000)
        listing = make_listing(price=2000)
        score = price_score(listing, price_range)
        assert score == 1.0

    def test_price_score_never_negative(self):
        price_range = PriceRange(min_price=1000, max_price=2000)
        listing = make_listing(price=10000)
        score = price_score(listing, price_range)
        assert score >= 0.0


class TestDistanceScore:
    """Test distance scoring function."""

    def test_distance_score_perfect_at_zero(self):
        score = distance_score(0)
        assert score == 1.0

    def test_distance_score_decreases_with_distance(self):
        score_100m = distance_score(100)
        score_1000m = distance_score(1000)
        score_5000m = distance_score(5000)
        assert score_100m > score_1000m > score_5000m

    def test_distance_score_none_returns_neutral(self):
        score = distance_score(None)
        assert score == 0.5

    def test_distance_score_far_distance_approaches_zero(self):
        score = distance_score(100000)
        assert score < 0.1

    def test_distance_score_never_negative(self):
        score = distance_score(1000000)
        assert score >= 0.0


class TestCompositeScore:
    """Test composite scoring function."""

    def test_composite_score_within_range_good_distances(self):
        listing = make_listing(
            price=1500,  # midpoint of 1000-2000 range
            transit_distance=200,  # good
            gym_distance=300,
            grocery_distance=100,
        )
        price_range = PriceRange(min_price=1000, max_price=2000)
        score = composite_score(listing, price_range, RankingWeights())
        assert 0.7 < score < 1.0

    def test_composite_score_outside_range_poor_distances(self):
        listing = make_listing(
            price=500,  # below range
            transit_distance=5000,
            gym_distance=5000,
            grocery_distance=5000,
        )
        price_range = PriceRange(min_price=1000, max_price=2000)
        score = composite_score(listing, price_range, RankingWeights())
        assert score < 0.5

    def test_composite_score_with_enrichment_failure(self):
        listing = make_listing(
            price=1500,
            enrichment_failed=True,
            transit_distance=None,
            gym_distance=None,
            grocery_distance=None,
        )
        price_range = PriceRange(min_price=1000, max_price=2000)
        # Should still score based on price, with neutral (0.5) for distances
        score = composite_score(listing, price_range, RankingWeights())
        assert 0.5 < score < 1.0

    def test_composite_score_respects_weights(self):
        listing = make_listing(
            price=3000,  # Outside range, bad for price
            transit_distance=100,  # Good for transit
            gym_distance=5000,
            grocery_distance=5000,
        )
        price_range = PriceRange(min_price=1000, max_price=2000)

        # Heavy price weight: penalized for outside-range price
        weights_price = RankingWeights(
            price_weight=0.8,
            transit_weight=0.0,
            gym_weight=0.1,
            grocery_weight=0.1,
        )
        score_price_heavy = composite_score(listing, price_range, weights_price)

        # Heavy transit weight: benefits from excellent transit distance
        weights_transit = RankingWeights(
            price_weight=0.1,
            transit_weight=0.7,
            gym_weight=0.1,
            grocery_weight=0.1,
        )
        score_transit_heavy = composite_score(listing, price_range, weights_transit)

        # Transit-heavy should score higher (good transit distance outweighs bad price)
        assert score_transit_heavy > score_price_heavy


class TestListingRanker:
    """Test the ListingRanker class."""

    def test_ranker_produces_best_overall(self):
        listings = [
            make_listing(id="1", price=1500, transit_distance=200),
            make_listing(id="2", price=2000, transit_distance=500),
            make_listing(id="3", price=1200, transit_distance=300),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)
        ranker = ListingRanker()
        result = ranker.rank(listings, price_range)

        assert "best_overall" in result
        assert len(result["best_overall"]) == 3
        # First item should have highest score
        assert result["best_overall"][0].score >= result["best_overall"][1].score

    def test_ranker_produces_best_price(self):
        listings = [
            make_listing(id="1", price=2000),
            make_listing(id="2", price=1200),
            make_listing(id="3", price=1500),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)
        ranker = ListingRanker()
        result = ranker.rank(listings, price_range)

        assert "best_price" in result
        prices = [l.price for l in result["best_price"]]
        assert prices == sorted(prices)
        assert prices[0] == 1200

    def test_ranker_produces_per_preference_leaderboards(self):
        listings = [
            make_listing(id="1", transit_distance=100, gym_distance=500),
            make_listing(id="2", transit_distance=500, gym_distance=100),
            make_listing(id="3", transit_distance=300, gym_distance=300),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)
        preferences = ["metro_access", "gym_nearby"]

        ranker = ListingRanker()
        result = ranker.rank(listings, price_range, preferences)

        # Should have best_transit and best_gym boards
        assert "best_transit" in result
        assert "best_gym" in result

        # best_transit should be sorted by transit_distance
        transit_distances = [l.transit_distance for l in result["best_transit"]]
        assert transit_distances == sorted([d for d in transit_distances if d is not None])

        # best_gym should be sorted by gym_distance
        gym_distances = [l.gym_distance for l in result["best_gym"]]
        assert gym_distances == sorted([d for d in gym_distances if d is not None])

    def test_ranker_handles_missing_preferences_gracefully(self):
        listings = [
            make_listing(id="1", transit_distance=100),
            make_listing(id="2", transit_distance=500),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)

        ranker = ListingRanker()
        result = ranker.rank(listings, price_range, preferences=[])

        # Only best_overall and best_price, no per-preference
        assert "best_overall" in result
        assert "best_price" in result
        assert "best_transit" not in result

    def test_ranker_handles_none_distances_in_leaderboards(self):
        listings = [
            make_listing(id="1", transit_distance=100),
            make_listing(id="2", transit_distance=None),
            make_listing(id="3", transit_distance=500),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)

        ranker = ListingRanker()
        result = ranker.rank(listings, price_range, preferences=["metro_access"])

        # None values should sort last
        best_transit = result["best_transit"]
        assert best_transit[0].transit_distance == 100
        assert best_transit[1].transit_distance == 500
        assert best_transit[2].transit_distance is None

    def test_ranker_handles_empty_listings(self):
        ranker = ListingRanker()
        price_range = PriceRange(min_price=1000, max_price=2000)
        result = ranker.rank([], price_range, preferences=["metro_access"])

        assert result["best_overall"] == []
        assert result["best_price"] == []
        assert result["best_transit"] == []

    def test_ranker_only_generates_requested_preference_boards(self):
        listings = [
            make_listing(id="1", transit_distance=100, gym_distance=200),
        ]
        price_range = PriceRange(min_price=1000, max_price=2000)

        ranker = ListingRanker()
        # Only ask for gym
        result = ranker.rank(listings, price_range, preferences=["gym_nearby"])

        assert "best_gym" in result
        assert "best_transit" not in result


class TestRankNodeIntegration:
    """Integration tests for rank_node with the full graph."""

    def test_rank_node_produces_ranked_listings(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=MockGeoEnrichmentProvider(),
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        result = app.invoke({"search_id": "rank-test", "request": make_request()})

        assert "ranked_listings" in result
        assert len(result["ranked_listings"]) > 0
        # All ranked listings should have scores
        for listing in result["ranked_listings"]:
            assert listing.score is not None
            assert 0.0 <= listing.score <= 1.0

    def test_rank_node_produces_ranked_lists_dict(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=MockGeoEnrichmentProvider(),
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        result = app.invoke({"search_id": "lists-test", "request": make_request()})

        # Should have ranked_lists dict with multiple leaderboards
        assert "ranked_lists" in result
        assert isinstance(result["ranked_lists"], dict)
        assert "best_overall" in result["ranked_lists"]
        assert "best_price" in result["ranked_lists"]
        # With preferences, should have per-preference boards
        assert "best_transit" in result["ranked_lists"]
        assert "best_gym" in result["ranked_lists"]

    def test_rank_node_best_price_is_sorted_ascending(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=MockGeoEnrichmentProvider(),
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        result = app.invoke({"search_id": "price-test", "request": make_request()})

        best_price = result["ranked_lists"]["best_price"]
        prices = [l.price for l in best_price]
        assert prices == sorted(prices)

    def test_rank_node_respects_request_preferences(self, tmp_path, monkeypatch):
        monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
        app = build_graph(
            source=MockListingSource(),
            geo_provider=MockGeoEnrichmentProvider(),
            geo_cache=GeocodingCache(cache_dir=tmp_path),
        )

        # Request with only metro_access preference
        result = app.invoke(
            {
                "search_id": "pref-test",
                "request": make_request(preferences=["metro_access"]),
            }
        )

        ranked_lists = result["ranked_lists"]
        assert "best_transit" in ranked_lists
        assert "best_gym" not in ranked_lists


class TestRankNodeFreeTextWeightBoost:
    """rank_node should let free-text hints re-weight the composite score
    (PLAN.md Phase 5: parse free text into structured weight hints)."""

    def _make_state(self, free_text: str) -> dict:
        # far_transit: ideal price, bad transit. near_transit: bad (out-of-range)
        # price, great transit. Hand-verified so the default weights favor
        # far_transit, while a metro_access boost flips it to near_transit.
        far_transit = make_listing(id="far-transit", price=2000, transit_distance=1800)
        near_transit = make_listing(id="near-transit", price=2600, transit_distance=50)
        return {
            "request": make_request(preferences=[], free_text=free_text),
            "enriched_listings": [far_transit, near_transit],
        }

    def test_default_weights_favor_price_over_transit(self):
        from backend.graph import rank_node

        result = rank_node(self._make_state(free_text=""))

        assert result["ranked_lists"]["best_overall"][0].id == "far-transit"

    def test_transit_focused_free_text_flips_the_ranking(self):
        from backend.graph import rank_node

        result = rank_node(
            self._make_state(free_text="I take the subway every day, need to be near transit")
        )

        assert result["ranked_lists"]["best_overall"][0].id == "near-transit"
