# Deploying to Render

`render.yaml` describes one free web service that serves the API, the frontend and the WebSocket. Secrets are not in the file; Render asks for them when you create the Blueprint.

## 1. MongoDB Atlas

- **Network Access:** add the service's outbound ranges from the Render dashboard to your Atlas project IP access list.
- **Database user:** give the app its own `readWrite` user for `irminsul_s4tech_prod`. If you enable the optional screening model, grant read access to the model database named in the lock file.

## 2. Optional screening model

The ONNX model is not in git. Upload it once from a machine that has it:

```bash
uv run python -I scripts/model/upload.py
```

This stores the files in GridFS and writes `ai/model_cards/plantvillage-mobilenetv2.lock.json`, which pins every file's SHA-256. Commit the lock file and append `&& uv run --no-sync python -I scripts/model/download.py` to the Render build command to enable screening. The downloader requires all pinned files to pass checksum verification. The default deployment can start without the model.

## 3. Production data

The mandi price snapshot loads during startup. To load fictional demo data, set `SEED_DEMO_PASSWORD`, a separate private `SEED_DEMO_ADMIN_PASSWORD` of at least 16 characters, and the target database explicitly:

```bash
ENVIRONMENT=production MONGODB_DB=irminsul_s4tech_prod uv run python -I scripts/seed.py
```

The passwords are only needed where the seed runs. The seed adds the regional marketplace across eight districts and refreshes up to 24 hours of labelled simulated FreshTrack readings. Re-running the seed refreshes those readings using the existing demo records. Use a disposable database such as `irminsul_test` for the integration suite, which drops its test database after the run.

## 4. Render

1. New → Blueprint → pick the GitHub repository. Render reads `render.yaml`.
2. Set `MONGODB_URI` on Render. `PUBLIC_BASE_URL` is optional. The app uses the request URL for public QR codes when no base URL is configured.
3. Render generates `JWT_SECRET` for you. `ENVIRONMENT=production` turns on Secure cookies and HSTS.

## 5. After the first deploy

- `/api/v1/health` should return HTTP 200 with `{"data": {"status": "ok", "db": "ok"}, "meta": {}}`.
- Free instances sleep when idle and take a little while to wake up, so open the site a few minutes before showing it to anyone.
- Scan a batch QR code with a phone to check that the public verify page opens on the real URL.
