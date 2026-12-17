/**
 * BizMath Mentor — Dynamic Topic Animation Engine
 * Renders refined, real-time 60fps mathematical visualizations tailored to each searched topic.
 */
window.BizMathAnimations = (() => {
  const PALETTE = {
    bg: "#FFFDF9",
    grid: "rgba(22, 43, 73, 0.055)",
    axis: "rgba(20, 25, 35, 0.24)",
    ink: "#141923",
    muted: "#656E80",
    navy: "#162B49",
    navySoft: "rgba(22, 43, 73, 0.14)",
    gold: "#B47B22",
    goldSoft: "rgba(180, 123, 34, 0.18)",
    emerald: "#17724D",
    emeraldSoft: "rgba(23, 114, 77, 0.16)",
    coral: "#B54A24",
    coralSoft: "rgba(181, 74, 36, 0.15)",
  };

  const activeInstances = new Set();

  const META = {
    tangent_marginal: {
      badge: "Live Calculus Motion",
      caption: "Tangent slope glides along the profit curve — peak profit occurs where marginal slope hits zero.",
    },
    optimization_peak: {
      badge: "Live Optimization",
      caption: "Holding cost rises while ordering cost falls — the ball settles at the minimum Total Cost (EOQ).",
    },
    area_integral: {
      badge: "Live Accumulation",
      caption: "Riemann slices sweep across the demand curve, accumulating total value / consumer surplus.",
    },
    compound_growth: {
      badge: "Live Compounding",
      caption: "Exponential compounding accelerates far ahead of linear growth as time unfolds.",
    },
    cashflow_npv: {
      badge: "Live Discounting",
      caption: "Future business cash flows arc back to Today (t = 0) to build Net Present Value.",
    },
    bell_curve: {
      badge: "Live Distribution",
      caption: "Observations fall into a Normal curve while ±1σ (68%) and ±2σ (95%) quality bands sweep across.",
    },
    bayes_update: {
      badge: "Live Belief Update",
      caption: "Incoming evidence continuously updates the Prior probability into the Posterior belief.",
    },
    ab_testing: {
      badge: "Live Hypothesis Test",
      caption: "Control (A) vs. Variant (B) distributions separate as statistical significance emerges.",
    },
    regression_fit: {
      badge: "Live Regression Fit",
      caption: "The trend line converges to minimize vertical prediction errors across business data points.",
    },
    time_series: {
      badge: "Live Forecast Wave",
      caption: "Historical seasonal demand streams forward into an expanding confidence forecast cone.",
    },
    linear_programming: {
      badge: "Live Simplex Sweep",
      caption: "The iso-profit line sweeps the feasible polygon to locate the optimal corner solution.",
    },
    matrix_transform: {
      badge: "Live Linear Transform",
      caption: "Basis vectors morph the coordinate grid in real time to model multi-variable business flows.",
    },
    network_flow: {
      badge: "Live Network Flow",
      caption: "Pulses route across nodes, highlighting the gold Critical Path / state transitions.",
    },
    queue_simulation: {
      badge: "Live Queue Dynamics",
      caption: "Random arrivals enter the waiting line, get processed by servers, and depart smoothly.",
    },
    breakeven_cvp: {
      badge: "Live Break-Even",
      caption: "Revenue overtakes Total Cost at the golden Break-Even intersection, shifting Loss to Profit.",
    },
    decision_tree: {
      badge: "Live Decision Tree",
      caption: "Strategic branches unfold with probabilities to illuminate the highest Expected Value path.",
    },
    game_theory: {
      badge: "Live Strategic Matrix",
      caption: "Competing firms evaluate pricing payoffs and converge onto the stable Nash Equilibrium.",
    },
    harmonic_flow: {
      badge: "Live Math Motion",
      caption: "Dynamic harmonic wave representing mathematical relationships in real-world systems.",
    },
  };

  function resolveAnimationType(topic) {
    if (!topic) return "harmonic_flow";
    if (topic.animation_type && META[topic.animation_type]) {
      return topic.animation_type;
    }
    const text = `${topic.id || ""} ${topic.title || ""} ${topic.category || ""} ${topic.summary || ""}`.toLowerCase();

    if (/break[- ]?even|cvp|cost[- ]volume/.test(text)) return "breakeven_cvp";
    if (/game theory|nash|prisoner|payoff|oligopoly/.test(text)) return "game_theory";
    if (/decision tree|combinator|permut|combinat/.test(text)) return "decision_tree";
    if (/linear program|simplex|feasible|constraint/.test(text)) return "linear_programming";
    if (/matrix|matrices|linear equation|eigen|vector|determinant/.test(text)) return "matrix_transform";
    if (/graph|network|cpm|pert|critical path|markov|transition/.test(text)) return "network_flow";
    if (/queue|queuing|waiting|poisson|arrival/.test(text)) return "queue_simulation";
    if (/bayes|conditional prob|prior|posterior|expected value/.test(text)) return "bayes_update";
    if (/hypothesis|p-value|a\/b test|significance|t-test/.test(text)) return "ab_testing";
    if (/regression|correlat|covarian|scatter|portfolio/.test(text)) return "regression_fit";
    if (/time series|forecast|seasonal|moving average|arima/.test(text)) return "time_series";
    if (/normal|bell|gaussian|z-score|six sigma|standard deviation|variance|mean|median/.test(text)) return "bell_curve";
    if (/npv|irr|present value|cash flow|ratio|percentage/.test(text)) return "cashflow_npv";
    if (/compound|interest|annuit|amortiz|cagr|logarithm|exponential/.test(text)) return "compound_growth";
    if (/integrat|surplus|cumulative|clv|area under/.test(text)) return "area_integral";
    if (/optimi|maxima|minima|eoq|lagrange|partial deriv/.test(text)) return "optimization_peak";
    if (/deriv|marginal|tangent|elastic|slope|rate of change|calculus/.test(text)) return "tangent_marginal";

    return "harmonic_flow";
  }

  function getMeta(type) {
    return META[type] || META.harmonic_flow;
  }

  // Helper drawing utilities
  function drawGrid(ctx, w, h, pad = 34) {
    ctx.save();
    ctx.strokeStyle = PALETTE.grid;
    ctx.lineWidth = 1;
    const cols = 8;
    const rows = 4;
    for (let i = 0; i <= cols; i++) {
      const x = pad + ((w - pad * 2) * i) / cols;
      ctx.beginPath();
      ctx.moveTo(x, pad * 0.6);
      ctx.lineTo(x, h - pad);
      ctx.stroke();
    }
    for (let j = 0; j <= rows; j++) {
      const y = pad * 0.6 + ((h - pad * 1.6) * j) / rows;
      ctx.beginPath();
      ctx.moveTo(pad, y);
      ctx.lineTo(w - pad, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawAxes(ctx, w, h, xLabel, yLabel, pad = 34) {
    ctx.save();
    ctx.strokeStyle = PALETTE.axis;
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.moveTo(pad, pad * 0.55);
    ctx.lineTo(pad, h - pad);
    ctx.lineTo(w - pad * 0.7, h - pad);
    ctx.stroke();

    ctx.fillStyle = PALETTE.muted;
    ctx.font = '500 10.5px "Times New Roman", serif';
    if (xLabel) {
      ctx.textAlign = "right";
      ctx.fillText(xLabel, w - pad * 0.75, h - pad + 18);
    }
    if (yLabel) {
      ctx.textAlign = "left";
      ctx.fillText(yLabel, pad + 8, pad * 0.55 + 10);
    }
    ctx.restore();
  }

  function drawPillTag(ctx, x, y, text, bg, fg) {
    ctx.save();
    ctx.font = '600 10.5px "Times New Roman", serif';
    const metrics = ctx.measureText(text);
    const pw = metrics.width + 16;
    const ph = 22;
    const rx = x - pw / 2;
    const ry = y - ph / 2;

    ctx.fillStyle = bg;
    ctx.beginPath();
    ctx.roundRect(rx, ry, pw, ph, 11);
    ctx.fill();

    ctx.fillStyle = fg;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, x, y + 0.5);
    ctx.restore();
  }

  // ==================== 18 DYNAMIC SCENE RENDERERS ====================

  const SCENES = {
    // 1. Derivatives & Marginal Analysis / Elasticity
    tangent_marginal(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Units Sold (q)", "Profit ($)", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      // Smooth concave profit curve y = 4 * u * (1 - u)
      const fn = (u) => Math.sin(u * Math.PI) * 0.82 + 0.08;
      const dfn = (u) => Math.cos(u * Math.PI) * Math.PI * 0.82;

      // Subtle shaded area
      const grad = ctx.createLinearGradient(0, pad, 0, oy);
      grad.addColorStop(0, "rgba(30, 58, 95, 0.14)");
      grad.addColorStop(1, "rgba(30, 58, 95, 0.0)");
      ctx.beginPath();
      ctx.moveTo(ox, oy);
      for (let i = 0; i <= 80; i++) {
        const u = i / 80;
        ctx.lineTo(ox + u * gw, oy - fn(u) * gh);
      }
      ctx.lineTo(ox + gw, oy);
      ctx.closePath();
      ctx.fillStyle = grad;
      ctx.fill();

      // Curve stroke
      ctx.beginPath();
      for (let i = 0; i <= 80; i++) {
        const u = i / 80;
        const x = ox + u * gw;
        const y = oy - fn(u) * gh;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      // Gliding point
      const u = 0.5 + 0.36 * Math.sin(t * 0.75);
      const px = ox + u * gw;
      const py = oy - fn(u) * gh;
      const slope = dfn(u); // in normalized coords
      const pixelSlope = (-slope * gh) / gw;

      const isPeak = Math.abs(u - 0.5) < 0.06;
      const lineColor = isPeak ? PALETTE.gold : slope > 0 ? PALETTE.emerald : PALETTE.coral;

      // Tangent line
      const halfLen = 58;
      const angle = Math.atan(pixelSlope);
      const dx = Math.cos(angle) * halfLen;
      const dy = Math.sin(angle) * halfLen;

      ctx.save();
      ctx.strokeStyle = lineColor;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(px - dx, py - dy);
      ctx.lineTo(px + dx, py + dy);
      ctx.stroke();

      // Glow & Dot
      ctx.beginPath();
      ctx.arc(px, py, isPeak ? 10 : 7, 0, Math.PI * 2);
      ctx.fillStyle = isPeak ? PALETTE.goldSoft : PALETTE.navySoft;
      ctx.fill();

      ctx.beginPath();
      ctx.arc(px, py, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = lineColor;
      ctx.fill();
      ctx.restore();

      const label = isPeak
        ? "Peak Profit · MR = MC (Slope = 0)"
        : slope > 0
        ? `Growing · Slope +${(slope * 12).toFixed(1)}`
        : `Declining · Slope ${(slope * 12).toFixed(1)}`;
      drawPillTag(ctx, Math.min(Math.max(px, 110), w - 110), Math.max(py - 24, 24), label, "#FFFFFF", lineColor);
    },

    // 2. Optimization / EOQ / Maxima-Minima
    optimization_peak(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Order Quantity (Q)", "Annual Cost ($)", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const hold = (u) => 0.52 * u;
      const order = (u) => 0.11 / (u + 0.14);
      const total = (u) => Math.min(0.95, hold(u) + order(u));

      // Holding cost (dashed)
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "rgba(30, 58, 95, 0.38)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      for (let i = 0; i <= 60; i++) {
        const u = 0.04 + (i / 60) * 0.92;
        const x = ox + u * gw;
        const y = oy - hold(u) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();

      // Ordering cost (dashed)
      ctx.strokeStyle = "rgba(184, 137, 51, 0.55)";
      ctx.beginPath();
      for (let i = 0; i <= 60; i++) {
        const u = 0.04 + (i / 60) * 0.92;
        const x = ox + u * gw;
        const y = oy - order(u) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();

      // Total Cost U-curve
      ctx.beginPath();
      for (let i = 0; i <= 80; i++) {
        const u = 0.04 + (i / 80) * 0.92;
        const x = ox + u * gw;
        const y = oy - total(u) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 2.5;
      ctx.stroke();

      // Optimal EOQ point u* ≈ 0.32
      const uOpt = 0.32;
      const cycle = (t * 0.45) % 1;
      // Ball oscillates with damping into optimal minimum
      const damp = Math.exp(-cycle * 3.8);
      const uBall = uOpt + 0.42 * damp * Math.cos(cycle * Math.PI * 5.2);
      const bx = ox + uBall * gw;
      const by = oy - total(uBall) * gh;

      // Vertical marker at optimum
      const optX = ox + uOpt * gw;
      const optY = oy - total(uOpt) * gh;
      ctx.save();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = PALETTE.gold;
      ctx.beginPath();
      ctx.moveTo(optX, optY);
      ctx.lineTo(optX, oy);
      ctx.stroke();
      ctx.restore();

      // Ball
      ctx.beginPath();
      ctx.arc(bx, by, 10, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.goldSoft;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(bx, by, 5, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.gold;
      ctx.fill();

      drawPillTag(ctx, optX + 18, optY - 26, "Optimal Minimum (EOQ*)", "#FFFFFF", PALETTE.gold);
    },

    // 3. Integration / Surplus / CLV
    area_integral(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Quantity / Time", "Value ($)", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const demand = (u) => 0.85 * Math.exp(-1.25 * u) + 0.08;
      const sweep = (Math.sin(t * 0.7 - Math.PI / 2) + 1) / 2; // 0..1
      const numBars = 22;
      const activeBars = Math.floor(sweep * numBars);

      let sum = 0;
      const bw = gw / numBars;
      for (let i = 0; i < activeBars; i++) {
        const u = (i + 0.5) / numBars;
        const val = demand(u);
        sum += val;
        const bx = ox + i * bw + 1.5;
        const bh = val * gh;
        ctx.fillStyle = i === activeBars - 1 ? PALETTE.goldSoft : PALETTE.emeraldSoft;
        ctx.strokeStyle = i === activeBars - 1 ? PALETTE.gold : "rgba(42, 123, 95, 0.38)";
        ctx.lineWidth = 1;
        ctx.fillRect(bx, oy - bh, bw - 3, bh);
        ctx.strokeRect(bx, oy - bh, bw - 3, bh);
      }

      // Smooth curve on top
      ctx.beginPath();
      for (let i = 0; i <= 70; i++) {
        const u = i / 70;
        const x = ox + u * gw;
        const y = oy - demand(u) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      drawPillTag(ctx, w - 118, 30, `Accumulated ∫ = $${(sum * 140).toFixed(0)}`, "#FFFFFF", PALETTE.emerald);
    },

    // 4. Compound Interest / TVM / Logarithms / CAGR
    compound_growth(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Years (t)", "Portfolio Value", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const prog = 0.18 + 0.82 * ((Math.sin(t * 0.65 - Math.PI / 2) + 1) / 2);

      // Simple growth line
      ctx.beginPath();
      for (let i = 0; i <= 60; i++) {
        const u = (i / 60) * prog;
        const x = ox + u * gw;
        const y = oy - (0.12 + 0.28 * u) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = "rgba(113, 113, 122, 0.5)";
      ctx.setLineDash([4, 4]);
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.setLineDash([]);

      // Compound exponential curve
      ctx.beginPath();
      for (let i = 0; i <= 60; i++) {
        const u = (i / 60) * prog;
        const x = ox + u * gw;
        const y = oy - (0.12 * Math.pow(7.2, u)) * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.gold;
      ctx.lineWidth = 2.6;
      ctx.stroke();

      const endX = ox + prog * gw;
      const endY = oy - (0.12 * Math.pow(7.2, prog)) * gh;
      ctx.beginPath();
      ctx.arc(endX, endY, 5, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.gold;
      ctx.fill();

      const mult = Math.pow(1.12, prog * 18).toFixed(2);
      drawPillTag(ctx, Math.min(endX, w - 95), Math.max(endY - 22, 24), `Compound ${mult}×`, "#FFFFFF", PALETTE.gold);

      ctx.fillStyle = PALETTE.muted;
      ctx.font = '500 10.5px "Times New Roman", serif';
      ctx.fillText("Linear (Simple)", ox + gw * 0.62, oy - gh * 0.24);
    },

    // 5. NPV & IRR Cash Flow Discounting
    cashflow_npv(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      const midY = h * 0.62;

      // Timeline axis
      ctx.strokeStyle = PALETTE.axis;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(pad, midY);
      ctx.lineTo(w - pad, midY);
      ctx.stroke();

      const periods = 5;
      const span = (w - pad * 2) / periods;
      const cashflows = [-65, 32, 42, 48, 56];

      // Draw bars
      cashflows.forEach((cf, idx) => {
        const cx = pad + idx * span + 18;
        const bh = Math.abs(cf) * 1.15;
        const isNeg = cf < 0;
        ctx.fillStyle = isNeg ? PALETTE.coralSoft : PALETTE.emeraldSoft;
        ctx.strokeStyle = isNeg ? PALETTE.coral : PALETTE.emerald;
        ctx.lineWidth = 1.4;
        if (isNeg) {
          ctx.fillRect(cx - 12, midY, 24, bh * 0.62);
          ctx.strokeRect(cx - 12, midY, 24, bh * 0.62);
        } else {
          ctx.fillRect(cx - 12, midY - bh, 24, bh);
          ctx.strokeRect(cx - 12, midY - bh, 24, bh);
        }
        ctx.fillStyle = PALETTE.muted;
        ctx.font = '500 10.5px "Times New Roman", serif';
        ctx.textAlign = "center";
        ctx.fillText(`t=${idx}`, cx, midY + (isNeg ? bh * 0.62 + 14 : 15));
      });

      // Discounting arcs pulling future value back to t=0
      const t0x = pad + 18;
      for (let idx = 1; idx < periods; idx++) {
        const sx = pad + idx * span + 18;
        const sy = midY - cashflows[idx] * 1.15;
        const cpX = (sx + t0x) / 2;
        const cpY = Math.min(sy, midY - 60) - 22 - idx * 6;

        ctx.strokeStyle = "rgba(184, 137, 51, 0.25)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.quadraticCurveTo(cpX, cpY, t0x, midY - 6);
        ctx.stroke();

        // Moving golden pulse back to t=0
        const u = (t * 0.45 + idx * 0.22) % 1;
        const px = (1 - u) * (1 - u) * sx + 2 * (1 - u) * u * cpX + u * u * t0x;
        const py = (1 - u) * (1 - u) * sy + 2 * (1 - u) * u * cpY + u * u * (midY - 6);
        ctx.beginPath();
        ctx.arc(px, py, 3.8, 0, Math.PI * 2);
        ctx.fillStyle = PALETTE.gold;
        ctx.fill();
      }

      drawPillTag(ctx, t0x + 56, 26, "Discounted to Present (NPV > 0)", "#FFFFFF", PALETTE.navy);
    },

    // 6. Normal Distribution / Bell Curve / Six Sigma
    bell_curve(ctx, w, h, t) {
      const pad = 36;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Standard Deviations (σ)", "", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.85;
      const ox = pad;
      const oy = h - pad;
      const gauss = (z) => Math.exp(-0.5 * z * z);

      // Sweeping sigma band
      const bandStage = Math.floor((t * 0.45) % 3) + 1; // 1σ, 2σ, 3σ
      const zMin = -bandStage;
      const zMax = bandStage;

      ctx.beginPath();
      let started = false;
      for (let i = 0; i <= 100; i++) {
        const z = -3.4 + (i / 100) * 6.8;
        if (z >= zMin && z <= zMax) {
          const x = ox + ((z + 3.4) / 6.8) * gw;
          const y = oy - gauss(z) * gh * 0.92;
          if (!started) {
            ctx.moveTo(x, oy);
            ctx.lineTo(x, y);
            started = true;
          } else {
            ctx.lineTo(x, y);
          }
        }
      }
      ctx.lineTo(ox + ((zMax + 3.4) / 6.8) * gw, oy);
      ctx.closePath();
      ctx.fillStyle = bandStage === 1 ? PALETTE.emeraldSoft : bandStage === 2 ? PALETTE.navySoft : PALETTE.goldSoft;
      ctx.fill();

      // Bell curve stroke
      ctx.beginPath();
      for (let i = 0; i <= 100; i++) {
        const z = -3.4 + (i / 100) * 6.8;
        const x = ox + ((z + 3.4) / 6.8) * gw;
        const y = oy - gauss(z) * gh * 0.92;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      // Animated falling sample dots
      for (let k = 0; k < 10; k++) {
        const phase = (t * 0.6 + k * 0.17) % 1;
        const z = Math.sin(k * 7.3) * 1.9;
        const dx = ox + ((z + 3.4) / 6.8) * gw;
        const targetY = oy - gauss(z) * gh * 0.92;
        const dy = pad * 0.4 + phase * (targetY - pad * 0.4);
        ctx.beginPath();
        ctx.arc(dx, dy, 2.5, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(184, 137, 51, ${1 - phase * 0.6})`;
        ctx.fill();
      }

      const pcts = { 1: "±1σ · 68.2% Coverage", 2: "±2σ · 95.4% Coverage", 3: "±3σ · 99.7% Six Sigma" };
      drawPillTag(ctx, w / 2, 26, pcts[bandStage], "#FFFFFF", PALETTE.navy);
    },

    // 7. Bayes' Theorem / Belief Updating
    bayes_update(ctx, w, h, t) {
      drawGrid(ctx, w, h, 28);
      const pulse = (Math.sin(t * 1.1) + 1) / 2;
      const prior = 0.24;
      const posterior = 0.24 + pulse * 0.62;

      const barW = Math.min(260, w * 0.54);
      const startX = (w - barW) / 2;

      const rows = [
        { label: "Prior Belief P(A)", val: prior, color: PALETTE.navy, y: h * 0.3 },
        { label: "New Evidence Signal P(B|A)", val: 0.35 + pulse * 0.55, color: PALETTE.gold, y: h * 0.53 },
        { label: "Updated Posterior P(A|B)", val: posterior, color: PALETTE.emerald, y: h * 0.76 },
      ];

      rows.forEach((r) => {
        ctx.fillStyle = PALETTE.muted;
        ctx.font = '600 11px "Times New Roman", serif';
        ctx.textAlign = "left";
        ctx.fillText(r.label, startX, r.y - 8);

        ctx.textAlign = "right";
        ctx.fillStyle = r.color;
        ctx.fillText(`${Math.round(r.val * 100)}%`, startX + barW, r.y - 8);

        // Track
        ctx.fillStyle = "rgba(24, 24, 27, 0.06)";
        ctx.beginPath();
        ctx.roundRect(startX, r.y, barW, 12, 6);
        ctx.fill();

        // Fill
        ctx.fillStyle = r.color;
        ctx.beginPath();
        ctx.roundRect(startX, r.y, barW * r.val, 12, 6);
        ctx.fill();
      });
    },

    // 8. Hypothesis Testing / A/B Testing
    ab_testing(ctx, w, h, t) {
      const pad = 36;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Conversion Rate", "", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const shift = 0.4 + 1.35 * ((Math.sin(t * 0.8) + 1) / 2);
      const drawCurve = (mean, stroke, fill) => {
        ctx.beginPath();
        ctx.moveTo(ox, oy);
        for (let i = 0; i <= 80; i++) {
          const xNorm = -3 + (i / 80) * 7.5;
          const yVal = Math.exp(-0.5 * Math.pow((xNorm - mean) / 0.85, 2));
          ctx.lineTo(ox + (i / 80) * gw, oy - yVal * gh * 0.88);
        }
        ctx.lineTo(ox + gw, oy);
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.strokeStyle = stroke;
        ctx.lineWidth = 2;
        ctx.stroke();
      };

      drawCurve(0, PALETTE.navy, PALETTE.navySoft);
      drawCurve(shift, PALETTE.emerald, PALETTE.emeraldSoft);

      const pVal = Math.max(0.008, 0.28 * Math.exp(-shift * 1.7));
      const sig = pVal < 0.05;
      drawPillTag(
        ctx,
        w / 2,
        26,
        `p = ${pVal.toFixed(3)} · ${sig ? "Statistically Significant" : "Gathering Data..."}`,
        "#FFFFFF",
        sig ? PALETTE.emerald : PALETTE.muted
      );
    },

    // 9. Linear Regression & Correlation
    regression_fit(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Marketing Spend", "Revenue", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const pts = [
        [0.1, 0.22], [0.18, 0.29], [0.26, 0.27], [0.34, 0.45],
        [0.44, 0.51], [0.52, 0.48], [0.61, 0.65], [0.7, 0.72],
        [0.78, 0.69], [0.88, 0.84],
      ];

      // Line oscillates gently toward true best fit
      const err = 0.16 * Math.sin(t * 0.9) * Math.exp(-((t * 0.35) % 1) * 1.4);
      const lineY = (u) => 0.14 + (0.76 + err) * u - err * 0.4;

      // Residual vertical lines
      ctx.strokeStyle = "rgba(194, 84, 71, 0.45)";
      ctx.lineWidth = 1.2;
      pts.forEach(([u, v]) => {
        const px = ox + u * gw;
        const py = oy - v * gh;
        const ly = oy - lineY(u) * gh;
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px, ly);
        ctx.stroke();
      });

      // Regression line
      ctx.beginPath();
      ctx.moveTo(ox + 0.04 * gw, oy - lineY(0.04) * gh);
      ctx.lineTo(ox + 0.94 * gw, oy - lineY(0.94) * gh);
      ctx.strokeStyle = PALETTE.gold;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      // Points
      pts.forEach(([u, v]) => {
        ctx.beginPath();
        ctx.arc(ox + u * gw, oy - v * gh, 4, 0, Math.PI * 2);
        ctx.fillStyle = PALETTE.navy;
        ctx.fill();
      });

      const r2 = (0.94 - Math.abs(err) * 0.7).toFixed(2);
      drawPillTag(ctx, w - 102, 26, `Best Fit · R² = ${r2}`, "#FFFFFF", PALETTE.navy);
    },

    // 10. Time Series & Demand Forecasting
    time_series(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Quarters", "Demand", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;
      const splitX = ox + gw * 0.66;

      // Forecast confidence cone
      ctx.beginPath();
      ctx.moveTo(splitX, oy - 0.56 * gh);
      ctx.lineTo(ox + gw, oy - 0.88 * gh);
      ctx.lineTo(ox + gw, oy - 0.44 * gh);
      ctx.closePath();
      ctx.fillStyle = PALETTE.goldSoft;
      ctx.fill();

      // Historical wave
      ctx.beginPath();
      for (let i = 0; i <= 66; i++) {
        const u = i / 100;
        const yVal = 0.25 + 0.48 * u + 0.1 * Math.sin(u * 22 - t * 2.2);
        const x = ox + u * gw;
        const y = oy - yVal * gh;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 2.2;
      ctx.stroke();

      // Forecast wave (dashed gold)
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      for (let i = 66; i <= 100; i++) {
        const u = i / 100;
        const yVal = 0.25 + 0.48 * u + 0.08 * Math.sin(u * 22 - t * 2.2);
        const x = ox + u * gw;
        const y = oy - yVal * gh;
        i === 66 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.strokeStyle = PALETTE.gold;
      ctx.lineWidth = 2.2;
      ctx.stroke();
      ctx.restore();

      // Vertical Now divider
      ctx.strokeStyle = "rgba(24,24,27,0.22)";
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(splitX, pad * 0.6);
      ctx.lineTo(splitX, oy);
      ctx.stroke();
      ctx.setLineDash([]);

      drawPillTag(ctx, splitX + 52, 26, "Forecast Horizon", "#FFFFFF", PALETTE.gold);
    },

    // 11. Linear Programming & Simplex
    linear_programming(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Product A", "Product B", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const poly = [
        [0, 0],
        [0, 0.72],
        [0.44, 0.68],
        [0.68, 0.34],
        [0.68, 0],
      ];

      // Feasible region
      ctx.beginPath();
      poly.forEach(([u, v], idx) => {
        const x = ox + u * gw;
        const y = oy - v * gh;
        idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      });
      ctx.closePath();
      ctx.fillStyle = PALETTE.navySoft;
      ctx.fill();
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 1.8;
      ctx.stroke();

      // Sweeping iso-profit line
      const sweep = (Math.sin(t * 0.85 - Math.PI / 2) + 1) / 2; // 0..1
      const c = 0.25 + sweep * 0.87; // optimal hits corner (0.44, 0.68) where u + v = 1.12
      ctx.strokeStyle = PALETTE.gold;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(ox + Math.max(0, c - 0.95) * gw, oy - Math.min(0.95, c) * gh);
      ctx.lineTo(ox + Math.min(0.95, c) * gw, oy - Math.max(0, c - 0.95) * gh);
      ctx.stroke();

      // Optimal vertex glow
      const optX = ox + 0.44 * gw;
      const optY = oy - 0.68 * gh;
      const atOpt = sweep > 0.88;
      ctx.beginPath();
      ctx.arc(optX, optY, atOpt ? 11 : 6, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.goldSoft;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(optX, optY, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.gold;
      ctx.fill();

      drawPillTag(ctx, optX + 58, optY - 14, atOpt ? "Max Profit Corner!" : "Sweeping Iso-Profit", "#FFFFFF", PALETTE.gold);
    },

    // 12. Matrices & Linear Transformations
    matrix_transform(ctx, w, h, t) {
      const cx = w / 2;
      const cy = h / 2;
      const s = Math.sin(t * 0.85) * 0.35;
      const a = 1 + 0.18 * Math.cos(t * 0.85);
      const b = s;
      const c = -s * 0.6;
      const d = 1 - 0.12 * Math.cos(t * 0.85);
      const unit = 32;

      const tx = (x, y) => cx + (a * x + b * y) * unit;
      const ty = (x, y) => cy - (c * x + d * y) * unit;

      // Transformed grid
      ctx.strokeStyle = "rgba(30, 58, 95, 0.14)";
      ctx.lineWidth = 1;
      for (let i = -4; i <= 4; i++) {
        ctx.beginPath();
        ctx.moveTo(tx(i, -2.4), ty(i, -2.4));
        ctx.lineTo(tx(i, 2.4), ty(i, 2.4));
        ctx.stroke();

        ctx.beginPath();
        ctx.moveTo(tx(-4, i * 0.6), ty(-4, i * 0.6));
        ctx.lineTo(tx(4, i * 0.6), ty(4, i * 0.6));
        ctx.stroke();
      }

      // Basis vectors i & j
      const drawVec = (x, y, color, label) => {
        const ex = tx(x, y);
        const ey = ty(x, y);
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.6;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(ex, ey);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(ex, ey, 4, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
        ctx.fillStyle = color;
        ctx.font = '600 11px "Times New Roman", serif';
        ctx.fillText(label, ex + 8, ey - 4);
      };

      drawVec(1.6, 0, PALETTE.emerald, "î");
      drawVec(0, 1.5, PALETTE.gold, "ĵ");

      drawPillTag(ctx, w - 98, 26, `det(A) = ${(a * d - b * c).toFixed(2)}`, "#FFFFFF", PALETTE.navy);
    },

    // 13. Graph Theory / CPM / Markov Chains
    network_flow(ctx, w, h, t) {
      drawGrid(ctx, w, h, 28);
      const nodes = [
        { x: w * 0.14, y: h * 0.52, label: "Start" },
        { x: w * 0.38, y: h * 0.26, label: "Design" },
        { x: w * 0.42, y: h * 0.76, label: "Source" },
        { x: w * 0.66, y: h * 0.32, label: "Build" },
        { x: w * 0.64, y: h * 0.72, label: "Audit" },
        { x: w * 0.87, y: h * 0.52, label: "Launch" },
      ];
      const edges = [
        [0, 1, true], [0, 2, false], [1, 3, true],
        [2, 4, false], [2, 3, false], [3, 5, true], [4, 5, false],
      ];

      edges.forEach(([i, j, critical], idx) => {
        const n1 = nodes[i];
        const n2 = nodes[j];
        ctx.strokeStyle = critical ? PALETTE.gold : "rgba(30, 58, 95, 0.22)";
        ctx.lineWidth = critical ? 2.4 : 1.5;
        ctx.beginPath();
        ctx.moveTo(n1.x, n1.y);
        ctx.lineTo(n2.x, n2.y);
        ctx.stroke();

        // Moving pulse along edge
        const u = (t * (critical ? 0.55 : 0.35) + idx * 0.21) % 1;
        const px = n1.x + (n2.x - n1.x) * u;
        const py = n1.y + (n2.y - n1.y) * u;
        ctx.beginPath();
        ctx.arc(px, py, critical ? 4 : 2.8, 0, Math.PI * 2);
        ctx.fillStyle = critical ? PALETTE.gold : PALETTE.navy;
        ctx.fill();
      });

      nodes.forEach((n) => {
        ctx.beginPath();
        ctx.arc(n.x, n.y, 16, 0, Math.PI * 2);
        ctx.fillStyle = "#FFFFFF";
        ctx.fill();
        ctx.strokeStyle = PALETTE.navy;
        ctx.lineWidth = 1.8;
        ctx.stroke();

        ctx.fillStyle = PALETTE.ink;
        ctx.font = '600 9.5px "Times New Roman", serif';
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(n.label, n.x, n.y);
      });

      drawPillTag(ctx, w / 2, 22, "Gold = Critical Path Flow", "#FFFFFF", PALETTE.gold);
    },

    // 14. Queuing Theory & Poisson Arrivals
    queue_simulation(ctx, w, h, t) {
      drawGrid(ctx, w, h, 28);
      const midY = h * 0.55;
      const serverX = w * 0.68;

      // Queue lane
      ctx.strokeStyle = "rgba(30, 58, 95, 0.16)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(w * 0.1, midY - 18, w * 0.5, 36, 18);
      ctx.stroke();

      // Server box
      ctx.fillStyle = PALETTE.navySoft;
      ctx.strokeStyle = PALETTE.navy;
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.roundRect(serverX - 28, midY - 24, 56, 48, 12);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = PALETTE.navy;
      ctx.font = '600 10px "Times New Roman", serif';
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Server", serverX, midY);

      // Animated customers flowing through queue
      for (let i = 0; i < 7; i++) {
        const u = (t * 0.28 + i / 7) % 1;
        const x = w * 0.08 + u * (w * 0.84);
        const served = x > serverX + 26;
        const inServer = Math.abs(x - serverX) <= 26;

        ctx.beginPath();
        ctx.arc(x, midY, inServer ? 7.5 : 6, 0, Math.PI * 2);
        ctx.fillStyle = served ? PALETTE.emerald : inServer ? PALETTE.gold : PALETTE.navy;
        ctx.fill();
      }

      drawPillTag(ctx, w * 0.35, 28, "λ Arrival Rate → Service Rate μ", "#FFFFFF", PALETTE.navy);
    },

    // 15. Break-Even Analysis (CVP)
    breakeven_cvp(ctx, w, h, t) {
      const pad = 38;
      drawGrid(ctx, w, h, pad);
      drawAxes(ctx, w, h, "Units Sold", "Dollars ($)", pad);

      const gw = w - pad * 2;
      const gh = h - pad * 1.8;
      const ox = pad;
      const oy = h - pad;

      const prog = 0.25 + 0.75 * ((Math.sin(t * 0.65 - Math.PI / 2) + 1) / 2);
      const cost = (u) => 0.26 + 0.42 * u;
      const rev = (u) => 0.94 * u;
      // Intersection: 0.26 + 0.42u = 0.94u => u = 0.5
      const uBE = 0.5;

      // Profit zone fill when past break-even
      if (prog > uBE) {
        ctx.beginPath();
        ctx.moveTo(ox + uBE * gw, oy - rev(uBE) * gh);
        ctx.lineTo(ox + prog * gw, oy - rev(prog) * gh);
        ctx.lineTo(ox + prog * gw, oy - cost(prog) * gh);
        ctx.closePath();
        ctx.fillStyle = PALETTE.emeraldSoft;
        ctx.fill();
      }

      // Cost line
      ctx.beginPath();
      ctx.moveTo(ox, oy - cost(0) * gh);
      ctx.lineTo(ox + prog * gw, oy - cost(prog) * gh);
      ctx.strokeStyle = PALETTE.coral;
      ctx.lineWidth = 2.2;
      ctx.stroke();

      // Revenue line
      ctx.beginPath();
      ctx.moveTo(ox, oy - rev(0) * gh);
      ctx.lineTo(ox + prog * gw, oy - rev(prog) * gh);
      ctx.strokeStyle = PALETTE.emerald;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      // Break-even intersection dot
      const bx = ox + uBE * gw;
      const by = oy - rev(uBE) * gh;
      if (prog >= uBE) {
        ctx.beginPath();
        ctx.arc(bx, by, 10, 0, Math.PI * 2);
        ctx.fillStyle = PALETTE.goldSoft;
        ctx.fill();
        ctx.beginPath();
        ctx.arc(bx, by, 4.5, 0, Math.PI * 2);
        ctx.fillStyle = PALETTE.gold;
        ctx.fill();
        drawPillTag(ctx, bx, by - 24, "Break-Even Point", "#FFFFFF", PALETTE.gold);
      }
    },

    // 16. Decision Trees & Combinatorics
    decision_tree(ctx, w, h, t) {
      drawGrid(ctx, w, h, 28);
      const root = { x: w * 0.15, y: h * 0.52 };
      const mid = [
        { x: w * 0.46, y: h * 0.28, label: "Expand", best: true },
        { x: w * 0.46, y: h * 0.76, label: "Hold", best: false },
      ];
      const leaves = [
        { p: 0, x: w * 0.8, y: h * 0.18, label: "0.7 · $4M", best: true },
        { p: 0, x: w * 0.8, y: h * 0.4, label: "0.3 · $1M", best: false },
        { p: 1, x: w * 0.8, y: h * 0.66, label: "0.6 · $2M", best: false },
        { p: 1, x: w * 0.8, y: h * 0.86, label: "0.4 · $1M", best: false },
      ];

      const pulse = (Math.sin(t * 1.4) + 1) / 2;

      mid.forEach((m) => {
        ctx.strokeStyle = m.best ? PALETTE.gold : "rgba(30, 58, 95, 0.25)";
        ctx.lineWidth = m.best ? 2.4 : 1.5;
        ctx.beginPath();
        ctx.moveTo(root.x, root.y);
        ctx.lineTo(m.x, m.y);
        ctx.stroke();
      });

      leaves.forEach((l) => {
        const parent = mid[l.p];
        ctx.strokeStyle = l.best ? PALETTE.gold : "rgba(30, 58, 95, 0.22)";
        ctx.lineWidth = l.best ? 2.2 : 1.4;
        ctx.beginPath();
        ctx.moveTo(parent.x, parent.y);
        ctx.lineTo(l.x, l.y);
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(l.x, l.y, 4.5, 0, Math.PI * 2);
        ctx.fillStyle = l.best ? PALETTE.gold : PALETTE.navy;
        ctx.fill();

        ctx.fillStyle = l.best ? PALETTE.gold : PALETTE.muted;
        ctx.font = '600 10.5px "Times New Roman", serif';
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(l.label, l.x + 10, l.y);
      });

      // Moving dot along best path
      const u = (t * 0.5) % 1;
      const seg = u < 0.5 ? u * 2 : (u - 0.5) * 2;
      const sx = u < 0.5 ? root.x : mid[0].x;
      const sy = u < 0.5 ? root.y : mid[0].y;
      const ex = u < 0.5 ? mid[0].x : leaves[0].x;
      const ey = u < 0.5 ? mid[0].y : leaves[0].y;
      ctx.beginPath();
      ctx.arc(sx + (ex - sx) * seg, sy + (ey - sy) * seg, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.gold;
      ctx.fill();

      // Root square
      ctx.fillStyle = PALETTE.navy;
      ctx.fillRect(root.x - 7, root.y - 7, 14, 14);
      mid.forEach((m) => {
        ctx.beginPath();
        ctx.arc(m.x, m.y, 7 + (m.best ? pulse * 2 : 0), 0, Math.PI * 2);
        ctx.fillStyle = m.best ? PALETTE.gold : "#FFFFFF";
        ctx.fill();
        ctx.strokeStyle = PALETTE.navy;
        ctx.lineWidth = 1.5;
        ctx.stroke();
      });
    },

    // 17. Game Theory & Nash Equilibrium
    game_theory(ctx, w, h, t) {
      drawGrid(ctx, w, h, 28);
      const cellW = Math.min(118, w * 0.28);
      const cellH = 54;
      const sx = w / 2 - cellW;
      const sy = h / 2 - cellH + 8;

      const cells = [
        { r: 0, c: 0, text: "($8M, $8M)", nash: false },
        { r: 0, c: 1, text: "($2M, $10M)", nash: false },
        { r: 1, c: 0, text: "($10M, $2M)", nash: false },
        { r: 1, c: 1, text: "($5M, $5M)", nash: true },
      ];

      const activeIdx = Math.floor(t * 0.9) % 5; // pauses on index 3 & 4 (Nash)
      const focusIdx = activeIdx >= 3 ? 3 : activeIdx;

      cells.forEach((cell, idx) => {
        const x = sx + cell.c * cellW;
        const y = sy + cell.r * cellH;
        const isFocus = idx === focusIdx;

        ctx.fillStyle = isFocus
          ? cell.nash
            ? PALETTE.goldSoft
            : PALETTE.navySoft
          : "#FFFFFF";
        ctx.strokeStyle = isFocus
          ? cell.nash
            ? PALETTE.gold
            : PALETTE.navy
          : "rgba(24, 24, 27, 0.14)";
        ctx.lineWidth = isFocus ? 2 : 1;

        ctx.beginPath();
        ctx.roundRect(x + 4, y + 4, cellW - 8, cellH - 8, 10);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = isFocus && cell.nash ? PALETTE.gold : PALETTE.ink;
        ctx.font = '600 12px "Times New Roman", serif';
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(cell.text, x + cellW / 2, y + cellH / 2);
      });

      ctx.fillStyle = PALETTE.muted;
      ctx.font = '600 10px "Times New Roman", serif';
      ctx.textAlign = "center";
      ctx.fillText("High Price", sx + cellW * 0.5, sy - 8);
      ctx.fillText("Low Price", sx + cellW * 1.5, sy - 8);

      drawPillTag(ctx, w / 2, 22, focusIdx === 3 ? "Converged: Nash Equilibrium" : "Evaluating Rival Payoffs...", "#FFFFFF", focusIdx === 3 ? PALETTE.gold : PALETTE.navy);
    },

    // 18. Elegant Universal Harmonic Wave (fallback for any custom math topic)
    harmonic_flow(ctx, w, h, t) {
      drawGrid(ctx, w, h, 32);
      const midY = h / 2;
      const waves = [
        { amp: 30, freq: 0.018, speed: 1.4, color: PALETTE.navy, width: 2.2 },
        { amp: 20, freq: 0.028, speed: -1.1, color: PALETTE.gold, width: 1.8 },
        { amp: 14, freq: 0.042, speed: 1.9, color: "rgba(42, 123, 95, 0.5)", width: 1.3 },
      ];
      waves.forEach((wv) => {
        ctx.beginPath();
        for (let x = 28; x <= w - 28; x += 3) {
          const y = midY + Math.sin(x * wv.freq + t * wv.speed) * wv.amp * Math.sin(((x - 28) / (w - 56)) * Math.PI);
          x === 28 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.strokeStyle = wv.color;
        ctx.lineWidth = wv.width;
        ctx.stroke();
      });
    },
  };

  function mount(canvas, topic) {
    const type = resolveAnimationType(topic);
    const renderer = SCENES[type] || SCENES.harmonic_flow;
    const ctx = canvas.getContext("2d");

    let rafId = null;
    let paused = false;
    let visible = true;
    let startTime = performance.now();
    let elapsedOffset = 0;
    let lastNow = startTime;

    function resize() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const io = new IntersectionObserver(
      (entries) => {
        visible = entries[0]?.isIntersecting ?? true;
      },
      { threshold: 0.05 }
    );
    io.observe(canvas);

    function frame(now) {
      rafId = requestAnimationFrame(frame);
      if (paused || !visible) {
        lastNow = now;
        return;
      }
      elapsedOffset += (now - lastNow) / 1000;
      lastNow = now;

      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (!w || !h) return;

      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = PALETTE.bg;
      ctx.fillRect(0, 0, w, h);
      renderer(ctx, w, h, elapsedOffset);
    }

    rafId = requestAnimationFrame(frame);

    const instance = {
      type,
      togglePause() {
        paused = !paused;
        lastNow = performance.now();
        return paused;
      },
      replay() {
        elapsedOffset = 0;
        paused = false;
        lastNow = performance.now();
      },
      destroy() {
        if (rafId) cancelAnimationFrame(rafId);
        ro.disconnect();
        io.disconnect();
        activeInstances.delete(instance);
      },
    };

    activeInstances.add(instance);
    return instance;
  }

  function destroyAll() {
    activeInstances.forEach((inst) => inst.destroy());
    activeInstances.clear();
  }

  // Subtle ambient background curves for the serene welcome screen
  function initAmbient(canvas) {
    if (!canvas) return null;
    const ctx = canvas.getContext("2d");
    let rafId = null;
    let t = 0;

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(window.innerWidth * dpr);
      canvas.height = Math.round(window.innerHeight * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    window.addEventListener("resize", resize);

    function tick() {
      rafId = requestAnimationFrame(tick);
      t += 0.008;
      const w = window.innerWidth;
      const h = window.innerHeight;
      ctx.clearRect(0, 0, w, h);

      const curves = [
        { yOff: h * 0.34, amp: 36, freq: 0.0032, speed: 1, color: "rgba(30, 58, 95, 0.045)" },
        { yOff: h * 0.56, amp: 48, freq: 0.0024, speed: -0.75, color: "rgba(184, 137, 51, 0.055)" },
        { yOff: h * 0.72, amp: 28, freq: 0.004, speed: 0.55, color: "rgba(42, 123, 95, 0.04)" },
      ];

      curves.forEach((c) => {
        ctx.beginPath();
        for (let x = 0; x <= w; x += 12) {
          const y = c.yOff + Math.sin(x * c.freq + t * c.speed) * c.amp;
          x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.strokeStyle = c.color;
        ctx.lineWidth = 1.4;
        ctx.stroke();
      });
    }
    rafId = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
    };
  }

  return { mount, destroyAll, resolveAnimationType, getMeta, initAmbient };
})();
