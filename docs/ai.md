# AI and decision support

Irminsul includes an optional crop photo classifier and a separate experimental prediction service. The main app gets its live weather forecast from Open-Meteo. Weather advisories and FreshTrack alerts evaluate versioned rules. [Data sources](data-sources.md)

## Crop photo screening

Farmers can upload a single potato or tomato leaf photo as a JPEG, PNG or WebP of up to 2 MB. The service checks the file and image dimensions, strips metadata by re-encoding it, and stores the cleaned JPEG in GridFS. ONNX Runtime runs the MobileNetV2 model on CPU. Each result records the model version and can be linked to a batch.

The classifier returns a possible condition or asks the farmer to retake the photo. Its provisional confidence threshold is 0.60, and it also requires at least half of the probability mass to fall in the selected crop's classes. Field photos often fall outside the model's training conditions. The model card records its small field check and links to the original evaluation. [Model card](../ai/model_cards/plantvillage-mobilenetv2.md)

The model is loaded lazily from `ai/models/` and its checksum is verified. The artifact is optional for local setup. The screening page shows an unavailable state until the artifact is installed.

```bash
uv run --group export python -I scripts/model/export.py
```

If your MongoDB instance already holds the matching model, use `uv run python -I scripts/model/download.py`. The downloader verifies the files against the committed lock. [Model setup](development.md#the-screening-model)

## Experimental weather and spoilage

Run the prediction API from the repo root in a separate terminal. This example loads database connection settings from the same `.env` as the main app. In that file, set `MONGODB_DATABASE=irminsul_predictions` to keep prediction requests and results in a separate database. The service uses `MONGODB_DB` when the override is absent.

```bash
uv run uvicorn ai.prediction_service.api:app --host 127.0.0.1 --port 8001 --env-file .env
```

| Endpoint | What it returns |
| --- | --- |
| `GET /health` | Model version and MongoDB availability |
| `GET /v1/models` | Training sources, supported products and forecast horizons |
| `POST /v1/predict/weather` | A 1–7 day forecast based on consecutive daily observations |
| `POST /v1/predict/food` | Cumulative spoilage risk over 1–30 days, with a modeled median remaining shelf life when the risk reaches 50% |
| `GET /v1/predictions/{prediction_id}` | The inputs and results of a saved prediction |

The API loads a locally trained export from `ai/models/prediction_models.json` when available and otherwise uses its bundled synthetic artifact. Set `PREDICTION_MODEL_PATH` to select a specific export. The bundled model is suitable for integration demos. Field forecasts and food-safety decisions require independently validated data and models. The main app's pages continue to use their existing weather and storage inputs. [Prediction API and training guide](../ai/prediction_service/README.md)
