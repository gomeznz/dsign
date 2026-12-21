"""Road closures - state highway events from NZTA's open data service.

Source: NZ Transport Agency Waka Kotahi "Highway Information" (Road Events).
With nothing to report the slide is skipped and the bar entry disappears.
"""
import datetime as dt
import json
import re
import urllib.parse
import urllib.request

NAME = "Road closures"
DESCRIPTION = ("State highway closures and other road events from NZTA for "
               "the region you pick. Hidden automatically when there are none.")
INTERVAL = 600
SERVICE = ("https://services.arcgis.com/CXBb7LAjgIIdcsPt/ArcGIS/rest/services/"
           "NZTA_Highway_Information/FeatureServer/0/query")
# west, south, east, north (longitude/latitude)
REGIONS = {
    "southland": (166.2, -47.4, 169.5, -44.5),
    "south": (166.2, -47.4, 171.6, -43.8),
    "island": (166.2, -47.4, 174.5, -40.4),
    "nz": None,
}
SETTINGS = [
    {"key": "region", "label": "Region", "type": "select",
     "default": "southland",
     "options": [["southland", "Southland and Fiordland (incl. Queenstown roads)"],
                 ["south", "Southland and Otago"],
                 ["island", "South Island"], ["nz", "All of New Zealand"]]},
    {"key": "show", "label": "Show", "type": "select", "default": "closed",
     "options": [["closed", "Road closures only"],
                 ["all", "All events (closures, delays, hazards, road works)"]]},
    {"key": "show_clear", "label": "Show a 'no closures' message when clear",
     "type": "checkbox", "default": "0"},
]
FIELDS = ("status,eventDescription,eventType,expectedResolution,impact,planned,"
          "startDate,endDate,eventComments,locationArea,alternativeRoute")


def clean(value, limit=260):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def shape(raw, show):
    """ArcGIS JSON -> the short list the screen shows."""
    if "error" in raw:
        raise RuntimeError("NZTA: %s" % raw["error"].get("message", "error"))
    now_ms = dt.datetime.now().timestamp() * 1000
    events = []
    for feature in raw.get("features", []):
        a = feature.get("attributes", {})
        if a.get("endDate") and a["endDate"] < now_ms:
            continue
        if a.get("startDate") and a["startDate"] > now_ms + 86400000:
            continue   # planned work more than a day away
        if "resolved" in str(a.get("status") or "").lower():
            continue
        impact = clean(a.get("impact"), 60)
        closed = "clos" in (impact + " " + clean(a.get("eventDescription"))).lower()
        if show == "closed" and not closed:
            continue
        events.append({
            "where": clean(a.get("locationArea"), 110),
            "what": clean(a.get("eventDescription"), 90),
            "impact": impact, "closed": closed,
            "comments": clean(a.get("eventComments")),
            "detour": clean(a.get("alternativeRoute"), 160),
            "until": clean(a.get("expectedResolution"), 60),
        })
    events.sort(key=lambda e: (not e["closed"], e["where"]))
    return {"events": events[:8], "total": len(events)}


def fetch(settings):
    params = {"where": "1=1", "outFields": FIELDS, "returnGeometry": "false",
              "f": "json"}
    box = REGIONS.get(settings["region"], REGIONS["southland"])
    if box:
        params.update({"geometry": "%s,%s,%s,%s" % box, "inSR": "4326",
                       "geometryType": "esriGeometryEnvelope",
                       "spatialRel": "esriSpatialRelIntersects"})
    req = urllib.request.Request(SERVICE + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "dsign"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return shape(json.load(r), settings["show"])


def active(settings, data):
    if data is None:
        return False
    return bool(data["events"]) or settings["show_clear"] == "1"
