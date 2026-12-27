"""Admin analytics and CSV exports. Exports carry no names, emails, phone numbers or free text."""

import csv
import io
from typing import Any

from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase

from backend.app.db.client import Doc

MAX_EXPORT_ROWS = 10_000
EXPORTS: dict[str, tuple[str, list[str]]] = {
    "orders": (
        "orders",
        [
            "_id",
            "commodity",
            "variety",
            "district",
            "qty_kg",
            "price_paise_per_quintal",
            "total_paise",
            "status",
            "delivery_mode",
            "created_at",
            "updated_at",
        ],
    ),
    "batches": (
        "produce_batches",
        [
            "_id",
            "commodity",
            "variety",
            "district",
            "qty_kg",
            "status",
            "head_seq",
            "created_at",
            "updated_at",
        ],
    ),
    "bookings": (
        "storage_bookings",
        [
            "_id",
            "facility_id",
            "commodity",
            "qty_kg",
            "status",
            "start_date",
            "end_date",
            "created_at",
            "updated_at",
        ],
    ),
    "ratings": ("ratings", ["_id", "order_id", "rater_side", "score", "created_at"]),
}


async def _count_by(coll: AsyncCollection[Doc], field: str) -> dict[str, int]:
    rows = await (
        await coll.aggregate([{"$group": {"_id": f"${field}", "n": {"$sum": 1}}}])
    ).to_list(None)
    return {str(r["_id"]): r["n"] for r in rows}


async def analytics(db: AsyncDatabase[Doc]) -> dict[str, Any]:
    done = await (
        await db.orders.aggregate(
            [
                {"$match": {"status": {"$in": ["delivered", "closed"]}}},
                {"$group": {"_id": None, "paise": {"$sum": "$total_paise"}, "n": {"$sum": 1}}},
            ]
        )
    ).to_list(1)
    by_commodity = await (
        await db.orders.aggregate(
            [
                {
                    "$group": {
                        "_id": "$commodity",
                        "orders": {"$sum": 1},
                        "kg": {"$sum": "$qty_kg"},
                        "paise": {"$sum": "$total_paise"},
                    }
                },
                {"$sort": {"kg": -1}},
            ]
        )
    ).to_list(None)
    ratings = await (
        await db.ratings.aggregate(
            [{"$group": {"_id": None, "avg": {"$avg": "$score"}, "n": {"$sum": 1}}}]
        )
    ).to_list(1)
    return {
        "users_by_status": await _count_by(db.users, "status"),
        "active_users_by_role": await _count_by_match(db, "users", {"status": "active"}, "role"),
        "batches_by_status": await _count_by(db.produce_batches, "status"),
        "listings_by_status": await _count_by(db.produce_listings, "status"),
        "orders_by_status": await _count_by(db.orders, "status"),
        "completed_orders": done[0]["n"] if done else 0,
        "completed_value_paise": done[0]["paise"] if done else 0,
        "orders_by_commodity": [
            {"commodity": r["_id"], "orders": r["orders"], "kg": r["kg"], "paise": r["paise"]}
            for r in by_commodity
        ],
        "bookings_by_status": await _count_by(db.storage_bookings, "status"),
        "ratings": {
            "count": ratings[0]["n"] if ratings else 0,
            "average": round(ratings[0]["avg"], 2) if ratings else None,
        },
    }


async def _count_by_match(
    db: AsyncDatabase[Doc], coll: str, match: Doc, field: str
) -> dict[str, int]:
    rows = await (
        await db[coll].aggregate(
            [{"$match": match}, {"$group": {"_id": f"${field}", "n": {"$sum": 1}}}]
        )
    ).to_list(None)
    return {str(r["_id"]): r["n"] for r in rows}


def _cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    # Stop spreadsheet apps from running a cell as a formula.
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


async def export_csv(db: AsyncDatabase[Doc], kind: str) -> tuple[str, int]:
    coll_name, columns = EXPORTS[kind]
    projection = {c: 1 for c in columns}
    rows = await db[coll_name].find({}, projection).sort("_id", 1).to_list(MAX_EXPORT_ROWS)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_cell(row.get(c)) for c in columns])
    return out.getvalue(), len(rows)
