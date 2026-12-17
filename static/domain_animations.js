/**
 * STERLING IQ — Duolingo-Style Chunky Cartoon Business Micro-Scenes
 * Vibrant cel-shaded 2D cartoon badges with bold rounded outlines, glossy highlights,
 * and bouncy squash-and-stretch motion for every business domain in Math in Business.
 */
window.SterlingDomainAnimations = (() => {
  const DOMAINS = [
    { id: "furniture", label: "Furniture & Crafting", regex: /furniture|chair|table|wood|desk|sofa|cabinet|carpenter|workshop/i },
    { id: "electronics", label: "Electronics & Tech", regex: /electronic|chip|circuit|semiconductor|screw|panel|bom|mrp|phone|laptop|hardware|sensor|automaker|factory|software|saas|nvidia|apple|motorola|gigafactory/i },
    { id: "coffee_food", label: "Café & Food Business", regex: /coffee|roaster|café|cafe|restaurant|meal|food|barista|starbucks|mcdonald|subway|chipotle|bakery|kitchen|menu/i },
    { id: "aviation_travel", label: "Aviation & Mobility", regex: /airline|flight|plane|delta|uber|driver|route|map|disney|park|ride|travel|hotel/i },
    { id: "logistics_warehouse", label: "Logistics & Delivery", regex: /warehouse|inventory|truck|delivery|supply|shipping|freight|fedex|walmart|distributor|package|fleet|eoq|order quantity/i },
    { id: "media_streaming", label: "Streaming & Media", regex: /\b(netflix|spotify|stream\w*|recommend\w*|thumbnail|music|show|movie|ad|ads|advertising|marketing|social|campaign|super bowl|click|subscriber)\b/i },
    { id: "pharma_health", label: "Pharma & Healthcare", regex: /\b(drug|pharma|pfizer|clinical|trial|health\w*|medical|hospital|patient)\b/i },
    { id: "realestate", label: "Real Estate & Property", regex: /\b(home|house|zillow|property|real estate|rent|building|facility|plant)\b/i },
    { id: "accounting_org", label: "Accounting & Operations", regex: /\b(account\w*|reciprocal|overhead|allocation|it supports|hr|division|audit|ledger|corporate|staff|queue|server)\b/i },
    { id: "finance_banking", label: "Finance & Markets", regex: /bank|loan|interest|npv|irr|invest|portfolio|stock|bond|option|hedge|treasury|credit|card|visa|fraud|insurance|geico|cash flow|capital|equity|dividend|berkshire|vanguard/i },
    { id: "retail_ecommerce", label: "Retail & E-Commerce", regex: /retail|store|shop|e-commerce|ecommerce|amazon|zara|costco|price|pricing|discount|margin|basket|demand|sale/i },
  ];

  function detectDomain(text) {
    const src = String(text || "");
    for (const d of DOMAINS) {
      if (d.regex.test(src)) return d;
    }
    return { id: "analytics", label: "Business Strategy" };
  }

  // Bold cartoon outline color: #1A2234, chunky rounded strokes, cel-shaded fills & highlights
  const SVGS = {
    coffee_food: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="34" cy="60" rx="22" ry="4.5" fill="#1A2234" opacity="0.12"/>
        <!-- Puffy cartoon steam clouds -->
        <g class="dom-steam">
          <circle cx="26" cy="17" r="4.5" fill="#FFF" stroke="#CBD5E1" stroke-width="2"/>
          <circle cx="31" cy="14" r="5.5" fill="#FFF" stroke="#CBD5E1" stroke-width="2"/>
        </g>
        <g class="dom-steam d2">
          <circle cx="41" cy="19" r="4" fill="#FFF" stroke="#CBD5E1" stroke-width="2"/>
        </g>
        <!-- Chunky saucer & smiling latte mug -->
        <g class="dom-bounce">
          <path d="M50 33 H57 A6.5 6.5 0 0 1 57 46 H50" fill="none" stroke="#F59E0B" stroke-width="5" stroke-linecap="round"/>
          <path d="M50 33 H57 A6.5 6.5 0 0 1 57 46 H50" fill="none" stroke="#1A2234" stroke-width="2.4" stroke-linecap="round"/>
          <path d="M16 28 H52 V42 A15 15 0 0 1 37 57 H31 A15 15 0 0 1 16 42 Z" fill="#FF6B6B" stroke="#1A2234" stroke-width="2.6" stroke-linejoin="round"/>
          <path d="M21 32 V42 A10 10 0 0 0 25 49" fill="none" stroke="#FFA8A8" stroke-width="3" stroke-linecap="round"/>
          <ellipse cx="34" cy="28" rx="18" ry="4.5" fill="#FFF8EB" stroke="#1A2234" stroke-width="2.4"/>
          <ellipse cx="34" cy="28.5" rx="13.5" ry="2.6" fill="#9C6644"/>
          <!-- Cute happy face on mug -->
          <circle cx="28.5" cy="41" r="2.1" fill="#1A2234"/>
          <circle cx="39.5" cy="41" r="2.1" fill="#1A2234"/>
          <path d="M31.5 44 Q34 47 36.5 44" fill="none" stroke="#1A2234" stroke-width="2.2" stroke-linecap="round"/>
          <rect x="11" y="55" width="46" height="5" rx="2.5" fill="#FBBF24" stroke="#1A2234" stroke-width="2.3"/>
        </g>
      </svg>`,

    logistics_warehouse: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="58" rx="26" ry="4" fill="#1A2234" opacity="0.13"/>
        <!-- Puffy exhaust cloud -->
        <circle cx="9" cy="46" r="4.2" fill="#E2E8F0" stroke="#94A3B8" stroke-width="1.8" class="dom-steam"/>
        <!-- Bouncy chubby delivery truck -->
        <g class="dom-drive">
          <rect x="13" y="22" width="30" height="26" rx="6" fill="#1B74E4" stroke="#1A2234" stroke-width="2.6"/>
          <rect x="17" y="26" width="22" height="6" rx="3" fill="#60A5FA"/>
          <path d="M43 30 H54 C57 30 60 34 61 38 V48 H43 Z" fill="#FBBF24" stroke="#1A2234" stroke-width="2.6" stroke-linejoin="round"/>
          <path d="M46 34 H53 L56 39 H46 Z" fill="#CFFAFE" stroke="#1A2234" stroke-width="2" stroke-linejoin="round"/>
          <!-- Cardboard parcel badge on truck -->
          <rect x="22" y="34" width="12" height="10" rx="2" fill="#F4A261" stroke="#1A2234" stroke-width="2"/>
          <!-- Chunky wheels -->
          <circle cx="24" cy="50" r="6.5" fill="#334155" stroke="#1A2234" stroke-width="2.5"/>
          <circle cx="24" cy="50" r="2.5" fill="#F8FAFC"/>
          <circle cx="51" cy="50" r="6.5" fill="#334155" stroke="#1A2234" stroke-width="2.5"/>
          <circle cx="51" cy="50" r="2.5" fill="#F8FAFC"/>
        </g>
      </svg>`,

    aviation_travel: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <!-- Fluffy cartoon cloud -->
        <g class="dom-float d2">
          <path d="M14 54 H40 A6 6 0 0 0 40 43 A8 8 0 0 0 25 40 A6.5 6.5 0 0 0 14 46 Z" fill="#FFFFFF" stroke="#1A2234" stroke-width="2.2" stroke-linejoin="round"/>
        </g>
        <!-- Chubby cartoon jet airplane -->
        <g class="dom-fly">
          <path d="M18 35 L12 24 H20 L27 32 Z" fill="#EF4444" stroke="#1A2234" stroke-width="2.3" stroke-linejoin="round"/>
          <rect x="16" y="28" width="42" height="15" rx="7.5" transform="rotate(-12 37 35)" fill="#38BDF8" stroke="#1A2234" stroke-width="2.5"/>
          <rect x="20" y="30" width="34" height="5" rx="2.5" transform="rotate(-12 37 35)" fill="#BAE6FD"/>
          <path d="M47 26 L54 27 L50 31 Z" fill="#CFFAFE" stroke="#1A2234" stroke-width="1.8" stroke-linejoin="round"/>
          <path d="M31 37 L24 49 H33 L42 36 Z" fill="#FBBF24" stroke="#1A2234" stroke-width="2.4" stroke-linejoin="round"/>
        </g>
      </svg>`,

    finance_banking: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="24" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- 3D Jelly Bar Chart + Shiny Gold Coin + Bouncy Rocket Arrow -->
        <rect x="13" y="40" width="11" height="17" rx="4" fill="#60A5FA" stroke="#1A2234" stroke-width="2.4" class="dom-bar"/>
        <rect x="28" y="30" width="11" height="27" rx="4" fill="#34D399" stroke="#1A2234" stroke-width="2.4" class="dom-bar d2"/>
        <rect x="43" y="20" width="11" height="37" rx="4" fill="#FBBF24" stroke="#1A2234" stroke-width="2.4" class="dom-bar d3"/>
        <g class="dom-bounce">
          <circle cx="52" cy="17" r="9.5" fill="#FDE047" stroke="#1A2234" stroke-width="2.4"/>
          <circle cx="52" cy="17" r="6" fill="none" stroke="#F59E0B" stroke-width="1.8"/>
          <path d="M52 13 V21 M49.5 15.5 H54.5" stroke="#1A2234" stroke-width="2.1" stroke-linecap="round"/>
        </g>
        <path d="M13 33 L29 22 L40 24" fill="none" stroke="#16A34A" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,

    retail_ecommerce: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="60" rx="21" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- Plump cheerful shopping bag with rosy smile & swinging gold tag -->
        <g class="dom-bounce">
          <path d="M25 25 V18 A11 11 0 0 1 47 18 V25" fill="none" stroke="#1A2234" stroke-width="3" stroke-linecap="round"/>
          <rect x="16" y="23" width="40" height="35" rx="8" fill="#A855F7" stroke="#1A2234" stroke-width="2.6"/>
          <rect x="20" y="27" width="8" height="26" rx="4" fill="#C084FC" opacity="0.65"/>
          <circle cx="30" cy="39" r="2.2" fill="#1A2234"/>
          <circle cx="42" cy="39" r="2.2" fill="#1A2234"/>
          <path d="M33 43 Q36 46 39 43" fill="none" stroke="#1A2234" stroke-width="2.2" stroke-linecap="round"/>
          <g class="dom-swing" style="transform-origin:47px 25px">
            <rect x="44" y="28" width="13" height="15" rx="3.5" fill="#FBBF24" stroke="#1A2234" stroke-width="2.2"/>
            <circle cx="50.5" cy="32" r="1.6" fill="#FFFFFF"/>
          </g>
        </g>
      </svg>`,

    electronics: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <!-- Cute chunky bot/chip module with glowing mint screen & gold pins -->
        <g class="dom-bounce">
          <g fill="#FBBF24" stroke="#1A2234" stroke-width="2">
            <rect x="22" y="9" width="6" height="8" rx="2"/><rect x="33" y="9" width="6" height="8" rx="2"/><rect x="44" y="9" width="6" height="8" rx="2"/>
            <rect x="22" y="55" width="6" height="8" rx="2"/><rect x="33" y="55" width="6" height="8" rx="2"/><rect x="44" y="55" width="6" height="8" rx="2"/>
            <rect x="9" y="24" width="8" height="6" rx="2"/><rect x="9" y="42" width="8" height="6" rx="2"/>
            <rect x="55" y="24" width="8" height="6" rx="2"/><rect x="55" y="42" width="8" height="6" rx="2"/>
          </g>
          <rect x="16" y="16" width="40" height="40" rx="10" fill="#1B74E4" stroke="#1A2234" stroke-width="2.6"/>
          <rect x="22" y="22" width="28" height="22" rx="6" fill="#A7F3D0" stroke="#1A2234" stroke-width="2.2"/>
          <circle cx="30" cy="32" r="2.6" fill="#1A2234"/>
          <circle cx="42" cy="32" r="2.6" fill="#1A2234"/>
          <path d="M33 37 Q36 40 39 37" fill="none" stroke="#1A2234" stroke-width="2.2" stroke-linecap="round"/>
          <circle cx="26" cy="49.5" r="2.2" fill="#FDE047"/><circle cx="33" cy="49.5" r="2.2" fill="#FB7185"/>
        </g>
      </svg>`,

    furniture: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="24" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- Plump cozy cartoon armchair & glowing floor lamp -->
        <g class="dom-bounce">
          <line x1="22" y1="50" x2="19" y2="58" stroke="#8D5524" stroke-width="4" stroke-linecap="round"/>
          <line x1="46" y1="50" x2="49" y2="58" stroke="#8D5524" stroke-width="4" stroke-linecap="round"/>
          <rect x="19" y="18" width="30" height="26" rx="9" fill="#F97316" stroke="#1A2234" stroke-width="2.5"/>
          <rect x="13" y="30" width="10" height="19" rx="5" fill="#FB923C" stroke="#1A2234" stroke-width="2.4"/>
          <rect x="45" y="30" width="10" height="19" rx="5" fill="#FB923C" stroke="#1A2234" stroke-width="2.4"/>
          <rect x="20" y="39" width="28" height="11" rx="5" fill="#FDBA74" stroke="#1A2234" stroke-width="2.4"/>
        </g>
        <polygon points="56,12 65,24 49,24" fill="#FDE047" stroke="#1A2234" stroke-width="2.2" stroke-linejoin="round" class="dom-pulse"/>
      </svg>`,

    media_streaming: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="23" ry="4" fill="#1A2234" opacity="0.12"/>
        <g class="dom-bounce">
          <rect x="12" y="18" width="48" height="34" rx="9" fill="#F43F5E" stroke="#1A2234" stroke-width="2.6"/>
          <rect x="17" y="23" width="38" height="24" rx="5" fill="#FFF1F2" stroke="#1A2234" stroke-width="2"/>
          <polygon points="31,28 31,42 44,35" fill="#F43F5E" stroke="#1A2234" stroke-width="2.2" stroke-linejoin="round" class="dom-pulse"/>
          <rect x="26" y="52" width="20" height="5" rx="2.5" fill="#FBBF24" stroke="#1A2234" stroke-width="2.2"/>
        </g>
        <path d="M56 10 L58 14 L62 16 L58 18 L56 22 L54 18 L50 16 L54 14 Z" fill="#FBBF24" stroke="#1A2234" stroke-width="1.6" class="dom-float"/>
      </svg>`,

    accounting_org: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="60" rx="20" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- Tactile chunky 3D cartoon calculator with colorful jelly buttons -->
        <g class="dom-bounce">
          <rect x="17" y="13" width="38" height="46" rx="9" fill="#38BDF8" stroke="#1A2234" stroke-width="2.6"/>
          <rect x="23" y="19" width="26" height="12" rx="4" fill="#DCFCE7" stroke="#1A2234" stroke-width="2.2"/>
          <circle cx="27" cy="39" r="3.6" fill="#FFFFFF" stroke="#1A2234" stroke-width="2"/>
          <circle cx="36" cy="39" r="3.6" fill="#FFFFFF" stroke="#1A2234" stroke-width="2"/>
          <circle cx="45" cy="39" r="3.6" fill="#FBBF24" stroke="#1A2234" stroke-width="2"/>
          <circle cx="27" cy="49" r="3.6" fill="#FFFFFF" stroke="#1A2234" stroke-width="2"/>
          <rect x="33" y="45.5" width="15.5" height="7" rx="3.5" fill="#22C55E" stroke="#1A2234" stroke-width="2"/>
        </g>
      </svg>`,

    pharma_health: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="21" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- Friendly chunky first-aid kit with green cross + floating heart -->
        <g class="dom-bounce">
          <path d="M28 22 V17 A5 5 0 0 1 33 12 H39 A5 5 0 0 1 44 17 V22" fill="none" stroke="#1A2234" stroke-width="3"/>
          <rect x="15" y="21" width="42" height="34" rx="9" fill="#FFFFFF" stroke="#1A2234" stroke-width="2.6"/>
          <path d="M33 29 H39 V35 H45 V41 H39 V47 H33 V41 H27 V35 H33 Z" fill="#22C55E" stroke="#1A2234" stroke-width="2.2" stroke-linejoin="round"/>
        </g>
        <circle cx="55" cy="17" r="4" fill="#FB7185" stroke="#1A2234" stroke-width="1.8" class="dom-float"/>
      </svg>`,

    realestate: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="24" ry="4" fill="#1A2234" opacity="0.12"/>
        <g class="dom-bounce">
          <rect x="44" y="15" width="7" height="14" rx="2" fill="#F97316" stroke="#1A2234" stroke-width="2.2"/>
          <rect x="19" y="30" width="34" height="27" rx="4" fill="#FEF3C7" stroke="#1A2234" stroke-width="2.5"/>
          <polygon points="12,32 36,13 60,32" fill="#EF4444" stroke="#1A2234" stroke-width="2.6" stroke-linejoin="round"/>
          <rect x="32" y="42" width="9" height="15" rx="3" fill="#3B82F6" stroke="#1A2234" stroke-width="2.2"/>
          <rect x="23" y="36" width="6.5" height="6.5" rx="2" fill="#BAE6FD" stroke="#1A2234" stroke-width="2"/>
          <rect x="43.5" y="36" width="6.5" height="6.5" rx="2" fill="#BAE6FD" stroke="#1A2234" stroke-width="2"/>
        </g>
      </svg>`,

    analytics: `
      <svg viewBox="0 0 72 72" class="dom-svg" aria-hidden="true">
        <ellipse cx="36" cy="59" rx="22" ry="4" fill="#1A2234" opacity="0.12"/>
        <!-- Golden Trophy Cup with bouncing sparkles -->
        <g class="dom-bounce">
          <path d="M22 22 H15 A6 6 0 0 0 21 34 H24" fill="none" stroke="#F59E0B" stroke-width="4" stroke-linecap="round"/>
          <path d="M50 22 H57 A6 6 0 0 1 51 34 H48" fill="none" stroke="#F59E0B" stroke-width="4" stroke-linecap="round"/>
          <path d="M22 17 H50 V31 A14 14 0 0 1 22 31 Z" fill="#FBBF24" stroke="#1A2234" stroke-width="2.6" stroke-linejoin="round"/>
          <rect x="33" y="44" width="6" height="8" fill="#F59E0B" stroke="#1A2234" stroke-width="2.2"/>
          <rect x="25" y="51" width="22" height="6" rx="3" fill="#92400E" stroke="#1A2234" stroke-width="2.3"/>
          <path d="M36 22 L38 26 L42 26.5 L39 29.5 L39.8 33.5 L36 31.5 L32.2 33.5 L33 29.5 L30 26.5 L34 26 Z" fill="#FFFBEB"/>
        </g>
      </svg>`,
  };

  function getMiniBadgeHtml(text) {
    const dom = detectDomain(text);
    const svg = SVGS[dom.id] || SVGS.analytics;
    return {
      domain: dom,
      html: `<div class="domain-anim-badge" title="${dom.label}">${svg}</div>`,
    };
  }

  function splitCaseIntoSteps(miniCaseText) {
    const raw = String(miniCaseText || "").trim();
    if (!raw) return [];
    const sentences = raw
      .split(/(?<=[.!?])\s+(?=[A-Z0-9])/)
      .map((s) => s.trim())
      .filter(Boolean);
    return sentences.length ? sentences : [raw];
  }

  return { detectDomain, getMiniBadgeHtml, splitCaseIntoSteps };
})();
