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

  function boot() {
    initTheme();
    initSliders();
    initPrint();
    initTotop();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
