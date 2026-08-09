"""Parse free-text custom instructions into structured weight/filter hints.

No real LLM is wired up yet (RESEARCH.md Open Questions). A deterministic,
keyword-based parser stands in behind the same adapter pattern used for
ListingSource and GeoEnrichmentProvider, so a real LLM-backed parser is a
one-file swap later (CLAUDE.md Tech Notes: "the LLM only sits inside
rank_node's weight-hinting step and rationale_node").
"""

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from backend.ranking import RankingWeights

_WEIGHT_BOOST_FACTOR = 2.0

# preference key -> keywords that signal the user cares about it, and the
# RankingWeights field to boost. Mirrors the preference keys used by
# backend.ranking (distance leaderboards) and backend.graph (rationale text),
# kept here rather than shared to avoid coupling this module's stand-in
# keyword list to those modules' internals.
_KEYWORD_TO_PREFERENCE: dict[str, str] = {
    "transit": "metro_access",
    "subway": "metro_access",
    "train": "metro_access",
    "metro": "metro_access",
    "commute": "metro_access",
    "gym": "gym_nearby",
    "fitness": "gym_nearby",
    "workout": "gym_nearby",
    "grocery": "grocery_access",
    "groceries": "grocery_access",
    "supermarket": "grocery_access",
}

_PREFERENCE_TO_WEIGHT_FIELD: dict[str, str] = {
    "metro_access": "transit_weight",
    "gym_nearby": "gym_weight",
    "grocery_access": "grocery_weight",
}

_FLAGGED_KEYWORDS: tuple[str, ...] = ("dog", "pet", "cat", "ground floor")


class FreeTextHints(BaseModel):
    """Structured hints extracted from a user's free-text instructions."""

    weight_boosts: dict[str, float] = Field(default_factory=dict)
    flagged_phrases: list[str] = Field(default_factory=list)


class FreeTextParser(ABC):
    @abstractmethod
    def parse(self, free_text: str) -> FreeTextHints:
        """Extract weight hints and flagged phrases from free text."""
        raise NotImplementedError


class RuleBasedFreeTextParser(FreeTextParser):
    """Deterministic keyword matcher. Stand-in until a real LLM parser exists."""

    def parse(self, free_text: str) -> FreeTextHints:
        text = free_text.lower()

        boosts: dict[str, float] = {}
        for keyword, preference in _KEYWORD_TO_PREFERENCE.items():
            if keyword in text:
                boosts[preference] = _WEIGHT_BOOST_FACTOR

        flagged = [phrase for phrase in _FLAGGED_KEYWORDS if phrase in text]

        return FreeTextHints(weight_boosts=boosts, flagged_phrases=flagged)


def apply_weight_boosts(weights: RankingWeights, hints: FreeTextHints) -> RankingWeights:
    """Return new weights with each hinted field multiplied by its boost.

    Normalization happens downstream (RankingWeights.normalize(), called by
    composite_score), so boosted weights don't need to sum to 1.0 here.
    """
    updates = {}
    for preference, boost in hints.weight_boosts.items():
        field = _PREFERENCE_TO_WEIGHT_FIELD.get(preference)
        if field is None:
            continue
        updates[field] = getattr(weights, field) * boost

    if not updates:
        return weights
    return weights.model_copy(update=updates)
