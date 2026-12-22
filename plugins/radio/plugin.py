"""Radio conditions - solar and geomagnetic figures and an HF band outlook.

The figures (solar flux, Kp, A-index, NOAA R/S/G scales, solar wind) come
straight from NOAA. The band outlook is a RULE OF THUMB worked out here from
solar flux, Kp and the radio-blackout scale. It is a rough guide, not a
propagation prediction for any particular path. The thresholds are in
OUTLOOK below if you want to tune them.
"""
import spacewx

NAME = "Radio conditions"
DESCRIPTION = ("Solar flux, Kp and NOAA space-weather scales, with a "
               "rule-of-thumb HF band outlook.")
INTERVAL = 900
SETTINGS = [
    {"key": "heading", "label": "Heading", "type": "text",
     "default": "HF radio conditions"},
    {"key": "bands", "label": "Show the band outlook", "type": "checkbox",
     "default": "1"},
]
WORDS = ["Poor", "Fair", "Good"]
# band group: (day thresholds, night thresholds); each pair is the solar flux
# needed for (Fair, Good). 0 means "always at least that".
OUTLOOK = [
    ("80 m – 40 m", (0, 999), (0, 0)),       # low bands: fair by day, good at night
    ("30 m – 20 m", (0, 90), (70, 110)),
    ("17 m – 15 m", (80, 110), (120, 160)),
    ("12 m – 10 m", (100, 140), (180, 999)),
]


def grade(sfi, pair):
    return 2 if sfi >= pair[1] else 1 if sfi >= pair[0] else 0


def outlook(sfi, kp, r_scale):
    drop = 2 if kp >= 6 else 1 if kp >= 4 else 0     # geomagnetic storm
    rows = []
    for name, day, night in OUTLOOK:
        d = grade(sfi, day) - drop - (1 if r_scale >= 2 else 0)  # flare fade-out hits the daylight side
        n = grade(sfi, night) - drop
        rows.append({"band": name, "day": WORDS[max(d, 0)],
                     "night": WORDS[max(n, 0)]})
    return rows


def describe(wx):
    kp = wx["kp"]
    geo = ("Quiet" if kp < 3 else "Unsettled" if kp < 4 else "Active"
           if kp < 5 else "Storm (G%d)" % max(wx["g_scale"], 1))
    return geo


def fetch(settings):
    wx = spacewx.current()
    data = {k: wx[k] for k in ("kp", "a_index", "sfi", "bz", "wind",
                               "r_scale", "s_scale", "g_scale")}
    data["kp"] = round(data["kp"], 1)
    data["geo"] = describe(wx)
    data["bands"] = (outlook(wx["sfi"], wx["kp"], wx["r_scale"])
                     if wx["sfi"] is not None else [])
    return data
