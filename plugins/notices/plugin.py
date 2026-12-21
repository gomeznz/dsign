"""Notices - short messages you type in, each with optional start/end dates.

A notice shows from its first day to its last day inclusive. With no notice
current, the slide is skipped and the bar entry disappears.
"""
import datetime as dt

NAME = "Notices"
DESCRIPTION = ("Up to five messages, each shown only between the dates you "
               "set. Hidden automatically when no notice is current.")
SLOTS = 5
SETTINGS = [{"key": "heading", "label": "Heading on the slide", "type": "text",
             "default": "Notices"}]
for _n in range(1, SLOTS + 1):
    SETTINGS += [
        {"key": "n%d_title" % _n, "label": "Notice %d: title" % _n,
         "type": "text", "default": "", "newline": True},
        {"key": "n%d_from" % _n, "label": "Show from", "type": "date",
         "default": ""},
        {"key": "n%d_until" % _n, "label": "Last day shown", "type": "date",
         "default": "", "help": "Leave dates blank to show always"},
        {"key": "n%d_text" % _n, "label": "Notice %d: message" % _n,
         "type": "textarea", "default": ""},
    ]


def current(settings, today=None):
    today = (today or dt.date.today()).isoformat()
    out = []
    for n in range(1, SLOTS + 1):
        title = settings["n%d_title" % n].strip()
        text = settings["n%d_text" % n].strip()
        start, end = settings["n%d_from" % n], settings["n%d_until" % n]
        if not (title or text):
            continue
        if (start and today < start) or (end and today > end):
            continue
        out.append({"title": title, "text": text})
    return out


def active(settings, data):
    return bool(current(settings))
