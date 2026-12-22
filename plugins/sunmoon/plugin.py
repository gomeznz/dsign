"""Sun and moon - sunrise, sunset, day length and the moon's phase.

Everything is calculated on the Pi from the latitude and longitude; there is
no data source. Moonrise and moonset times are not included.
"""
import datetime as dt

import astro

NAME = "Sun and moon"
DESCRIPTION = ("Sunrise, sunset, day length and the moon's phase, calculated "
               "on the Pi for your location.")
INTERVAL = 600
SETTINGS = [
    {"key": "place", "label": "Place name shown on screen", "type": "text",
     "default": "Invercargill"},
    {"key": "latitude", "label": "Latitude", "type": "text",
     "default": "-46.4132", "newline": True},
    {"key": "longitude", "label": "Longitude", "type": "text",
     "default": "168.3538"},
]


def clock(when):
    return ("%d:%02d %s" % (when.hour % 12 or 12, when.minute,
                            "am" if when.hour < 12 else "pm")) if when else "none"


def day_label(when):
    return "%s %d %s" % (when.strftime("%a"), when.day, when.strftime("%b"))


def fetch(settings, today=None):
    lat, lon = float(settings["latitude"]), float(settings["longitude"])
    today = today or dt.date.today()
    rise, sset = astro.sun_times(today, lat, lon)
    dawn, dusk = astro.sun_times(today, lat, lon, "civil")
    data = {"sunrise": clock(rise), "sunset": clock(sset),
            "first_light": clock(dawn), "last_light": clock(dusk),
            "length": "", "change": "", "south": lat < 0}
    if rise and sset:
        secs = (sset - rise).total_seconds()
        data["length"] = "%d h %02d min" % (secs // 3600, secs % 3600 // 60)
        r2, s2 = astro.sun_times(today + dt.timedelta(days=1), lat, lon)
        if r2 and s2:
            diff = round(((s2 - r2).total_seconds() - secs) / 60)
            data["change"] = ("Tomorrow is %d min %s" % (abs(diff), "longer" if diff > 0
                              else "shorter")) if diff else "Tomorrow is about the same length"
    m = astro.moon()
    data.update(moon=m["name"], lit=round(m["lit"] * 100),
                fraction=round(m["fraction"], 4),
                next_full=day_label(m["next_full"]),
                next_new=day_label(m["next_new"]),
                full_first=m["next_full"] < m["next_new"])
    return data


def terminator(fraction):
    """cos of the moon's phase angle: 1 at new moon, -1 at full. Used by the
    drawing to shape the edge between the lit and dark parts."""
    import math
    return math.cos(2 * math.pi * fraction)
