"""Tests for the free-text -> structured filter/weight hint parser."""

from backend.rationale.free_text_parser import parse_free_text


class TestParseFreeText:
    def test_empty_text_returns_no_hints(self):
        hints = parse_free_text("")
        assert hints.weights == {}
        assert hints.filters == []

    def test_price_emphasis_keyword_boosts_price_weight(self):
        hints = parse_free_text("looking for something cheap")
        assert hints.weights["price"] == 2.0

    def test_preference_keyword_boosts_matching_weight(self):
        hints = parse_free_text("must be near the subway")
        assert hints.weights["metro_access"] == 2.0

    def test_matching_is_case_insensitive(self):
        hints = parse_free_text("CLOSE TO A GYM please")
        assert hints.weights["gym_nearby"] == 2.0

    def test_multiple_keywords_set_multiple_weights(self):
        hints = parse_free_text("cheap place near transit and a gym")
        assert hints.weights == {
            "price": 2.0,
            "metro_access": 2.0,
            "gym_nearby": 2.0,
        }

    def test_pet_keyword_adds_filter(self):
        hints = parse_free_text("must allow dogs")
        assert hints.filters == ["pets_allowed"]

    def test_no_ground_floor_phrase_adds_filter(self):
        hints = parse_free_text("please avoid ground floor units")
        assert hints.filters == ["no_ground_floor"]

    def test_unmatched_text_yields_no_hints(self):
        hints = parse_free_text("would like a nice view")
        assert hints.weights == {}
        assert hints.filters == []

    def test_duplicate_filter_keywords_do_not_duplicate_filter_entry(self):
        hints = parse_free_text("dog friendly, cats and dogs welcome")
        assert hints.filters == ["pets_allowed"]
