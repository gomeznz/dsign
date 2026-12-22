#!/usr/bin/env python3
"""dsign - in-house digital signage server.

One process serves three things:
  /        the full-screen player (what the Pi's browser shows on the TV)
  /admin   the admin page (playlist, plug-ins, settings)
  /api/... JSON used by both

Everything is configured from the admin page and stored in data/signage.db.
"""
import datetime
import importlib.util
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import traceback
from functools import wraps

import jinja2
from markupsafe import escape
from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
MEDIA = os.path.join(DATA, "media")
DB_PATH = os.path.join(DATA, "signage.db")
PLUGIN_DIR = os.path.join(BASE, "plugins")
BOOT_ID = str(int(time.time()))  # the player reloads itself when this changes

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}
VIDEO_EXT = {".mp4", ".webm", ".m4v", ".mov"}
ZONES = ("top", "bottom")
DEFAULT_SETTINGS = {
    "screen_name": "dsign",
    "default_duration": "10",
    "transition": "fade",
    "video_sound": "0",
    "bar_bg": "#10161f",
    "bar_fg": "#ffffff",
    "bar_gradient": "0",
    "bar_bg2": "#0b63ce",
    "bar_dir": "right",
}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

os.makedirs(MEDIA, exist_ok=True)


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
def db():
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def q(sql, args=(), one=False):
    with db() as con:
        cur = con.execute(sql, args)
        rows = cur.fetchall()
        last = cur.lastrowid
    con.close()
    if sql.lstrip().upper().startswith("INSERT"):
        return last
    return (rows[0] if rows else None) if one else rows


def init_db():
    with db() as con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS items(
            id INTEGER PRIMARY KEY, kind TEXT, title TEXT, source TEXT,
            duration INTEGER, enabled INTEGER DEFAULT 1, position INTEGER,
            days TEXT DEFAULT '0123456', time_from TEXT DEFAULT '',
            time_to TEXT DEFAULT '', date_from TEXT DEFAULT '',
            date_to TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS plugin_settings(
            plugin TEXT, key TEXT, value TEXT, PRIMARY KEY(plugin, key));
        CREATE TABLE IF NOT EXISTS plugin_state(
            plugin TEXT PRIMARY KEY, zone TEXT DEFAULT '', data TEXT,
            fetched_at REAL DEFAULT 0, error TEXT DEFAULT '',
            refresh INTEGER DEFAULT 0);
        """)


def get_setting(key, default=None):
    row = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    if row:
        return row["value"]
    return DEFAULT_SETTINGS.get(key, default)


def set_setting(key, value):
    q("INSERT INTO settings(key,value) VALUES(?,?) "
      "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


init_db()
if not get_setting("secret_key"):
    set_setting("secret_key", secrets.token_hex(32))

app = Flask(__name__)
app.secret_key = get_setting("secret_key")
app.config.update(MAX_CONTENT_LENGTH=4 * 1024 ** 3,
                  SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_HTTPONLY=True,
                  PERMANENT_SESSION_LIFETIME=datetime.timedelta(days=30))


# --------------------------------------------------------------------------
# Plug-ins
# --------------------------------------------------------------------------
class Plugin:
    def __init__(self, pid, path):
        self.id = pid
        self.path = path
        spec = importlib.util.spec_from_file_location(
            "signage_plugin_" + pid, os.path.join(path, "plugin.py"))
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.name = getattr(self.mod, "NAME", pid)
        self.description = getattr(self.mod, "DESCRIPTION", "")
        self.interval = int(getattr(self.mod, "INTERVAL", 600))
        self.fields = list(getattr(self.mod, "SETTINGS", []))
        self.fetch = getattr(self.mod, "fetch", None)
        self.active_fn = getattr(self.mod, "active", None)
        self.views = [v for v in ("slide", "widget")
                      if os.path.exists(os.path.join(path, v + ".html"))]
        self.env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(path), autoescape=True)

    def settings(self):
        vals = {f["key"]: f.get("default", "") for f in self.fields}
        for row in q("SELECT key,value FROM plugin_settings WHERE plugin=?",
                     (self.id,)):
            if row["key"] in vals:
                vals[row["key"]] = row["value"]
        return vals

    def is_active(self):
        """False when the plug-in says it has nothing to show right now
        (its optional active(settings, data) function); the player then
        skips its slide and leaves it out of the bars."""
        if not self.active_fn:
            return True
        try:
            st = self.state()
            data = json.loads(st["data"]) if st["data"] else None
            return bool(self.active_fn(self.settings(), data))
        except Exception:
            traceback.print_exc()
            return True

    def colours(self):
        """Custom (background, text) colours set in the admin page, or None."""
        rows = {r["key"]: r["value"] for r in q(
            "SELECT key,value FROM plugin_settings WHERE plugin=? "
            "AND key IN ('_bg','_fg')", (self.id,))}
        bg, fg = rows.get("_bg", ""), rows.get("_fg", "")
        return (bg, fg) if HEX.match(bg) and HEX.match(fg) else None

    def style(self):
        c = self.colours()
        return "background:%s;color:%s;" % c if c else ""

    def state(self):
        row = q("SELECT * FROM plugin_state WHERE plugin=?", (self.id,),
                one=True)
        if not row:
            q("INSERT INTO plugin_state(plugin) VALUES(?)", (self.id,))
            row = q("SELECT * FROM plugin_state WHERE plugin=?", (self.id,),
                    one=True)
        return row

    def render(self, view):
        if view not in self.views:
            return ""
        st = self.state()
        data = json.loads(st["data"]) if st["data"] else None
        try:
            return self.env.get_template(view + ".html").render(
                data=data, settings=self.settings(), error=st["error"],
                fetched_at=st["fetched_at"], view=view, plugin=self.mod,
                now=datetime.datetime.now())
        except Exception as e:  # a broken template must not break the sign
            traceback.print_exc()
            return '<div class="plugin-error">%s: %s</div>' % (
                escape(self.name), type(e).__name__)


PLUGINS = {}


def load_plugins():
    for pid in sorted(os.listdir(PLUGIN_DIR)):
        path = os.path.join(PLUGIN_DIR, pid)
        if not os.path.isfile(os.path.join(path, "plugin.py")):
            continue
        try:
            PLUGINS[pid] = Plugin(pid, path)
            PLUGINS[pid].state()
        except Exception:
            print("Plug-in '%s' failed to load:" % pid)
            traceback.print_exc()


def plugin_in_use(pid):
    if PLUGINS[pid].state()["zone"]:
        return True
    return bool(q("SELECT 1 FROM items WHERE kind='plugin' AND source=? "
                  "AND enabled=1 LIMIT 1", (pid,)))


def fetch_loop():
    """Background thread: refresh each in-use plug-in on its own interval.
    On failure the previous data is kept, so the sign shows the last good
    result rather than an error."""
    while True:
        for pid, p in list(PLUGINS.items()):
            try:
                if not p.fetch or not plugin_in_use(pid):
                    continue
                st = p.state()
                due = time.time() - (st["fetched_at"] or 0) >= p.interval
                if not (due or st["refresh"]):
                    continue
                try:
                    data = p.fetch(p.settings())
                    q("UPDATE plugin_state SET data=?, fetched_at=?, error='',"
                      " refresh=0 WHERE plugin=?",
                      (json.dumps(data), time.time(), pid))
                except Exception as e:
                    # retry in a minute rather than waiting a full interval
                    q("UPDATE plugin_state SET error=?, refresh=0, "
                      "fetched_at=? WHERE plugin=?",
                      ("%s: %s" % (type(e).__name__, e),
                       time.time() - p.interval + 60, pid))
            except Exception:
                traceback.print_exc()
        time.sleep(5)


load_plugins()
threading.Thread(target=fetch_loop, daemon=True).start()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def is_active(item, now):
    if not item["enabled"]:
        return False
    if str(now.weekday()) not in (item["days"] or "0123456"):
        return False
    today = now.date().isoformat()
    if item["date_from"] and today < item["date_from"]:
        return False
    if item["date_to"] and today > item["date_to"]:
        return False
    tf, tt = item["time_from"], item["time_to"]
    if tf and tt and tf != tt:
        t = now.strftime("%H:%M")
        if tf < tt:
            return tf <= t < tt
        return t >= tf or t < tt  # overnight window, e.g. 22:00 to 06:00
    return True


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("auth"):
            if request.path.startswith("/api/"):
                return jsonify(error="Not signed in"), 401
            return redirect(url_for("login"))
        # Admin API calls must carry this header; browsers will not send it
        # cross-site, which blocks request forgery from other web pages.
        if request.path.startswith("/api/") and request.method != "GET" \
                and request.headers.get("X-Requested-With") != "signage":
            return jsonify(error="Bad request"), 400
        return f(*a, **kw)
    return wrapper


def item_dict(r):
    d = dict(r)
    if d["kind"] in ("image", "video"):
        d["url"] = "/media/" + d["source"]
    elif d["kind"] == "plugin":
        p = PLUGINS.get(d["source"])
        d["plugin_name"] = p.name if p else d["source"] + " (missing)"
    return d


# --------------------------------------------------------------------------
# Player
# --------------------------------------------------------------------------
@app.route("/")
def player():
    return render_template("player.html")


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/media/<path:name>")
def media(name):
    return send_from_directory(MEDIA, name, conditional=True)


@app.route("/api/player")
def api_player():
    now = datetime.datetime.now()
    items = [item_dict(r) for r in q("SELECT * FROM items ORDER BY position, id")
             if is_active(r, now)
             and (r["kind"] != "plugin" or (r["source"] in PLUGINS
                  and PLUGINS[r["source"]].is_active()))]
    zones = {z: [] for z in ZONES}
    for pid, p in PLUGINS.items():
        z = p.state()["zone"]
        if z in zones and "widget" in p.views and p.is_active():
            zones[z].append(pid)
    return jsonify(
        boot=BOOT_ID, items=items, zones=zones,
        screen_name=get_setting("screen_name"),
        transition=get_setting("transition"),
        video_sound=get_setting("video_sound") == "1",
        bar_bg=get_setting("bar_bg"), bar_fg=get_setting("bar_fg"),
        bar_gradient=get_setting("bar_gradient") == "1",
        bar_bg2=get_setting("bar_bg2"), bar_dir=get_setting("bar_dir"),
        )


@app.route("/api/plugin/<pid>/<view>")
def api_plugin(pid, view):
    if pid not in PLUGINS or view not in ("slide", "widget"):
        abort(404)
    p = PLUGINS[pid]
    html = p.render(view)
    if view == "slide":
        html = '<div class="plugin-slide" style="height:100%%;%s">%s</div>' % (
            p.style(), html)
    return jsonify(html=html)


@app.route("/api/zone/<zone>")
def api_zone(zone):
    if zone not in ZONES:
        abort(404)
    parts = []
    for pid, p in PLUGINS.items():
        if p.state()["zone"] == zone and "widget" in p.views \
                and p.is_active():
            parts.append('<div class="widget widget-%s" style="%s">%s</div>'
                         % (pid, p.style(), p.render("widget")))
    return jsonify(html="".join(parts))


# --------------------------------------------------------------------------
# Sign-in
# --------------------------------------------------------------------------
@app.route("/setup", methods=["GET", "POST"])
def setup():
    if get_setting("password_hash"):
        return redirect(url_for("login"))
    error = ""
    if request.method == "POST":
        pw = request.form.get("password", "")
        if len(pw) < 8:
            error = "Use at least 8 characters."
        elif pw != request.form.get("confirm", ""):
            error = "The two passwords don't match."
        else:
            set_setting("password_hash", generate_password_hash(pw))
            session["auth"] = True
            session.permanent = True
            return redirect(url_for("admin"))
    return render_template("login.html", mode="setup", error=error)


_fails = {}


@app.route("/login", methods=["GET", "POST"])
def login():
    if not get_setting("password_hash"):
        return redirect(url_for("setup"))
    error = ""
    if request.method == "POST":
        ip = request.remote_addr
        count, since = _fails.get(ip, (0, 0))
        if count >= 5 and time.time() - since < 60:
            error = "Too many attempts. Wait a minute and try again."
        elif check_password_hash(get_setting("password_hash"),
                                 request.form.get("password", "")):
            _fails.pop(ip, None)
            session["auth"] = True
            session.permanent = True
            return redirect(url_for("admin"))
        else:
            _fails[ip] = (count + 1 if time.time() - since < 60 else 1,
                          time.time())
            error = "Wrong password."
    return render_template("login.html", mode="login", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
@app.route("/admin")
@login_required
def admin():
    return render_template("admin.html")


@app.route("/preview/<pid>")
@login_required
def preview(pid):
    """Show one plug-in straight away, whether or not it is on the screen."""
    if pid not in PLUGINS:
        abort(404)
    p = PLUGINS[pid]
    st = p.state()
    # Plug-ins that are not on the screen are not refreshed in the background,
    # so fetch now if there is no recent data to preview.
    if p.fetch and time.time() - (st["fetched_at"] or 0) >= p.interval:
        try:
            data = p.fetch(p.settings())
            q("UPDATE plugin_state SET data=?, fetched_at=?, error='' "
              "WHERE plugin=?", (json.dumps(data), time.time(), pid))
        except Exception as e:
            q("UPDATE plugin_state SET error=? WHERE plugin=?",
              ("%s: %s" % (type(e).__name__, e), pid))
    gradient = get_setting("bar_gradient") == "1"
    bar_bg = ("linear-gradient(to %s, %s, %s)" % (
        get_setting("bar_dir"), get_setting("bar_bg"), get_setting("bar_bg2"))
        if gradient else get_setting("bar_bg"))
    return render_template(
        "preview.html", p=p, style=p.style(), bar_bg=bar_bg,
        bar_fg=get_setting("bar_fg"), hidden=not p.is_active(),
        error=p.state()["error"],
        slide=p.render("slide") if "slide" in p.views else "",
        widget=p.render("widget") if "widget" in p.views else "")


@app.route("/api/admin/state")
@login_required
def admin_state():
    now = datetime.datetime.now()
    items = []
    for r in q("SELECT * FROM items ORDER BY position, id"):
        d = item_dict(r)
        d["active_now"] = is_active(r, now)
        items.append(d)
    plugins = []
    for pid, p in PLUGINS.items():
        st = p.state()
        col = p.colours()
        plugins.append(dict(
            colours=dict(custom=bool(col), bg=col[0] if col else "#0b1017",
                         fg=col[1] if col else "#ffffff"),
            id=pid, name=p.name, description=p.description, views=p.views,
            fields=p.fields, values=p.settings(), zone=st["zone"],
            fetched_at=st["fetched_at"], error=st["error"],
            has_fetch=bool(p.fetch), in_use=plugin_in_use(pid)))
    return jsonify(
        items=items, plugins=plugins,
        settings={k: get_setting(k) for k in DEFAULT_SETTINGS},
        server_time=now.strftime("%a %d %b %Y, %H:%M"))


def next_position():
    row = q("SELECT COALESCE(MAX(position),0)+1 AS p FROM items", one=True)
    return row["p"]


@app.route("/api/admin/upload", methods=["POST"])
@login_required
def admin_upload():
    added, skipped = 0, []
    for f in request.files.getlist("files"):
        name = secure_filename(f.filename or "")
        ext = os.path.splitext(name)[1].lower()
        kind = ("image" if ext in IMAGE_EXT else
                "video" if ext in VIDEO_EXT else None)
        if not name or not kind:
            skipped.append(f.filename)
            continue
        stored = "%s-%s" % (secrets.token_hex(4), name)
        f.save(os.path.join(MEDIA, stored))
        q("INSERT INTO items(kind,title,source,duration,position) "
          "VALUES(?,?,?,?,?)",
          (kind, os.path.splitext(f.filename)[0], stored,
           int(get_setting("default_duration")), next_position()))
        added += 1
    return jsonify(added=added, skipped=skipped)


@app.route("/api/admin/items", methods=["POST"])
@login_required
def admin_add_item():
    j = request.get_json(force=True)
    kind = j.get("kind")
    source = (j.get("source") or "").strip()
    if kind == "web":
        if not source.lower().startswith(("http://", "https://")):
            return jsonify(error="The address must start with http:// "
                                 "or https://"), 400
        title = j.get("title") or source
        duration = 30
    elif kind == "plugin":
        if source not in PLUGINS or "slide" not in PLUGINS[source].views:
            return jsonify(error="Unknown plug-in"), 400
        title = PLUGINS[source].name
        duration = 15
        q("UPDATE plugin_state SET refresh=1 WHERE plugin=?", (source,))
    else:
        return jsonify(error="Unknown item type"), 400
    q("INSERT INTO items(kind,title,source,duration,position) "
      "VALUES(?,?,?,?,?)", (kind, title, source, duration, next_position()))
    return jsonify(ok=True)


EDITABLE = ("title", "duration", "enabled", "days", "time_from", "time_to",
            "date_from", "date_to", "source")


@app.route("/api/admin/items/<int:iid>", methods=["PATCH", "DELETE"])
@login_required
def admin_item(iid):
    row = q("SELECT * FROM items WHERE id=?", (iid,), one=True)
    if not row:
        abort(404)
    if request.method == "DELETE":
        q("DELETE FROM items WHERE id=?", (iid,))
        if row["kind"] in ("image", "video"):
            try:
                os.remove(os.path.join(MEDIA, row["source"]))
            except OSError:
                pass
        return jsonify(ok=True)
    j = request.get_json(force=True)
    for k, v in j.items():
        if k not in EDITABLE:
            continue
        if k == "source" and row["kind"] != "web":
            continue
        if k == "duration":
            v = max(2, min(86400, int(v or 10)))
        if k == "enabled":
            v = 1 if v else 0
        q("UPDATE items SET %s=? WHERE id=?" % k, (v, iid))
    return jsonify(ok=True)


@app.route("/api/admin/order", methods=["POST"])
@login_required
def admin_order():
    for pos, iid in enumerate(request.get_json(force=True).get("ids", [])):
        q("UPDATE items SET position=? WHERE id=?", (pos, int(iid)))
    return jsonify(ok=True)


@app.route("/api/admin/plugins/<pid>", methods=["POST"])
@login_required
def admin_plugin(pid):
    if pid not in PLUGINS:
        abort(404)
    p = PLUGINS[pid]
    j = request.get_json(force=True)
    zone = j.get("zone", "")
    if zone not in ("",) + ZONES:
        zone = ""
    keys = {f["key"] for f in p.fields if f.get("type") != "image"}
    for k, v in (j.get("settings") or {}).items():
        if k in keys:
            q("INSERT INTO plugin_settings(plugin,key,value) VALUES(?,?,?) "
              "ON CONFLICT(plugin,key) DO UPDATE SET value=excluded.value",
              (pid, k, str(v)))
    col = j.get("colours")
    if col is not None:
        q("DELETE FROM plugin_settings WHERE plugin=? AND key IN ('_bg','_fg')",
          (pid,))
        if col.get("custom") and HEX.match(str(col.get("bg", ""))) \
                and HEX.match(str(col.get("fg", ""))):
            for k, v in (("_bg", col["bg"]), ("_fg", col["fg"])):
                q("INSERT INTO plugin_settings(plugin,key,value) "
                  "VALUES(?,?,?)", (pid, k, v))
    p.state()
    q("UPDATE plugin_state SET zone=?, refresh=1 WHERE plugin=?", (zone, pid))
    return jsonify(ok=True)


@app.route("/api/admin/plugins/<pid>/image/<key>", methods=["POST", "DELETE"])
@login_required
def admin_plugin_image(pid, key):
    """Upload or remove the picture for an "image" type plug-in setting."""
    if pid not in PLUGINS or key not in {
            f["key"] for f in PLUGINS[pid].fields if f.get("type") == "image"}:
        abort(404)
    old = q("SELECT value FROM plugin_settings WHERE plugin=? AND key=?",
            (pid, key), one=True)
    stored = ""
    if request.method == "POST":
        f = request.files.get("file")
        name = secure_filename(f.filename or "") if f else ""
        ext = os.path.splitext(name)[1].lower()
        if ext not in IMAGE_EXT:
            return jsonify(error="That file is not an image."), 400
        stored = "plugin-%s-%s-%s%s" % (pid, key, secrets.token_hex(4), ext)
        f.save(os.path.join(MEDIA, stored))
    if old and old["value"]:
        try:
            os.remove(os.path.join(MEDIA, os.path.basename(old["value"])))
        except OSError:
            pass
    q("INSERT INTO plugin_settings(plugin,key,value) VALUES(?,?,?) "
      "ON CONFLICT(plugin,key) DO UPDATE SET value=excluded.value",
      (pid, key, stored))
    return jsonify(ok=True, value=stored)


@app.route("/api/admin/settings", methods=["POST"])
@login_required
def admin_settings():
    j = request.get_json(force=True)
    for k in DEFAULT_SETTINGS:
        if k in j:
            v = j[k]
            if k == "default_duration":
                v = max(2, min(3600, int(v or 10)))
            if k in ("bar_bg", "bar_fg", "bar_bg2") and not HEX.match(str(v)):
                continue
            if k == "bar_dir" and v not in ("right", "bottom"):
                continue
            if k == "bar_gradient":
                v = "1" if str(v) == "1" else "0"
            set_setting(k, v)
    return jsonify(ok=True)


@app.route("/api/admin/password", methods=["POST"])
@login_required
def admin_password():
    j = request.get_json(force=True)
    if not check_password_hash(get_setting("password_hash"),
                               j.get("current", "")):
        return jsonify(error="The current password is wrong."), 400
    if len(j.get("new", "")) < 8:
        return jsonify(error="Use at least 8 characters."), 400
    set_setting("password_hash", generate_password_hash(j["new"]))
    return jsonify(ok=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    try:
        from waitress import serve
        print("dsign on port %d" % port)
        serve(app, host="0.0.0.0", port=port, threads=8,
              max_request_body_size=4 * 1024 ** 3)
    except ImportError:
        app.run(host="0.0.0.0", port=port, threaded=True)
