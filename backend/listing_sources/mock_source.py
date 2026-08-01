"""Fixture-backed ListingSource.

Stands in for a real paid aggregator (RentCast/Bridge Interactive/etc. —
see RESEARCH.md "Listing Data Sources") until one is selected for v1.
Behind the same interface, so swapping later is a one-file change.
"""

from backend.listing_sources.base import ListingSource
from backend.models import Listing, SearchRequest


class MockListingSource(ListingSource):
    def search(self, request: SearchRequest) -> list[Listing]:
        prices = [
            request.price_range.min_price,
            (request.price_range.min_price + request.price_range.max_price) // 2,
            request.price_range.max_price,
        ]
        return [
            Listing(
                id=f"mock-{request.city.lower()}-{i}",
                address=f"{100 + i} Placeholder St, {request.city}",
                price=price,
                source_url=f"https://example.com/listing/mock-{request.city.lower()}-{i}",
            )
            for i, price in enumerate(prices)
        ]
