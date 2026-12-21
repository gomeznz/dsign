"""Countdown - days (then hours and minutes) until a date you set."""
import datetime as dt

NAME = "Countdown"
DESCRIPTION = ("Counts down to a date and time. Hidden automatically once "
               "the moment has passed.")
SETTINGS = [
    {"key": "title", "label": "Counting down to (what)", "type": "text",
     "default": ""},
    {"key": "date", "label": "Date", "type": "date", "default": ""},
    {"key": "time", "label": "Time (optional)", "type": "time", "default": ""},
    {"key": "done", "label": "Message shown on the day itself (optional)",
     "type": "text", "default": "",
     "help": "Only used when no time is set, e.g. It's today!"},
]


def target(settings):
    try:
        day = dt.date.fromisoformat(settings["date"])
    except ValueError:
        return None
    try:
        hh, mm = settings["time"].split(":")[:2]
        return dt.datetime(day.year, day.month, day.day, int(hh), int(mm))
    except ValueError:
        # no time set: stay visible until the end of the day itself
        return dt.datetime(day.year, day.month, day.day, 23, 59, 59)


def active(settings, data):
    t = target(settings)
    return bool(t and settings["title"].strip() and dt.datetime.now() <= t)
