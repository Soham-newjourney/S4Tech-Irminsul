"""Standard-library HTTP client for calling the prediction service."""

import json
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


class PredictionClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8001", timeout: float = 10):
        url = urlsplit(base_url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.query or url.fragment:
            raise ValueError("Provide an HTTP or HTTPS service URL without a query or fragment")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, path, payload=None):
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, allow_nan=False).encode("utf-8")
        request = Request(self.base_url + path, data=data, headers=headers)  # noqa: S310
        with urlopen(request, timeout=self.timeout) as response:  # noqa: S310
            return json.load(response)

    def health(self):
        return self._request("/health")

    def models(self):
        return self._request("/v1/models")

    def forecast_weather(self, history, horizon_days=3):
        return self._request(
            "/v1/predict/weather", {"history": history, "horizon_days": horizon_days}
        )

    def predict_food(
        self,
        product,
        age_days,
        storage_temperature_c,
        storage_relative_humidity_pct,
        horizon_days=3,
    ):
        return self._request(
            "/v1/predict/food",
            {
                "product": product,
                "age_days": age_days,
                "storage_temperature_c": storage_temperature_c,
                "storage_relative_humidity_pct": storage_relative_humidity_pct,
                "horizon_days": horizon_days,
            },
        )

    def get_prediction(self, prediction_id):
        return self._request(f"/v1/predictions/{quote(str(prediction_id), safe='')}")
