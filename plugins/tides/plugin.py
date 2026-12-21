"""Tides and marine weather.

Tides: LINZ tide predictions for a standard port (the yearly table is
downloaded once and kept on the Pi). Sea conditions: Open-Meteo wind and wave
forecasts for a point you choose. If the sea data can't be fetched the tides
still show.

Tide predictions are sourced from LINZ (Crown copyright, CC BY 4.0) and are
not for navigation.
"""
import csv
import datetime as dt
import io
import json
import os
import urllib.parse
import urllib.request

NAME = "Tides and marine weather"
DESCRIPTION = ("High and low tide times from LINZ predictions, plus wind and "
               "waves at a point you choose. Not for navigation.")
INTERVAL = 1800
SETTINGS = [
    {"key": "port", "label": "LINZ standard port", "type": "text",
     "default": "Bluff",
     "help": "Spelt as on the LINZ tide tables, e.g. Bluff, Dunedin, Lyttelton"},
    {"key": "sea", "label": "Show wind and waves", "type": "checkbox",
     "default": "1"},
    {"key": "latitude", "label": "Sea point latitude", "type": "text",
     "default": "-46.65", "newline": True},
    {"key": "longitude", "label": "Sea point longitude", "type": "text",
     "default": "168.35", "help": "Default is Foveaux Strait off Bluff"},
]
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "..", "data", "cache")
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
UA = {"User-Agent": "dsign"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                timeout=25) as r:
        return r.read()


def year_table(port, year):
    """The LINZ CSV for one port and year, downloaded once then reused."""
    os.makedirs(CACHE, exist_ok=True)
    safe = "".join(c for c in port if c.isalnum() or c in " -").strip()
    path = os.path.join(CACHE, "tides-%s-%d.csv" % (safe, year))
    if not os.path.exists(path):
        url = ("https://static.charts.linz.govt.nz/tide-tables/maj-ports/csv/"
               + urllib.parse.quote("%s %d.csv" % (safe, year)))
        raw = get(url)
        if b"," not in raw[:2000]:
            raise RuntimeError("LINZ has no tide table for '%s'" % port)
        with open(path, "wb") as f:
            f.write(raw)
    with open(path, "rb") as f:
        return f.read().decode("utf-8", "replace")


def parse(text):
    """LINZ layout: three header lines, then
    day, weekday, month, year, time, height, time, height, ... (local time)."""
    events = []
    for row in csv.reader(io.StringIO(text)):
        try:
            day, month, year = int(row[0]), int(row[2]), int(row[3])
        except (ValueError, IndexError):
            continue  # header line
        if not (1900 < year < 2200 and 1 <= month <= 12):
            continue  # a header line that happens to start with numbers
        for i in range(4, len(row) - 1, 2):
            t, h = row[i].strip(), row[i + 1].strip()
            try:
                hh, mm = t.split(":")
                events.append((dt.datetime(year, month, day, int(hh), int(mm)),
                               float(h)))
            except ValueError:
                continue  # empty pair: that day had only three tides
    events.sort()
    out = []
    for i, (when, height) in enumerate(events):
        other = events[i + 1][1] if i + 1 < len(events) else events[i - 1][1]
        out.append({"t": when.strftime("%Y-%m-%dT%H:%M"), "h": height,
                    "type": "High" if height > other else "Low"})
    return out


def sea_state(lat, lon):
    wind = json.loads(get(
        "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "current": "wind_speed_10m,wind_direction_10m,wind_gusts_10m",
            "wind_speed_unit": "kn"})))["current"]
    out = {"wind": round(wind["wind_speed_10m"]),
           "gust": round(wind["wind_gusts_10m"]),
           "wind_dir": COMPASS[int((wind["wind_direction_10m"] + 22.5) // 45) % 8]}
    try:
        wave = json.loads(get(
            "https://marine-api.open-meteo.com/v1/marine?"
            + urllib.parse.urlencode({
                "latitude": lat, "longitude": lon, "timezone": "auto",
                "current": "wave_height,wave_direction,wave_period"})))["current"]
        if wave.get("wave_height") is not None:
            out["wave"] = round(wave["wave_height"], 1)
            out["period"] = round(wave["wave_period"])
            out["wave_dir"] = COMPASS[
                int((wave["wave_direction"] + 22.5) // 45) % 8]
    except Exception:
        pass  # waves are a bonus; wind alone is still worth showing
    return out


def fetch(settings):
    port = settings["port"].strip() or "Bluff"
    now = dt.datetime.now()
    events = parse(year_table(port, now.year))
    if now.month == 12 and now.day >= 28:   # run on into January
        try:
            events += parse(year_table(port, now.year + 1))
        except Exception:
            pass
    lo = (now - dt.timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M")
    hi = (now + dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    data = {"port": port, "sea": None,
            "events": [e for e in events if lo <= e["t"] <= hi]}
    if not data["events"]:
        raise RuntimeError("No tide times found for %s" % port)
    if settings["sea"] == "1":
        try:
            data["sea"] = sea_state(float(settings["latitude"]),
                                    float(settings["longitude"]))
        except Exception:
            pass
    return data
