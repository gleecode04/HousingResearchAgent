"""Tests for deterministic price/distance scoring functions."""

from backend.models import Listing, PriceRange
from backend.ranking.scoring import (
    DISTANCE_DECAY_METERS,
    score_distance,
    score_preference,
    score_price,
)


def make_listing(**overrides) -> Listing:
    defaults = dict(id="1", address="100 Main St", price=2000, source_url="http://x")
    defaults.update(overrides)
    return Listing(**defaults)


class TestScorePrice:
    def test_price_at_or_below_min_scores_one(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        assert score_price(make_listing(price=1500), price_range) == 1.0
        assert score_price(make_listing(price=1000), price_range) == 1.0

    def test_price_at_or_above_max_scores_zero(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        assert score_price(make_listing(price=2500), price_range) == 0.0
        assert score_price(make_listing(price=3000), price_range) == 0.0

    def test_price_midpoint_scores_half(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        assert score_price(make_listing(price=2000), price_range) == 0.5

    def test_degenerate_range_scores_one_at_that_price(self):
        price_range = PriceRange(min_price=2000, max_price=2000)
        assert score_price(make_listing(price=2000), price_range) == 1.0


class TestScoreDistance:
    def test_missing_distance_scores_zero(self):
        assert score_distance(None) == 0.0

    def test_zero_distance_scores_one(self):
        assert score_distance(0) == 1.0

    def test_distance_at_decay_cap_scores_zero(self):
        assert score_distance(DISTANCE_DECAY_METERS) == 0.0

    def test_distance_beyond_decay_cap_scores_zero(self):
        assert score_distance(DISTANCE_DECAY_METERS * 2) == 0.0

    def test_distance_at_half_cap_scores_half(self):
        assert score_distance(DISTANCE_DECAY_METERS // 2) == 0.5


class TestScorePreference:
    def test_known_preference_scores_from_matching_field(self):
        listing = make_listing(transit_distance=0)
        assert score_preference(listing, "metro_access") == 1.0

    def test_known_preference_with_missing_field_scores_zero(self):
        listing = make_listing(gym_distance=None)
        assert score_preference(listing, "gym_nearby") == 0.0

    def test_unrecognized_preference_returns_none(self):
        listing = make_listing()
        assert score_preference(listing, "rooftop_pool") is None
