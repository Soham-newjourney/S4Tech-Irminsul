<p align="center">
  <img src="frontend/favicon.svg" width="72" alt="Irminsul logo">
</p>

<h1 align="center">Irminsul</h1>

<p align="center"><em>Every harvest, remembered.</em></p>

<p align="center">
  A farm-to-market platform for West Bengal: farmers sell produce and book cold storage,<br>
  and every batch carries a tamper-evident history that a buyer can check with a QR code.
</p>

![Irminsul landing page](docs/screenshots/landing.jpg)

## Why this exists

A lot goes wrong between a field in Hooghly and a market in Kolkata, and very little of it is written down. Prices come from word of mouth. Cold storage is booked by phone. When a chamber warms up overnight, nobody can say whether a lot of potatoes was affected. And a buyer has no way to check where produce came from or how it was kept.

Irminsul puts that journey into one shared record. A batch is created at harvest, and everything after that adds a line to its history: the listing, the sale, check-in to a cold store, the storage readings, a split, dispatch, delivery. Each line is hashed onto the one before it, so the history can't be quietly edited. A buyer scans the QR code and sees the whole thing.

## What it does

- **Marketplace:** farmers list batches; distributors make offers, counter and accept; orders move from confirmed to dispatched, delivered and closed.
- **Cold storage:** find stores that take your crop and have room, request a booking, check in, release. Capacity can never be overbooked.
- **KrishiChain traceability:** a hash-chained history for every batch, with corrections and splits, plus a public verification page that shows no personal data.
- **FreshTrack:** chamber readings are compared with safe bands cited from National Horticulture Board standards. Alerts explain what was seen, for how long, and what to inspect.
- **Farmer intelligence:**
  - weather forecasts with sourced advisories (Open-Meteo);
  - crop photo screening for potato and tomato (an ONNX MobileNetV2 model, "possible condition", never a diagnosis);
  - dated mandi prices, with the net you'd take home at each market after transport.
- **Emergency coordination:** a flood drill finds the lots at risk, ranks them by how quickly they spoil, and suggests the nearest store outside the area that has space.
- **Three languages:** English, বাংলা and हिन्दी throughout, and every page works at phone width.

## Screenshots

The gallery covers the desktop and mobile landing pages, batch verification, marketplace, FreshTrack and the emergency drill. Follow the walkthrough to reproduce the seeded screens. [Screenshot gallery](docs/screenshots/README.md) · [Walkthrough](docs/walkthrought.md)

## Try it locally

Use Python 3.12 through uv and connect to a MongoDB replica set. The database guide covers a local replica set, and you can also use Atlas. [uv](https://docs.astral.sh/uv/) · [Database setup](docs/db.md)

```bash
git clone https://github.com/Soham-newjourney/S4Tech-Irminsul.git
cd S4Tech-Irminsul
uv sync --locked
cp .env.example .env                      # PowerShell: Copy-Item .env.example .env
# Set MONGODB_URI, JWT_SECRET and SEED_DEMO_PASSWORD in .env.
uv run python -I scripts/seed.py           # demo accounts and data
uv run uvicorn backend.app.main:app --reload
```

Then open <http://127.0.0.1:8000>. The API health check is `/api/v1/health`. Install the optional ONNX model to enable crop screening. [AI setup](docs/ai.md)

## Sample credentials

`scripts/seed.py` creates these accounts. Use `pass@123` for the farmer, distributor and storage-operator accounts on the [hosted practice site](https://irminsul-s4tech.onrender.com/). For a local demo, set `SEED_DEMO_PASSWORD=pass@123` before seeding. Hosted admins require a separate private `SEED_DEMO_ADMIN_PASSWORD`.

| Email | Role | Worth a look |
|---|---|---|
| `farmer@demo.irminsul.test` | Farmer (Gopal, Hooghly) | potato in cold storage; a listing with a countered offer |
| `farmer2@demo.irminsul.test` | Farmer (Rina, Nadia) | tomato in Chinsurah Chamber B |
| `farmer3@demo.irminsul.test` | Farmer (Sukumar, Purba Bardhaman) | a delivered rice order; potato in a chamber with a live alert |
| `farmer4@demo.irminsul.test` | Farmer (Anwara, Murshidabad) | jute listing with a pending offer; jute in a warehouse |
| `farmer5@demo.irminsul.test` | Farmer (Biswajit, Hooghly) | a tomato batch split in two; a booking awaiting approval |
| `distributor@demo.irminsul.test` | Distributor (Ria Traders) | delivered and confirmed orders |
| `distributor2@demo.irminsul.test` | Distributor (Bose Agro) | a countered offer and a pending one |
| `operator@demo.irminsul.test` | Cold-store operator (Chinsurah, Bardhaman) | a booking request; a temperature alert to acknowledge |
| `operator2@demo.irminsul.test` | Cold-store operator (Manikchak, Jiaganj) | two stores inside the Ganga flood drill |
| `admin@demo.irminsul.test` | Admin | approvals, demo controls, the running flood drill |

Everything these accounts show is fictional and marked as demo data in the UI.

## How it's built

A FastAPI service serves the JSON API and a plain HTML/CSS/JavaScript frontend backed by MongoDB. Crop screening runs on ONNX Runtime, and maps and charts use Leaflet and Chart.js. The experimental weather and spoilage models run in an optional second service.

| Guide | Contents |
| --- | --- |
| [Architecture](docs/architecture.md) | Services, modules, batch traceability and background jobs |
| [Database](docs/db.md) | Replica set setup, collections, indexes and test isolation |
| [AI and decision support](docs/ai.md) | Crop photo screening, experimental predictions and their setup |
| [Walkthrough](docs/walkthrought.md) | A seeded demo across farmer, buyer, operator and admin roles |
| [Screenshot gallery](docs/screenshots/README.md) | Desktop and mobile pages and seeded workflows |

```
backend/app/     FastAPI app: core/, db/, integrations/, ai/, workers/, modules/<feature>/
backend/tests/   pytest suite
frontend/        HTML pages, css/, js/ (ui/, pages/), locales/ (en, bn, hi)
data/            storage rules, advisory rules, flood scenarios, the dated mandi snapshot
ai/              model card, checksum lock, crop guidance, optional prediction service
scripts/         setup, seed, admin, demo/, data/, model/
docs/            user guide, architecture, development, deployment, data sources, screenshots
```

## Checks

```bash
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run pytest -q
```

Database integration tests use the disposable database named by `MONGODB_TEST_DB`. The real-model smoke test runs when the exported ONNX artifact is present. [Test database setup](docs/db.md#configuration)

## What's real and what isn't

We've tried hard not to dress anything up:

- **Mandi prices** are real AGMARKNET data from a dated snapshot. The newest prices are from 20 April 2026, because the live data.gov.in API was down when this was built. The date appears next to every price.
- **Weather** uses live Open-Meteo forecasts, with MET Norway as a fallback. The forecast shows its source and cache status. Road distances come from OSRM, with a labelled estimate when routing is unavailable.
- **Storage readings** in the demo come from a simulator and are labelled "Simulated". The safe bands are quoted from the NHB standards. The alert timings (30 and 120 minutes) are our own assumptions, and the cards say so.
- **Flood areas** are drawn for demonstration. They are not forecasts or hazard maps.
- **Crop screening** was trained on lab photos and is unreliable on field photos. That's why it says "not sure" so often, and why it never claims to diagnose anything.
- **Translations:** the Bengali and Hindi text still needs review by a native speaker.

## Deploying

[docs/deploy.md](docs/deploy.md) covers deploying to Render's free plan with MongoDB Atlas. `render.yaml` holds the service definition, and no secrets are in the repo.

## Credits

- Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors; geocoding by Nominatim.
- [Leaflet](https://leafletjs.com) and [Chart.js](https://www.chartjs.org).
- Weather data by [Open-Meteo.com](https://open-meteo.com) (CC BY 4.0); routing by [OSRM](https://project-osrm.org).
- Mandi prices: AGMARKNET, Ministry of Agriculture & Farmers Welfare, via data.gov.in (GODL-India). Compiled by Manas Khandelwal (Kaggle) and read from a Hugging Face mirror.
- Crop screening model: [`LourivalGontijo/plantvillage-mobilenetv2`](https://huggingface.co/LourivalGontijo/plantvillage-mobilenetv2) (Apache-2.0), trained on PlantVillage.
- Cold-storage standards: National Horticulture Board. Crop guidance: TNAU Agritech Portal.
- Fonts: Noto Sans (with Bengali and Devanagari) and Cormorant Garamond, under the SIL Open Font License.

Full source notes are in [docs/data-sources.md](docs/data-sources.md).

## Licence

[MIT](LICENSE)
