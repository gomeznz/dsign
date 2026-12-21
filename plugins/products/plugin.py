"""Products and services - one card per appearance, with a picture and text.

Each time the slide comes round in the playlist it shows the next product.
"""
NAME = "Products and services"
DESCRIPTION = ("A showcase card with a picture and a few lines. Each time the "
               "slide comes round it shows the next product.")
SLOTS = 6
_DEFAULTS = [
    ("OverVolt", "Lightning protection for DC sites."),
    ("FireMesh", "Wireless fire and medical-assist callpoint and alert system."),
    ("X-Detech", "Passive intermodulation (PIM) detector."),
    ("CSB Repeater & Link Interface Board", ""),
]
SETTINGS = [{"key": "heading", "label": "Small heading above each card",
             "type": "text", "default": "Our products"}]
for _n in range(1, SLOTS + 1):
    _name, _text = _DEFAULTS[_n - 1] if _n <= len(_DEFAULTS) else ("", "")
    SETTINGS += [
        {"key": "p%d_name" % _n, "label": "Product %d: name" % _n,
         "type": "text", "default": _name, "newline": True},
        {"key": "p%d_image" % _n, "label": "Picture", "type": "image",
         "default": ""},
        {"key": "p%d_text" % _n, "label": "Product %d: description" % _n,
         "type": "textarea", "default": _text},
    ]


def cards(settings):
    out = []
    for n in range(1, SLOTS + 1):
        name = settings["p%d_name" % n].strip()
        if name:
            out.append({"name": name, "text": settings["p%d_text" % n].strip(),
                        "image": settings["p%d_image" % n]})
    return out


def active(settings, data):
    return bool(cards(settings))
