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
    var rows = fusion.zones.map(function (z) {
      if (!overrideWeights && typeof z.priority === "number" && z.contributions) {
        return { zone_id: z.zone_id, priority: z.priority, band: z.band, components: z.components || {}, contributions: z.contributions };
      }
      return computeZonePriorityJS(z, w, escAt, revAt);
    });
    rows.sort(function (a, b) { return b.priority - a.priority; });
    wrap.innerHTML = rows.slice(0, 12).map(function (r) {
      var c = r.components || {};
      var ct = r.contributions;
      var parts = ct ? [
        ["fbar-anom", Number(ct.anomaly || 0), "Anomaly"],
        ["fbar-chg", Number(ct.change || 0), "Change"],
        ["fbar-wea", Number(ct.weather || 0), "Weather"],
        ["fbar-stg", Number(ct.stage || 0) + Number(ct.soil_prior || 0), "Stage & Soil"],
        ["fbar-ngb", Number(ct.neighbour || 0), "Neighbour"],
        ["fbar-rec", Number(ct.recency || 0) + Number(ct.dryness || 0), "Recency & Dryness"]
      ] : [
        ["fbar-anom", (w.anomaly || 0) * clamp01(c.anomaly), "Anomaly"],
        ["fbar-chg", (w.change || 0) * clamp01(c.change), "Change"],
        ["fbar-wea", (w.weather || 0) * clamp01(c.weather_risk), "Weather"],
        ["fbar-stg", (w.stage || 0) * clamp01(c.stage_risk), "Stage"],
        ["fbar-ngb", (w.neighbour || 0) * clamp01(c.neighbour_alert), "Neighbour"],
        ["fbar-rec", (w.recency || 0) * clamp01(c.days_since_checked_norm), "Recency"]
      ];
      var segs = parts.map(function (s) {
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

  function initAiSimulation() {
    var pipeEl = document.getElementById("aisim-pipeline-data");
    var detailEl = document.getElementById("aisim-detail");
    var svgEl = document.getElementById("aisim-svg");
    var playBtn = document.getElementById("aisim-play");
    if (!pipeEl || !detailEl || !svgEl) return;

    var payload;
    try { payload = JSON.parse(pipeEl.textContent || "{}"); } catch (e) { return; }
    var steps = payload.steps || [];
    var activeStep = 0;
    var playTimer = null;

    function escH(s) {
      return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
        return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c];
      });
    }

    function updatePipelineConnectors() {
      var boxes = {};
      Array.prototype.forEach.call(svgEl.querySelectorAll(".aisim-node"), function (n) {
        var r = n.querySelector("rect");
        if (r && r.getBBox) {
          boxes[n.getAttribute("data-step")] = r.getBBox();
        }
      });
      Array.prototype.forEach.call(svgEl.querySelectorAll(".aisim-wire"), function (w) {
        var a = boxes[w.getAttribute("data-from")];
        var b = boxes[w.getAttribute("data-to")];
        if (!a || !b) return;
        if (Math.abs((a.y + a.height / 2) - (b.y + b.height / 2)) < 20) {
          var y = a.y + a.height / 2;
          w.setAttribute("d", "M" + (a.x + a.width).toFixed(1) + " " + y.toFixed(1) + " L" + (b.x - 4).toFixed(1) + " " + y.toFixed(1));
        } else {
          var sx = a.x + a.width / 2;
          var sy = a.y + a.height;
          var ey = b.y + b.height / 2;
          var ex = b.x + b.width + 4;
          w.setAttribute("d", "M" + sx.toFixed(1) + " " + sy.toFixed(1) + " L" + sx.toFixed(1) + " " + ey.toFixed(1) + " L" + ex.toFixed(1) + " " + ey.toFixed(1));
        }
      });
    }

    function showStep(idx) {
      activeStep = Math.max(0, Math.min(steps.length - 1, idx));
      var nodes = svgEl.querySelectorAll(".aisim-node");
      Array.prototype.forEach.call(nodes, function (n) {
        var s = parseInt(n.getAttribute("data-step") || "0", 10);
        if (s === activeStep) n.classList.add("active");
        else n.classList.remove("active");
      });
      var st = steps[activeStep];
      if (st) {
        detailEl.innerHTML =
          "<p><b>" + escH(st.title) + "</b></p>"
          + "<p><b>What happens:</b> " + escH(st.what) + "</p>"
          + "<p><b>Formula / rule:</b> <code>" + escH(st.formula) + "</code></p>"
          + "<p><b>Measured in this run:</b> " + escH(st.measured) + "</p>";
      }
    }

    Array.prototype.forEach.call(svgEl.querySelectorAll(".aisim-node"), function (n) {
      n.addEventListener("click", function () {
        if (playTimer) { clearInterval(playTimer); playTimer = null; if (playBtn) playBtn.textContent = "▶ Play live pipeline"; }
        showStep(parseInt(n.getAttribute("data-step") || "0", 10));
      });
      n.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          showStep(parseInt(n.getAttribute("data-step") || "0", 10));
        }
      });
    });

    if (playBtn) {
      playBtn.addEventListener("click", function () {
        if (playTimer) {
          clearInterval(playTimer);
          playTimer = null;
          playBtn.textContent = "▶ Play live pipeline";
          return;
        }
        playBtn.textContent = "⏸ Pause pipeline";
        showStep((activeStep + 1) % steps.length);
        playTimer = setInterval(function () {
          showStep((activeStep + 1) % steps.length);
        }, 1600);
      });
    }
    showStep(0);
    updatePipelineConnectors();
    window.addEventListener("resize", updatePipelineConnectors);

    // 2. Live 12-Month Field & Impact Simulation (runs offline in browser)
    var ctrlEl = document.getElementById("aisim-controls");
    var kpiEl = document.getElementById("aisim-kpis");
    var chartEl = document.getElementById("aisim-charts");
    if (!ctrlEl || !kpiEl || !chartEl) return;

    var simParams = {
      farmers: 500,
      outbreak_pct: 18,
      drone_avail_pct: 80,
      adoption_pct: 70,
      value_per_acre: 45000
    };

    var sliders = [
      ["farmers", "Farmers in cluster", 100, 2000, 50, ""],
      ["outbreak_pct", "Monthly outbreak risk", 5, 45, 1, "%"],
      ["drone_avail_pct", "Drone availability", 20, 100, 5, "%"],
      ["adoption_pct", "Target adoption rate", 15, 100, 5, "%"],
      ["value_per_acre", "Crop value at risk", 15000, 90000, 2500, " INR"]
    ];

    ctrlEl.innerHTML = sliders.map(function (s) {
      return '<div class="fwi-item"><label for="sim-' + s[0] + '"><span>' + s[1] + '</span><span id="sim-val-' + s[0] + '">' + simParams[s[0]] + s[5] + '</span></label>'
           + '<input id="sim-' + s[0] + '" type="range" min="' + s[2] + '" max="' + s[3] + '" step="' + s[4] + '" value="' + simParams[s[0]] + '"></div>';
    }).join("");

    function seededRand(seed) {
      var x = Math.sin(seed++) * 10000;
      return x - Math.floor(x);
    }

    function runAndRenderSim() {
      var n = simParams.farmers;
      var outP = simParams.outbreak_pct / 100;
      var drAvail = simParams.drone_avail_pct / 100;
      var adopt = simParams.adoption_pct / 100;
      var valAcre = simParams.value_per_acre;
      var avgAcres = 1.8;
      var spreadRate = 0.012;
      var maxLoss = 0.45;
      var tradCostPerAcre = 180;
      var agriCostPerAcre = 99;

      var tradDetSum = 0, agriDetSum = 0, countEvents = 0;
      var cumTradLoss = 0, cumAgriLoss = 0, cumTradCost = 0, cumAgriCost = 0;
      var monthlyTrad = [], monthlyAgri = [], monthlySaved = [];

      for (var m = 1; m <= 12; m++) {
        var adoptM = adopt / (1 + Math.exp(-0.55 * (m - 5)));
        var mTradLoss = 0, mAgriLoss = 0, mTradCost = 0, mAgriCost = 0;
        var subsetFarmers = Math.min(n, 200);
        var scale = n / subsetFarmers;
        for (var i = 0; i < subsetFarmers; i++) {
          var r1 = seededRand(m * 1000 + i * 7 + 1);
          var r2 = seededRand(m * 1000 + i * 13 + 3);
          var hasOutbreak = r1 < outP;
          var usesAgri = r2 < adoptM && (seededRand(i * 19 + 5) < drAvail);
          var acres = avgAcres * (0.6 + seededRand(i * 29 + 11) * 0.9);
          if (hasOutbreak) {
            var tradDays = 10 + seededRand(m * 31 + i) * 11;
            var agriDays = usesAgri ? (2.2 + seededRand(m * 41 + i) * 3.0) : tradDays;
            tradDetSum += tradDays;
            agriDetSum += agriDays;
            countEvents++;
            mTradLoss += acres * valAcre * Math.min(maxLoss, spreadRate * tradDays);
            mAgriLoss += acres * valAcre * Math.min(maxLoss, spreadRate * agriDays);
          }
          mTradCost += acres * tradCostPerAcre * 0.35;
          mAgriCost += acres * (usesAgri ? agriCostPerAcre : tradCostPerAcre * 0.35);
        }
        cumTradLoss += mTradLoss * scale;
        cumAgriLoss += mAgriLoss * scale;
        cumTradCost += mTradCost * scale;
        cumAgriCost += mAgriCost * scale;
        monthlyTrad.push(Math.round(cumTradLoss / 100000) / 10);
        monthlyAgri.push(Math.round(cumAgriLoss / 100000) / 10);
        monthlySaved.push(Math.round(((cumTradLoss + cumTradCost) - (cumAgriLoss + cumAgriCost)) / 100000) / 10);
      }

      var avgTrad = countEvents ? tradDetSum / countEvents : 14;
      var avgAgri = countEvents ? agriDetSum / countEvents : 4.5;
      var redPct = ((avgTrad - avgAgri) / Math.max(0.1, avgTrad)) * 100;
      var avoided = Math.max(0, cumTradLoss - cumAgriLoss);
      var netSavings = (cumTradLoss + cumTradCost) - (cumAgriLoss + cumAgriCost);

      kpiEl.innerHTML =
        '<div class="stat"><div class="k">Detection time</div><div class="v">' + avgAgri.toFixed(1) + ' d</div><div class="s">vs ' + avgTrad.toFixed(1) + ' d traditional (' + redPct.toFixed(0) + '% faster)</div></div>'
        + '<div class="stat"><div class="k">Avoided crop loss</div><div class="v">₹' + (avoided / 100000).toFixed(2) + ' L</div><div class="s">12-month cluster projection</div></div>'
        + '<div class="stat"><div class="k">Net savings</div><div class="v">₹' + (netSavings / 100000).toFixed(2) + ' L</div><div class="s">Avoided loss minus scan cost</div></div>'
        + '<div class="stat"><div class="k">Simulated farmers</div><div class="v">' + n + '</div><div class="s">Seeded deterministic projection</div></div>';

      // Render SVG 12-month cumulative loss comparison
      var maxL = Math.max(1, monthlyTrad[11] || 1) * 1.1;
      var W = 440, H = 190, pL = 42, pR = 14, pT = 22, pB = 26;
      var pw = W - pL - pR, ph = H - pT - pB;
      function pathFor(arr) {
        return arr.map(function (v, idx) {
          var x = pL + (idx / 11) * pw;
          var y = pT + ph - (v / maxL) * ph;
          return (idx === 0 ? "M" : "L") + x.toFixed(1) + " " + y.toFixed(1);
        }).join(" ");
      }
      var lossSvg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="12-month cumulative crop loss comparison">'
        + '<text x="' + pL + '" y="14" font-size="11" font-weight="700" fill="currentColor">Cumulative Crop Loss (INR Lakhs · lower is better)</text>'
        + '<line x1="' + pL + '" y1="' + pT + '" x2="' + pL + '" y2="' + (pT + ph) + '" stroke="rgba(128,128,128,0.4)"/>'
        + '<line x1="' + pL + '" y1="' + (pT + ph) + '" x2="' + (W - pR) + '" y2="' + (pT + ph) + '" stroke="rgba(128,128,128,0.4)"/>'
        + '<path d="' + pathFor(monthlyTrad) + '" fill="none" stroke="#c0392b" stroke-width="2.5"/>'
        + '<path d="' + pathFor(monthlyAgri) + '" fill="none" stroke="#16a34a" stroke-width="2.5"/>'
        + '<text x="' + pL + '" y="' + (H - 6) + '" font-size="10" fill="currentColor">Month 1</text>'
        + '<text x="' + (W - pR) + '" y="' + (H - 6) + '" text-anchor="end" font-size="10" fill="currentColor">Month 12</text>'
        + '</svg>';

      var maxS = Math.max(1, Math.max.apply(null, monthlySaved)) * 1.15;
      var barSvg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="12-month cumulative net savings">'
        + '<text x="' + pL + '" y="14" font-size="11" font-weight="700" fill="currentColor">Cumulative Net Savings (INR Lakhs)</text>'
        + '<line x1="' + pL + '" y1="' + pT + '" x2="' + pL + '" y2="' + (pT + ph) + '" stroke="rgba(128,128,128,0.4)"/>'
        + '<line x1="' + pL + '" y1="' + (pT + ph) + '" x2="' + (W - pR) + '" y2="' + (pT + ph) + '" stroke="rgba(128,128,128,0.4)"/>'
        + monthlySaved.map(function (v, idx) {
          var bw = pw / 12;
          var bh = Math.max(1, (Math.max(0, v) / maxS) * ph);
          var x = pL + idx * bw + bw * 0.15;
          var y = pT + ph - bh;
          return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + (bw * 0.7).toFixed(1) + '" height="' + bh.toFixed(1) + '" fill="#2563eb" rx="2"/>';
        }).join("")
        + '<text x="' + pL + '" y="' + (H - 6) + '" font-size="10" fill="currentColor">M1</text>'
        + '<text x="' + (W - pR) + '" y="' + (H - 6) + '" text-anchor="end" font-size="10" fill="currentColor">M12</text>'
        + '</svg>';

      chartEl.innerHTML =
        '<div class="aisim-chart-card">' + lossSvg + '<div class="tiny">Red: Traditional manual scouting · Green: AgriVyaan</div></div>'
        + '<div class="aisim-chart-card">' + barSvg + '<div class="tiny">Blue: Projected cumulative net savings (INR Lakhs)</div></div>';
    }

    sliders.forEach(function (s) {
      var inp = document.getElementById("sim-" + s[0]);
      if (inp) {
        inp.addEventListener("input", function () {
          simParams[s[0]] = parseFloat(inp.value);
          var lbl = document.getElementById("sim-val-" + s[0]);
          if (lbl) lbl.textContent = simParams[s[0]] + s[5];
          runAndRenderSim();
        });
      }
    });
    runAndRenderSim();
  }

  function copyText(text, btn, origLabel) {
    function done() {
      if (btn) {
        btn.textContent = "Copied!";
        setTimeout(function () { btn.textContent = origLabel; }, 1600);
      }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) { /* ignore */ }
    document.body.removeChild(ta);
    done();
  }

  function cleanSectionText(el) {
    if (!el) return "";
    var clone = el.cloneNode(true);
    var removeSel = "script, style, svg, button, input, select, .no-print, .ba-controls, .aisim-toolbar, .fusion-whatif";
    Array.prototype.forEach.call(clone.querySelectorAll(removeSel), function (n) { n.remove(); });
    var isHi = root().getAttribute("data-lang") === "hi";
    Array.prototype.forEach.call(clone.querySelectorAll(isHi ? ".lang-en" : ".lang-hi"), function (n) { n.remove(); });
    return (clone.innerText || clone.textContent || "").replace(/\n{3,}/g, "\n\n").trim();
  }

  function initCopy() {
    var sumBtn = document.getElementById("copy-summary-btn");
    if (sumBtn) {
      sumBtn.addEventListener("click", function () {
        var parts = [];
        ["glance", "inspection-plan", "surface-dryness", "actions"].forEach(function (id) {
          var t = cleanSectionText(document.getElementById(id));
          if (t) parts.push(t);
        });
        copyText(parts.join("\n\n---\n\n"), sumBtn, "Copy summary");
      });
    }
    var fullBtn = document.getElementById("copy-report-btn");
    if (fullBtn) {
      fullBtn.addEventListener("click", function () {
        var t = cleanSectionText(document.querySelector("main"));
        copyText(t, fullBtn, "Copy report");
      });
    }
  }

  function initLangToggle() {
    var btn = document.getElementById("lang-btn");
    function setLang(lang) {
      if (lang === "hi") {
        root().setAttribute("data-lang", "hi");
        if (btn) { btn.textContent = "हि / EN"; btn.setAttribute("aria-label", "Language: Hindi"); }
      } else {
        root().removeAttribute("data-lang");
        if (btn) { btn.textContent = "EN / हि"; btn.setAttribute("aria-label", "Language: English"); }
      }
      try { window.localStorage.setItem("av-lang", lang); } catch (e) { /* ignore */ }
    }
    try {
      if (window.localStorage.getItem("av-lang") === "hi") setLang("hi");
    } catch (e) { /* ignore */ }
    function toggle() {
      setLang(root().getAttribute("data-lang") === "hi" ? "en" : "hi");
    }
    if (btn) btn.addEventListener("click", toggle);
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "t" || ev.key === "T") {
        var tag = (ev.target && ev.target.tagName || "").toLowerCase();
        if (tag === "input" || tag === "textarea" || tag === "select") return;
        toggle();
      }
    });
  }

  function initVerification() {
    var boxes = document.querySelectorAll("[data-verify-box]");
    if (!boxes.length) return;
    var runMatch = window.location.pathname.match(/\/outputs\/(run_[^/]+)/);
    var runId = runMatch ? runMatch[1] : "";
    var storageKey = "av-verify-" + (runId || document.title || "standalone");
    var isHttp = window.location.protocol === "http:" || window.location.protocol === "https:";
    var queue = {};
    try { queue = JSON.parse(window.localStorage.getItem(storageKey) || "{}"); } catch (e) { queue = {}; }

    function updateBanner() {
      var banner = document.getElementById("human-checked-banner");
      if (!banner) return;
      var spotBoxes = document.querySelectorAll('[data-verify-box][data-target-type="spot"]');
      var checked = 0;
      spotBoxes.forEach(function (b) {
        var st = b.getAttribute("data-status") || "pending";
        if (st === "accepted_possible" || st === "expert_confirmed") checked += 1;
      });
      var total = spotBoxes.length || Number(banner.getAttribute("data-total-spots") || 0);
      banner.textContent = "Checked by a person: " + checked + " of " + total + " spots";
    }

    function applyBoxUI(box, st, reason, note, syncMsg) {
      box.setAttribute("data-status", st);
      var b = box.querySelector("[data-verify-badge]");
      if (b) {
        b.textContent = "Status: " + st;
        b.className = "badge " + (st === "accepted_possible" || st === "expert_confirmed" ? "ok" : (st === "rejected" ? "bad" : (st === "needs_expert" ? "warn" : "")));
      }
      var sEl = box.querySelector("[data-verify-sync]");
      if (sEl) sEl.textContent = syncMsg || "";
      var sel = box.querySelector("[data-verify-reason]");
      if (sel && reason) sel.value = reason;
      var inp = box.querySelector("[data-verify-note]");
      if (inp && typeof note === "string") inp.value = note;
      updateBanner();
    }

    boxes.forEach(function (box) {
      var k = box.getAttribute("data-target-type") + ":" + box.getAttribute("data-target-id");
      if (queue[k] && queue[k].unsaved) {
        applyBoxUI(box, queue[k].status, queue[k].reject_reason, queue[k].note, "not saved yet — run: python -m engine serve");
      }
      box.querySelectorAll("[data-verify-action]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var action = btn.getAttribute("data-verify-action");
          var reasonEl = box.querySelector("[data-verify-reason]");
          var noteEl = box.querySelector("[data-verify-note]");
          var reason = action === "rejected" ? (reasonEl ? reasonEl.value : "other") : null;
          var note = noteEl ? noteEl.value : "";
          var payload = {
            run_id: runId,
            target_type: box.getAttribute("data-target-type"),
            target_id: box.getAttribute("data-target-id"),
            zone_id: box.getAttribute("data-zone-id"),
            status: action,
            reject_reason: reason,
            note: note
          };
          if (!isHttp) {
            queue[k] = Object.assign({ unsaved: true }, payload);
            try { window.localStorage.setItem(storageKey, JSON.stringify(queue)); } catch (e) {}
            applyBoxUI(box, action, reason, note, "not saved yet — run: python -m engine serve");
            return;
          }
          fetch("/api/verify", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
              if (!res.ok) {
                applyBoxUI(box, box.getAttribute("data-status"), reason, note, "error: " + (res.d.error || "failed"));
                return;
              }
              delete queue[k];
              try { window.localStorage.setItem(storageKey, JSON.stringify(queue)); } catch (e) {}
              applyBoxUI(box, action, reason, note, "saved");
            }).catch(function () {
              queue[k] = Object.assign({ unsaved: true }, payload);
              try { window.localStorage.setItem(storageKey, JSON.stringify(queue)); } catch (e) {}
              applyBoxUI(box, action, reason, note, "not saved yet — server unreachable; run: python -m engine serve");
            });
        });
      });
    });
    updateBanner();
  }

  function boot() {
    initTheme();
    initSliders();
    initPrint();
    initCopy();
    initTotop();
    initModesAndFusion();
    initAiSimulation();
    initVerification();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
