# dsign

In-house digital signage for a Raspberry Pi and an HDMI screen. The Pi runs a
small server and shows the player full-screen; you manage everything from the
admin page on another computer or phone. All settings live in the admin page.

## Install on the Pi

1. Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager. In its
   settings, set the hostname (`signage`), a user, the timezone, enable SSH,
   and add Wi-Fi if you are not using Ethernet.
2. Copy this folder to the Pi, for example from your computer:
   `scp -r dsign <user>@signage.local:~/`
3. On the Pi (over SSH):
   ```
   cd ~/dsign
   chmod +x install.sh
   ./install.sh
   sudo reboot
   ```
4. The screen shows a welcome page with the admin address. Open it, choose an
   admin password, and start adding content.

## Using it

- **Playlist:** upload images and video, add web pages, add plug-in slides.
  Drag to reorder. Each item can have a schedule (days, daily time window,
  first and last date).
- **Plug-ins:** each one can sit in the top or bottom bar, be a full-screen
  slide in the playlist, or both.
- **Settings:** screen name, default image time, fade or cut, video sound,
  admin password.

- **Status:** a live mirror of the screen, health figures for the Pi, email
  alerts, and backup/restore.

Changes reach the screen within about 20 seconds. Media and the database are
in the `data` folder; copy that folder to back the sign up.

Notes:
- Some websites refuse to be shown inside another page. If a web page item
  shows blank, that site blocks embedding.
- On a Pi 3B, keep video to 1080p H.264 (.mp4) or smaller.
- Keep the sign on your own network. Don't forward its port to the internet.

Monitoring from outside: `http://<the Pi>/health` answers 200 with
`{"ok": true}` when all is well and 503 when there is a problem. Point an
uptime monitor at it to hear about the one thing the Pi cannot report itself:
being switched off or off the network.

The mail password for alerts is stored in the database on the Pi (and so in
backups), not encrypted. Use a mailbox or app password made for the sign.

Useful commands on the Pi:
```
sudo systemctl restart dsign    # restart the server (after adding a plug-in)
journalctl -u dsign -f          # watch the server log
```

## Writing a plug-in

Make a folder in `plugins/`, e.g. `plugins/tides/`, containing:

**plugin.py**
```python
NAME = "Tides"
DESCRIPTION = "High and low tide times."
INTERVAL = 3600          # seconds between fetches

# The admin page builds the settings form from this list.
# Types: text, number, time ("HH:MM"), date ("YYYY-MM-DD"), image (an
# uploaded picture; the value is a file name under /media/), select (with
# options), textarea,
# checkbox ("1"/"0"). Add "newline": True to start a field on a new row.
SETTINGS = [
    {"key": "port", "label": "Port", "type": "text", "default": "Bluff"},
]

def fetch(settings):
    # Get the data and return anything JSON can store (dict, list, str...).
    # Runs in the background. If it raises, the sign keeps the last good data
    # and the admin page shows the error.
    return {"next_high": "14:32"}
```
`fetch` is optional; leave it out for plug-ins that need no data (see `clock`).

Two more optional pieces in `plugin.py`:

- `active(settings, data)`: return `False` when there is nothing worth
  showing. The player then skips the slide and drops the plug-in from the
  bars until it returns `True` again (see `notices`, `warnings`, `roads`).
- Any other function: templates can call it as `plugin.name(...)` (see
  `notices`, which builds its list with `plugin.current(settings)`).

**slide.html** (full-screen slide) and/or **widget.html** (bar item)

These are Jinja templates. They receive `data` (what `fetch` returned, or
`None` before the first fetch), `settings`, and `error`.
```html
<div class="tides-s">Next high tide at {{ settings.port }}: {{ data.next_high }}</div>
<style>.tides-s { font-size: 8vh; padding: 10vh; }</style>
```
Templates also get `now` (the Pi's date and time). On the screen, `qrcode()`
is available for drawing QR codes (see `plugins/qrcode`).

Prefix CSS classes with the plug-in name so plug-ins don't clash, and size
things in `vh`/`vw` so they scale to the screen. A `<script>` in a template
runs on the screen; see `plugins/clock` for the pattern.

Restart the server and the plug-in appears in the admin page.
