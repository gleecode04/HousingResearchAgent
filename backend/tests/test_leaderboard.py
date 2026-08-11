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
