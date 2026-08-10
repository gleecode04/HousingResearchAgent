"""Deterministic price/distance scoring for listings.

Pure math, no LLM — composite weighting and per-preference leaderboards
build on top of these in later PLAN.md phases.
"""

from backend.models import Listing, PriceRange

# Preference key -> Listing field holding the relevant distance (meters).
PREFERENCE_DISTANCE_FIELDS: dict[str, str] = {
    "metro_access": "transit_distance",
    "gym_nearby": "gym_distance",
    "grocery_access": "grocery_distance",
}

# Beyond this distance, a listing scores 0 for that preference.
DISTANCE_DECAY_METERS = 2000


def score_price(listing: Listing, price_range: PriceRange) -> float:
    """Score price within [0, 1]; cheaper relative to the range scores higher.

    At or below min_price -> 1.0, at or above max_price -> 0.0, linear between.
    """
    min_price, max_price = price_range.min_price, price_range.max_price
    if listing.price <= min_price:
        return 1.0
    if listing.price >= max_price:
        return 0.0
    return (max_price - listing.price) / (max_price - min_price)


def score_distance(distance_meters: int | None) -> float:
    """Score proximity within [0, 1]; closer scores higher, missing data scores 0.0."""
    if distance_meters is None or distance_meters >= DISTANCE_DECAY_METERS:
        return 0.0
    if distance_meters <= 0:
        return 1.0
    return (DISTANCE_DECAY_METERS - distance_meters) / DISTANCE_DECAY_METERS


def score_preference(listing: Listing, preference: str) -> float | None:
    """Score a listing against one preference key; None if the key is unrecognized."""
    field_name = PREFERENCE_DISTANCE_FIELDS.get(preference)
    if field_name is None:
        return None
    return score_distance(getattr(listing, field_name))


DEFAULT_COMPONENT_WEIGHT = 1.0
PRICE_WEIGHT_KEY = "price"


def score_composite(
    listing: Listing,
    price_range: PriceRange,
    preferences: list[str],
    weights: dict[str, float] | None = None,
) -> float:
    """Weighted composite of price and preference scores, normalized to [0, 1].

    `weights` maps "price" and preference keys to relative weights (default
    1.0 each, so an unweighted call averages every component equally).
    Weights need not sum to 1 - the result is normalized by the total
    weight actually applied. Unrecognized preference keys are skipped
    rather than scored as 0, so they don't drag down the composite.
    """
    weights = weights or {}
    price_weight = weights.get(PRICE_WEIGHT_KEY, DEFAULT_COMPONENT_WEIGHT)
    components = [(score_price(listing, price_range), price_weight)]
    for preference in preferences:
        preference_score = score_preference(listing, preference)
        if preference_score is None:
            continue
        components.append((preference_score, weights.get(preference, DEFAULT_COMPONENT_WEIGHT)))

    total_weight = sum(weight for _, weight in components)
    if total_weight <= 0:
        return 0.0
    return sum(score * weight for score, weight in components) / total_weight
