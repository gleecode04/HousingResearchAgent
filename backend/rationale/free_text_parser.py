"""Parse free-text custom instructions into structured filter/weight hints.

Heuristic keyword matching - deterministic and unit-testable without an
LLM call. Downstream nodes can feed `FreeTextHints.weights` into
`score_composite` and treat `FreeTextHints.filters` as hard filters.
An LLM-backed parser may replace/augment this later (PLAN.md Phase 5).
"""

from pydantic import BaseModel

# preference key -> keywords that signal the user cares about it
PREFERENCE_KEYWORDS: dict[str, list[str]] = {
    "metro_access": ["transit", "metro", "subway", "train", "bus"],
    "gym_nearby": ["gym", "fitness", "workout"],
    "grocery_access": ["grocery", "groceries", "supermarket"],
}

PRICE_EMPHASIS_KEYWORDS = ["cheap", "affordable", "budget", "inexpensive"]

# filter key -> keywords/phrases that signal a hard filter should apply
FILTER_KEYWORDS: dict[str, list[str]] = {
    "pets_allowed": ["dog", "dogs", "pet", "pets", "cat", "cats"],
    "no_ground_floor": ["no ground floor", "not ground floor", "avoid ground floor"],
}

PRICE_WEIGHT_KEY = "price"
EMPHASIS_WEIGHT_BOOST = 2.0


class FreeTextHints(BaseModel):
    weights: dict[str, float] = {}
    filters: list[str] = []


def parse_free_text(free_text: str) -> FreeTextHints:
    """Extract weight boosts and filter hints from free-text instructions.

    Case-insensitive substring matching. A matched price/preference keyword
    sets that component's weight to EMPHASIS_WEIGHT_BOOST; a matched filter
    keyword adds its filter key (each filter key appears at most once).
    Unmatched text yields empty hints - `score_composite` already defaults
    to equal weights, so "no hints" is a safe, unsurprising result.
    """
    text = free_text.lower()
    weights: dict[str, float] = {}

    if any(keyword in text for keyword in PRICE_EMPHASIS_KEYWORDS):
        weights[PRICE_WEIGHT_KEY] = EMPHASIS_WEIGHT_BOOST

    for preference, keywords in PREFERENCE_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            weights[preference] = EMPHASIS_WEIGHT_BOOST

    filters = [
        filter_key
        for filter_key, keywords in FILTER_KEYWORDS.items()
        if any(keyword in text for keyword in keywords)
    ]

    return FreeTextHints(weights=weights, filters=filters)
