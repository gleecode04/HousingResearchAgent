"""Tests for free-text -> structured weight/filter hint parsing (PLAN.md Phase 5)."""

from backend.rationale import FreeTextHints, RuleBasedFreeTextParser, apply_weight_boosts
from backend.ranking import RankingWeights


def test_parser_boosts_metro_weight_on_transit_keyword():
    hints = RuleBasedFreeTextParser().parse("I take the subway every day, need to be near transit")

    assert "metro_access" in hints.weight_boosts


def test_parser_boosts_gym_weight_on_fitness_keyword():
    hints = RuleBasedFreeTextParser().parse("must have a good gym nearby")

    assert "gym_nearby" in hints.weight_boosts


def test_parser_boosts_grocery_weight_on_grocery_keyword():
    hints = RuleBasedFreeTextParser().parse("close to a grocery store please")

    assert "grocery_access" in hints.weight_boosts


def test_parser_returns_no_boosts_for_generic_text():
    hints = RuleBasedFreeTextParser().parse("looking for a nice place")

    assert hints.weight_boosts == {}


def test_parser_returns_no_boosts_for_empty_text():
    hints = RuleBasedFreeTextParser().parse("")

    assert hints == FreeTextHints()


def test_parser_flags_pet_related_phrase():
    hints = RuleBasedFreeTextParser().parse("must allow dogs")

    assert any("dog" in phrase for phrase in hints.flagged_phrases)


def test_apply_weight_boosts_multiplies_the_matching_field():
    weights = RankingWeights(price_weight=0.4, transit_weight=0.2, gym_weight=0.2, grocery_weight=0.2)
    hints = FreeTextHints(weight_boosts={"metro_access": 2.0})

    boosted = apply_weight_boosts(weights, hints)

    assert boosted.transit_weight == 0.4
    assert boosted.price_weight == 0.4  # unaffected fields untouched


def test_apply_weight_boosts_is_a_noop_with_no_hints():
    weights = RankingWeights()

    boosted = apply_weight_boosts(weights, FreeTextHints())

    assert boosted == weights
