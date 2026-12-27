# Weather, spoilage and shelf-life prediction

This Python 3.12 project trains a seven-day local weather forecaster and a food spoilage model. FastAPI serves the JSON export and saves prediction requests and results to MongoDB. The included model was trained on synthetic data. Its predictions are for development and integration.

## Run locally

From the repository root, use the project's Python 3.12 environment with the dependencies declared in the root pyproject.toml. Start the service while local MongoDB is running.

```powershell
.\.venv\Scripts\python.exe -m uvicorn ai.prediction_service.api:app --host 127.0.0.1 --port 8001
```

MongoDB defaults to `mongodb://127.0.0.1:27017`, database `weather_spoilage`, collection `predictions`. The service accepts Irminsul's `MONGODB_URI` and `MONGODB_DB` settings. Use `MONGODB_DATABASE` to override the database for this service. It uses the generated export at `ai/models/prediction_models.json` when present and falls back to the bundled synthetic export under `demo/`. Set `PREDICTION_MODEL_PATH` to select a different export. Restart the service after replacing the model. The OpenAPI schema is available at `http://127.0.0.1:8001/openapi.json`.

## Connect the main application

Import `PredictionClient` from `ai.prediction_service.prediction_client`. It uses the Python standard library and accepts the service URL and a request timeout. Successful predictions return the model version, training data source, request inputs, results, and a prediction ID.

```python
from ai.prediction_service.prediction_client import PredictionClient

client = PredictionClient("http://127.0.0.1:8001")
food = client.predict_food(
    product="berry",
    age_days=4,
    storage_temperature_c=5,
    storage_relative_humidity_pct=80,
    horizon_days=3,
)
stored = client.get_prediction(food["prediction_id"])
print(stored["result"])
```

For weather, call `client.forecast_weather(history, horizon_days=3)` with daily observations for the location used to train the model. Upload at least seven consecutive days ordered oldest first. Each observation uses an ISO date and the fields shown below. Forecast dates begin the day after the last observation.

```json
{
  "date": "2026-12-27",
  "temperature_c": 23.5,
  "relative_humidity_pct": 74,
  "precipitation_mm": 1.2
}
```

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Model version and MongoDB availability |
| GET | `/v1/models` | Training sources, supported products, and forecast limits |
| POST | `/v1/predict/weather` | Store a forecast for 1–7 days |
| POST | `/v1/predict/food` | Store spoilage risk for 1–30 days and estimated remaining shelf life |
| GET | `/v1/predictions/{prediction_id}` | Retrieve a stored prediction |

Food predictions assume the batch is currently unspoiled and stays at the supplied storage temperature and humidity. The result includes the probability of observed spoilage by each day, plus the earliest day the model reaches 50% cumulative risk. The median is `null` when the curve stays below 50% through day 30. A model estimate does not establish that food is safe to eat.

Invalid inputs return HTTP 422. Missing prediction IDs return 404. MongoDB failures return 503 for reads and writes. The Python client exposes these responses through `urllib.error.HTTPError`.

## Train and export offline

Run all cells in `train_models.ipynb` with a Python 3.12 kernel and NumPy, or execute the notebook through the provided runner. The runner requires no Jupyter installation.

```powershell
.\.venv\Scripts\python.exe -m ai.prediction_service.run_training
```

By default both models train on reproducible synthetic data, and write the export to the Git-ignored `ai/models/prediction_models.json`. Set either CSV variable independently and use a separate output path to preserve the existing export.

```powershell
$env:WEATHER_CSV = 'D:\data\weather.csv'
$env:FOOD_CSV = 'D:\data\spoilage.csv'
$env:PREDICTION_MODEL_PATH = 'ai\models\local_models.json'
.\.venv\Scripts\python.exe -m ai.prediction_service.run_training
```

| CSV | Required columns | Row meaning |
| --- | --- | --- |
| Weather | `date,temperature_c,relative_humidity_pct,precipitation_mm` | One local daily observation. Dates must be unique and consecutive. |
| Food | `batch_id,product,age_days,storage_temperature_c,storage_relative_humidity_pct,spoiled` | One observed day after the batch entered storage. Use `0` for days without spoilage and `1` on the first observed spoilage day. Keep each batch's ages consecutive and stop recording at its first observed event or last observed day. |

Provide enough consecutive weather observations for the chronological split. For food, provide at least five independent batches per product and observed spoilage events for each product in the training split. Keep the same observation definitions between training and inference. Weather CSV observations should all come from the intended forecast location. Product labels must match the model metadata returned by `GET /v1/models`.

The export includes weather mean absolute error and a persistence baseline, along with batch-held-out daily spoilage Brier scores and a constant-rate baseline. These metrics describe the data used in that run. The included export has no real-world validation.
