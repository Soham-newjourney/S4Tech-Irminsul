"""Periodic anchors for the batch hash chains.

An anchor records every batch's head (seq + hash) and a digest over them. If the anchor is
published to an external timestamp service (CHAIN_ANCHOR_URL), the operator can no longer
quietly rewrite history: they would have to change a record we already published.
Without an external URL the anchor is only local and is labelled as such.
"""

import hashlib
import logging
from datetime import UTC, datetime
from typing import Any

import httpx
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from backend.app.config import Settings
from backend.app.db.client import Doc
from backend.app.modules.batches.chain import canonical

log = logging.getLogger("irminsul.anchor")
ANCHOR_VERSION = 1


def digest_for(batches: list[dict[str, Any]]) -> str:
    body = {"version": ANCHOR_VERSION, "batches": batches}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


async def _snapshot(db: AsyncDatabase[Doc]) -> list[dict[str, Any]]:
    rows = (
        await db.produce_batches.find({}, {"head_seq": 1, "head_hash": 1})
        .sort("_id", 1)
        .to_list(None)
    )
    return [
        {"batch_id": str(r["_id"]), "head_seq": r["head_seq"], "head_hash": r["head_hash"]}
        for r in rows
    ]


async def _publish(url: str, timeout_s: float, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            res = await client.post(url, json=payload)
    except httpx.HTTPError as err:
        return {"status": "failed", "receipt": None, "error": type(err).__name__}
    if res.status_code >= 300:
        return {"status": "failed", "receipt": None, "error": f"HTTP {res.status_code}"}
    return {"status": "published", "receipt": res.text[:500], "error": None}


async def create_anchor(
    db: AsyncDatabase[Doc], settings: Settings, actor_id: ObjectId | None
) -> Doc:
    batches = await _snapshot(db)
    digest = digest_for(batches)
    now = datetime.now(UTC)
    doc: Doc = {
        "schema_version": 1,
        "version": ANCHOR_VERSION,
        "digest": digest,
        "batch_count": len(batches),
        "batches": batches,
        "created_at": now,
        "created_by": actor_id,
    }
    if settings.chain_anchor_url:
        pub = await _publish(
            settings.chain_anchor_url,
            settings.chain_anchor_timeout_s,
            {"digest": digest, "batch_count": len(batches), "anchored_at": now.isoformat()},
        )
        doc["external"] = {"url": settings.chain_anchor_url, **pub}
    else:
        doc["external"] = {"url": None, "status": "local_only", "receipt": None, "error": None}
    doc["_id"] = (await db.chain_anchors.insert_one(doc)).inserted_id
    return doc


async def verify_anchor(db: AsyncDatabase[Doc], anchor: Doc) -> dict[str, Any]:
    """Check an anchor against the database.

    1. The stored digest must match its stored batch list (the anchor itself was not edited).
    2. For each anchored batch, the event at the anchored seq must still have the anchored hash.
       Hashes chain, so if any earlier event changed, that head hash would change too.
    """
    digest_ok = digest_for(anchor["batches"]) == anchor["digest"]
    changed: list[str] = []
    missing: list[str] = []
    for entry in anchor["batches"]:
        event = await db.batch_events.find_one(
            {"batch_id": ObjectId(entry["batch_id"]), "seq": entry["head_seq"]}, {"hash": 1}
        )
        if event is None:
            missing.append(entry["batch_id"])
        elif event["hash"] != entry["head_hash"]:
            changed.append(entry["batch_id"])
    return {
        "anchor_id": str(anchor["_id"]),
        "created_at": anchor["created_at"],
        "batch_count": anchor["batch_count"],
        "digest_intact": digest_ok,
        "changed_batches": changed,
        "missing_batches": missing,
        "valid": digest_ok and not changed and not missing,
        "external_status": anchor.get("external", {}).get("status", "unknown"),
    }


async def verify_all(db: AsyncDatabase[Doc], limit: int = 20) -> list[dict[str, Any]]:
    anchors = await db.chain_anchors.find().sort("created_at", -1).to_list(limit)
    return [await verify_anchor(db, a) for a in anchors]
