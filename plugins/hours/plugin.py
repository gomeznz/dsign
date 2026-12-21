"""Opening hours and contact details.

Everything is typed into the admin page; there is no data source to fetch.
The screen works out "Open now" / "Closed" itself from the Pi's clock.
"""
NAME = "Opening hours and contact"
DESCRIPTION = ("Opening hours for each day with an open/closed indicator, "
               "plus address, phone, email and website.")

DAYS = [("mon", "Monday"), ("tue", "Tuesday"), ("wed", "Wednesday"),
        ("thu", "Thursday"), ("fri", "Friday"), ("sat", "Saturday"),
        ("sun", "Sunday")]

SETTINGS = [
    {"key": "name", "label": "Business name", "type": "text",
     "default": "Advanced Systems Integration Ltd"},
    {"key": "phone", "label": "Phone", "type": "text",
     "default": "03 931 1471"},
    {"key": "email", "label": "Email", "type": "text",
     "default": "asi@asiltd.co.nz"},
    {"key": "website", "label": "Website", "type": "text",
     "default": "www.asiltd.co.nz"},
    {"key": "address", "label": "Address (one line per row on screen)",
     "type": "textarea", "default": "115 Yarrow Street\nInvercargill 9810"},
    {"key": "note", "label": "Extra line under the hours (optional)",
     "type": "text", "default": "",
     "help": "For example: Closed public holidays"},
]
SETTINGS += [
    {"key": "holidays", "label": "On public holidays", "type": "select",
     "newline": True, "default": "southland",
     "options": [["southland", "Closed (incl. Southland Anniversary Day)"],
                 ["national", "Closed (national holidays only)"],
                 ["open", "Open as usual"]]},
    {"key": "close_from", "label": "Extra closure: first day closed",
     "type": "date", "newline": True, "default": ""},
    {"key": "close_until", "label": "Extra closure: last day closed",
     "type": "date", "default": "",
     "help": "For example a Christmas break. Leave blank for none."},
    {"key": "close_reason", "label": "Extra closure: reason shown",
     "type": "text", "default": "Christmas break"},
]
for _key, _label in DAYS:
    _weekday = _key not in ("sat", "sun")
    SETTINGS.append({"key": _key + "_open", "label": _label + " opens",
                     "type": "time", "newline": True,
                     "default": "08:00" if _weekday else ""})
    SETTINGS.append({"key": _key + "_close", "label": _label + " closes",
                     "type": "time", "default": "17:00" if _weekday else "",
                     "help": "Leave both blank if closed"})


INTERVAL = 3600


def fetch(settings):
    """Work out the special closed days for the next few months."""
    import datetime as dt
    import nzholidays
    today = dt.date.today()
    closed, period = {}, ""
    if settings["holidays"] != "open":
        for d, name in nzholidays.upcoming(
                today, 120, southland=settings["holidays"] == "southland"):
            closed[d.isoformat()] = name
    try:
        first = dt.date.fromisoformat(settings["close_from"])
        last = dt.date.fromisoformat(settings["close_until"])
    except ValueError:
        first = last = None
    if first and last and first <= last and last >= today:
        reason = settings["close_reason"].strip() or "Closed"
        d = max(first, today)
        while d <= last and (d - today).days <= 120:
            closed[d.isoformat()] = reason
            d += dt.timedelta(days=1)
        fmt = lambda x: "%s %d %s" % (x.strftime("%a"), x.day, x.strftime("%b"))
        period = "Closed %s to %s: %s" % (fmt(first), fmt(last), reason)
    return {"closed": closed, "period": period}
