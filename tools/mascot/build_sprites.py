"""Draw Professor Sterling, the app's cartoon professor, and write the four sprite sheets.

    python tools/mascot/build_sprites.py            # writes static/sprites/prof_sterling_*.svg

Every frame is a 160 x 160 cell, laid out exactly like the CSS in static/design.css expects:
  idle     12 frames, 1 row              (prof-owl-idle)
  cast      8 frames x 12 rows, one per tool (prof-owl-cast, the tool page headers)
  scenes    8 frames x 4 rows: plan, prepare, assess, in class (prof-owl-scene)
  working  10 frames, 1 row: writing at a desk (prof-owl-working, .sq-sprite)
The class names still say "owl" because the pages use them; only the drawing changed.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Union

Held = Union[str, Callable[[tuple], str]]

CELL = 160

# ---- palette: the app's navy, rust and cream, with a grown-up professor -------------------
OUT = "#1a2234"          # outline, same ink as the app
SKIN = "#c98b62"
SKIN_SH = "#a96d47"
NOSE = "#8a5536"
HAIR = "#646c7a"         # salt-and-pepper
HAIR_HI = "#c5cbd4"
BEARD = "#7d8593"
BLAZER = "#1e3a5f"
BLAZER_SH = "#152c49"
BLAZER_HI = "#2d5283"
SHIRT = "#fbf6ec"
TIE = "#b45309"
TIE_SH = "#8a3f07"
TROUSER = "#323a48"
SHOE = "#2b211a"
PAPER = "#fffdf8"
LINE = "#d9d1c3"
GOLD = "#f2b544"
GOLD_SH = "#c98a1c"
BLUE = "#1b6ef3"
GREEN = "#16a34a"
ORANGE = "#ea580c"
PURPLE = "#9333ea"
PINK = "#e11d48"

SW = 2.2                 # outline width

# skeleton (cell coordinates)
CX = 58                  # body centre
HEAD_Y = 40              # head centre
NECK_Y = 62              # head rotates around this point
SH_Y = 74                # shoulder joints
SH_L = CX - 17
SH_R = CX + 17
UPPER = 19               # upper arm length
FORE = 17                # forearm length


def f(v: float) -> str:
    r = f"{v:.1f}".rstrip("0").rstrip(".")
    return "0" if r in ("-0", "") else r


def ease(t: float) -> float:
    """0..1..0 over one loop, smooth."""
    return 0.5 - 0.5 * math.cos(t * 2 * math.pi)


def wave(t: float, phase: float = 0.0) -> float:
    return math.sin((t + phase) * 2 * math.pi)


# ---- shapes --------------------------------------------------------------------------------
def sparkle(x, y, r, color=GOLD, op=1.0):
    p = (f"M{f(x)},{f(y-r)} Q{f(x+r*0.18)},{f(y-r*0.18)} {f(x+r)},{f(y)} Q{f(x+r*0.18)},{f(y+r*0.18)} "
         f"{f(x)},{f(y+r)} Q{f(x-r*0.18)},{f(y+r*0.18)} {f(x-r)},{f(y)} Q{f(x-r*0.18)},{f(y-r*0.18)} {f(x)},{f(y-r)} Z")
    return f'<path d="{p}" fill="{color}" stroke="{OUT}" stroke-width="1.2" opacity="{f(op)}"/>'


def ground(rx: float = 30):
    return f'<ellipse cx="{CX}" cy="147" rx="{rx}" ry="4.5" fill="{OUT}" opacity="0.13"/>'


def arm(side: str, a: float, b: float, bob: float = 0.0):
    """side L/R (viewer's left/right). a = upper-arm angle from straight down, + swings outward.
    b = elbow bend added to a for the forearm. Returns (svg, hand_xy, forearm_angle_deg)."""
    sgn = -1 if side == "L" else 1
    sx = SH_L if side == "L" else SH_R
    sy = SH_Y + bob
    ar = math.radians(a)
    ex, ey = sx + sgn * math.sin(ar) * UPPER, sy + math.cos(ar) * UPPER
    cr = math.radians(a + b)
    hx, hy = ex + sgn * math.sin(cr) * FORE, ey + math.cos(cr) * FORE
    return _arm_svg(sx, sy, ex, ey, hx, hy), (hx, hy)


def _arm_svg(sx, sy, ex, ey, hx, hy):
    d = f"M{f(sx)},{f(sy)} L{f(ex)},{f(ey)} L{f(hx)},{f(hy)}"
    # shirt cuff just above the hand
    c1 = (ex + (hx - ex) * 0.74, ey + (hy - ey) * 0.74)
    c2 = (ex + (hx - ex) * 0.9, ey + (hy - ey) * 0.9)
    return (f'<path d="{d}" fill="none" stroke="{OUT}" stroke-width="10.6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{BLAZER}" stroke-width="6.4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M{f(c1[0])},{f(c1[1])} L{f(c2[0])},{f(c2[1])}" stroke="{SHIRT}" stroke-width="6" stroke-linecap="butt"/>')


def reach(side: str, tx: float, ty: float, bend: str = "down", bob: float = 0.0):
    """Put the hand at (tx, ty) (or as close as the arm allows) and work out the elbow.
    bend: 'down' keeps the elbow low, 'up' high, 'out' away from the body."""
    sx = SH_L if side == "L" else SH_R
    sy = SH_Y + bob
    dx, dy = tx - sx, ty - sy
    d = min(max(math.hypot(dx, dy), abs(UPPER - FORE) + 0.05), UPPER + FORE - 0.05)
    th = math.atan2(dy, dx)
    al = math.acos((UPPER ** 2 + d ** 2 - FORE ** 2) / (2 * UPPER * d))
    cands = [(sx + UPPER * math.cos(th + k * al), sy + UPPER * math.sin(th + k * al)) for k in (1, -1)]
    if bend == "up":
        ex, ey = min(cands, key=lambda p: p[1])
    elif bend == "out":
        ex, ey = max(cands, key=lambda p: (p[0] - CX) * (-1 if side == "L" else 1))
    else:
        ex, ey = max(cands, key=lambda p: p[1])
    vx, vy = tx - ex, ty - ey
    ln = math.hypot(vx, vy) or 1.0
    hx, hy = ex + vx / ln * FORE, ey + vy / ln * FORE
    return _arm_svg(sx, sy, ex, ey, hx, hy), (hx, hy)


def limb(side, spec, bob):
    """spec is (upper, bend) angles, or ('T', x, y[, bend]) for a target hand position."""
    if spec and spec[0] == "T":
        return reach(side, spec[1], spec[2], spec[3] if len(spec) > 3 else "down", bob)
    return arm(side, *spec, bob=bob)


def hand(x, y, r=4.4):
    return f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{SKIN}" stroke="{OUT}" stroke-width="1.9"/>'


def legs(bob=0.0, spread=0.0):
    if not spread:
        return f'<use href="#pL"{_ty(bob)}/>'
    return _legs_svg(bob, spread)


def _ty(dy):
    return f' transform="translate(0,{f(dy)})"' if abs(dy) > 0.04 else ""


def _legs_svg(bob=0.0, spread=0.0):
    y0 = 106 + bob
    l, r = CX - 15 - spread, CX + 15 + spread
    d = (f"M{f(l)},{f(y0)} L{f(r)},{f(y0)} L{f(r-0.6)},140 Q{f(r-0.6)},142 {f(r-2.6)},142 L{f(CX+3+spread)},142 "
         f"Q{f(CX+1.2+spread)},142 {f(CX+1.2+spread)},140 L{f(CX)},{f(118+bob)} L{f(CX-1.2-spread)},140 "
         f"Q{f(CX-1.2-spread)},142 {f(CX-3-spread)},142 L{f(l+2.6)},142 Q{f(l+0.6)},142 {f(l+0.6)},140 Z")
    return (f'<path d="{d}" fill="{TROUSER}" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<ellipse cx="{f(CX-9-spread)}" cy="142.5" rx="8.6" ry="3.8" fill="{SHOE}" stroke="{OUT}" stroke-width="1.9"/>'
            f'<ellipse cx="{f(CX+9+spread)}" cy="142.5" rx="8.6" ry="3.8" fill="{SHOE}" stroke="{OUT}" stroke-width="1.9"/>')


def torso(bob=0.0):
    return f'<use href="#pT"{_ty(bob)}/>'


def _torso_svg(bob=0.0):
    y = bob
    c = CX
    body = (f"M{f(c-22)},{f(78+y)} C{f(c-22)},{f(71+y)} {f(c-15)},{f(67+y)} {f(c-8)},{f(66+y)} L{f(c+8)},{f(66+y)} "
            f"C{f(c+15)},{f(67+y)} {f(c+22)},{f(71+y)} {f(c+22)},{f(78+y)} L{f(c+23)},{f(108+y)} "
            f"C{f(c+23)},{f(111+y)} {f(c+21)},{f(113+y)} {f(c+19)},{f(113+y)} L{f(c-19)},{f(113+y)} "
            f"C{f(c-21)},{f(113+y)} {f(c-23)},{f(111+y)} {f(c-23)},{f(108+y)} Z")
    vee = f"M{f(c-9.5)},{f(66+y)} L{f(c)},{f(95+y)} L{f(c+9.5)},{f(66+y)} Z"
    tie = (f"M{f(c-2.6)},{f(72+y)} L{f(c+2.6)},{f(72+y)} L{f(c+4.6)},{f(88+y)} L{f(c)},{f(94+y)} "
           f"L{f(c-4.6)},{f(88+y)} Z")
    knot = f"M{f(c-3.6)},{f(68+y)} L{f(c+3.6)},{f(68+y)} L{f(c+2.6)},{f(72.6+y)} L{f(c-2.6)},{f(72.6+y)} Z"
    collar = (f"M{f(c-8.5)},{f(66+y)} L{f(c-4)},{f(73.5+y)} L{f(c)},{f(68.5+y)} "
              f"M{f(c+8.5)},{f(66+y)} L{f(c+4)},{f(73.5+y)} L{f(c)},{f(68.5+y)}")
    lapels = (f"M{f(c-10)},{f(66.5+y)} L{f(c-13)},{f(76+y)} L{f(c-8.5)},{f(78.5+y)} L{f(c)},{f(96+y)} "
              f"M{f(c+10)},{f(66.5+y)} L{f(c+13)},{f(76+y)} L{f(c+8.5)},{f(78.5+y)} L{f(c)},{f(96+y)}")
    pocket = f"M{f(c+11)},{f(86+y)} L{f(c+18)},{f(86+y)} L{f(c+16.5)},{f(82.5+y)} L{f(c+14)},{f(84.5+y)} L{f(c+12.5)},{f(82.5+y)} Z"
    return (f'<path d="{body}" fill="{BLAZER}" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M{f(c-19)},{f(76+y)} C{f(c-17)},{f(72+y)} {f(c-13)},{f(70+y)} {f(c-10)},{f(69.5+y)}" fill="none" stroke="{BLAZER_HI}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<path d="{vee}" fill="{SHIRT}"/>'
            f'<path d="{tie}" fill="{TIE}" stroke="{OUT}" stroke-width="1.3" stroke-linejoin="round"/>'
            f'<path d="{knot}" fill="{TIE_SH}" stroke="{OUT}" stroke-width="1.2" stroke-linejoin="round"/>'
            f'<path d="{collar}" fill="{SHIRT}" stroke="{OUT}" stroke-width="1.3" stroke-linejoin="round"/>'
            f'<path d="{lapels}" fill="none" stroke="{OUT}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<path d="{pocket}" fill="{GOLD}" stroke="{OUT}" stroke-width="1.1" stroke-linejoin="round"/>'
            f'<circle cx="{f(c)}" cy="{f(101+y)}" r="1.7" fill="{GOLD_SH}"/>'
            f'<path d="M{f(c)},{f(96+y)} L{f(c)},{f(112+y)}" stroke="{BLAZER_SH}" stroke-width="1.2"/>')


def neck(bob=0.0):
    return f'<use href="#pN"{_ty(bob)}/>'


def _neck_svg(bob=0.0):
    return (f'<path d="M{f(CX-6)},{f(56+bob)} L{f(CX-6)},{f(69+bob)} Q{f(CX)},{f(72+bob)} {f(CX+6)},{f(69+bob)} L{f(CX+6)},{f(56+bob)} Z" '
            f'fill="{SKIN_SH}" stroke="{OUT}" stroke-width="1.8"/>')


def _head_base():
    parts = []
    for k in (-1, 1):   # ears
        parts.append(f'<ellipse cx="{f(16.6*k)}" cy="1" rx="4" ry="5.6" fill="{SKIN}" stroke="{OUT}" stroke-width="1.9"/>')
        parts.append(f'<path d="M{f(16.8*k)},-1.5 Q{f(18.2*k)},1 {f(16.8*k)},3.5" fill="none" stroke="{SKIN_SH}" stroke-width="1.3" stroke-linecap="round"/>')
    # face, a little squarer through the jaw than a child's
    face = ("M-16,-5 C-16,-17 -9,-22 0,-22 C9,-22 16,-17 16,-5 L16,4 C16,13.5 9,20 0,20 "
            "C-9,20 -16,13.5 -16,4 Z")
    parts.append(f'<path d="{face}" fill="{SKIN}" stroke="{OUT}" stroke-width="{SW}"/>')
    for k in (-1, 1):   # grey temples
        parts.append(f'<path d="M{f(15.9*k)},-9 Q{f(17.2*k)},-3 {f(15.9*k)},2 L{f(13.6*k)},1 Q{f(14.4*k)},-4 {f(13.4*k)},-9 Z" fill="{HAIR_HI}"/>')
    beard = ("M-15.9,5 C-15.4,14 -8.5,20.6 0,20.6 C8.5,20.6 15.4,14 15.9,5 "
             "C14.2,10.6 11,13.2 7,12.6 C4,12.2 -4,12.2 -7,12.6 C-11,13.2 -14.2,10.6 -15.9,5 Z")
    parts.append(f'<path d="{beard}" fill="{BEARD}" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>')
    parts.append('<path d="M-11.5,14.5 Q-9,17 -6,18.4 M11.5,14.5 Q9,17 6,18.4 M-2,19.2 L2,19.2" fill="none" '
                 f'stroke="{HAIR_HI}" stroke-width="1.2" stroke-linecap="round" opacity="0.9"/>')
    return "".join(parts)


def _head_mid():
    moustache = "M-7.4,10.6 Q-3.8,7.6 0,9.2 Q3.8,7.6 7.4,10.6 Q3.8,12.6 0,11.2 Q-3.8,12.6 -7.4,10.6 Z"
    return (f'<path d="{moustache}" fill="{HAIR}" stroke="{OUT}" stroke-width="1.4" stroke-linejoin="round"/>'
            f'<path d="M0.4,-0.5 Q-2.6,5.6 0.2,6.6 Q1.8,7.2 3,6" fill="none" stroke="{NOSE}" stroke-width="1.6" stroke-linecap="round"/>')


def _glasses():
    gl = ""
    for k in (-1, 1):
        x0 = 2.2 if k > 0 else -13.4
        gl += f'<rect x="{f(x0)}" y="-6.4" width="11.2" height="9.4" rx="3.6" fill="#ffffff" fill-opacity="0.22" stroke="{OUT}" stroke-width="1.8"/>'
    gl += f'<path d="M-2.2,-2.6 Q0,-4.2 2.2,-2.6 M-13.4,-3.4 L-16.4,-4.4 M13.4,-3.4 L16.4,-4.4" fill="none" stroke="{OUT}" stroke-width="1.6" stroke-linecap="round"/>'
    gl += '<path d="M-11.4,-4.6 L-9.6,-4.6 M4.2,-4.6 L6,-4.6" stroke="#fff" stroke-width="1.1" stroke-linecap="round" opacity="0.9"/>'
    return gl


def _hair():
    hair = ("M-16.8,-4 C-19,-17.5 -10.5,-26.6 1,-26.2 C12.6,-25.8 19.6,-17.4 16.9,-4 "
            "C16.2,-9.6 14.6,-13.8 11.5,-16.4 C7.5,-19.4 1.5,-18.6 -3.6,-17 C-8.6,-15.6 -12.6,-16.8 -14.2,-14 "
            "C-15.6,-11.4 -16.4,-8 -16.8,-4 Z")
    return (f'<path d="{hair}" fill="{HAIR}" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M-11.5,-21.6 Q-4,-24.8 4.5,-23.2 M7.5,-21.8 Q13,-19 14.8,-12.6 M-1,-20.4 Q4,-21.6 9,-19.8" '
            f'fill="none" stroke="{HAIR_HI}" stroke-width="1.4" stroke-linecap="round" opacity="0.75"/>'
            f'<path d="M-6.5,-24.6 Q-9.5,-20.4 -13.6,-15" fill="none" stroke="{OUT}" stroke-width="1.3" stroke-linecap="round" opacity="0.5"/>')


def shared_defs():
    """Everything about him that never changes, drawn once per sheet."""
    return (f'<defs><g id="pH0">{_head_base()}</g><g id="pH1">{_head_mid()}</g><g id="pH2">{_glasses()}</g>'
            f'<g id="pH3">{_hair()}</g><g id="pT">{_torso_svg(0)}</g><g id="pN">{_neck_svg(0)}</g>'
            f'<g id="pL">{_legs_svg(0, 0)}</g></defs>')


def head(eyes="open", mouth="smile", tilt=0.0, bob=0.0, look=(0.0, 0.0), brow=0.0):
    """Drawn around (0,0) = centre of the face, then moved into place."""
    lx, ly = look
    parts = ['<use href="#pH0"/>']
    if mouth == "open":
        parts.append(f'<path d="M-4.6,12.4 Q0,19 4.6,12.4 Z" fill="#7a2e2e" stroke="{OUT}" stroke-width="1.5" stroke-linejoin="round"/>')
        parts.append('<path d="M-3.2,13 Q0,14.2 3.2,13" fill="none" stroke="#fff" stroke-width="1.3"/>')
    elif mouth == "talk":
        parts.append(f'<ellipse cx="0" cy="14" rx="3" ry="2.4" fill="#7a2e2e" stroke="{OUT}" stroke-width="1.4"/>')
    elif mouth == "calm":
        parts.append(f'<path d="M-3.4,13.6 Q0,15 3.4,13.6" fill="none" stroke="{OUT}" stroke-width="1.6" stroke-linecap="round"/>')
    else:  # smile
        parts.append(f'<path d="M-4.2,13.6 Q0,17.2 4.2,13.6" fill="none" stroke="{OUT}" stroke-width="1.7" stroke-linecap="round"/>')
    parts.append('<use href="#pH1"/>')
    for k in (-1, 1):
        x = 7.2 * k + lx
        y = -1.6 + ly
        if eyes == "blink":
            parts.append(f'<path d="M{f(x-2.6)},{f(y)} Q{f(x)},{f(y+1.6)} {f(x+2.6)},{f(y)}" fill="none" stroke="{OUT}" stroke-width="1.7" stroke-linecap="round"/>')
        elif eyes == "happy":
            parts.append(f'<path d="M{f(x-2.6)},{f(y+0.8)} Q{f(x)},{f(y-2.4)} {f(x+2.6)},{f(y+0.8)}" fill="none" stroke="{OUT}" stroke-width="1.8" stroke-linecap="round"/>')
        elif eyes == "down":
            parts.append(f'<circle cx="{f(x)}" cy="{f(y+1.3)}" r="1.7" fill="{OUT}"/>')
            parts.append(f'<path d="M{f(x-2.8)},{f(y-0.2)} L{f(x+2.8)},{f(y-0.2)}" stroke="{SKIN_SH}" stroke-width="1.4" stroke-linecap="round"/>')
        else:
            parts.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="2" fill="{OUT}"/>')
            parts.append(f'<circle cx="{f(x+0.7)}" cy="{f(y-0.7)}" r="0.65" fill="#fff"/>')
    parts.append('<use href="#pH2"/>')
    by = -9.6 - brow
    parts.append(f'<path d="M-12,{f(by+0.6)} Q-7.4,{f(by-2.4)} -3,{f(by)} M12,{f(by+0.6)} Q7.4,{f(by-2.4)} 3,{f(by)}" '
                 f'fill="none" stroke="{HAIR}" stroke-width="2.4" stroke-linecap="round"/>')
    parts.append('<use href="#pH3"/>')
    return (f'<g transform="translate({f(CX)},{f(HEAD_Y + bob)}) rotate({f(tilt)} 0 {f(NECK_Y - HEAD_Y)})">{"".join(parts)}</g>')


def person(*, bob=0.0, tilt=0.0, eyes="open", mouth="smile", look=(0, 0), brow=0.0,
           arm_l: tuple = (8, -8), arm_r: tuple = (8, -8), front_l: Held = "", front_r: Held = "", back="", legs_on=True, spread=0.0):
    """front_l / front_r: svg drawn after that arm and before its hand (things held in the hand)."""
    al, hl = limb("L", arm_l, bob)
    ar, hr = limb("R", arm_r, bob)
    out = [back]
    if legs_on:
        out.append(legs(bob * 0.35, spread))
    out += [neck(bob), torso(bob), head(eyes, mouth, tilt, bob, look, brow)]
    fl = front_l(hl) if callable(front_l) else front_l
    fr = front_r(hr) if callable(front_r) else front_r
    out += [al, fl, hand(*hl), ar, fr, hand(*hr)]
    return "".join(out), hl, hr


# ---- props ---------------------------------------------------------------------------------
def doc(x, y, w, h, rot=0.0, head=BLUE, lines=4, tags=None):
    s = [f'<rect x="0" y="0" width="{f(w)}" height="{f(h)}" rx="3.5" fill="{PAPER}" stroke="{OUT}" stroke-width="{SW}"/>',
         f'<rect x="4" y="5" width="{f(w*0.55)}" height="3.4" rx="1.7" fill="{head}"/>']
    for i in range(lines):
        yy = 13 + i * ((h - 18) / max(lines - 1, 1)) if lines > 1 else 13
        ww = w - 8 - (6 if i % 2 else 0) - (8 if tags else 0)
        s.append(f'<rect x="4" y="{f(yy)}" width="{f(ww)}" height="2.6" rx="1.3" fill="{LINE}"/>')
        if tags:
            s.append(f'<rect x="{f(w-10)}" y="{f(yy-1.2)}" width="6.5" height="5" rx="2" fill="{tags}" opacity="0.85"/>')
    return f'<g transform="translate({f(x)},{f(y)}) rotate({f(rot)} {f(w/2)} {f(h/2)})">{"".join(s)}</g>'


def magnifier(x, y, r=7.5, ang=40):
    a = math.radians(ang)
    hx, hy = x + math.cos(a) * r, y + math.sin(a) * r
    tx, ty = x + math.cos(a) * (r + 10), y + math.sin(a) * (r + 10)
    return (f'<path d="M{f(hx)},{f(hy)} L{f(tx)},{f(ty)}" stroke="{OUT}" stroke-width="5.6" stroke-linecap="round"/>'
            f'<path d="M{f(hx)},{f(hy)} L{f(tx)},{f(ty)}" stroke="#7c4a1e" stroke-width="2.8" stroke-linecap="round"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="#dbeafe" fill-opacity="0.75" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r-2.2)}" fill="none" stroke="{GOLD}" stroke-width="1.6"/>'
            f'<path d="M{f(x-3.6)},{f(y-2.4)} Q{f(x-2.4)},{f(y-4.2)} {f(x-0.4)},{f(y-4.6)}" stroke="#fff" stroke-width="1.5" fill="none" stroke-linecap="round"/>')


def book(x, y, w, h, color, rot=0.0):
    return (f'<g transform="translate({f(x)},{f(y)}) rotate({f(rot)} {f(w/2)} {f(h/2)})">'
            f'<rect x="0" y="0" width="{f(w)}" height="{f(h)}" rx="2" fill="{color}" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="3" y="{f(h*0.3)}" width="{f(w-6)}" height="{f(max(h*0.22,2))}" rx="1" fill="#fff" opacity="0.55"/>'
            f'</g>')


def open_book(x, y, w=22, flap=0.0):
    hw = w / 2
    lift = 2 + flap * 2.5
    return (f'<path d="M{f(x)},{f(y+3)} Q{f(x-hw*0.5)},{f(y-lift)} {f(x-hw)},{f(y)} L{f(x-hw)},{f(y+9)} Q{f(x-hw*0.5)},{f(y+6-lift)} {f(x)},{f(y+12)} Z" fill="{PAPER}" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>'
            f'<path d="M{f(x)},{f(y+3)} Q{f(x+hw*0.5)},{f(y-lift)} {f(x+hw)},{f(y)} L{f(x+hw)},{f(y+9)} Q{f(x+hw*0.5)},{f(y+6-lift)} {f(x)},{f(y+12)} Z" fill="{PAPER}" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>'
            f'<path d="M{f(x-hw+3)},{f(y+3.5)} L{f(x-3)},{f(y+5)} M{f(x+3)},{f(y+5)} L{f(x+hw-3)},{f(y+3.5)}" stroke="{LINE}" stroke-width="1.4"/>')


def card(x, y, s, color, rot=0.0):
    return (f'<g transform="translate({f(x)},{f(y)}) rotate({f(rot)})">'
            f'<rect x="{f(-s/2)}" y="{f(-s/2)}" width="{f(s)}" height="{f(s)}" rx="3.2" fill="#fff" stroke="{color}" stroke-width="2"/>'
            f'<rect x="{f(-s/2+3)}" y="{f(-s/2+3)}" width="{f(s-6)}" height="{f(s-6)}" rx="1.8" fill="{color}" opacity="0.85"/></g>')


def board(x, y, w, h, bars, bulb_on=1.0):
    s = [f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="3.5" fill="#24324a" stroke="{OUT}" stroke-width="{SW}"/>',
         f'<rect x="{f(x+2.5)}" y="{f(y+2.5)}" width="{f(w-5)}" height="{f(h-5)}" rx="2" fill="none" stroke="#b7793f" stroke-width="1.6"/>',
         f'<path d="M{f(x+w*0.3)},{f(y+h)} L{f(x+w*0.22)},{f(y+h+12)} M{f(x+w*0.7)},{f(y+h)} L{f(x+w*0.78)},{f(y+h+12)}" stroke="{OUT}" stroke-width="2.2" stroke-linecap="round"/>']
    bw = (w - 16) / len(bars)
    for i, (hv, col) in enumerate(bars):
        bh = (h - 12) * hv
        s.append(f'<rect x="{f(x+7+i*bw)}" y="{f(y+h-5-bh)}" width="{f(bw-3)}" height="{f(bh)}" rx="1.2" fill="{col}"/>')
    # bulb
    bx, by = x + w - 4, y - 12
    s.append(f'<circle cx="{f(bx)}" cy="{f(by)}" r="{f(7.5*bulb_on+0.01)}" fill="{GOLD}" opacity="0.28"/>')
    s.append(f'<circle cx="{f(bx)}" cy="{f(by)}" r="4.4" fill="#fde68a" stroke="{OUT}" stroke-width="1.7"/>')
    s.append(f'<rect x="{f(bx-2.2)}" y="{f(by+3.8)}" width="4.4" height="3" rx="0.8" fill="#9ca3af" stroke="{OUT}" stroke-width="1.2"/>')
    return "".join(s)


def pointer(hx, hy, ang, length=30):
    a = math.radians(ang)
    tx, ty = hx + math.cos(a) * length, hy + math.sin(a) * length
    return (f'<path d="M{f(hx)},{f(hy)} L{f(tx)},{f(ty)}" stroke="{OUT}" stroke-width="4.2" stroke-linecap="round"/>'
            f'<path d="M{f(hx)},{f(hy)} L{f(tx)},{f(ty)}" stroke="#b7793f" stroke-width="2" stroke-linecap="round"/>'
            f'<circle cx="{f(tx)}" cy="{f(ty)}" r="2" fill="{ORANGE}" stroke="{OUT}" stroke-width="1.2"/>')


def briefcase(x, y, w=26, h=18, color="#8b5a2b"):
    return (f'<path d="M{f(x+w*0.34)},{f(y)} L{f(x+w*0.34)},{f(y-4.5)} Q{f(x+w*0.34)},{f(y-6)} {f(x+w*0.4)},{f(y-6)} L{f(x+w*0.6)},{f(y-6)} Q{f(x+w*0.66)},{f(y-6)} {f(x+w*0.66)},{f(y-4.5)} L{f(x+w*0.66)},{f(y)}" fill="none" stroke="{OUT}" stroke-width="2.4"/>'
            f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="3.2" fill="{color}" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<path d="M{f(x)},{f(y+h*0.42)} L{f(x+w)},{f(y+h*0.42)}" stroke="{OUT}" stroke-width="1.5"/>'
            f'<rect x="{f(x+w/2-3)}" y="{f(y+h*0.42-2.4)}" width="6" height="4.8" rx="1" fill="{GOLD}" stroke="{OUT}" stroke-width="1.2"/>')


def compass(x, y, r, ang):
    a = math.radians(ang)
    nx, ny = math.sin(a) * (r - 2.5), -math.cos(a) * (r - 2.5)
    px, py = math.cos(a) * 2.2, math.sin(a) * 2.2
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="#fff" stroke="{BLUE}" stroke-width="2.4"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="none" stroke="{OUT}" stroke-width="1"/>'
            f'<path d="M{f(x+nx)},{f(y+ny)} L{f(x+px)},{f(y+py)} L{f(x-px)},{f(y-py)} Z" fill="{PINK}"/>'
            f'<path d="M{f(x-nx)},{f(y-ny)} L{f(x+px)},{f(y+py)} L{f(x-px)},{f(y-py)} Z" fill="{BLAZER}"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="1.3" fill="{GOLD}"/>')


def check_badge(x, y, r, color=GREEN):
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{color}" stroke="{OUT}" stroke-width="1.6"/>'
            f'<path d="M{f(x-r*0.45)},{f(y+r*0.02)} L{f(x-r*0.1)},{f(y+r*0.36)} L{f(x+r*0.5)},{f(y-r*0.32)}" fill="none" stroke="#fff" stroke-width="{f(max(r*0.3,1.6))}" stroke-linecap="round" stroke-linejoin="round"/>')


def clipboard(x, y, w=24, h=30, rot=0.0, ticks=0):
    s = [f'<rect x="0" y="0" width="{f(w)}" height="{f(h)}" rx="3" fill="#b7793f" stroke="{OUT}" stroke-width="{SW}"/>',
         f'<rect x="3" y="4" width="{f(w-6)}" height="{f(h-7)}" rx="1.5" fill="{PAPER}" stroke="{OUT}" stroke-width="1.2"/>',
         f'<rect x="{f(w/2-5)}" y="-2.5" width="10" height="5.5" rx="1.6" fill="#9ca3af" stroke="{OUT}" stroke-width="1.4"/>']
    for i in range(3):
        yy = 10 + i * 6.5
        s.append(f'<rect x="10" y="{f(yy)}" width="{f(w-15)}" height="2.4" rx="1.2" fill="{LINE}"/>')
        if i < ticks:
            s.append(f'<path d="M5,{f(yy+1)} L6.6,{f(yy+2.8)} L9,{f(yy-0.8)}" fill="none" stroke="{GREEN}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            s.append(f'<rect x="4.6" y="{f(yy-1)}" width="4" height="4" rx="1" fill="none" stroke="{LINE}" stroke-width="1.2"/>')
    return f'<g transform="translate({f(x)},{f(y)}) rotate({f(rot)} {f(w/2)} {f(h/2)})">{"".join(s)}</g>'


def pen(x, y, ang, length=13):
    a = math.radians(ang)
    tx, ty = x + math.cos(a) * length, y + math.sin(a) * length
    return (f'<path d="M{f(x)},{f(y)} L{f(tx)},{f(ty)}" stroke="{OUT}" stroke-width="4.4" stroke-linecap="round"/>'
            f'<path d="M{f(x)},{f(y)} L{f(tx)},{f(ty)}" stroke="{BLAZER}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<circle cx="{f(tx)}" cy="{f(ty)}" r="1.1" fill="{GOLD}"/>')


def bubble(x, y, s=1.0):
    w, h = 26 * s, 20 * s
    return (f'<g transform="translate({f(x)},{f(y)})">'
            f'<path d="M{f(-w/2+5)},{f(-h/2)} L{f(w/2-5)},{f(-h/2)} Q{f(w/2)},{f(-h/2)} {f(w/2)},{f(-h/2+5)} L{f(w/2)},{f(h/2-5)} Q{f(w/2)},{f(h/2)} {f(w/2-5)},{f(h/2)} '
            f'L{f(-w/2+8)},{f(h/2)} L{f(-w/2+1)},{f(h/2+6*s)} L{f(-w/2+3)},{f(h/2)} Q{f(-w/2)},{f(h/2)} {f(-w/2)},{f(h/2-5)} L{f(-w/2)},{f(-h/2+5)} Q{f(-w/2)},{f(-h/2)} {f(-w/2+5)},{f(-h/2)} Z" '
            f'fill="#fff" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M0,{f(5*s)} C{f(-9*s)},{f(-1*s)} {f(-5*s)},{f(-8*s)} 0,{f(-3.5*s)} C{f(5*s)},{f(-8*s)} {f(9*s)},{f(-1*s)} 0,{f(5*s)} Z" fill="{PINK}" stroke="{OUT}" stroke-width="1.3"/>'
            f'</g>')


def rubric_grid(x, y, lit):
    s = [f'<rect x="{f(x)}" y="{f(y)}" width="40" height="32" rx="3.5" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>']
    for r in range(3):
        s.append(f'<rect x="{f(x+4)}" y="{f(y+5.5+r*8.5)}" width="7" height="2.4" rx="1.2" fill="{LINE}"/>')
        for c in range(3):
            on = (r, c) in lit
            s.append(f'<rect x="{f(x+14+c*8.2)}" y="{f(y+3.5+r*8.5)}" width="6.8" height="6.6" rx="1.6" fill="{PURPLE if on else "#efe4fd"}"'
                     f'{" stroke=" + chr(34) + OUT + chr(34) + " stroke-width=" + chr(34) + "1" + chr(34) if on else ""}/>')
    return "".join(s)


def trophy(x, y, s=1.0):
    return (f'<g transform="translate({f(x)},{f(y)}) scale({f(s)})">'
            f'<path d="M-7,-6 Q-13,-6 -12,0 Q-11,4 -5.5,4.5 M7,-6 Q13,-6 12,0 Q11,4 5.5,4.5" fill="none" stroke="{OUT}" stroke-width="2"/>'
            f'<path d="M-8,-9 L8,-9 L7,1 Q6,7 0,8 Q-6,7 -7,1 Z" fill="{GOLD}" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M-4.6,-6.5 L-4.2,0" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity="0.8"/>'
            f'<rect x="-2.2" y="7.5" width="4.4" height="4.5" fill="{GOLD_SH}" stroke="{OUT}" stroke-width="1.4"/>'
            f'<rect x="-7" y="11.5" width="14" height="4.2" rx="1.2" fill="{BLAZER}" stroke="{OUT}" stroke-width="1.6"/>'
            f'</g>')


def chart_card(x, y, t):
    pts = []
    for i in range(9):
        px = x + 4 + i * 4
        py = y + 17 + math.sin(i * 0.9 + t * 2 * math.pi) * 5
        pts.append(f"{f(px)},{f(py)}")
    return (f'<rect x="{f(x)}" y="{f(y)}" width="40" height="30" rx="4" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<path d="M{f(x+4)},{f(y+26)} L{f(x+36)},{f(y+26)}" stroke="{LINE}" stroke-width="1.4"/>'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="{GREEN}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')


def coin(x, y, r, squash):
    rx = max(r * abs(squash), 0.8)
    return (f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(rx)}" ry="{f(r)}" fill="{GOLD}" stroke="{OUT}" stroke-width="1.7"/>'
            f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(rx*0.6)}" ry="{f(r*0.6)}" fill="none" stroke="{GOLD_SH}" stroke-width="1.3"/>')


def archive_box(x, y, lid=0.0):
    return (f'<rect x="{f(x)}" y="{f(y)}" width="32" height="22" rx="2.5" fill="{GOLD}" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="{f(x+11)}" y="{f(y+7)}" width="10" height="4" rx="2" fill="{GOLD_SH}" stroke="{OUT}" stroke-width="1.2"/>'
            f'<g transform="rotate({f(-lid)} {f(x)} {f(y)})"><rect x="{f(x-1.5)}" y="{f(y-5)}" width="35" height="6" rx="2" fill="#f7c968" stroke="{OUT}" stroke-width="{SW}"/></g>')


def folder(x, y, rot=0.0):
    return (f'<g transform="translate({f(x)},{f(y)}) rotate({f(rot)})">'
            f'<path d="M-10,-7 L-3,-7 L-1,-9 L10,-9 L10,7 L-10,7 Z" fill="{BLUE}" stroke="{OUT}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'<rect x="-7" y="-5" width="14" height="3" rx="1.5" fill="#fff" opacity="0.7"/></g>')


def desk():
    return (f'<rect x="8" y="114" width="144" height="8" rx="3" fill="#b7793f" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="14" y="121.5" width="132" height="22" rx="2" fill="#a0652f" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<path d="M14,126 L146,126" stroke="#8a5528" stroke-width="1.4"/>'
            f'<ellipse cx="80" cy="148" rx="62" ry="4" fill="{OUT}" opacity="0.12"/>')


# ---- poses: each returns the svg for frame t (0..1) ----------------------------------------
def blink_at(i, n, at):
    return "blink" if i == at else None


def pose_idle(t, i, n):
    bob = -1.2 * ease(t)
    eyes = "blink" if i in (8,) else "open"
    tilt = -2.5 * wave(t)
    def held_book(h):
        x, y = h
        return book(x - 6, y - 19, 15, 22, BLAZER_HI, rot=-8) + f'<rect x="{f(x-4.5)}" y="{f(y-16)}" width="2" height="18" fill="{GOLD}" transform="rotate(-8 {f(x+1.5)} {f(y-8)})"/>'
    body, hl, hr = person(bob=bob, tilt=tilt, eyes=eyes, mouth="smile",
                          arm_l=(12, -112), arm_r=(10 + 2 * ease(t), -6),
                          front_l=held_book)
    tw = 0.55 + 0.45 * ease(t + 0.25)
    return ground() + body + sparkle(102, 28, 4.5 * tw, op=0.4 + 0.6 * tw) + sparkle(110, 46, 2.6 * (1.2 - tw), op=0.7)


def pose_syllabus(t, i, n):
    bob = -1.0 * ease(t)
    sweep = wave(t)
    docs = doc(100, 34, 30, 42, rot=4, head=ORANGE, lines=5)
    def mag(h):
        return magnifier(h[0] + 6 + 2 * sweep, h[1] - 13 + 2 * sweep, 8.5, 125)
    body, hl, hr = person(bob=bob, tilt=4 + 2 * sweep, eyes="blink" if i == 6 else "open", look=(1.2, -0.3),
                          arm_l=(8, -10), arm_r=(58 + 4 * sweep, 78 + 6 * sweep), front_r=mag)
    return ground() + docs + body


def pose_references(t, i, n):
    bob = -1.0 * ease(t)
    stack = (book(98, 104, 36, 9, GREEN) + book(101, 95, 32, 9, BLUE) + book(97, 86, 38, 9, ORANGE, rot=-2))
    ob = open_book(117, 71, 26, flap=ease(t))
    tw = ease(t)
    body, hl, hr = person(bob=bob, tilt=5, eyes="blink" if i == 6 else "open", look=(1.4, 0.4), brow=0.6,
                          arm_l=(10, -6), arm_r=(50, 8))
    return ground() + stack + ob + body + sparkle(138, 58, 3.5 + 1.8 * tw, op=0.5 + 0.5 * tw) + sparkle(106, 62, 2.4 * (1.3 - tw))


def pose_classpack(t, i, n):
    bob = -1.6 * ease(t)
    cards = ""
    for k, (x, y, c) in enumerate([(98, 34, ORANGE), (116, 24, BLUE), (134, 36, PURPLE), (124, 56, GREEN), (104, 58, GOLD)]):
        dy = 3 * wave(t, k * 0.2)
        cards += card(x, y + dy, 11, c, rot=8 * wave(t, k * 0.13))
    body, hl, hr = person(bob=bob, tilt=-3, eyes="happy" if i in (2, 3) else ("blink" if i == 6 else "open"), mouth="open",
                          arm_l=(46 + 6 * ease(t), 64), arm_r=(52 + 6 * ease(t), 70))
    return ground() + body + cards


def pose_ppt(t, i, n):
    bob = -0.8 * ease(t)
    bars = [(0.38, "#93b8f8"), (0.6, "#93b8f8"), (0.48 + 0.14 * ease(t), "#93b8f8"), (0.82, BLUE)]
    b = board(96, 40, 52, 38, bars, bulb_on=ease(t))
    sw = wave(t)
    def stick(h):
        return pointer(h[0], h[1], -42 - 6 * sw, 27)
    body, hl, hr = person(bob=bob, tilt=5, eyes="blink" if i == 6 else "open", look=(1.4, -0.4), mouth="talk" if i % 4 in (1, 2) else "smile",
                          arm_l=(8, -12), arm_r=(55 + 3 * sw, 45 + 4 * sw), front_r=stick)
    return ground() + b + body


def pose_platform(t, i, n):
    bob = -1.0 * ease(t)
    def case(h):
        return briefcase(h[0] - 13, h[1] + 1, 24, 16)
    body, hl, hr = person(bob=bob, tilt=-2, eyes="blink" if i == 6 else "open",
                          arm_l=(12, -110), arm_r=(34, -28), front_r=case)
    return ground() + body + compass(122, 40, 12, 360 * t)


def pose_cia(t, i, n):
    bob = -1.0 * ease(t)
    def held_paper(h):
        return doc(h[0] - 6, h[1] - 34, 30, 40, rot=6 + 2 * wave(t), head=PURPLE, lines=4, tags=PURPLE)
    tag_y = 3 * wave(t)
    tags = (f'<rect x="{f(124)}" y="{f(24+tag_y)}" width="16" height="8" rx="4" fill="#f3e8ff" stroke="{PURPLE}" stroke-width="1.6"/>'
            f'<rect x="128" y="{f(27+tag_y)}" width="8" height="2.2" rx="1.1" fill="{PURPLE}"/>')
    body, hl, hr = person(bob=bob, tilt=3, eyes="blink" if i == 6 else "open", look=(1.2, 0.6), brow=-0.3, mouth="calm",
                          arm_l=(8, -8), arm_r=(52 + 3 * wave(t), 62), front_r=held_paper)
    return ground() + body + tags


def pose_evaluator(t, i, n):
    bob = -0.8 * ease(t)
    ticks = min(3, int(t * 4))
    pop = 1.0 if t < 0.5 else 1.0 + 0.18 * math.sin((t - 0.5) * 2 * math.pi)
    def board_l(h):
        return clipboard(h[0] - 2, h[1] - 26, 24, 30, rot=4, ticks=ticks)
    def held_pen(h):
        return pen(h[0], h[1], -120 + 10 * wave(t * 2), 11)
    body, hl, hr = person(bob=bob, tilt=4, eyes="down" if i not in (5, 6) else ("happy" if i == 5 else "open"), mouth="calm" if i < 5 else "smile",
                          arm_l=(14, -118), arm_r=(16 + 6 * wave(t * 2), -110), front_l=board_l, front_r=held_pen)
    return ground() + body + check_badge(116, 38, 8 * pop)


def pose_feedback(t, i, n):
    bob = -1.0 * ease(t)
    s = 1.0 + 0.08 * ease(t)
    body, hl, hr = person(bob=bob, tilt=-3 + 3 * wave(t), eyes="happy" if i in (3, 4) else ("blink" if i == 6 else "open"),
                          mouth="talk" if i % 2 else "smile",
                          arm_l=(8, -8), arm_r=(34 + 6 * ease(t), 104 + 8 * ease(t)))
    return ground() + body + bubble(118, 38, s)


def pose_rubric(t, i, n):
    bob = -0.8 * ease(t)
    step = int(t * 8) % 8
    order = [(0, 0), (1, 1), (2, 0), (0, 1), (1, 0), (2, 1), (0, 2), (1, 2)]
    lit = {order[(step + k) % 8] for k in range(3)}
    body, hl, hr = person(bob=bob, tilt=4, eyes="blink" if i == 6 else "open", look=(1.4, -0.2),
                          arm_l=(8, -10), arm_r=(68 + 3 * wave(t), 42))
    return ground() + rubric_grid(106, 42, lit) + body


def pose_simulator(t, i, n):
    hop = -4 * max(0.0, math.sin(t * 2 * math.pi))
    def cup(h):
        return trophy(h[0], h[1] - 15, 1.05)
    conf = ""
    for k, (x, y, c) in enumerate([(96, 26, BLUE), (104, 14, GREEN), (24, 30, ORANGE), (30, 16, PURPLE), (118, 30, GOLD)]):
        dy = (t * 26 + k * 7) % 26
        conf += f'<rect x="{f(x)}" y="{f(y+dy)}" width="4" height="4" rx="1" fill="{c}" transform="rotate({f(40*k+200*t)} {f(x+2)} {f(y+dy+2)})" opacity="{f(1-dy/30)}"/>'
    body, hl, hr = person(bob=hop, tilt=-4, eyes="happy", mouth="open",
                          arm_l=(52, -30), arm_r=(150, 16), front_r=cup, spread=1.5)
    # drawn a little lower so the raised trophy stays inside the frame
    return f'<g transform="translate(0,12)">{ground(28 - abs(hop)) + conf + body}</g>'


def pose_explorer(t, i, n):
    bob = -1.0 * ease(t)
    body, hl, hr = person(bob=bob, tilt=4, eyes="blink" if i == 6 else "open", look=(1.4, -0.3), brow=0.6,
                          arm_l=(8, -10), arm_r=(64, 50 + 6 * wave(t)))
    return ground() + chart_card(102, 40, t) + body + coin(136, 30, 6.5, math.cos(t * 2 * math.pi))


def pose_archive(t, i, n):
    bob = -0.8 * ease(t)
    drop = ease(t)
    def held_folder(h):
        return folder(h[0] + 7, h[1] - 3 + 9 * drop, rot=-12 + 12 * drop)
    body, hl, hr = person(bob=bob, tilt=5, eyes="blink" if i == 6 else ("down" if drop > 0.6 else "open"), look=(1.4, 0.8),
                          arm_l=(10, -8), arm_r=(56 - 14 * drop, 28 + 6 * drop), front_r=held_folder)
    return ground() + archive_box(100, 99, lid=30 * (1 - drop)) + body + coin(132, 40, 5.5, math.cos(t * 2 * math.pi))


def pose_working(t, i, n):
    bob = -0.6 * ease(t)
    look_up = i in (6, 7)
    paper = (f'<g transform="rotate(-5 92 112)"><rect x="70" y="104" width="42" height="12" rx="1.6" fill="{PAPER}" stroke="{OUT}" stroke-width="1.8"/>'
             f'<rect x="75" y="107.4" width="{f(4+26*min(1,t*1.3))}" height="2.2" rx="1.1" fill="{BLAZER_HI}"/>'
             f'<rect x="75" y="111.4" width="20" height="2" rx="1" fill="{LINE}"/></g>')
    cup = (f'<path d="M124,100 L136,100 L135,113 Q130,115 125,113 Z" fill="#fff" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>'
           f'<path d="M136,103 Q141,104 139,109 Q138,111 135,110" fill="none" stroke="{OUT}" stroke-width="1.7"/>'
           f'<path d="M128,95 Q127,92 129,89 M132,95 Q131,92 133,89" fill="none" stroke="#9ca3af" stroke-width="1.3" stroke-linecap="round" opacity="{f(0.4+0.6*ease(t))}"/>')
    scribble = 3 * wave(t * 2.5)
    body, hl, hr = person(bob=bob, tilt=6 if not look_up else -2, eyes="open" if look_up else "down", mouth="smile" if look_up else "calm",
                          look=(1.0, 1.2) if not look_up else (0, 0),
                          arm_l=(20, -42), arm_r=(24 + scribble, -12 + scribble), legs_on=False)
    return body + desk() + paper + cup + _working_hands(hl, hr, scribble)


def _working_hands(hl, hr, scribble):
    # hands rest on the desk, drawn over the desk edge so they read clearly
    return hand(*hl) + pen(hr[0] - 1, hr[1] - 2, 112, 10) + hand(*hr)


# The desk must sit in front of the body but behind the hands: person() draws hands, then the desk covers them,
# so the working pose draws the hands a second time on top (see _working_hands).

# ---- more props ----------------------------------------------------------------------------
def bulb(x, y, on=1.0):
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(4+6*on)}" fill="{GOLD}" opacity="{f(0.12+0.2*on)}"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="5.2" fill="#fde68a" stroke="{OUT}" stroke-width="1.8"/>'
            f'<path d="M{f(x-1.6)},{f(y+0.6)} L{f(x)},{f(y-1.4)} L{f(x+1.6)},{f(y+0.6)}" fill="none" stroke="{GOLD_SH}" stroke-width="1.2"/>'
            f'<rect x="{f(x-2.6)}" y="{f(y+4.6)}" width="5.2" height="3.6" rx="0.9" fill="#9ca3af" stroke="{OUT}" stroke-width="1.3"/>')


def thought(x, y, step):
    dots = "".join(f'<circle cx="{f(x-6+k*6)}" cy="{f(y)}" r="1.8" fill="{OUT}" opacity="{1 if k <= step % 4 else 0.2}"/>' for k in range(3))
    return (f'<circle cx="{f(x-20)}" cy="{f(y+20)}" r="2.2" fill="#fff" stroke="{OUT}" stroke-width="1.4"/>'
            f'<circle cx="{f(x-14)}" cy="{f(y+12)}" r="3.4" fill="#fff" stroke="{OUT}" stroke-width="1.5"/>'
            f'<path d="M{f(x-13)},{f(y+3)} C{f(x-19)},{f(y+3)} {f(x-19)},{f(y-7)} {f(x-12)},{f(y-6)} C{f(x-11)},{f(y-12)} {f(x-2)},{f(y-12)} {f(x)},{f(y-8)} '
            f'C{f(x+4)},{f(y-13)} {f(x+13)},{f(y-10)} {f(x+12)},{f(y-4)} C{f(x+18)},{f(y-3)} {f(x+17)},{f(y+6)} {f(x+11)},{f(y+5)} '
            f'C{f(x+8)},{f(y+10)} {f(x-2)},{f(y+10)} {f(x-4)},{f(y+6)} C{f(x-7)},{f(y+9)} {f(x-13)},{f(y+8)} {f(x-13)},{f(y+3)} Z" '
            f'fill="#fff" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>' + dots)


def mug(x, y, tilt=0.0, steam=0.0):
    s = (f'<g transform="rotate({f(tilt)} {f(x)} {f(y)})">'
         f'<path d="M{f(x-6)},{f(y-7)} L{f(x+6)},{f(y-7)} L{f(x+5)},{f(y+6)} Q{f(x)},{f(y+8)} {f(x-5)},{f(y+6)} Z" fill="#fff" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>'
         f'<path d="M{f(x-6)},{f(y-2)} L{f(x+6)},{f(y-2)}" stroke="{BLUE}" stroke-width="2.4"/>'
         f'<path d="M{f(x+6)},{f(y-4)} Q{f(x+11)},{f(y-3)} {f(x+9)},{f(y+2)} Q{f(x+8)},{f(y+4)} {f(x+5)},{f(y+3)}" fill="none" stroke="{OUT}" stroke-width="1.7"/></g>')
    if steam > 0.05:
        s += (f'<path d="M{f(x-2)},{f(y-11)} Q{f(x-4)},{f(y-14)} {f(x-2)},{f(y-17)} M{f(x+2)},{f(y-11)} Q{f(x)},{f(y-14)} {f(x+2)},{f(y-17)}" '
              f'fill="none" stroke="#9ca3af" stroke-width="1.4" stroke-linecap="round" opacity="{f(steam)}"/>')
    return s


def clock(x, y, r, t):
    m = math.radians(360 * t)
    h = math.radians(30 * t + 60)
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r-2.5)}" fill="none" stroke="{GOLD}" stroke-width="1.4"/>'
            + "".join(f'<circle cx="{f(x+math.sin(math.radians(a))*(r-4.5))}" cy="{f(y-math.cos(math.radians(a))*(r-4.5))}" r="0.9" fill="{OUT}"/>' for a in (0, 90, 180, 270))
            + f'<path d="M{f(x)},{f(y)} L{f(x+math.sin(h)*(r*0.42))},{f(y-math.cos(h)*(r*0.42))} M{f(x)},{f(y)} L{f(x+math.sin(m)*(r*0.66))},{f(y-math.cos(m)*(r*0.66))}" stroke="{OUT}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="1.4" fill="{PINK}"/>')


def chalkboard(x, y, w, h, p):
    a = max(0.0, min(1.0, p * 1.6))
    plus = max(0.0, min(1.0, p * 1.6 - 0.9))
    return (f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="3" fill="#b7793f" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="{f(x+3.5)}" y="{f(y+3.5)}" width="{f(w-7)}" height="{f(h-7)}" rx="1.6" fill="#24563f"/>'
            f'<path d="M{f(x+10)},{f(y+h-9)} L{f(x+18)},{f(y+10)} L{f(x+26)},{f(y+h-9)} M{f(x+13)},{f(y+h-17)} L{f(x+23)},{f(y+h-17)}" pathLength="100" '
            f'stroke-dasharray="100" stroke-dashoffset="{f(100*(1-a))}" fill="none" stroke="#f8f5ec" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M{f(x+31)},{f(y+h/2)} L{f(x+43)},{f(y+h/2)} M{f(x+37)},{f(y+h/2-6)} L{f(x+37)},{f(y+h/2+6)}" pathLength="100" '
            f'stroke-dasharray="100" stroke-dashoffset="{f(100*(1-plus))}" fill="none" stroke="#fcd34d" stroke-width="2.8" stroke-linecap="round"/>'
            f'<rect x="{f(x+w-14)}" y="{f(y+h-2)}" width="9" height="3" rx="1" fill="#f8f5ec" stroke="{OUT}" stroke-width="1"/>')


def lectern():
    return (f'<path d="M24,96 L92,96 L88,103 L28,103 Z" fill="#c27838" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M31,103 L85,103 L81,145 L35,145 Z" fill="#a0652f" stroke="{OUT}" stroke-width="{SW}" stroke-linejoin="round"/>'
            f'<path d="M37,110 L79,110" stroke="#8a5528" stroke-width="1.4"/>'
            f'<circle cx="58" cy="124" r="7.5" fill="{GOLD}" stroke="{OUT}" stroke-width="1.8"/>'
            f'<circle cx="58" cy="124" r="4" fill="none" stroke="{GOLD_SH}" stroke-width="1.4"/>'
            f'<path d="M80,96 L84,84" stroke="{OUT}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<rect x="81" y="78" width="6" height="8" rx="3" fill="#4b5563" stroke="{OUT}" stroke-width="1.5" transform="rotate(18 84 82)"/>'
            f'<ellipse cx="58" cy="147" rx="34" ry="4" fill="{OUT}" opacity="0.13"/>')


def diploma(x0, x1, y):
    return (f'<rect x="{f(x0)}" y="{f(y-5)}" width="{f(x1-x0)}" height="10" rx="2" fill="{PAPER}" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<ellipse cx="{f(x0)}" cy="{f(y)}" rx="2.6" ry="5" fill="#efe6d3" stroke="{OUT}" stroke-width="1.6"/>'
            f'<ellipse cx="{f(x1)}" cy="{f(y)}" rx="2.6" ry="5" fill="#efe6d3" stroke="{OUT}" stroke-width="1.6"/>'
            f'<rect x="{f((x0+x1)/2-3)}" y="{f(y-5.4)}" width="6" height="10.8" fill="{PINK}" stroke="{OUT}" stroke-width="1.2"/>'
            f'<path d="M{f((x0+x1)/2-2)},{f(y+5)} L{f((x0+x1)/2-4)},{f(y+12)} M{f((x0+x1)/2+2)},{f(y+5)} L{f((x0+x1)/2+4)},{f(y+12)}" stroke="{PINK}" stroke-width="2.2" stroke-linecap="round"/>')


def globe(x, y, r, t):
    lines = ""
    for k in range(3):
        ph = (t + k / 3) % 1.0
        rx = r * abs(math.cos(ph * math.pi))
        lines += f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(max(rx, 0.6))}" ry="{f(r)}" fill="none" stroke="#1b6ef3" stroke-width="1.1" opacity="0.6"/>'
    land_x = x + r * 0.9 * math.cos(t * 2 * math.pi)
    vis = max(0.0, math.sin(t * 2 * math.pi))
    return (f'<path d="M{f(x-r-5)},{f(y)} A{f(r+5)},{f(r+5)} 0 0 0 {f(x)},{f(y+r+5)}" fill="none" stroke="{OUT}" stroke-width="2.4"/>'
            f'<path d="M{f(x)},{f(y+r+5)} L{f(x)},{f(y+r+11)}" stroke="{OUT}" stroke-width="2.6"/>'
            f'<rect x="{f(x-9)}" y="{f(y+r+10)}" width="18" height="4.5" rx="1.8" fill="#b7793f" stroke="{OUT}" stroke-width="1.7"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="#bfdbfe" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<ellipse cx="{f(land_x)}" cy="{f(y-3)}" rx="{f(1+5*vis)}" ry="6" fill="{GREEN}" opacity="{f(0.25+0.6*vis)}"/>'
            f'<ellipse cx="{f(x - (land_x - x) * 0.6)}" cy="{f(y+5)}" rx="{f(1+4*(1-vis))}" ry="4.5" fill="{GREEN}" opacity="{f(0.25+0.6*(1-vis))}"/>'
            + lines + f'<path d="M{f(x-r)},{f(y)} L{f(x+r)},{f(y)}" stroke="#1b6ef3" stroke-width="1.1" opacity="0.6"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="none" stroke="{OUT}" stroke-width="{SW}"/>')


def calculator(x, y, lit):
    keys = ""
    for r in range(3):
        for c in range(3):
            on = (r * 3 + c) == lit
            keys += f'<rect x="{f(x+3+c*6)}" y="{f(y+11+r*5.4)}" width="4.6" height="4" rx="1" fill="{GOLD if on else "#e5e7eb"}"/>'
    return (f'<rect x="{f(x)}" y="{f(y)}" width="22" height="29" rx="3" fill="#334155" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="{f(x+3)}" y="{f(y+3)}" width="16" height="6" rx="1.2" fill="#bbf7d0"/>'
            f'<rect x="{f(x+11)}" y="{f(y+5)}" width="6" height="2" rx="1" fill="#166534"/>' + keys)


def phone(x, y, rot=0.0):
    return (f'<g transform="rotate({f(rot)} {f(x+7)} {f(y+12)})"><rect x="{f(x)}" y="{f(y)}" width="14" height="24" rx="3" fill="#1f2937" stroke="{OUT}" stroke-width="1.9"/>'
            f'<rect x="{f(x+2)}" y="{f(y+3)}" width="10" height="16" rx="1.4" fill="#dbeafe"/>'
            f'<rect x="{f(x+3.5)}" y="{f(y+6)}" width="7" height="2" rx="1" fill="{BLUE}"/>'
            f'<rect x="{f(x+3.5)}" y="{f(y+10)}" width="5" height="2" rx="1" fill="#93c5fd"/></g>')


def notif(x, y, s, icon="heart"):
    inner = (f'<path d="M0,3.6 C-6,-0.6 -3.4,-6 0,-2.6 C3.4,-6 6,-0.6 0,3.6 Z" fill="{PINK}"/>' if icon == "heart"
             else f'<path d="M-4,0 L-1.2,3 L4.4,-3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
    bg = "#fff" if icon == "heart" else GREEN
    return (f'<g transform="translate({f(x)},{f(y)}) scale({f(s)})"><rect x="-11" y="-8" width="22" height="16" rx="8" fill="{bg}" stroke="{OUT}" stroke-width="{SW}"/>{inner}</g>')


def calendar(x, y, flip, day):
    grid = ""
    for r in range(3):
        for c in range(4):
            on = (r * 4 + c) == day
            grid += (f'<circle cx="{f(x+8+c*9)}" cy="{f(y+19+r*7.6)}" r="{3.2 if on else 1.5}" fill="{BLUE if on else "#cbd5e1"}"'
                     f'{" stroke=" + chr(34) + OUT + chr(34) + " stroke-width=" + chr(34) + "1.2" + chr(34) if on else ""}/>')
    page_h = 30 * (1 - flip)
    page = (f'<rect x="{f(x)}" y="{f(y+10)}" width="44" height="{f(max(page_h, 0.5))}" fill="#fffdf8" stroke="{OUT}" stroke-width="1.4" opacity="{f(0.95 if flip < 0.98 else 0)}"/>'
            if flip > 0.02 else "")
    return (f'<rect x="{f(x)}" y="{f(y)}" width="44" height="40" rx="3.5" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<path d="M{f(x)},{f(y+10)} L{f(x)},{f(y+3.5)} Q{f(x)},{f(y)} {f(x+3.5)},{f(y)} L{f(x+40.5)},{f(y)} Q{f(x+44)},{f(y)} {f(x+44)},{f(y+3.5)} L{f(x+44)},{f(y+10)} Z" fill="#dc2626" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<rect x="{f(x+10)}" y="{f(y-3.5)}" width="3" height="7" rx="1.5" fill="#9ca3af" stroke="{OUT}" stroke-width="1.1"/>'
            f'<rect x="{f(x+31)}" y="{f(y-3.5)}" width="3" height="7" rx="1.5" fill="#9ca3af" stroke="{OUT}" stroke-width="1.1"/>'
            + grid + page)


def pie(x, y, r, pop):
    slices = [(0, 140, BLUE), (140, 235, GOLD), (235, 360, GREEN)]
    out = ""
    for k, (a0, a1, col) in enumerate(slices):
        mid = math.radians((a0 + a1) / 2 - 90)
        off = pop * 4 if k == 0 else 0
        ox, oy = math.cos(mid) * off, math.sin(mid) * off
        p0 = (x + ox + r * math.cos(math.radians(a0 - 90)), y + oy + r * math.sin(math.radians(a0 - 90)))
        p1 = (x + ox + r * math.cos(math.radians(a1 - 90)), y + oy + r * math.sin(math.radians(a1 - 90)))
        large = 1 if a1 - a0 > 180 else 0
        out += (f'<path d="M{f(x+ox)},{f(y+oy)} L{f(p0[0])},{f(p0[1])} A{f(r)},{f(r)} 0 {large} 1 {f(p1[0])},{f(p1[1])} Z" '
                f'fill="{col}" stroke="{OUT}" stroke-width="1.9" stroke-linejoin="round"/>')
    return out


def paper_stack(cx, y, wob):
    out = ""
    for k in range(5):
        dx = (1.6 if k % 2 else -1.6) + wob * (k - 2) * 0.5
        out += (f'<rect x="{f(cx-19+dx)}" y="{f(y-k*3.2)}" width="38" height="13" rx="1.6" fill="{PAPER}" stroke="{OUT}" stroke-width="1.6" '
                f'transform="rotate({f(wob*(k-2)*0.6)} {f(cx)} {f(y-k*3.2+6)})"/>')
    out += f'<rect x="{f(cx-13)}" y="{f(y-12.8+4)}" width="20" height="2" rx="1" fill="{LINE}"/>'
    return out


def red_ticks(x, y, n):
    s = [f'<rect x="{f(x)}" y="{f(y)}" width="30" height="38" rx="3" fill="{PAPER}" stroke="{OUT}" stroke-width="{SW}"/>']
    for k in range(4):
        yy = y + 8 + k * 7.5
        s.append(f'<rect x="{f(x+4)}" y="{f(yy)}" width="15" height="2.4" rx="1.2" fill="{LINE}"/>')
        if k < n:
            s.append(f'<path d="M{f(x+21)},{f(yy+0.6)} L{f(x+23)},{f(yy+3)} L{f(x+27)},{f(yy-2)}" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    if n >= 4:
        s.append(f'<circle cx="{f(x+24)}" cy="{f(y+5)}" r="5.5" fill="none" stroke="#dc2626" stroke-width="1.6"/>'
                 f'<path d="M{f(x+21.6)},{f(y+5)} L{f(x+26.4)},{f(y+5)} M{f(x+24)},{f(y+2.6)} L{f(x+24)},{f(y+7.4)}" stroke="#dc2626" stroke-width="1.4"/>')
    return "".join(s)


def star_card(x, y, s):
    pts = []
    for k in range(10):
        rr = 7 if k % 2 == 0 else 3
        a = math.radians(-90 + k * 36)
        pts.append(f"{f(math.cos(a)*rr)},{f(math.sin(a)*rr)}")
    return (f'<g transform="translate({f(x)},{f(y)}) scale({f(s)})"><rect x="-15" y="-13" width="30" height="26" rx="4" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>'
            f'<polygon points="{" ".join(pts)}" fill="{GOLD}" stroke="{OUT}" stroke-width="1.3" stroke-linejoin="round"/></g>')


def thumb(h):
    return f'<rect x="{f(h[0]-2.3)}" y="{f(h[1]-11)}" width="4.6" height="10" rx="2.3" fill="{SKIN}" stroke="{OUT}" stroke-width="1.7"/>'


def finger_up(h):
    return f'<rect x="{f(h[0]-1.9)}" y="{f(h[1]-10)}" width="3.8" height="9" rx="1.9" fill="{SKIN}" stroke="{OUT}" stroke-width="1.6"/>'


def blink(i, at=6):
    return "blink" if i == at else "open"


def lerp(a, b, k):
    return a + (b - a) * k


# ---- more poses ------------------------------------------------------------------------------
def pose_wave(t, i, n):
    w = wave(t * 2)
    body, hl, hr = person(bob=-1.0 * ease(t), tilt=-3 + 2 * w, eyes="happy" if i in (2, 3) else blink(i), mouth="open" if i in (1, 2, 3) else "smile",
                          arm_l=(8, -8), arm_r=("T", 96 + 6 * w, 46, "down"))
    return ground() + body + sparkle(110, 30, 3 + 1.5 * ease(t * 2), op=0.8)


def pose_thumbsup(t, i, n):
    p = ease(t)
    body, hl, hr = person(bob=-1.2 * p, tilt=3 * wave(t), eyes="happy" if i in (3, 4) else blink(i),
                          arm_l=(8, -8), arm_r=("T", 92, 76 - 3 * p, "down"), front_r=thumb)
    return ground() + body + sparkle(104, 54, 2.5 + 2.5 * p, op=0.5 + 0.5 * p) + sparkle(114, 70, 2 + 2 * (1 - p), op=0.7)


def pose_thinking(t, i, n):
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5 + 2 * wave(t), eyes=blink(i, 5), mouth="calm", look=(1.4, -1.4), brow=1.0,
                          arm_l=("T", 66, 100, "down"), arm_r=("T", 63, 64, "down"))
    return ground() + body + thought(112, 34, i // 2)


def pose_reading(t, i, n):
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5, eyes="down", mouth="calm" if i < 5 else "smile", look=(0.6, 1.4),
                          arm_l=("T", 44, 94, "down"), arm_r=("T", 72, 94, "down"))
    return ground() + body + open_book(58, 82, 34, flap=ease(t)) + hand(*hl) + hand(*hr)


def pose_coffee(t, i, n):
    k = ease(t)
    hx, hy = lerp(86, 69, k), lerp(98, 66, k)
    def cup(h):
        return mug(h[0] + 2, h[1] - 4, tilt=-26 * k, steam=1 - k)
    body, hl, hr = person(bob=-0.8 * k, tilt=-4 * k, eyes="happy" if k > 0.7 else blink(i, 1), mouth="calm" if k > 0.6 else "smile",
                          arm_l=(8, -8), arm_r=("T", hx, hy, "down"), front_r=cup)
    return ground() + body


def pose_glasses(t, i, n):
    k = ease(t)
    body, hl, hr = person(bob=-0.6 * k, tilt=2 * k, eyes="open", brow=1.4 * k, mouth="smile",
                          arm_l=(8, -8), arm_r=("T", lerp(88, 72, k), lerp(98, 40, k), "down"))
    return ground() + body + sparkle(92, 26, 1 + 3.5 * k, op=k)


def pose_tablet(t, i, n):
    tap = ease(t * 2)
    def tab(h):
        return (f'<g transform="rotate(-8 {f(h[0]+8)} {f(h[1]-12)})"><rect x="{f(h[0]-6)}" y="{f(h[1]-26)}" width="28" height="22" rx="3" fill="#1f2937" stroke="{OUT}" stroke-width="{SW}"/>'
                f'<rect x="{f(h[0]-3.5)}" y="{f(h[1]-23.5)}" width="23" height="17" rx="1.5" fill="#dbeafe"/>'
                f'<rect x="{f(h[0]-1)}" y="{f(h[1]-20)}" width="10" height="2.4" rx="1.2" fill="{BLUE}"/>'
                f'<rect x="{f(h[0]-1)}" y="{f(h[1]-15.5)}" width="16" height="2" rx="1" fill="#93c5fd"/>'
                f'<rect x="{f(h[0]-1)}" y="{f(h[1]-11.5)}" width="{f(6+8*tap)}" height="2" rx="1" fill="{GREEN}"/></g>')
    body, hl, hr = person(bob=-0.6 * ease(t), tilt=5, eyes="down" if i != 6 else "open", look=(0.8, 1.2), mouth="smile",
                          arm_l=("T", 50, 100, "down"), arm_r=("T", 66, 88 - 3 * tap, "down"), front_l=tab)
    return ground() + body


def pose_watch(t, i, n):
    def watch(h):
        return f'<circle cx="{f(h[0]-5)}" cy="{f(h[1]+1)}" r="3.2" fill="{GOLD}" stroke="{OUT}" stroke-width="1.4"/>'
    body, hl, hr = person(bob=-0.6 * ease(t), tilt=-5, eyes="open", look=(-1.0, 1.2), brow=0.6 * ease(t), mouth="calm",
                          arm_l=("T", 66, 82, "down"), arm_r=(8, -8))
    return ground() + body + watch(hl) + clock(112, 44, 14, t) + sparkle(130, 26, 2 + 2 * ease(t), op=0.8)


def pose_chalkboard(t, i, n):
    p = min(1.0, t * 1.25)
    hx = 106 + 30 * min(1.0, p * 1.1)
    hy = 62 + 4 * wave(t * 3)
    body, hl, hr = person(bob=-0.5 * ease(t), tilt=6, eyes="open", look=(1.5, -0.2), mouth="calm",
                          arm_l=(8, -8), arm_r=("T", hx, hy, "out"))
    chalk = f'<rect x="{f(hr[0]-1)}" y="{f(hr[1]-6)}" width="2.6" height="6" rx="1" fill="#f8f5ec" stroke="{OUT}" stroke-width="0.9"/>'
    return ground() + chalkboard(98, 34, 54, 46, p) + body + chalk + hand(*hr)


def pose_lectern(t, i, n):
    talk = i % 3 != 0
    body, hl, hr = person(bob=-0.6 * ease(t), tilt=-3 + 5 * wave(t), eyes=blink(i), mouth="talk" if talk else "smile", look=(0.4 * wave(t), 0),
                          arm_l=("T", 38, 96, "down"), arm_r=("T", 78 + 6 * ease(t), 94 - 10 * ease(t), "down"), legs_on=False)
    return body + lectern() + hand(*hl) + hand(*hr)


def pose_laughing(t, i, n):
    b = -2.2 * abs(math.sin(t * 4 * math.pi))
    marks = "".join(f'<path d="M{f(84+k*5)},{f(26-k*3)} l3,-4" stroke="{OUT}" stroke-width="1.6" stroke-linecap="round" opacity="{f(0.3+0.7*ease(t*2+k*0.2))}"/>' for k in range(3))
    body, hl, hr = person(bob=b, tilt=-4 + 3 * wave(t * 2), eyes="happy", mouth="open",
                          arm_l=(14, -6), arm_r=("T", 66, 100, "down"))
    return ground() + body + marks


def pose_idea(t, i, n):
    on = ease(t)
    body, hl, hr = person(bob=-1.2 * on, tilt=-3, eyes="open" if i not in (3, 4) else "happy", mouth="open" if i in (3, 4) else "smile", brow=1.2 * on,
                          arm_l=(8, -8), arm_r=("T", 86, 54, "down"), front_r=finger_up)
    return ground() + body + bulb(98, 24, on) + sparkle(114, 20, 1.5 + 2.5 * on, op=on) + sparkle(84, 14, 1 + 2 * on, op=on)


def pose_diploma(t, i, n):
    lift = 3 * ease(t)
    body, hl, hr = person(bob=-1.0 * ease(t), tilt=2 * wave(t), eyes="happy" if i in (2, 3, 4) else blink(i), mouth="smile",
                          arm_l=("T", 42, 90 - lift, "down"), arm_r=("T", 76, 90 - lift, "down"))
    return ground() + body + diploma(39, 79, 90 - lift) + hand(*hl) + hand(*hr) + sparkle(96, 60, 2 + 2 * ease(t), op=0.9) + sparkle(22, 58, 2 + 2 * ease(t + 0.5), op=0.9)


def pose_globe(t, i, n):
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5, eyes=blink(i), look=(1.5, 0.2), mouth="smile",
                          arm_l=(8, -8), arm_r=("T", 104, 76, "down"))
    return ground() + globe(123, 80, 17, t) + body


def pose_calculator(t, i, n):
    tap = abs(math.sin(t * 4 * math.pi))
    def calc(h):
        return calculator(h[0] - 9, h[1] - 28, int(t * 8) % 9)
    body, hl, hr = person(bob=-0.5 * ease(t), tilt=5, eyes="down", look=(0.4, 1.4), mouth="calm" if i < 6 else "smile",
                          arm_l=("T", 50, 100, "down"), arm_r=("T", 62, 86 + 3 * tap, "down"), front_l=calc)
    eq = (f'<g opacity="{f(ease(t))}"><circle cx="104" cy="44" r="10" fill="#fff" stroke="{OUT}" stroke-width="{SW}"/>'
          f'<path d="M99,41 L109,41 M99,47 L109,47" stroke="{GREEN}" stroke-width="2.4" stroke-linecap="round"/></g>')
    return ground() + body + eq


def pose_phone(t, i, n):
    pop = 0.6 + 0.5 * ease(t)
    def ph(h):
        return phone(h[0] - 7, h[1] - 22, rot=-8)
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5, eyes="happy" if i in (4, 5) else "open", look=(1.4, 0.6), mouth="smile",
                          arm_l=(8, -8), arm_r=("T", 86, 74, "down"), front_r=ph)
    return ground() + body + notif(110, 40, pop, "heart" if i < 4 else "check")


def pose_calendar(t, i, n):
    flip = min(1.0, max(0.0, (t - 0.25) * 2))
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5, eyes=blink(i), look=(1.5, -0.3), mouth="smile",
                          arm_l=(8, -8), arm_r=("T", 100, 72, "down"), front_r=finger_up)
    return ground() + calendar(102, 38, flip, 5 if t < 0.5 else 6) + body


def pose_piechart(t, i, n):
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=5, eyes=blink(i), look=(1.5, -0.4), mouth="smile",
                          arm_l=(8, -8), arm_r=("T", 100, 74, "down"))
    return ground() + pie(126, 56, 18, ease(t)) + body


def pose_papers(t, i, n):
    wob = wave(t)
    body, hl, hr = person(bob=-1.4 * abs(math.sin(t * 2 * math.pi)), tilt=2 * wob, eyes="happy" if i in (3, 4) else blink(i), mouth="smile",
                          arm_l=("T", 40, 98, "down"), arm_r=("T", 76, 98, "down"))
    return ground() + body + paper_stack(58, 92, wob) + hand(*hl) + hand(*hr)


def pose_redpen(t, i, n):
    ticks = min(4, int(t * 5))
    def red_pen(h):
        a = math.radians(-120)
        return (f'<path d="M{f(h[0])},{f(h[1])} l{f(math.cos(a)*11)},{f(math.sin(a)*11)}" stroke="{OUT}" stroke-width="4.4" stroke-linecap="round"/>'
                f'<path d="M{f(h[0])},{f(h[1])} l{f(math.cos(a)*11)},{f(math.sin(a)*11)}" stroke="#dc2626" stroke-width="2.2" stroke-linecap="round"/>')
    body, hl, hr = person(bob=-0.6 * ease(t), tilt=5, eyes="down", look=(1.2, 1.2), mouth="calm" if ticks < 4 else "smile",
                          arm_l=(8, -8), arm_r=("T", 96 + 4 * wave(t * 3), 84 + 6 * min(1, t * 1.3), "down"), front_r=red_pen)
    return ground() + red_ticks(98, 52, ticks) + body


def pose_clapping(t, i, n):
    gap = 2 + 7 * abs(math.cos(t * 4 * math.pi))
    conf = ""
    for k, (x, y, c) in enumerate([(96, 26, BLUE), (104, 14, GREEN), (22, 30, ORANGE), (30, 16, PURPLE), (116, 34, GOLD)]):
        dy = (t * 26 + k * 7) % 26
        conf += f'<rect x="{f(x)}" y="{f(y+dy)}" width="4" height="4" rx="1" fill="{c}" transform="rotate({f(40*k+200*t)} {f(x+2)} {f(y+dy+2)})" opacity="{f(1-dy/30)}"/>'
    clap = (f'<path d="M50,72 l-4,-4 M58,68 l0,-5 M66,72 l4,-4" stroke="{GOLD_SH}" stroke-width="1.8" stroke-linecap="round"/>' if gap < 4 else "")
    body, hl, hr = person(bob=-1.2 * ease(t * 2), tilt=-2, eyes="happy", mouth="open",
                          arm_l=("T", 58 - gap, 84, "down"), arm_r=("T", 58 + gap, 84, "down"))
    return ground() + conf + body + clap


def pose_present(t, i, n):
    s = 0.92 + 0.12 * ease(t)
    body, hl, hr = person(bob=-0.8 * ease(t), tilt=4, eyes=blink(i), look=(1.4, 0), mouth="talk" if i % 4 in (1, 2) else "smile",
                          arm_l=(8, -8), arm_r=("T", 98, 80 - 4 * ease(t), "down"))
    return ground() + body + star_card(124, 58, s) + sparkle(142, 38, 2 + 2 * ease(t), op=0.9)


def pose_namaste(t, i, n):
    k = ease(t)
    body, hl, hr = person(bob=1.2 * k, tilt=0, eyes="happy" if k > 0.5 else "open", mouth="smile",
                          arm_l=("T", 55, 84, "down"), arm_r=("T", 61, 84, "down"))
    palms = (f'<path d="M58,{f(70)} C53,{f(74)} 53,{f(84)} 58,{f(88)} C63,{f(84)} 63,{f(74)} 58,{f(70)} Z" fill="{SKIN}" stroke="{OUT}" stroke-width="1.9"/>'
             f'<path d="M58,71 L58,87" stroke="{SKIN_SH}" stroke-width="1.2"/>')
    return ground() + body.replace(hand(*hl), "").replace(hand(*hr), "") + _ty_wrap(palms, 1.2 * k) + sparkle(84, 40, 1 + 2.5 * k, op=k) + sparkle(32, 44, 1 + 2.5 * k, op=k)


def _ty_wrap(svg, dy):
    return f'<g{_ty(dy)}>{svg}</g>'


EXTRA_ROWS = [pose_wave, pose_thumbsup, pose_thinking, pose_reading, pose_coffee, pose_glasses, pose_tablet, pose_watch,
              pose_chalkboard, pose_lectern, pose_laughing, pose_idea, pose_diploma, pose_globe, pose_calculator, pose_phone,
              pose_calendar, pose_piechart, pose_papers, pose_redpen, pose_clapping, pose_present, pose_namaste]
EXTRA_NAMES = ["wave", "thumbsup", "thinking", "reading", "coffee", "glasses", "tablet", "watch",
               "chalkboard", "lectern", "laughing", "idea", "diploma", "globe", "calculator", "phone",
               "calendar", "piechart", "papers", "redpen", "clapping", "present", "namaste"]


TOOL_ROWS = [pose_syllabus, pose_references, pose_classpack, pose_ppt, pose_platform, pose_cia,
             pose_evaluator, pose_feedback, pose_rubric, pose_simulator, pose_explorer, pose_archive]
TOOL_NAMES = ["syllabus", "references", "classpack", "ppt", "platform", "cia",
              "evaluator", "feedback", "rubric", "simulator", "explorer", "archive"]
# cast sheet = the 12 tool poses (rows 0-11, unchanged) followed by the extra poses (rows 12+)
CAST_ROWS = TOOL_ROWS + EXTRA_ROWS
CAST_NAMES = TOOL_NAMES + EXTRA_NAMES
SCENE_ROWS = [pose_syllabus, pose_ppt, pose_evaluator, pose_simulator]   # plan, prepare, assess, in class


# ---- sheets --------------------------------------------------------------------------------
# Nothing may be cut off: every pose is measured across all of its frames, then scaled and placed so the
# whole drawing (head, hands, props, feet, plus the outline width) sits inside the cell with a margin.
# One scale is shared by the idle, cast and scenes sheets so he stays the same size between poses.
MARGIN = 5.0         # clear space inside each 160 cell
STROKE_PAD = 5.5     # half the widest outline (the arms), which getBBox does not include
MAX_SCALE = 1.12
FIT_FILE = Path(__file__).with_name("fit.json")
PFIT_FILE = Path(__file__).with_name("fit_portrait.json")

FADE_DEFS = ('<linearGradient id="psFade" x1="0" y1="0" x2="0" y2="1">'
             '<stop offset="0" stop-color="#fff"/><stop offset="0.84" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
             '</linearGradient><mask id="psCrop" maskUnits="userSpaceOnUse" x="0" y="0" width="160" height="160">'
             '<rect width="160" height="160" fill="url(#psFade)"/></mask>')

# Optional knees-up "portrait" framing (crops the legs with a fade). Kept for reuse; not used by default
# because it can cut the head or props in jumping and reaching poses. Archived output: static/sprites/archive/professor-portrait/
PORTRAIT_ZOOM = {"cast": (1.28, 111.7, 39), "idle": (1.38, 66, 32.5)}


# Waist-up "portrait" sheets for short or small slots (tool headers, home tool cards, phone banners).
# Everything above the cut line is measured from a real render (strokes included) and must fit; below the
# line he is hidden by a small desk edge. Same rows and frames as the full sheets, so CSS can swap one for the other.
PORTRAIT_CUT = 114      # the waist (the legs start at y 106)
PORTRAIT_TOP = 5        # clear space above the highest point
PORTRAIT_SIDE = 4
PORTRAIT_MAX = 1.46     # most poses reach this; very wide poses get the largest scale that still fits
DESK_Y = 150.5          # he stands behind a small desk edge, which hides the cut


def measure_pixels(groups, cut):
    """Pixel-exact extents of each row above y = cut: {name: [[x0, y0, x1] per row]} in drawing units."""
    import io
    from PIL import Image
    from playwright.sync_api import sync_playwright
    pad, cell = 60, 280
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, rows in groups.items():
            cols = len(rows[0])
            w, h = cols * cell, len(rows) * cell
            parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">', shared_defs()]
            for r, row in enumerate(rows):
                for c, svg in enumerate(row):
                    parts.append(f'<g transform="translate({c*cell+pad},{r*cell+pad})">{svg}</g>')
            parts.append("</svg>")
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.set_content('<body style="margin:0;background:transparent">' + "".join(parts) + "</body>")
            im = Image.open(io.BytesIO(pg.screenshot(omit_background=True, full_page=True))).convert("RGBA")
            pg.close()
            alpha = im.getchannel("A").point(lambda v: 255 if v > 10 else 0)
            out = []
            for r in range(len(rows)):
                x0 = y0 = 1e9
                x1 = -1e9
                for c in range(cols):
                    box = alpha.crop((c*cell, r*cell, (c+1)*cell, r*cell + pad + cut)).getbbox()
                    if box:
                        x0, y0, x1 = min(x0, box[0]-pad), min(y0, box[1]-pad), max(x1, box[2]-pad)
                out.append([x0, y0, x1])
            res[name] = out
        b.close()
    return res


def portrait_placements(boxes):
    """Each row as large as it fits (up to PORTRAIT_MAX); body centred unless a prop needs room."""
    out = {}
    for name, rows in boxes.items():
        out[name] = []
        for x0, y0, x1 in rows:
            scale = min(PORTRAIT_MAX, (CELL - PORTRAIT_TOP) / (PORTRAIT_CUT - y0), (CELL - 2 * PORTRAIT_SIDE) / (x1 - x0))
            tx = CELL / 2 - scale * CX
            tx = min(tx, PORTRAIT_SIDE - scale * x0)                 # keep the left edge in
            tx = max(tx, CELL - PORTRAIT_SIDE - scale * x1)          # keep the right edge in
            ty = CELL - scale * PORTRAIT_CUT
            out[name].append((scale, tx, ty))
    return out


def portrait_sheet(grid, places):
    rows, cols = len(grid), len(grid[0])
    w, h = cols * CELL, rows * CELL
    desk = (f'<g id="pDesk"><rect x="3" y="{DESK_Y}" width="154" height="7.6" rx="3.4" fill="#c27838" stroke="{OUT}" stroke-width="2.2"/>'
            f'<path d="M10,{DESK_Y + 2.6} L128,{DESK_Y + 2.6}" stroke="#e0a063" stroke-width="1.5" stroke-linecap="round"/></g>')
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           shared_defs().replace("</defs>", desk + "</defs>")]
    for r, row in enumerate(grid):
        sc, tx, ty = places[r]
        for c, svg in enumerate(row):
            out.append(f'<svg x="{c*CELL}" y="{r*CELL}" width="{CELL}" height="{DESK_Y + 4}" viewBox="0 0 {CELL} {DESK_Y + 4}" overflow="hidden">'
                       f'<g transform="translate({f(tx)},{f(ty)}) scale({sc:.4f})">{svg}</g></svg>'
                       f'<use href="#pDesk" x="{c*CELL}" y="{r*CELL}"/>')
    out.append("</svg>")
    return "".join(out)


def frames(rows, cols):
    return [[pose(c / cols, c, cols) for c in range(cols)] for pose in rows]


def measure(groups):
    """groups: {name: [[frame svg, ...] per row]} -> {name: [[x0, y0, x1, y1] per row]} using a real browser."""
    from playwright.sync_api import sync_playwright
    body = []
    for name, rows in groups.items():
        for r, row in enumerate(rows):
            for c, svg in enumerate(row):
                body.append(f'<g id="m-{name}-{r}-{c}">{svg}</g>')
    doc = (f'<html><body><svg xmlns="http://www.w3.org/2000/svg" width="400" height="400">{shared_defs()}{"".join(body)}</svg></body></html>')
    js = """(groups) => { const out = {}; for (const [name, rows] of Object.entries(groups)) { out[name] = [];
      for (let r = 0; r < rows; r++) { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
        for (let c = 0; ; c++) { const g = document.getElementById(`m-${name}-${r}-${c}`); if (!g) break;
          const b = g.getBBox(); x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height); }
        out[name].push([x0, y0, x1, y1]); } } return out; }"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(doc)
        res = pg.evaluate(js, {k: len(v) for k, v in groups.items()})
        b.close()
    return res


def placements(boxes, names):
    """One shared scale for the sheets in names; each row centred across and standing on the same floor."""
    avail = CELL - 2 * MARGIN
    scale = MAX_SCALE
    for n in names:
        for x0, y0, x1, y1 in boxes[n]:
            scale = min(scale, avail / (x1 - x0 + 2 * STROKE_PAD), avail / (y1 - y0 + 2 * STROKE_PAD))
    out = {}
    for n in names:
        out[n] = []
        for x0, y0, x1, y1 in boxes[n]:
            tx = CELL / 2 - scale * (x0 + x1) / 2
            ty = CELL - MARGIN - scale * (y1 + STROKE_PAD)
            out[n].append((scale, tx, ty))
    return out


def frame(x, y, content, place=None, zoom=None):
    inner = content
    if place:
        sc, tx, ty = place
        inner = f'<g transform="translate({f(tx)},{f(ty)}) scale({sc:.4f})">{inner}</g>'
    if zoom:
        z, px, py = zoom
        inner = (f'<g mask="url(#psCrop)"><g transform="translate({f(px*(1-z))},{f(py*(1-z))}) scale({f(z)})">'
                 f'{inner}</g></g>')
    return (f'<svg x="{x}" y="{y}" width="{CELL}" height="{CELL}" viewBox="0 0 {CELL} {CELL}" overflow="hidden">'
            f'{inner}</svg>')


def sheet(grid, places=None, zoom=None):
    rows, cols = len(grid), len(grid[0])
    w, h = cols * CELL, rows * CELL
    defs = shared_defs()
    if zoom:
        defs = defs.replace("</defs>", FADE_DEFS + "</defs>")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">', defs]
    for r, row in enumerate(grid):
        for c, svg in enumerate(row):
            out.append(frame(c * CELL, r * CELL, svg, places[r] if places else None, zoom))
    out.append("</svg>")
    return "".join(out)


def archive_existing(root: Path, names):
    """Never lose a generated sheet: copy the current files to archive/<timestamp>/ before overwriting."""
    import shutil
    import time
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = root / "archive" / stamp
    for n in names:
        src = root / n
        if src.exists():
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / n)
    return dest


def main():
    import json
    import sys
    root = Path(__file__).resolve().parents[2] / "static" / "sprites"
    grids = {
        "idle": frames([pose_idle], 12),
        "cast": frames(CAST_ROWS, 8),
        "scenes": frames(SCENE_ROWS, 8),
        "working": frames([pose_working], 10),
    }
    if "--portrait" in sys.argv:
        built = {"idle": sheet(grids["idle"], zoom=PORTRAIT_ZOOM["idle"]),
                 "cast": sheet(grids["cast"], zoom=PORTRAIT_ZOOM["cast"]),
                 "scenes": sheet(grids["scenes"], zoom=PORTRAIT_ZOOM["cast"]),
                 "working": sheet(grids["working"])}
    else:
        try:
            boxes = measure(grids)
            FIT_FILE.write_text(json.dumps(boxes, indent=1), encoding="utf-8")
        except ImportError:
            print("playwright not installed: using the saved measurements in fit.json")
            boxes = json.loads(FIT_FILE.read_text(encoding="utf-8"))
        pl = placements(boxes, ["idle", "cast", "scenes"])
        pl.update(placements(boxes, ["working"]))
        built = {k: sheet(grids[k], pl[k]) for k in grids}
        pgrids = {"idle": grids["idle"], "cast": grids["cast"], "working": grids["working"]}
        try:
            pboxes = measure_pixels(pgrids, PORTRAIT_CUT)
            PFIT_FILE.write_text(json.dumps(pboxes, indent=1), encoding="utf-8")
        except ImportError:
            pboxes = json.loads(PFIT_FILE.read_text(encoding="utf-8"))
        ppl = portrait_placements(pboxes)
        sc = sorted(p[0] for p in ppl["cast"])
        print(f"portrait scales {sc[0]:.2f}-{sc[-1]:.2f} (median {sc[len(sc)//2]:.2f})")
        for k in pgrids:
            built[f"{k}_portrait"] = portrait_sheet(pgrids[k], ppl[k])
    files = {k: f"prof_sterling_{k}_sprite.svg" for k in built}
    kept = archive_existing(root, files.values())
    for k, svg in built.items():
        (root / files[k]).write_text(svg, encoding="utf-8")
        print(f"{files[k]}: {len(svg)//1024} KB")
    print(f"previous sheets kept in {kept}")
    print(f"cast rows ({len(CAST_NAMES)}):", ", ".join(f"{i}={n}" for i, n in enumerate(CAST_NAMES)))


if __name__ == "__main__":
    main()
