/* Home: the greeting, recent work, the main picture and the line through the semester.
   Movement uses Anime.js (static/vendor). Looping stops for "reduce motion", and with the Pause button. */
(function () {
  "use strict";
  var root = document.documentElement;
  var $ = function (id) { return document.getElementById(id); };
  var all = function (sel, box) { return Array.prototype.slice.call((box || document).querySelectorAll(sel)); };
  var esc = function (t) { return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var reduceQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  function still() { return reduceQuery.matches || root.classList.contains("motion-off"); }

  /* ---------------- greeting and college ---------------- */
  var now = new Date(), h = now.getHours();
  var hello = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
  var prof = window.SterlingProfile ? SterlingProfile.get() : {};
  $("greeting").textContent = prof.teacher ? hello + ", " + prof.teacher : hello;
  if (window.SterlingProfile && !SterlingProfile.isSet()) $("setupBanner").hidden = false;

  /* ---------------- AI state: only said when something is off ---------------- */
  function aiSays(text) { $("aiStatusText").textContent = text; $("aiStatus").hidden = false; }
  fetch("/api/cia-setter/status")
    .then(function (r) { return r.json(); })
    .then(function (s) {
      if (!s.configured) aiSays("AI writing is off until an AI key is added.");
    })
    .catch(function () { aiSays("The server can’t be reached. Check your connection, then reload."); });

  /* ---------------- the next step, and recent work ---------------- */
  document.addEventListener("DOMContentLoaded", function () {
    var sec = $("recentSection"), H = window.SterlingHistory, N = window.SterlingNext, up = $("pickUp");
    function pickUp(tool, href, small, big) {
      up.innerHTML = '<span class="scene" data-scene="' + tool + '" aria-hidden="true"></span><span><span>' + esc(small) + "</span><b>" + esc(big) + "</b></span>" +
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';
      up.href = href; up.dataset.tool = tool; up.hidden = false;
    }
    H.list().then(function (items) {
      if (!items.length) { sec.hidden = true; pickUp("syllabus", "/syllabus", "Start here", N.DO.syllabus); return; }
      var last = items[0], n = N.after(last.tool, last.id);
      if (n) pickUp(n.tool, n.href, last.title, "Next: " + n.label);
      $("recentGrid").innerHTML = items.slice(0, 4).map(function (it) {
        var tool = H.TOOLS[it.tool] || { label: it.tool }, scene = it.tool === "batch" ? "evaluator" : it.tool;
        return '<a class="work" href="' + esc(H.openUrl(it)) + '"><span class="scene" data-scene="' + esc(scene) + '" aria-hidden="true"></span><strong>' + esc(it.title) + "</strong><span>" + esc(tool.label) + ", " + esc(H.formatWhen(it.updatedAt)) + "</span></a>";
      }).join("");
    }).catch(function () { sec.hidden = true; });
  });

  /* ---------------- the line: drawn through the six main tools as you scroll, with a sheet of paper at its tip ---------------- */
  document.addEventListener("DOMContentLoaded", function () {
    var box = $("journey"), svg = box.querySelector(".line"), done = svg.querySelector(".line-done"), ahead = svg.querySelector(".line-ahead"), paper = box.querySelector(".line-sheet");
    var stops = [], table = [], total = 0, at = 0, running = false;

    function lay() {
      var z = window.uiSize(), o = box.getBoundingClientRect(), narrow = window.uiWidth() < 900, pts = [];
      stops = all(".stop", box).filter(function (a) { return !a.hidden && a.offsetParent; }).map(function (a) {
        var r = a.querySelector(".scene").getBoundingClientRect(), s = a.closest(".zone").getBoundingClientRect();
        return { el: a, x: (r.left + r.width / 2 - o.left) / z, y: (r.top + r.height / 2 - o.top) / z, h: r.height / z, zone: a.closest(".zone"), top: (s.top - o.top) / z };
      });
      if (!stops.length) return;
      stops.forEach(function (s, i) {
        var p = stops[i - 1];
        if (!p) pts.push([s.x, narrow ? s.y : s.y + s.h / 2 - 24]);
        else if (p.zone === s.zone) pts.push([s.x, s.y]);
        else if (narrow) pts.push([9, p.y], [9, s.y], [s.x, s.y]);                // round the side of the helpers
        else pts.push([p.x, s.top], [s.x, s.top], [s.x, s.y]);                    // along the edge between two colours
      });
      var R = narrow ? 24 : 56, d = "M" + pts[0];
      for (var i = 1; i < pts.length; i++) {
        var a = pts[i - 1], b = pts[i], c = pts[i + 1], len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        if (!c) { d += "L" + b; break; }
        var m = Math.hypot(c[0] - b[0], c[1] - b[1]) || 1, k = Math.min(R, len / 2, m / 2);
        d += "L" + [b[0] - (b[0] - a[0]) / len * k, b[1] - (b[1] - a[1]) / len * k] + "Q" + b + " " + [b[0] + (c[0] - b[0]) / m * k, b[1] + (c[1] - b[1]) / m * k];
      }
      svg.setAttribute("viewBox", "0 0 " + o.width / z + " " + o.height / z);
      done.setAttribute("d", d); ahead.setAttribute("d", d);
      total = done.getTotalLength(); table = [];
      for (var l = 0; l <= total; l += 12) { var q = done.getPointAtLength(l); table.push([l, q.x, q.y]); }
      stops.forEach(function (s) { s.at = table.reduce(function (best, q) { var far = Math.hypot(q[1] - s.x, q[2] - s.y); return far < best[0] ? [far, q[0]] : best; }, [1e9, 0])[1]; });
      done.style.strokeDasharray = total;
      draw();
    }
    function target() {
      var z = window.uiSize(), y = (window.innerHeight * 0.62 - box.getBoundingClientRect().top) / z;
      if (still() || window.innerHeight + window.scrollY >= root.scrollHeight - 4) return total;
      for (var i = table.length - 1; i >= 0; i--) if (table[i][2] <= y) return table[i][0];
      return 0;
    }
    function draw() {
      if (still()) at = total;
      var p = done.getPointAtLength(at), before = done.getPointAtLength(Math.max(0, at - 6));
      done.style.strokeDashoffset = total - at;
      paper.style.transform = "translate(" + p.x + "px," + p.y + "px) rotate(" + Math.max(-12, Math.min(12, (p.x - before.x) * 2.5)) + "deg)";
      stops.forEach(function (s) { s.el.classList.toggle("is-met", at >= s.at - 14); });
    }
    function step() {
      var gap = target() - at;
      if (Math.abs(gap) < 1) { at += gap; draw(); running = false; return; }
      at += Math.sign(gap) * Math.min(Math.abs(gap) * 0.12 + 0.5, 46);
      draw();
      requestAnimationFrame(step);
    }
    function wake() { if (!running && table.length) { running = true; requestAnimationFrame(step); } }
    new ResizeObserver(function () { lay(); wake(); }).observe(box);
    window.addEventListener("scroll", wake, { passive: true });
    reduceQuery.addEventListener("change", wake);
    $("motionBtn").addEventListener("click", wake);
  });

  /* ---------------- the main picture ---------------- */
  var SHOW = {
    cia: [3, "Question Paper"],
    ppt: [1, "Slides & Teaching Script"],
    evaluator: [4, "Mark Answer Sheets"],
    classpack: [1, "Class Pack"],
    syllabus: [0, "My Syllabus"],
    rubric: [3, "Rubric Builder"],
    feedback: [4, "Assignment Feedback"],
    references: [0, "References"],
    platform: [1, "Teaching Assistant"],
    simulator: [2, "Business Simulator"],
    explorer: [2, "Math in Business"]
  };
  var STEP_TOOL = ["syllabus", "ppt", "simulator", "cia", "evaluator"];
  var STEP_CAT = ["plan", "prepare", "inclass", "assess", "assess"];
  var START = [0, 4700, 10300, 15500, 22400, 28400];     // when each step begins, in ms; the last is the loop
  var READY = [3600, 9200, 14400, 21300, 27400];         // when each step's picture is complete

  var art = $("stageArt"), stage = $("homeStage");
  var topicText = art.querySelector("[data-topic]");
  var steps = all(".stage-steps button"), fills = steps.map(function (b) { return b.firstElementChild; });
  var q = function (sel) { return all(sel, art); };
  var doc = function (n, sel) { return all('[data-doc="' + n + '"] ' + sel, art); };
  var tl, step = -1, tool = null, asked = null, onScreen = true, jump = null;

  // Everything that has no plain CSS property is kept here, moved by the timeline and drawn by paint().
  var S = { x: 68, y: 28, w: 324, h: 330, tx: 140, ty: 140, ts: 1, marks: 0, score: 0, px: 108, py: 150 };
  var sheet = [$("stSheet"), $("stClipRect"), $("stShadow")];

  function caption(id) {
    if (tool === id) return;
    tool = id;
    $("heroName").textContent = SHOW[id][1];
    $("heroLine").textContent = (asked && asked.text) || "";
    if (!still()) anime.animate(".stage-foot strong", { opacity: [0, 1], translateY: [10, 0], duration: 620, ease: "outExpo" });
  }

  function paint() {
    sheet.forEach(function (r, i) {
      r.setAttribute("x", S.x); r.setAttribute("y", S.y + (i === 2 ? 5 : 0)); r.setAttribute("width", S.w); r.setAttribute("height", S.h);
    });
    $("stTopic").setAttribute("transform", "translate(" + S.tx + " " + S.ty + ") scale(" + S.ts + ")");
    $("stPen").setAttribute("transform", "translate(" + S.px + " " + S.py + ")");
    $("stMax").textContent = Math.round(S.marks * ((asked && asked.marks) || 20));
    $("stScore").textContent = Math.round(S.score);
    $("stRing").style.strokeDashoffset = 1 - S.score / 20;
    var t = tl ? tl.currentTime : READY[3], n = 0;
    while (n < 4 && t >= START[n + 1] - 350) n++;
    fills.forEach(function (f, i) { f.style.transform = "scaleX(" + (i < n ? 1 : i > n ? 0 : Math.min(1, Math.max(0, (t - START[i]) / (START[i + 1] - START[i])))) + ")"; });
    if (n !== step) {
      step = n;
      $("homeHero").dataset.cat = STEP_CAT[n];
      steps.forEach(function (b, i) { b.setAttribute("aria-pressed", i === n ? "true" : "false"); });
      if (!jump && !(tool && asked)) caption(STEP_TOOL[n]);
    }
  }

  function build() {
    var MOVE = "inOutQuart", OUT = "outExpo", D = 950;
    var width = topicText.getComputedTextLength();
    var mid = function (cx, scale) { return cx - width * scale / 2; };
    tl = anime.createTimeline({ autoplay: false, loop: true, defaults: { ease: OUT, duration: 700 }, onRender: paint });
    var add = function (target, props, at) { tl.add(target, props, at); };
    // a page's contents leave just before the sheet changes shape
    var leave = function (n, at) { add('#stageArt [data-doc="' + n + '"]', { opacity: [1, 0], duration: 320, ease: "inQuad" }, at); };
    var enter = function (n, at) { add('#stageArt [data-doc="' + n + '"]', { opacity: [0, 1], duration: 10 }, at); };
    var draw = function (els, at, ms, gap, ease) { add(els, { strokeDashoffset: [1, 0], duration: ms, delay: gap ? anime.stagger(gap) : 0, ease: ease || "inOutQuad" }, at); };
    var stagger = function (els, at, gap, from) { add(els, { opacity: [0, 1], translateX: [from || 0, 0], translateY: [from ? 0 : 9, 0], delay: anime.stagger(gap) }, at); };

    /* 1. The syllabus: unit 2 is highlighted and tied to the course outcomes it covers */
    var t = START[0];
    add('#stageArt [data-doc="0"]', { opacity: [0, 1], duration: 10 }, t);
    draw(doc(0, ".st-rule"), t + 60, 800);
    stagger(doc(0, ".st-row"), t + 160, 75, -10);
    add("#stMark", { scaleX: [0, 1], duration: 620, ease: "inOutQuart" }, t + 1350);
    draw(doc(0, ".st-link"), t + 2000, 760, 150, "inOutCubic");

    /* 2. The unit lifts off and becomes the title of a slide; the market splits into its four bases */
    t = START[1];
    leave(0, t - 420);
    add(S, { x: 30, y: 22, w: 400, h: 232, duration: D, ease: MOVE }, t - 300);
    add(S, { tx: 54, ty: 62, ts: 17 / 12, duration: D + 120, ease: MOVE }, t - 380);
    enter(1, t + 60);
    draw(doc(1, ".st-rule"), t + 180, 620);
    add(".st-deck", { opacity: [0, 1], duration: 200, ease: "linear" }, t + 620);
    add(".st-deck .st-sheet-c", { translateY: [26, 0], duration: 800 }, t + 620);
    add(".st-deck .st-sheet-b", { translateY: [40, 0], duration: 900 }, t + 700);
    add(doc(1, ".st-wedge"), { scale: [0, 1], rotate: [-95, 0], duration: 1000, delay: anime.stagger(80), ease: "outExpo" }, t + 220);
    [[1, -1], [1, 1], [-1, 1], [-1, -1]].forEach(function (d, k) {
      add(doc(1, ".st-wedge")[k], { translateX: [0, 4 * d[0]], translateY: [0, 4 * d[1]], duration: 620, ease: "outBack(2.4)" }, t + 1150 + k * 60);
    });
    stagger(doc(1, ".st-base"), t + 520, 110, 16);
    add(".st-notes", { opacity: [0, 1], translateY: [14, 0] }, t + 1000);
    draw(q(".st-notes path"), t + 1150, 1900, 0, "inOutSine");
    // targeting: the pointer runs down the list and settles on one group
    add("#stPick", { scaleX: [0, 1], duration: 420, ease: "inOutQuart" }, t + 2250);
    [0, 1, 2].forEach(function (k) {
      var at = t + 2250 + k * 620;
      if (k) add("#stPick", { translateY: [(k - 1) * 30, k * 30], duration: 420, ease: "inOutCubic" }, at);
      add(doc(1, ".w-on")[k], { opacity: [0, 1], duration: 220, ease: "linear" }, at + (k ? 160 : 0));
      if (k < 2) add(doc(1, ".w-on")[k], { opacity: [1, 0], duration: 260, ease: "linear" }, at + 760);
    });
    add(doc(1, ".st-wedge")[2], { translateX: [-4, -13], translateY: [4, 13], duration: 720, ease: "outBack(3)" }, t + 3650);

    /* 3. The same unit, played live: three teams overtake each other */
    t = START[2];
    leave(1, t - 420);
    add(".st-notes", { opacity: [1, 0], translateY: [0, 10], duration: 320, ease: "inQuad" }, t - 420);
    add(".st-deck .st-sheet-c", { translateY: [0, 26], duration: 340, ease: "inQuad" }, t - 420);
    add(".st-deck .st-sheet-b", { translateY: [0, 40], duration: 340, ease: "inQuad" }, t - 420);
    add(".st-deck", { opacity: [1, 0], duration: 60, ease: "linear" }, t - 110);
    add(S, { x: 24, y: 48, w: 412, h: 268, duration: D, ease: MOVE }, t - 300);
    add(S, { tx: 48, ty: 80, ts: 16 / 12, duration: D, ease: MOVE }, t - 340);
    enter(4, t + 60);
    draw(doc(4, ".st-rule"), t + 180, 600);
    var teams = doc(4, ".st-team"), bars = doc(4, ".st-bar");
    stagger(teams, t + 220, 90, -12);
    [[0.3, 0.58, 0.82], [0.44, 0.52, 0.64], [0.22, 0.7, 0.95]].forEach(function (w, i) {
      add(bars[i], { scaleX: [0, w[0]], duration: 900 }, t + 620 + i * 60);
      add(bars[i], { scaleX: [w[0], w[1]], duration: 900, ease: "inOutCubic" }, t + 1900);
      add(bars[i], { scaleX: [w[1], w[2]], duration: 900, ease: "inOutCubic" }, t + 2950);
    });
    // places on the board: A B C -> C A B
    [[0, 60], [0, 60], [0, -120]].forEach(function (y, i) {
      add(teams[i], { translateY: y, duration: 820, ease: "inOutQuart" }, t + 2150);
    });
    add(".st-flag", { opacity: [0, 1], translateX: [397, 397], translateY: [128, 148], scale: [0.2, 1], duration: 700, ease: "outBack(2.6)" }, t + 3750);

    /* 4. Then it folds into a question paper, written line by line while the marks add up to the total */
    t = START[3];
    leave(4, t - 420);
    add(S, { x: 90, y: 24, w: 280, h: 300, duration: D, ease: MOVE }, t - 300);
    add(S, { tx: mid(230, 11.4 / 12), ty: 73, ts: 11.4 / 12, duration: D, ease: MOVE }, t - 340);
    enter(2, t + 20);
    add(doc(2, ".t-h, .t-h ~ text:not(.st-sec, .st-q, .st-qm)"), { opacity: [0, 1], translateY: [9, 0], delay: anime.stagger(60) }, t + 60);
    draw(doc(2, ".st-rule"), t + 260, 700);
    var lines = doc(2, ".st-q"), marks = doc(2, ".st-qm"), secs = doc(2, ".st-sec");
    add([secs[0], secs[1]], { opacity: [0, 1], duration: 400 }, t + 820);
    add([secs[2], secs[3]], { opacity: [0, 1], duration: 400 }, t + 3900);
    add("#stPen", { opacity: [0, 1], duration: 160, ease: "linear" }, t + 900);
    var at = t + 1000, sum = 0;
    lines.forEach(function (line, i) {
      var y = +line.getAttribute("y"), len = line.getComputedTextLength(), ms = 300 + len * 1.15;
      if (i === 5) at += 260;
      add(S, { px: 108, py: y, duration: i ? 170 : 1, ease: "inOutQuad" }, at - (i ? 170 : 1));
      add(S, { px: 108 + len, duration: ms, ease: "inOutSine" }, at);
      add(line, { clipPath: ["inset(-20% 100% -30% 0%)", "inset(-20% 0% -30% 0%)"], duration: ms, ease: "inOutSine" }, at);
      sum += i === 5 ? 0.5 : 0.1;
      add(marks[i], { opacity: [0, 1], translateX: [-9, 0], duration: 460, ease: "outBack(2.2)" }, at + ms - 60);
      add(S, { marks: sum, duration: 340, ease: "outQuad" }, at + ms);
      at += ms + 190;
    });
    add("#stPen", { opacity: [1, 0], duration: 240, ease: "linear" }, at - 120);
    // the separate answer key slides out from behind
    add(".st-key", { opacity: [0, 1], duration: 10 }, at);
    add(".st-key", { translateX: [0, 48], translateY: [0, 6], rotate: [0, 3.5], duration: 900, ease: "outBack(1.3)" }, at);
    draw(q(".st-key .st-tick"), at + 420, 300, 90);

    /* 5. The paper comes back answered: ticked, scored and entered in the register */
    t = START[4];
    leave(2, t - 420);
    add(".st-key", { translateX: [48, 0], translateY: [6, 0], rotate: [3.5, 0], duration: 420, ease: "inCubic" }, t - 480);
    add(".st-key", { opacity: [1, 0], duration: 40, ease: "linear" }, t - 80);
    add(S, { x: 40, y: 22, w: 250, h: 340, duration: D, ease: MOVE }, t - 300);
    add(S, { tx: 58, ty: 50, ts: 11 / 12, duration: D, ease: MOVE }, t - 340);
    enter(3, t + 60);
    draw(doc(3, ".st-rule"), t + 160, 600);
    stagger(doc(3, "text.t-b"), t + 180, 45);
    draw(doc(3, ".st-hand"), t + 240, 620, 75, "inOutSine");
    add(".st-score", { opacity: [0, 1], duration: 500, ease: "linear" }, t + 700);
    var got = 0;
    [2, 1, 2, 2, 1, 7].forEach(function (m, i) {
      var a = t + 1750 + i * 360;
      got += m;
      draw(doc(3, ".st-given")[i], a, 260, 0, "outQuad");
      add(doc(3, ".t-g")[i], { opacity: [0, 1], scale: [0.3, 1], duration: 480, ease: "outBack(3)" }, a + 110);
      add(S, { score: got, duration: 420, ease: "outCubic" }, a + 120);
    });
    add(".st-reg > text", { opacity: [0, 1], duration: 400, ease: "linear" }, t + 1200);
    add(".st-regrow.q", { opacity: [0, 1], translateY: [12, 0], delay: anime.stagger(80) }, t + 1250);
    add(".st-regrow:not(.q)", { opacity: [0, 1], translateX: [-46, 0], duration: 760, ease: "outBack(1.4)" }, t + 4100);

    /* and back to the syllabus */
    t = START[5];
    leave(3, t - 760);
    add(".st-score", { opacity: [1, 0], duration: 320, ease: "inQuad" }, t - 760);
    add(S, { x: 68, y: 28, w: 324, h: 330, duration: 740, ease: MOVE }, t - 745);
    add(S, { tx: 140, ty: 140, ts: 1, duration: 740, ease: MOVE }, t - 745);
    tl.init();
  }

  function play() {
    if (tl && !still() && onScreen && !jump && !(asked && tl.currentTime >= READY[SHOW[tool][0]])) tl.play();
    else if (tl) tl.pause();
  }

  // Wind the picture forwards or backwards to a step instead of cutting to it.
  function go(n, id) {
    if (!tl) return;
    tl.pause();
    if (jump) jump.pause();
    var to = still() ? READY[n] : START[n] + (n ? 260 : 0), head = { t: tl.currentTime };
    if (still()) { jump = null; tl.seek(to); caption(id); return; }
    caption(id);
    jump = anime.animate(head, {
      t: to, duration: 760, ease: "inOutCubic",
      onUpdate: function () { tl.seek(head.t); },
      onComplete: function () { jump = null; play(); }
    });
  }

  steps.forEach(function (b, i) { b.addEventListener("click", function () { if (asked) example(); go(i, STEP_TOOL[i]); }); });

  // Typing in the search box: the picture turns to that tool. Slides and papers also take on the details that were
  // understood, and drop the sample's own questions, which would not belong to the request.
  var plain = all("[data-course], [data-topic], [data-time], [data-own]", art).map(function (el) { return [el, el.textContent]; });
  var filled = "";
  function fill(f) {
    var key = f ? JSON.stringify(f) : "";
    if (key === filled) return;
    filled = key;
    var unit = f && f.unit ? "Unit " + f.unit : "";
    var own = f && {
      course: f.subject || "Your course",
      topic: f.topic || f.unitTitle || unit || f.subject || "Your topic",
      time: f.duration ? f.duration + " min" : "45 min"
    };
    plain.forEach(function (p) {
      var el = p[0], d = el.dataset, text = p[1];
      if (own) text = "own" in d ? d.own.replace("{unit}", unit || "your syllabus") : own["course" in d ? "course" : "topic" in d ? "topic" : "time"];
      el.textContent = text.length > 40 ? text.slice(0, 38).trim() + "…" : text;
    });
    if (!tl) return;
    var at = tl.currentTime;      // the new words have new widths, so lay the movement out again
    tl.revert();
    build();
    tl.seek(at);
  }
  function example() {
    asked = null; tool = null; step = -1;
    $("stageTag").textContent = "Example";
    fill(null);
  }
  window.addEventListener("sterling:suggest", function (e) {
    var hit = e.detail.query.trim() && e.detail.items.filter(function (s) { return SHOW[s.tool] && s.type !== "recent" && s.fields; })[0];
    if (!hit) {
      if (asked) { example(); paint(); play(); }
      return;
    }
    var f = hit.fields, n = SHOW[hit.tool][0], same = asked && tool === hit.tool, own = n === 1 || n === 3;
    asked = {
      text: [f.subject, f.unit && "Unit " + f.unit, f.topic, f.marks && f.marks + " marks", f.duration && f.duration + " min"].filter(Boolean).join(", "),
      marks: f.marks
    };
    $("stageTag").textContent = own ? "Your request" : "Example";
    fill(own ? f : null);
    if (same) { $("heroLine").textContent = asked.text; paint(); return; }
    tool = null;
    go(n, hit.tool);
  });
  setInterval(function () { if (asked && tl && !tl.paused) play(); }, 120);   // a typed request stops on its finished picture

  /* Pause button: remembered on this device */
  var btn = $("motionBtn");
  function motion() {
    var off = root.classList.contains("motion-off");
    btn.setAttribute("aria-pressed", off ? "true" : "false");
    btn.setAttribute("aria-label", off ? "Play the animations" : "Pause the animations");
  }
  btn.addEventListener("click", function () {
    var off = root.classList.toggle("motion-off");
    try { localStorage.setItem("sq-motion", off ? "off" : "on"); } catch (e) {}
    motion();
    if (jump) { jump.pause(); jump = null; }
    play();
  });
  motion();

  // The letters are measured to place them, so wait for the fonts (or go ahead after a moment without them).
  Promise.race([document.fonts ? document.fonts.load('12px "Figtree"') : 0, new Promise(function (r) { setTimeout(r, 1500); })]).then(function () {
    build();
    stage.classList.add("is-ready");
    if (still()) { tl.seek(READY[3]); paint(); }
    else play();
    if (window.IntersectionObserver) new IntersectionObserver(function (es) { onScreen = es[es.length - 1].isIntersecting; play(); }).observe(stage);
    reduceQuery.addEventListener("change", play);
    window.homeStage = { seek: function (t) { tl.pause(); tl.seek(t); } };   // used by the browser checks
  });
})();
