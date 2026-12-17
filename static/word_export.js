/* Shared "Download Word" helper: posts text to /api/export-docx and saves the .docx. */
(function () {
  async function download(btn, opts) {
    const content = (opts.content || "").trim();
    if (!content) return;
    const orig = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "Preparing…"; }
    try {
      const resp = await fetch("/api/export-docx", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          content,
          title: opts.title || "Faculty Output",
          subtitle: opts.subtitle || "",
          filename: opts.filename || opts.title || "document",
        }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        alert(err.error || "Could not create the Word file.");
        return;
      }
      const blob = await resp.blob();
      const m = /filename="([^"]+)"/.exec(resp.headers.get("Content-Disposition") || "");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = m ? m[1] : "document.docx";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (e) {
      alert("Could not create the Word file: " + e.message);
    } finally {
      if (btn) { btn.textContent = orig; btn.disabled = false; }
    }
  }
  window.SterlingWord = { download };
})();
