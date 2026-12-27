from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Side = Literal["farmer", "distributor"]


class RatingIn(BaseModel):
    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=300)


class RatingOut(BaseModel):
    id: str
    order_id: str
    rater_side: Side
    score: int
    comment: str | None
    created_at: datetime


class OrderRatingState(BaseModel):
    """What the caller sees for one order: their own rating and whether the other side has rated."""

    mine: RatingOut | None
    counterparty_rated: bool


class RatingSummary(BaseModel):
    user_id: str
    average: float | None
    count: int
