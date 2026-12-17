/* What comes next. When a piece of work is finished (or reopened) its page offers the next tool on the path, and that
   tool opens with the details already filled in: ?from=<saved item>. The order is NEXT in _site_nav.html. */
(function () {
  "use strict";
  var FLOW = window.STERLING_NEXT || {}, H = window.SterlingHistory;
  var DO = { classpack: "Prepare the class", simulator: "Play it in class", cia: "Set the question paper", evaluator: "Mark the answer sheets", feedback: "Write the feedback", syllabus: "Add your syllabus" };
  var OUT = { cia: "#ciaThread", classpack: "#packPreview", ppt: "#pptThread", evaluator: "#evalThread", feedback: "#fbThread", platform: "#platThread" };
  var params = new URLSearchParams(location.search), from = params.get("from");

  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function hidden(tool) { return window.SterlingProfile && SterlingProfile.get().hiddenTools.indexOf(tool) !== -1; }
  // the next tool this college uses, with the saved item to carry over
  function after(tool, id) {
    var next = FLOW[tool === "batch" ? "evaluator" : tool];
    while (next && hidden(next)) next = FLOW[next];
    var a = next && document.querySelector('.site-menu a[data-tool="' + next + '"]');
    return a ? { tool: next, label: DO[next], href: a.getAttribute("href") + (id ? "?from=" + encodeURIComponent(id) : "") } : null;
  }
  window.SterlingNext = { after: after, DO: DO };

  var page = document.body.dataset.page;

  /* ---- at the end of the result ---- */
  function offer(id, tool) {
    var out = document.querySelector(OUT[page]);
    if (!out) return;
    var old = out.parentNode.querySelector(".next-step"); if (old) old.remove();
    var n = after(tool, id), a = document.createElement("a");
    a.className = "next-step";
    if (n) {
      a.href = n.href; a.dataset.tool = n.tool;
      a.innerHTML = '<span class="scene" data-scene="' + n.tool + '" aria-hidden="true"></span><span>Next: <b>' + esc(n.label) + "</b></span>";
    } else {
      a.href = "/my-work";
      a.innerHTML = '<span class="scene" data-scene="done" aria-hidden="true"></span><span>All done. <b>See it in My Work</b></span>';
    }
    out.parentNode.appendChild(a);
  }
  window.addEventListener("sterling:saved", function (e) { offer(e.detail.id, e.detail.tool); });
  if (params.get("open") && OUT[page]) offer(params.get("open"), page);
  document.addEventListener("click", function () {   // "New paper" empties the result
    setTimeout(function () {
      var out = document.querySelector(OUT[page]), a = document.querySelector(".next-step");
      if (a && out && out.querySelector(".has-sheet:not(.hidden)") && !out.querySelector(".assistant")) a.remove();
    }, 50);
  });

  /* ---- the picture at the top of the page: skip tools the college has switched off, keep carrying the item ---- */
  var top = document.querySelector(".page-next"), n = top && after(page, from);
  if (top && !n) top.hidden = true;
  else if (top) {
    top.href = n.href;
    if (top.dataset.tool !== n.tool) {
      top.dataset.tool = top.querySelector(".scene").dataset.scene = n.tool;
      top.querySelector("b").textContent = document.querySelector('.site-menu a[data-tool="' + n.tool + '"]').dataset.tip;
    }
    top.hidden = false;
  }

  /* ---- arriving with ?from=: fill what is still empty; the teacher presses the button ---- */
  function details(item) {
    var s = item.state || {}, f = s.fields || {};
    var pick = function () { for (var i = 0; i < arguments.length; i++) if (String(f[arguments[i]] || "").trim()) return f[arguments[i]]; return ""; };
    var parts = item.tool === "cia" ? String(s.lastAssistantReply || "").replace(/\*\*|^#+ */gm, "").split(/^.*FACULTY ONLY.*$/im) : [];
    var rubric = s.rubric && s.rubric.criteria ? s.rubric.criteria.map(function (c, i) { return "C" + (i + 1) + ": " + c.name + " (" + c.marks + " marks) — " + ((c.descriptors || [])[0] || ""); }).join("\n") : "";
    return {
      subject: pick("courseInput", "cpSubject", "subjectInput", "subjInput"), unit: pick("unitInput", "cpTopic", "topicInput"), topic: pick("cpTopic", "topicInput", "unitInput"),
      cos: pick("cosInput", "cpCos"), marks: pick("marksInput", "evalMarksInput"), paper: (parts[0] || "").trim(), key: parts.slice(1).join("\n").trim(),
      rubric: rubric || pick("rubricInput"), answer: pick("answerSheetInput"), student: pick("studentInput")
    };
  }
  var FILL = {
    classpack: { cpSubject: "subject", cpTopic: "topic", cpCos: "cos" },
    cia: { courseInput: "subject", unitInput: "unit", cosInput: "cos" },
    evaluator: { subjectInput: "subject", evalMarksInput: "marks", qPaperInput: "paper", rubricInput: "key" },
    feedback: { rubricInput: "rubric", studentAnswerInput: "answer", rollInput: "student" }
  };
  if (!from || params.get("open") || !FILL[page] || !H) return;
  var note = document.createElement("p");
  note.className = "carried"; note.setAttribute("role", "status");
  document.querySelector(".page-words").appendChild(note);
  H.get(from).then(function (item) {
    if (!item) return;
    var d = details(item), filled = 0;
    Object.keys(FILL[page]).forEach(function (id) {
      var el = document.getElementById(id), v = d[FILL[page][id]];
      if (!el || !v || el.value.trim()) return;
      el.value = v; filled++;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      for (var more = el.closest("details"); more; more = more.parentElement.closest("details")) more.open = true;
    });
    if (filled) note.textContent = "Filled in from “" + item.title + "”.";
  }).catch(function () { note.textContent = "The details didn’t come across. Fill the form below."; });
})();
