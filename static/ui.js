/* Shared interface behaviour for every page:
   an "AI is working" panel with the current step and a timer while a tool generates.
   It only reads the page; no tool's own JavaScript depends on it.
   It also adds the account's CSRF token to every same-site request that changes
   data, and sends the teacher to the login page if their session has ended. */
(function () {
  const nativeFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    init = init || {};
    const method = String(init.method || (input && input.method) || "GET").toUpperCase();
    const url = new URL(typeof input === "string" ? input : input.url, window.location.href);
    const sameOrigin = url.origin === window.location.origin;
    if (sameOrigin && method !== "GET" && method !== "HEAD") {
      const meta = document.querySelector('meta[name="csrf-token"]');
      const headers = new Headers(init.headers || (input && input.headers) || {});
      if (meta && !headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", meta.content);
      init = Object.assign({}, init, { headers });
    }
    return nativeFetch(input, init).then((resp) => {
      if (sameOrigin && resp.status === 401 && url.pathname.startsWith("/api/")) {
        const next = window.location.pathname + window.location.search;
        window.location.href = "/login?next=" + encodeURIComponent(next);
      }
      return resp;
    });
  };

  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- "AI is working" panel ---------- */
  const STEPS = {
    cia: ["Reading your course outcomes", "Choosing question types for each Bloom's level", "Writing the questions", "Checking that the marks add up", "Preparing the answer key"],
    eval: ["Reading the question paper and answer key", "Reading the student's answers", "Marking each question", "Checking the total", "Writing feedback for the student"],
    fb: ["Reading your rubric", "Finding the student's own words for each criterion", "Writing one next step per criterion", "Keeping it short and kind"],
    plat: ["Understanding your request", "Gathering examples and sources", "Writing the draft", "Checking numbers and timings"],
    ppt: ["Planning the slide sequence", "Writing the slide content", "Adding examples and case studies", "Writing the teaching script"],
    cp: ["Writing the lesson plan", "Building the slides", "Writing the teaching script", "Creating the exit quiz"],
    syl: ["Reading the file", "Finding the units", "Picking out topics and outcomes", "Checking hours and books"],
  };
  const TITLES = {
    cia: "Writing your question paper", eval: "Marking the answer sheet", fb: "Drafting feedback",
    plat: "Working on your request", ppt: "Building your slides", cp: "Preparing your class pack", syl: "Reading your syllabus",
  };
  const OUTPUT = { cia: "#ciaThread", eval: "#evalThread", fb: "#fbThread", plat: "#platThread", ppt: "#pptThread", cp: "#packPreview", syl: "#sylAddMsg" };
  let page = null; // which tool this is, found once the page has loaded

  const MAIN_BUTTONS = '[class*="-primary-btn"], .plat-send-btn';
  const ANY_BUTTONS = 'button';
  const isBusy = (b) => b.disabled && /(\.\.\.|…)\s*$/.test((b.textContent || "").trim());

  // Typical time each tool takes, in seconds: sets how fast the bar fills and the steps tick off.
  const TYPICAL = { cia: 14, eval: 12, fb: 9, plat: 12, ppt: 40, cp: 22, syl: 10 };

  let loader = null, stageSkel = null, ticker = null, started = 0;
  const elapsed = (ms) => {
    const s = Math.round(ms / 1000);
    return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
  };
  function buildStageSkeleton() {
    return (
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px">' +
        '<span class="sq-skel-pill" style="width:130px;height:22px"></span>' +
        '<span class="sq-skel-pill" style="width:86px;height:22px"></span>' +
      '</div>' +
      '<span class="sq-skel-line" style="width:68%;height:26px"></span>' +
      '<span class="sq-skel-line" style="width:92%;height:14px"></span>' +
      '<div class="ui-stage-skel-grid">' +
        '<span class="sq-skel-pill" style="width:64px;height:22px"></span>' +
        '<div style="display:flex;flex-direction:column;gap:8px"><span class="sq-skel-line" style="width:88%;height:15px"></span><span class="sq-skel-line" style="width:62%;height:13px"></span></div>' +
        '<span class="sq-skel-pill" style="width:54px;height:22px"></span>' +
      '</div>' +
      '<div class="ui-stage-skel-grid">' +
        '<span class="sq-skel-pill" style="width:64px;height:22px"></span>' +
        '<div style="display:flex;flex-direction:column;gap:8px"><span class="sq-skel-line" style="width:94%;height:15px"></span><span class="sq-skel-line" style="width:71%;height:13px"></span></div>' +
        '<span class="sq-skel-pill" style="width:54px;height:22px"></span>' +
      '</div>' +
      '<div class="ui-stage-skel-grid">' +
        '<span class="sq-skel-pill" style="width:64px;height:22px"></span>' +
        '<div style="display:flex;flex-direction:column;gap:8px"><span class="sq-skel-line" style="width:80%;height:15px"></span><span class="sq-skel-line" style="width:55%;height:13px"></span></div>' +
        '<span class="sq-skel-pill" style="width:54px;height:22px"></span>' +
      '</div>'
    );
  }
  function showLoader() {
    if (loader || !page) return;
    const out = document.querySelector(OUTPUT[page]);
    if (!out) return;
    const steps = STEPS[page] || ["Working on it"];
    loader = document.createElement("div");
    loader.className = "ui-loader";
    loader.innerHTML =
      '<div class="ui-loader-row"><span class="ui-loader-spin" aria-hidden="true"></span>' +
      `<div class="ui-loader-text"><div class="ui-loader-title">${TITLES[page] || "Working on it"}…</div>` +
      '<div class="ui-loader-step" role="status"></div></div>' +
      '<span class="ui-loader-time" aria-hidden="true">0s</span></div>' +
      '<div class="ui-loader-bar" aria-hidden="true"><span class="ui-loader-fill"></span></div>';
    out.parentNode.insertBefore(loader, out);
    if (page !== "syl") {
      stageSkel = document.createElement("div");
      stageSkel.className = "ui-stage-skeleton";
      stageSkel.setAttribute("aria-hidden", "true");
      stageSkel.innerHTML = buildStageSkeleton();
      out.parentNode.insertBefore(stageSkel, out);
      out.parentNode.classList.add("is-generating-stage");
    }
    const el = loader;
    const stepEl = el.querySelector(".ui-loader-step");
    const timeEl = el.querySelector(".ui-loader-time");
    const fill = el.querySelector(".ui-loader-fill");
    const typical = (TYPICAL[page] || 12) * 1000;
    const stepEvery = Math.max(2600, typical * 0.3);
    let current = -1;
    started = Date.now();
    const update = () => {
      const t = Date.now() - started;
      const i = Math.min(Math.floor(t / stepEvery), steps.length - 1);
      if (i !== current) {
        current = i;
        stepEl.textContent = steps[i];
      }
      // Eases towards 92% and only reaches the end when the answer arrives.
      fill.style.transform = `scaleX(${(0.04 + 0.88 * (1 - Math.exp(-t / typical))).toFixed(3)})`;
      timeEl.textContent = elapsed(t);
    };
    update();
    ticker = setInterval(update, 400);
  }
  function hideLoader() {
    if (!loader) return;
    clearInterval(ticker);
    const el = loader; loader = null;
    const out = document.querySelector(OUTPUT[page]);
    if (stageSkel) { stageSkel.remove(); stageSkel = null; }
    if (out && out.parentNode) out.parentNode.classList.remove("is-generating-stage");
    const last = out && out.lastElementChild;
    const ok = !(last && /(^|\s)(error|\w+-error)(\s|$)/.test(last.className || ""));
    const collapse = () => {
      if (!el.animate || reduceMotion) { el.remove(); return; }
      const h = el.offsetHeight;
      el.animate(
        [{ height: `${h}px`, opacity: 1, marginBottom: "16px" }, { height: "0px", opacity: 0, marginBottom: "0px", paddingTop: "0px", paddingBottom: "0px" }],
        { duration: 180, easing: "ease-out", fill: "forwards" }
      ).onfinish = () => el.remove();
    };
    if (ok) {
      el.classList.add("is-finished");
      el.querySelector(".ui-loader-fill").style.transform = "scaleX(1)";
      const doneTitle = el.querySelector(".ui-loader-title");
      doneTitle.textContent = "Done";
      el.querySelector(".ui-loader-step").textContent = "";
      setTimeout(collapse, reduceMotion ? 0 : 350);
    } else {
      collapse();
    }
    window.dispatchEvent(new CustomEvent("sterling:result", { detail: { page, ok, output: out } }));
  }

  function watchBusy() {
    setInterval(() => {
      let mainBusy = false;
      document.querySelectorAll(ANY_BUTTONS).forEach((b) => {
        const busy = isBusy(b);
        if (busy !== b.classList.contains("is-busy")) b.classList.toggle("is-busy", busy);
        if (busy && b.matches(MAIN_BUTTONS)) mainBusy = true;
      });
      // Slides: the main button reads "Working…" while busy; Teaching Assistant: "Running..."
      if (mainBusy) showLoader(); else hideLoader();
    }, 250);
  }

  /* ---------- File pickers become drop zones ----------
     The real <input type="file"> is stretched invisibly over the zone, so clicking, keyboard use
     and dropping files all go through the browser's own picker; the page's "change" handlers are untouched.
     A page with its own drop area marks the input (or a parent) data-no-dropzone. */
  function dropzones() {
    document.querySelectorAll('input[type="file"]').forEach((input) => {
      if (input.closest(".dropzone, [data-no-dropzone]") || input.hasAttribute("data-no-dropzone") || input.classList.contains("visually-hidden") || input.hidden) return;
      const images = /image/.test(input.accept || "");
      const many = input.multiple;
      // phones and tablets have no drag and drop: say "Tap to choose" there
      const touch = window.matchMedia && window.matchMedia("(hover: none) and (pointer: coarse)").matches;
      const what = images ? (many ? "photos" : "a photo") : (many ? "files" : "a file");
      const idle = touch ? "Tap to choose " + what : "Drop " + what + " here, or click to choose";
      const types = images ? "JPG or PNG" : (input.accept || "").split(",").map((t) => t.replace(".", "").trim().toUpperCase()).filter(Boolean).join(", ");
      const zone = document.createElement("div");
      zone.className = "dropzone";
      zone.innerHTML =
        '<span class="dropzone-icon" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg></span>' +
        `<span class="dropzone-text"><strong>${idle}</strong>${types ? `<span>${types}</span>` : ""}</span>`;
      input.parentNode.insertBefore(zone, input);
      zone.appendChild(input);
      const title = zone.querySelector("strong");
      let shown = -1;
      const refresh = () => {
        const n = input.files ? input.files.length : 0;
        if (n === shown) return;
        shown = n;
        zone.classList.toggle("has-files", n > 0);
        title.textContent = n === 0 ? idle : n === 1 ? input.files[0].name : `${n} files chosen`;
      };
      input.addEventListener("change", refresh);
      setInterval(refresh, 800); // pages clear the picker in code (no event), so check now and then
      ["dragenter", "dragover"].forEach((t) => input.addEventListener(t, () => zone.classList.add("is-over")));
      ["dragleave", "drop"].forEach((t) => input.addEventListener(t, () => zone.classList.remove("is-over")));
    });
  }

  function init() {
    page = Object.keys(OUTPUT).find((k) => document.querySelector(`.${k}-shell`)) || null;
    dropzones();
    watchBusy();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();

/* Small, safe Markdown renderer for previews: headings, bullets, numbered lists, tables, bold, italics. */
window.SterlingMarkdown = (function () {
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const inline = (t) => esc(t)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  function render(md) {
    const lines = String(md || "").replace(/\r/g, "").split("\n");
    const out = [];
    let list = null, para = [];
    const flushPara = () => { if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; } };
    const flushList = () => { if (list) { out.push(`<${list.tag}>${list.items.map((i) => `<li>${inline(i)}</li>`).join("")}</${list.tag}>`); list = null; } };
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const t = line.trim();
      if (!t || /^```/.test(t) || /^-{3,}$/.test(t)) { flushPara(); flushList(); continue; }
      let m;
      if ((m = t.match(/^(#{1,6})\s+(.*)$/))) {
        flushPara(); flushList();
        const level = Math.min(m[1].length + 1, 5);
        out.push(`<h${level}>${inline(m[2])}</h${level}>`);
        continue;
      }
      if (/^\|.*\|$/.test(t)) {
        flushPara(); flushList();
        const rows = [];
        while (i < lines.length && /^\|.*\|$/.test(lines[i].trim())) { rows.push(lines[i].trim()); i++; }
        i--;
        const cells = (r) => r.slice(1, -1).split("|").map((c) => c.trim());
        const body = rows.filter((r) => !/^\|[\s:|-]+\|$/.test(r));
        if (!body.length) continue;
        const head = cells(body[0]);
        out.push(`<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>` +
          body.slice(1).map((r) => `<tr>${cells(r).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("") + "</tbody></table>");
        continue;
      }
      if ((m = t.match(/^[-*•]\s+(.*)$/)) || (m = t.match(/^\d+[.)]\s+(.*)$/))) {
        flushPara();
        const tag = /^\d/.test(t) ? "ol" : "ul";
        if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] }; }
        list.items.push(m[1]);
        continue;
      }
      flushList();
      para.push(t);
    }
    flushPara(); flushList();
    return out.join("");
  }
  return { render };
})();
