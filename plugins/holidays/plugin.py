"""Public holidays - the next NZ public holidays, worked out on the Pi."""
import datetime as dt

import nzholidays

NAME = "Public holidays"
DESCRIPTION = ("Upcoming NZ public holidays. To make the opening-hours badge "
               "say Closed on these days, use the setting in that plug-in.")
INTERVAL = 3600
SETTINGS = [
    {"key": "southland", "label": "Include Southland Anniversary Day",
     "type": "checkbox", "default": "1"},
    {"key": "count", "label": "How many to list on the slide", "type": "number",
     "default": "5"},
]


def fetch(settings):
    count = max(1, min(8, int(settings["count"] or 5)))
    days = nzholidays.upcoming(southland=settings["southland"] == "1")[:count]
    return {"days": [{"date": d.isoformat(), "name": n,
                      "label": "%s %d %s" % (d.strftime("%A"), d.day,
                                             d.strftime("%B"))}
                     for d, n in days]}
