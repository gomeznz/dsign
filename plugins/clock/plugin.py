"""Clock - local time and date. No data source; the browser keeps the time."""
NAME = "Clock"
DESCRIPTION = "Local time and date."
SETTINGS = [
    {"key": "timezone", "label": "Time zone", "type": "text",
     "default": "Pacific/Auckland",
     "help": "IANA name, e.g. Pacific/Auckland"},
    {"key": "hours", "label": "Clock style", "type": "select",
     "default": "12", "options": [["12", "12-hour"], ["24", "24-hour"]]},
    {"key": "seconds", "label": "Show seconds", "type": "checkbox",
     "default": "0"},
]
