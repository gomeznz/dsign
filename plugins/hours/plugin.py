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
for _key, _label in DAYS:
    _weekday = _key not in ("sat", "sun")
    SETTINGS.append({"key": _key + "_open", "label": _label + " opens",
                     "type": "time", "newline": True,
                     "default": "08:00" if _weekday else ""})
    SETTINGS.append({"key": _key + "_close", "label": _label + " closes",
                     "type": "time", "default": "17:00" if _weekday else "",
                     "help": "Leave both blank if closed"})
