"""Per-preference leaderboards ("Best for Transit", "Best for Gym", ...)."""

from backend.models import Listing
from backend.ranking.scoring import PREFERENCE_DISTANCE_FIELDS, score_preference

RankedListing = tuple[Listing, float]


def rank_by_preference(listings: list[Listing], preference: str) -> list[RankedListing]:
    """Rank listings by score for one preference key, best (highest score) first.

    Raises ValueError for an unrecognized preference key - a single-preference
    leaderboard for a key that doesn't exist is a caller bug, not a data gap.
    Ties preserve the input order (stable sort).
    """
    if preference not in PREFERENCE_DISTANCE_FIELDS:
        raise ValueError(f"Unrecognized preference: {preference!r}")
    scored = [(listing, score_preference(listing, preference)) for listing in listings]
    return sorted(scored, key=lambda pair: pair[1], reverse=True)


def build_leaderboards(
    listings: list[Listing], preferences: list[str]
) -> dict[str, list[RankedListing]]:
    """Build one leaderboard per preference key, skipping unrecognized keys.

    Unlike `rank_by_preference`, an unrecognized key here is skipped rather
    than raised, mirroring `score_composite`'s policy of not letting one bad
    preference key in a user-supplied list break the whole result.
    """
    return {
        preference: rank_by_preference(listings, preference)
        for preference in preferences
        if preference in PREFERENCE_DISTANCE_FIELDS
    }
