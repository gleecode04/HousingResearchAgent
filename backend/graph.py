"""LangGraph skeleton: search_node -> enrich_node -> rank_node -> rationale_node.

Nodes are stubs; see PLAN.md Phases 2-5 for real implementations.
"""

from typing import TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel


class PriceRange(BaseModel):
    min_price: int
    max_price: int


class Listing(BaseModel):
    id: str
    address: str
    price: int
    source_url: str
    enriched: bool = False
    score: float | None = None
    rationale: str | None = None


class SearchState(TypedDict):
    city: str
    price_range: PriceRange
    preferences: list[str]
    free_text: str
    raw_listings: list[Listing]
    enriched_listings: list[Listing]
    ranked_listings: list[Listing]


def search_node(state: SearchState) -> dict:
    """Query listing sources. Stub: real ListingSource adapter in Phase 2."""
    listing = Listing(
        id="stub-1",
        address=f"123 Placeholder St, {state['city']}",
        price=state["price_range"].min_price,
        source_url="https://example.com/listing/stub-1",
    )
    return {"raw_listings": [listing]}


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
    explained = [
        l.model_copy(update={"rationale": f"Matches {state['city']} search at ${l.price}."})
        for l in state["ranked_listings"]
    ]
    return {"ranked_listings": explained}


def build_graph() -> StateGraph:
    graph = StateGraph(SearchState)
    for name, node in [
        ("search", search_node),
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
            "city": "Boston",
            "price_range": PriceRange(min_price=1500, max_price=2500),
            "preferences": ["metro_access", "gym_nearby"],
            "free_text": "must allow dogs",
        }
    )
    for listing in result["ranked_listings"]:
        print(listing)
