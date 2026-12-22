"""Aurora forecast - the chance of seeing the southern lights tonight.

Based on NOAA's planetary Kp forecast. Kp is a whole-planet figure, so this is
a guide to the odds, not a promise: you still need a dark, clear sky to the
south.
"""
import datetime as dt

import astro
import spacewx

NAME = "Aurora forecast"
DESCRIPTION = ("The chance of seeing the southern lights tonight and over the "
               "next two nights, from NOAA's Kp forecast.")
INTERVAL = 900
SETTINGS = [
    {"key": "place", "label": "Place name shown on screen", "type": "text",
     "default": "Southland"},
    {"key": "zone", "label": "How far south", "type": "select", "default": "0",
     "options": [["0", "Southland, Stewart Island, South Otago"],
                 ["1", "Otago, South Canterbury"],
                 ["2", "Canterbury and further north"]],
     "help": "Further north needs a stronger storm"},
    {"key": "latitude", "label": "Latitude (for when it gets dark)",
     "type": "text", "default": "-46.4132", "newline": True},
    {"key": "longitude", "label": "Longitude", "type": "text",
     "default": "168.3538"},
    {"key": "only_chance", "label": "Hide unless there is at least a slight "
     "chance in the next three nights", "type": "checkbox", "default": "0"},
]
# Kp needed in the far south; add 1 or 2 further north.
LEVELS = [(7, 4, "Very good chance"), (6, 3, "Good chance"),
          (5, 2, "Possible"), (4, 1, "Slight chance"), (-1, 0, "Unlikely")]
HINTS = ["Too quiet for an aurora at this latitude.",
         "Faint and low on the southern horizon; a camera may see more than your eyes.",
         "Look low to the south from a dark spot away from town lights.",
         "A clear view south from a dark spot should show colour and movement.",
         "A strong storm: the display may reach high in the sky."]


def rate(kp, zone):
    for need, score, text in LEVELS:
        if kp >= need + zone:
            return score, text
    return 0, "Unlikely"


def clock(when):
    return "%d:%02d %s" % (when.hour % 12 or 12, when.minute,
                           "am" if when.hour < 12 else "pm")


def fetch(settings):
    wx = spacewx.current()
    zone = int(settings["zone"] or 0)
    lat, lon = float(settings["latitude"]), float(settings["longitude"])
    now = dt.datetime.now().astimezone()
    # "Tonight" is the night that starts this evening; before 4 am it is still
    # the night that started yesterday evening.
    first = (now - dt.timedelta(hours=4)).date()
    nights = []
    for i, label in enumerate(["Tonight", "Tomorrow night", "The night after"]):
        day = first + dt.timedelta(days=i)
        start = dt.datetime.combine(day, dt.time(21)).astimezone()
        end = start + dt.timedelta(hours=8)
        best = [f["kp"] for f in wx["forecast"]
                if start - dt.timedelta(hours=3) < dt.datetime.fromisoformat(f["t"]) < end]
        if not best:
            continue
        score, text = rate(max(best), zone)
        nights.append({"label": label, "kp": round(max(best), 1),
                       "score": score, "text": text})
    if not nights:
        raise RuntimeError("NOAA's forecast does not cover tonight yet")
    dusk = astro.sun_times(first, lat, lon, "nautical")[1]
    dawn = astro.sun_times(first + dt.timedelta(days=1), lat, lon, "nautical")[0]
    return {"nights": nights, "hint": HINTS[nights[0]["score"]],
            "kp_now": round(wx["kp"], 1), "bz": wx["bz"], "wind": wx["wind"],
            "dark": ("Dark enough from about %s to %s" % (clock(dusk), clock(dawn)))
            if dusk and dawn else "It does not get properly dark tonight"}


def active(settings, data):
    if settings["only_chance"] != "1" or data is None:
        return True
    return any(n["score"] > 0 for n in data["nights"])
