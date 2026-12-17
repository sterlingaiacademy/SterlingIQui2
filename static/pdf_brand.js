/*
 * College letterhead for browser PDFs (jsPDF) and the "Design" picker for slide downloads.
 *
 * window.SterlingPDF
 *   create()                 -> new jsPDF({unit: "pt", format: "a4" | "letter"}) from My settings
 *   letterhead(doc, opts)    -> draws logo + college name + line + coloured rule at the top of the
 *                               current page; returns the y where content should start
 *                               (never less than opts.minY, so the old layout is the fallback)
 *   finish(doc, opts)        -> footer text, "Page X of Y" and a light diagonal watermark on every page
 *   ready()                  -> Promise resolved when the logo has been preloaded (optional)
 *
 * window.SterlingDesign      (slide pages: <div data-design-picker data-tint-target=".selector">)
 *   get()                    -> {theme, use_logo} to send with a PPTX export request
 *
 * Settings come from window.STERLING_ACCOUNT.branding (written into every page by _site_nav.html).
 * Everything degrades quietly: no account, no jsPDF or a logo that fails to load just means a
 * plainer PDF, never a failed download.
 */
(function () {
  "use strict";

  function brand() {
    var acct = window.STERLING_ACCOUNT;
    return (acct && acct.branding) || null;
  }

  function hexToRgb(hex) {
    var m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ""));
    if (!m) return [31, 78, 154];
    var n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  // ---------------------------------------------------------------- logo preload (keeps export synchronous)
  var logo = null; // {dataUrl, w, h}
  var readyPromise = Promise.resolve(null);

  function preloadLogo() {
    var b = brand();
    if (!b || !b.logoUrl || !b.useLogo || !window.fetch || !window.FileReader) return;
    readyPromise = fetch(b.logoUrl, { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.blob() : null; })
      .then(function (blob) {
        if (!blob) return null;
        return new Promise(function (resolve) {
          var reader = new FileReader();
          reader.onload = function () {
            var img = new Image();
            img.onload = function () {
              logo = { dataUrl: reader.result, w: img.naturalWidth || 1, h: img.naturalHeight || 1 };
              resolve(logo);
            };
            img.onerror = function () { resolve(null); };
            img.src = reader.result;
          };
          reader.onerror = function () { resolve(null); };
          reader.readAsDataURL(blob);
        });
      })
      .catch(function () { return null; });
  }

  // ---------------------------------------------------------------- PDF helpers
  function create() {
    var b = brand();
    var JsPDF = window.jspdf && window.jspdf.jsPDF; // read at call time (pdf_text_safe.js wraps it)
    if (!JsPDF) return null;
    var format = b && b.pageSize === "Letter" ? "letter" : "a4";
    return new JsPDF({ unit: "pt", format: format });
  }

  function saveState(doc) {
    var f = doc.getFont ? doc.getFont() : null;
    return {
      font: f ? [f.fontName, f.fontStyle] : null,
      size: doc.getFontSize ? doc.getFontSize() : null,
      lineWidth: doc.getLineWidth ? doc.getLineWidth() : null,
    };
  }

  function restoreState(doc, st) {
    try {
      if (st.font) doc.setFont(st.font[0], st.font[1]);
      if (st.size) doc.setFontSize(st.size);
      if (st.lineWidth != null) doc.setLineWidth(st.lineWidth);
    } catch (_) { /* ignore */ }
    doc.setTextColor(0, 0, 0);
    doc.setDrawColor(0, 0, 0);
  }

  function firstLine(doc, text, width) {
    var lines = doc.splitTextToSize(String(text || ""), width);
    return lines.length ? lines[0] : "";
  }

  /** Draw the letterhead on the current page. opts: {minY, margin, top, gap}. Returns content start y. */
  function letterhead(doc, opts) {
    opts = opts || {};
    var minY = opts.minY != null ? opts.minY : 46;
    var b = brand();
    if (!doc || !b || !b.college) return minY;
    var st = saveState(doc);
    try {
      var margin = opts.margin != null ? opts.margin : 40;
      var top = opts.top != null ? opts.top : 30;
      var pageW = doc.internal.pageSize.getWidth();
      var color = hexToRgb(b.color);
      var x = margin;
      var blockH = b.letterheadLine ? 32 : 20;

      if (logo && b.useLogo) {
        var scale = Math.min(96 / logo.w, 36 / logo.h);
        var lw = logo.w * scale;
        var lh = logo.h * scale;
        try {
          doc.addImage(logo.dataUrl, "PNG", margin, top, lw, lh);
          x = margin + lw + 10;
          blockH = Math.max(blockH, lh);
        } catch (_) { /* unreadable logo: text-only letterhead */ }
      }

      var textW = pageW - margin - x;
      var nameY = top + (blockH - (b.letterheadLine ? 26 : 12)) / 2 + 12;
      doc.setFont("helvetica", "bold");
      doc.setFontSize(13);
      doc.setTextColor(color[0], color[1], color[2]);
      doc.text(firstLine(doc, b.college, textW), x, nameY);
      if (b.letterheadLine) {
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.5);
        doc.setTextColor(100, 100, 110);
        doc.text(firstLine(doc, b.letterheadLine, textW), x, nameY + 14);
      }

      var ruleY = top + blockH + 7;
      doc.setDrawColor(color[0], color[1], color[2]);
      doc.setLineWidth(1.2);
      doc.line(margin, ruleY, pageW - margin, ruleY);
      return Math.max(minY, ruleY + (opts.gap != null ? opts.gap : 24));
    } catch (_) {
      return minY;
    } finally {
      restoreState(doc, st);
    }
  }

  /** Footer text, page numbers and watermark on every page. Call just before doc.save(). */
  function finish(doc, opts) {
    opts = opts || {};
    var b = brand();
    if (!doc || !b) return doc;
    var footer = String(b.footerText || "").trim();
    var wm = String(b.watermark || "").trim();
    if (!footer && !b.showPageNumbers && !wm) return doc;
    var st = saveState(doc);
    try {
      var margin = opts.margin != null ? opts.margin : 40;
      var total = doc.getNumberOfPages();
      for (var i = 1; i <= total; i++) {
        doc.setPage(i);
        var w = doc.internal.pageSize.getWidth();
        var h = doc.internal.pageSize.getHeight();

        if (wm) {
          var gs = null;
          try {
            if (doc.GState && doc.setGState) {
              gs = true;
              doc.saveGraphicsState();
              doc.setGState(new doc.GState({ opacity: 0.09 }));
            }
          } catch (_) { gs = null; }
          doc.setFont("helvetica", "bold");
          var size = Math.max(28, Math.min(96, (Math.min(w, h) * 1.15) / Math.max(4, wm.length * 0.62)));
          doc.setFontSize(size);
          doc.setTextColor(gs ? 120 : 228, gs ? 120 : 228, gs ? 120 : 228);
          var tw = doc.getTextWidth(wm);
          var a = Math.PI / 4;
          // Centre the rotated text on the page (jsPDF rotates counter-clockwise around the start point).
          var sx = w / 2 - (tw / 2) * Math.cos(a) + (size * 0.35) * Math.sin(a);
          var sy = h / 2 + (tw / 2) * Math.sin(a) + (size * 0.35) * Math.cos(a);
          doc.text(wm, sx, sy, { angle: 45 });
          if (gs) { try { doc.restoreGraphicsState(); } catch (_) { /* ignore */ } }
        }

        doc.setFont("helvetica", "normal");
        doc.setFontSize(8);
        doc.setTextColor(110, 110, 120);
        var y = h - 20;
        if (footer) doc.text(firstLine(doc, footer, w - margin * 2 - 80), margin, y);
        if (b.showPageNumbers) doc.text("Page " + i + " of " + total, w - margin, y, { align: "right" });
      }
    } catch (_) {
      /* a plainer PDF is better than no PDF */
    } finally {
      restoreState(doc, st);
    }
    return doc;
  }

  window.SterlingPDF = {
    create: create,
    letterhead: letterhead,
    finish: finish,
    ready: function () { return readyPromise; },
    branding: brand,
  };

  // ---------------------------------------------------------------- "Design" picker for slide downloads
  var pickers = [];

  function injectStyles() {
    if (document.getElementById("sdStyles")) return;
    var css =
      ".sd-picker{display:flex;align-items:center;flex-wrap:wrap;gap:6px 12px;margin:0 0 14px;min-width:0}" +
      ".sd-label{font:600 13px/1 var(--font-sans,Inter,sans-serif);color:var(--ink-muted,#5b6474);margin-right:2px}" +
      ".sd-swatches{display:flex;flex-wrap:wrap;gap:2px}" +
      ".sd-sw{position:relative;display:grid;place-items:center;width:44px;height:44px;border-radius:10px;cursor:pointer}" +
      ".sd-sw input{position:absolute;opacity:0;width:1px;height:1px}" +
      ".sd-mini{position:relative;display:block;width:34px;height:22px;border-radius:4px;background:var(--tb);box-shadow:inset 0 0 0 1px rgba(0,0,0,.08);transition:transform .12s}" +
      ".sd-mini::after{content:'';position:absolute;left:5px;top:9px;width:12px;height:3px;border-radius:2px;background:var(--ac);filter:brightness(1.45)}" +
      ".sd-sw:hover .sd-mini{transform:scale(1.06)}" +
      ".sd-sw input:checked+.sd-mini{box-shadow:0 0 0 2px #fff,0 0 0 4px var(--tb)}" +
      ".sd-sw input:focus-visible+.sd-mini{outline:2px solid var(--navy,#1f4e9a);outline-offset:5px}" +
      ".sd-logo{display:inline-flex;align-items:center;gap:7px;min-height:44px;padding:0 4px;font:600 13px/1 var(--font-sans,Inter,sans-serif);color:var(--ink-soft,#374151);cursor:pointer}" +
      ".sd-logo input{width:17px;height:17px;accent-color:var(--navy,#1f4e9a)}" +
      "@media (prefers-reduced-motion:reduce){.sd-mini{transition:none}}";
    var el = document.createElement("style");
    el.id = "sdStyles";
    el.textContent = css;
    document.head.appendChild(el);
  }

  function mountPicker(host, index) {
    var b = brand();
    if (!b || !b.slideThemes) { host.hidden = true; return; }
    var themes = b.slideThemes;
    var current = themes[b.slideTheme] ? b.slideTheme : Object.keys(themes)[0];
    var name = "sdTheme" + index;
    host.classList.add("sd-picker");
    host.setAttribute("role", "group");
    host.setAttribute("aria-label", "Slide design");

    var label = document.createElement("span");
    label.className = "sd-label";
    label.textContent = "Design";
    host.appendChild(label);

    var group = document.createElement("div");
    group.className = "sd-swatches";
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-label", "Slide theme");
    Object.keys(themes).forEach(function (key) {
      var t = themes[key];
      var sw = document.createElement("label");
      sw.className = "sd-sw";
      sw.title = t.label;
      var input = document.createElement("input");
      input.type = "radio";
      input.name = name;
      input.value = key;
      input.checked = key === current;
      input.setAttribute("aria-label", t.label);
      var mini = document.createElement("span");
      mini.className = "sd-mini";
      mini.style.setProperty("--tb", t.titleBg);
      mini.style.setProperty("--ac", t.accent);
      sw.appendChild(input);
      sw.appendChild(mini);
      group.appendChild(sw);
    });
    host.appendChild(group);

    var logoBox = null;
    if (b.logoUrl) {
      var lab = document.createElement("label");
      lab.className = "sd-logo";
      logoBox = document.createElement("input");
      logoBox.type = "checkbox";
      logoBox.checked = b.useLogo !== false;
      lab.appendChild(logoBox);
      lab.appendChild(document.createTextNode("Logo"));
      host.appendChild(lab);
    }

    var picker = {
      host: host,
      get: function () {
        var r = host.querySelector('input[name="' + name + '"]:checked');
        var out = { theme: r ? r.value : current };
        if (logoBox) out.use_logo = logoBox.checked;
        return out;
      },
    };

    function tint() {
      var sel = host.getAttribute("data-tint-target");
      if (!sel) return;
      var t = themes[picker.get().theme];
      if (!t) return;
      document.querySelectorAll(sel).forEach(function (el) {
        el.classList.add("sd-tinted");
        el.style.setProperty("--sd-title-bg", t.titleBg);
        el.style.setProperty("--sd-accent", t.accent);
      });
    }
    host.addEventListener("change", tint);
    tint();
    pickers.push(picker);
  }

  window.SterlingDesign = {
    /** {theme, use_logo} from the first picker on the page (or the given host element). */
    get: function (host) {
      var p = pickers.filter(function (x) { return !host || x.host === host; })[0];
      return p ? p.get() : {};
    },
  };

  function init() {
    preloadLogo();
    var hosts = document.querySelectorAll("[data-design-picker]");
    if (hosts.length) {
      injectStyles();
      Array.prototype.forEach.call(hosts, mountPicker);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
