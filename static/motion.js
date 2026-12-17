// =====================================================================
// STERLING IQ — MOTION
//  1. One-line status in the account menu (live AI & library count)
//  2. Progress line while the next page loads
//  3. Tactile pointer spotlight across interactive 3D cards
//  4. Staggered reading-order arrival for generated AI results & papers
//  5. Contextual typewriter examples inside natural-language query bars
//  6. Cubic ease-out metric count-up on institutional stat cards
// Respects prefers-reduced-motion throughout.
// =====================================================================
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var EASE = "cubic-bezier(0.22, 1, 0.36, 1)";

  function pageKey() {
    if (document.querySelector(".dash")) return "home";
    if (document.querySelector(".mw")) return "mw";
    var shell = document.querySelector("[class$='-shell'], [class*='-shell ']");
    var m = shell && /(^|\s)([a-z]+)-shell(\s|$)/.exec(shell.className);
    return m ? m[2] : "";
  }

  // 1. Sleek 1-Line Sidebar Status Dock (Skeleton -> Live AI & Count; NEVER undefined!)
  function initSidebarStatus() {
    var dock = document.getElementById("sideStatusDock");
    if (!dock) return;

    function renderDock(data) {
      var aiOk = data && data.ai !== false;
      var syl = Number(data && data.syllabi) || 0;
      var saved = Number(data && data.saved) || 0;
      var rightText = syl > 0
        ? (syl + (syl === 1 ? " syllabus" : " syllabi"))
        : (saved + " saved");
      dock.innerHTML =
        '<span class="side-live-dot' + (aiOk ? " is-ok" : "") + '" aria-hidden="true"></span>' +
        '<span>' + (aiOk ? "AI Ready" : "AI off") + '</span>' +
        '<span class="side-status-count">' + rightText + '</span>';
    }

    var cached = null;
    try {
      var raw = sessionStorage.getItem("sq-side-status-v2");
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && Date.now() - parsed.ts < 45000) cached = parsed;
      }
    } catch (_) {}

    if (cached) {
      setTimeout(function () { renderDock(cached); }, 160);
    } else {
      var t0 = Date.now();
      var histPromise = (window.SterlingHistory && typeof window.SterlingHistory.list === "function")
        ? Promise.resolve(window.SterlingHistory.list()).catch(function () { return []; })
        : Promise.resolve([]);

      Promise.allSettled([
        fetch("/api/cia-setter/status", { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : {}; }),
        fetch("/api/syllabi", { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : {}; }),
        histPromise
      ]).then(function (res) {
        var st = (res[0] && res[0].status === "fulfilled" && res[0].value) || {};
        var sy = (res[1] && res[1].status === "fulfilled" && res[1].value) || {};
        var hi = (res[2] && res[2].status === "fulfilled" && res[2].value) || [];
        var sylList = Array.isArray(sy.syllabi) ? sy.syllabi : (Array.isArray(sy) ? sy : []);
        var savedCount = Array.isArray(hi) ? hi.length : 0;
        var payload = {
          ai: st.configured !== false && st.ai_ready !== false,
          syllabi: sylList.length,
          saved: savedCount,
          ts: Date.now()
        };
        try { sessionStorage.setItem("sq-side-status-v2", JSON.stringify(payload)); } catch (_) {}
        var wait = Math.max(0, 200 - (Date.now() - t0));
        setTimeout(function () { renderDock(payload); }, wait);
      });
    }

    window.addEventListener("sterling:result", function () {
      if (!window.SterlingHistory || typeof window.SterlingHistory.list !== "function") return;
      Promise.resolve(window.SterlingHistory.list()).then(function (items) {
        try {
          var cur = JSON.parse(sessionStorage.getItem("sq-side-status-v2") || '{"ai":true,"syllabi":0,"saved":0}');
          cur.saved = Array.isArray(items) ? items.length : 0;
          cur.ts = Date.now();
          sessionStorage.setItem("sq-side-status-v2", JSON.stringify(cur));
          renderDock(cur);
        } catch (_) {}
      }).catch(function () {});
    });
  }

  // 2. A thin line at the top while the next page loads
  function initPageTransitions() {
    var bar = null;

    function clearBar() { if (bar) { bar.remove(); bar = null; } }

    document.addEventListener("click", function (e) {
      var a = e.target && e.target.closest && e.target.closest("a[href]");
      if (!a || a.target || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.defaultPrevented) return;
      var href = a.getAttribute("href") || "";
      if (!href || href.charAt(0) === "#" || /^javascript:/i.test(href) || a.hasAttribute("download")) return;
      var url;
      try {
        url = new URL(href, location.href);
        if (url.origin !== location.origin || (url.pathname === location.pathname && url.search === location.search)) return;
      } catch (_) { return; }

      // Instant top progress ribbon
      if (!bar) {
        bar = document.createElement("div");
        bar.setAttribute("aria-hidden", "true");
        bar.style.cssText =
          "position:fixed;top:0;left:0;right:0;height:3px;z-index:9999;pointer-events:none;" +
          "background:#d9a441;transform-origin:left;transform:scaleX(0.18);transition:transform .38s " + EASE;
        document.body.appendChild(bar);
        requestAnimationFrame(function () { if (bar) bar.style.transform = "scaleX(0.78)"; });
      }
    });

    window.addEventListener("pagehide", clearBar);
    window.addEventListener("pageshow", clearBar);
    window.addEventListener("popstate", clearBar);
  }

  // 3. Tactile pointer spotlight on interactive cards
  function spotlight() {
    if (reduce || !window.matchMedia("(hover: hover)").matches) return;
    var sel = ".tool-card, .recent-card, .mw-item, .syl-lib-card, .spot";
    var activeCard = null;
    document.addEventListener("pointermove", function (e) {
      var el = e.target && e.target.closest && e.target.closest(sel);
      if (activeCard && activeCard !== el) {
        activeCard.style.removeProperty("--mx");
        activeCard.style.removeProperty("--my");
      }
      activeCard = el;
      if (!el) return;
      var r = el.getBoundingClientRect();
      el.style.setProperty("--mx", Math.round((e.clientX - r.left) / window.uiSize()) + "px");
      el.style.setProperty("--my", Math.round((e.clientY - r.top) / window.uiSize()) + "px");
    }, { passive: true });
  }

  // 4. Staggered reveal for newly generated AI results
  var RESULTS = [
    "#ciaThread", "#evalThread", "#fbThread", "#platThread", "#pptThread", "#packPreview",
    "#refPapers", "#refBackground", "#refWeb", "#rubTable", "#sylUnits", "#sylResults", "#sylPlanOut"
  ];
  var lastAct = { el: null, t: 0 };
  function noteAct(e) { lastAct = { el: e.target, t: Date.now() }; }
  function regionOf(el) { return el.closest("section, aside, form, [class$='-card']") || el.parentElement || el; }
  function skipNode(n) {
    if (n.nodeType !== 1 || /^(SCRIPT|STYLE|TEMPLATE|LINK)$/.test(n.tagName) || n.hidden) return true;
    var c = typeof n.className === "string" ? n.className : "";
    return /(^|\s)(ui-loader|[\w-]*skel[\w-]*|[\w-]*empty[\w-]*)(\s|$)/.test(c);
  }
  function reveal(nodes) {
    nodes.slice(0, 12).forEach(function (el, i) {
      if (!el.animate) return;
      el.animate(
        [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
        { duration: 340, delay: i * 40, easing: EASE, fill: "backwards" }
      );
    });
  }
  function watchResults() {
    if (reduce || !window.MutationObserver) return;
    document.addEventListener("pointerdown", noteAct, true);
    document.addEventListener("keydown", noteAct, true);
    RESULTS.forEach(function (sel) {
      document.querySelectorAll(sel).forEach(function (box) {
        new MutationObserver(function (records) {
          var added = [];
          records.forEach(function (r) { r.addedNodes.forEach(function (n) { if (!skipNode(n)) added.push(n); }); });
          if (!added.length) return;
          if (box.contains(document.activeElement) && document.activeElement !== document.body) return;
          if (Date.now() - lastAct.t < 1500 && lastAct.el && regionOf(box).contains(lastAct.el)) return;
          if (added.length === 1 && added[0].children.length > 2) {
            reveal(Array.prototype.filter.call(added[0].children, function (c) { return !skipNode(c); }));
          } else {
            reveal(added);
          }
        }).observe(box, { childList: true });
      });
    });
  }

  // 5. Contextual typewriter placeholders
  var EXAMPLES = {
    home: [
      "unit 2 marketing question paper, 20 marks",
      "class pack on segmentation for MBA, 60 min",
      "slides on GST with Indian examples",
      "rubric for a case analysis, 20 marks",
      "mark business economics answers, 20 marks",
      "case study on Zomato for marketing"
    ],
    cia: ["unit 2 marketing question paper, 20 marks", "MCQ test on cost accounting, 10 questions", "CIA on financial management unit 3, 30 marks"],
    cp: ["class on segmentation for MBA, 60 min", "lesson on time value of money, BBA, 45 min", "class on consumer behaviour with a Swiggy case"],
    ppt: ["slides on segmentation with Indian examples", "8 slides on GST for B.Com", "teaching script on leadership styles, 50 min"],
    plat: ["case study on Zomato for marketing", "group activity on negotiation, 20 min", "assignment on supply chain for MBA"],
    eval: ["mark business economics answers, 20 marks", "mark unit 3 accounting answers, 10 marks each", "check answers on marketing mix, 15 marks"],
    fb: ["feedback on marketing assignment, 150 words", "encouraging feedback on a project report", "feedback on case analysis, 100 words"],
    ref: ["market segmentation in India", "behavioural finance", "consumer behaviour in rural markets", "GST impact on small businesses"],
    rub: ["marketing plan presentation, 20 marks, 4 levels", "case analysis, 10 marks", "group project report, 25 marks", "reflective journal, 3 levels"],
    syl: ["segmentation", "unit 3", "time value of money", "course outcomes"]
  };
  function typewriter(input, list) {
    var base = input.getAttribute("placeholder") || "";
    var pre = (/^(.*?e\.g\.\s+)/i.exec(base) || ["", ""])[1];
    var first = base.slice(pre.length);
    var items = [first].concat(list.filter(function (x) { return x.toLowerCase() !== first.toLowerCase(); }));
    if (items.length < 2) return;
    var i = 0, shown = first, phase = "hold";
    function set(t) { input.setAttribute("placeholder", pre + t); }
    function busy() { return document.hidden || input.value || document.activeElement === input || document.documentElement.classList.contains("motion-off"); }
    function tick() {
      if (busy()) { set(items[i]); shown = items[i]; phase = "hold"; return setTimeout(tick, 900); }
      if (phase === "hold") { phase = "erase"; return setTimeout(tick, 2600); }
      if (phase === "erase") {
        if (shown.length) { shown = shown.slice(0, -1); set(shown); return setTimeout(tick, 15); }
        i = (i + 1) % items.length; phase = "type"; return setTimeout(tick, 220);
      }
      if (shown.length < items[i].length) { shown = items[i].slice(0, shown.length + 1); set(shown); return setTimeout(tick, 36 + Math.random() * 34); }
      phase = "hold"; return tick();
    }
    setTimeout(tick, 1800);
  }
  function placeholders() {
    if (reduce) return;
    var key = pageKey();
    var inputs = document.querySelectorAll(".ask-input, #refQuery, #rubQuery, #sylQuery");
    inputs.forEach(function (input) {
      if (input.dataset.typewriter) return;
      input.dataset.typewriter = "1";
      var bar = input.closest(".ask-bar--home");
      typewriter(input, EXAMPLES[bar ? "home" : key] || []);
    });
  }

  // 6. Count up numeric KPIs
  function countUp() {
    if (reduce) return;
    document.querySelectorAll(".adm-stat b").forEach(function (el) {
      var n = parseInt(el.textContent, 10);
      if (!(n > 0 && n < 100000) || String(n) !== el.textContent.trim()) return;
      var t0 = performance.now();
      (function step(now) {
        var p = Math.min(1, (now - t0) / 720);
        el.textContent = String(Math.round(n * (1 - Math.pow(1 - p, 3))));
        if (p < 1) requestAnimationFrame(step);
      })(t0);
    });
  }

  function init() {
    initSidebarStatus();
    initPageTransitions();
    spotlight();
    watchResults();
    countUp();
    setTimeout(placeholders, 0);
    window.addEventListener("load", placeholders);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
