# Database

Irminsul uses MongoDB through PyMongo Async. The app creates its indexes at startup and uses transactions for changes such as order acceptance, capacity reservation and batch splits. Run a replica set locally or use MongoDB Atlas. [MongoDB client](../backend/app/db/client.py) · [Index definitions](../backend/app/db/indexes.py)

## Configuration

| Setting | Purpose |
| --- | --- |
| `MONGODB_URI` | Connection string for the replica set |
| `MONGODB_DB` | Main application database. Default `irminsul` |
| `MONGODB_TEST_DB` | Disposable test database. Default `irminsul_test` |
| `MONGODB_TIMEOUT_MS` | Server selection timeout. Default `5000` |
| `MONGODB_DATABASE` | Optional override for the experimental prediction service's database |

Keep credentials in the environment or the ignored `.env` file. Set `MONGODB_TEST_DB` to a disposable database you control. The integration test fixture clears collections during the run and drops that database at the end. With `MONGODB_URI` unset, database-dependent tests are skipped.

### Local replica set

With `mongod` and `mongosh` installed, run the server in its own terminal from the project root. The example uses port 27018 and a data directory inside the ignored `tools/` folder.

```powershell
New-Item -ItemType Directory -Force tools/mongo-data | Out-Null
mongod --bind_ip 127.0.0.1 --port 27018 --replSet irminsulLocal --dbpath tools/mongo-data
```

In a second terminal, initialize the replica set once and check that it has elected a writable primary.

```javascript
// Open this shell with mongosh --host 127.0.0.1 --port 27018.
rs.initiate({ _id: "irminsulLocal", members: [{ _id: 0, host: "127.0.0.1:27018" }] })
db.hello().isWritablePrimary
```

```dotenv
MONGODB_URI=mongodb://127.0.0.1:27018/?replicaSet=irminsulLocal
MONGODB_DB=irminsul
MONGODB_TEST_DB=irminsul_test
```

After adding these values to `.env`, start the app and check `/api/v1/health`. A healthy database returns HTTP 200 with `data.db` set to `ok`.

## Collections and relationships

| Area | Collections and relationships |
| --- | --- |
| Identity | `users`, `organizations`, `memberships`, `farms`. Roles and organization membership control access, and farms reference their owner. |
| Marketplace | `produce_listings`, `purchase_requests`, `orders`, `ratings`. Offers reference listings. Accepted offers create orders, and a closed order can have one rating per side. |
| Cold storage | `storage_facilities`, `storage_zones`, `storage_bookings`, `storage_observations`, `storage_alerts`, `inspection_records`. Facilities belong to operators and contain zones. Bookings connect farmers and batches to storage. |
| Traceability | `produce_batches`, `batch_events`, `batch_lineage`, `batch_qr_tokens`, `chain_anchors`. Events are ordered per batch. Lineage connects split batches and opaque tokens provide public lookup. |
| Farmer tools | `crop_screenings`, `weather_cache`, `price_observations`, `markets`, `route_cache`. Cleaned screening images live in the `screening_images` GridFS bucket. |
| Emergency and operations | `emergency_events`, `relocation_plans`, `weather_alerts`, `notifications`, `audit_logs`, `idempotency_keys`, `seed_runs`. |
| Optional prediction API | `predictions` stores requests, results, timestamps and model metadata, keyed by prediction UUID. |

The unique indexes protect email addresses, batch codes, QR tokens, per-batch event sequences and per-order rating sides. Geospatial indexes support location queries. TTL indexes expire weather cache documents after six hours and idempotency records after 24 hours. Trade amounts use integer paise, quantities use integer kilograms, and GeoJSON coordinates are stored in longitude–latitude order.
