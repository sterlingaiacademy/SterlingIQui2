/* "Add further reading" for Class Pack, Slides and Teaching Assistant (loaded on every page).

   Adds a small switch next to each tool's main button (remembered in this browser). When it is on and
   a result arrives (the `sterling:result` event from static/ui.js), it looks up real papers and
   background for the topic (POST /api/references/search, not added to recent searches) and adds a
   "Further reading" block in APA 7 with working links under the result.
   Slides: the same APA lines are also added to the deck's `references`, so the PPTX and the teaching
   script PDF get a References slide/section. The deck object is caught as the page reads its
   /api/ppt-builder response, so ppt_builder.html needs no changes. */
(function () {
  "use strict";
  var STORE = "sterling.furtherReading";
  var MAX_PAPERS = 4, MAX_BACKGROUND = 1;

  var PAGES = {
    ppt: { shell: ".ppt-shell", topic: "#topicInput", subject: "#subjectInput", button: "#generateDeckBtn", out: "#pptThread" },
    cp: { shell: ".cp-shell", topic: "#cpTopic", subject: "#cpSubject", button: "#cpSubmitBtn", out: "#packPreview", outside: true },
    plat: { shell: ".plat-shell", topic: "#topicInput", subject: "#subjInput", button: "#platSendBtn", out: "#platThread" },
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function isOn() { try { return localStorage.getItem(STORE) === "1"; } catch (_) { return false; } }
  function setOn(v) { try { localStorage.setItem(STORE, v ? "1" : "0"); } catch (_) {} }

  var page = null, cfg = null;
  var deck = { obj: null, seq: 0, used: 0 };
  var runSeq = 0;

  function css() {
    if (document.getElementById("sqFrStyle")) return;
    var el = document.createElement("style");
    el.id = "sqFrStyle";
    el.textContent = [
      ".sq-fr-toggle{display:flex;align-items:center;gap:10px;margin:12px 0 0;min-height:40px;font:500 13.5px/1.3 var(--font-sans,sans-serif);color:var(--ink-soft,#3b4354);cursor:pointer;user-select:none}",
      ".sq-fr-toggle input{position:absolute;opacity:0;width:1px;height:1px}",
      ".sq-fr-switch{flex:none;position:relative;width:36px;height:20px;border-radius:999px;background:var(--border-strong,#cbc3b3);transition:background-color .14s}",
      ".sq-fr-switch::after{content:'';position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(20,25,35,.22);transition:transform .14s}",
      ".sq-fr-toggle input:checked+.sq-fr-switch{background:var(--navy,#162b49)}",
      ".sq-fr-toggle input:checked+.sq-fr-switch::after{transform:translateX(16px)}",
      ".sq-fr-toggle input:focus-visible+.sq-fr-switch{outline:2px solid var(--gold,#b47b22);outline-offset:2px}",
      ".sq-fr-toggle small{color:var(--ink-muted,#656e80);font-weight:400}",
      ".plat-composer .sq-fr-toggle{margin:0 0 8px}",
      ".sq-fr{margin:16px 0 4px;padding:16px 18px;border:1px solid var(--border,#e3ddd1);border-left:3px solid var(--gold,#b47b22);border-radius:var(--radius-md,11px);background:var(--surface-elevated,#fffdf9);font:400 13.8px/1.58 var(--font-sans,sans-serif);color:var(--ink-soft,#3b4354);white-space:normal;overflow-wrap:anywhere}",
      ".sq-fr-head{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;margin-bottom:8px}",
      ".sq-fr-head strong{font:600 17px/1.3 var(--font-serif,Georgia,serif);color:var(--ink,#141923)}",
      ".sq-fr-head span{font-size:12px;color:var(--ink-muted,#656e80)}",
      ".sq-fr-head a{margin-left:auto;font-size:13px;font-weight:600;color:color-mix(in srgb,var(--navy,#162b49) var(--ink-keep,100%),#fff);text-decoration:none}",
      ".sq-fr-head a:hover{text-decoration:underline}",
      ".sq-fr ol{margin:0;padding-left:20px}.sq-fr li{margin:0 0 8px;padding-left:2px}",
      ".sq-fr li a{color:color-mix(in srgb,var(--navy,#162b49) var(--ink-keep,100%),#fff)}",
      ".sq-fr-tag{display:inline-block;margin-left:6px;font:600 11px/1 var(--font-sans,sans-serif);padding:3px 7px;border-radius:999px;background:var(--emerald-soft,#e8f5ee);color:color-mix(in srgb, var(--emerald,#17724d) var(--ink-keep, 100%), #fff);vertical-align:1px;text-decoration:none}",
      ".sq-fr-foot{margin-top:6px;font-size:12.5px;color:var(--ink-muted,#656e80)}",
      ".sq-fr-wait{color:var(--ink-muted,#656e80)}",
    ].join("\n");
    document.head.appendChild(el);
  }

  function addToggle() {
    var btn = document.querySelector(cfg.button);
    if (!btn || document.getElementById("sqFrToggle")) return;
    var label = document.createElement("label");
    label.className = "sq-fr-toggle";
    label.innerHTML = '<input type="checkbox" id="sqFrToggle" /><span class="sq-fr-switch" aria-hidden="true"></span>' +
      "<span>Add further reading <small>real papers, APA</small></span>";
    var box = label.querySelector("input");
    box.checked = isOn();
    box.addEventListener("change", function () { setOn(box.checked); });
    if (page === "plat") {
      var row = btn.closest(".plat-composer-row") || btn.parentNode;
      row.parentNode.insertBefore(label, row);
    } else if (page === "ppt") {
      var stack = btn.closest(".ppt-btn-stack") || btn;
      stack.parentNode.insertBefore(label, stack.nextSibling);
    } else {
      btn.parentNode.insertBefore(label, btn.nextSibling);
    }
  }

  // Slides: keep a handle on the deck object the page itself uses (same object, so changes reach the export).
  function watchDeck() {
    var prev = window.fetch;
    window.fetch = function (input, init) {
      var p = prev.apply(this, arguments);
      var path = "";
      try { path = new URL(typeof input === "string" ? input : input.url, location.href).pathname; } catch (_) {}
      if (path !== "/api/ppt-builder") return p;
      return p.then(function (resp) {
        try {
          var json = resp.json.bind(resp);
          resp.json = function () {
            return json().then(function (d) {
              if (d && d.type === "deck" && d.deck && typeof d.deck === "object") { deck.obj = d.deck; deck.seq++; }
              return d;
            });
          };
        } catch (_) {}
        return resp;
      });
    };
  }

  function topicText() {
    var t = document.querySelector(cfg.topic), s = document.querySelector(cfg.subject);
    var topic = t && t.value ? t.value.trim() : "";
    if (!topic && page === "ppt" && deck.obj && deck.obj.deck_title) topic = String(deck.obj.deck_title);
    return topic || (s && s.value ? s.value.trim() : "");
  }

  function linkify(html) {
    return html.replace(/(https?:\/\/[^\s<]+[^\s<.,;)])/g, function (u) {
      return '<a href="' + u + '" target="_blank" rel="noopener">' + u + "</a>";
    });
  }

  function place(block, out) {
    var old = document.getElementById("sqFrBlock");
    if (old && old !== block) old.remove();
    if (cfg.outside) out.parentNode.insertBefore(block, out.nextSibling);
    else out.appendChild(block);
  }

  function onResult(e) {
    var d = (e && e.detail) || {};
    if (d.page !== page || !d.ok || !isOn()) return;
    if (page === "ppt") {
      if (deck.seq === deck.used || !deck.obj) return; // a planning question, not a new deck
      deck.used = deck.seq;
    }
    var out = d.output || document.querySelector(cfg.out);
    var topic = topicText();
    if (!out || topic.length < 2) return;
    var seq = ++runSeq;
    var block = document.createElement("section");
    block.className = "sq-fr";
    block.id = "sqFrBlock";
    block.setAttribute("aria-label", "Further reading");
    block.innerHTML = '<div class="sq-fr-head"><strong>Further reading</strong><span>APA 7</span></div><div class="sq-fr-wait" role="status">Finding readings…</div>';
    place(block, out);

    fetch("/api/references/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: topic.slice(0, 160), remember: false, filters: {} }),
    })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("search failed")); })
      .then(function (data) {
        if (seq !== runSeq) return;
        var papers = (data.papers || []).slice(0, MAX_PAPERS);
        var bg = (data.background || []).slice(0, MAX_BACKGROUND);
        var items = papers.concat(bg).filter(function (x) { return x.cite && x.cite.apa; });
        if (!items.length) {
          block.querySelector(".sq-fr-wait").textContent = "No readings found for “" + topic + "”.";
          return;
        }
        var list = items.map(function (x) {
          var pdf = /^https?:\/\//.test(x.pdf || "") ? x.pdf : "";
          return "<li>" + linkify(x.cite.apa.html) +
            (pdf ? '<a class="sq-fr-tag" href="' + esc(pdf) + '" target="_blank" rel="noopener">Free PDF</a>' : x.free ? '<span class="sq-fr-tag">Free to read</span>' : "") +
            "</li>";
        }).join("");
        var more = "/references?q=" + encodeURIComponent(topic);
        var added = false;
        if (page === "ppt" && deck.obj) {
          var refs = Array.isArray(deck.obj.references) ? deck.obj.references : (deck.obj.references = []);
          items.forEach(function (x) {
            var line = x.cite.apa.text;
            if (refs.indexOf(line) === -1) { refs.push(line); added = true; }
          });
        }
        block.innerHTML = '<div class="sq-fr-head"><strong>Further reading</strong><span>APA 7 · OpenAlex and Wikipedia</span>' +
          '<a href="' + esc(more) + '" target="_blank" rel="noopener">More readings</a></div><ol>' + list + "</ol>" +
          (page === "ppt" ? '<div class="sq-fr-foot">' + (added ? "Added to the References slide in the PowerPoint and script downloads." : "Already in the References slide.") + "</div>" : "");
      })
      .catch(function () {
        if (seq !== runSeq) return;
        var w = block.querySelector(".sq-fr-wait");
        if (w) w.textContent = "Couldn’t load readings just now. Open References to search.";
      });
  }

  function init() {
    Object.keys(PAGES).some(function (k) {
      if (document.querySelector(PAGES[k].shell) && document.querySelector(PAGES[k].button)) { page = k; cfg = PAGES[k]; return true; }
      return false;
    });
    if (!page) return;
    css();
    addToggle();
    if (page === "ppt") watchDeck();
    window.addEventListener("sterling:result", onResult);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
