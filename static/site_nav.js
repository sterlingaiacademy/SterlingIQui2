// The journey line: each stop opens a tray of moving pictures; the account and display menus work the same way.
(function () {
  var root = document.documentElement;
  var groups = Array.prototype.slice.call(document.querySelectorAll("[data-site-group]"));
  var bar = document.getElementById("siteNav"), sheet = bar && bar.querySelector(".site-sheet");
  var mouse = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  function isOpen(group) { return !group.querySelector(".site-dropdown").hidden; }
  function close(group, focusButton) {
    var btn = group.querySelector(".site-group-btn");
    group.querySelector(".site-dropdown").hidden = true;
    group.peek = false;
    btn.setAttribute("aria-expanded", "false");
    if (focusButton) btn.focus();
    rest();
  }
  function open(group, peek) {
    groups.forEach(function (g) { if (g !== group && isOpen(g)) close(g, false); });
    group.querySelector(".site-dropdown").hidden = false;
    group.peek = Boolean(peek);          // opened by pointing at it: a click keeps it open
    group.querySelector(".site-group-btn").setAttribute("aria-expanded", "true");
    if (bar.contains(group)) send(group.querySelector(".site-stop"));
  }

  groups.forEach(function (group) {
    var btn = group.querySelector(".site-group-btn"), timer;
    btn.addEventListener("click", function () {
      if (isOpen(group) && !group.peek) { close(group, false); return; }
      open(group, false);
    });
    group.addEventListener("keydown", function (e) { if (e.key === "Escape" && isOpen(group)) close(group, true); });
    group.addEventListener("focusout", function (e) { if (e.relatedTarget && !group.contains(e.relatedTarget)) close(group, false); });
    if (!mouse || !bar || !bar.contains(group)) return;
    group.addEventListener("pointerenter", function () { clearTimeout(timer); timer = setTimeout(function () { if (!isOpen(group)) open(group, true); }, 90); });
    group.addEventListener("pointerleave", function () { clearTimeout(timer); timer = setTimeout(function () { if (group.peek) close(group, false); }, 260); });
  });
  document.addEventListener("click", function (e) {
    groups.forEach(function (g) { if (isOpen(g) && !g.contains(e.target)) close(g, false); });
  });
  if (!bar) return;

  /* the sheet of paper: waits at this page's stop, travels to the one you point at */
  var here = bar.querySelector(".site-stop.is-here"), at = null;
  function send(stop) {
    if (!stop) { sheet.style.opacity = 0; return; }
    var dot = stop.querySelector(".site-dot").getBoundingClientRect(), menu = sheet.parentElement.getBoundingClientRect(), z = window.uiSize();
    var x = (dot.left + dot.width / 2 - menu.left) / z;
    sheet.style.opacity = 1;
    sheet.style.setProperty("--x", x + "px");
    if (at !== null && Math.abs(x - at) > 4 && sheet.animate && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      var lean = x > at ? 1 : -1;
      sheet.firstElementChild.animate([{ transform: "none" }, { transform: "translateY(-9px) rotate(" + 16 * lean + "deg)", offset: 0.4 }, { transform: "rotate(" + -7 * lean + "deg)", offset: 0.75 }, { transform: "none" }], { duration: 560, easing: "ease-out" });
    }
    at = x;
  }
  function rest() {
    var up = groups.filter(function (g) { return bar.contains(g) && isOpen(g); })[0];
    send(up ? up.querySelector(".site-stop") : here);
  }
  sheet.innerHTML = "<i></i>";
  bar.querySelectorAll("a.site-stop").forEach(function (a) {
    a.addEventListener("pointerenter", function () { if (mouse) send(a); });
    a.addEventListener("pointerleave", rest);
    a.addEventListener("focus", function () { send(a); });
  });
  rest();
  window.addEventListener("load", rest);
  window.addEventListener("resize", rest);

  /* Opening a tool: its picture flies from where you pressed to the top of the new page (browsers with page transitions). */
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[data-tool]"), pic = a && a.querySelector(".scene");
    if (!pic || e.metaKey || e.ctrlKey || e.shiftKey) return;
    document.querySelectorAll(".page-scene").forEach(function (s) { s.style.viewTransitionName = "none"; });
    pic.style.viewTransitionName = "page-scene";
  });
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    document.querySelectorAll(".scene").forEach(function (s) { s.style.viewTransitionName = ""; });
    groups.forEach(function (g) { close(g, false); });
  });
})();

// Command search (Ctrl K or /): jump to any tool, My Work or settings by typing.
(function () {
  var nav = document.getElementById("siteNav");
  if (!nav) return;
  var esc = function (t) { return String(t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };

  function collect() {
    var items = [];
    nav.querySelectorAll(".site-link").forEach(function (a) {
      if (a.hidden || (a.closest(".site-section") || {}).hidden) return;
      var section = a.closest("[data-cat]");
      var lblEl = section && section.querySelector(".site-section-label");
      var label = lblEl ? lblEl.textContent : "Go to";
      items.push({ group: label, cat: section ? section.getAttribute("data-cat") : "", title: a.getAttribute("data-tip"), desc: a.getAttribute("data-tip-desc") || "", href: a.getAttribute("href"), icon: a.querySelector("svg").outerHTML });
    });
    document.querySelectorAll("#site-menu-account a.site-dropdown-item").forEach(function (a) {
      items.push({ group: "Account", cat: "", title: a.textContent.trim(), desc: "", href: a.getAttribute("href"), icon: '<svg class="site-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>' });
    });
    return items;
  }

  var backdrop = document.createElement("div");
  backdrop.className = "cmdk-backdrop";
  backdrop.hidden = true;
  backdrop.innerHTML =
    '<div class="cmdk" role="dialog" aria-modal="true" aria-label="Search tools">' +
    '<div class="cmdk-input-row"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true" style="flex:none;color:var(--ink-muted)"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>' +
    '<input class="cmdk-input" type="text" placeholder="Search tools, My Work, settings…" aria-label="Search" role="combobox" aria-expanded="true" aria-controls="cmdkList" autocomplete="off" /></div>' +
    '<ul class="cmdk-list" id="cmdkList" role="listbox"></ul>' +
    '<div class="cmdk-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> to move</span><span><kbd>Enter</kbd> to open</span><span><kbd>Esc</kbd> to close</span></div></div>';
  document.body.appendChild(backdrop);
  var input = backdrop.querySelector(".cmdk-input");
  var list = backdrop.querySelector(".cmdk-list");
  var items = [], shown = [], sel = 0, lastFocus = null;

  /* Typed words that aren't a tool name: "Ask: <words>" (the server picks the tool, /ask?q=)
     plus a few suggestions from the query bar (static/ask_bar.js, GET /api/ask/suggest). */
  var ASK_ICON = '<svg class="site-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
  var SUG_ICONS = {
    syllabus: '<svg class="site-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H20v15H5.5A1.5 1.5 0 0 0 4 19.5v-15Z"/><path d="M4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3M8 7h8M8 11h6"/></svg>',
    recent: '<svg class="site-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>'
  };
  var sugFor = null, sugItems = [], sugTimer = null;
  var activeTool = nav.querySelector(".site-link.is-active[data-tool]");
  var pageTool = activeTool ? activeTool.getAttribute("data-tool") : "home";
  function askItems(q) {
    var raw = input.value.trim();
    var ask = { group: "Ask", cat: "", title: "Ask: " + raw, desc: "Opens the right tool with your words", href: "/ask?q=" + encodeURIComponent(raw), icon: ASK_ICON };
    return [ask].concat(sugFor === q ? sugItems : []);
  }
  function loadSuggestions(q) {
    clearTimeout(sugTimer);
    if (!q || sugFor === q) return;
    sugTimer = setTimeout(function () {
      var url = "/api/ask/suggest?q=" + encodeURIComponent(input.value.trim()) + "&tool=" + encodeURIComponent(pageTool);
      fetch(url, { headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : { suggestions: [] }; })
        .then(function (d) {
          if (input.value.trim().toLowerCase() !== q) return;
          sugFor = q;
          sugItems = (d.suggestions || []).filter(function (x) { return x.type !== "tool" && x.href; }).slice(0, 4).map(function (x) {
            return { group: "Suggestions", cat: "", title: x.label, desc: x.detail || "", href: x.href, icon: SUG_ICONS[x.type] || ASK_ICON };
          });
          if (!backdrop.hidden) render();
        })
        .catch(function () {});
    }, 120);
  }

  function render() {
    var q = input.value.trim().toLowerCase();
    // Best match first: name starts with the words, then name contains them, then only the description/group does.
    var rank = function (it) {
      var t = it.title.toLowerCase();
      if (t.indexOf(q) === 0 || t.indexOf(" " + q) !== -1) return 0;
      return t.indexOf(q) !== -1 ? 1 : 2;
    };
    shown = items.filter(function (it) { return !q || (it.title + " " + it.desc + " " + it.group).toLowerCase().indexOf(q) !== -1; })
      .map(function (it, i) { return { it: it, r: q ? rank(it) : 0, i: i }; })
      .sort(function (a, b) { return a.r - b.r || a.i - b.i; })
      .map(function (x) { return x.it; });
    // keep each group together (the group holding the best match comes first), so headings never repeat
    var order = [];
    shown.forEach(function (it) { if (order.indexOf(it.group) === -1) order.push(it.group); });
    shown = order.reduce(function (acc, g) { return acc.concat(shown.filter(function (it) { return it.group === g; })); }, []);
    var nameHit = shown.some(function (it) { return it.title.toLowerCase().indexOf(q) !== -1; });
    if (q && !nameHit) { shown = askItems(q).concat(shown); loadSuggestions(q); }
    if (sel >= shown.length) sel = Math.max(0, shown.length - 1);
    if (!shown.length) { list.innerHTML = '<li class="cmdk-empty">No matching tool</li>'; return; }
    var html = "", group = null;
    shown.forEach(function (it, i) {
      if (it.group !== group) { group = it.group; html += '<li class="cmdk-group" role="presentation">' + esc(group) + "</li>"; }
      html += '<li class="cmdk-item" role="option" id="cmdk-' + i + '" data-i="' + i + '" aria-selected="' + (i === sel) + '">' +
        '<span class="site-crumb-tile" data-cat="' + esc(it.cat) + '" aria-hidden="true">' + it.icon + "</span>" +
        "<span>" + esc(it.title) + (it.desc ? "<small>" + esc(it.desc) + "</small>" : "") + "</span></li>";
    });
    list.innerHTML = html;
    input.setAttribute("aria-activedescendant", "cmdk-" + sel);
    var cur = list.querySelector('[aria-selected="true"]');
    if (cur) cur.scrollIntoView({ block: "nearest" });
  }
  function open() {
    lastFocus = document.activeElement;
    items = collect(); sel = 0; input.value = "";
    backdrop.hidden = false; render(); input.focus();
  }
  function close() {
    backdrop.hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  function go(i) { var it = shown[i]; if (it) window.location.href = it.href; }

  document.querySelectorAll("[data-command-open]").forEach(function (b) { b.addEventListener("click", open); });
  document.addEventListener("keydown", function (e) {
    var typing = /^(input|textarea|select)$/i.test((e.target.tagName || "")) || e.target.isContentEditable;
    if ((e.key === "k" || e.key === "K") && (e.ctrlKey || e.metaKey)) { e.preventDefault(); backdrop.hidden ? open() : close(); return; }
    if (e.key === "/" && !typing && backdrop.hidden) { e.preventDefault(); open(); }
  });
  input.addEventListener("input", function () { sel = 0; render(); });
  input.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(sel + 1, shown.length - 1); render(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(sel - 1, 0); render(); }
    else if (e.key === "Enter") { e.preventDefault(); go(sel); }
    else if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Tab") { e.preventDefault(); }
  });
  list.addEventListener("mousemove", function (e) {
    var li = e.target.closest(".cmdk-item");
    if (li && +li.dataset.i !== sel) { sel = +li.dataset.i; render(); }
  });
  list.addEventListener("click", function (e) { var li = e.target.closest(".cmdk-item"); if (li) go(+li.dataset.i); });
  backdrop.addEventListener("mousedown", function (e) { if (e.target === backdrop) close(); });
})();
