/* Google-style query bar: the main way teachers tell a tool what they want.

   On each tool page (Question Paper, Class Pack, Slides, Teaching Assistant, Mark Answer Sheets,
   Assignment Feedback) a big search box is added under the page title. As the teacher types,
   suggestions come from their syllabus, their recent work and completed requests
   (GET /api/ask/suggest). Enter (or the button) reads the words (POST /api/ask/parse), fills the
   page's own form, shows what was understood as small chips, and starts the page's own Generate
   button. If something required is still empty it stops and points at that one field instead.
   The classic form stays below for fine-tuning; nothing on the page depends on this file.

   Also:
   - Any page accepts ?q=<words>: filled on load, run only when nothing is missing, then removed from the URL.
   - The home page box (form[data-ask-home]) gets the same suggestions and sends the words to the right tool.
   - Pages with their own box (My Syllabus, References, Rubric Builder) are never touched; any element
     with data-ask-own on a page turns this file off there (apart from the home box).
   - Other pages can host a bar: <div data-ask-bar="rubric" data-ask-action="Make rubric" data-ask-placeholder="...">.
     Inputs marked data-ask-field="subject|topic|unit|marks|duration|programme|..." are filled, and
     [data-ask-submit] is clicked when every required one has a value. Each run also fires
     window "sterling:ask" {query, tool, fields, readBy}; call event.preventDefault() to handle it yourself.
   - window.SterlingAsk = { TOOLS, parse, suggest, mount, routeUrl } (the Ctrl K palette uses suggest/routeUrl). */
(function () {
  "use strict";

  const TOOLS = {
    cia: { url: "/cia-setter", name: "Question Paper" },
    classpack: { url: "/class-pack", name: "Class Pack" },
    ppt: { url: "/ppt-builder", name: "Slides & Teaching Script" },
    platform: { url: "/platform", name: "Teaching Assistant" },
    evaluator: { url: "/answer-evaluator", name: "Mark Answer Sheets" },
    feedback: { url: "/feedback-automation", name: "Assignment Feedback" },
    rubric: { url: "/rubric-builder", name: "Rubric Builder" },
    references: { url: "/references", name: "References" },
    syllabus: { url: "/syllabus", name: "My Syllabus" },
  };
  const KIND_LABELS = {
    case_study_finder: "Case study", pedagogy_designer: "Class activity", assignment_designer: "Assignment",
    course_planner: "Lesson plan", research_assistant: "Literature review", qt_teaching_agent: "Maths problem",
  };

  /* Each tool page: where the bar goes, its button, and which page field each understood value fills.
     `fill(f, parsed)` returns [[fieldId, value, assumed]]; `chips` maps a value to the field it focuses. */
  const join = (...parts) => parts.filter(Boolean).join("\n");
  const unitLabel = (f) => {
    const unit = f.unit ? `Unit ${f.unit}${f.unitTitle ? `: ${f.unitTitle}` : ""}` : "";
    const topic = f.topic && f.topic !== f.unitTitle ? f.topic : "";
    return [unit, topic].filter(Boolean).join(" — ");
  };
  const PAGES = {
    cia: {
      header: ".cia-header", form: "ciaForm", submit: "generateBtn", output: "ciaThread",
      action: "Make paper", placeholder: "unit 2 marketing question paper, 20 marks",
      required: ["courseInput", "unitInput", "cosInput", "marksInput", "durationInput", "formatInput"],
      fill: (f, a) => [
        ["courseInput", f.subject, a.subject],
        ["unitInput", unitLabel(f), a.unit && a.unitTitle && !f.topic],
        ["cosInput", f.cos, a.cos],
        ["marksInput", f.marks, false],
        ["durationInput", f.duration, a.duration],
        ["formatInput", f.format, a.format],
        ["notesInput", join(f.notes && `Topics: ${f.notes}`, f.instructions), a.notes && !f.instructions],
      ],
      chips: { subject: "courseInput", unit: "unitInput", topic: "unitInput", cos: "cosInput", marks: "marksInput",
        duration: "durationInput", format: "formatInput", difficulty: "notesInput", indian: "notesInput", questions: "formatInput" },
    },
    classpack: {
      header: ".cp-header", form: "packForm", submit: "cpSubmitBtn", output: "packPreview",
      action: "Make class pack", placeholder: "class on segmentation for MBA, 60 min",
      required: ["cpSubject", "cpTopic", "cpDuration"],
      fill: (f, a) => [
        ["cpSubject", f.subject, a.subject],
        ["cpTopic", f.topic || f.unitTitle, a.topic],
        ["cpDuration", f.duration, false],
        ["cpProg", f.programme, a.programme],
        ["cpCos", f.cos, a.cos],
        ["cpIndian", f.indian, false],
      ],
      chips: { subject: "cpSubject", topic: "cpTopic", unit: "cpTopic", duration: "cpDuration", programme: "cpProg", cos: "cpCos", indian: "cpIndian" },
    },
    ppt: {
      header: ".ppt-header", form: "pptForm", submit: "generateDeckBtn", output: "pptThread",
      action: "Make slides", placeholder: "slides on segmentation with Indian examples",
      required: ["topicInput"],
      fill: (f, a) => [
        ["subjectInput", f.subject, a.subject],
        ["topicInput", f.topic || f.unitTitle, a.topic],
        ["promptInput", join(f.instructions, f.notes && `Cover: ${f.notes}`), a.notes && !f.instructions],
        ["progSelect", f.programme, a.programme],
        ["durationInput", f.duration, false],
      ],
      chips: { subject: "subjectInput", topic: "topicInput", unit: "topicInput", slides: "promptInput", difficulty: "promptInput",
        indian: "promptInput", programme: "progSelect", duration: "durationInput" },
    },
    platform: {
      header: ".plat-header", form: "platForm", submit: "platSendBtn", output: "platThread",
      action: "Ask", placeholder: "case study on Zomato for marketing",
      required: ["platInput"],
      fill: (f, a, q) => [
        ["progSelect", f.programme, a.programme],
        ["subjInput", f.subject, a.subject],
        ["topicInput", f.topic || f.unitTitle, a.topic],
        ["unitInput", f.unit ? `Unit ${f.unit}` : "", a.unit],
        ["durationInput", f.duration, false],
        ["classSizeInput", f.classSize, false],
        ["indianToggle", f.indian, false],
        ["platInput", q, false],
      ],
      chips: { programme: "progSelect", subject: "subjInput", topic: "topicInput", unit: "unitInput", duration: "durationInput",
        classSize: "classSizeInput", indian: "indianToggle", kind: "" },
      after: (f) => {
        if (!f.kind) return;
        const pill = document.querySelector(`.agent-pill[data-agent="${f.kind}"]`);
        if (pill && !pill.classList.contains("active")) pill.click();
      },
    },
    evaluator: {
      header: ".eval-header", form: "evalForm", submit: "evaluateBtn", output: "evalThread",
      action: "Mark", placeholder: "mark business economics answers, 20 marks",
      required: ["subjectInput", "evalMarksInput", "qPaperInput", "rubricInput"],
      fill: (f, a) => [
        ["subjectInput", f.subject, a.subject],
        ["evalMarksInput", f.marks, false],
        ["modeSelect", f.strictness, false],
        ["studentInput", f.roll ? `Roll ${f.roll}` : "", false],
      ],
      chips: { subject: "subjectInput", marks: "evalMarksInput", strictness: "modeSelect", roll: "studentInput", wholeClass: "" },
      before: (f) => {
        const whole = f.wholeClass || (f.classSize || 0) > 1;
        const btn = document.getElementById(whole ? "modeClassBtn" : "modeOneBtn");
        if (whole && btn && btn.getAttribute("aria-pressed") !== "true") btn.click();
      },
      extraMissing: () => {
        const classPanel = document.getElementById("classPanel");
        if (classPanel && !classPanel.hidden) return null; // whole class: the page checks the sheets itself
        const thumbs = document.getElementById("imageThumbs");
        const hasPhotos = thumbs && thumbs.children.length > 0;
        const answers = document.getElementById("answerSheetInput");
        return answers && !answers.value.trim() && !hasPhotos ? answers : null;
      },
    },
    feedback: {
      header: ".fb-header", form: "draftForm", submit: "draftSubmitBtn", output: "fbThread",
      action: "Get feedback", placeholder: "feedback on marketing assignment, 150 words",
      required: ["rubricInput"],
      fill: (f) => [
        ["wordLimitInput", f.words, false],
        ["rollInput", f.roll, false],
      ],
      chips: { words: "wordLimitInput", roll: "rollInput" },
      extraMissing: () => {
        const thumbs = document.getElementById("imageThumbs");
        const answer = document.getElementById("studentAnswerInput");
        return answer && !answer.value.trim() && !(thumbs && thumbs.children.length) ? answer : null;
      },
    },
  };
  const PATHS = {
    "/cia-setter": "cia", "/class-pack": "classpack", "/ppt-builder": "ppt", "/platform": "platform",
    "/answer-evaluator": "evaluator", "/feedback-automation": "feedback",
  };
  // Friendlier names than some form labels, for "Add the ... to continue".
  const NEEDS = {
    cosInput: "the course outcomes", formatInput: "the question pattern", unitInput: "the unit or topic",
    qPaperInput: "the question paper", rubricInput: "the answer key or rubric", answerSheetInput: "the student's answers",
    studentAnswerInput: "the student's answer", platInput: "what you need",
  };
  const NEEDS_BY_TOOL = { feedback: { rubricInput: "the rubric" } };

  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const esc = (t) => String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const STOP = new Set(["a", "an", "the", "and", "or", "of", "for", "on", "in", "to", "with", "my", "me", "i", "is"]);

  const ICONS = {
    search: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    syllabus: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H20v15H5.5A1.5 1.5 0 0 0 4 19.5v-15Z"/><path d="M4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3M8 7h8M8 11h6"/></svg>',
    recent: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    template: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    tool: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    clear: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    info: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/></svg>',
  };
  const TYPE_NAMES = { syllabus: "From your syllabus", recent: "Recent work", template: "Suggestion", tool: "Other tool" };

  /* ---------------- server calls ---------------- */
  const cache = new Map();
  function suggest(q, tool, signal) {
    const key = `${tool}|${q}`;
    if (cache.has(key)) return Promise.resolve(cache.get(key));
    const url = `/api/ask/suggest?q=${encodeURIComponent(q)}&tool=${encodeURIComponent(tool || "home")}`;
    return fetch(url, { signal, headers: { Accept: "application/json" } })
      .then((r) => (r.ok ? r.json() : { suggestions: [] }))
      .then((d) => {
        const list = Array.isArray(d.suggestions) ? d.suggestions : [];
        cache.set(key, list);
        if (cache.size > 60) cache.delete(cache.keys().next().value);
        return list;
      });
  }

  // AI reading when it's set up; if it is slow or unavailable, the quick reading is used.
  function parse(query, tool) {
    const call = (ai, ms) => {
      const ctrl = window.AbortController ? new AbortController() : null;
      const timer = ctrl ? setTimeout(() => ctrl.abort(), ms) : null;
      return fetch("/api/ask/parse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, tool: tool || "home", ai }),
        signal: ctrl ? ctrl.signal : undefined,
      }).then((r) => {
        if (timer) clearTimeout(timer);
        if (!r.ok) throw new Error(`parse ${r.status}`);
        return r.json();
      });
    };
    return call(true, 6000).catch(() => call(false, 8000));
  }

  const routeUrl = (tool, query) => `${(TOOLS[tool] || TOOLS.platform).url}?q=${encodeURIComponent(query)}`;

  /* ---------------- filling the page ---------------- */
  const owned = new Map(); // fieldId -> {value, original}: what this bar put there, and what was there before

  const valueOf = (el) => (el.type === "checkbox" ? String(el.checked) : String(el.value));

  function setField(el, value) {
    if (el.type === "checkbox") el.checked = Boolean(value);
    else if (el.tagName === "SELECT") {
      const want = String(value).toLowerCase().replace(/[^a-z0-9]/g, "");
      const opt = Array.from(el.options).find((o) => o.value.toLowerCase().replace(/[^a-z0-9]/g, "") === want ||
        o.textContent.toLowerCase().replace(/[^a-z0-9]/g, "") === want);
      if (opt) el.value = opt.value;
      else {
        const o = document.createElement("option");
        o.value = value; o.textContent = value; el.appendChild(o); el.value = value;
      }
    } else el.value = value;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function revealField(el) {
    let d = el.closest("details");
    while (d) { d.open = true; d = d.parentElement && d.parentElement.closest("details"); }
  }

  /* Typed words always win; values from the syllabus or usual defaults ("assumed") only go into a field
     that is empty, untouched, or still holds what this bar put there. Stale values from an earlier query
     are taken back out. */
  function applyFill(rows, fresh) {
    const touched = new Set();
    rows.forEach(([id, value, assumed]) => {
      const el = document.getElementById(id);
      if (!el || value === undefined || value === null || value === "") return;
      if (el.type !== "checkbox" && typeof value === "boolean") return;
      const prev = owned.get(id);
      const current = valueOf(el);
      const original = prev ? prev.original : current;
      const free = !current.trim() || current === original || (prev && current === prev.value) || el.type === "checkbox";
      if (assumed && !free) return;
      const target = el.type === "checkbox" ? String(Boolean(value)) : String(value);
      if (current !== target) setField(el, value);
      owned.set(id, { value: valueOf(el), original });
      touched.add(id);
      if (el.closest("details") && !el.closest("details").open) revealField(el);
    });
    if (!fresh) return; // same course: keep what the last request set (marks, COs...)
    owned.forEach((info, id) => {
      if (touched.has(id)) return;
      const el = document.getElementById(id);
      if (el && valueOf(el) === info.value && info.value !== info.original) {
        if (el.type === "checkbox") setField(el, info.original === "true"); else setField(el, info.original);
      }
      owned.delete(id);
    });
  }

  function labelFor(el, tool) {
    if (NEEDS_BY_TOOL[tool] && NEEDS_BY_TOOL[tool][el.id]) return NEEDS_BY_TOOL[tool][el.id];
    if (NEEDS[el.id]) return NEEDS[el.id];
    const lab = document.querySelector(`label[for="${el.id}"]`);
    const text = lab ? lab.textContent.replace(/\*|\(.*?\)/g, "").trim().toLowerCase() : "this";
    return `the ${text}`;
  }

  function firstMissing(cfg) {
    for (const id of cfg.required) {
      const el = document.getElementById(id);
      if (el && !el.disabled && !String(el.value || "").trim()) return el;
    }
    return cfg.extraMissing ? cfg.extraMissing() : null;
  }

  /* ---------------- chips: what was understood ---------------- */
  const minutes = (d) => (d % 60 === 0 && d >= 60 ? `${d / 60} hour${d >= 120 ? "s" : ""}` : `${d} min`);
  function chipList(f, assumed) {
    const a = new Set(assumed || []);
    const out = [];
    const add = (key, text, title, isAssumed) => out.push({ key, text, title: title || "", assumed: Boolean(isAssumed) });
    if (f.subject) add("subject", f.subject, f.syllabusId ? "From your syllabus" : "", false);
    if (f.unit) add("unit", `Unit ${f.unit}`, f.unitTitle || "", a.has("unit"));
    if (f.topic && f.topic !== f.unitTitle) add("topic", f.topic, "", a.has("topic"));
    else if (f.unitTitle && !f.unit) add("topic", f.unitTitle, "", true);
    if (f.kind && KIND_LABELS[f.kind]) add("kind", KIND_LABELS[f.kind]);
    if (f.marks) add("marks", `${f.marks} marks`);
    if (f.duration) add("duration", minutes(f.duration), a.has("duration") ? `Usual time for ${f.marks} marks` : "", a.has("duration"));
    if (f.questions) add("questions", `${f.questions} ${f.mcq ? "MCQs" : "questions"}`);
    else if (f.mcq) add("questions", "MCQs");
    if (f.slides) add("slides", `${f.slides} slides`);
    if (f.programme) add("programme", f.programme, "", a.has("programme"));
    if (f.difficulty) add("difficulty", { easy: "Easy", moderate: "Moderate", hard: "Challenging" }[f.difficulty]);
    if (f.indian === true) add("indian", "Indian examples");
    if (f.indian === false) add("indian", "Global examples");
    if (f.classSize) add("classSize", `${f.classSize} students`);
    if (f.wholeClass) add("wholeClass", "Whole class");
    if (f.strictness) add("strictness", `${f.strictness} marking`);
    if (f.words) add("words", `${f.words} words`);
    if (f.roll) add("roll", `Roll ${f.roll}`);
    if (f.cos && a.has("cos")) {
      const n = String(f.cos).split("\n").filter((l) => l.trim()).length;
      add("cos", `${n} CO${n === 1 ? "" : "s"} from syllabus`, "Course outcomes from your syllabus", true);
    }
    if (f.format && a.has("format")) add("format", "Usual pattern", f.format, true);
    return out;
  }

  /* ---------------- the bar ---------------- */
  let uid = 0;

  function buildBar(opts) {
    const id = `ask${++uid}`;
    const root = document.createElement("section");
    root.className = `ask-bar${opts.home ? " ask-bar--home" : ""}`;
    root.setAttribute("role", "search");
    root.setAttribute("aria-label", opts.label || "Ask");
    root.innerHTML =
      '<form class="ask-form" autocomplete="off" novalidate>' +
      '<div class="ask-row"><div class="ask-field">' +
      `<div class="ask-box"><span class="ask-icon">${ICONS.search}</span>` +
      `<input class="ask-input" id="${id}-input" type="search" name="q" enterkeyhint="go" spellcheck="false"` +
      ` role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list"` +
      ` aria-label="${esc(opts.label || "Type what you need")}" placeholder="${esc(opts.placeholder || "")}" />` +
      `<button class="ask-clear" type="button" aria-label="Clear" hidden>${ICONS.clear}</button></div>` +
      `<ul class="ask-list" id="${id}-list" role="listbox" aria-label="Suggestions" hidden></ul>` +
      "</div>" +
      `<button class="ask-go" type="submit"><span class="ask-go-text">${esc(opts.action || "Go")}</span></button>` +
      "</div></form>" +
      '<div class="ask-understood" hidden></div>' +
      '<p class="ask-note" role="status" aria-live="polite" hidden></p>';
    return root;
  }

  function highlight(label, query) {
    const tokens = (query.toLowerCase().match(/[a-z0-9]+/g) || []).filter((t) => t.length > 1 && !STOP.has(t));
    if (!tokens.length) return esc(label);
    return String(label).split(/([A-Za-z0-9]+)/).map((part) => {
      if (!/^[A-Za-z0-9]+$/.test(part)) return esc(part);
      const low = part.toLowerCase();
      const t = tokens.filter((tok) => low.startsWith(tok)).sort((x, y) => y.length - x.length)[0];
      return t ? `<b>${esc(part.slice(0, t.length))}</b>${esc(part.slice(t.length))}` : esc(part);
    }).join("");
  }

  /* opts: {tool, home, action, placeholder, label, onGo(query, suggestion)} */
  function mount(root, opts) {
    const form = root.querySelector(".ask-form");
    const input = root.querySelector(".ask-input");
    const list = root.querySelector(".ask-list");
    const clear = root.querySelector(".ask-clear");
    const go = root.querySelector(".ask-go");
    const tool = opts.tool || "home";
    let items = [], active = -1, timer = null, ctrl = null, lastQ = null, open = false, dismissed = false;

    function setOpen(v) {
      open = v && items.length > 0;
      list.hidden = !open;
      input.setAttribute("aria-expanded", open ? "true" : "false");
      root.classList.toggle("is-open", open);
      if (!open) { active = -1; input.removeAttribute("aria-activedescendant"); }
    }

    function render() {
      const q = input.value;
      list.innerHTML = items.map((s, i) => {
        const type = ICONS[s.type] ? s.type : "template";
        return `<li class="ask-opt" role="option" id="${list.id}-${i}" data-i="${i}" data-type="${type}" aria-selected="${i === active}">` +
          `<span class="ask-opt-icon" title="${esc(TYPE_NAMES[type])}">${ICONS[type]}</span>` +
          `<span class="ask-opt-text"><span class="ask-opt-label">${s.type === "tool" ? esc(s.label) : highlight(s.label, q)}</span>` +
          (s.detail ? `<span class="ask-opt-detail">${esc(s.detail)}</span>` : "") +
          `<span class="visually-hidden">, ${esc(TYPE_NAMES[type])}</span></span></li>`;
      }).join("");
      if (active >= 0) {
        input.setAttribute("aria-activedescendant", `${list.id}-${active}`);
        const cur = list.children[active];
        if (cur && cur.scrollIntoView) cur.scrollIntoView({ block: "nearest" });
      } else input.removeAttribute("aria-activedescendant");
    }

    function load(force) {
      const q = input.value;
      clear.hidden = !q;
      if (!force && q === lastQ) { setOpen(document.activeElement === input); return; }
      lastQ = q;
      if (ctrl) ctrl.abort();
      ctrl = window.AbortController ? new AbortController() : null;
      suggest(q, tool, ctrl ? ctrl.signal : undefined).then((list_) => {
        if (q !== input.value) return;
        items = list_.slice(0, 8);
        active = -1;
        render();
        window.dispatchEvent(new CustomEvent("sterling:suggest", { detail: { query: q, items } }));
        setOpen(document.activeElement === input && !dismissed);
      }).catch(() => {});
    }

    function choose(i) {
      const s = items[i];
      if (!s) return;
      setOpen(false);
      const here = !opts.home && s.tool === tool;
      if (s.type === "recent" || !here) {
        if (s.href) { window.location.href = s.href; return; }
      }
      input.value = s.query;
      clear.hidden = !s.query;
      lastQ = s.query;
      opts.onGo(s.query, s);
    }

    input.addEventListener("input", () => {
      dismissed = false;
      clearTimeout(timer);
      timer = setTimeout(() => load(false), 120);
    });
    input.addEventListener("focus", () => { dismissed = false; if (!items.length || input.value !== lastQ) load(false); else setOpen(true); });
    input.addEventListener("blur", () => setTimeout(() => { if (!root.contains(document.activeElement)) setOpen(false); }, 120));
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (!open) { load(true); return; }
        active = active + 1 >= items.length ? -1 : active + 1; render();
      } else if (e.key === "ArrowUp") {
        if (!open) return;
        e.preventDefault();
        active = active - 1 < -1 ? items.length - 1 : active - 1; render();
      } else if (e.key === "Enter") {
        if (open && active >= 0) { e.preventDefault(); choose(active); }
      } else if (e.key === "Escape") {
        // Like Google: Esc only closes the suggestions (and stops any still loading); it never wipes what was typed.
        e.preventDefault();
        dismissed = true;
        clearTimeout(timer);
        if (ctrl) ctrl.abort();
        setOpen(false);
      } else if (e.key === "Tab") setOpen(false);
    });
    list.addEventListener("mousedown", (e) => e.preventDefault()); // keep focus in the box
    list.addEventListener("mousemove", (e) => {
      const li = e.target.closest(".ask-opt");
      if (li && +li.dataset.i !== active) { active = +li.dataset.i; render(); }
    });
    list.addEventListener("click", (e) => {
      const li = e.target.closest(".ask-opt");
      if (li) choose(+li.dataset.i);
    });
    clear.addEventListener("click", () => {
      input.value = ""; clear.hidden = true; lastQ = null; input.focus(); load(true);
    });
    document.addEventListener("click", (e) => { if (!root.contains(e.target)) setOpen(false); });
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = input.value.trim();
      setOpen(false);
      if (!q) { input.focus(); return; }
      opts.onGo(q, null);
    });

    return {
      root, input, go,
      setBusy(b) { go.disabled = b; root.classList.toggle("is-busy", b); go.setAttribute("aria-busy", b ? "true" : "false"); },
      setValue(v) { input.value = v; clear.hidden = !v; lastQ = null; },
    };
  }

  /* ---------------- tool pages ---------------- */
  function initToolPage(tool, cfg) {
    const header = document.querySelector(cfg.header);
    if (!header || document.querySelector(".ask-bar")) return;
    const root = buildBar({ action: cfg.action, placeholder: cfg.placeholder, label: `Tell ${TOOLS[tool].name} what you need` });
    const words = header.querySelector(".page-words");
    if (words) words.appendChild(root); else header.insertAdjacentElement("afterend", root);
    const understood = root.querySelector(".ask-understood");
    const note = root.querySelector(".ask-note");
    let lastNeed = null;
    let lastSubject = "";

    function say(html) {
      note.innerHTML = html ? `${ICONS.info}<span>${html}</span>` : "";
      note.hidden = !html;
    }

    function showChips(fields, assumed) {
      // only what this page uses: a chip for something the page ignores would mislead
      const chips = chipList(fields, assumed).filter((c) => c.key in cfg.chips);
      if (!chips.length) { understood.hidden = true; understood.innerHTML = ""; return; }
      understood.innerHTML = chips.map((c) => {
        const target = cfg.chips[c.key] || "";
        const tip = c.title ? ` title="${esc(c.title)}"` : "";
        return target && document.getElementById(target)
          ? `<button type="button" class="ask-chip${c.assumed ? " is-assumed" : ""}" data-target="${target}"${tip}>${esc(c.text)}</button>`
          : `<span class="ask-chip is-static${c.assumed ? " is-assumed" : ""}"${tip}>${esc(c.text)}</span>`;
      }).join("") + '<button type="button" class="ask-edit">Edit details</button>';
      understood.hidden = false;
    }

    understood.addEventListener("click", (e) => {
      const chip = e.target.closest("[data-target]");
      const edit = e.target.closest(".ask-edit");
      let el = chip ? document.getElementById(chip.dataset.target) : null;
      if (edit) {
        const formEl = document.getElementById(cfg.form);
        el = formEl && formEl.querySelector("input:not([type=hidden]):not([type=file]), textarea, select");
        if (tool === "platform") el = document.getElementById("subjInput");
      }
      if (!el) return;
      revealField(el);
      el.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
      el.focus({ preventScroll: true });
      el.classList.add("ask-flash");
      setTimeout(() => el.classList.remove("ask-flash"), 1200);
    });

    function markNeed(el) {
      if (lastNeed && lastNeed !== el) lastNeed.classList.remove("ask-needs");
      lastNeed = el;
      if (!el) return;
      el.classList.add("ask-needs");
      const done = () => { if (String(el.value || "").trim()) { el.classList.remove("ask-needs"); el.removeEventListener("input", done); } };
      el.addEventListener("input", done);
    }

    function run(autoRun) {
      const submitBtn = document.getElementById(cfg.submit);
      const formEl = document.getElementById(cfg.form);
      const need = firstMissing(cfg);
      markNeed(need);
      if (need) {
        let html = `Add ${esc(labelFor(need, tool))} to continue.`;
        if (need.id === "cosInput") html += ' <a href="/syllabus">Save your syllabus</a> once and they fill in.';
        say(html);
        revealField(need);
        need.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
        need.focus({ preventScroll: true });
        return false;
      }
      say("");
      if (!autoRun || !formEl || !submitBtn) return true;
      if (submitBtn.disabled) { say("Still working on the last one. Try again when it finishes."); return false; }
      if (formEl.requestSubmit) formEl.requestSubmit(submitBtn); else submitBtn.click();
      // On phones the result is further down the page: bring it into view.
      const out = document.getElementById(cfg.output);
      if (out && window.uiWidth() < 1000) {
        const card = out.closest("section") || out;
        setTimeout(() => card.scrollIntoView({ block: "start", behavior: reduceMotion ? "auto" : "smooth" }), 60);
      }
      return true;
    }

    function handle(parsed, query, suggestion, autoRun) {
      // The words are for another tool: go there with them.
      if (parsed.tool && parsed.tool !== tool && parsed.toolDetected && TOOLS[parsed.tool]) {
        const name = TOOLS[parsed.tool].name;
        say(`That sounds like ${esc(name)}. <a href="${esc(routeUrl(parsed.tool, query))}">Open ${esc(name)} with this</a> or keep it here: <button type="button" class="ask-link" data-here>use this page</button>.`);
        const here = note.querySelector("[data-here]");
        if (here) here.addEventListener("click", () => handle(Object.assign({}, parsed, { tool, toolDetected: false }), query, suggestion, true), { once: true });
        return;
      }
      const fields = Object.assign({}, parsed.fields || {}, (suggestion && suggestion.fields) || {});
      const assumedList = parsed.assumed || [];
      const a = {};
      assumedList.forEach((k) => { a[k] = true; });
      if (suggestion && suggestion.fields) {
        ["cos", "notes", "unitTitle"].forEach((k) => { if (suggestion.fields[k]) a[k] = true; });
      }
      const evt = new CustomEvent("sterling:ask", { cancelable: true, detail: { query, tool, fields, assumed: assumedList, readBy: parsed.readBy } });
      if (!window.dispatchEvent(evt)) return;
      if (cfg.before) cfg.before(fields);
      const subjectKey = String(fields.subject || "").toLowerCase();
      const fresh = Boolean(subjectKey && lastSubject && subjectKey !== lastSubject);
      if (subjectKey) lastSubject = subjectKey;
      applyFill(cfg.fill(fields, a, query), fresh);
      if (cfg.after) cfg.after(fields);
      showChips(fields, Object.keys(a));
      run(autoRun);
    }

    let busy = false;
    const bar = mount(root, {
      tool,
      onGo(query, suggestion) {
        if (busy) return;
        busy = true;
        bar.setBusy(true);
        say("");
        parse(query, tool)
          .then((parsed) => handle(parsed, query, suggestion, true))
          .catch(() => say("Couldn't read that just now. Fill the form below, or try again."))
          .finally(() => { busy = false; bar.setBusy(false); });
      },
    });

    // ?q= from another page: fill, run only when nothing is missing, then tidy the URL.
    const params = new URLSearchParams(window.location.search);
    const q = (params.get("q") || "").trim();
    if (q && !params.get("open")) {
      bar.setValue(q);
      params.delete("q");
      const rest = params.toString();
      window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : "") + window.location.hash);
      bar.setBusy(true);
      parse(q, tool)
        .then((parsed) => {
          const p = Object.assign({}, parsed, { toolDetected: parsed.tool === tool ? parsed.toolDetected : false, tool });
          handle(p, q, null, true);
        })
        .catch(() => say("Couldn't read that just now. Fill the form below, or try again."))
        .finally(() => bar.setBusy(false));
    }
  }

  /* ---------------- pages that host their own bar: <div data-ask-bar="rubric"> ---------------- */
  function initHostedBars() {
    document.querySelectorAll("[data-ask-bar]").forEach((host) => {
      if (host.querySelector(".ask-bar")) return;
      const tool = host.getAttribute("data-ask-bar");
      const root = buildBar({
        action: host.getAttribute("data-ask-action") || "Go",
        placeholder: host.getAttribute("data-ask-placeholder") || "",
        label: host.getAttribute("data-ask-label") || "Type what you need",
      });
      host.appendChild(root);
      const note = root.querySelector(".ask-note");
      const understood = root.querySelector(".ask-understood");
      const scope = host.closest("[data-ask-scope]") || document;

      function handle(parsed, query) {
        const fields = parsed.fields || {};
        const evt = new CustomEvent("sterling:ask", { cancelable: true, detail: { query, tool, fields, assumed: parsed.assumed || [], readBy: parsed.readBy } });
        if (!window.dispatchEvent(evt)) return;
        let firstEmpty = null;
        scope.querySelectorAll("[data-ask-field]").forEach((el) => {
          const key = el.getAttribute("data-ask-field");
          const v = key === "query" ? query : fields[key];
          if (v !== undefined && v !== null && v !== "") setField(el, v);
          if (el.required && !String(el.value || "").trim() && !firstEmpty) firstEmpty = el;
        });
        const chips = chipList(fields, parsed.assumed);
        understood.innerHTML = chips.map((c) => `<span class="ask-chip is-static${c.assumed ? " is-assumed" : ""}">${esc(c.text)}</span>`).join("");
        understood.hidden = !chips.length;
        if (firstEmpty) {
          note.innerHTML = `${ICONS.info}<span>Add ${esc(labelFor(firstEmpty, tool))} to continue.</span>`;
          note.hidden = false;
          revealField(firstEmpty);
          firstEmpty.focus();
          return;
        }
        note.hidden = true;
        const btn = scope.querySelector("[data-ask-submit]");
        if (btn && !btn.disabled) btn.click();
      }

      const bar = mount(root, {
        tool,
        onGo(query) {
          bar.setBusy(true);
          parse(query, tool).then((p) => handle(p, query))
            .catch(() => { note.textContent = "Couldn't read that just now. Please try again."; note.hidden = false; })
            .finally(() => bar.setBusy(false));
        },
      });
      const params = new URLSearchParams(window.location.search);
      const q = (params.get("q") || "").trim();
      if (q) {
        bar.setValue(q);
        params.delete("q");
        const rest = params.toString();
        window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : "") + window.location.hash);
        bar.setBusy(true);
        parse(q, tool).then((p) => handle(Object.assign({}, p, { tool }), q)).catch(() => {}).finally(() => bar.setBusy(false));
      }
    });
  }

  /* ---------------- home page box ---------------- */
  function initHome() {
    const formHost = document.querySelector("form[data-ask-home]");
    if (!formHost) return;
    const placeholder = formHost.querySelector("input") ? formHost.querySelector("input").getAttribute("placeholder") : "";
    const root = buildBar({ home: true, action: "Go", placeholder, label: "Tell STERLING IQ what you need" });
    formHost.replaceWith(root);
    const note = root.querySelector(".ask-note");
    const bar = mount(root, {
      tool: "home",
      home: true,
      onGo(query, suggestion) {
        if (suggestion && suggestion.href) { window.location.href = suggestion.href; return; }
        bar.setBusy(true);
        // The tool page reads the words again (with AI when it's set up); here we only need where to go.
        fetch("/api/ask/parse", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query, tool: "home", ai: false }) })
          .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
          .then((p) => { window.location.href = routeUrl(p.tool, query); })
          .catch(() => { window.location.href = `/ask?q=${encodeURIComponent(query)}`; })
          .finally(() => bar.setBusy(false));
      },
    });
    bar.home = true;
    note.hidden = true;
  }

  function init() {
    initHome();
    // My Syllabus, References and Rubric Builder have their own search box and read ?q= themselves:
    // any page marked data-ask-own is left alone.
    if (document.querySelector("[data-ask-own]")) return;
    const tool = PATHS[window.location.pathname.replace(/\/+$/, "")];
    if (tool && PAGES[tool]) initToolPage(tool, PAGES[tool]);
    initHostedBars();
  }

  window.SterlingAsk = { TOOLS, parse, suggest, routeUrl, mount, buildBar };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
