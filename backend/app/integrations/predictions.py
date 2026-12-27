"""Async backend access to the weather and spoilage model service."""

import os
from asyncio import to_thread
from typing import Any

from ai.prediction_service.prediction_client import PredictionClient


class PredictionService:
    def __init__(self, base_url: str | None = None, timeout: float = 10):
        service_url = base_url or os.getenv("PREDICTION_SERVICE_URL")
        self.client = (
            PredictionClient(base_url=service_url, timeout=timeout)
            if service_url
            else PredictionClient(timeout=timeout)
        )

    async def forecast_weather(
        self, history: list[dict[str, Any]], horizon_days: int = 3
    ) -> dict[str, Any]:
        return await to_thread(self.client.forecast_weather, history, horizon_days)

    async def predict_food(
        self,
        product: str,
        age_days: int,
        storage_temperature_c: float,
        storage_relative_humidity_pct: float,
        horizon_days: int = 3,
    ) -> dict[str, Any]:
        return await to_thread(
            self.client.predict_food,
            product,
            age_days,
            storage_temperature_c,
            storage_relative_humidity_pct,
            horizon_days,
        )
