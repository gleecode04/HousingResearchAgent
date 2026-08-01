import json

from backend.graph import build_graph
from backend.listing_sources import MockListingSource
from backend.models import PriceRange, SearchRequest
from backend.storage import load_raw_listings, persist_raw_listings


def make_request(**overrides) -> SearchRequest:
    defaults = dict(
        city="Boston",
        price_range=PriceRange(min_price=1500, max_price=2500),
        preferences=["metro_access"],
        free_text="",
    )
    defaults.update(overrides)
    return SearchRequest(**defaults)


def test_mock_listing_source_returns_listings_within_price_range():
    request = make_request()

    listings = MockListingSource().search(request)

    assert len(listings) > 0
    assert all(request.price_range.min_price <= l.price <= request.price_range.max_price for l in listings)
    assert all(request.city in l.address for l in listings)


def test_persist_and_load_raw_listings_round_trips(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
    listings = MockListingSource().search(make_request())

    path = persist_raw_listings("test-run", listings)

    assert path.exists()
    assert json.loads(path.read_text())[0]["id"] == listings[0].id
    assert load_raw_listings("test-run") == listings


def test_search_node_populates_raw_listings_and_persists(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.storage.DATA_DIR", tmp_path)
    app = build_graph(source=MockListingSource())

    result = app.invoke({"search_id": "graph-run", "request": make_request()})

    assert len(result["raw_listings"]) > 0
    assert (tmp_path / "graph-run.json").exists()
