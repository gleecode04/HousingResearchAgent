import re

from backend.graph import build_graph, rationale_node
from backend.listing_sources import MockListingSource
from backend.models import Listing, PriceRange, SearchRequest


def make_request(**overrides) -> SearchRequest:
    defaults = dict(
        city="Boston",
        price_range=PriceRange(min_price=1500, max_price=2500),
        preferences=["metro_access"],
        free_text="",
    )
    defaults.update(overrides)
    return SearchRequest(**defaults)


def make_listing(**overrides) -> Listing:
    defaults = dict(
        id="listing-1",
        address="100 Placeholder St, Boston",
        price=2000,
        source_url="https://example.com/listing-1",
        score=0.87,
    )
    defaults.update(overrides)
    return Listing(**defaults)


def test_rationale_cites_the_listings_actual_price():
    listing = make_listing(price=2137)
    state = {"request": make_request(), "ranked_listings": [listing]}

    result = rationale_node(state)

    assert "2137" in result["ranked_listings"][0].rationale


def test_rationale_cites_requested_preference_distance():
    listing = make_listing(transit_distance=450)
    state = {
        "request": make_request(preferences=["metro_access"]),
        "ranked_listings": [listing],
    }

    result = rationale_node(state)

    assert "450" in result["ranked_listings"][0].rationale


def test_rationale_does_not_fabricate_distance_when_enrichment_failed():
    listing = make_listing(enrichment_failed=True, transit_distance=None)
    state = {
        "request": make_request(preferences=["metro_access"]),
        "ranked_listings": [listing],
    }

    result = rationale_node(state)
    rationale = result["ranked_listings"][0].rationale

    assert "unavailable" in rationale.lower()
    # The only number in the rationale should be the real price; no fabricated distance.
    numbers = re.findall(r"\d+", rationale)
    assert numbers == [str(listing.price)]


def test_rationale_omits_preferences_the_user_did_not_request():
    listing = make_listing(gym_distance=300)
    state = {
        "request": make_request(preferences=["metro_access"]),
        "ranked_listings": [listing],
    }

    result = rationale_node(state)

    assert "300" not in result["ranked_listings"][0].rationale


def test_rationale_node_end_to_end_through_graph():
    app = build_graph(source=MockListingSource())
    request = make_request(preferences=["metro_access", "gym_nearby"])

    result = app.invoke({"search_id": "rationale-run", "request": request})

    for listing in result["ranked_listings"]:
        assert listing.rationale is not None
        assert str(listing.price) in listing.rationale
        if not listing.enrichment_failed and listing.transit_distance is not None:
            assert str(listing.transit_distance) in listing.rationale
