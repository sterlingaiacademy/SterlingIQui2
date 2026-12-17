/* The sheet on the right of a tool page. While the form is being filled it is written up like the thing the tool will
   make: the words appear as they are typed and a line is drawn for each part that is ready. Nothing is sent anywhere. */
(function () {
  "use strict";
  var val = function (id) { var el = document.getElementById(id); return el ? String(el.value || "").trim() : ""; };
  var tail = function (id, after) { var v = val(id); return v && v + after; };
  var lines = function (id) { return val(id).split(/\n+/).filter(function (l) { return l.trim(); }).length; };
  // title and sub: the words on the sheet; left and right: the row under them; ready: how many lines are drawn, out of 8
  var PAGES = {
    cia: { kind: "paper", title: function () { return val("courseInput"); }, sub: function () { return val("unitInput"); }, left: function () { return tail("durationInput", " min"); }, right: function () { return tail("marksInput", " marks"); },
      ready: function () { return Math.min(6, lines("cosInput") * 2) + (val("marksInput") ? 1 : 0) + (val("durationInput") ? 1 : 0); } },
    classpack: { kind: "paper", title: function () { return val("cpSubject"); }, sub: function () { return val("cpTopic"); }, left: function () { return tail("cpDuration", " min"); }, right: function () { return val("cpProg"); },
      ready: function () { return (val("cpSubject") ? 3 : 0) + (val("cpTopic") ? 4 : 0) + (val("cpDuration") ? 1 : 0); } },
    ppt: { kind: "slide", title: function () { return val("topicInput"); }, sub: function () { return val("subjectInput"); }, count: 4,
      ready: function () { return (val("topicInput") ? 2 : 0) + (val("subjectInput") ? 1 : 0) + (val("promptInput") ? 1 : 0); } },
    evaluator: { kind: "paper", title: function () { return val("subjectInput"); }, sub: function () { return val("studentInput"); }, ring: function () { return val("evalMarksInput") && "/ " + val("evalMarksInput"); },
      ready: function () { return (val("qPaperInput") ? 3 : 0) + (val("rubricInput") ? 3 : 0) + (val("answerSheetInput") ? 2 : 0); } },
    feedback: { kind: "paper", title: function () { return val("rollInput"); }, sub: function () { var n = lines("rubricInput"); return n ? n + (n === 1 ? " criterion" : " criteria") : ""; },
      ready: function () { return Math.min(4, lines("rubricInput")) + (val("studentAnswerInput") ? 4 : 0); } },
    platform: { kind: "paper", title: function () { return val("topicInput"); }, sub: function () { return val("subjInput"); }, left: function () { return val("unitInput"); }, right: function () { return tail("durationInput", " min"); },
      ready: function () { return (val("topicInput") ? 3 : 0) + (val("subjInput") ? 3 : 0) + (val("platInput") ? 2 : 0); } }
  };
  var page = PAGES[document.body.dataset.page];
  var empty = page && document.querySelector(".cia-empty, .cp-empty, .ppt-empty, .eval-empty, .fb-empty, .plat-empty");
  if (!empty) return;

  var count = page.count || 8, widths = [92, 74, 86, 60, 90, 70, 82, 54], rows = "";
  for (var i = 0; i < count; i++) rows += '<div class="sheet-line" style="--w:' + widths[i] + '%"><i></i><b></b></div>';
  var sheet = document.createElement("div");
  sheet.className = "sheet";
  sheet.dataset.kind = page.kind;
  sheet.setAttribute("aria-hidden", "true");
  sheet.innerHTML = '<span class="sheet-title" data-s="title" style="--w:72%"></span><span class="sheet-sub" data-s="sub" style="--w:48%"></span>' +
    (page.left || page.ring ? '<div class="sheet-meta"><span data-s="left"></span><span data-s="right"></span></div>' : '<div class="sheet-meta" style="min-height:0"></div>') +
    '<div class="sheet-lines">' + rows + "</div>" + (page.ring ? '<span class="sheet-ring" data-r="ring"></span>' : "") +
    '<svg class="sheet-pen" viewBox="0 0 34 34"><g transform="rotate(40 4 30)"><path d="M4 30l-4-9h8z" fill="#12213d"/><path d="M0 20h8V-8H0z" fill="#d9a441"/></g></svg>';
  empty.classList.add("has-sheet");
  empty.insertBefore(sheet, empty.firstChild);
  var line = sheet.querySelectorAll(".sheet-line"), pen = sheet.querySelector(".sheet-pen"), timer;

  function draw() {
    sheet.querySelectorAll("[data-s], [data-r]").forEach(function (el) {
      var fn = page[el.dataset.s || el.dataset.r], text = (fn && fn()) || "";
      if (el.textContent !== text) el.textContent = text.length > 70 ? text.slice(0, 68) + "…" : text;
    });
    var n = Math.min(count, page.ready()), was = sheet.querySelectorAll(".sheet-line.on").length;
    line.forEach(function (l, i) {
      l.querySelector("b").style.setProperty("transition-delay", i >= was ? (i - was) * 90 + "ms" : "0ms");
      l.classList.toggle("on", i < n);
    });
    if (n > was) {   // the pen writes the newest line
      var bar = line[n - 1], b = bar.querySelector("b");
      pen.classList.add("on");
      pen.style.transform = "translate(" + (bar.offsetLeft + b.offsetLeft - bar.offsetLeft) + "px," + (bar.offsetTop - 24) + "px)";
      requestAnimationFrame(function () { pen.style.transform = "translate(" + (b.offsetLeft + b.offsetWidth) + "px," + (bar.offsetTop - 24) + "px)"; });
      clearTimeout(timer);
      timer = setTimeout(function () { pen.classList.remove("on"); }, 1100);
    }
  }
  document.addEventListener("input", draw);
  document.addEventListener("change", draw);
  document.addEventListener("reset", function () { setTimeout(draw, 0); });
  document.addEventListener("click", function () { setTimeout(draw, 0); });   // "New paper" clears the form from code
  draw();
})();
