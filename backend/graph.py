"""LangGraph skeleton: search_node -> enrich_node -> rank_node -> rationale_node.

search_node is now real (Phase 2); enrich/rank/rationale remain stubs for
PLAN.md Phases 3-5.
"""

from typing import TypedDict

from langgraph.graph import END, StateGraph

from backend.listing_sources import ListingSource, MockListingSource
from backend.models import Listing, PriceRange, SearchRequest
from backend.storage import persist_raw_listings


class SearchState(TypedDict):
    search_id: str
    request: SearchRequest
    raw_listings: list[Listing]
    enriched_listings: list[Listing]
    ranked_listings: list[Listing]


def make_search_node(source: ListingSource):
    def search_node(state: SearchState) -> dict:
        listings = source.search(state["request"])
        persist_raw_listings(state["search_id"], listings)
        return {"raw_listings": listings}

    return search_node


def enrich_node(state: SearchState) -> dict:
    """Attach POI/geocoding data. Stub: real maps/places lookups in Phase 3."""
    enriched = [l.model_copy(update={"enriched": True}) for l in state["raw_listings"]]
    return {"enriched_listings": enriched}


def rank_node(state: SearchState) -> dict:
    """Score listings deterministically. Stub: real scoring in Phase 4."""
    ranked = [l.model_copy(update={"score": 1.0}) for l in state["enriched_listings"]]
    ranked.sort(key=lambda l: l.score or 0.0, reverse=True)
    return {"ranked_listings": ranked}


def rationale_node(state: SearchState) -> dict:
    """Explain rankings citing stored data only. Stub: real LLM call in Phase 5."""
    city = state["request"].city
    explained = [
        l.model_copy(update={"rationale": f"Matches {city} search at ${l.price}."})
        for l in state["ranked_listings"]
    ]
    return {"ranked_listings": explained}


def build_graph(source: ListingSource | None = None) -> StateGraph:
    graph = StateGraph(SearchState)
    for name, node in [
        ("search", make_search_node(source or MockListingSource())),
        ("enrich", enrich_node),
        ("rank", rank_node),
        ("rationale", rationale_node),
    ]:
        graph.add_node(name, node)

    graph.set_entry_point("search")
    graph.add_edge("search", "enrich")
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
