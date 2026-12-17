"""
Deterministic Quantitative Techniques (QT) solvers.

The QT agent first turns the faculty request into a small JSON "problem spec"
(see SPEC_GUIDE). These functions then compute every number in Python/SymPy so
the explanation the AI writes uses verified figures, never its own arithmetic.

Every solver returns:
    {"ok": True, "type": ..., "title": ..., "rows": [[label, value], ...],
     "key_values": [numbers that must appear in the final answer], "notes": [...]}
or {"ok": False, "error": "..."}.
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction
from typing import Any, Dict, List, Sequence

import sympy as sp
from sympy.solvers.simplex import linprog

MAX_ITEMS = 200


# ---------- formatting helpers ----------

def _num(v: Any) -> float:
    if isinstance(v, bool):
        raise ValueError("expected a number")
    if isinstance(v, str):
        v = v.replace(",", "").replace("₹", "").replace("%", "").strip()
    f = float(v)
    if math.isnan(f) or math.isinf(f):
        raise ValueError("number out of range")
    return f


def _nums(values: Any, name: str) -> List[float]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"'{name}' must be a non-empty list of numbers")
    if len(values) > MAX_ITEMS:
        raise ValueError(f"'{name}' has too many values")
    return [_num(v) for v in values]


def _matrix(values: Any, name: str) -> List[List[float]]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"'{name}' must be a list of rows")
    rows = [_nums(r, name) for r in values]
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError(f"every row of '{name}' must have the same length")
    if len(rows) > 20 or width > 20:
        raise ValueError(f"'{name}' is too large")
    return rows


def fmt(x: Any, places: int = 4) -> str:
    """Readable number: integers without decimals, Indian digit grouping, else rounded."""
    if isinstance(x, sp.Basic):
        x = float(x)
    if isinstance(x, Fraction):
        x = float(x)
    if isinstance(x, (int,)) or (isinstance(x, float) and abs(x - round(x)) < 1e-9):
        return _indian(int(round(x)))
    s = f"{x:.{places}f}".rstrip("0").rstrip(".")
    whole, _, frac = s.partition(".")
    neg = whole.startswith("-")
    whole = _indian(int(whole.lstrip("-") or 0))
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


def _indian(n: int) -> str:
    neg = n < 0
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if neg else "") + s


def _result(kind: str, title: str, rows, key_values, notes=None) -> Dict[str, Any]:
    return {
        "ok": True,
        "type": kind,
        "title": title,
        "rows": [[str(a), str(b)] for a, b in rows],
        "key_values": [k for k in key_values if k is not None],
        "notes": notes or [],
    }


# ---------- solvers ----------

def solve_linear_programming(p: Dict[str, Any]) -> Dict[str, Any]:
    sense = str(p.get("objective", "max")).lower()
    sense = "min" if sense.startswith("min") else "max"
    c = _nums(p.get("objective_coeffs"), "objective_coeffs")
    n = len(c)
    names = [str(v) for v in (p.get("variables") or [])][:n]
    names += [f"x{i + 1}" for i in range(len(names), n)]
    cons = p.get("constraints") or []
    if not cons or len(cons) > 30:
        raise ValueError("give between 1 and 30 constraints")

    A_ub, b_ub, A_eq, b_eq = [], [], [], []
    for con in cons:
        coeffs = _nums(con.get("coeffs"), "constraint coeffs")
        if len(coeffs) != n:
            raise ValueError("each constraint needs one coefficient per variable")
        rhs = _num(con.get("rhs"))
        sign = str(con.get("sign", "<=")).strip()
        coeffs_r = [sp.Rational(str(v)) for v in coeffs]
        rhs_r = sp.Rational(str(rhs))
        if sign in ("<=", "≤", "<"):
            A_ub.append(coeffs_r); b_ub.append(rhs_r)
        elif sign in (">=", "≥", ">"):
            A_ub.append([-v for v in coeffs_r]); b_ub.append(-rhs_r)
        elif sign in ("=", "=="):
            A_eq.append(coeffs_r); b_eq.append(rhs_r)
        else:
            raise ValueError(f"unknown constraint sign '{sign}'")

    c_r = [sp.Rational(str(v)) for v in c]
    obj = [-v for v in c_r] if sense == "max" else c_r
    try:
        value, x = linprog(
            obj,
            A=A_ub or [[0] * n], b=b_ub or [0],
            A_eq=A_eq or None, b_eq=b_eq or None,
        )
    except Exception as exc:  # infeasible / unbounded
        raise ValueError(f"no optimal solution ({exc})")
    best = -value if sense == "max" else value

    rows = [["Objective", f"{'Maximise' if sense == 'max' else 'Minimise'} Z = " +
             " + ".join(f"{fmt(ci)}{nm}" for ci, nm in zip(c, names))]]
    for con in cons:
        rows.append(["Constraint" + (f" ({con.get('label')})" if con.get("label") else ""),
                     " + ".join(f"{fmt(ci)}{nm}" for ci, nm in zip(_nums(con['coeffs'], 'c'), names))
                     + f" {con.get('sign', '<=')} {fmt(_num(con['rhs']))}"])

    notes: List[str] = []
    if n == 2:
        # Corner points of the feasible region, for the graphical method.
        lines = [(row, rhs) for row, rhs in zip(A_ub, b_ub)] + [(row, rhs) for row, rhs in zip(A_eq, b_eq)]
        lines += [([sp.Integer(1), sp.Integer(0)], sp.Integer(0)), ([sp.Integer(0), sp.Integer(1)], sp.Integer(0))]
        pts = set()
        for (a1, r1), (a2, r2) in itertools.combinations(lines, 2):
            M = sp.Matrix([a1, a2])
            if M.det() == 0:
                continue
            sol = M.LUsolve(sp.Matrix([r1, r2]))
            px, py = sol[0], sol[1]
            if px < 0 or py < 0:
                continue
            if all(a[0] * px + a[1] * py <= r + sp.Rational(1, 10**9) for a, r in zip(A_ub, b_ub)) and \
               all(a[0] * px + a[1] * py == r for a, r in zip(A_eq, b_eq)):
                pts.add((px, py))
        for px, py in sorted(pts, key=lambda t: (float(t[0]), float(t[1]))):
            z = c_r[0] * px + c_r[1] * py
            rows.append([f"Corner point ({names[0]}, {names[1]}) = ({fmt(px)}, {fmt(py)})", f"Z = {fmt(z)}"])

        best_pts = [pt for pt in pts if c_r[0] * pt[0] + c_r[1] * pt[1] == best]
        if len(best_pts) > 1:
            notes.append("More than one corner point gives the same best value: this problem has multiple optimal "
                         "solutions (the objective line is parallel to a constraint).")

    for nm, val in zip(names, x):
        rows.append([f"Optimal {nm}", fmt(val)])
    rows.append([f"Optimal Z ({sense})", fmt(best)])
    return _result("linear_programming", "Linear Programming", rows,
                   [fmt(best)] + [fmt(v) for v in x], notes)


def solve_regression(p: Dict[str, Any]) -> Dict[str, Any]:
    xs = _nums(p.get("x"), "x")
    ys = _nums(p.get("y"), "y")
    if len(xs) != len(ys) or len(xs) < 3:
        raise ValueError("x and y need the same length (at least 3 points)")
    n = len(xs)
    X = [sp.Rational(str(v)) for v in xs]
    Y = [sp.Rational(str(v)) for v in ys]
    sx, sy = sum(X), sum(Y)
    sxy = sum(a * b for a, b in zip(X, Y))
    sxx = sum(a * a for a in X)
    syy = sum(b * b for b in Y)
    denom = n * sxx - sx ** 2
    if denom == 0:
        raise ValueError("all x values are equal")
    b = (n * sxy - sx * sy) / denom
    a = (sy - b * sx) / n
    r_den = sp.sqrt(denom * (n * syy - sy ** 2))
    r = (n * sxy - sx * sy) / r_den if r_den != 0 else sp.nan
    xl = p.get("x_label") or "x"
    yl = p.get("y_label") or "y"
    rows = [
        ["n", n], ["Σx", fmt(sx)], ["Σy", fmt(sy)], ["Σxy", fmt(sxy)], ["Σx²", fmt(sxx)], ["Σy²", fmt(syy)],
        ["Slope b = (nΣxy − ΣxΣy) / (nΣx² − (Σx)²)", fmt(b)],
        ["Intercept a = (Σy − bΣx) / n", fmt(a)],
        ["Regression line", f"{yl} = {fmt(a)} + {fmt(b)} × {xl}"],
        ["Correlation r (Karl Pearson)", fmt(r) if r != sp.nan else "undefined"],
        ["r² (share of variation explained)", fmt(r ** 2) if r != sp.nan else "undefined"],
    ]
    keys = [fmt(b), fmt(a), fmt(r)]
    if p.get("predict_x") not in (None, ""):
        px = sp.Rational(str(_num(p["predict_x"])))
        pred = a + b * px
        rows.append([f"Forecast {yl} when {xl} = {fmt(px)}", fmt(pred)])
        keys.append(fmt(pred))
    kind = "correlation" if str(p.get("type")) == "correlation" else "regression"
    return _result(kind, "Correlation & Regression", rows, keys)


def solve_npv_irr(p: Dict[str, Any]) -> Dict[str, Any]:
    flows = _nums(p.get("cash_flows"), "cash_flows")
    if len(flows) < 2:
        raise ValueError("give the initial outlay and at least one cash inflow")
    rate = _num(p.get("rate", 10))
    r = rate / 100 if rate > 1 else rate
    rows = [["Discount rate", f"{fmt(r * 100)}%"]]
    npv = 0.0
    for t, cf in enumerate(flows):
        df = 1 / (1 + r) ** t
        pv = cf * df
        npv += pv
        rows.append([f"Year {t}: cash flow {fmt(cf)} × DF {df:.4f}", f"PV = {fmt(pv, 2)}"])
    rows.append(["NPV", fmt(npv, 2)])

    def f(rt: float) -> float:
        return sum(cf / (1 + rt) ** t for t, cf in enumerate(flows))

    irr = None
    lo, hi = -0.99, 10.0
    if f(lo) * f(hi) < 0:
        for _ in range(200):
            mid = (lo + hi) / 2
            if f(lo) * f(mid) <= 0:
                hi = mid
            else:
                lo = mid
        irr = (lo + hi) / 2
        rows.append(["IRR (rate where NPV = 0)", f"{irr * 100:.2f}%"])
    else:
        rows.append(["IRR", "not defined for these cash flows"])

    cum, payback = flows[0], None
    for t, cf in enumerate(flows[1:], start=1):
        if cum < 0 <= cum + cf and cf:
            payback = t - 1 + (-cum) / cf
        cum += cf
    rows.append(["Simple payback period", f"{payback:.2f} years" if payback is not None else "not recovered"])
    rows.append(["Decision at this rate", "Accept (NPV ≥ 0)" if npv >= 0 else "Reject (NPV < 0)"])
    return _result("npv_irr", "NPV / IRR / Payback", rows,
                   [fmt(npv, 2), f"{irr * 100:.2f}" if irr is not None else None])


def solve_break_even(p: Dict[str, Any]) -> Dict[str, Any]:
    price = _num(p.get("price"))
    vc = _num(p.get("variable_cost"))
    fc = _num(p.get("fixed_cost"))
    cm = price - vc
    if cm <= 0:
        raise ValueError("price must be above variable cost per unit")
    bep = fc / cm
    rows = [
        ["Contribution per unit = Price − Variable cost", fmt(cm, 2)],
        ["P/V ratio = Contribution / Price", f"{cm / price * 100:.2f}%"],
        ["Break-even units = Fixed cost / Contribution", fmt(bep, 2)],
        ["Break-even sales (₹)", fmt(bep * price, 2)],
    ]
    keys = [fmt(bep, 2), fmt(cm, 2)]
    if p.get("volume") not in (None, ""):
        vol = _num(p["volume"])
        profit = vol * cm - fc
        rows.append([f"Profit at {fmt(vol)} units", fmt(profit, 2)])
        if vol > 0:
            rows.append(["Margin of safety", f"{fmt(vol - bep, 2)} units ({(vol - bep) / vol * 100:.2f}%)"])
        keys.append(fmt(profit, 2))
    if p.get("target_profit") not in (None, ""):
        tp = _num(p["target_profit"])
        rows.append([f"Units for target profit {fmt(tp)}", fmt((fc + tp) / cm, 2)])
        keys.append(fmt((fc + tp) / cm, 2))
    return _result("break_even", "Break-Even Analysis", rows, keys)


def solve_eoq(p: Dict[str, Any]) -> Dict[str, Any]:
    d = _num(p.get("annual_demand"))
    s = _num(p.get("order_cost"))
    h = _num(p.get("holding_cost"))
    if min(d, s, h) <= 0:
        raise ValueError("demand, ordering cost and holding cost must be positive")
    q = math.sqrt(2 * d * s / h)
    orders = d / q
    rows = [
        ["EOQ = √(2DS / H)", fmt(q, 2)],
        ["Orders per year = D / EOQ", fmt(orders, 2)],
        ["Annual ordering cost = (D / Q) × S", fmt(orders * s, 2)],
        ["Annual holding cost = (Q / 2) × H", fmt(q / 2 * h, 2)],
        ["Total inventory cost", fmt(orders * s + q / 2 * h, 2)],
    ]
    if p.get("working_days") not in (None, ""):
        days = _num(p["working_days"])
        rows.append(["Time between orders", f"{days / orders:.1f} days"])
    return _result("eoq", "Economic Order Quantity", rows, [fmt(q, 2), fmt(orders * s + q / 2 * h, 2)])


def solve_matrix(p: Dict[str, Any]) -> Dict[str, Any]:
    op = str(p.get("operation", "product")).lower()
    A = sp.Matrix([[sp.Rational(str(v)) for v in r] for r in _matrix(p.get("A"), "A")])
    rl = p.get("row_labels") or []
    cl = p.get("col_labels") or []
    rows: List[List[str]] = []
    keys: List[str] = []

    def show(M: sp.Matrix, label: str):
        for i in range(M.rows):
            name = rl[i] if i < len(rl) else f"row {i + 1}"
            vals = ", ".join(
                (f"{cl[j]}: " if j < len(cl) and M.cols > 1 else "") + fmt(M[i, j]) for j in range(M.cols)
            )
            rows.append([f"{label} – {name}", vals])
            keys.extend(fmt(M[i, j]) for j in range(M.cols))

    if op == "product":
        B = sp.Matrix([[sp.Rational(str(v)) for v in r] for r in _matrix(p.get("B"), "B")])
        if A.cols != B.rows:
            raise ValueError(f"cannot multiply a {A.rows}×{A.cols} by a {B.rows}×{B.cols} matrix")
        P = A * B
        rows.append(["Operation", f"A ({A.rows}×{A.cols}) × B ({B.rows}×{B.cols})"])
        for i in range(P.rows):
            for j in range(P.cols):
                terms = " + ".join(f"{fmt(A[i, k])}×{fmt(B[k, j])}" for k in range(A.cols))
                rows.append([f"Cell ({i + 1},{j + 1})", f"{terms} = {fmt(P[i, j])}"])
        show(P, "Result")
    elif op in ("determinant", "det"):
        if A.rows != A.cols:
            raise ValueError("determinant needs a square matrix")
        d = A.det()
        rows.append(["Determinant |A|", fmt(d)])
        keys.append(fmt(d))
    elif op in ("inverse", "solve"):
        if A.rows != A.cols:
            raise ValueError("needs a square matrix")
        d = A.det()
        rows.append(["Determinant |A|", fmt(d)])
        if d == 0:
            raise ValueError("matrix is singular (determinant 0): no unique solution")
        if op == "inverse":
            show(A.inv(), "A⁻¹")
        else:
            b = sp.Matrix([sp.Rational(str(v)) for v in _nums(p.get("b"), "b")])
            if b.rows != A.rows:
                raise ValueError("b needs one value per row of A")
            x = A.LUsolve(b)
            names = p.get("variables") or [f"x{i + 1}" for i in range(A.cols)]
            for i in range(x.rows):
                nm = names[i] if i < len(names) else f"x{i + 1}"
                rows.append([f"{nm}", fmt(x[i])])
                keys.append(fmt(x[i]))
    else:
        raise ValueError("operation must be product, determinant, inverse or solve")
    return _result("matrix", "Matrix Calculation", rows, keys)


def solve_descriptive_stats(p: Dict[str, Any]) -> Dict[str, Any]:
    data = _nums(p.get("data"), "data")
    n = len(data)
    s = sorted(data)
    mean = sum(data) / n
    median = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    counts: Dict[float, int] = {}
    for v in data:
        counts[v] = counts.get(v, 0) + 1
    top = max(counts.values())
    modes = [k for k, c in counts.items() if c == top] if top > 1 else []
    pop_var = sum((v - mean) ** 2 for v in data) / n
    rows = [
        ["n", n], ["Sum", fmt(sum(data), 2)], ["Mean", fmt(mean, 4)], ["Median", fmt(median, 4)],
        ["Mode", ", ".join(fmt(m) for m in modes) if modes else "no repeated value"],
        ["Range", fmt(s[-1] - s[0], 4)],
        ["Population variance σ²", fmt(pop_var, 4)],
        ["Population SD σ", fmt(math.sqrt(pop_var), 4)],
    ]
    keys = [fmt(mean, 4), fmt(math.sqrt(pop_var), 4)]
    if n > 1:
        sv = sum((v - mean) ** 2 for v in data) / (n - 1)
        rows += [["Sample variance s²", fmt(sv, 4)], ["Sample SD s", fmt(math.sqrt(sv), 4)]]
        if mean:
            rows.append(["Coefficient of variation (σ / mean)", f"{math.sqrt(pop_var) / mean * 100:.2f}%"])
    return _result("descriptive_stats", "Descriptive Statistics", rows, keys)


def solve_expected_value(p: Dict[str, Any]) -> Dict[str, Any]:
    outs = p.get("outcomes") or []
    if not outs or len(outs) > 50:
        raise ValueError("give 1 to 50 outcomes")
    vals = [_num(o.get("value")) for o in outs]
    probs = [_num(o.get("prob")) for o in outs]
    probs = [q / 100 if q > 1 else q for q in probs]
    total = sum(probs)
    rows = []
    for o, v, q in zip(outs, vals, probs):
        rows.append([f"{o.get('label') or 'Outcome'}: {fmt(v)} × {fmt(q)}", fmt(v * q, 2)])
    ev = sum(v * q for v, q in zip(vals, probs))
    var = sum(q * (v - ev) ** 2 for v, q in zip(vals, probs))
    rows += [["Sum of probabilities", fmt(total, 4)], ["Expected value E(X)", fmt(ev, 2)],
             ["Variance", fmt(var, 2)], ["Standard deviation (risk)", fmt(math.sqrt(var), 2)]]
    notes = [] if abs(total - 1) < 1e-6 else [f"Probabilities add up to {fmt(total, 4)}, not 1."]
    return _result("expected_value", "Expected Value", rows, [fmt(ev, 2)], notes)


def solve_assignment(p: Dict[str, Any]) -> Dict[str, Any]:
    C = _matrix(p.get("cost_matrix"), "cost_matrix")
    n = len(C)
    if n != len(C[0]):
        raise ValueError("the assignment matrix must be square (add a dummy row/column of zeros)")
    if n > 8:
        raise ValueError("at most 8 × 8 for the assignment solver")
    sense = "max" if str(p.get("objective", "min")).lower().startswith("max") else "min"
    best, best_perm = None, None
    for perm in itertools.permutations(range(n)):
        total = sum(C[i][perm[i]] for i in range(n))
        if best is None or (total > best if sense == "max" else total < best):
            best, best_perm = total, perm
    rl = p.get("row_labels") or [f"Worker {i + 1}" for i in range(n)]
    cl = p.get("col_labels") or [f"Job {j + 1}" for j in range(n)]
    rows = [[f"{rl[i] if i < len(rl) else i + 1} → {cl[best_perm[i]] if best_perm[i] < len(cl) else best_perm[i] + 1}",
             fmt(C[i][best_perm[i]])] for i in range(n)]
    rows.append([f"Optimal total ({'maximum' if sense == 'max' else 'minimum'})", fmt(best)])
    return _result("assignment", "Assignment Problem", rows, [fmt(best)],
                   ["Checked every possible assignment, so this optimum is exact (Hungarian method gives the same answer)."])


def solve_transportation(p: Dict[str, Any]) -> Dict[str, Any]:
    C = _matrix(p.get("cost_matrix"), "cost_matrix")
    supply = _nums(p.get("supply"), "supply")
    demand = _nums(p.get("demand"), "demand")
    m, n = len(C), len(C[0])
    if len(supply) != m or len(demand) != n:
        raise ValueError("supply needs one value per row and demand one per column")
    notes = []
    rl = list(p.get("row_labels") or [f"Source {i + 1}" for i in range(m)])[:m]
    cl = list(p.get("col_labels") or [f"Destination {j + 1}" for j in range(n)])[:n]
    ts, td = sum(supply), sum(demand)
    if abs(ts - td) > 1e-9:
        if ts > td:
            for r in C:
                r.append(0.0)
            demand = demand + [ts - td]
            notes.append(f"Unbalanced: added a dummy destination with demand {fmt(ts - td)} at zero cost.")
        else:
            C.append([0.0] * n)
            supply = supply + [td - ts]
            notes.append(f"Unbalanced: added a dummy source with supply {fmt(td - ts)} at zero cost.")
        m, n = len(C), len(C[0])
    if m * n > 60:
        raise ValueError("too many routes for the solver (max 60)")
    c = [sp.Rational(str(C[i][j])) for i in range(m) for j in range(n)]
    A_eq, b_eq = [], []
    for i in range(m):
        A_eq.append([1 if k // n == i else 0 for k in range(m * n)]); b_eq.append(sp.Rational(str(supply[i])))
    for j in range(n):
        A_eq.append([1 if k % n == j else 0 for k in range(m * n)]); b_eq.append(sp.Rational(str(demand[j])))
    # SymPy needs an inequality block; a zero row (0 <= 0) is harmless.
    value, x = linprog(c, A=[[0] * (m * n)], b=[0], A_eq=A_eq, b_eq=b_eq)
    rows = []
    for k, q in enumerate(x):
        if q != 0:
            i, j = divmod(k, n)
            src = rl[i] if i < len(rl) else "Dummy source"
            dst = cl[j] if j < len(cl) else "Dummy destination"
            rows.append([f"{src} → {dst}", f"{fmt(q)} units × {fmt(C[i][j])} = {fmt(q * c[k])}"])
    rows.append(["Minimum total transport cost", fmt(value)])
    return _result("transportation", "Transportation Problem", rows, [fmt(value)], notes)


SOLVERS = {
    "linear_programming": solve_linear_programming,
    "regression": solve_regression,
    "correlation": solve_regression,
    "npv_irr": solve_npv_irr,
    "break_even": solve_break_even,
    "eoq": solve_eoq,
    "matrix": solve_matrix,
    "descriptive_stats": solve_descriptive_stats,
    "expected_value": solve_expected_value,
    "assignment": solve_assignment,
    "transportation": solve_transportation,
}


SPEC_GUIDE = """Return ONLY one JSON object, no prose, no code fences. Pick the "type" that fits:
- linear_programming: {"type":"linear_programming","objective":"max|min","variables":["x","y"],"objective_coeffs":[30,40],"constraints":[{"label":"Labour hours","coeffs":[2,3],"sign":"<=","rhs":120}]}  (non-negativity is automatic)
- regression or correlation: {"type":"regression","x_label":"Ad spend (₹ lakh)","y_label":"Sales (₹ lakh)","x":[...],"y":[...],"predict_x":12}
- npv_irr: {"type":"npv_irr","rate":10,"cash_flows":[-500000,150000,200000,250000]}  (year 0 first, outlay negative)
- break_even: {"type":"break_even","price":1200,"variable_cost":700,"fixed_cost":250000,"volume":700,"target_profit":null}
- eoq: {"type":"eoq","annual_demand":12000,"order_cost":500,"holding_cost":12,"working_days":300}
- matrix: {"type":"matrix","operation":"product|determinant|inverse|solve","A":[[2,3],[1,2]],"B":[[100],[150]],"b":null,"variables":null,"row_labels":["Steel (kg)","Plastic (kg)"],"col_labels":["Total"]}
- descriptive_stats: {"type":"descriptive_stats","data":[...]}
- expected_value: {"type":"expected_value","outcomes":[{"label":"High demand","value":500000,"prob":0.3}]}
- assignment: {"type":"assignment","objective":"min|max","cost_matrix":[[...]],"row_labels":[...],"col_labels":[...]}
- transportation: {"type":"transportation","cost_matrix":[[...]],"supply":[...],"demand":[...],"row_labels":[...],"col_labels":[...]}
- none: {"type":"none"}  (only when the request is purely conceptual, e.g. "what is a matrix", or is not a calculation at all)
Add "problem_statement": one or two sentences describing the business scenario and its numbers.
When YOU design the numbers, make it a good classroom example: for linear programming use constraints that are not
multiples of each other and an objective that is not parallel to any constraint, so there is ONE optimum at an
intersection of two constraints with whole-number answers; avoid answers of zero for every variable but one."""


def solve_spec(spec: Dict[str, Any]) -> Dict[str, Any]:
    kind = str((spec or {}).get("type") or "none").strip().lower()
    if kind == "none":
        return {"ok": False, "type": "none", "error": "no calculation"}
    solver = SOLVERS.get(kind)
    if not solver:
        return {"ok": False, "type": kind, "error": f"unsupported problem type '{kind}'"}
    try:
        res = solver(spec)
        res["problem_statement"] = str(spec.get("problem_statement") or "")[:600]
        return res
    except Exception as exc:
        return {"ok": False, "type": kind, "error": str(exc)[:300]}


def _digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit() or ch in ".-")


def check_reply(reply: str, key_values: Sequence[str]) -> Dict[str, Any]:
    """Which verified key numbers actually appear in the AI's written answer."""
    hay = _digits(reply.replace(",", ""))
    text = reply.replace(",", "")
    found, missing = [], []
    for k in key_values:
        plain = k.replace(",", "")
        if not plain or plain in ("0", "1"):
            continue
        variants = {plain}
        try:
            f = float(plain)
            variants |= {f"{f:.2f}", f"{f:.1f}", f"{round(f)}" if abs(f) >= 100 else plain}
        except ValueError:
            pass
        (found if any(v in text for v in variants) else missing).append(k)
    return {"found": found, "missing": missing, "_": bool(hay)}
