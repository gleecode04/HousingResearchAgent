"""Tests for deterministic price/distance scoring functions."""

from backend.models import Listing, PriceRange
from backend.ranking.scoring import (
    DISTANCE_DECAY_METERS,
    score_composite,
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


class TestScoreComposite:
    def test_no_preferences_returns_price_score_alone(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2000)
        assert score_composite(listing, price_range, []) == 0.5

    def test_default_weights_average_price_and_preferences_equally(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2000, transit_distance=0)
        # price scores 0.5, metro_access scores 1.0 -> equal-weight average
        assert score_composite(listing, price_range, ["metro_access"]) == 0.75

    def test_unrecognized_preferences_are_skipped_not_zeroed(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=1500, transit_distance=0)
        result = score_composite(
            listing, price_range, ["metro_access", "rooftop_pool"]
        )
        assert result == 1.0

    def test_custom_weights_skew_the_composite(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2500, transit_distance=0)
        # price scores 0.0, metro_access scores 1.0
        result = score_composite(
            listing,
            price_range,
            ["metro_access"],
            weights={"price": 3.0, "metro_access": 1.0},
        )
        assert result == 0.25

    def test_zero_weight_excludes_that_component(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2500, transit_distance=0)
        result = score_composite(
            listing,
            price_range,
            ["metro_access"],
            weights={"price": 0.0, "metro_access": 1.0},
        )
        assert result == 1.0

    def test_all_zero_weights_returns_zero(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2000, transit_distance=0)
        result = score_composite(
            listing,
            price_range,
            ["metro_access"],
            weights={"price": 0.0, "metro_access": 0.0},
        )
        assert result == 0.0

    def test_missing_preference_data_scores_that_component_zero(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=1500, transit_distance=None)
        # price scores 1.0, metro_access missing data scores 0.0 -> average 0.5
        assert score_composite(listing, price_range, ["metro_access"]) == 0.5

    def test_all_requested_preferences_unrecognized_falls_back_to_price_only(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2000)
        result = score_composite(listing, price_range, ["rooftop_pool", "doorman"])
        assert result == 0.5

    def test_weight_for_preference_not_in_list_is_ignored(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=2000)
        # metro_access isn't in the preferences list, so its weight is inert
        result = score_composite(
            listing, price_range, [], weights={"metro_access": 5.0}
        )
        assert result == 0.5

    def test_duplicate_preferences_each_count_toward_the_average(self):
        price_range = PriceRange(min_price=1500, max_price=2500)
        listing = make_listing(price=1500, transit_distance=0)
        # price 1.0, metro_access 1.0 counted twice -> still averages to 1.0
        result = score_composite(
            listing, price_range, ["metro_access", "metro_access"]
        )
        assert result == 1.0
