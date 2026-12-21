"""Weather - current conditions and a 5-day forecast from Open-Meteo.

Open-Meteo needs no account or API key. Check its terms before commercial use.
"""
import json
import urllib.parse
import urllib.request

NAME = "Weather"
DESCRIPTION = "Current conditions and a 5-day forecast (Open-Meteo)."
INTERVAL = 600  # seconds between refreshes
SETTINGS = [
    {"key": "place", "label": "Place name shown on screen", "type": "text",
     "default": "Invercargill"},
    {"key": "latitude", "label": "Latitude", "type": "text",
     "default": "-46.4132"},
    {"key": "longitude", "label": "Longitude", "type": "text",
     "default": "168.3538"},
    {"key": "wind_unit", "label": "Wind speed in", "type": "select",
     "default": "kmh", "options": [["kmh", "km/h"], ["kn", "knots"]]},
]

# WMO weather codes -> (description, icon)
CODES = {
    0: ("Clear", "☀️"), 1: ("Mainly clear", "🌤️"), 2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"), 45: ("Fog", "🌫️"), 48: ("Freezing fog", "🌫️"),
    51: ("Light drizzle", "🌦️"), 53: ("Drizzle", "🌦️"),
    55: ("Heavy drizzle", "🌧️"), 56: ("Freezing drizzle", "🌧️"),
    57: ("Freezing drizzle", "🌧️"), 61: ("Light rain", "🌦️"),
    63: ("Rain", "🌧️"), 65: ("Heavy rain", "🌧️"),
    66: ("Freezing rain", "🌧️"), 67: ("Freezing rain", "🌧️"),
    71: ("Light snow", "🌨️"), 73: ("Snow", "🌨️"), 75: ("Heavy snow", "❄️"),
    77: ("Snow grains", "🌨️"), 80: ("Light showers", "🌦️"),
    81: ("Showers", "🌦️"), 82: ("Heavy showers", "🌧️"),
    85: ("Snow showers", "🌨️"), 86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"), 96: ("Thunderstorm, hail", "⛈️"),
    99: ("Thunderstorm, hail", "⛈️"),
}
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def describe(code):
    return CODES.get(int(code), ("Unknown", "❔"))


def fetch(settings):
    params = urllib.parse.urlencode({
        "latitude": float(settings["latitude"]),
        "longitude": float(settings["longitude"]),
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                   "weather_code,wind_speed_10m,wind_direction_10m,"
                   "wind_gusts_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max",
        "timezone": "auto", "forecast_days": 5,
        "wind_speed_unit": "kn" if settings["wind_unit"] == "kn" else "kmh",
    })
    url = "https://api.open-meteo.com/v1/forecast?" + params
    req = urllib.request.Request(url, headers={"User-Agent": "ASI-Signage"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = json.load(r)
    return shape(raw, settings)


def shape(raw, settings):
    import datetime
    cur, daily = raw["current"], raw["daily"]
    text, icon = describe(cur["weather_code"])
    days = []
    for i, date in enumerate(daily["time"]):
        t, ic = describe(daily["weather_code"][i])
        wd = datetime.date.fromisoformat(date).weekday()
        rain = daily.get("precipitation_probability_max", [None] * 9)[i]
        days.append({
            "day": "Today" if i == 0 else DAYS[wd], "text": t, "icon": ic,
            "max": round(daily["temperature_2m_max"][i]),
            "min": round(daily["temperature_2m_min"][i]),
            "rain": rain})
    return {
        "temp": round(cur["temperature_2m"]),
        "feels": round(cur["apparent_temperature"]),
        "humidity": round(cur["relative_humidity_2m"]),
        "text": text, "icon": icon,
        "wind": round(cur["wind_speed_10m"]),
        "gust": round(cur["wind_gusts_10m"]),
        "wind_dir": COMPASS[int((cur["wind_direction_10m"] + 22.5) // 45) % 8],
        "wind_unit": "kn" if settings["wind_unit"] == "kn" else "km/h",
        "days": days,
    }
