"""Ratings after an order is closed. Each party rates the other side once; ratings are final."""

from datetime import UTC, datetime

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from backend.app.core.errors import AppError
from backend.app.db.client import Doc
from backend.app.modules.ratings.schemas import OrderRatingState, RatingIn, RatingOut, RatingSummary


def _out(doc: Doc) -> RatingOut:
    return RatingOut(
        id=str(doc["_id"]),
        order_id=str(doc["order_id"]),
        rater_side=doc["rater_side"],
        score=doc["score"],
        comment=doc.get("comment"),
        created_at=doc["created_at"],
    )


async def _party_order(db: AsyncDatabase[Doc], user: Doc, order_id: ObjectId) -> tuple[Doc, str]:
    order = await db.orders.find_one({"_id": order_id})
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if order["farmer_id"] == user["_id"]:
        return order, "farmer"
    if order["distributor_id"] == user["_id"]:
        return order, "distributor"
    raise AppError(404, "not_found", "Order not found")


async def rate_order(
    db: AsyncDatabase[Doc], user: Doc, order_id: ObjectId, body: RatingIn
) -> RatingOut:
    order, side = await _party_order(db, user, order_id)
    if order["status"] != "closed":
        raise AppError(409, "order_not_closed", "You can rate an order once it is closed")
    now = datetime.now(UTC)
    doc: Doc = {
        "schema_version": 1,
        "order_id": order_id,
        "rater_side": side,
        "rater_id": user["_id"],
        "ratee_id": order["distributor_id"] if side == "farmer" else order["farmer_id"],
        "score": body.score,
        "comment": (body.comment or "").strip() or None,
        "created_at": now,
    }
    try:
        doc["_id"] = (await db.ratings.insert_one(doc)).inserted_id
    except DuplicateKeyError:
        raise AppError(409, "already_rated", "You have already rated this order") from None
    return _out(doc)


async def order_state(db: AsyncDatabase[Doc], user: Doc, order_id: ObjectId) -> OrderRatingState:
    _, side = await _party_order(db, user, order_id)
    other = "distributor" if side == "farmer" else "farmer"
    rows = await db.ratings.find({"order_id": order_id}).to_list(None)
    mine = next((r for r in rows if r["rater_side"] == side), None)
    return OrderRatingState(
        mine=_out(mine) if mine else None,
        counterparty_rated=any(r["rater_side"] == other for r in rows),
    )


async def summary(db: AsyncDatabase[Doc], user_id: ObjectId) -> RatingSummary:
    """Average and count only. Comments are never shown to other users."""
    rows = await (
        await db.ratings.aggregate(
            [
                {"$match": {"ratee_id": user_id}},
                {"$group": {"_id": None, "average": {"$avg": "$score"}, "count": {"$sum": 1}}},
            ]
        )
    ).to_list(1)
    if not rows:
        return RatingSummary(user_id=str(user_id), average=None, count=0)
    row = rows[0]
    return RatingSummary(user_id=str(user_id), average=round(row["average"], 2), count=row["count"])
