"""Deterministic scoring functions for housing listings.

Scoring philosophy:
- Price score: favor listings within requested range, penalize outside
- Distance scores: favor closer (shorter distance = higher score)
- Missing distance data (None): treat as neutral (0.5 score)
- Enrichment failures: listings with enrichment_failed=True get neutral distance scores
- Composite score: weighted combination of all factors, normalized to 0-1
"""

from backend.models import Listing, PriceRange
from backend.ranking.models import RankingWeights


def price_score(listing: Listing, price_range: PriceRange) -> float:
    """Score a listing based on price within the requested range.

    Returns 1.0 if price is within range and at the midpoint.
    Decreases toward 0.6 at range edges (still favorable).
    Outside range gets penalized further.

    Args:
        listing: Listing to score
        price_range: User's min/max price range

    Returns:
        Score 0-1, where 1.0 is ideal (at range midpoint)
    """
    midpoint = (price_range.min_price + price_range.max_price) / 2
    range_width = price_range.max_price - price_range.min_price

    if range_width == 0:
        # Edge case: min == max
        if listing.price == price_range.min_price:
            return 1.0
        else:
            return max(0.0, 1.0 - abs(listing.price - price_range.min_price) / 1000)

    # Distance from midpoint, as fraction of range width
    distance = abs(listing.price - midpoint)
    normalized_distance = distance / (range_width / 2)

    # Score curve: 1.0 at midpoint, 0.75 at edges, lower outside
    if listing.price < price_range.min_price or listing.price > price_range.max_price:
        # Outside range: penalize significantly
        return max(0.0, 0.6 - normalized_distance * 0.3)
    else:
        # Inside range: score from 0.75 (at edges) to 1.0 (at midpoint)
        # Use quadratic curve for smoother falloff
        return max(0.0, 1.0 - (normalized_distance * normalized_distance * 0.25))


def distance_score(distance_meters: int | None, max_reasonable_distance: int = 2000) -> float:
    """Score a listing based on distance to a POI (transit/gym/grocery).

    Shorter distances score higher.
    None (missing data) treated as neutral 0.5.
    Enrichment failures handled by caller (don't call with None if avoidable).

    Args:
        distance_meters: Distance in meters, or None if unavailable
        max_reasonable_distance: Distance beyond which score is close to 0 (default 2km)

    Returns:
        Score 0-1, where 1.0 is at/near location, 0 is far away
    """
    if distance_meters is None:
        # Missing data: neutral score
        return 0.5

    if distance_meters <= 0:
        return 1.0  # Unlikely but handle it

    # Logarithmic scale: closer distances get bigger score bump
    # 100m => ~0.9, 500m => ~0.8, 2km => ~0.3, 10km => ~0.0
    import math

    log_distance = math.log1p(distance_meters / 100)  # Smooth log scale
    log_max = math.log1p(max_reasonable_distance / 100)

    score = max(0.0, 1.0 - log_distance / log_max)
    return score


def composite_score(
    listing: Listing,
    price_range: PriceRange,
    weights: RankingWeights,
) -> float:
    """Compute composite score as weighted combination of price + distances.

    Handles missing enrichment gracefully: if enrichment_failed is True,
    distance components get their neutral score (0.5 each).

    Args:
        listing: Listing to score
        price_range: User's min/max price range
        weights: User weights (will be normalized internally)

    Returns:
        Score 0-1, where 1.0 is ideal match
    """
    weights = weights.normalize()

    # Price component
    p_score = price_score(listing, price_range)

    # Distance components: use neutral score if enrichment failed
    if listing.enrichment_failed:
        t_score = 0.5
        g_score = 0.5
        gy_score = 0.5
    else:
        t_score = distance_score(listing.transit_distance)
        g_score = distance_score(listing.grocery_distance)
        gy_score = distance_score(listing.gym_distance)

    # Weighted combination
    composite = (
        weights.price_weight * p_score
        + weights.transit_weight * t_score
        + weights.gym_weight * gy_score
        + weights.grocery_weight * g_score
    )

    return composite


class ListingRanker:
    """Rank listings into multiple leaderboards.

    Produces:
    - "best_overall": composite score (weighted)
    - "best_price": purely by price (cheapest first)
    - "best_transit": purely by transit distance
    - "best_gym": purely by gym distance
    - "best_grocery": purely by grocery distance
    """

    def __init__(self, weights: RankingWeights | None = None):
        """Initialize with optional custom weights.

        Args:
            weights: User-adjustable RankingWeights. If None, defaults used.
        """
        self.weights = weights or RankingWeights()

    def rank(
        self,
        listings: list[Listing],
        price_range: PriceRange,
        preferences: list[str] | None = None,
    ) -> dict[str, list[Listing]]:
        """Rank listings into multiple leaderboards.

        Args:
            listings: Raw listings to rank
            price_range: User's min/max price constraint
            preferences: List of preference keys (e.g. ["metro_access", "gym_nearby"])
                        Leaderboards only generated for requested preferences.
                        If None or empty, only "best_overall" and "best_price" generated.

        Returns:
            Dict mapping leaderboard name to ranked list:
            - "best_overall": composite score
            - "best_price": price ascending
            - "best_transit": transit_distance ascending (if "metro_access" in preferences)
            - "best_gym": gym_distance ascending (if "gym_nearby" in preferences)
            - "best_grocery": grocery_distance ascending (if "grocery_access" in preferences)
        """
        # Always compute composite scores
        scored = []
        for listing in listings:
            score = composite_score(listing, price_range, self.weights)
            scored.append(listing.model_copy(update={"score": score}))

        # Build result dict
        ranked_lists: dict[str, list[Listing]] = {}

        # Best Overall: sort by composite score descending
        ranked_lists["best_overall"] = sorted(
            scored, key=lambda l: l.score or 0.0, reverse=True
        )

        # Best Price: sort by price ascending
        ranked_lists["best_price"] = sorted(scored, key=lambda l: l.price)

        # Per-preference leaderboards: only if preferences provided
        if preferences:
            # Map preference keys to distance fields
            pref_to_field = {
                "metro_access": ("best_transit", "transit_distance"),
                "gym_nearby": ("best_gym", "gym_distance"),
                "grocery_access": ("best_grocery", "grocery_distance"),
            }

            for pref, (board_name, field_name) in pref_to_field.items():
                if pref in preferences:
                    # Sort by distance ascending (None values go last)
                    ranked_lists[board_name] = sorted(
                        scored,
                        key=lambda l: (
                            getattr(l, field_name) is None,
                            getattr(l, field_name),
                        ),
                    )

        return ranked_lists
