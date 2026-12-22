"""Earthquakes - recent felt quakes from GeoNet (Earth Sciences New Zealand).

Hidden automatically when there has been nothing matching your settings.
"""
import datetime as dt
import json
import math
import urllib.request

NAME = "Earthquakes"
DESCRIPTION = ("Recent New Zealand earthquakes from GeoNet. Hidden "
               "automatically when there has been none worth mentioning.")
INTERVAL = 300
SETTINGS = [
    {"key": "mmi", "label": "Smallest shaking to show", "type": "select",
     "default": "4", "options": [["3", "Weak and above"], ["4", "Light and above"],
                                 ["5", "Moderate and above"], ["6", "Strong and above"]]},
    {"key": "days", "label": "Show quakes from the last (days)",
     "type": "number", "default": "3"},
    {"key": "radius", "label": "Where", "type": "select", "default": "0",
     "options": [["0", "Anywhere in New Zealand"], ["300", "Within 300 km"],
                 ["600", "Within 600 km"]]},
    {"key": "latitude", "label": "Centre latitude (for the distance limit)",
     "type": "text", "default": "-46.4132", "newline": True},
    {"key": "longitude", "label": "Centre longitude", "type": "text",
     "default": "168.3538"},
    {"key": "show_clear", "label": "Show a 'no recent quakes' message when clear",
     "type": "checkbox", "default": "0"},
]
SHAKING = {-1: "unnoticeable", 0: "unnoticeable", 1: "unnoticeable",
           2: "unnoticeable", 3: "weak", 4: "light", 5: "moderate",
           6: "strong", 7: "severe", 8: "extreme"}


def km_between(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2)
         * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(a))


def shape(raw, settings, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    oldest = now - dt.timedelta(days=max(1, int(settings["days"] or 3)))
    radius = float(settings["radius"] or 0)
    quakes = []
    for f in raw.get("features", []):
        p = f.get("properties", {})
        if p.get("quality") == "deleted":
            continue
        when = dt.datetime.fromisoformat(p["time"].replace("Z", "+00:00"))
        mmi = int(p.get("mmi", 0))
        if when < oldest or mmi < int(settings["mmi"]):
            continue
        if radius:
            lon, lat = f["geometry"]["coordinates"][:2]
            if km_between(float(settings["latitude"]), float(settings["longitude"]),
                          lat, lon) > radius:
                continue
        quakes.append({"t": when.isoformat(), "mag": round(float(p["magnitude"]), 1),
                       "depth": round(float(p["depth"])),
                       "where": p.get("locality", ""), "mmi": mmi,
                       "shaking": SHAKING.get(mmi, "")})
    quakes.sort(key=lambda q: q["t"], reverse=True)
    return {"quakes": quakes[:5]}


def fetch(settings):
    req = urllib.request.Request(
        "https://api.geonet.org.nz/quake?MMI=%d" % int(settings["mmi"]),
        headers={"Accept": "application/vnd.geo+json;version=2",
                 "User-Agent": "dsign"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return shape(json.load(r), settings)


def active(settings, data):
    if data is None:
        return False
    return bool(data["quakes"]) or settings["show_clear"] == "1"
