/*
 * College setup ("profile").
 * Every tool reads it to fill in the college, department and programme list,
 * and to hide tools a college does not use.
 *
 * When logged in (always, now that accounts exist) the profile comes from the
 * server: the college and its programmes / hidden tools are set by the college
 * admin, the name / department / default programme by the teacher in My settings.
 * window.STERLING_ACCOUNT is written into every page by templates/_site_nav.html.
 *
 *   SterlingProfile.get()                 -> profile object (with defaults)
 *   SterlingProfile.save(profile)
 *   SterlingProfile.isSet()               -> true once the teacher saved the setup
 *   SterlingProfile.fillProgrammes(sel)   -> fill a <select> with the college's programmes
 *   SterlingProfile.prefill({id: value})  -> fill empty inputs only
 *   SterlingProfile.departmentLine()      -> "Department of X, College Y"
 */
(function () {
  var KEY = "sterling-profile-v1";
  var DEFAULT_PROGRAMMES = [
    "MBA", "BBA", "B.Com", "M.Com", "BCA", "MCA", "B.Sc", "B.Tech", "BA",
    "Retail Management", "Logistics Management", "Travel & Tourism Management",
  ];
  var TOOLS = [
    { id: "classpack", name: "Class Pack", desc: "Lesson plan, slides, script and quiz in one go" },
    { id: "ppt", name: "Slides & Teaching Script", desc: "Detailed slide deck you can refine by chatting" },
    { id: "platform", name: "Teaching Assistant", desc: "Case studies, activities, assignments, course plans, maths problems" },
    { id: "cia", name: "Question Paper", desc: "Internal test paper with answer key" },
    { id: "evaluator", name: "Mark Answer Sheets", desc: "Marks per question, one student or the whole class" },
    { id: "feedback", name: "Assignment Feedback", desc: "Rubric comments without marks" },
    { id: "simulator", name: "Business Simulator", desc: "Live classroom games (business and commerce)" },
    { id: "explorer", name: "Math in Business", desc: "Where maths topics are used in business" },
  ];
  var DEMO = {
    teacher: "Dr. Meera Iyer",
    college: "Greenfield Institute of Management Studies",
    department: "Department of Management Studies",
    programmes: ["MBA", "BBA", "B.Com", "BCA", "Retail Management", "Logistics Management"],
    defaultProgramme: "MBA",
    indian: true,
    hiddenTools: [],
  };

  function defaults() {
    return {
      teacher: "",
      college: "",
      department: "",
      programmes: DEFAULT_PROGRAMMES.slice(),
      defaultProgramme: "MBA",
      indian: true,
      hiddenTools: [],
      saved: false,
    };
  }

  function fromAccount(a) {
    var p = defaults();
    p.teacher = a.name || "";
    p.college = a.college || "";
    p.department = a.department || "";
    p.programmes = Array.isArray(a.programmes) && a.programmes.length ? a.programmes.slice() : DEFAULT_PROGRAMMES.slice();
    p.defaultProgramme = a.defaultProgramme || p.programmes[0];
    p.indian = a.indian !== false;
    p.hiddenTools = Array.isArray(a.hiddenTools) ? a.hiddenTools.slice() : [];
    p.subjects = Array.isArray(a.subjects) ? a.subjects.slice() : [];
    p.saved = true;
    return p;
  }

  function get() {
    if (window.STERLING_ACCOUNT) return fromAccount(window.STERLING_ACCOUNT);
    var p = defaults();
    try {
      var raw = JSON.parse(localStorage.getItem(KEY) || "null");
      if (raw && typeof raw === "object") {
        Object.keys(p).forEach(function (k) { if (raw[k] !== undefined) p[k] = raw[k]; });
      }
    } catch (e) { /* storage blocked: use defaults */ }
    if (!Array.isArray(p.programmes) || !p.programmes.length) p.programmes = DEFAULT_PROGRAMMES.slice();
    if (!Array.isArray(p.hiddenTools)) p.hiddenTools = [];
    if (p.programmes.indexOf(p.defaultProgramme) === -1) p.defaultProgramme = p.programmes[0];
    return p;
  }

  function save(p) {
    if (window.STERLING_ACCOUNT) return false; // settings are saved on the My settings page
    var clean = get();
    Object.keys(clean).forEach(function (k) { if (p[k] !== undefined) clean[k] = p[k]; });
    clean.saved = true;
    try { localStorage.setItem(KEY, JSON.stringify(clean)); } catch (e) { return false; }
    return true;
  }

  function isSet() { return get().saved === true; }

  function fillProgrammes(select, keepValue) {
    if (!select) return;
    var p = get();
    var current = keepValue || select.value;
    select.innerHTML = "";
    p.programmes.forEach(function (name) {
      var opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      select.appendChild(opt);
    });
    if (current && p.programmes.indexOf(current) === -1) {
      var extra = document.createElement("option");
      extra.value = current;
      extra.textContent = current;
      select.appendChild(extra);
    }
    select.value = current && (p.programmes.indexOf(current) !== -1 || keepValue) ? current : p.defaultProgramme;
  }

  function prefill(map) {
    Object.keys(map || {}).forEach(function (id) {
      var el = document.getElementById(id);
      var val = map[id];
      if (!el || !val) return;
      if (el.type === "checkbox") return;
      if (!String(el.value || "").trim()) el.value = val;
    });
  }

  function departmentLine() {
    var p = get();
    return [p.department, p.college].filter(Boolean).join(", ");
  }

  function applyToolVisibility(root) {
    var hidden = get().hiddenTools;
    var scope = root || document;
    scope.querySelectorAll("[data-tool]").forEach(function (el) {
      el.hidden = hidden.indexOf(el.getAttribute("data-tool")) !== -1;
    });
    // Hide a menu group or dashboard section when all its tools are hidden.
    scope.querySelectorAll("[data-tool-group]").forEach(function (group) {
      var items = group.querySelectorAll("[data-tool]");
      var anyVisible = Array.prototype.some.call(items, function (el) { return !el.hidden; });
      group.hidden = items.length > 0 && !anyVisible;
    });
  }

  window.SterlingProfile = {
    get: get,
    save: save,
    isSet: isSet,
    fillProgrammes: fillProgrammes,
    prefill: prefill,
    departmentLine: departmentLine,
    applyToolVisibility: applyToolVisibility,
    TOOLS: TOOLS,
    DEMO: DEMO,
    DEFAULT_PROGRAMMES: DEFAULT_PROGRAMMES,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { applyToolVisibility(); });
  } else {
    applyToolVisibility();
  }
})();
