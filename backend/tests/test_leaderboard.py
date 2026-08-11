"""Tests for per-preference leaderboards."""

import pytest

from backend.models import Listing
from backend.ranking.leaderboard import build_leaderboards, rank_by_preference


def make_listing(**overrides) -> Listing:
    defaults = dict(id="1", address="100 Main St", price=2000, source_url="http://x")
    defaults.update(overrides)
    return Listing(**defaults)


class TestRankByPreference:
    def test_orders_best_score_first(self):
        near = make_listing(id="near", transit_distance=0)
        far = make_listing(id="far", transit_distance=1500)
        result = rank_by_preference([far, near], "metro_access")
        assert [listing.id for listing, _ in result] == ["near", "far"]

    def test_scores_are_returned_alongside_listings(self):
        listing = make_listing(transit_distance=0)
        result = rank_by_preference([listing], "metro_access")
        assert result == [(listing, 1.0)]

    def test_unrecognized_preference_raises(self):
        with pytest.raises(ValueError):
            rank_by_preference([make_listing()], "rooftop_pool")

    def test_empty_listings_returns_empty_leaderboard(self):
        assert rank_by_preference([], "metro_access") == []

    def test_ties_preserve_input_order(self):
        first = make_listing(id="first", transit_distance=500)
        second = make_listing(id="second", transit_distance=500)
        result = rank_by_preference([first, second], "metro_access")
        assert [listing.id for listing, _ in result] == ["first", "second"]

    def test_missing_data_scores_zero_and_sorts_last(self):
        has_data = make_listing(id="has_data", transit_distance=500)
        missing = make_listing(id="missing", transit_distance=None)
        result = rank_by_preference([missing, has_data], "metro_access")
        assert [listing.id for listing, _ in result] == ["has_data", "missing"]

    def test_all_missing_data_ties_and_preserves_order(self):
        first = make_listing(id="first", transit_distance=None)
        second = make_listing(id="second", transit_distance=None)
        result = rank_by_preference([first, second], "metro_access")
        assert [listing.id for listing, _ in result] == ["first", "second"]
        assert [score for _, score in result] == [0.0, 0.0]


class TestBuildLeaderboards:
    def test_builds_one_leaderboard_per_preference(self):
        listing = make_listing(transit_distance=0, gym_distance=1000)
        boards = build_leaderboards([listing], ["metro_access", "gym_nearby"])
        assert set(boards.keys()) == {"metro_access", "gym_nearby"}
        assert boards["metro_access"][0][1] == 1.0

    def test_skips_unrecognized_preferences(self):
        listing = make_listing(transit_distance=0)
        boards = build_leaderboards([listing], ["metro_access", "rooftop_pool"])
        assert set(boards.keys()) == {"metro_access"}

    def test_empty_preferences_returns_empty_dict(self):
        assert build_leaderboards([make_listing()], []) == {}

    def test_empty_listings_returns_boards_with_empty_lists(self):
        boards = build_leaderboards([], ["metro_access", "gym_nearby"])
        assert boards == {"metro_access": [], "gym_nearby": []}
