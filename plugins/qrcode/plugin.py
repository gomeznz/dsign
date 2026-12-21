"""QR code - a slide with a code that takes a phone to a web address."""
NAME = "QR code"
DESCRIPTION = "A scannable code linking to your website or any other address."
SETTINGS = [
    {"key": "heading", "label": "Heading", "type": "text",
     "default": "Scan to visit our website"},
    {"key": "url", "label": "Address the code opens", "type": "text",
     "default": "https://www.asiltd.co.nz"},
    {"key": "caption", "label": "Text under the heading (optional)",
     "type": "text", "default": "www.asiltd.co.nz"},
]


def active(settings, data):
    return bool(settings["url"].strip())
