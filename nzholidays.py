"""New Zealand public holidays, worked out locally (no data source needed).

Covers the national holidays, with "Mondayisation" for those that fall on a
weekend, plus Southland Anniversary Day (Easter Tuesday). Matariki dates are
the ones set in Te Kahui o Matariki Public Holiday Act 2022 (listed to 2042).
"""
import datetime as dt

MATARIKI = {
    2022: (6, 24), 2023: (7, 14), 2024: (6, 28), 2025: (6, 20), 2026: (7, 10),
    2027: (6, 25), 2028: (7, 14), 2029: (7, 6), 2030: (6, 21), 2031: (7, 11),
    2032: (7, 2), 2033: (6, 24), 2034: (7, 7), 2035: (6, 29), 2036: (7, 18),
    2037: (7, 10), 2038: (6, 25), 2039: (7, 15), 2040: (7, 6), 2041: (7, 19),
    2042: (7, 11),
}


def easter_sunday(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


def _nth_monday(year, month, n):
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(7 - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _single(date, name):
    """A holiday that moves to Monday if it falls on a weekend."""
    if date.weekday() >= 5:
        return [(date + dt.timedelta(days=7 - date.weekday()),
                 name + " (observed)")]
    return [(date, name)]


def _pair(first, name1, name2):
    """Two holidays on consecutive days (Christmas/Boxing, New Year)."""
    second, day = first + dt.timedelta(days=1), dt.timedelta(days=1)
    wd = first.weekday()
    if wd == 4:   # Fri + Sat -> Fri, Mon
        return [(first, name1), (first + 3 * day, name2 + " (observed)")]
    if wd == 5:   # Sat + Sun -> Mon, Tue
        return [(first + 2 * day, name1 + " (observed)"),
                (first + 3 * day, name2 + " (observed)")]
    if wd == 6:   # Sun + Mon -> Tue (for the Sunday), Mon
        return [(second, name2), (first + 2 * day, name1 + " (observed)")]
    return [(first, name1), (second, name2)]


def holidays(year, southland=True):
    """Sorted list of (date, name) for the days the holiday is observed."""
    easter = easter_sunday(year)
    out = _pair(dt.date(year, 1, 1), "New Year's Day", "Day after New Year's Day")
    out += _single(dt.date(year, 2, 6), "Waitangi Day")
    out += [(easter - dt.timedelta(days=2), "Good Friday"),
            (easter + dt.timedelta(days=1), "Easter Monday")]
    if southland:
        out.append((easter + dt.timedelta(days=2), "Southland Anniversary Day"))
    out += _single(dt.date(year, 4, 25), "Anzac Day")
    out.append((_nth_monday(year, 6, 1), "King's Birthday"))
    if year in MATARIKI:
        out.append((dt.date(year, *MATARIKI[year]), "Matariki"))
    out.append((_nth_monday(year, 10, 4), "Labour Day"))
    out += _pair(dt.date(year, 12, 25), "Christmas Day", "Boxing Day")
    return sorted(out)


def upcoming(start=None, days=400, southland=True):
    """Holidays from `start` (default today) for the next `days` days."""
    start = start or dt.date.today()
    end = start + dt.timedelta(days=days)
    out = []
    for year in range(start.year, end.year + 1):
        out += [(d, n) for d, n in holidays(year, southland) if start <= d <= end]
    return sorted(out)
