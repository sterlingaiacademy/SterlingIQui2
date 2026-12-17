/* Professor Sterling: more than one pose per page.
   Every tool header, empty state and small professor tile gets a few fitting poses from the cast sheet
   (static/sprites/prof_sterling_cast_sprite.svg, rows listed in tools/mascot/build_sprites.py) and
   switches between them every few seconds. The switch is instant: every professor sheet is loaded and
   decoded up front, so a new pose never shows an empty gap. With reduced motion he just picks one. */
(function () {
  "use strict";

  var ROWS = {
    syllabus: 0, references: 1, classpack: 2, ppt: 3, platform: 4, cia: 5, evaluator: 6, feedback: 7,
    rubric: 8, simulator: 9, explorer: 10, archive: 11, wave: 12, thumbsup: 13, thinking: 14, reading: 15,
    coffee: 16, glasses: 17, tablet: 18, watch: 19, chalkboard: 20, lectern: 21, laughing: 22, idea: 23,
    diploma: 24, globe: 25, calculator: 26, phone: 27, calendar: 28, piechart: 29, papers: 30, redpen: 31,
    clapping: 32, present: 33, namaste: 34
  };

  // The tool's own pose first, then poses that suit the same job.
  var VARIANTS = {
    syllabus:   ["syllabus", "calendar", "reading", "thinking"],
    references: ["references", "globe", "reading", "glasses"],
    classpack:  ["classpack", "idea", "present", "tablet"],
    ppt:        ["ppt", "chalkboard", "lectern", "present"],
    platform:   ["platform", "tablet", "thinking", "phone"],
    cia:        ["cia", "papers", "watch", "calculator"],
    evaluator:  ["evaluator", "redpen", "thumbsup", "papers"],
    feedback:   ["feedback", "phone", "laughing", "thumbsup"],
    rubric:     ["rubric", "piechart", "glasses", "redpen"],
    simulator:  ["simulator", "clapping", "diploma", "wave"],
    explorer:   ["explorer", "calculator", "piechart", "idea"],
    archive:    ["archive", "papers", "coffee", "diploma"]
  };

  // Page header / empty-state class prefix -> tool
  var HOSTS = { syl: "syllabus", ref: "references", cp: "classpack", ppt: "ppt", plat: "platform",
                cia: "cia", eval: "evaluator", fb: "feedback", rub: "rubric", sim: "simulator" };

  var EVERY = 7000;   // ms between poses
  var keep = [];      // decoded sheets stay referenced so the browser keeps them ready

  // Load and decode every professor sheet the stylesheets mention, so switching poses or sheets
  // (the home page moves between the idle and pose sheets) is instant.
  function preloadSheets() {
    var seen = {};
    Array.prototype.forEach.call(document.styleSheets, function (sheet) {
      var rules;
      try { rules = sheet.cssRules; } catch (e) { return; }
      if (!rules) return;
      Array.prototype.forEach.call(rules, function scan(rule) {
        if (rule.cssRules) Array.prototype.forEach.call(rule.cssRules, scan);
        var text = rule.cssText || "";
        var re = /url\(["']?([^"')]*prof_sterling_[^"')]*)["']?\)/g, m;
        while ((m = re.exec(text))) {
          if (seen[m[1]]) continue;
          seen[m[1]] = 1;
          var img = new Image();
          img.decoding = "async";
          img.src = m[1];
          if (img.decode) img.decode().catch(function () {});
          keep.push(img);
        }
      });
    });
  }

  function start() {
    preloadSheets();
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var items = [];

    Object.keys(HOSTS).forEach(function (k) {
      document.querySelectorAll("." + k + "-header, ." + k + "-empty").forEach(function (el) {
        items.push({ el: el, tool: HOSTS[k], pseudo: true });
      });
    });
    document.querySelectorAll(".prof-owl-cast[data-cast]").forEach(function (el) {
      if (el.id === "heroSprite") return;           // the home page runs its own tour
      items.push({ el: el, tool: el.getAttribute("data-cast"), pseudo: false });
    });

    items = items.filter(function (it) { return VARIANTS[it.tool]; });
    if (!items.length) return;

    function show(it) {
      var row = ROWS[it.list[it.idx]];
      if (it.pseudo) it.el.style.setProperty("--pv-row", row);
      else it.el.style.setProperty("--cast-row", row);
    }

    items.forEach(function (it) {
      it.list = VARIANTS[it.tool];
      it.idx = Math.floor(Math.random() * it.list.length);
      it.visible = true;
      show(it);
    });
    if (reduce) return;

    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          items.forEach(function (it) { if (it.el === e.target) it.visible = e.isIntersecting; });
        });
      });
      items.forEach(function (it) { io.observe(it.el); });
    }

    // Each one keeps its own rhythm so they don't all change at the same moment.
    items.forEach(function (it, n) {
      setTimeout(function () {
        setInterval(function () {
          if (document.hidden || !it.visible) return;
          if (it.pseudo && getComputedStyle(it.el, it.el.className.indexOf("-empty") > -1 ? "::before" : "::after").content === "none") return;
          it.idx = (it.idx + 1) % it.list.length;
          show(it);
        }, EVERY);
      }, 1500 + ((n * 1700) % EVERY) + Math.random() * 1200);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
