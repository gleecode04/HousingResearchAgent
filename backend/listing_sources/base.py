"""Adapter interface for listing providers.

Swapping providers (see RESEARCH.md "Listing Data Sources" open question)
should only require a new class implementing this interface.
"""

from abc import ABC, abstractmethod

from backend.models import Listing, SearchRequest


class ListingSource(ABC):
    @abstractmethod
    def search(self, request: SearchRequest) -> list[Listing]:
        """Return raw listings matching the request's city/price range."""
        raise NotImplementedError
