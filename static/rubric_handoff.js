/* Rubric Builder -> Assignment Feedback hand-off (loaded on every page; acts only on
   /feedback-automation?rubric=builder). Rubric Builder puts the rubric as
   "C1: name (marks) — top-level descriptor" lines into sessionStorage; this fills the
   Feedback page's rubric box with them, says so in one line, and tidies the address bar. */
(function () {
  "use strict";
  var KEY = "sterling.rubricHandoff";

  function run() {
    if (location.pathname.replace(/\/+$/, "") !== "/feedback-automation") return;
    var params = new URLSearchParams(location.search);
    if (params.get("rubric") !== "builder") return;

    var payload = null;
    try { payload = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (_) { payload = null; }
    var box = document.getElementById("rubricInput");
    if (payload && payload.text && box) {
      box.value = String(payload.text);
      box.dispatchEvent(new Event("input", { bubbles: true }));
      box.dispatchEvent(new Event("change", { bubbles: true }));
      try { sessionStorage.removeItem(KEY); } catch (_) {}

      var note = document.createElement("p");
      note.className = "field-hint rubric-handoff-note";
      note.setAttribute("role", "status");
      note.style.color = "var(--emerald, #13865f)";
      note.style.fontWeight = "500";
      note.textContent = "Rubric added from Rubric Builder" + (payload.title ? ": " + String(payload.title).slice(0, 80) : "") + ".";
      box.insertAdjacentElement("afterend", note);
      box.focus({ preventScroll: true });
      box.setSelectionRange(0, 0);
      box.scrollTop = 0;
    }

    params.delete("rubric");
    var qs = params.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run);
  else run();
})();
