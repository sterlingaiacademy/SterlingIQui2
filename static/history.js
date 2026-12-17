/* My Work: saves each finished output to the teacher's account on the server
   (private to them, inside their college), so it opens on any computer.

   Before accounts existed, items were kept in this browser (IndexedDB). Those
   are no longer used directly: My Work offers a one-time "add them to my
   account" import (legacyItems / importLegacy / discardLegacy).

   Each tool calls SterlingHistory.save({ id, tool, title, summary, state })
   after a reply; the same id is reused until the teacher starts something new,
   so one paper / deck / evaluation is one entry that updates as they refine it. */
(function () {
  const DB_NAME = "sterling-my-work";
  const STORE = "items";

  const TOOLS = {
    ppt: { label: "Slides & Teaching Script", url: "/ppt-builder" },
    classpack: { label: "Class Pack", url: "/class-pack" },
    platform: { label: "Teaching Assistant", url: "/platform" },
    cia: { label: "Question Paper", url: "/cia-setter" },
    evaluator: { label: "Answer Sheet Marking", url: "/answer-evaluator" },
    batch: { label: "Class Marking", url: "/answer-evaluator" },
    feedback: { label: "Assignment Feedback", url: "/feedback-automation" },
    rubric: { label: "Rubric Builder", url: "/rubric-builder" },
    references: { label: "References", url: "/references" },
  };

  let dbPromise = null;
  function openDb() {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise((resolve, reject) => {
      if (!window.indexedDB) return reject(new Error("This browser cannot save work."));
      const req = indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const store = req.result.createObjectStore(STORE, { keyPath: "id" });
        store.createIndex("updatedAt", "updatedAt");
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return dbPromise;
  }

  function run(mode, fn) {
    return openDb().then(
      (db) =>
        new Promise((resolve, reject) => {
          const tx = db.transaction(STORE, mode);
          const result = fn(tx.objectStore(STORE));
          tx.oncomplete = () => resolve(result && "result" in result ? result.result : undefined);
          tx.onerror = () => reject(tx.error);
          tx.onabort = () => reject(tx.error);
        })
    );
  }

  function newId() {
    return `w${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  }

  /* ----- old browser-only storage (read once for the import) ----- */
  function legacyItems() {
    if (!window.indexedDB) return Promise.resolve([]);
    return run("readonly", (s) => s.getAll()).then((items) => items || []).catch(() => []);
  }

  function discardLegacy() {
    return run("readwrite", (s) => s.clear()).catch(() => {});
  }

  async function importLegacy() {
    const items = await legacyItems();
    if (!items.length) return 0;
    let imported = 0;
    for (let i = 0; i < items.length; i += 50) {
      const resp = await api("/api/work/import", { method: "POST", body: JSON.stringify({ items: items.slice(i, i + 50) }) });
      imported += resp.imported || 0;
    }
    await discardLegacy();
    return imported;
  }

  /* ----- account storage on the server ----- */
  async function api(url, opts = {}) {
    const resp = await fetch(url, Object.assign({ headers: { "Content-Type": "application/json" } }, opts));
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) {
      const err = new Error(data.error || `Request failed (${resp.status})`);
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function list() {
    return api("/api/work").then((d) => d.items || []);
  }

  function get(id) {
    if (!id) return Promise.resolve(undefined);
    return api(`/api/work/${encodeURIComponent(id)}`).catch((err) => {
      if (err.status === 404) return undefined;
      throw err;
    });
  }

  function remove(id) {
    return api(`/api/work/${encodeURIComponent(id)}`, { method: "DELETE" });
  }

  function plainSummary(text, max = 180) {
    const flat = String(text || "")
      .replace(/```[\s\S]*?```/g, " ")
      .replace(/[#*_`>|]/g, " ")
      .replace(/-{3,}/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    return flat.length > max ? `${flat.slice(0, max - 1).trim()}…` : flat;
  }

  async function save(entry) {
    const id = entry.id || newId();
    const resp = await api("/api/work", {
      method: "POST",
      body: JSON.stringify({
        id,
        tool: entry.tool,
        title: (entry.title || "Untitled").slice(0, 160),
        summary: plainSummary(entry.summary || ""),
        state: entry.state || {},
      }),
    });
    if (!entry.quiet) showToast(resp.created ? "Saved to My Work" : "Updated in My Work");
    if (!entry.quiet) window.dispatchEvent(new CustomEvent("sterling:saved", { detail: { id: resp.id || id, tool: entry.tool, title: entry.title } }));
    return resp.id || id;
  }

  /* Save without ever breaking the tool if storage is full or blocked. */
  function saveQuietly(entry) {
    return save(entry).catch((err) => {
      console.warn("My Work: could not save", err);
      return entry.id || null;
    });
  }

  function openIdFromUrl() {
    try {
      return new URLSearchParams(window.location.search).get("open");
    } catch (_) {
      return null;
    }
  }

  /* Remove ?open= so a refresh after "New" doesn't reload the old item. */
  function clearOpenParam() {
    if (!openIdFromUrl()) return;
    const url = new URL(window.location.href);
    url.searchParams.delete("open");
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
  }

  /* Form helpers: remember what the teacher typed so exports (which read the
     form) still work after reopening. File inputs are skipped. */
  function captureFields(ids) {
    const out = {};
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      out[id] = el.type === "checkbox" ? el.checked : el.value;
    });
    return out;
  }

  function restoreFields(fields) {
    Object.entries(fields || {}).forEach(([id, value]) => {
      const el = document.getElementById(id);
      if (!el || el.type === "file") return;
      if (el.type === "checkbox") el.checked = Boolean(value);
      else if (el.tagName === "SELECT" && value && !Array.from(el.options).some((o) => o.value === value)) {
        // e.g. a programme that is no longer in the college setup: keep it selectable
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = value;
        el.appendChild(opt);
        el.value = value;
      } else el.value = value;
    });
  }

  function firstLine(text, max = 90) {
    const line = String(text || "").split("\n").find((l) => l.trim()) || "";
    const clean = line.replace(/^[A-Za-z /]{1,40}:\s*/, "").trim() || line.trim();
    return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
  }

  function openUrl(item) {
    const tool = TOOLS[item.tool];
    return tool ? `${tool.url}?open=${encodeURIComponent(item.id)}` : "/";
  }

  function formatWhen(ts) {
    const d = new Date(ts);
    const now = new Date();
    const time = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    const dayMs = 86400000;
    const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    if (ts >= startOfToday) return `Today, ${time}`;
    if (ts >= startOfToday - dayMs) return `Yesterday, ${time}`;
    const sameYear = d.getFullYear() === now.getFullYear();
    return d.toLocaleDateString([], { day: "numeric", month: "short", year: sameYear ? undefined : "numeric" });
  }

  let toastTimer = null;
  function showToast(text) {
    let el = document.getElementById("myWorkToast");
    if (!el) {
      el = document.createElement("a");
      el.id = "myWorkToast";
      el.href = "/my-work";
      el.className = "my-work-toast";
      el.setAttribute("role", "status");
      document.body.appendChild(el);
    }
    el.textContent = `✓ ${text}`;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  window.SterlingHistory = {
    TOOLS,
    newId,
    list,
    get,
    remove,
    save: saveQuietly,
    legacyItems,
    importLegacy,
    discardLegacy,
    openIdFromUrl,
    clearOpenParam,
    captureFields,
    restoreFields,
    firstLine,
    plainSummary,
    openUrl,
    formatWhen,
  };
})();
