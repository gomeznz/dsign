"""Sun and moon calculations, done on the Pi (no data source needed).

Sun: the standard "sunrise equation", good to a minute or two.
Moon: new and full moon times from Meeus, "Astronomical Algorithms" ch. 49
(main terms), good to a few minutes.
"""
import datetime as dt
import math

UTC = dt.timezone.utc
J2000 = dt.datetime(2000, 1, 1, 12, tzinfo=UTC)
ALTITUDE = {"rise": -0.833, "civil": -6.0, "nautical": -12.0, "astro": -18.0}


def _from_jd(jd):
    return J2000 + dt.timedelta(days=jd - 2451545.0)


def sun_times(date, lat, lon, kind="rise"):
    """(morning, evening) for a local date as local-time datetimes: sunrise
    and sunset, or the start/end of a twilight. (None, None) when the sun
    never reaches that height that day (e.g. no full darkness in midsummer)."""
    n = date.toordinal() - dt.date(2000, 1, 1).toordinal()
    j = n - lon / 360.0
    m = math.radians((357.5291 + 0.98560028 * j) % 360)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    lam = math.radians((math.degrees(m) + c + 180 + 102.9372) % 360)
    transit = 2451545.0 + j + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * lam)
    decl = math.asin(math.sin(lam) * math.sin(math.radians(23.4397)))
    phi = math.radians(lat)
    cos_w = ((math.sin(math.radians(ALTITUDE[kind])) - math.sin(phi) * math.sin(decl))
             / (math.cos(phi) * math.cos(decl)))
    if abs(cos_w) > 1:
        return None, None
    w = math.acos(cos_w) / (2 * math.pi)
    return (_from_jd(transit - w).astimezone(), _from_jd(transit + w).astimezone())


def _phase_time(k):
    """Time of the new moon (whole k) or full moon (k ending in .5)."""
    full = abs(k - math.floor(k) - 0.5) < 0.01
    t = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * t ** 2
           - 0.000000150 * t ** 3 + 0.00000000073 * t ** 4)
    e = 1 - 0.002516 * t - 0.0000074 * t ** 2
    r = math.radians
    m = r(2.5534 + 29.10535670 * k - 0.0000014 * t ** 2)
    mp = r(201.5643 + 385.81693528 * k + 0.0107582 * t ** 2)
    f = r(160.7108 + 390.67050284 * k - 0.0016118 * t ** 2)
    om = r(124.7746 - 1.56375588 * k + 0.0020672 * t ** 2)
    s = math.sin
    a, b, c2, d, g, h, i = ((-0.40614, 0.17302, 0.01614, 0.01043, 0.00734,
                             -0.00515, 0.00209) if full else
                            (-0.40720, 0.17241, 0.01608, 0.01039, 0.00739,
                             -0.00514, 0.00208))
    jde += (a * s(mp) + b * e * s(m) + c2 * s(2 * mp) + d * s(2 * f)
            + g * e * s(mp - m) + h * e * s(mp + m) + i * e * e * s(2 * m)
            - 0.00111 * s(mp - 2 * f) - 0.00057 * s(mp + 2 * f)
            + 0.00056 * e * s(2 * mp + m) - 0.00042 * s(3 * mp)
            + 0.00042 * e * s(m + 2 * f) + 0.00038 * e * s(m - 2 * f)
            - 0.00024 * e * s(2 * mp - m) - 0.00017 * s(om))
    return _from_jd(jde)


def moon(now=None):
    """Phase name, how much is lit, and the next new and full moons."""
    now = now or dt.datetime.now(UTC)
    k0 = math.floor((now - dt.datetime(2000, 1, 6, 18, 14, tzinfo=UTC)).days
                    / 29.530588861) - 1
    news = [_phase_time(k0 + i) for i in range(4)]
    fulls = [_phase_time(k0 + i + 0.5) for i in range(4)]
    prev_new = max(t for t in news if t <= now)
    next_new = min(t for t in news if t > now)
    next_full = min(t for t in fulls if t > now)
    frac = (now - prev_new) / (next_new - prev_new)      # 0 new, 0.5 full
    lit = (1 - math.cos(2 * math.pi * frac)) / 2
    names = [(0.02, "New moon"), (0.23, "Waxing crescent"),
             (0.27, "First quarter"), (0.48, "Waxing gibbous"),
             (0.52, "Full moon"), (0.73, "Waning gibbous"),
             (0.77, "Last quarter"), (0.98, "Waning crescent"), (1.01, "New moon")]
    name = next(n for limit, n in names if frac < limit)
    return {"fraction": frac, "lit": lit, "name": name,
            "next_new": next_new.astimezone(), "next_full": next_full.astimezone()}
