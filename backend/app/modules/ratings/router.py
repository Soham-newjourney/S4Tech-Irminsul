from typing import Annotated

from fastapi import APIRouter, Depends

from backend.app.core.deps import ActiveUser, Db, require_role
from backend.app.core.schemas import Envelope, parse_object_id
from backend.app.db.client import Doc
from backend.app.modules.ratings import service
from backend.app.modules.ratings.schemas import OrderRatingState, RatingIn, RatingOut, RatingSummary

router = APIRouter(tags=["ratings"])
Party = Annotated[Doc, Depends(require_role("farmer", "distributor"))]


@router.post("/orders/{order_id}/rating", status_code=201, response_model=Envelope[RatingOut])
async def rate(order_id: str, body: RatingIn, user: Party, db: Db) -> Envelope[RatingOut]:
    oid = parse_object_id(order_id, "order")
    return Envelope(data=await service.rate_order(db, user, oid, body))


@router.get("/orders/{order_id}/rating", response_model=Envelope[OrderRatingState])
async def state(order_id: str, user: Party, db: Db) -> Envelope[OrderRatingState]:
    oid = parse_object_id(order_id, "order")
    return Envelope(data=await service.order_state(db, user, oid))


@router.get("/users/{user_id}/rating-summary", response_model=Envelope[RatingSummary])
async def user_summary(user_id: str, user: ActiveUser, db: Db) -> Envelope[RatingSummary]:
    uid = parse_object_id(user_id, "user")
    return Envelope(data=await service.summary(db, uid))
