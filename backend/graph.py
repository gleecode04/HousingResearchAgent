"""LangGraph skeleton: search_node -> enrich_node -> rank_node -> rationale_node.

search_node is now real (Phase 2); enrich_node partially real (Phase 3 with mock provider);
rank_node is real (Phase 4) and applies rule-based free-text weight hints;
rationale_node deterministically cites stored data (Phase 5) but does not
yet call an LLM.
"""

from typing import TypedDict

from langgraph.graph import END, StateGraph

from backend.enrichment import GeocodingCache, GeoEnrichmentProvider, MockGeoEnrichmentProvider
from backend.listing_sources import ListingSource, MockListingSource
from backend.models import Listing, PriceRange, SearchRequest
from backend.ranking import ListingRanker, RankingWeights
from backend.rationale import RuleBasedFreeTextParser, apply_weight_boosts
from backend.storage import persist_raw_listings


class SearchState(TypedDict):
    search_id: str
    request: SearchRequest
    raw_listings: list[Listing]
    enriched_listings: list[Listing]
    ranked_listings: list[Listing]
    ranked_lists: dict[str, list[Listing]]  # Multiple leaderboards (best_overall, best_price, etc.)


def make_search_node(source: ListingSource):
    def search_node(state: SearchState) -> dict:
        listings = source.search(state["request"])
        persist_raw_listings(state["search_id"], listings)
        return {"raw_listings": listings}

    return search_node


def make_enrich_node(provider: GeoEnrichmentProvider, cache: GeocodingCache):
    def enrich_node(state: SearchState) -> dict:
        """Attach POI/geocoding data via provider, with graceful failure handling.

        For each listing:
        1. Check cache for existing enrichment
        2. If not cached, call provider.enrich()
        3. On success: store in cache, update listing with data
        4. On failure: flag listing as enrichment_failed, but keep it in results
        """
        enriched = []
        for listing in state["raw_listings"]:
            # Check cache first
            cached = cache.get(listing.address)
            if cached:
                # Use cached result
                if cached.get("failed"):
                    # Cached failure
                    enriched_listing = listing.model_copy(
                        update={"enriched": True, "enrichment_failed": True}
                    )
                else:
                    # Cached success
                    enriched_listing = listing.model_copy(
                        update={
                            "enriched": True,
                            "geo_lat": cached.get("geo_lat"),
                            "geo_lng": cached.get("geo_lng"),
                            "transit_distance": cached.get("transit_distance"),
                            "gym_distance": cached.get("gym_distance"),
                            "grocery_distance": cached.get("grocery_distance"),
                        }
                    )
            else:
                # Call provider
                try:
                    result = provider.enrich(listing.address)
                    # Cache the result
                    cache.set(listing.address, result)

                    if result.get("failed"):
                        # Provider returned failure signal
                        enriched_listing = listing.model_copy(
                            update={"enriched": True, "enrichment_failed": True}
                        )
                    else:
                        # Provider succeeded
                        enriched_listing = listing.model_copy(
                            update={
                                "enriched": True,
                                "geo_lat": result.get("geo_lat"),
                                "geo_lng": result.get("geo_lng"),
                                "transit_distance": result.get("transit_distance"),
                                "gym_distance": result.get("gym_distance"),
                                "grocery_distance": result.get("grocery_distance"),
                            }
                        )
                except Exception:
                    # Provider raised an exception; gracefully degrade
                    enriched_listing = listing.model_copy(
                        update={"enriched": True, "enrichment_failed": True}
                    )
                    # Also cache this failure to avoid retrying immediately
                    cache.set(listing.address, {"failed": True})

            enriched.append(enriched_listing)

        return {"enriched_listings": enriched}

    return enrich_node


def rank_node(state: SearchState) -> dict:
    """Score listings and produce multiple ranked leaderboards.

    Generates:
    - ranked_lists: dict with "best_overall", "best_price", and per-preference boards
    - ranked_listings: best_overall leaderboard (for backward compatibility with rationale_node)

    Free-text instructions are parsed into weight hints (e.g. "near the
    subway" boosts transit_weight) before scoring, per CLAUDE.md's
    "the LLM only sits inside rank_node's weight-hinting step" note -
    the parser itself is rule-based for now (see backend/rationale).
    """
    hints = RuleBasedFreeTextParser().parse(state["request"].free_text)
    weights = apply_weight_boosts(RankingWeights(), hints)

    ranker = ListingRanker(weights=weights)
    ranked_lists = ranker.rank(
        state["enriched_listings"],
        state["request"].price_range,
        state["request"].preferences,
    )

    # ranked_listings is the best_overall list for rationale_node to consume
    best_overall = ranked_lists["best_overall"]

    return {
        "ranked_lists": ranked_lists,
        "ranked_listings": best_overall,
    }


PREFERENCE_DISTANCE_FIELDS: dict[str, tuple[str, str]] = {
    "metro_access": ("Transit", "transit_distance"),
    "gym_nearby": ("Gym", "gym_distance"),
    "grocery_access": ("Grocery", "grocery_distance"),
}


def _build_rationale(listing: Listing, city: str, preferences: list[str]) -> str:
    """Cite only real, stored numbers (price + requested-preference distances).

    Never fabricates a distance: missing/failed enrichment data is stated as
    unavailable rather than guessed, per CLAUDE.md "cite sources" requirement.
    """
    clauses = [f"Matches {city} search at ${listing.price}."]
    for preference in preferences:
        field = PREFERENCE_DISTANCE_FIELDS.get(preference)
        if field is None:
            continue
        label, attr = field
        distance = getattr(listing, attr)
        if listing.enrichment_failed or distance is None:
            clauses.append(f"{label} distance unavailable.")
        else:
            clauses.append(f"{label} {distance}m away.")
    return " ".join(clauses)


def rationale_node(state: SearchState) -> dict:
    """Explain rankings citing stored data only (PLAN.md Phase 5).

    Deterministic citation of price + requested-preference distances. Parsing
    free-text instructions into weight hints and an LLM-authored rationale
    layer remain open Phase 5 items (see PLAN.md).
    """
    request = state["request"]
    explained = [
        l.model_copy(
            update={"rationale": _build_rationale(l, request.city, request.preferences)}
        )
        for l in state["ranked_listings"]
    ]
    return {"ranked_listings": explained}


def build_graph(
    source: ListingSource | None = None,
    geo_provider: GeoEnrichmentProvider | None = None,
    geo_cache: GeocodingCache | None = None,
) -> StateGraph:
    """Build the search/enrich/rank/rationale pipeline.

    Args:
        source: Listing source provider (default: MockListingSource)
        geo_provider: Geo enrichment provider (default: MockGeoEnrichmentProvider)
        geo_cache: Geocoding cache (default: GeocodingCache with default dir)
    """
    source = source or MockListingSource()
    geo_provider = geo_provider or MockGeoEnrichmentProvider()
    geo_cache = geo_cache or GeocodingCache()

    graph = StateGraph(SearchState)
    for name, node in [
        ("search", make_search_node(source)),
        ("enrich", make_enrich_node(geo_provider, geo_cache)),
        ("rank", rank_node),
        ("rationale", rationale_node),
    ]:
        graph.add_node(name, node)

    graph.set_entry_point("search")
    graph.add_edge("search", "enrich")
    # Conditional edge: if all enrichments failed, could retry or continue
    # For now, always proceed to ranking
    graph.add_edge("enrich", "rank")
    graph.add_edge("rank", "rationale")
    graph.add_edge("rationale", END)
    return graph.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke(
        {
            "search_id": "demo-run",
            "request": SearchRequest(
                city="Boston",
                price_range=PriceRange(min_price=1500, max_price=2500),
                preferences=["metro_access", "gym_nearby"],
                free_text="must allow dogs",
            ),
        }
    )
    for listing in result["ranked_listings"]:
        print(listing)
