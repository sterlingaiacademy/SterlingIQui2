"""Draw the app's work animations: one per tool, showing what that tool does.

    python3 tools/scenes/build_scenes.py      # writes static/scenes/*.svg and static/scenes/scenes.css

Each file is a 240 x 180 SVG that animates itself and loops. The end of a file's URL picks a version:
  cia.svg  |  cia.svg#still (finished, no movement)  |  cia.svg#dark  |  cia.svg#dark-still
scenes.css turns these into variables (--scene-cia, --scene-cia-still) that follow light or dark mode and
the reduced-motion setting, so pages only ever use the variables.

Every shape is written in its finished state; a class from anim() says when it arrives in the loop.
"""
from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "static" / "scenes"
VERSION = "2026121702"      # change when a drawing changes, so browsers fetch it again
W, H = 240, 180

# accent, soft tint: light then dark
PLAN = ("#ea580c", "#ffe8d9", "#fb8b4b", "#4a2d1c")
PREPARE = ("#1b6ef3", "#dfeaff", "#6aa5ff", "#22365a")
ASSESS = ("#9333ea", "#f0e2fe", "#b983f7", "#3b2a55")
INCLASS = ("#16a34a", "#daf5e3", "#45c877", "#1d4230")
WORK = ("#d97706", "#fdecc8", "#f0a43a", "#473513")
QUIET = ("#8c96ab", "#eef0f4", "#8a94a8", "#2c3648")

LIGHT = {"paper": "#ffffff", "edge": "#ddd4c5", "lip": "#d3c9b8", "bar": "#e6dfd2", "ink": "#33405a", "mute": "#a9b0be",
         "ok": "#16a34a", "warn": "#e08a00", "on": "#ffffff"}
DARK = {"paper": "#263047", "edge": "#465371", "lip": "#121927", "bar": "#42506c", "ink": "#d5dcec", "mute": "#7f8ba3",
        "ok": "#45c877", "warn": "#f0a43a", "on": "#ffffff"}

# The "Question Paper" look (html.paper): every tool in the shield's navy, with gold for ticks and highlights.
INK_ACCENT = ("#1d3f78", "#dfe7f3", "#9dbbec", "#27406b")
INK_LIGHT = {**LIGHT, "edge": "#c6d0df", "lip": "#d3dbe7", "bar": "#dce3ed", "ink": "#12264a", "mute": "#93a0b6", "ok": "#b07d1e", "warn": "#b07d1e"}
INK_DARK = {**DARK, "paper": "#1b2c4c", "edge": "#41587f", "lip": "#0b1629", "bar": "#3a4f74", "ink": "#e4ebf7", "mute": "#8497b8",
            "ok": "#e0b65c", "warn": "#e0b65c", "on": "#12264a"}


class Scene:
    def __init__(self, accent, seconds=9.0, once=False):
        self.accent, self.seconds, self.once = accent, seconds, once
        self.body, self.css, self.n = [], [], 0

    def add(self, *parts):
        self.body += parts

    def keys(self, frames, timing="cubic-bezier(.3,.7,.25,1)", extra=""):
        """frames: {percent: css}. Returns a class name."""
        self.n += 1
        name = f"a{self.n}"
        rows = "".join(f"{p:g}%{{{css}}}" for p, css in sorted(frames.items()))
        loop = "1 both" if self.once else "infinite both"
        self.css.append(f"@keyframes {name}{{{rows}}}.{name}{{animation:{name} {self.seconds:g}s {timing} {loop};{extra}}}")
        return name

    def anim(self, kind, start, end, dx=0, dy=0):
        """The shape arrives between start and end (percent of the loop), stays, and clears just before the loop ends."""
        hidden, shown, extra = {
            "x": ("transform:scaleX(0)", "transform:scaleX(1)", "transform-box:fill-box;transform-origin:0 50%"),
            "y": ("transform:scaleY(0)", "transform:scaleY(1)", "transform-box:fill-box;transform-origin:50% 100%"),
            "draw": ("stroke-dashoffset:1", "stroke-dashoffset:0", "stroke-dasharray:1"),
            "pop": ("transform:scale(.6)", "transform:scale(1)", "transform-box:fill-box;transform-origin:50% 50%"),
            "fade": ("", "", ""),
            "from": (f"transform:translate({dx}px,{dy}px)", "transform:translate(0,0)", ""),
        }[kind]
        sep = ";" if hidden else ""
        solid = kind in ("x", "y")      # these are invisible at zero size, so they need no fade in
        off = "opacity:1" if solid else "opacity:0"
        frames = {0: f"{hidden}{sep}{off}", start: f"{hidden}{sep}{off}"}
        if kind == "draw":
            frames[start + 0.2] = f"{hidden}{sep}opacity:1"
        frames[end] = f"{shown}{sep}opacity:1"
        if self.once:
            frames[100] = frames[end]
        else:
            frames[94] = f"{shown}{sep}opacity:1"
            frames[97.5] = f"{shown}{sep}opacity:0"
            frames[100] = f"{hidden}{sep}opacity:0"
        return self.keys(frames, extra=extra)

    def svg(self, ink=False):
        a, soft, da, dsoft = INK_ACCENT if ink else self.accent
        light = "".join(f"--{k}:{v};" for k, v in {**(INK_LIGHT if ink else LIGHT), "a": a, "soft": soft}.items())
        dark = "".join(f"--{k}:{v};" for k, v in {**(INK_DARK if ink else DARK), "a": da, "soft": dsoft}.items())
        still = "#still:target~.art *,#dark-still:target~.art *{animation:none!important}"
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>'
                f".art{{{light}}}#dark:target~.art,#dark-still:target~.art{{{dark}}}"
                ".l{fill:none;stroke-linecap:round;stroke-linejoin:round}text{font-family:system-ui,'Segoe UI',Roboto,sans-serif;font-weight:700}"
                + "".join(self.css) + still + "@media (prefers-reduced-motion:reduce){.art *{animation:none!important}}"
                '</style><g id="dark"/><g id="still"/><g id="dark-still"/><g class="art">' + "".join(self.body) + "</g></svg>\n")


# ---- shapes ----
def cls(*names):
    names = [n for n in names if n]
    return f' class="{" ".join(names)}"' if names else ""


def g(inner, c="", at=None):
    pos = f' transform="translate({at[0]} {at[1]})"' if at else ""
    return f"<g{cls(c)}{pos}>{''.join(inner) if isinstance(inner, (list, tuple)) else inner}</g>"


def box(x, y, w, h, r=4, fill="--bar", c="", extra=""):
    return f'<rect{cls(c)} x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" style="fill:var({fill})" {extra}/>'


def bar(x, y, w, h=4.5, fill="--bar", c=""):
    return box(x, y, w, h, h / 2, fill, c)


def sheet(x, y, w, h, r=8):
    """A piece of paper with the raised lower edge the app's cards have."""
    return (box(x, y + 3.5, w, h, r, "--lip") +
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" style="fill:var(--paper);stroke:var(--edge);stroke-width:1.5"/>')


def line(d, stroke="--a", width=2.5, c="", extra=""):
    return f'<path{cls("l", c)} d="{d}" pathLength="1" style="stroke:var({stroke});stroke-width:{width:g};{extra}"/>'


def disc(x, y, r, fill="--a", c=""):
    return f'<circle{cls(c)} cx="{x:g}" cy="{y:g}" r="{r:g}" style="fill:var({fill})"/>'


def label(x, y, text, size=10, fill="--ink", c="", anchor="middle"):
    return f'<text{cls(c)} x="{x:g}" y="{y:g}" text-anchor="{anchor}" style="fill:var({fill});font-size:{size:g}px">{text}</text>'


def tick(x, y, s=5, stroke="--ok", width=2.8, c=""):
    return line(f"M{x - s:g} {y:g}l{s * .75:g} {s * .75:g}L{x + s:g} {y - s * .8:g}", stroke, width, c)


def pen():
    """Nib at 0,0, leaning right."""
    return ('<g transform="rotate(38)"><path d="M0 0l-4.2-9.5h8.4z" style="fill:var(--ink)"/>'
            '<rect x="-4.2" y="-40" width="8.4" height="30.5" rx="1.5" style="fill:var(--a)"/>'
            '<rect x="-4.2" y="-45" width="8.4" height="7" rx="2.5" style="fill:var(--ink)"/></g>')


def follow(s, stops, opacity=True):
    """Move along [(percent, x, y)], then leave with everything else."""
    f = {p: f"transform:translate({x:g}px,{y:g}px);opacity:1" for p, x, y in stops}
    first, last = stops[0], stops[-1]
    f[0] = f"transform:translate({first[1]:g}px,{first[2]:g}px);opacity:0"
    f[94] = f"transform:translate({last[1]:g}px,{last[2]:g}px);opacity:1"
    f[97.5] = f[100] = f"transform:translate({last[1]:g}px,{last[2]:g}px);opacity:0"
    return s.keys(f, "ease-in-out", f"transform:translate({last[1]:g}px,{last[2]:g}px)")


# ---- scenes ----
def cia():
    """A question paper is written line by line, then the answer key slides out from behind it."""
    s = Scene(ASSESS, 10)
    key = [sheet(132, 32, 84, 122), bar(160, 46, 32, 5, "--a")]
    key += [tick(164, 71 + 20 * i, 4) + bar(174, 69 + 20 * i, [30, 24, 33, 20][i]) for i in range(4)]
    s.add(g(key, s.anim("from", 70, 78, -46, 0)))
    under, s.body = s.body, []
    s.add(sheet(28, 13, 122, 152))
    s.add(disc(47, 32, 8, "--soft"), f'<circle cx="47" cy="32" r="8" style="fill:none;stroke:var(--a);stroke-width:2"/>')
    s.add(bar(62, 26, 54, 5, "--ink"), bar(62, 36, 36))
    s.add(line("M40 50H138", "--a", 2, s.anim("draw", 2, 7)))
    stops = [(5, 54, 62)]
    for i in range(4):
        y, t = 62 + 25 * i, 8 + 15 * i
        w1, w2 = [62, 56, 64, 52][i], [40, 48, 30, 44][i]
        s.add(box(40, y, 7, 7, 2, "--mute", s.anim("pop", t - 1, t + 1)))
        s.add(bar(54, y, w1, c=s.anim("x", t, t + 5)), bar(54, y + 9, w2, c=s.anim("x", t + 5.5, t + 9.5)))
        s.add(g(box(124, y - 2, 17, 13, 4, "--soft") + bar(128.5, y + 2.4, 8, 4, "--a"), s.anim("pop", t + 10, t + 12)))
        stops += [(t, 54, y + 2), (t + 5, 54 + w1, y + 2), (t + 5.5, 54, y + 11), (t + 9.5, 54 + w2, y + 11), (t + 12, 124, y + 6)]
    s.add(g(pen(), follow(s, stops + [(70, 132, 150)])))
    # the paper is centred while it is being written, then makes room for the key
    mid = "transform:translate(31px,0)"
    s.body = [g(under + s.body, s.keys({0: mid, 69: mid, 78: "transform:translate(0,0)", 94: "transform:translate(0,0)", 100: mid}, "cubic-bezier(.4,0,.2,1)"))]
    return s


def evaluator():
    """An answer sheet is marked, the score fills up and goes into the class register."""
    s = Scene(ASSESS, 10)
    s.add(sheet(22, 13, 116, 152), bar(36, 27, 40, 5, "--ink"), bar(96, 27, 28))
    for i in range(3):
        y = 52 + 38 * i
        for k, w in enumerate((10, 8)):
            d = f"M36 {y + 12 * k}" + "".join(f"q2 -5 4 0t3.5 0" for _ in range(w))
            s.add(f'<path class="l" d="{d}" style="stroke:var(--mute);stroke-width:1.8"/>')
    s.add(tick(122, 57, 7, "--ok", 3.2, s.anim("draw", 10, 15)))
    s.add(tick(122, 95, 7, "--ok", 3.2, s.anim("draw", 24, 29)))
    s.add(f'<rect class="{s.anim("fade", 37, 41)}" x="31" y="121" width="78" height="26" rx="5" style="fill:var(--warn);opacity:.2"/>'
          .replace("opacity:.2", "fill-opacity:.2"))
    s.add(g(disc(122, 133, 8, "--warn") + label(122, 137, "?", 11.5, "--on"), s.anim("pop", 40, 43)))
    ring = 2 * math.pi * 25
    s.add(f'<circle cx="184" cy="46" r="25" style="fill:var(--paper);stroke:var(--bar);stroke-width:6.5"/>')
    grow = s.keys({0: "stroke-dashoffset:1", 10: "stroke-dashoffset:1", 16: "stroke-dashoffset:.7", 24: "stroke-dashoffset:.7",
                   30: "stroke-dashoffset:.4", 43: "stroke-dashoffset:.4", 50: "stroke-dashoffset:.2;opacity:1", 94: "stroke-dashoffset:.2;opacity:1",
                   97.5: "stroke-dashoffset:.2;opacity:0", 99: "stroke-dashoffset:1;opacity:0", 100: "stroke-dashoffset:1;opacity:1"},
                  extra="stroke-dasharray:1;stroke-dashoffset:.2")
    s.add(f'<circle class="l {grow}" cx="184" cy="46" r="25" pathLength="1" transform="rotate(-90 184 46)" style="stroke:var(--a);stroke-width:6.5"/>')
    s.add(label(184, 52.5, "16", 18, "--ink", s.anim("fade", 48, 52)))
    s.add(sheet(152, 90, 66, 75))
    for i in range(4):
        y = 103 + 15 * i
        s.add(bar(162, y, [24, 28, 20, 26][i]))
        if i == 1:
            s.add(box(156, y - 5.5, 58, 15.5, 4, "--soft", s.anim("x", 54, 60)), bar(162, y, 28, 4.5, "--a", s.anim("x", 56, 62)))
            s.add(bar(198, y, 10, 4.5, "--a", s.anim("pop", 62, 66)))
        else:
            s.add(bar(198, y, 10, 4.5, "--mute", s.anim("pop", 4 if i == 0 else 66 + 5 * i, 8 if i == 0 else 70 + 5 * i)))
    return s


def feedback():
    """Sentences in a student's answer are highlighted and each gets a comment in the margin."""
    s = Scene(ASSESS, 10)
    s.add(sheet(18, 13, 120, 152), bar(32, 27, 46, 5, "--ink"))
    rows = [92, 84, 90, 60, 88, 92, 72, 90, 86, 48]
    marks = {1: 0, 4: 1, 7: 2}
    for i, w in enumerate(rows):
        y = 43 + 11.5 * i
        if i in marks:
            t = 8 + 24 * marks[i]
            s.add(box(28, y - 4, w + 8, 12.5, 3.5, "--soft", s.anim("x", t, t + 5)))
            s.add(bar(32, y, w), bar(32, y, w, 4.5, "--a", s.anim("x", t, t + 5)))
        else:
            s.add(bar(32, y, w))
    for n, (i, k) in enumerate(marks.items()):
        t, y, cy = 8 + 24 * k, 45 + 11.5 * i, 34 + 55 * k
        x0 = 36 + rows[i]
        s.add(line(f"M{x0} {y:g}C{x0 + 14} {y:g} 140 {cy} 152 {cy}", "--a", 1.8, s.anim("draw", t + 5, t + 9)))
        card = sheet(152, cy - 21, 70, 42) + box(152, cy - 21, 5, 42, 2.5, "--a")
        s.add(g(card, s.anim("from", t + 7, t + 11, 8, 0)))
        s.add(bar(165, cy - 11, 44, 4.5, "--ink", s.anim("x", t + 11, t + 15)))
        s.add(bar(165, cy - 1, 48, c=s.anim("x", t + 14, t + 18)), bar(165, cy + 8, [30, 38, 26][n], c=s.anim("x", t + 17, t + 21)))
    return s


def rubric():
    """A marking grid fills in row by row, then one level is chosen in each row."""
    s = Scene(ASSESS, 9)
    s.add(sheet(18, 17, 204, 144), bar(32, 33, 40, 5, "--ink"))
    for c in range(4):
        s.add(g(box(86 + 33 * c, 27, 28, 16, 5, "--soft") + label(100 + 33 * c, 39, str(4 - c), 10.5, "--a"), s.anim("pop", 3 + 3 * c, 6 + 3 * c)))
    pick = [1, 0, 2, 1]
    for r in range(4):
        y = 52 + 26 * r
        s.add(bar(32, y + 4, [40, 34, 42, 30][r], 4.5, "--mute", s.anim("x", 14 + 9 * r, 18 + 9 * r)))
        s.add(bar(32, y + 12, [28, 38, 24, 34][r], 4, c=s.anim("x", 16 + 9 * r, 20 + 9 * r)))
        for c in range(4):
            t = 16 + 9 * r + 1.6 * c
            s.add(g(box(86 + 33 * c, y, 28, 20, 5, "--bar") + bar(92 + 33 * c, y + 8, [16, 12, 14, 10][(r + c) % 4], 3.5, "--paper"), s.anim("fade", t, t + 3)))
        t = 56 + 7 * r
        x = 86 + 33 * pick[r]
        s.add(g(box(x, y, 28, 20, 5, "--a") + tick(x + 14, y + 10, 4.5, "--on", 2.6), s.anim("pop", t, t + 3)))
    return s


def syllabus():
    """A syllabus is read from top to bottom and becomes unit cards, ticked off as they are taught."""
    s = Scene(PLAN, 10)
    s.add(sheet(18, 13, 92, 152), bar(30, 25, 44, 5, "--ink"))
    for k in range(3):
        y, t = 41 + 41 * k, 5 + 19 * k
        s.add(box(24, y - 5, 80, 38, 5, "--soft", s.anim("fade", t, t + 5)))
        s.add(bar(30, y, 26, 4.5, "--a"), bar(30, y + 10, 64), bar(30, y + 19, [54, 60, 46][k]))
        cy = 34 + 55 * k
        s.add(line(f"M106 {y + 13}C122 {y + 13} 118 {cy} 132 {cy}", "--a", 1.8, s.anim("draw", t + 4, t + 9)))
        s.add(g(sheet(132, cy - 21, 90, 42) + box(141, cy - 11, 21, 21, 6, "--soft") + label(151.5, cy + 4, str(k + 1), 12, "--a"),
                s.anim("from", t + 7, t + 12, -10, 0)))
        s.add(bar(170, cy - 8, 28, 4.5, "--ink", s.anim("x", t + 12, t + 16)), bar(170, cy + 2, [22, 26, 18][k], c=s.anim("x", t + 14, t + 18)))
        s.add(g(f'<circle cx="209" cy="{cy}" r="6.5" style="fill:none;stroke:var(--edge);stroke-width:1.8"/>', s.anim("fade", t + 12, t + 15)))
        if k < 2:
            t2 = 70 + 8 * k
            s.add(disc(209, cy, 7.4, "--ok", s.anim("pop", t2, t2 + 3)), tick(209, cy, 3.4, "--on", 2, s.anim("draw", t2 + 2, t2 + 5)))
    return s


def references():
    """Claims in a text are traced to their sources, one numbered citation at a time."""
    s = Scene(PLAN, 10)
    s.add(sheet(18, 13, 108, 152), bar(30, 26, 58, 5, "--ink"))
    rows = [82, 74, 52, 80, 84, 46, 78, 82, 58, 70]
    hit = {2: 0, 5: 1, 8: 2}
    for i, w in enumerate(rows):
        s.add(bar(30, 42 + 11.8 * i, w))
    for i, k in hit.items():
        y, t, cy = 42 + 11.8 * i, 6 + 25 * k, 34 + 55 * k
        s.add(bar(30, y, rows[i], 4.5, "--a", s.anim("x", t, t + 5)))
        x = 40 + rows[i]
        s.add(g(disc(x, y, 6, "--a") + label(x, y + 3.2, str(k + 1), 8.5, "--on"), s.anim("pop", t + 5, t + 7)))
        s.add(line(f"M{x + 7} {y:g}C{x + 34} {y:g} 128 {cy} 146 {cy}", "--a", 1.8, s.anim("draw", t + 7, t + 12)))
        book = sheet(146, cy - 21, 76, 42) + box(155, cy - 12, 17, 23, 2.5, "--a") + box(159, cy - 12, 1.8, 23, 0, "--on") + bar(163.5, cy - 7, 5.5, 2.5, "--on")
        s.add(g(book, s.anim("from", t + 10, t + 14, 8, 0)))
        s.add(bar(180, cy - 10, 32, 4.5, "--ink", s.anim("x", t + 14, t + 17)), bar(180, cy - 1, 26, c=s.anim("x", t + 16, t + 19)),
              bar(180, cy + 8, [30, 20, 28][k], c=s.anim("x", t + 18, t + 21)))
    return s


def classpack():
    """One stack opens into the four things a class needs: plan, slides, script and quiz."""
    s = Scene(PREPARE, 9)
    spots = [(26, 12), (126, 12), (26, 92), (126, 92)]
    inner = [[], [], [], []]
    inner[0] = [f'<circle cx="17" cy="18" r="8" style="fill:var(--soft);stroke:var(--a);stroke-width:2"/>', line("M17 13.5V18l3.2 2", "--a", 1.8),
                bar(32, 12, 40, 5, "--ink"), bar(32, 21, 26)]
    for i in range(3):
        inner[0] += [box(10, 35 + 10 * i, 6, 6, 1.8, "--a", s.anim("pop", 26 + 5 * i, 29 + 5 * i)), bar(22, 36 + 10 * i, [50, 42, 54][i], c=s.anim("x", 27 + 5 * i, 32 + 5 * i))]
    inner[1] = [f'<path d="M0 8a8 8 0 0 1 8-8h72a8 8 0 0 1 8 8v12H0z" style="fill:var(--a)"/>', bar(10, 8, 38, 5, "--on")]
    for i in range(3):
        inner[1].append(bar(10, 30 + 11 * i, [26, 22, 28][i], c=s.anim("x", 40 + 3 * i, 44 + 3 * i)))
    for i, h in enumerate((14, 23, 18, 31)):
        inner[1].append(box(47 + 8.5 * i, 59 - h, 6, h, 1.5, "--a" if i == 3 else "--mute", s.anim("y", 42 + 3 * i, 47 + 3 * i)))
    inner[2] = [f'<path d="M10 12h16a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H19l-5 4v-4h-4a3 3 0 0 1-3-3v-8a3 3 0 0 1 3-3z" style="fill:var(--soft);stroke:var(--a);stroke-width:1.8"/>',
                bar(37, 13, 34, 5, "--ink"), bar(37, 22, 22)]
    for i in range(3):
        inner[2].append(bar(10, 37 + 9.5 * i, [66, 70, 44][i], c=s.anim("x", 54 + 4 * i, 59 + 4 * i)))
    inner[3] = [bar(10, 12, 44, 5, "--ink")]
    for i in range(3):
        y = 28 + 13 * i
        inner[3] += [f'<circle cx="15" cy="{y}" r="4.4" style="fill:none;stroke:var(--mute);stroke-width:1.8"/>', bar(26, y - 2, [42, 34, 46][i])]
    inner[3] += [g(disc(15, 41, 5.4, "--ok"), s.anim("pop", 70, 73)), tick(15, 41, 2.6, "--on", 1.7, s.anim("draw", 72, 75)), bar(26, 39, 34, 4.5, "--ok", s.anim("x", 72, 77))]
    for i, (x, y) in enumerate(spots):
        dx, dy = 76 - x, 52 - y
        stack = f"transform:translate({dx}px,{dy}px)"      # folds back up at the end, so the picture is never empty
        move = s.keys({0: stack, 8 + i: stack, 19 + i: "transform:translate(0,0)", 93: "transform:translate(0,0)", 100: stack}, "cubic-bezier(.4,0,.2,1)")
        s.add(g(g(sheet(0, 0, 88, 68) + "".join(inner[i]), at=(x, y)), move))
    return s


def ppt():
    """A slide builds, moves on to the next one, and the speaker notes keep up."""
    s = Scene(PREPARE, 10)
    s.add('<clipPath id="c"><rect x="52" y="14" width="170" height="108" rx="8"/></clipPath>')
    s.add(sheet(52, 14, 170, 108))
    head = '<rect x="52" y="14" width="170" height="26" style="fill:var(--a)"/>'
    one = [head, bar(66, 24.5, 70, 6, "--on")]
    for i in range(3):
        one += [disc(69, 57 + 18 * i, 3, "--a", s.anim("pop", 5 + 4 * i, 7 + 4 * i)), bar(78, 54.5 + 18 * i, [52, 42, 56][i], 5, c=s.anim("x", 6 + 4 * i, 11 + 4 * i))]
    one.append(line("M150 108H210", "--edge", 2))
    for i, h in enumerate((20, 33, 26, 48)):
        one.append(box(153 + 14.5 * i, 107 - h, 10.5, h, 2, "--a" if i == 3 else "--mute", s.anim("y", 16 + 3 * i, 22 + 3 * i)))
    two = [head, bar(66, 24.5, 92, 6, "--on"), '<circle cx="96" cy="81" r="23" style="fill:none;stroke:var(--bar);stroke-width:12"/>']
    pie = s.keys({0: "stroke-dashoffset:1", 54: "stroke-dashoffset:1", 64: "stroke-dashoffset:.36", 100: "stroke-dashoffset:.36"}, extra="stroke-dasharray:1;stroke-dashoffset:.36")
    two.append(f'<circle class="{pie}" cx="96" cy="81" r="23" pathLength="1" transform="rotate(-90 96 81)" style="fill:none;stroke:var(--a);stroke-width:12"/>')
    for i in range(3):
        two += [box(140, 59 + 17 * i, 8, 8, 2.5, ["--a", "--bar", "--mute"][i], s.anim("pop", 60 + 3 * i, 63 + 3 * i)), bar(154, 60.5 + 17 * i, [50, 38, 44][i], 5, c=s.anim("x", 61 + 3 * i, 66 + 3 * i))]
    ease = "cubic-bezier(.5,0,.2,1)"
    out = s.keys({0: "transform:translate(0,0);opacity:0", 3: "transform:translate(0,0);opacity:1", 46: "transform:translate(0,0);opacity:1", 52: "transform:translate(-172px,0);opacity:1",
                  99: "transform:translate(-172px,0);opacity:0", 100: "transform:translate(0,0);opacity:0"}, ease)
    inn = s.keys({0: "transform:translate(172px,0)", 46: "transform:translate(172px,0)", 52: "transform:translate(0,0);opacity:1", 94: "transform:translate(0,0);opacity:1",
                  97.5: "transform:translate(0,0);opacity:0", 100: "transform:translate(172px,0);opacity:0"}, ease, "transform:translate(172px,0)")
    s.add(f'<g clip-path="url(#c)">{g(one, out)}{g(two, inn)}</g>')
    for i in range(4):
        y = 14 + 28 * i
        s.add(f'<rect x="18" y="{y}" width="25" height="19" rx="3.5" style="fill:var(--paper);stroke:var(--edge);stroke-width:1.5"/>', box(18.8, y + .8, 23.4, 5, 2, "--bar"), bar(22, y + 10, [14, 11, 16, 12][i], 3))
    pos = s.keys({0: "transform:translate(0,0)", 46: "transform:translate(0,0)", 52: "transform:translate(0,28px)", 96: "transform:translate(0,28px)", 100: "transform:translate(0,0)"}, ease)
    s.add(f'<rect class="{pos}" x="15.5" y="11.5" width="30" height="24" rx="5.5" style="fill:none;stroke:var(--a);stroke-width:2.5"/>')
    s.add(sheet(52, 134, 170, 32))
    s.add(f'<path d="M64 144h9a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-4l-3.5 3v-3H64a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2z" style="fill:var(--a)"/>')
    s.add(bar(84, 142.5, 118, c=s.anim("x", 20, 34)), bar(84, 152.5, 84, c=s.anim("x", 34, 44)))
    say = [bar(84, 142.5, 118, 4.5, "--a", s.anim("x", 60, 76)), bar(84, 152.5, 84, 4.5, "--a", s.anim("x", 76, 88))]
    hide = s.keys({0: "opacity:1", 100: "opacity:1"}, extra="opacity:0")      # not part of the still picture
    s.add(g(say, hide))
    return s


def platform():
    """A request is typed, thought about, and answered with a worked document."""
    s = Scene(PREPARE, 9)
    ask = '<path d="M112 13h98a11 11 0 0 1 11 11v12a11 11 0 0 1-11 11h-4l5 8-14-8h-85a11 11 0 0 1-11-11V24a11 11 0 0 1 11-11z" style="fill:var(--a)"/>'
    s.add(g(ask, s.anim("from", 1, 5, 0, 8)), bar(115, 22, 92, 5, "--on", s.anim("x", 5, 14)), bar(115, 32.5, 54, 5, "--on", s.anim("x", 14, 19)))
    s.add(sheet(18, 64, 204, 100))
    dots = []
    for i in range(3):
        dots.append(disc(36 + 12 * i, 82, 4, "--a", s.keys({0: "opacity:0", 21: "opacity:0", 23 + 1.5 * i: "opacity:1", 26 + 1.5 * i: "opacity:.25", 29 + 1.5 * i: "opacity:1", 34: "opacity:0", 100: "opacity:0"}, extra="opacity:0")))
    s.add(*dots)
    s.add(bar(32, 78, 70, 6, "--ink", s.anim("x", 35, 41)))
    for i in range(4):
        s.add(bar(32, 93 + 11 * i, [84, 76, 88, 50][i], c=s.anim("x", 40 + 5 * i, 46 + 5 * i)))
    s.add(g(box(32, 141, 44, 14, 7, "--soft") + bar(41, 146, 26, 4, "--a"), s.anim("pop", 62, 65)), g(box(81, 141, 36, 14, 7, "--soft") + bar(89, 146, 20, 4, "--a"), s.anim("pop", 65, 68)))
    s.add(box(134, 78, 76, 15, 4, "--soft", s.anim("x", 44, 50)))
    for r in range(5):
        y, t = 83 + 15.4 * r, 48 + 5 * r
        s.add(bar(141, y, [24, 28, 22, 26, 20][r], 4.5, "--a" if r == 0 else "--bar", s.anim("x", t, t + 4)), bar(184, y, 18, 4.5, "--a" if r == 0 else "--mute", s.anim("x", t + 2, t + 6)))
        if r:
            s.add(line(f"M134 {y - 5.6:g}H210", "--edge", 1.2, s.anim("draw", t - 1, t + 3)))
    return s


def simulator():
    """Three teams compete; the lead changes before one of them wins."""
    s = Scene(INCLASS, 9)
    s.add(sheet(18, 13, 204, 152))
    for i in range(4):
        s.add(line(f"M{62 + 47 * i} 28V150", "--bar", 1.3))
    teams = [("A", (.22, .48, .62, .70), "--mute"), ("B", (.16, .38, .74, .94), "--a"), ("C", (.30, .52, .56, .60), "--mute")]
    for k, (name, at, fill) in enumerate(teams):
        y = 46 + 43 * k
        s.add(box(30, y - 11, 22, 22, 7, "--soft" if fill == "--a" else "--bar"), label(41, y + 4.3, name, 12, "--a" if fill == "--a" else "--ink"))
        s.add(box(62, y - 9, 141, 18, 6, "--bar"))
        f = {0: "transform:scaleX(0);opacity:1", 5: "transform:scaleX(0)"}
        for p, v in zip((20, 38, 56, 72), at):
            f[p] = f"transform:scaleX({v})"
            f[p + 4] = f"transform:scaleX({v})"
        f.update({94: f"transform:scaleX({at[-1]});opacity:1", 97.5: f"transform:scaleX({at[-1]});opacity:0", 100: "transform:scaleX(0);opacity:0"})
        run = s.keys(f, "cubic-bezier(.4,0,.2,1)", f"transform-box:fill-box;transform-origin:0 50%;transform:scaleX({at[-1]})")
        s.add(box(62, y - 9, 141, 18, 6, fill, run))
    s.add(g(disc(192, 89, 13, "--paper") + disc(192, 89, 10.5, "--ok") + tick(192, 89, 4.6, "--on", 2.5), s.anim("pop", 77, 81)))
    return s


def explorer():
    """A curve is plotted, the area under it fills, and a point runs along it with its slope."""
    s = Scene(INCLASS, 10)
    f = lambda x: 140 - 96 * math.exp(-((x - 120) ** 2) / (2 * 30 ** 2))
    path = lambda a, b: "M" + "L".join(f"{x:g} {f(x):.1f}" for x in range(a, b + 1, 3))
    s.add(sheet(18, 13, 204, 152))
    for i in range(5):
        s.add(line(f"M{48 + 36 * i} 26V140", "--bar", 1.1))
    for i in range(3):
        s.add(line(f"M32 {44 + 32 * i}H208", "--bar", 1.1))
    s.add(f'<path class="{s.anim("fade", 36, 44)}" d="{path(90, 150)}L150 140L90 140Z" style="fill:var(--soft)"/>')
    s.add(line("M32 26V140H210", "--ink", 2), line(path(36, 204), "--a", 3.4, s.anim("draw", 5, 34)))
    for x in (90, 120, 150):
        s.add(line(f"M{x} 140v5", "--ink", 2))
        s.add(bar(x - 5, 150, 10, 4, "--mute"))
    xs = [42 + 6.5 * i for i in range(25)]
    frames = {}
    for i, x in enumerate(xs):
        slope = math.degrees(math.atan2(f(x + .5) - f(x - .5), 1))
        frames[46 + 44 * i / 24] = f"transform:translate({x:g}px,{f(x):.1f}px) rotate({slope:.1f}deg);opacity:1"
    first, last = frames[46], frames[90]
    frames.update({0: first.replace("opacity:1", "opacity:0"), 44: first.replace("opacity:1", "opacity:0"), 94: last, 97.5: last.replace("opacity:1", "opacity:0"), 100: first.replace("opacity:1", "opacity:0")})
    at = s.keys(frames, "linear", f"transform:translate(81px,{f(81):.1f}px) rotate({math.degrees(math.atan2(f(81.5) - f(80.5), 1)):.1f}deg)")
    s.add(g(line("M-21 0H21", "--ink", 2.2) + disc(0, 0, 6.4, "--paper") + disc(0, 0, 4.6, "--a"), at))
    return s


def archive():
    """Finished work drops into a folder, ready to open again."""
    s = Scene(WORK, 8)
    s.add('<path d="M42 66a8 8 0 0 1 8-8h40l12 13h88a8 8 0 0 1 8 8v78a8 8 0 0 1-8 8H50a8 8 0 0 1-8-8z" style="fill:var(--lip)"/>')
    for i, (x, y) in enumerate(((58, 24), (84, 38), (110, 52))):
        page = [sheet(x, y, 72, 90)]
        if i == 1:
            page += [box(x + .8, y + .8, 70.4, 12, 6, "--soft"), bar(x + 10, y + 5, 32, 4, "--a")]
        else:
            page.append(bar(x + 10, y + 9, 34, 5, "--ink"))
        page += [bar(x + 10, y + 20 + 9 * k, [50, 42, 46][k]) for k in range(3)]
        s.add(g(page, s.anim("from", 4 + 18 * i, 14 + 18 * i, 0, -26)))
    s.add('<path d="M42 96a8 8 0 0 1 8-8h140a8 8 0 0 1 8 8v61a8 8 0 0 1-8 8H50a8 8 0 0 1-8-8z" style="fill:var(--a)"/>')
    s.add(box(92, 116, 56, 22, 6, "--on"), bar(101, 124.5, 38, 5, "--a"))
    s.add(g(disc(184, 94, 13, "--paper") + disc(184, 94, 10.5, "--ok") + tick(184, 94, 4.6, "--on", 2.5), s.anim("pop", 56, 60)))
    return s


def letterhead():
    """A college letterhead tries its brand colours."""
    s = Scene(PREPARE, 9)
    colours = ("#1f4e9a", "#0f7a52", "#a13545")
    tint = {}
    for k, c in enumerate(colours):
        tint[33.3 * k + (4 if k else 0)] = f"fill:{c};stroke:{c}"
        tint[33.3 * (k + 1)] = f"fill:{c};stroke:{c}"
    tint[100] = f"fill:{colours[0]};stroke:{colours[0]}"
    brand = s.keys(tint, "ease", f"fill:{colours[0]};stroke:{colours[0]}")
    s.add(sheet(26, 11, 122, 155), f'<circle class="{brand}" cx="46" cy="32" r="9"/>', tick(46, 32, 4, "--on", 2.2))
    s.add(f'<rect class="{brand}" x="62" y="26" width="62" height="5" rx="2.5"/>', bar(62, 36, 42))
    s.add(f'<path class="{brand}" d="M38 51H136" style="stroke-width:2.4"/>')
    for i, w in enumerate((60, 94, 88, 96, 72, 92, 84, 50)):
        s.add(bar(38, 63 + 11 * i, w, 4.5, "--mute" if i == 0 else "--bar"))
    s.add(bar(38, 154, 30, 3.5), bar(126, 154, 10, 3.5))
    for k, c in enumerate(colours):
        s.add(f'<circle cx="188" cy="{38 + 40 * k}" r="11.5" style="fill:{c}"/>')
    ring = s.keys({0: "transform:translate(0,0)", 33.3: "transform:translate(0,0)", 37.3: "transform:translate(0,40px)", 66.6: "transform:translate(0,40px)", 70.6: "transform:translate(0,80px)",
                   96: "transform:translate(0,80px)", 100: "transform:translate(0,0)"}, "cubic-bezier(.4,0,.2,1)")
    s.add(f'<circle class="{ring}" cx="188" cy="38" r="16" style="fill:none;stroke:var(--ink);stroke-width:2.4"/>')
    s.add(box(172, 147, 32, 17, 8.5, "--a"), disc(195, 155.5, 6, "--on"))
    return s


def blank():
    """Nothing made yet: an empty page, waiting."""
    s = Scene(QUIET, 4.8)
    s.add('<rect x="66" y="11" width="108" height="152" rx="9" style="fill:var(--paper);stroke:var(--mute);stroke-width:2;stroke-dasharray:6 6"/>')
    for i, w in enumerate((76, 70, 78, 54, 74, 62)):
        wave = s.keys({0: "opacity:.45", 12 + 8 * i: "opacity:.45", 24 + 8 * i: "opacity:1", 40 + 8 * i: "opacity:.45", 100: "opacity:.45"}, "ease-in-out", "opacity:.7")
        s.add(bar(82, 56 + 16 * i, w, 5, c=wave))
    s.add(box(82, 27, 2.6, 17, 1.3, "--ink", s.keys({0: "opacity:1", 12: "opacity:1", 13: "opacity:0", 25: "opacity:0", 26: "opacity:1", 38: "opacity:1", 39: "opacity:0", 50: "opacity:0", 51: "opacity:1",
                                                     63: "opacity:1", 64: "opacity:0", 76: "opacity:0", 77: "opacity:1", 89: "opacity:1", 90: "opacity:0", 100: "opacity:0"}, "linear")))
    return s


def done():
    """Plays once when a result is ready."""
    s = Scene(INCLASS, 1.1, once=True)
    s.add(sheet(70, 11, 100, 152), bar(84, 27, 44, 5, "--ink"), *[bar(84, 43 + 12 * i, [70, 62, 72, 48][i]) for i in range(4)])
    s.add(disc(152, 126, 32, "--paper"), disc(152, 126, 27, "--ok", s.anim("pop", 0, 45)), tick(152, 127, 11, "--on", 5, s.anim("draw", 40, 90)))
    return s


SCENES = [syllabus, references, classpack, ppt, platform, cia, evaluator, feedback, rubric, simulator, explorer,
          archive, letterhead, blank, done]


def main():
    (OUT / "ink").mkdir(parents=True, exist_ok=True)
    for make in SCENES:
        (OUT / f"{make.__name__}.svg").write_text(make().svg(), encoding="utf-8")
        (OUT / "ink" / f"{make.__name__}.svg").write_text(make().svg(ink=True), encoding="utf-8")

    def block(selector, live, still, folder=""):
        rows = []
        for make in SCENES:
            url = lambda part: f'url("/static/scenes/{folder}{make.__name__}.svg?v={VERSION}{"#" + part if part else ""}")'
            rows.append(f"  --scene-{make.__name__}: {url(live)};\n  --scene-{make.__name__}-still: {url(still)};\n")
        return f"{selector} {{\n{''.join(rows)}}}\n"

    (OUT / "scenes.css").write_text(
        "/* Written by tools/scenes/build_scenes.py. Do not edit by hand. */\n"
        + block(":root", "", "still")
        + '@media screen {\n' + block('html[data-theme="dark"]', "dark", "dark-still") + "}\n"
        + "@media (prefers-reduced-motion: reduce) {\n" + block(":root", "still", "still")
        + block('html[data-theme="dark"]', "dark-still", "dark-still") + "}\n"
        + block("html.paper", "", "still", "ink/")
        + "@media screen {\n" + block('html.paper[data-theme="dark"]', "dark", "dark-still", "ink/") + "}\n"
        + "/* the Pause button on Home */\n" + block("html.paper.motion-off", "still", "still", "ink/")
        + "@media screen {\n" + block('html.paper.motion-off[data-theme="dark"]', "dark-still", "dark-still", "ink/") + "}\n", encoding="utf-8")
    print(len(SCENES), "scenes,", sum(f.stat().st_size for f in OUT.glob("*.svg")) // 1024, "KB")


if __name__ == "__main__":
    main()
