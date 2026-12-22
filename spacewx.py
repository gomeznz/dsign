"""Space weather from NOAA's Space Weather Prediction Center (public data).

Shared by the aurora and radio-conditions plug-ins; results are kept for five
minutes so the two plug-ins make one set of requests between them.
"""
import datetime as dt
import json
import time
import urllib.request

BASE = "https://services.swpc.noaa.gov/products/"
UTC = dt.timezone.utc
_cache = {"at": 0.0, "data": None}


def _get(name):
    req = urllib.request.Request(BASE + name, headers={"User-Agent": "dsign"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _utc(text):
    """SWPC times are UTC, written with or without a trailing Z."""
    return dt.datetime.fromisoformat(text.replace("Z", "")).replace(tzinfo=UTC)


def _first(rows):
    return rows[0] if isinstance(rows, list) and rows else (rows or {})


def shape(kp_rows, forecast_rows, scales, flux, mag, wind):
    """Raw SWPC JSON -> one tidy dict (times as ISO strings in UTC)."""
    latest = kp_rows[-1]
    now = scales.get("0", {})
    out = {
        "kp": float(latest["Kp"]), "kp_time": _utc(latest["time_tag"]).isoformat(),
        "a_index": latest.get("a_running"),
        "forecast": [{"t": _utc(r["time_tag"]).isoformat(), "kp": float(r["kp"]),
                      "kind": r.get("observed")} for r in forecast_rows],
        "r_scale": int((now.get("R") or {}).get("Scale") or 0),
        "s_scale": int((now.get("S") or {}).get("Scale") or 0),
        "g_scale": int((now.get("G") or {}).get("Scale") or 0),
        "sfi": None, "bz": None, "bt": None, "wind": None,
    }
    for key, row, field in (("sfi", _first(flux), "flux"),
                            ("bz", _first(mag), "bz_gsm"),
                            ("bt", _first(mag), "bt"),
                            ("wind", _first(wind), "proton_speed")):
        try:
            out[key] = float(row[field])
        except (KeyError, TypeError, ValueError):
            pass
    return out


def current():
    if _cache["data"] and time.time() - _cache["at"] < 300:
        return _cache["data"]

    def optional(name):
        try:
            return _get(name)
        except Exception:
            return None   # the headline figures still work without these

    data = shape(_get("noaa-planetary-k-index.json"),
                 _get("noaa-planetary-k-index-forecast.json"),
                 optional("noaa-scales.json") or {},
                 optional("summary/10cm-flux.json"),
                 optional("summary/solar-wind-mag-field.json"),
                 optional("summary/solar-wind-speed.json"))
    _cache.update(at=time.time(), data=data)
    return data
