"""FastAPI entry point for the main application."""

import os
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .model import (
    FOOD_MAX_HORIZON,
    WEATHER_HISTORY_DAYS,
    WEATHER_MAX_HORIZON,
    forecast_weather,
    load_models,
    predict_food,
)

Humidity = Annotated[float, Field(ge=0, le=100)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class WeatherDay(InputModel):
    date: date
    temperature_c: Annotated[float, Field(ge=-100, le=70)]
    relative_humidity_pct: Humidity
    precipitation_mm: Annotated[float, Field(ge=0, le=3000)]


class WeatherRequest(InputModel):
    history: Annotated[list[WeatherDay], Field(min_length=WEATHER_HISTORY_DAYS, max_length=365)]
    horizon_days: Annotated[int, Field(ge=1, le=WEATHER_MAX_HORIZON)] = 3


class FoodRequest(InputModel):
    product: Annotated[str, Field(min_length=1, max_length=100)]
    age_days: Annotated[int, Field(ge=0, le=365)]
    storage_temperature_c: Annotated[float, Field(ge=-80, le=70)]
    storage_relative_humidity_pct: Humidity
    horizon_days: Annotated[int, Field(ge=1, le=FOOD_MAX_HORIZON)] = 3


class WeatherResult(BaseModel):
    forecast: list[WeatherDay]


class FoodResult(BaseModel):
    spoilage_probability: float
    daily_cumulative_spoilage_probability: list[float]
    horizon_days: int
    median_remaining_shelf_life_days: int | None
    shelf_life_search_limit_days: int


class PredictionRecord(BaseModel):
    prediction_id: UUID
    kind: Literal["weather", "food"]
    model_version: str
    training_data: Literal["synthetic", "csv"]
    created_at: datetime


class WeatherRecord(PredictionRecord):
    kind: Literal["weather"]
    input: WeatherRequest
    result: WeatherResult


class FoodRecord(PredictionRecord):
    kind: Literal["food"]
    input: FoodRequest
    result: FoodResult


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.models = load_models(os.getenv("PREDICTION_MODEL_PATH"))
    client = MongoClient(
        os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017"),
        serverSelectionTimeoutMS=2500,
        timeoutMS=5000,
        tz_aware=True,
    )
    try:
        database_name = os.getenv("MONGODB_DATABASE") or os.getenv("MONGODB_DB", "weather_spoilage")
        database = client[database_name]
        app.state.predictions = database["predictions"]
        yield
    finally:
        client.close()


app = FastAPI(
    title="Weather and Spoilage Prediction",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)


def mongo_unavailable():
    return HTTPException(status_code=503, detail="Prediction storage is unavailable")


def save_prediction(request, kind, payload, result):
    models = request.app.state.models
    prediction_id = str(uuid4())
    created_at = datetime.now(UTC)
    record = {
        "prediction_id": prediction_id,
        "kind": kind,
        "model_version": models["model_version"],
        "training_data": models[kind]["training_data"],
        "created_at": created_at.replace(microsecond=created_at.microsecond // 1000 * 1000),
        "input": payload.model_dump(mode="json"),
        "result": result,
    }
    try:
        request.app.state.predictions.insert_one({"_id": prediction_id, **record})
    except PyMongoError as exc:
        raise mongo_unavailable() from exc
    return record


@app.get("/health")
def health(request: Request, response: Response):
    try:
        request.app.state.predictions.database.command("ping")
    except PyMongoError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if response.status_code != 503 else "unavailable",
        "model_version": request.app.state.models["model_version"],
    }


@app.get("/v1/models")
def model_info(request: Request):
    models = request.app.state.models
    return {
        "model_version": models["model_version"],
        "weather": {
            "training_data": models["weather"]["training_data"],
            "history_days": WEATHER_HISTORY_DAYS,
            "max_horizon_days": WEATHER_MAX_HORIZON,
        },
        "food": {
            "training_data": models["food"]["training_data"],
            "products": models["food"]["products"],
            "max_horizon_days": FOOD_MAX_HORIZON,
        },
    }


@app.post("/v1/predict/weather", response_model=WeatherRecord, status_code=201)
def weather_prediction(payload: WeatherRequest, request: Request):
    try:
        result = forecast_weather(
            request.app.state.models["weather"],
            [row.model_dump() for row in payload.history],
            payload.horizon_days,
        )
    except (ValueError, OverflowError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return save_prediction(request, "weather", payload, result)


@app.post("/v1/predict/food", response_model=FoodRecord, status_code=201)
def food_prediction(payload: FoodRequest, request: Request):
    try:
        result = predict_food(
            request.app.state.models["food"],
            payload.product,
            payload.age_days,
            payload.storage_temperature_c,
            payload.storage_relative_humidity_pct,
            payload.horizon_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return save_prediction(request, "food", payload, result)


@app.get("/v1/predictions/{prediction_id}", response_model=WeatherRecord | FoodRecord)
def get_prediction(prediction_id: UUID, request: Request):
    try:
        record = request.app.state.predictions.find_one({"_id": str(prediction_id)}, {"_id": 0})
    except PyMongoError as exc:
        raise mongo_unavailable() from exc
    if record is None:
        raise HTTPException(status_code=404, detail="Prediction was not found")
    return record
