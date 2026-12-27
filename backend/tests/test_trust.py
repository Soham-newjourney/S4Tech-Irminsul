"""Ratings, invoices, reports and chain anchors. Pure checks run without a database."""

from datetime import UTC, datetime

import pytest
from bson import ObjectId
from pydantic import ValidationError

from backend.app.db.client import mongo
from backend.app.modules.admin.reports import EXPORTS, _cell
from backend.app.modules.batches.anchor import digest_for
from backend.app.modules.procurement.service import invoice_number
from backend.app.modules.ratings.schemas import RatingIn

# --- pure checks -----------------------------------------------------------


def test_rating_score_bounds() -> None:
    assert RatingIn(score=1).score == 1
    assert RatingIn(score=5).score == 5
    for bad in (0, 6):
        with pytest.raises(ValidationError):
            RatingIn(score=bad)
    with pytest.raises(ValidationError):
        RatingIn(score=3, comment="x" * 301)


def test_invoice_number_is_stable_and_from_order_id() -> None:
    oid = ObjectId("65a1b2c3d4e5f60718293a4b")
    assert invoice_number(oid) == "INV-" + str(oid)[-8:].upper()
    assert invoice_number(oid) == invoice_number(oid)


def test_csv_cells_cannot_start_a_formula() -> None:
    assert _cell('=HYPERLINK("x")') == '\'=HYPERLINK("x")'
    assert _cell("+1") == "'+1"
    assert _cell("@sum") == "'@sum"
    assert _cell(42) == "42"
    assert _cell(None) == ""


def test_exports_exclude_personal_data() -> None:
    forbidden = {
        "name",
        "email",
        "phone",
        "password_hash",
        "comment",
        "note",
        "farmer_id",
        "distributor_id",
        "custodian",
        "address",
    }
    for kind, (_, columns) in EXPORTS.items():
        assert not forbidden & set(columns), kind


def _batch(seq: int, head: str) -> dict:
    return {"batch_id": str(ObjectId()), "head_seq": seq, "head_hash": head}


def test_anchor_digest_detects_any_change() -> None:
    batches = [_batch(2, "a" * 64), _batch(0, "b" * 64)]
    base = digest_for(batches)
    assert digest_for(batches) == base
    changed = [dict(batches[0], head_hash="c" * 64), batches[1]]
    assert digest_for(changed) != base
    assert digest_for(batches[:1]) != base


def test_anchor_digest_of_nothing_is_defined() -> None:
    assert len(digest_for([])) == 64


# --- database checks (need MONGODB_URI; skipped otherwise) ------------------


async def _order(farmer_id: ObjectId, distributor_id: ObjectId, status: str) -> ObjectId:
    assert mongo.db is not None
    now = datetime.now(UTC)
    doc = {
        "schema_version": 1,
        "listing_id": ObjectId(),
        "request_id": ObjectId(),
        "batch_id": None,
        "farmer_id": farmer_id,
        "distributor_id": distributor_id,
        "commodity": "potato",
        "variety": None,
        "district": "Hooghly",
        "qty_kg": 1000,
        "display_unit": "quintal",
        "price_paise_per_quintal": 150000,
        "total_paise": 1500000,
        "delivery_mode": "pickup",
        "status": status,
        "history": [],
        "created_at": now,
        "updated_at": now,
    }
    return (await mongo.db.orders.insert_one(doc)).inserted_id


async def test_rating_needs_closed_order(make_user) -> None:
    farmer, f = await make_user("farmer")
    _, d = await make_user("distributor")
    oid = await _order(f["_id"], d["_id"], "delivered")
    res = await farmer.post(f"/api/v1/orders/{oid}/rating", json={"score": 5})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "order_not_closed"


async def test_rating_once_per_side_and_summary(make_user) -> None:
    farmer, f = await make_user("farmer")
    distributor, d = await make_user("distributor")
    oid = await _order(f["_id"], d["_id"], "closed")

    res = await farmer.post(f"/api/v1/orders/{oid}/rating", json={"score": 4, "comment": "on time"})
    assert res.status_code == 201
    again = await farmer.post(f"/api/v1/orders/{oid}/rating", json={"score": 1})
    assert again.status_code == 409

    res = await distributor.post(f"/api/v1/orders/{oid}/rating", json={"score": 5})
    assert res.status_code == 201

    state = (await farmer.get(f"/api/v1/orders/{oid}/rating")).json()["data"]
    assert state["mine"]["score"] == 4
    assert state["counterparty_rated"] is True

    summary = (await farmer.get(f"/api/v1/users/{d['_id']}/rating-summary")).json()["data"]
    assert summary == {"user_id": str(d["_id"]), "average": 4.0, "count": 1}


async def test_outsider_cannot_see_or_rate_order(make_user) -> None:
    _, f = await make_user("farmer")
    _, d = await make_user("distributor")
    other, _ = await make_user("farmer")
    oid = await _order(f["_id"], d["_id"], "closed")
    assert (await other.get(f"/api/v1/orders/{oid}/invoice")).status_code == 404
    assert (await other.post(f"/api/v1/orders/{oid}/rating", json={"score": 3})).status_code == 404


async def test_invoice_for_party(make_user) -> None:
    farmer, f = await make_user("farmer")
    _, d = await make_user("distributor")
    oid = await _order(f["_id"], d["_id"], "confirmed")
    res = await farmer.get(f"/api/v1/orders/{oid}/invoice")
    data = res.json()["data"]
    assert res.status_code == 200
    assert data["number"] == invoice_number(oid)
    assert data["total_paise"] == 1500000
    assert data["seller"]["name"] == f["name"]
    assert "email" not in data["seller"]


async def test_admin_analytics_and_csv(make_user) -> None:
    admin, _ = await make_user("admin")
    res = await admin.get("/api/v1/admin/analytics")
    assert res.status_code == 200
    assert "completed_value_paise" in res.json()["data"]
    csv_res = await admin.get("/api/v1/admin/exports/orders.csv")
    assert csv_res.status_code == 200
    assert csv_res.text.splitlines()[0].startswith("_id,commodity")
    assert (await admin.get("/api/v1/admin/exports/users.csv")).status_code == 422


async def test_farmer_cannot_export(make_user) -> None:
    farmer, _ = await make_user("farmer")
    assert (await farmer.get("/api/v1/admin/exports/orders.csv")).status_code == 403


async def test_anchor_create_and_verify(make_user) -> None:
    admin, _ = await make_user("admin")
    res = await admin.post("/api/v1/admin/chain/anchors")
    assert res.status_code == 201
    assert res.json()["data"]["external_status"] == "local_only"
    listed = (await admin.get("/api/v1/admin/chain/anchors")).json()["data"]
    assert listed and listed[0]["valid"] is True
