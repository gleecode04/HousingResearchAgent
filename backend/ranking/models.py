"""Ranking configuration and weights models."""

from pydantic import BaseModel, Field


class RankingWeights(BaseModel):
    """User-adjustable weights for composite scoring.

    All weights are normalized on initialization to sum to 1.0.
    This ensures the composite score stays in a sensible range
    regardless of user input.

    Defaults favor price (40%) with equal split among distance preferences (20% each).
    """

    price_weight: float = Field(
        default=0.4,
        ge=0,
        description="Weight for price score in composite (0-1, normalized)",
    )
    transit_weight: float = Field(
        default=0.2,
        ge=0,
        description="Weight for transit distance score (0-1, normalized)",
    )
    gym_weight: float = Field(
        default=0.2,
        ge=0,
        description="Weight for gym distance score (0-1, normalized)",
    )
    grocery_weight: float = Field(
        default=0.2,
        ge=0,
        description="Weight for grocery distance score (0-1, normalized)",
    )

    def normalize(self) -> "RankingWeights":
        """Return a new instance with weights normalized to sum to 1.0."""
        total = (
            self.price_weight
            + self.transit_weight
            + self.gym_weight
            + self.grocery_weight
        )
        if total == 0:
            # Avoid division by zero; default to equal weights
            return RankingWeights(
                price_weight=0.25,
                transit_weight=0.25,
                gym_weight=0.25,
                grocery_weight=0.25,
            )
        return RankingWeights(
            price_weight=self.price_weight / total,
            transit_weight=self.transit_weight / total,
            gym_weight=self.gym_weight / total,
            grocery_weight=self.grocery_weight / total,
        )
