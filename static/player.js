// dsign player: cycles the playlist and keeps the top/bottom bars fresh.
(function () {
  var layers = [document.getElementById("layerA"), document.getElementById("layerB")];
  var front = 0;            // index of the visible layer
  var items = [], idx = -1, current = null, timer = null, skip = null, boot = null;
  var cfg = { transition: "fade", video_sound: false };
  var zoneHtml = { top: null, bottom: null };

  function getJSON(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  }

  // innerHTML does not run <script> tags, so re-create them in place.
  function inject(el, html) {
    el.innerHTML = html;
    el.querySelectorAll("script").forEach(function (old) {
      var s = document.createElement("script");
      s.textContent = old.textContent;
      old.parentNode.replaceChild(s, old);
    });
  }

  function sig(list) {
    return JSON.stringify(list.map(function (i) { return [i.id, i.kind, i.source, i.duration]; }));
  }

  function poll() {
    getJSON("/api/player").then(function (d) {
      if (boot && d.boot !== boot) { location.reload(); return; }
      boot = d.boot;
      cfg = d;
      document.documentElement.style.setProperty("--bar-bg", d.bar_gradient
        ? "linear-gradient(to " + d.bar_dir + ", " + d.bar_bg + ", " + d.bar_bg2 + ")" : d.bar_bg);
      document.documentElement.style.setProperty("--bar-fg", d.bar_fg);
      document.body.classList.toggle("cut", d.transition !== "fade");
      var empty = document.getElementById("empty");
      empty.style.display = d.items.length ? "none" : "flex";
      document.getElementById("empty-title").textContent = d.screen_name;
      var changed = sig(d.items) !== sig(items);
      items = d.items;
      if (changed) {
        // keep our place if the current item is still in the list
        var pos = current ? items.findIndex(function (i) { return i.id === current.id; }) : -1;
        if (pos >= 0) { idx = pos; if (sig([items[pos]]) !== sig([current])) next(true); }
        else { idx = -1; next(); }
      }
      ["top", "bottom"].forEach(function (z) { refreshZone(z, d.zones[z].length > 0); });
    }).catch(function () { /* server unreachable: keep showing what we have */ });
  }

  function refreshZone(zone, on) {
    var el = document.getElementById("zone-" + zone);
    el.classList.toggle("on", on);
    if (!on) { zoneHtml[zone] = null; el.innerHTML = ""; return; }
    getJSON("/api/zone/" + zone).then(function (d) {
      if (d.html !== zoneHtml[zone]) { zoneHtml[zone] = d.html; inject(el, d.html); }
    }).catch(function () {});
  }

  function after(seconds) {
    clearTimeout(timer);
    timer = setTimeout(function () { next(); }, Math.max(2, seconds) * 1000);
  }

  function reveal(layer) {
    var old = layers[front];
    front = layers.indexOf(layer);
    layer.classList.add("show");
    if (old !== layer) {
      old.classList.remove("show");
      setTimeout(function () { if (!old.classList.contains("show")) old.innerHTML = ""; }, 1000);
    }
  }

  function next(stay) {
    clearTimeout(timer); clearTimeout(skip);
    if (!items.length) { current = null; layers.forEach(function (l) { l.classList.remove("show"); l.innerHTML = ""; }); return; }
    if (!stay) idx = (idx + 1) % items.length;
    var item = items[idx], same = current && current.id === item.id && !stay;
    current = item;

    // A one-item playlist: don't redraw a still image or web page, just keep it up.
    if (same && items.length === 1 && (item.kind === "image" || item.kind === "web")) { after(item.duration); return; }

    var layer = layers[1 - front];
    layer.innerHTML = "";
    skip = setTimeout(function () { next(); }, 20000); // safety net if media never loads
    function ready() { clearTimeout(skip); reveal(layer); }

    if (item.kind === "image") {
      var img = new Image();
      img.onload = function () { layer.appendChild(img); ready(); after(item.duration); };
      img.onerror = function () { clearTimeout(skip); next(); };
      img.src = item.url;
    } else if (item.kind === "video") {
      var v = document.createElement("video");
      v.src = item.url; v.autoplay = true; v.playsInline = true; v.muted = !cfg.video_sound;
      v.oncanplay = function () { v.oncanplay = null; ready(); };
      v.onended = function () { next(); };
      v.onerror = function () { clearTimeout(skip); next(); };
      layer.appendChild(v);
      var p = v.play();
      if (p && p.catch) p.catch(function () { v.muted = true; v.play().catch(function () {}); });
      clearTimeout(timer);
      timer = setTimeout(function () { next(); }, 4 * 3600 * 1000); // never hang on a stalled video
    } else if (item.kind === "web") {
      var f = document.createElement("iframe");
      f.src = item.source;
      layer.appendChild(f);
      setTimeout(ready, 1500); // give the page a moment to paint
      after(item.duration + 1.5);
    } else if (item.kind === "plugin") {
      getJSON("/api/plugin/" + item.source + "/slide").then(function (d) {
        inject(layer, d.html); ready(); after(item.duration);
      }).catch(function () { clearTimeout(skip); after(5); });
    } else { clearTimeout(skip); next(); }
  }

  poll();
  setInterval(poll, 20000);
})();
