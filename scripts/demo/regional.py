"""Add a multi-district fictional demo through the standard marketplace services."""

import asyncio
import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from bson import ObjectId
from pymongo import UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from backend.app.core.geo import GeoPoint
from backend.app.core.reference import Commodity
from backend.app.db.client import Doc
from backend.app.modules.batches import service as batches
from backend.app.modules.batches.schemas import BatchIn
from backend.app.modules.farms import service as farms
from backend.app.modules.farms.schemas import FarmIn
from backend.app.modules.freshtrack import service as freshtrack
from backend.app.modules.listings import service as listings
from backend.app.modules.listings.schemas import ListingIn
from backend.app.modules.procurement import service as procurement
from backend.app.modules.procurement.schemas import PurchaseRequestIn
from backend.app.modules.storage import service as storage
from backend.app.modules.storage.schemas import BookingIn

MARKER = "demo-regional-market-v3"
NOTE = "Regional demo"
PLACES = (
    ("Hooghly", "Pandua", 23.08, 88.28),
    ("Nadia", "Ranaghat", 23.17, 88.56),
    ("Purba Bardhaman", "Memari", 23.17, 88.11),
    ("Murshidabad", "Beldanga", 23.93, 88.25),
    ("Malda", "Manikchak", 25.08, 87.89),
    ("Bankura", "Bishnupur", 23.07, 87.32),
    ("Birbhum", "Bolpur", 23.66, 87.69),
    ("Paschim Medinipur", "Ghatal", 22.66, 87.72),
)
CROPS: tuple[tuple[Commodity, str, int], ...] = (
    ("potato", "Jyoti", 1230),
    ("tomato", "Hybrid", 1550),
    ("rice", "Swarna", 2280),
    ("jute", "Tossa", 4960),
)


async def seed_plot(
    db: AsyncDatabase[Doc],
    owners: list[Doc],
    buyers: list[Doc],
    facility: Doc,
    today: date,
    number: int,
) -> None:
    district, village, lat, lng = PLACES[number % len(PLACES)]
    owner = owners[number % len(owners)]
    name = f"{village} field {number + 1} (demo)"
    farm = await db.farms.find_one({"farmer_id": owner["_id"], "name": name})
    if farm is None:
        made = await farms.create(
            db,
            owner,
            FarmIn(
                name=name,
                district=district,
                village=village,
                area_acres=Decimal(2 + number % 8),
                location=GeoPoint(lat=lat + number // 8 * 0.006, lng=lng),
            ),
        )
        farm_id = ObjectId(made.id)
    else:
        farm_id = farm["_id"]
    await db.farms.update_one({"_id": farm_id}, {"$set": {"is_demo": True, "demo_seed": MARKER}})

    selection = (
        CROPS[2 + number % 2],
        CROPS[number % 2],
        CROPS[1 - number % 2],
    )
    for slot, (crop, variety, price) in enumerate(selection):
        qty = Decimal(12 + number % 16 + slot * 3)
        harvest = today - timedelta(days=2 + (number + slot) % 12)
        batch = await db.produce_batches.find_one({"farm_id": farm_id, "commodity": crop})
        if batch is None:
            made_batch = await batches.create(
                db,
                owner,
                BatchIn(
                    farm_id=str(farm_id),
                    commodity=crop,
                    variety=variety,
                    harvest_date=harvest,
                    qty=qty,
                    unit="quintal",
                ),
            )
            batch_id = ObjectId(made_batch.id)
        else:
            batch_id = batch["_id"]
            harvest = date.fromisoformat(batch["harvest_date"])
        await db.produce_batches.update_one(
            {"_id": batch_id}, {"$set": {"is_demo": True, "demo_seed": MARKER}}
        )

        if slot == 2:
            if number % 2 == 0:
                booking = await db.storage_bookings.find_one({"batch_id": batch_id, "note": NOTE})
                if booking is None:
                    made_booking = await storage.create_booking(
                        db,
                        owner,
                        BookingIn(
                            facility_id=str(facility["_id"]),
                            batch_id=str(batch_id),
                            commodity=crop,
                            qty=qty,
                            unit="quintal",
                            start_date=today + timedelta(days=number % 5),
                            end_date=today + timedelta(days=9 + number % 5),
                            note=NOTE,
                        ),
                    )
                    booking_id = ObjectId(made_booking.id)
                else:
                    booking_id = booking["_id"]
                await db.storage_bookings.update_one(
                    {"_id": booking_id}, {"$set": {"is_demo": True, "demo_seed": MARKER}}
                )
            continue

        listing = await db.produce_listings.find_one({"batch_id": batch_id, "note": NOTE})
        if listing is None:
            made_listing = await listings.create(
                db,
                owner,
                ListingIn(
                    farm_id=str(farm_id),
                    batch_id=str(batch_id),
                    commodity=crop,
                    variety=variety,
                    harvest_date=harvest,
                    available_from=today,
                    qty=qty,
                    unit="quintal",
                    asking_price_per_quintal=Decimal(price + number * 9),
                    note=NOTE,
                ),
            )
            listing_id = ObjectId(made_listing.id)
        else:
            listing_id = listing["_id"]
        await db.produce_listings.update_one(
            {"_id": listing_id}, {"$set": {"is_demo": True, "demo_seed": MARKER}}
        )
        if number % 2 == 0 and slot == 0:
            buyer = buyers[number // 2 % len(buyers)]
            request = await db.purchase_requests.find_one({"listing_id": listing_id, "note": NOTE})
            if request is None:
                offer = await procurement.create_request(
                    db,
                    buyer,
                    PurchaseRequestIn(
                        listing_id=str(listing_id),
                        qty=Decimal(4 + number % 6),
                        unit="quintal",
                        price_per_quintal=Decimal(price),
                        note=NOTE,
                    ),
                    listing_id,
                )
                request_id = ObjectId(offer.id)
            else:
                request_id = request["_id"]
            await db.purchase_requests.update_one(
                {"_id": request_id}, {"$set": {"is_demo": True, "demo_seed": MARKER}}
            )


async def refresh_readings(db: AsyncDatabase[Doc], now: datetime) -> int:
    zones = await db.storage_zones.find({"is_demo": True}).sort("name", 1).to_list()
    aligned = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    written = 0
    for zone in zones:
        ctx = await freshtrack.zone_context(db, zone["_id"])
        profile = ctx["profile"]
        if profile is None:
            continue
        changes = []
        for offset in range(95, -1, -1):
            sample_time = aligned - timedelta(minutes=15 * offset)
            low_temp, high_temp = profile["temp_min_c"], profile["temp_max_c"]
            low_rh, high_rh = profile["rh_min"], profile["rh_max"]
            temp = (
                (low_temp + high_temp) / 2 + math.sin(offset / 7) * 0.22
                if low_temp is not None and high_temp is not None
                else None
            )
            humidity = (
                (low_rh + high_rh) / 2 + math.cos(offset / 5) * 0.65
                if low_rh is not None and high_rh is not None
                else None
            )
            if temp is None and humidity is None:
                continue
            if high_temp is not None and str(zone["name"]).startswith("Chamber 1") and offset < 7:
                temp = high_temp + 1.4
            key = {"zone_id": zone["_id"], "observed_at": sample_time, "demo_seed": MARKER}
            changes.append(
                UpdateOne(
                    key,
                    {
                        "$setOnInsert": {
                            **key,
                            "schema_version": 1,
                            "facility_id": ctx["facility"]["_id"],
                            "org_id": ctx["facility"]["org_id"],
                            "temp_c": round(temp, 2) if temp is not None else None,
                            "rh_pct": round(humidity, 1) if humidity is not None else None,
                            "source": "simulated",
                            "note": NOTE,
                            "is_demo": True,
                            "created_at": now,
                            "created_by": None,
                        }
                    },
                    upsert=True,
                )
            )
        if not changes:
            continue
        result = await db.storage_observations.bulk_write(changes, ordered=False)
        written += result.upserted_count
        await freshtrack.process_zone(db, ctx)
    return written


async def seed(db: AsyncDatabase[Doc]) -> dict[str, int]:
    now = datetime.now(UTC)
    existing = await db.seed_runs.find_one({"name": MARKER})
    result: dict[str, int] = {} if existing is None else existing["counts"]
    if existing is None:
        owners = (
            await db.users.find({"role": "farmer", "status": "active", "is_demo": True})
            .sort("email", 1)
            .to_list()
        )
        buyers = (
            await db.users.find({"role": "distributor", "status": "active", "is_demo": True})
            .sort("email", 1)
            .to_list()
        )
        facility = await db.storage_facilities.find_one(
            {"name": "Chinsurah Cold Store (demo)", "is_demo": True, "status": "active"}
        )
        if not owners or not buyers or facility is None:
            raise RuntimeError("Seed the base demo before adding the regional marketplace.")
        for start in range(0, 32, 8):
            await asyncio.gather(
                *(
                    seed_plot(db, owners, buyers, facility, now.date(), number)
                    for number in range(start, start + 8)
                )
            )
            print(f"Regional demo plots prepared: {start + 8}/32", flush=True)
        collection_names = (
            "farms",
            "produce_batches",
            "produce_listings",
            "storage_bookings",
            "purchase_requests",
        )
        totals = await asyncio.gather(
            *(db[name].count_documents({"demo_seed": MARKER}) for name in collection_names)
        )
        result = dict(zip(collection_names, totals, strict=True))
        await db.seed_runs.update_one(
            {"name": MARKER},
            {"$setOnInsert": {"created_at": now, "counts": result}},
            upsert=True,
        )
    return {**result, "simulated_readings_added": await refresh_readings(db, now)}
