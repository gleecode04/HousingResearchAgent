"""Shared Pydantic models for the search pipeline."""

from pydantic import BaseModel


class PriceRange(BaseModel):
    min_price: int
    max_price: int


class SearchRequest(BaseModel):
    city: str
    price_range: PriceRange
    preferences: list[str] = []
    free_text: str = ""


class Listing(BaseModel):
    id: str
    address: str
    price: int
    source_url: str
    enriched: bool = False
    enrichment_failed: bool = False
    # Geocoding fields
    geo_lat: float | None = None
    geo_lng: float | None = None
    # POI proximity fields (distance in meters)
    transit_distance: int | None = None
    gym_distance: int | None = None
    grocery_distance: int | None = None
    score: float | None = None
    rationale: str | None = None
