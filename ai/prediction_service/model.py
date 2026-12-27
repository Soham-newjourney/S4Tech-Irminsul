"""Feature definitions and inference shared by training and the API."""

import json
import math
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

WEATHER_FIELDS = ("temperature_c", "relative_humidity_pct", "precipitation_mm")
WEATHER_HISTORY_DAYS = 7
WEATHER_MAX_HORIZON = 7
FOOD_MAX_HORIZON = 30
PACKAGE_DIR = Path(__file__).resolve().parent
ARTIFACT_PATH = PACKAGE_DIR.parent / "models" / "prediction_models.json"
DEMO_ARTIFACT_PATH = PACKAGE_DIR / "demo" / "prediction_models.json"


def weather_features(history):
    target_start = history[-1]["date"] + timedelta(days=1)
    phase = 2 * math.pi * target_start.toordinal() / 365.2425
    return [math.sin(phase), math.cos(phase)] + [
        row[field] for row in history[-WEATHER_HISTORY_DAYS:] for field in WEATHER_FIELDS
    ]


def food_features(product, age_days, temperature_c, relative_humidity_pct, products):
    return [age_days, temperature_c, relative_humidity_pct] + [
        float(product == category) for category in products[1:]
    ]


def linear_outputs(model, features):
    normalized = [
        (value - center) / scale
        for value, center, scale in zip(features, model["center"], model["scale"], strict=True)
    ]
    return [
        weights[0] + sum(x * weight for x, weight in zip(normalized, weights[1:], strict=True))
        for weights in model["weights"]
    ]


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1 + exp_value)


def load_models(path=None):
    if path is None:
        path = ARTIFACT_PATH if ARTIFACT_PATH.exists() else DEMO_ARTIFACT_PATH
    with Path(path).open(encoding="utf-8") as stream:
        models = json.load(stream)
    if models["schema_version"] != 1:
        raise ValueError("Unsupported model artifact schema")
    weather = models["weather"]
    food = models["food"]
    if len(weather["weights"]) != WEATHER_MAX_HORIZON * len(WEATHER_FIELDS):
        raise ValueError("Invalid weather model output dimensions")
    linear_outputs(weather, [0] * (2 + WEATHER_HISTORY_DAYS * len(WEATHER_FIELDS)))
    linear_outputs(food, food_features(food["products"][0], 0, 0, 0, food["products"]))
    if len(food["weights"]) != 1:
        raise ValueError("Invalid spoilage model output dimensions")
    return models


def forecast_weather(model, history, horizon_days):
    if len(history) < WEATHER_HISTORY_DAYS:
        raise ValueError(f"Provide at least {WEATHER_HISTORY_DAYS} daily observations")
    for previous, current in pairwise(history):
        if current["date"] - previous["date"] != timedelta(days=1):
            raise ValueError("Weather observations must be consecutive and in ascending date order")
    start = history[-1]["date"]
    values = linear_outputs(model, weather_features(history))
    forecast = []
    for step in range(horizon_days):
        temperature, humidity, rain = values[step * 3 : (step + 1) * 3]
        forecast.append(
            {
                "date": date.isoformat(start + timedelta(days=step + 1)),
                "temperature_c": round(min(70, max(-100, temperature)), 2),
                "relative_humidity_pct": round(min(100, max(0, humidity)), 2),
                "precipitation_mm": round(min(3000, max(0, rain)), 2),
            }
        )
    return {"forecast": forecast}


def predict_food(model, product, age_days, temperature_c, relative_humidity_pct, horizon_days):
    products = model["products"]
    if product not in products:
        raise ValueError(f"Unknown product. Supported products: {', '.join(products)}")
    survival = 1.0
    median = None
    daily_risk = []
    for day in range(1, FOOD_MAX_HORIZON + 1):
        features = food_features(
            product, age_days + day - 1, temperature_c, relative_humidity_pct, products
        )
        hazard = sigmoid(linear_outputs(model, features)[0])
        survival *= 1 - hazard
        if median is None and survival <= 0.5:
            median = day
        if day <= horizon_days:
            daily_risk.append(round(1 - survival, 6))
    return {
        "spoilage_probability": daily_risk[-1],
        "daily_cumulative_spoilage_probability": daily_risk,
        "horizon_days": horizon_days,
        "median_remaining_shelf_life_days": median,
        "shelf_life_search_limit_days": FOOD_MAX_HORIZON,
    }
