/*
 * jsPDF's built-in fonts (Times, Helvetica, Courier) only know the Windows-1252
 * character set. One character outside it, such as ₹ or ✔, makes jsPDF write the
 * whole line in a different encoding, and the line prints as garbage.
 * Load this file after jsPDF: it swaps those characters for safe equivalents
 * before any text reaches the PDF (including jspdf-autotable tables).
 */
(function () {
  if (!window.jspdf || !window.jspdf.jsPDF) return;
  var API = window.jspdf.jsPDF.API;
  if (API.__sterlingSafeText) return;

  var CP1252_EXTRA = "€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ";
  var MAP = {
    "₹": "Rs. ", "✔": "(ok)", "✓": "(ok)", "✅": "(ok)", "✘": "(x)", "✗": "(x)", "❌": "(x)",
    "→": "->", "←": "<-", "⇒": "=>", "↔": "<->", "≤": "<=", "≥": ">=", "≠": "!=", "≈": "~",
    "−": "-", "‐": "-", "‑": "-", "‒": "-", "―": "-", "∑": "Sum", "√": "sqrt", "∞": "infinity",
    "Δ": "Delta ", "δ": "delta", "σ": "sigma", "μ": "mu", "π": "pi", "α": "alpha", "β": "beta",
    "λ": "lambda", "ρ": "rho", "θ": "theta", "χ": "chi", "²": "²", "³": "³",
    " ": " ", " ": " ", " ": " ", "​": "", "️": "",
  };

  function safeChar(ch) {
    var code = ch.charCodeAt(0);
    if (code === 10 || code === 13 || code === 9) return ch;
    if ((code >= 32 && code <= 126) || (code >= 160 && code <= 255)) return ch;
    if (CP1252_EXTRA.indexOf(ch) !== -1) return ch;
    if (Object.prototype.hasOwnProperty.call(MAP, ch)) return MAP[ch];
    // Accented letters outside the set: drop the accent (e.g. "ő" -> "o").
    var base = ch.normalize ? ch.normalize("NFKD").replace(/[̀-ͯ]/g, "") : "";
    if (base && base !== ch && Array.prototype.every.call(base, function (c) { return safeChar(c) === c; })) return base;
    return "?";
  }

  function safe(value) {
    if (typeof value === "string") return Array.from(value).map(safeChar).join("");
    if (Array.isArray(value)) return value.map(safe);
    return value;
  }

  var WRAPPED = ["text", "splitTextToSize", "getTextWidth", "getStringUnitWidth"];
  function patchDoc(doc) {
    WRAPPED.forEach(function (name) {
      var orig = doc[name];
      if (typeof orig !== "function" || orig.__sterlingSafe) return;
      var wrapped = function (text) {
        var args = Array.prototype.slice.call(arguments);
        args[0] = safe(text);
        return orig.apply(this, args);
      };
      wrapped.__sterlingSafe = true;
      doc[name] = wrapped;
    });
    return doc;
  }

  // jsPDF 2.x creates text() per document, so wrap the constructor.
  var Orig = window.jspdf.jsPDF;
  function SafeJsPDF() {
    var doc = new (Function.prototype.bind.apply(Orig, [null].concat(Array.prototype.slice.call(arguments))))();
    return patchDoc(doc);
  }
  SafeJsPDF.prototype = Orig.prototype;
  Object.getOwnPropertyNames(Orig).forEach(function (k) {
    if (["length", "name", "prototype", "arguments", "caller"].indexOf(k) === -1) {
      try { SafeJsPDF[k] = Orig[k]; } catch (e) { /* read-only static */ }
    }
  });
  window.jspdf.jsPDF = SafeJsPDF;
  if (window.jsPDF === Orig) window.jsPDF = SafeJsPDF;
  API.__sterlingSafeText = true;
  window.sterlingPdfSafeText = safe;
})();
