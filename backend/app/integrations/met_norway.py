"""MET Norway Locationforecast fallback for unavailable Open-Meteo forecasts."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from backend.app.integrations.open_meteo import TIMEZONE, WeatherUnavailable

URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
SOURCE = "met-norway"
ATTRIBUTION = "Forecast derived from MET Norway Locationforecast (CC BY 4.0)"
USER_AGENT = "Irminsul/1.0 (https://github.com/Soham-newjourney/S4Tech-Irminsul)"
IST = timezone(timedelta(hours=5, minutes=30))


def normalize(payload: dict[str, Any], fetched_at: datetime, expires: str | None) -> dict[str, Any]:
    """Use native hourly values. Sparse days keep unknown precipitation null."""
    days: dict[str, list[tuple[float | None, float | None]]] = defaultdict(list)
    hourly: dict[str, list[Any]] = {
        "time": [],
        "temperature_2m": [],
        "relative_humidity_2m": [],
        "precipitation": [],
    }
    for sample in payload["properties"]["timeseries"]:
        local = datetime.fromisoformat(sample["time"]).astimezone(IST).replace(tzinfo=None)
        values = sample["data"]
        instant = values["instant"]["details"]
        temp = instant.get("air_temperature")
        rain = values.get("next_1_hours", {}).get("details", {}).get("precipitation_amount")
        days[local.date().isoformat()].append((temp, rain))
        hourly["time"].append(local.isoformat(timespec="minutes"))
        hourly["temperature_2m"].append(temp)
        hourly["relative_humidity_2m"].append(instant.get("relative_humidity"))
        hourly["precipitation"].append(rain)
    daily: dict[str, list[Any]] = {
        "time": [],
        "temperature_2m_max": [],
        "temperature_2m_min": [],
        "precipitation_sum": [],
    }
    for day, samples in list(days.items())[:7]:
        temps = [t for t, _ in samples if t is not None]
        rain_hours = [r for _, r in samples if r is not None]
        daily["time"].append(day)
        daily["temperature_2m_max"].append(max(temps) if temps else None)
        daily["temperature_2m_min"].append(min(temps) if temps else None)
        daily["precipitation_sum"].append(
            round(sum(rain_hours), 2) if len(rain_hours) == 24 else None
        )
    if not daily["time"]:
        raise WeatherUnavailable("MET Norway returned no forecast periods")
    refresh = fetched_at + timedelta(hours=3)
    if expires:
        try:
            expires_at = parsedate_to_datetime(expires).astimezone(UTC)
        except (ValueError, OverflowError):
            pass
        else:
            refresh = max(refresh, expires_at)
    return {
        "daily": daily,
        "hourly": hourly,
        "timezone": TIMEZONE,
        "fetched_at": fetched_at.isoformat(),
        "refresh_at": refresh.isoformat(),
        "source": SOURCE,
        "attribution": ATTRIBUTION,
    }


async def fetch_forecast(lat: float, lng: float, *, timeout_s: float) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(
            timeout=timeout_s, headers={"User-Agent": USER_AGENT}
        ) as client:
            reply = await client.get(URL, params={"lat": round(lat, 4), "lon": round(lng, 4)})
            reply.raise_for_status()
            return normalize(reply.json(), datetime.now(UTC), reply.headers.get("Expires"))
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        raise WeatherUnavailable(str(exc)) from exc
