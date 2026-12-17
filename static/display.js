/* Display settings: interface size (Small / Big / Extra) and light or dark, remembered on this device.
   Loaded right after the stylesheets and before the page content, so nothing is drawn twice.
   Size uses CSS zoom on <html>. Zoom does not move breakpoints, so the width and height limits in every
   @media rule are scaled to match: at Extra a laptop gets the layout of a smaller screen, as with browser zoom.
   CSS viewport units are divided by --ui-size in the stylesheets for the same reason. */
(function () {
  "use strict";
  var root = document.documentElement;
  var SIZES = { small: [1, 1], big: [1.15, 1.08], extra: [1.3, 1.16] };   // [computers and tablets, phones]
  var THEMES = { light: "#faf7f0", dark: "#131926" };
  var original = new Map();   // media rule -> its text as written
  var size = 1;

  function saved(key, allowed, fallback) {
    var v = null;
    try { v = localStorage.getItem(key); } catch (e) {}
    return Object.prototype.hasOwnProperty.call(allowed, v) ? v : fallback;
  }

  function scaleMedia(rules) {
    Array.prototype.forEach.call(rules, function (rule) {
      if (rule.media && rule.cssRules) {
        if (!original.has(rule)) original.set(rule, rule.media.mediaText);
        var text = original.get(rule).replace(/((?:min|max)-(?:width|height):\s*)([\d.]+)px/g, function (m, name, px) {
          return name + (px * size) + "px";
        });
        if (rule.media.mediaText !== text) rule.media.mediaText = text;
      }
      if (rule.cssRules) scaleMedia(rule.cssRules);
    });
  }

  function apply() {
    size = SIZES[saved("sq-size", SIZES, "small")][window.innerWidth <= 640 ? 1 : 0];
    root.style.zoom = size === 1 ? "" : size;
    root.style.setProperty("--ui-size", size);
    if (size !== 1 || original.size) {
      Array.prototype.forEach.call(document.styleSheets, function (sheet) {
        var rules;
        try { rules = sheet.cssRules; } catch (e) { return; }   // fonts from another site
        if (rules) scaleMedia(rules);
      });
    }
    var theme = saved("sq-theme", THEMES, "light");
    root.setAttribute("data-theme", theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = THEMES[theme];
  }

  // For scripts that place things by pixel: the zoom in use, and the window width the layout sees.
  window.uiSize = function () { return size; };
  window.uiWidth = function () { return window.innerWidth / size; };

  apply();
  window.addEventListener("resize", apply);
  window.addEventListener("storage", apply);

  document.addEventListener("DOMContentLoaded", function () {
    apply();
    document.querySelectorAll("[data-display]").forEach(function (input) {
      var key = input.getAttribute("data-display");
      input.checked = input.value === saved(key, key === "sq-size" ? SIZES : THEMES, key === "sq-size" ? "small" : "light");
      input.addEventListener("change", function () {
        try { localStorage.setItem(key, input.value); } catch (e) {}
        window.dispatchEvent(new Event("resize"));   // apply, and let charts re-measure
      });
    });
  });
})();
