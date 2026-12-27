"""Seed the demo data: fictional, clearly labelled records for trying Irminsul end to end.

Usage: uv run python -I scripts/seed.py
- Demo accounts use SEED_DEMO_PASSWORD. Hosted demo admins need a separate private password.
- Story and regional marketplace stages are recorded in `seed_runs`.
- Built through the real services, so hash chains, capacities and bookings are genuine.
  Everything is marked is_demo; mandi prices, weather and routes are never faked.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.config import get_settings
from backend.app.db.client import mongo
from scripts.demo import more, regional, story


async def main() -> int:
    settings = get_settings()
    secret = settings.seed_demo_password
    if secret is None or len(secret.get_secret_value()) < 8:
        print("Set SEED_DEMO_PASSWORD (8+ characters) in .env first.", file=sys.stderr)
        return 1
    password = secret.get_secret_value()
    admin_secret = settings.seed_demo_admin_password
    admin_password = admin_secret.get_secret_value() if admin_secret else None
    if settings.environment == "production" and (
        admin_password is None or len(admin_password) < 16 or admin_password == password
    ):
        print("Set a distinct private SEED_DEMO_ADMIN_PASSWORD (16+ characters).", file=sys.stderr)
        return 1
    await mongo.connect(settings)
    if mongo.db is None:
        print("MONGODB_URI not set", file=sys.stderr)
        return 1
    try:
        if not await mongo.db.seed_runs.find_one({"name": story.MARKER}):
            print(f"{story.MARKER}:", await story.seed(mongo.db, password, admin_password))
        if not await mongo.db.seed_runs.find_one({"name": more.MARKER}):
            print(f"{more.MARKER}:", await more.seed_more(mongo.db, password))
        print(f"{regional.MARKER}:", await regional.seed(mongo.db))
        print("Demo accounts: see the README. Password: SEED_DEMO_PASSWORD from your .env")
    finally:
        await mongo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
