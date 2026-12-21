"""Weather warnings - MetService watches and warnings for the areas you name.

Reads MetService's public alert feed (CAP format, CC BY 4.0). With nothing in
force for your areas the slide is skipped and the bar entry disappears.
"""
import datetime as dt
import re
import urllib.request
import xml.etree.ElementTree as ET

NAME = "Weather warnings"
DESCRIPTION = ("MetService severe weather watches and warnings for the areas "
               "you list. Hidden automatically when there are none.")
INTERVAL = 600
FEED = "https://alerts.metservice.com/cap/rss"
SETTINGS = [
    {"key": "areas", "label": "Areas to watch (comma separated)",
     "type": "text", "default": "Southland, Fiordland, Stewart Island, Clutha",
     "help": "Matched against the area named in each alert. Blank = all of NZ"},
    {"key": "show_clear", "label": "Show a 'no warnings' message when clear",
     "type": "checkbox", "default": "0"},
]
COLOURS = {"red": "#c62828", "orange": "#e8730c", "yellow": "#f2c200"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "dsign"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def strip_ns(root):
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def parse_time(text):
    try:
        return dt.datetime.fromisoformat(text.strip())
    except (ValueError, AttributeError):
        return None


def nice_time(when):
    if not when:
        return ""
    local = when.astimezone() if when.tzinfo else when
    hour = local.hour % 12 or 12
    return "%s %d %s, %d:%02d %s" % (local.strftime("%a"), local.day,
                                     local.strftime("%b"), hour, local.minute,
                                     "am" if local.hour < 12 else "pm")


def parse_cap(xml_bytes):
    """One CAP alert -> dict, or None if it is a cancellation or has expired."""
    root = strip_ns(ET.fromstring(xml_bytes))
    if (root.findtext("msgType") or "").lower() == "cancel":
        return None
    info = root.find("info")
    if info is None:
        return None
    expires = parse_time(info.findtext("expires"))
    if expires and expires.tzinfo and expires < dt.datetime.now(dt.timezone.utc):
        return None
    colour = ""
    for p in info.findall("parameter"):
        if (p.findtext("valueName") or "").lower() == "colourcode":
            colour = (p.findtext("value") or "").strip().lower()
    areas = ", ".join(a.findtext("areaDesc") or "" for a in info.findall("area"))
    text = re.sub(r"\s+", " ", info.findtext("description") or "").strip()
    return {
        "headline": (info.findtext("headline") or info.findtext("event")
                     or "Weather alert").strip(),
        "event": (info.findtext("event") or "").strip(),
        "severity": (info.findtext("severity") or "").strip(),
        "colour": colour if colour in COLOURS else "yellow",
        "area": areas.strip(" ,"),
        "from": nice_time(parse_time(info.findtext("onset"))),
        "until": nice_time(expires),
        "text": text[:420] + ("…" if len(text) > 420 else ""),
    }


def fetch(settings):
    wanted = [a.strip().lower() for a in settings["areas"].split(",") if a.strip()]
    channel = strip_ns(ET.fromstring(get(FEED))).find("channel")
    alerts = []
    for item in (channel.findall("item") if channel is not None else [])[:40]:
        title = (item.findtext("title") or "").strip()
        summary = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        alert = None
        try:
            alert = parse_cap(get((item.findtext("link") or "").strip()))
            if alert is None:
                continue        # cancelled or expired
        except Exception:
            # could not read the full alert: fall back to the feed's summary
            alert = {"headline": title, "event": "", "severity": "",
                     "colour": "yellow", "area": "", "from": "", "until": "",
                     "text": re.sub(r"\s+", " ", summary).strip()[:420]}
        haystack = " ".join([alert["area"], alert["headline"],
                             alert["text"], title]).lower()
        if wanted and not any(w in haystack for w in wanted):
            continue
        alerts.append(alert)
    order = {"red": 0, "orange": 1, "yellow": 2}
    alerts.sort(key=lambda a: order[a["colour"]])
    return {"alerts": alerts[:6]}


def active(settings, data):
    if data is None:
        return False
    return bool(data["alerts"]) or settings["show_clear"] == "1"
