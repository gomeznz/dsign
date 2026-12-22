// dsign admin page
(function () {
  var state = null, openSched = {};
  var DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  var $ = function (id) { return document.getElementById(id); };

  function api(method, url, body, isForm) {
    var opts = { method: method, headers: { "X-Requested-With": "signage" } };
    if (body && isForm) opts.body = body;
    else if (body) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    return fetch(url, opts).then(function (r) {
      if (r.status === 401) { location.href = "/login"; throw new Error("Signed out"); }
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Something went wrong"); return j; });
    });
  }

  function toast(msg, bad) {
    var t = $("toast");
    t.textContent = msg; t.className = "show" + (bad ? " bad" : "");
    clearTimeout(toast.t); toast.t = setTimeout(function () { t.className = ""; }, 2600);
  }
  function fail(e) { toast(e.message, true); }

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] === true) n.setAttribute(k, "");
      else if (attrs[k] !== false && attrs[k] != null) n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }

  function load() {
    return api("GET", "/api/admin/state").then(function (s) { state = s; render(); }).catch(fail);
  }

  // ---------------------------------------------------------------- playlist
  function scheduleText(it) {
    var parts = [];
    if (it.days && it.days.length < 7) parts.push(it.days.split("").map(function (d) { return DAYS[+d]; }).join(" "));
    if (it.time_from && it.time_to) parts.push(it.time_from + " to " + it.time_to);
    if (it.date_from) parts.push("from " + it.date_from);
    if (it.date_to) parts.push("until " + it.date_to);
    return parts.join(", ");
  }

  function patch(id, body) { return api("PATCH", "/api/admin/items/" + id, body).then(load).catch(fail); }

  function renderItems() {
    var box = $("items"); box.innerHTML = "";
    $("no-items").hidden = state.items.length > 0;
    state.items.forEach(function (it) {
      var thumb = el("div", { class: "thumb" });
      if (it.kind === "image") thumb.appendChild(el("img", { src: it.url, loading: "lazy" }));
      else if (it.kind === "video") thumb.appendChild(el("video", { src: it.url + "#t=1", preload: "metadata", muted: true }));
      else thumb.textContent = it.kind === "web" ? "Web page" : "Plug-in";

      var sched = scheduleText(it);
      var sub = el("div", { class: "sub" }, [
        el("span", { class: "badge", text: { image: "Image", video: "Video", web: "Web page", plugin: "Plug-in" }[it.kind] }),
        sched ? el("span", { class: "badge sched", text: sched }) : null,
        it.enabled && !it.active_now ? el("span", { class: "badge sched", text: "Not showing right now" }) : null,
        it.kind === "web" ? it.source : ""
      ]);
      var title = el("input", { type: "text", value: it.title, "aria-label": "Title",
        onchange: function () { patch(it.id, { title: this.value }); } });

      var dur = it.kind === "video"
        ? el("div", { class: "dur", text: "Plays to the end" })
        : el("label", { class: "dur" }, ["Seconds", el("input", { type: "number", min: 2, value: it.duration,
            onchange: function () { patch(it.id, { duration: this.value }); } })]);

      var row = el("div", { class: "row" }, [
        el("span", { class: "handle", title: "Drag to reorder", text: "⠿" }),
        thumb,
        el("div", { class: "title" }, [title, sub]),
        dur,
        el("button", { class: "small", text: "Schedule", onclick: function () { openSched[it.id] = !openSched[it.id]; render(); } }),
        el("button", { class: "small", text: it.enabled ? "Hide" : "Show", onclick: function () { patch(it.id, { enabled: !it.enabled }); } }),
        el("button", { class: "small danger", text: "Delete", onclick: function () {
          if (confirm('Delete "' + it.title + '"? This cannot be undone.'))
            api("DELETE", "/api/admin/items/" + it.id).then(load).catch(fail);
        } })
      ]);
      var card = el("div", { class: "item" + (it.enabled ? "" : " off"), "data-id": it.id }, [row]);
      if (openSched[it.id]) card.appendChild(schedPanel(it));
      dragify(card, row.querySelector(".handle"));
      box.appendChild(card);
    });
  }

  function schedPanel(it) {
    var days = el("div", { class: "days" });
    DAYS.forEach(function (name, i) {
      days.appendChild(el("label", {}, [el("input", { type: "checkbox", checked: (it.days || "0123456").indexOf(String(i)) >= 0,
        onchange: function () {
          var v = Array.prototype.map.call(days.querySelectorAll("input"), function (c, n) { return c.checked ? n : ""; }).join("");
          if (!v) { this.checked = true; toast("Pick at least one day, or use Hide.", true); return; }
          patch(it.id, { days: v });
        } }), name]));
    });
    function field(label, type, key) {
      return el("label", {}, [label, el("input", { type: type, value: it[key] || "",
        onchange: function () { var b = {}; b[key] = this.value; patch(it.id, b); } })]);
    }
    return el("div", { class: "sched-panel" }, [
      days,
      field("Show from (time)", "time", "time_from"), field("Until (time)", "time", "time_to"),
      field("First day", "date", "date_from"), field("Last day", "date", "date_to"),
      el("div", { class: "help", text: "Leave times and dates blank to show all day, every day. Set both times for a daily window." })
    ]);
  }

  var dragged = null;
  function dragify(card, handle) {
    handle.addEventListener("mousedown", function () { card.draggable = true; });
    handle.addEventListener("touchstart", function () { card.draggable = true; }, { passive: true });
    card.addEventListener("dragstart", function (e) { dragged = card; card.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; });
    card.addEventListener("dragend", function () {
      card.draggable = false; card.classList.remove("dragging");
      document.querySelectorAll(".item.over").forEach(function (n) { n.classList.remove("over"); });
      dragged = null;
    });
    card.addEventListener("dragover", function (e) { if (dragged && dragged !== card) { e.preventDefault(); card.classList.add("over"); } });
    card.addEventListener("dragleave", function () { card.classList.remove("over"); });
    card.addEventListener("drop", function (e) {
      e.preventDefault();
      if (!dragged || dragged === card) return;
      card.parentNode.insertBefore(dragged, card);
      var ids = Array.prototype.map.call($("items").children, function (n) { return +n.dataset.id; });
      api("POST", "/api/admin/order", { ids: ids }).then(load).catch(fail);
    });
  }

  // ---------------------------------------------------------------- plug-ins
  function ago(ts) {
    if (!ts) return "";
    var m = Math.round((Date.now() / 1000 - ts) / 60);
    return m < 1 ? "just now" : m < 60 ? m + " min ago" : Math.round(m / 60) + " h ago";
  }

  function renderPlugins() {
    var sel = $("sel-plugin");
    sel.innerHTML = '<option value="">Add plug-in slide…</option>';
    var box = $("plugins"); box.innerHTML = "";
    var nav = $("plugin-nav"); nav.innerHTML = "";
    state.plugins.slice().sort(function (x, y) { return x.name.localeCompare(y.name); }).forEach(function (p) {
      var dot = p.has_fetch && p.in_use && p.error ? "bad" : p.in_use ? "on" : "";
      nav.appendChild(el("a", { href: "#plugin-" + p.id, title: dot === "bad" ? "Problem fetching data" : dot === "on" ? "On the screen" : "Not in use",
        onclick: function (e) {
          e.preventDefault();
          var card = document.getElementById("plugin-" + p.id);
          card.scrollIntoView({ behavior: "smooth", block: "start" });
          card.classList.add("flash"); setTimeout(function () { card.classList.remove("flash"); }, 1200);
        } }, [el("span", { class: "dot " + dot }), p.name]));
      if (p.views.indexOf("slide") >= 0) sel.appendChild(el("option", { value: p.id, text: p.name }));

      var status = null;
      if (p.has_fetch) {
        if (!p.in_use) status = el("span", { class: "status muted", text: "Not in use" });
        else if (p.error) status = el("span", { class: "status bad", text: "Problem: " + p.error });
        else if (p.fetched_at) status = el("span", { class: "status ok", text: "Updated " + ago(p.fetched_at) });
        else status = el("span", { class: "status muted", text: "Fetching…" });
      }
      var grid = el("div", { class: "grid" });
      var inputs = {};
      if (p.views.indexOf("widget") >= 0) {
        var z = el("select", {}, [["", "Don't show in a bar"], ["top", "Top bar"], ["bottom", "Bottom bar"]].map(function (o) {
          return el("option", { value: o[0], text: o[1], selected: p.zone === o[0] }); }));
        inputs.__zone = z;
        grid.appendChild(el("label", {}, ["Always on screen", z]));
      }
      p.fields.forEach(function (f) {
        if (f.newline) grid.appendChild(el("div", { class: "wide" }));
        var v = p.values[f.key], input;
        if (f.type === "select") input = el("select", {}, f.options.map(function (o) { return el("option", { value: o[0], text: o[1], selected: v === o[0] }); }));
        else if (f.type === "textarea") { input = el("textarea", {}); input.value = v; }
        else if (f.type === "checkbox") input = el("input", { type: "checkbox", checked: v === "1" });
        else if (f.type === "image") {
          input = el("div", { class: "imgfield" }, [
            v ? el("img", { src: "/media/" + v }) : el("span", { class: "muted", text: "No picture" }),
            el("button", { class: "small", text: v ? "Replace" : "Choose picture", onclick: function () { picker.click(); } }),
            v ? el("button", { class: "small danger", text: "Remove", onclick: function () {
              api("DELETE", "/api/admin/plugins/" + p.id + "/image/" + f.key).then(load).catch(fail); } }) : null
          ]);
          var picker = el("input", { type: "file", accept: "image/*", hidden: true, onchange: function () {
            if (!this.files.length) return;
            var fd = new FormData(); fd.append("file", this.files[0]);
            api("POST", "/api/admin/plugins/" + p.id + "/image/" + f.key, fd, true)
              .then(function () { toast("Picture saved."); load(); }).catch(fail);
          } });
          input.appendChild(picker);
        }
        else input = el("input", { type: { number: "number", time: "time", date: "date" }[f.type] || "text", value: v });
        inputs[f.key] = input;
        var lab = f.type === "checkbox"
          ? el("label", { class: "check" }, [input, f.label])
          : el("label", { class: f.type === "textarea" ? "wide" : "" }, [f.label, input, f.help ? el("span", { class: "help", text: f.help }) : null]);
        grid.appendChild(lab);
      });
      var cBg = el("input", { type: "color", value: p.colours.bg, disabled: !p.colours.custom });
      var cFg = el("input", { type: "color", value: p.colours.fg, disabled: !p.colours.custom });
      var cOn = el("input", { type: "checkbox", checked: p.colours.custom,
        onchange: function () { cBg.disabled = cFg.disabled = !this.checked; } });
      grid.appendChild(el("label", { class: "check wide" }, [cOn, "Use custom colours for this plug-in"]));
      grid.appendChild(el("label", {}, ["Background colour", cBg]));
      grid.appendChild(el("label", {}, ["Text colour", cFg]));
      box.appendChild(el("div", { class: "card plugin", id: "plugin-" + p.id }, [
        el("h2", {}, [p.name, status]),
        el("p", { class: "muted", text: p.description }),
        grid,
        el("button", { text: "Preview", style: "float:right", onclick: function () { showPreview(p); } }),
        el("button", { class: "primary", text: "Save", onclick: function () {
          var settings = {};
          p.fields.forEach(function (f) { if (f.type === "image") return; var i = inputs[f.key]; settings[f.key] = f.type === "checkbox" ? (i.checked ? "1" : "0") : i.value; });
          api("POST", "/api/admin/plugins/" + p.id, { zone: inputs.__zone ? inputs.__zone.value : "", settings: settings,
            colours: { custom: cOn.checked, bg: cBg.value, fg: cFg.value } })
            .then(function () { toast("Saved. The screen updates within 30 seconds."); setTimeout(load, 2500); }).catch(fail);
        } })
      ]));
    });
  }

  function showPreview(p) {
    var url = "/preview/" + p.id;
    var close = function () { back.remove(); document.removeEventListener("keydown", onKey); };
    var onKey = function (e) { if (e.key === "Escape") close(); };
    var back = el("div", { class: "modal", onclick: function (e) { if (e.target === back) close(); } }, [
      el("div", { class: "modal-box" }, [
        el("div", { class: "modal-head" }, [
          el("b", { text: "Preview: " + p.name }),
          el("span", { class: "muted", text: "Shows the saved settings. Save first to see changes." }),
          el("span", { class: "spacer" }),
          el("a", { href: url, target: "_blank", text: "Open full size" }),
          el("button", { class: "small", text: "Close", onclick: close })
        ]),
        el("iframe", { src: url, title: "Preview of " + p.name })
      ])
    ]);
    document.addEventListener("keydown", onKey);
    document.body.appendChild(back);
  }

  // ---------------------------------------------------------------- settings
  function renderSettings() {
    $("set-name").value = state.settings.screen_name;
    $("set-duration").value = state.settings.default_duration;
    $("set-transition").value = state.settings.transition;
    $("set-sound").checked = state.settings.video_sound === "1";
    $("set-bar-bg").value = state.settings.bar_bg;
    $("set-bar-fg").value = state.settings.bar_fg;
    $("set-bar-gradient").checked = state.settings.bar_gradient === "1";
    $("set-bar-bg2").value = state.settings.bar_bg2;
    $("set-bar-dir").value = state.settings.bar_dir;
    $("set-bar-bg2").disabled = $("set-bar-dir").disabled = !$("set-bar-gradient").checked;
  }

  function render() {
    var active = document.activeElement, typing = active && /INPUT|TEXTAREA|SELECT/.test(active.tagName);
    $("clock").textContent = "Screen time: " + state.server_time;
    renderItems();
    if (!typing || !$("tab-plugins").contains(active)) renderPlugins();
    if (!typing || !$("tab-settings").contains(active)) renderSettings();
  }

  // ---------------------------------------------------------------- status
  var healthTimer = null, alertsLoaded = false;
  function size(b) { return b >= 1073741824 ? (b / 1073741824).toFixed(1) + " GB" : Math.round(b / 1048576) + " MB"; }
  function span(sec) {
    var d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60);
    return d ? d + " d " + h + " h" : h ? h + " h " + m + " min" : m + " min";
  }
  function stat(k, v, s, cls) { return el("div", { class: "stat " + (cls || "") }, [el("div", { class: "k", text: k }), el("div", { class: "v", text: v }), el("div", { class: "s", text: s || "" })]); }

  function statusTab(on) {
    clearInterval(healthTimer);
    $("live-box").innerHTML = "";
    if (!on) return;
    $("live-box").appendChild(el("iframe", { src: "/?mirror=1", title: "Live view of the screen" }));
    loadHealth();
    healthTimer = setInterval(loadHealth, 10000);
  }

  function loadHealth() {
    api("GET", "/api/admin/health").then(function (r) {
      var h = r.health, s = h.screen, box = $("health"); box.innerHTML = "";
      $("live-state").textContent = s.online ? "Screen responding" : "Screen not responding";
      $("live-state").className = "status " + (s.online ? "ok" : "bad");
      box.appendChild(stat("Screen", s.online ? "Responding" : "Not responding",
        s.online ? (s.title ? "Showing: " + s.title : "Nothing in the playlist right now") + (s.w ? " · " + s.w + "×" + s.h : "")
                 : (s.seen_ago === null ? "No check-in since the server started" : "Last check-in " + span(s.seen_ago) + " ago"), s.online ? "" : "bad"));
      if (h.temp !== null) box.appendChild(stat("Pi temperature", h.temp.toFixed(0) + " °C", h.temp >= 80 ? "Too hot: it will slow down" : h.temp >= 70 ? "Warm" : "Normal", h.temp >= 80 ? "bad" : h.temp >= 70 ? "warn" : ""));
      if (h.throttled !== null) {
        var now = h.throttled & 0x1, past = h.throttled & 0x10000;
        box.appendChild(stat("Power supply", now ? "Under voltage" : "OK", now ? "Use a better supply or cable" : past ? "Dipped low since the last boot" : "No dips since the last boot", now ? "bad" : past ? "warn" : ""));
      }
      var low = h.disk_free < Math.max(300 * 1048576, h.disk_total * 0.03);
      box.appendChild(stat("Storage free", size(h.disk_free), "of " + size(h.disk_total) + " · media uses " + size(h.media_bytes), low ? "bad" : ""));
      if (h.mem_total) box.appendChild(stat("Memory free", size(h.mem_free), "of " + size(h.mem_total), h.mem_free < h.mem_total * 0.08 ? "warn" : ""));
      if (h.uptime !== null) box.appendChild(stat("Pi running for", span(h.uptime), "Server restarted " + span(h.server_uptime) + " ago"));
      if (h.version) box.appendChild(stat("Version", h.version.split(",")[0], h.version.split(", ")[1] || ""));
      var p = $("problems"); p.innerHTML = "";
      if (h.problems.length) h.problems.forEach(function (t) { p.appendChild(el("div", { class: "problem", text: t })); });
      else p.appendChild(el("div", { class: "allgood", text: "No problems found." }));
      if (!alertsLoaded) {
        alertsLoaded = true;
        var a = r.alerts;
        $("al-on").checked = a.alert_on === "1"; $("al-to").value = a.mail_to; $("al-from").value = a.mail_from;
        $("al-host").value = a.smtp_host; $("al-port").value = a.smtp_port; $("al-sec").value = a.smtp_security;
        $("al-user").value = a.smtp_user; $("al-pass").placeholder = a.smtp_pass_set ? "Saved. Leave blank to keep it" : "";
      }
    }).catch(fail);
  }

  function saveAlerts(test) {
    api("POST", "/api/admin/alerts", {
      alert_on: $("al-on").checked ? "1" : "0", mail_to: $("al-to").value, mail_from: $("al-from").value,
      smtp_host: $("al-host").value, smtp_port: $("al-port").value, smtp_security: $("al-sec").value,
      smtp_user: $("al-user").value, smtp_pass: $("al-pass").value, test: test
    }).then(function () {
      toast(test ? "Saved. Test email sent: check the inbox." : "Saved.");
      if ($("al-pass").value) { $("al-pass").value = ""; $("al-pass").placeholder = "Saved. Leave blank to keep it"; }
    }).catch(fail);
  }
  $("btn-alerts").addEventListener("click", function () { saveAlerts(false); });
  $("btn-alerts-test").addEventListener("click", function () { toast("Sending…"); saveAlerts(true); });

  $("btn-restore").addEventListener("click", function () { $("restore-file").click(); });
  $("restore-file").addEventListener("change", function () {
    var file = this.files[0]; this.value = "";
    if (!file) return;
    if (!confirm('Restore from "' + file.name + '"?\n\nThis replaces the current playlist, settings, admin password and all media with the contents of the backup. It cannot be undone.')) return;
    var fd = new FormData(); fd.append("file", file);
    $("restore-status").textContent = "Restoring…";
    api("POST", "/api/admin/restore", fd, true).then(function () {
      $("restore-status").textContent = "Restored. Restarting; sign in again in a few seconds.";
      setTimeout(function () { location.href = "/login"; }, 6000);
    }).catch(function (e) { $("restore-status").textContent = ""; fail(e); });
  });

  // ---------------------------------------------------------------- events
  document.querySelectorAll(".tab").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".tab").forEach(function (t) { t.classList.toggle("active", t === b); });
      ["playlist", "plugins", "settings", "status"].forEach(function (n) { $("tab-" + n).hidden = n !== b.dataset.tab; });
      statusTab(b.dataset.tab === "status");
    });
  });

  $("btn-upload").addEventListener("click", function () { $("file").click(); });
  $("file").addEventListener("change", function () {
    if (!this.files.length) return;
    var fd = new FormData();
    Array.prototype.forEach.call(this.files, function (f) { fd.append("files", f); });
    $("upload-status").textContent = "Uploading " + this.files.length + " file(s)…";
    api("POST", "/api/admin/upload", fd, true).then(function (r) {
      $("upload-status").textContent = "";
      toast(r.skipped.length ? "Added " + r.added + ". Skipped (not an image or video): " + r.skipped.join(", ") : "Added " + r.added + " item(s).", r.skipped.length > 0);
      load();
    }).catch(function (e) { $("upload-status").textContent = ""; fail(e); });
    this.value = "";
  });

  $("btn-web").addEventListener("click", function () {
    var url = prompt("Web page address (starting with https://):", "https://");
    if (!url || url === "https://") return;
    api("POST", "/api/admin/items", { kind: "web", source: url }).then(load).catch(fail);
  });

  $("sel-plugin").addEventListener("change", function () {
    if (!this.value) return;
    api("POST", "/api/admin/items", { kind: "plugin", source: this.value }).then(load).catch(fail);
    this.value = "";
  });

  $("set-bar-gradient").addEventListener("change", function () {
    $("set-bar-bg2").disabled = $("set-bar-dir").disabled = !this.checked;
  });

  $("btn-save-settings").addEventListener("click", function () {
    api("POST", "/api/admin/settings", {
      screen_name: $("set-name").value, default_duration: $("set-duration").value,
      transition: $("set-transition").value, video_sound: $("set-sound").checked ? "1" : "0",
      bar_bg: $("set-bar-bg").value, bar_fg: $("set-bar-fg").value,
      bar_gradient: $("set-bar-gradient").checked ? "1" : "0",
      bar_bg2: $("set-bar-bg2").value, bar_dir: $("set-bar-dir").value
    }).then(function () { toast("Saved."); load(); }).catch(fail);
  });

  $("btn-password").addEventListener("click", function () {
    api("POST", "/api/admin/password", { current: $("pw-current").value, new: $("pw-new").value })
      .then(function () { toast("Password changed."); $("pw-current").value = $("pw-new").value = ""; }).catch(fail);
  });

  load();
  setInterval(function () {
    var a = document.activeElement;
    if (!(a && /INPUT|TEXTAREA|SELECT/.test(a.tagName)) && !dragged) load();
  }, 30000);
})();
