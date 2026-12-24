/* AgriVyaan engine report: vanilla JS only, no network access, no external libraries. */
(function () {
  "use strict";
  var KEY = "av-theme";

  function root() { return document.documentElement; }

  function applyTheme(mode) {
    if (mode === "light" || mode === "dark") {
      root().setAttribute("data-theme", mode);
    } else {
      root().removeAttribute("data-theme");
    }
    var btn = document.getElementById("theme-btn");
    if (btn) {
      var label = mode === "auto" ? "Theme: auto" : (mode === "light" ? "Theme: light" : "Theme: dark");
      btn.textContent = label;
      btn.setAttribute("aria-label", label);
    }
  }

  function storedTheme() {
    try { return window.localStorage.getItem(KEY) || "auto"; } catch (e) { return "auto"; }
  }

  function saveTheme(mode) {
    try { window.localStorage.setItem(KEY, mode); } catch (e) { /* storage may be disabled; state still applies */ }
  }

  function initTheme() {
    var mode = storedTheme();
    applyTheme(mode);
    var btn = document.getElementById("theme-btn");
    if (!btn) { return; }
    btn.addEventListener("click", function () {
      var cur = storedTheme();
      var next = cur === "auto" ? "light" : (cur === "light" ? "dark" : "auto");
      saveTheme(next);
      applyTheme(next);
    });
  }

  function initSliders() {
    var sliders = document.querySelectorAll(".ba-slider");
    Array.prototype.forEach.call(sliders, function (slider) {
      var range = document.getElementById(slider.getAttribute("data-range") || "");
      function setPos(pct) {
        var v = Math.max(0, Math.min(100, pct));
        slider.style.setProperty("--pos", v.toFixed(1) + "%");
        if (range) { range.value = String(Math.round(v)); }
      }
      if (range) {
        var start = parseFloat(range.value);
        if (!isNaN(start)) { setPos(start); }
        range.addEventListener("input", function () { setPos(parseFloat(range.value)); });
      }
      function fromEvent(ev) {
        var rect = slider.getBoundingClientRect();
        if (!rect.width) { return; }
        var x = (ev.touches && ev.touches.length ? ev.touches[0].clientX : ev.clientX);
        setPos(((x - rect.left) / rect.width) * 100);
      }
      var dragging = false;
      slider.addEventListener("pointerdown", function (ev) { dragging = true; fromEvent(ev); if (slider.setPointerCapture && ev.pointerId !== undefined) { try { slider.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ } } });
      slider.addEventListener("pointermove", function (ev) { if (dragging) { fromEvent(ev); } });
      slider.addEventListener("pointerup", function () { dragging = false; });
      slider.addEventListener("pointercancel", function () { dragging = false; });
    });
  }

  function initPrint() {
    var btn = document.getElementById("print-btn");
    if (btn) { btn.addEventListener("click", function () { window.print(); }); }
  }

  function initTotop() {
    var links = document.querySelectorAll("a[data-top]");
    Array.prototype.forEach.call(links, function (a) {
      a.addEventListener("click", function (ev) {
        ev.preventDefault();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  }

  function clamp01(x) { return Math.max(0, Math.min(1, Number(x) || 0)); }

  function computeZonePriorityJS(zone, weights, escalateAt, reviewAt) {
    var c = zone.components || {};
    var p = (weights.anomaly || 0) * clamp01(c.anomaly)
          + (weights.change || 0) * clamp01(c.change)
          + (weights.weather || 0) * clamp01(c.weather_risk)
          + (weights.stage || 0) * clamp01(c.stage_risk)
          + (weights.neighbour || 0) * clamp01(c.neighbour_alert)
          + (weights.recency || 0) * clamp01(c.days_since_checked_norm);
    p = Math.round(clamp01(p) * 10000) / 10000;
    var band = p >= escalateAt ? "escalate" : (p >= reviewAt ? "review" : "monitor");
    return { zone_id: zone.zone_id, priority: p, band: band, components: c };
  }

  function renderFusionBars(fusion, overrideWeights) {
    var wrap = document.getElementById("fusion-bars");
    if (!wrap || !fusion || !fusion.zones) return;
    var w = overrideWeights || fusion.weights || { anomaly: 0.25, change: 0.2, weather: 0.15, stage: 0.15, neighbour: 0.15, recency: 0.1 };
    var escAt = Number(fusion.escalate_at || 0.70);
    var revAt = Number(fusion.review_at || 0.40);
    var rows = fusion.zones.map(function (z) { return computeZonePriorityJS(z, w, escAt, revAt); });
    rows.sort(function (a, b) { return b.priority - a.priority; });
    wrap.innerHTML = rows.slice(0, 12).map(function (r) {
      var c = r.components || {};
      var segs = [
        ["fbar-anom", (w.anomaly || 0) * clamp01(c.anomaly), "Anomaly"],
        ["fbar-chg", (w.change || 0) * clamp01(c.change), "Change"],
        ["fbar-wea", (w.weather || 0) * clamp01(c.weather_risk), "Weather"],
        ["fbar-stg", (w.stage || 0) * clamp01(c.stage_risk), "Stage"],
        ["fbar-ngb", (w.neighbour || 0) * clamp01(c.neighbour_alert), "Neighbour"],
        ["fbar-rec", (w.recency || 0) * clamp01(c.days_since_checked_norm), "Recency"]
      ].map(function (s) {
        return '<div class="fbar-seg ' + s[0] + '" style="width:' + (s[1] * 100).toFixed(1) + '%" title="' + s[2] + ': ' + s[1].toFixed(3) + '"></div>';
      }).join("");
      return '<div class="fbar-row"><strong>' + r.zone_id + '</strong><div class="fbar-track">' + segs + '</div><span>' + r.priority.toFixed(3) + '</span><span class="badge">' + r.band + '</span></div>';
    }).join("");
  }

  function initModesAndFusion() {
    var el = document.getElementById("report-modes-data");
    if (!el) return;
    var modes;
    try { modes = JSON.parse(el.textContent || "{}"); } catch (e) { return; }

    var activeMode = modes.default_mode || "offline";
    var netBadge = document.getElementById("net-indicator");
    function updateNet() {
      if (!netBadge) return;
      var on = typeof navigator !== "undefined" ? navigator.onLine : false;
      netBadge.textContent = on ? "Online" : "Offline";
      netBadge.className = "badge " + (on ? "ok" : "warn");
    }
    updateNet();
    window.addEventListener("online", updateNet);
    window.addEventListener("offline", updateNet);

    var ageChip = document.getElementById("data-age-chip");
    var compareSec = document.getElementById("compare");
    var btns = document.querySelectorAll(".mode-btn");
    var activeWeights = null;

    function applyMode(m) {
      activeMode = m;
      Array.prototype.forEach.call(btns, function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-mode") === m ? "true" : "false");
      });
      if (compareSec) {
        compareSec.style.display = m === "compare" ? "" : "none";
      }
      var bundle = m === "online" ? modes.online : modes.offline;
      if (ageChip) {
        var age = bundle && bundle.weather_age_hours != null ? Number(bundle.weather_age_hours).toFixed(1) + " h ago" : "no weather";
        ageChip.textContent = "Weather: " + age;
      }
      var fusion = (bundle && bundle.fusion) || (modes.offline && modes.offline.fusion);
      if (fusion) {
        renderFusionBars(fusion, activeWeights);
      }
    }

    Array.prototype.forEach.call(btns, function (b) {
      b.addEventListener("click", function () { applyMode(b.getAttribute("data-mode") || "offline"); });
    });
    applyMode(activeMode);

    // What-if sliders
    var wiWrap = document.getElementById("fusion-whatif");
    var baseFusion = (modes.offline && modes.offline.fusion) || {};
    var baseW = Object.assign({ anomaly: 0.25, change: 0.20, weather: 0.15, stage: 0.15, neighbour: 0.15, recency: 0.10 }, baseFusion.weights || {});
    if (wiWrap) {
      activeWeights = Object.assign({}, baseW);
      var keys = ["anomaly", "change", "weather", "stage", "neighbour", "recency"];
      wiWrap.innerHTML = keys.map(function (k) {
        return '<div class="fwi-item"><label for="wi-' + k + '"><span>' + k + '</span><span id="wi-val-' + k + '">' + Number(baseW[k] || 0).toFixed(2) + '</span></label>'
             + '<input id="wi-' + k + '" type="range" min="0" max="0.6" step="0.05" value="' + Number(baseW[k] || 0).toFixed(2) + '"></div>';
      }).join("");
      keys.forEach(function (k) {
        var inp = document.getElementById("wi-" + k);
        if (inp) {
          inp.addEventListener("input", function () {
            activeWeights[k] = parseFloat(inp.value);
            var lbl = document.getElementById("wi-val-" + k);
            if (lbl) lbl.textContent = activeWeights[k].toFixed(2);
            var b = activeMode === "online" ? modes.online : modes.offline;
            renderFusionBars((b && b.fusion) || baseFusion, activeWeights);
          });
        }
      });
    }

    // Get live data button
    var liveBtn = document.getElementById("live-data-btn");
    var liveMsg = document.getElementById("live-data-msg");
    if (liveBtn && liveMsg) {
      liveBtn.addEventListener("click", function () {
        liveMsg.classList.remove("hidden");
        liveMsg.textContent = "Checking local review server...";
        var isLocal = window.location.protocol === "http:" && (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost");
        if (!isLocal) {
          liveMsg.textContent = "Opened offline. Run: python -m engine.cli fetch-online && python -m engine.cli report --run " + (modes.run_id || "<run_id>");
          return;
        }
        fetch("/api/refresh-online", { method: "POST" }).then(function (r) { return r.json(); }).then(function (res) {
          if (res && (res.status === "ok" || res.status === "partial")) {
            liveMsg.textContent = "Fresh weather cached. Run python -m engine.cli analyze --mode both to rebuild.";
          } else {
            liveMsg.textContent = "Could not fetch live data (" + ((res && res.error) || "offline") + "). Keeping cached data.";
          }
        }).catch(function () {
          liveMsg.textContent = "Local server not reachable. Run: python -m engine.cli fetch-online && python -m engine.cli report --run " + (modes.run_id || "<run_id>");
        });
      });
    }
  }

  function boot() {
    initTheme();
    initSliders();
    initPrint();
    initTotop();
    initModesAndFusion();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
