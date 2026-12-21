"""News - headlines from RSS or Atom feeds."""
import urllib.request
import xml.etree.ElementTree as ET

NAME = "News headlines"
DESCRIPTION = "Headlines from any RSS or Atom feeds."
INTERVAL = 900
SETTINGS = [
    {"key": "feeds", "label": "Feed addresses (one per line)",
     "type": "textarea", "default": "https://www.rnz.co.nz/rss/national.xml"},
    {"key": "per_feed", "label": "Headlines per feed", "type": "number",
     "default": "8"},
    {"key": "speed", "label": "Ticker speed", "type": "select",
     "default": "normal",
     "options": [["slow", "Slow"], ["normal", "Normal"], ["fast", "Fast"]]},
]
ATOM = "{http://www.w3.org/2005/Atom}"


def parse(xml_bytes, limit):
    root = ET.fromstring(xml_bytes)
    out = []
    channel = root.find("channel")
    if channel is not None:  # RSS
        source = (channel.findtext("title") or "").strip()
        for it in channel.findall("item")[:limit]:
            title = (it.findtext("title") or "").strip()
            if title:
                out.append({"title": title, "source": source})
    else:  # Atom
        source = (root.findtext(ATOM + "title") or "").strip()
        for it in root.findall(ATOM + "entry")[:limit]:
            title = (it.findtext(ATOM + "title") or "").strip()
            if title:
                out.append({"title": title, "source": source})
    return out


def fetch(settings):
    limit = max(1, min(30, int(settings["per_feed"] or 8)))
    urls = [u.strip() for u in settings["feeds"].splitlines() if u.strip()]
    headlines, errors = [], []
    for url in urls:
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0 ASI-Signage"})
            with urllib.request.urlopen(req, timeout=20) as r:
                headlines += parse(r.read(), limit)
        except Exception as e:
            errors.append("%s (%s)" % (url, type(e).__name__))
    if not headlines:
        raise RuntimeError("No headlines. " + "; ".join(errors))
    return {"headlines": headlines, "failed": errors}
