#!/usr/bin/env python3
"""Build the self-contained Humanfia profile banners. Only the mark comes from the live site."""

from __future__ import annotations

import html
import http.client
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from xml.etree import ElementTree as ET

SITE = "https://humanfia.ai"
ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "profile"
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)


W, H = 1080, 480
HEADLINE = ("We build the flow", "around the agents.")
ALT = ("Humanfia: We build the flow around the agents. Humanize runs Python flows across environments, "
       "coordinates parallel agents, shares budgets across subflows and resumes work from checkpoints. "
       "Explore Flowverse, RLCR, Flame-Chase, HMA, KDA, QDA, HOA and Humanize Proof Agents.")

THEMES = {
    "light": {"paper": "#f4f8f9", "alt": "#e8f0f2", "ink": "#141a1f", "mute": "#5d6a72",
              "green": "#76b900", "cyan": "#1fb3c7"},
    "dark": {"paper": "#0f1418", "alt": "#172026", "ink": "#e8f0f2", "mute": "#82939a",
             "green": "#76b900", "cyan": "#4fd8ea"},
}

# ------------------------------------------------------------------------------------ fetching

GONE = (404, 410)  # the only answers that mean "this is not there"


def fetch_bytes(url: str) -> bytes | None:
    """The body at url, or None on 404/410. Any other failure is retried, then stops the run."""
    req = urllib.request.Request(url, headers={"User-Agent": "humanfia-org-profile"})
    why = ""
    for attempt in range(3):
        if attempt:
            time.sleep(2 * attempt)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in GONE:
                return None
            why = f"HTTP {e.code}"
        except (OSError, http.client.HTTPException) as e:  # URLError, timeouts, resets, short reads
            why = f"{type(e).__name__}: {e}"
    sys.exit(f"gen_portfolio: could not read {url} ({why}); leaving the profile as it is")


@dataclass
class Logo:
    viewbox: tuple[float, float, float, float]
    body: str                                  # the mark's elements, minus the dot, uncoloured
    dot: tuple[float, float, float] | None     # cx, cy, r in viewBox units


# ------------------------------------------------------------------------------------- the logo

def _matrix(transform: str) -> tuple[float, ...]:
    m: tuple[float, ...] = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    for op, args in re.findall(r"(\w+)\s*\(([^)]*)\)", transform or ""):
        v = [float(x) for x in re.split(r"[\s,]+", args.strip()) if x]
        if op == "matrix":
            k: tuple[float, ...] = tuple(v)
        elif op == "translate":
            k = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif op == "scale":
            k = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif op == "rotate":
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            k = (c, s, -s, c, 0, 0)
            if len(v) == 3:
                k = _mul(_mul((1, 0, 0, 1, v[1], v[2]), k), (1, 0, 0, 1, -v[1], -v[2]))
        else:
            continue
        m = _mul(m, k)
    return m


def _mul(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, ...]:
    return (a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3],
            a[1] * b[2] + a[3] * b[3], a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5])


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_logo(svg: str) -> Logo:
    root = ET.fromstring(svg)
    # The mark is geometry only. Never import site copy, scripts or remote resources.
    shapes = {"g", "defs", "use", "rect", "path", "circle", "ellipse", "polygon", "polyline", "line"}
    attrs = {"id", "class", "transform", "d", "points", "x", "y", "width", "height",
             "cx", "cy", "r", "rx", "ry", "x1", "x2", "y1", "y2", "fill-rule"}
    vb = tuple(float(x) for x in re.split(r"[\s,]+", root.get("viewBox", "0 0 96 108").strip()))
    parents = {c: p for p in root.iter() for c in p}
    for el in list(root.iter()):
        foreign = el.tag.startswith("{") and not el.tag.startswith("{" + SVG_NS + "}")
        if el in parents and (foreign or _local(el.tag) not in shapes):
            parents[el].remove(el)
        el.text = el.tail = None
        for key, value in list(el.attrib.items()):
            if key in ("href", f"{{{XLINK_NS}}}href") and value.startswith("#"):
                continue
            if key not in attrs:
                del el.attrib[key]
    circles = [el for el in root.iter() if _local(el.tag) == "circle"]
    named = [el for el in root.iter() if "dot" in f"{el.get('id', '')} {el.get('class', '')}".lower()]
    target = (named or circles or [None])[-1]
    dot = None
    if target is not None:
        c = target if _local(target.tag) == "circle" else next(
            (e for e in target.iter() if _local(e.tag) == "circle"), None)
        if c is not None:
            m, node = _matrix(c.get("transform", "")), c
            while node in parents:
                node = parents[node]
                m = _mul(_matrix(node.get("transform", "")), m)
            cx, cy, r = (float(c.get(k, "0")) for k in ("cx", "cy", "r"))
            dot = (m[0] * cx + m[2] * cy + m[4], m[1] * cx + m[3] * cy + m[5], r * math.sqrt(abs(m[0] * m[3] - m[1] * m[2])))
            parents[target].remove(target)
    body = "".join(ET.tostring(el, encoding="unicode") for el in root)
    body = re.sub(r'\s+xmlns(?::\w+)?="[^"]*"', "", body)
    body = re.sub(r'\bid="([^"]+)"', r'id="logo-\1"', body)
    body = re.sub(r'(url\(#|href="#)', r"\1logo-", body)
    body = re.sub(r'\s(?:fill|class)="[^"]*"', "", body)  # the banner inks the mark for its theme
    return Logo(vb, body, dot)  # type: ignore[arg-type]


def n(v: float) -> str:
    """A number as an SVG attribute: two decimals at most, no trailing zeros."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def esc(s: str) -> str:
    return html.escape(s, quote=True)


# ------------------------------------------------------------------------------------- wordmark

# The wordmark is built, not typeset: bars and arcs of one stroke on an x-height of 54 units, so it
# is the same on every machine and the dot over the i sits exactly where the geometry says.
S, XH, ASC = 13.0, 54.0, 80.0
_C, _H = XH - S / 2, S / 2


def _glyphs() -> list[tuple[str, float]]:
    def arch(x0: float, x1: float) -> str:  # n's shoulder, from the left stem over to the right
        r = (x1 - x0) / 2
        return f"M{n(x0)} {n(-_C + r)}A{n(r)} {n(r)} 0 0 1 {n(x1)} {n(-_C + r)}V0"
    h0, h1 = _H, 40 - _H
    ro = XH / 2 - _H
    a = (f"M{n(XH / 2 - ro)} {n(-XH / 2)}A{n(ro)} {n(ro)} 0 1 1 {n(XH / 2 + ro)} {n(-XH / 2)}"
         f"A{n(ro)} {n(ro)} 0 1 1 {n(XH / 2 - ro)} {n(-XH / 2)}M{n(XH / 2 + ro)} {n(-XH)}V0")
    r = (h1 - h0) / 2
    return [
        (f"M{n(h0)} 0V{n(-ASC)}" + arch(h0, h1), 40),                                             # h
        (f"M{n(h0)} {n(-XH)}V{n(-_H - r)}A{n(r)} {n(r)} 0 0 0 {n(h1)} {n(-_H - r)}M{n(h1)} {n(-XH)}V0", 40),  # u
        (f"M{n(_H)} 0V{n(-XH)}" + arch(_H, 31) + arch(31, 62 - _H), 62),                          # m
        (a, XH),                                                                                   # a
        (f"M{n(h0)} 0V{n(-XH)}" + arch(h0, h1), 40),                                              # n
        (f"M{n(_H)} 0V{n(-ASC + _H + 12)}A12 12 0 0 1 {n(_H + 12)} {n(-ASC + _H)}H{n(_H + 20)}"
         f"M-3 {n(-_C)}H24", 26),                                                                  # f
        (f"M{n(_H)} 0V{n(-XH)}", S),                                                               # dotless i
        (a, XH),                                                                                   # a
    ]


def wordmark(x0: float, base: float, k: float, cls: str = "glyph") -> tuple[str, tuple[float, float, float], float]:
    """The wordmark at scale k: its svg, the i's dot (cx, cy, r) and its width."""
    paths, x, dot = [], 0.0, (0.0, 0.0, 0.0)
    for i, (d, w) in enumerate(_glyphs()):
        paths.append(f'<path transform="translate({n(x)} 0)" d="{d}"/>')
        if i == 6:
            dot = (x0 + (x + _H) * k, base - (XH + 10 + S * 0.62) * k, S * 0.62 * k)
        x += w + 8
    width_ = (x - 8) * k
    return (f'<g transform="translate({n(x0)} {n(base)}) scale({n(k)})" class="{cls}">{"".join(paths)}</g>',
            dot, width_)


def _fmt(v) -> str:
    if isinstance(v, tuple):
        return " ".join(n(x) for x in v)
    return v if isinstance(v, str) else n(v)


class Film:
    """All motion, including the camera, repeats on the same clock."""

    T = 60

    def _keys(self, pts: list) -> tuple[str, str]:
        T = self.T
        pts = sorted(((min(max(t, 0.0), T), v) for t, v in pts), key=lambda p: p[0])
        if pts[0][0] > 0:
            pts.insert(0, (0.0, pts[0][1]))
        if pts[-1][0] < T:
            pts.append((T, pts[-1][1]))
        times = [f"{t / T:.5f}" for t, _ in pts]
        times[0], times[-1] = "0", "1"
        return ";".join(_fmt(v) for _, v in pts), ";".join(times)

    def anim(self, attr: str, pts: list) -> str:
        values, times = self._keys(pts)
        return (f'<animate attributeName="{attr}" dur="{n(self.T)}s" repeatCount="indefinite" '
                f'values="{values}" keyTimes="{times}"/>')

    def tf(self, kind: str, pts: list) -> str:
        values, times = self._keys(pts)
        return (f'<animateTransform attributeName="transform" type="{kind}" dur="{n(self.T)}s" '
                f'repeatCount="indefinite" values="{values}" keyTimes="{times}"/>')

    def reveal(self, start: float, body: str, dx: float = 0, dy: float = 58) -> str:
        """A short, staggerable entrance. The rest of the shot is reading time."""
        opacity = self.anim("opacity", [(start, 0), (start + .18, 1), (self.T - 1, 1), (self.T, 0)])
        slide = self.tf("translate", [(start, (dx, dy)), (start + .14, (.28 * dx, .28 * dy)),
                                      (start + .29, (.04 * dx, .04 * dy)), (start + .44, (0, 0))])
        return f'<g opacity="0">{opacity}{slide}{body}</g>\n'

    def pop(self, start: float, body: str) -> str:
        return group(body, self.tf("scale", [(start, 0), (start + .17, 1.08), (start + .32, 1)]))

    def shot(self, name: str, start: float, stop: float, body: str, origin: tuple | None) -> str:
        # The outgoing scene stays live for the whole half-second reveal. Match
        # circular reveals to the outgoing signal; use the H's diagonal elsewhere.
        if origin:
            x, y = origin
            grow = self.anim("r", [(start, 0), (start + .1, 62), (start + .36, 897), (start + .5, 1210)])
            mask = circle(x, y, 0, "ink", grow)
            edge = f'<circle cx="{x}" cy="{y}" fill="none" class="line-green" stroke-width="25">{grow}</circle>'
        else:
            sweep = [(start, (1280, 0)), (start + .12, (1020, 0)),
                     (start + .36, (-75, 0)), (start + .5, (-174, 0))]
            slide = self.tf("translate", sweep)
            mask = f'<path d="M160 0H2400V480H0Z">{slide}</path>'
            edge = f'<path d="M160 0H122L-38 480H0Z" class="green">{slide}</path>'
        visibility = self.anim("display", [(0, "none"), (start, "inline"), (stop + .51, "none")])
        return (f'<clipPath id="wipe-{name}">{mask}</clipPath>'
                f'<g id="{name}" display="none">{visibility}'
                f'<g clip-path="url(#wipe-{name})">{body}</g>{edge}</g>\n')


def group(body: str, motion: str = "", x: float = 0, y: float = 0) -> str:
    return f'<g transform="translate({n(x)} {n(y)})"><g>{motion}{body}</g></g>'


def paper(colour: str = "paper") -> str:
    return f'<rect width="{W}" height="{H}" class="{colour}"/>'


def line(d: str, colour: str = "ink", width: float = 3, motion: str = "") -> str:
    return f'<path d="{d}" class="line-{colour}" stroke-width="{width}" fill="none">{motion}</path>'


def ring(r: float, colour: str, width: float, dash: str = "") -> str:
    return (f'<circle r="{n(r)}" class="line-{colour}" stroke-width="{n(width)}" '
            f'fill="none" stroke-dasharray="{dash or "none"}"/>')


def ease(t: float, start: float, stop: float) -> float:
    u = min(1., max(0., (t - start) / (stop - start)))
    return u * u * (3 - 2 * u)


def samples(fn: Callable, start: float, stop: float) -> list:
    """Keep only the keyframes needed for subpixel linear interpolation in the browser."""
    frames = [(i / 12, fn(i / 12)) for i in range(round(start * 12), round(stop * 12) + 1)]

    def simplify(a: int, b: int) -> list:
        first, last = frames[a][1], frames[b][1]
        error, split = .35, None
        for i in range(a + 1, b):
            u = (i - a) / (b - a)
            diff = max(abs(x + (y - x) * u - v) for x, y, v in zip(first, last, frames[i][1]))
            if diff > error:
                error, split = diff, i
        if split is None:
            return [frames[a]]
        return simplify(a, split) + simplify(split, b)

    return simplify(0, len(frames) - 1) + [frames[-1]]


@dataclass(frozen=True)
class Camera:
    """One oblique view throughout: front and left faces never reverse their depth order."""

    depth: float
    zoom: float
    pan: float
    spread: float
    turn: float

    def project(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        # A front-on ribbon follows the H's 1:3 slope. As it tips, the far end recedes.
        c, s = math.cos(self.turn), math.sin(self.turn)
        x, y = c * x - s * y, s * x + c * y
        k = self.zoom / (1 + self.depth * (.00065 * x - .00085 * y - .0004 * z))
        return (798 + self.pan + k * (x + .63 * y * self.depth),
                221 + k * (.82 * y - x / 3 - z * self.depth), k)


def text(x: float, y: float, copy: str, size: int, weight: int = 800) -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'letter-spacing="{n(-size * .047)}">{esc(copy)}</text>')


def circle(x: float, y: float, r: float, colour: str, motion: str = "") -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" class="{colour}">{motion}</circle>'


def brand() -> str:
    lettering, dot, _ = wordmark(53, 84, .58)
    return (lettering + circle(*dot, "green")
            + '<g transform="translate(76 406)">'
            + circle(0, 0, 24, "green")
            + '<path d="M-9 9 9-9M-8-9H9V8" fill="none" stroke="#141a1f" stroke-width="4"/></g>'
            + text(115, 417, "humanfia.ai", 34, 700))


def poster(logo: Logo) -> tuple[str, tuple[float, float, float]]:
    vx, vy, _, vh = logo.viewbox
    assert logo.dot
    cx, cy, r = logo.dot
    scale = 324 / vh
    dot = (700 + (cx - vx) * scale, 78 + (cy - vy) * scale, r * scale)
    art = (
        '<path d="M585 90 1090-78V-34L585 134Z" class="cyan"/>'
        '<path d="M542 488 1080 309V379L777 480Z" class="green"/>'
        '<path d="M601 451 1080 291M830 480 1080 397" class="rule"/>'
        f'<g transform="translate(700 78) scale({n(scale)}) translate({n(-vx)} {n(-vy)})">{logo.body}</g>'
    )
    return art, dot


def opening(f: Film, dot: tuple[float, float, float]) -> str:
    """The H's dot becomes the field for the Humanize title, then returns to its slot."""
    x, y, r = dot
    end = f.T
    zoom = f.tf("scale", [(.65, 1), (1.2, 1.045), (1.85, 1.38), (2.45, 2.6),
                          (end - 2.6, 2.6), (end - 1.7, 1.3), (end - 1.15, 1.03), (end - .75, 1)])
    art = group('<use xlink:href="#art" x="-844" y="-240"/>', zoom, 844, 240)
    headline = group('<use xlink:href="#headline"/>',
                     f.tf("translate", [(1.45, (0, 0)), (1.85, (-68, 0)), (2.32, (-700, 0)),
                                        (end - 2, (-700, 0)), (end - 1.42, (-39, 0)), (end - 1, (0, 0))]))
    orbit = group('<use xlink:href="#orbit" x="-844" y="-240"/>',
                  f.tf("rotate", [(.6, 0), (2.5, -52), (end - 2.5, -52), (end - .7, 0)]), 844, 240)
    ball = (f.anim("cx", [(.7, x), (1.4, x + 29), (1.9, 784), (2.3, 540),
                          (end - 2.13, 540), (end - 1.58, 805), (end - 1.1, x + 5), (end - .75, x)])
            + f.anim("cy", [(.7, y), (1.4, y - 34), (1.9, 182), (2.5, 240),
                            (end - 2.13, 240), (end - 1.58, 168), (end - 1.1, y - 7), (end - .75, y)])
            + f.anim("r", [(.7, r), (1.42, r * 1.3), (1.78, 133), (2.3, 710), (end - 2.13, 710),
                           (end - 1.65, 205), (end - 1.34, 62), (end - 1.03, r * .93), (end - .75, r)]))
    return orbit + art + headline + '<use xlink:href="#brand"/>' + circle(*dot, "green", ball)


def language(f: Film) -> str:
    # Concentric type, rotating control-flow dial and a Python prompt on solid green.
    dial = circle(0, 0, 254, "night") + ring(225, "green", 3)
    dial += group(ring(203, "white", 25, "3 17") + ring(167, "green", 22, "277 42 44 33"),
                  f.tf("rotate", [(1.9, -124), (3.4, 15), (5.9, 72)]))
    dial += group(ring(129, "cyan", 6, "325 44 12 24") + circle(-129, 0, 13, "white"),
                  f.tf("rotate", [(2, 120), (5.8, -145)]))
    dial += f.pop(2.42, line("M-64-47 -14 0 -64 47M0 47H68", "white", 19))
    dial += group('<rect width="20" height="19" class="green"/>',
                  f.tf("translate", [(2.6, (6, 38)), (3, (77, 38)), (4.6, (77, 38)), (5.35, (8, 38))]))
    dial_zoom = f.tf("scale", [(1.84, .04), (2.42, 1.06), (2.92, .91), (5, 1.01), (5.85, 1.22)])
    body = group(dial, dial_zoom, 927, 222)
    body += '<g class="night">'
    body += f.reveal(2.3, text(48, 115, "AGENT RUNTIME", 36), -100, 33)
    body += f.reveal(2.36, text(40, 259, "Humanize", 130), 0, 110)
    body += f.reveal(2.6, text(49, 341, "Program the flow in Python.", 46, 700))
    body += '</g>'
    for i, length in enumerate((405, 236, 340)):
        body += f.reveal(2.9 + .14 * i, line(f"M{52 + 42 * i} {387 + i * 22}h{length}", "night", 10), -310, 0)
    return body


def dispatch(f: Film) -> str:
    """The same task fans out into concurrent roles and rejoins at the far hub."""
    body = paper() + f.reveal(5.14, text(44, 100, "Run agents in parallel.", 82), -140, 0)
    body += f.reveal(5.38, '<path class="green" d="M900 0h95l-46 138h-95Z"/>'
                     '<path class="cyan" d="M1006 0h37l-46 138h-37Z"/>', 30, -90)
    wires, agents, pulses = "", "", ""
    for i, (label, icon) in enumerate([
        ("Build", "M-7-14 -21 0 -7 14M7-14 21 0 7 14"),
        ("Test", "M-19 0 -5 14 20-14"),
        ("Review", "M-8-16a15 15 0 1 0 .1 0M3 9 18 24"),
    ]):
        y = 280 + (i - 1) * 108
        start = 5.45 + .12 * i
        wire = f"M118 280H224L332 {y}H748L856 280H962"
        wires += line(wire, "ink", 5, f.anim("stroke-dasharray", [(start, (0, 1200)), (start + .95, (1200, 1200))]))
        for j in range(2):
            t = start + .15 + j * 1.25
            journey = [(t, (118, 280)), (t + .21, (224, 280)), (t + .44, (332, y)),
                       (t + 1.1, (748, y)), (t + 1.33, (856, 280)), (t + 1.52, (962, 280))]
            pulses += group(circle(0, 0, 14, ("cyan", "green")[j]), f.tf("translate", journey))
        block = ('<path d="M-148-40H175L148 40H-175Z" class="ink"/>'
                 + group(line(icon, "green", 7), x=-94)
                 + f'<g class="paper">{text(-42, 16, label, 48)}</g>')
        agents += group(f.pop(start + .39, block), x=540, y=y)
        for x, dt in [(332, .2), (748, .6)]:
            agents += group(f.pop(start + dt, circle(0, 0, 7, "ink")), x=x, y=y)
    body += wires + pulses + agents
    for x, start, sign in [(118, 5.2, 1), (962, 6.23, -1)]:
        hub = (circle(0, 0, 74, "paper") + ring(71, "ink", 4, "60 12")
               + circle(0, 0, 52, "green") + circle(0, 0, 19, "night"))
        spin = f.tf("rotate", [(start, 0), (9.1, sign * 202)])
        body += group(f.pop(start, group(hub, spin)), x=x, y=280)
    return body


def camera(t: float) -> Camera:
    dive = ease(t, 11.86, 12.72)
    depth = ease(t, 8.95, 10.12) - dive
    spread = ease(t, 9.15, 10.63)
    return Camera(depth, 1.69 - .86 * spread + .67 * dive, -99 + 93 * spread - 30 * dive,
                  120 * spread * (1 - dive), -.12 * depth + .31 * ease(t, 10.1, 12.75))


def environments(f: Film) -> str:
    """Project the same ribbon, lane labels and moving jobs through a single camera."""
    body = paper() + '<path d="M540 0H1080V480H380Z" fill="url(#dots)" opacity=".48"/>'
    body += f.reveal(8.81, text(46, 132, "Choose", 82) + text(46, 216, "where to", 82)
                     + text(46, 300, "run.", 82), -80, 30)
    body += f.reveal(9.16, line("M50 359H218L290 335", "green", 14)
                     + circle(290, 335, 22, "cyan"), -150, 50)

    def face(vertices: list, colour: str) -> str:
        def points(t: float) -> tuple:
            view = camera(t)
            return tuple(v for x, y, z in vertices for v in view.project(x, y + lane * view.spread, z)[:2])
        pts = samples(points, 8.5, 13.25)
        return (f'<polygon points="{_fmt(pts[0][1])}" class="{colour}">'
                f'{f.anim("points", pts)}</polygon>\n')

    rails, names = "", ""
    for lane, label in zip((-1, 0, 1), ("Local", "Container", "Cluster")):
        rail = (
            face([(-188, 34, 0), (188, 34, 0), (188, 34, -33), (-188, 34, -33)], "side")
            + face([(-188, -34, 0), (-188, 34, 0), (-188, 34, -33), (-188, -34, -33)], "cyan")
            + face([(-188, -34, 0), (188, -34, 0), (188, 34, 0), (-188, 34, 0)], "ink")
            + face([(-162, -3, 0), (162, -3, 0), (162, 3, 0), (-162, 3, 0)], "paper")
        )

        def job(t: float) -> tuple:
            view = camera(t)
            start = 9.38 + .28 * lane
            x, y, k = view.project(-156 + 312 * ease(t, start, start + 2.96), lane * view.spread, 0)
            return x, y - 24 * k * view.depth, 24 * k

        path = samples(job, 8.5, 13.25)
        rail += circle(0, 0, 0, "green", "".join(
            f.anim(attr, [(t, pos[i]) for t, pos in path]) for i, attr in enumerate(("cx", "cy", "r"))))
        if lane:
            rail = group(rail, f.anim("opacity", [(9.15, 0), (9.25, 1), (12.45, 1), (12.65, 0)]))
        rails += rail
        # Screen-facing labels follow the projected near end, not the page.
        def anchor(t: float) -> tuple:
            view = camera(t)
            x, y, _ = view.project(-188, lane * view.spread, 0)
            return x - 33, y + 17

        pin = (f'<g text-anchor="end">{text(-19, 9, label, 37)}</g>' + circle(0, 0, 7, "green"))
        names += group(f.reveal(10.24 + lane * .12, pin, -15, 0), f.tf("translate", samples(anchor, 9.5, 12.5)))
    return body + rails + group(names, f.anim("opacity", [(11.84, 1), (12.06, 0), (f.T - .5, 0), (f.T, 1)]))


def budgets(f: Film) -> str:
    """A parent's ring divides into three child allowances, contained by the same limit."""
    body = paper("night") + '<path d="M0 0H570L410 480H0Z" fill="url(#hatch)"/>'
    dial = circle(0, 0, 204, "night") + ring(212, "white", 2)
    dial += group(ring(191, "cyan", 17, "3 12"), f.tf("rotate", [(12.4, -45), (16.65, 67)]))
    dial += ring(155, "green", 24)
    child = circle(0, 0, 48, "night") + ring(46, "white", 6) + ring(32, "green", 13, "120 81")
    for i in range(3):
        start = 13.24 + .1 * i
        # The budget is partitioned, rather than duplicated on every lane.
        arc = ring(155, "night", 25, "12 962")
        dial += group(arc, f.tf("rotate", [(13.15, -90), (13.95, -90 + i * 120), (16.6, -15 + i * 120)]))
        turn = f.tf("rotate", [(start, i * 120), (14.4, 72 + i * 120), (16.7, 237 + i * 120)])
        radial = f.tf("translate", [(start, (0, 0)), (start + .48, (0, -93)), (15.8, (0, -84)), (16.7, (0, 0))])
        inner = group(child, f.tf("rotate", [(start, 0), (16.6, -490)]))
        dial += group(group(f.pop(start, inner), radial), turn)
    dial += f.pop(12.88, circle(0, 0, 26, "cyan") + circle(0, 0, 9, "night"))
    scale = f.tf("scale", [(12.51, 2.6), (13.1, .91), (13.42, 1), (16, 1.06), (16.68, 1.7)])
    body += group(dial, scale, 269, 240)
    body += '<g class="white">' + f.reveal(12.93, text(555, 176, "One budget.", 81), 100, -33)
    body += f.reveal(13.38, text(559, 259, "Shared across", 61) + text(559, 326, "subflows.", 61), 100, -33)
    return body + '</g>' + f.reveal(13.72, line("M561 369H955", "green", 14), 390, 0)


def recovery(f: Film) -> str:
    """Lay down a trace, rewind to the saved state and branch from that exact node."""
    body = paper()
    body += f.reveal(16.36, text(48, 102, "Resume from a checkpoint.", 73), -90, 30)
    body += '<path d="M0 173H1080V412H0Z" fill="url(#dots)"/>'
    body += line("M0 313H1080", "mute", 3)
    body += line("M0 313H490L820 203H1080", "cyan", 7,
                 f.anim("stroke-dasharray", [(18.85, (0, 1200)), (19.94, (1200, 1200))]))
    for i, x in enumerate((95, 226, 358, 490, 622, 754, 886)):
        shape = (circle(0, 0, 31, "ink") + circle(0, 0, 13, "paper") if x != 490
                 else '<path d="M0-57 57 0 0 57-57 0Z" class="ink"/>' + circle(0, 0, 29, "green"))
        body += group(f.pop(16.63 + i * .155, shape), x=x, y=313)
    # Keep the abandoned path as context; only the live branch turns green.
    body += line("M0 313H490", "green", 9, f.anim("stroke-dasharray", [(16.65, (0, 500)), (17.35, (500, 500))]))
    progress = [(16.6, (0, 313)), (17.35, (490, 313)), (17.95, (886, 313)), (18.23, (886, 313)),
                (18.8, (490, 313)), (19.07, (490, 313)), (19.66, (820, 203)), (20.37, (1080, 203))]
    body += group(circle(0, 0, 27, "green") + circle(0, 0, 9, "night"), f.tf("translate", progress))
    for i in range(3):
        start = 18.6 + i * .13
        wave = f.anim("r", [(start, 28), (start + .74, 125)])
        fade = f.anim("opacity", [(start, 0), (start + .12, 1), (start + .74, 0)])
        body += f'<circle cx="490" cy="313" fill="none" stroke-width="4" class="line-green">{wave}{fade}</circle>'
    body += f.reveal(17.18, text(432, 443, "Save", 42))
    rewind = f.anim("opacity", [(17.92, 0), (18.12, 1), (18.83, 1), (19.16, 0)])
    body += group('<path d="M0 0 47-30V30ZM47 0 94-30V30Z" class="ink"/>', rewind, 718, 219)
    body += f.reveal(19.17, text(750, 443, "Continue", 42))
    return body


def fleet(f: Film) -> str:
    """Pull back from one worker to a field of connected, concurrently active machines."""
    body = paper("night")
    tile = ('<path d="M-42 0 0 14 42 0V21L0 35-42 21Z" class="cyan"/>'
            '<path d="M0 14 42 0V21L0 35Z" class="green"/>'
            '<path d="M-42 0 0-14 42 0 0 14Z" class="white"/>'
            '<path d="M-20 0 0-7 20 0 0 7Z" class="night"/>')
    body += f'<defs><g id="worker">{tile}</g></defs>'
    links, workers = "", ""
    for i in range(-5, 6):
        links += line(f"M{i * 65 - 325} {i * 42 + 210}l650-420M{i * 65 - 325} {i * 42 - 210}l650 420",
                      "cyan", 2)
        for j in range(-5, 6):
            x, y = (i + j) * 65, (i - j) * 42
            if abs(y) > 295:
                continue
            t = 20.38 + .215 * max(abs(i), abs(j)) + .04 * (i + j)
            rise = f.tf("translate", [(t, (0, 24)), (t + .31, (0, -11)), (t + .6, (0, 0)),
                                      (t + 1, (0, -13)), (t + 1.45, (0, 0))])
            unit = f.pop(t, '<use xlink:href="#worker"/>' + circle(0, 0, 6, "green"))
            workers += group(unit, rise, x, y)
    zoom = f.tf("scale", [(20.12, 8), (20.6, 4), (21.1, 1.8), (21.82, 1.04), (23.52, .81)])
    pan = f.tf("translate", [(20.12, (550, 225)), (21.5, (590, 226)), (24.1, (737, 264))])
    body += group(group(f'<g opacity=".56">{links}</g>{workers}', zoom), pan)
    title = ('<path d="M0 0H444L284 480H0Z" class="green"/>'
             f'<g class="night">{text(38, 212, "Scale", 98)}{text(38, 307, "out.", 98)}</g>')
    return body + f.reveal(20.86, title, -480, 0)


# The project reels use offsets from their own entrance, not a second animation clock.
# Each has one visual verb and a single short description. Sources are in README.md.
def caption(f: Film, t: float, name: str, size: int, first: str, second: str,
            x: int = 50, colour: str = "ink") -> str:
    title = f.reveal(t + .28, text(x - 5, 203, name, size), -78, 26)
    description = f.reveal(t + .57, text(x, 294, first, 51, 700) + text(x, 351, second, 51, 700))
    return f'<g class="{colour}">{title}{description}</g>'


def flowverse(f: Film, t: float) -> str:
    """Fan out a catalogue of flows, then pull the selected entry forward."""
    body = paper() + '<path d="M681 0H1080V480H521Z" fill="url(#dots)"/>'
    body += caption(f, t, "Flowverse", 105, "Discover reusable", "Humanize flows.")
    body += f.reveal(t + .72, line("M52 397H382L477 365", "green", 10), -200, 0)
    cards = ""
    for i in range(5):
        at = t + .24 + .13 * i
        colour = ("ink", "cyan", "ink", "green", "ink")[i]
        contrast = "paper" if colour == "ink" else "night"
        card = (f'<rect x="-100" y="-280" width="200" height="324" class="{colour}"/>'
                + line("M-68-247H48M-68-225H8M-68-35H66", contrast, 8)
                + line("M-52-123H-26L11-160H52M-26-123 11-86H52", contrast, 6))
        for x, y in ((-52, -123), (52, -160), (52, -86)):
            card += circle(x, y, 13, contrast)
        card += circle(0, 0, 18, contrast)
        angle = (i - 2) * 19
        fan = f.tf("rotate", [(at, 0), (at + .69, angle), (t + 2.02, angle),
                              (t + 2.79, angle * .28), (t + 4.5, angle * .65)])
        lift = f.tf("translate", [(at, (0, 420)), (at + .55, (0, -9)), (at + .8, (0, 0)),
                                  (t + 2.1, (0, 0)), (t + 2.85, (0, -52 if i == 4 else 56))])
        cards += group(group(card, lift), fan)
    scale = f.tf("scale", [(t + .4, .83), (t + 1.8, 1), (t + 3.1, 1.09), (t + 4.5, 1.02)])
    return body + group(cards, scale, 812, 391)


def rlcr(f: Film, t: float) -> str:
    """Orbit the draft through planning, implementation and review."""
    body = paper("green") + '<path d="M547 0H1080V480H387Z" class="night"/>'
    body += f.reveal(t + .28, f'<g class="night">{text(43, 284, "RLCR", 134)}</g>', -270, 0)
    dial = ring(151, "white", 5) + ring(192, "cyan", 12, "3 17")
    for i in range(3):
        dial += f'<g transform="rotate({i * 120})"><path class="white" d="M151-38l-17-36h34Z"/></g>'
    dial += group(circle(0, -151, 28, "green") + circle(0, -151, 10, "night"),
                  f.tf("rotate", [(t + .46, 0), (t + 1.28, 120), (t + 1.62, 120),
                                  (t + 2.43, 240), (t + 2.77, 240), (t + 3.64, 360), (t + 4.65, 480)]))
    body += group(f.pop(t + .14, dial), x=746, y=240)
    for i, label in enumerate(("Plan", "Build", "Review")):
        at = t + .42 + i * 1.08
        title = f'<g class="white" text-anchor="middle">{text(746, 262, label, 66)}</g>'
        phase = f.reveal(at, title, 0, 36)
        if i < 2:
            phase = group(phase, f.anim("opacity", [(at + .85, 1), (at + 1.08, 0), (f.T - 1, 0), (f.T, 1)]))
        body += phase
    return body


def flame_chase(f: Film, t: float) -> str:
    """The baton crosses fresh session boundaries while the repository persists."""
    body = paper() + f.reveal(t + .24, text(46, 111, "Flame-Chase", 99), -150, 0)
    body += f.reveal(t + .45, text(52, 181, "Fresh sessions. One shared repository.", 49, 700))
    body += '<path d="M0 260H1080V440H0Z" fill="url(#dots)"/>'
    body += line("M0 345H1080", "ink", 8)
    path = []
    for i in range(5):
        x, at = 116 + i * 212, t + .68 + .74 * i
        gate = (circle(0, 0, 71, "paper") + ring(67, "ink", 8)
                + group(ring(52, "cyan", 12, "122 41"), f.tf("rotate", [(at, 0), (at + .8, 180)])))
        body += group(f.pop(at - .33, gate), x=x, y=345)
        path += [(at, (x, 345)), (at + .21, (x, 345))]
        if i < 4:
            path += [(at + .33, (x + 39, 283)), (at + .47, (x + 106, 257)), (at + .61, (x + 173, 283))]
    baton = circle(0, 0, 39, "green") + line("M-15 0H15M0-15 15 0 0 15", "night", 8)
    return body + group(f.pop(t + .4, baton), f.tf("translate", path))


def hma(f: Film, t: float) -> str:
    """Alternating agents add their work to a single persistent stack."""
    body = paper("night") + '<path d="M0 0H522L362 480H0Z" fill="url(#hatch)"/>'
    body += caption(f, t, "HMA", 142, "Agents take turns", "on ML experiments.", 555, "white")
    stack = ""
    for i in range(5):
        at = t + .35 + i * .67
        sign = 1 if i % 2 else -1
        colour = "cyan" if i % 2 else "green"
        tile = (f'<path class="{colour}" d="M-160 0 0-54 160 0 0 54Z"/>'
                + line("M-160 9 0 63 160 9", "white", 5)
                + line("M-84 0 0-28 84 0M0-28V28", "night", 5)
                + circle(0, 28, 10, "night"))
        handoff = f.tf("translate", [(at, (sign * 125, -160)), (at + .35, (0, -83)),
                                     (at + .59, (0, 4)), (at + .68, (0, 0))])
        stack += group(f.reveal(at, tile, 0, 0), handoff, 260, 365 - i * 57)
    return body + stack


def kda(f: Film, t: float) -> str:
    body = paper() + '<path d="M0 0H579L419 480H0Z" class="ink"/>'
    body += caption(f, t, "KDA", 139, "Design and tune", "GPU kernels.", 590)
    array = ""
    for i in range(4):
        for j in range(4):
            at = t + .22 + .115 * (i + j)
            colour = ("green", "cyan", "paper")[(i + 2 * j) % 3]
            tile = f'<path d="M0-21 46-6 0 9-46-6Z" class="{colour}"/>'
            tile += line("M-46 1 0 16 46 1", colour, 5)
            lift = f.tf("translate", [(at + .41, (0, 0)), (at + .85, (0, -28)), (at + 1.42, (0, 0)),
                                      (at + 2.13, (0, 0)), (at + 2.62, (0, -40)), (at + 3.27, (0, 0))])
            array += group(f.pop(at, tile), lift, (i - j) * 48, (i + j - 3) * 30)
    zoom = f.tf("scale", [(t, 2.5), (t + 1.25, 1.1), (t + 3.5, 1.24), (t + 4.6, .8)])
    return body + group(array, zoom, 250, 251)


def qda(f: Film, t: float) -> str:
    """Snap a continuous signal to discrete levels as the scan head passes."""
    body = paper("night") + f.reveal(t + .18, f'<g class="green">{text(45, 130, "QDA", 122)}</g>', -110, 0)
    body += f.reveal(t + .43, f'<g class="white">{text(352, 117, "LLM quantization recipes", 58)}</g>')
    # The same waveform is smooth ahead of the scan and stepped behind it.
    smooth, stepped = [], []
    for i in range(73):
        x = i * 15
        y = 313 + 95 * math.sin(i * .215) + 26 * math.cos(i * .38)
        level = 193 + 48 * round((y - 193) / 48)
        smooth.append(f"{x} {n(y)}")
        stepped.append(f"H{x}V{level}" if i else f"M0 {level}")
    body += line("M" + " ".join(smooth), "cyan", 16)
    scan = [(t + .56, -20), (t + 3.86, 1110)]
    clip = f.anim("width", [(at, x + 20) for at, x in scan])
    body += f'<clipPath id="quantized"><rect x="-20" width="0" height="480">{clip}</rect></clipPath>'
    body += ('<g clip-path="url(#quantized)"><rect y="161" width="1080" height="319" class="night"/>'
             + line("".join(stepped), "green", 20) + '</g>')
    needle = line("M0 161V455", "white", 4) + circle(0, 161, 12, "white")
    return body + group(needle, f.tf("translate", [(at, (x, 0)) for at, x in scan]))


def hoa(f: Film, t: float) -> str:
    """Construct a geometry problem with a compass and straightedge."""
    body = paper("green") + caption(f, t, "HOA", 142, "Olympiad problems", "in math and science.", 48, "night")
    centre = (800, 240)
    compass = circle(0, 0, 211, "night") + ring(194, "white", 3, "2 15")
    drawing = f.anim("stroke-dasharray", [(t + .42, (0, 1160)), (t + 2.22, (1160, 1160))])
    compass += f'<circle r="168" stroke-width="4" fill="none" class="line-cyan">{drawing}</circle>'
    hand = line("M0 0H168", "green", 6) + circle(168, 0, 13, "green")
    compass += group(hand, f.tf("rotate", [(t + .42, 0), (t + 2.06, 360), (t + 3.9, 480)]))
    for i, d in enumerate(("M168 0 -84 145", "M-84 145 -84-145", "M-84-145 168 0", "M-84 0H168")):
        at = t + 1.29 + i * .44
        compass += line(d, "white", 6, f.anim("stroke-dasharray", [(at, (0, 320)), (at + .48, (320, 320))]))
    for x, y in ((168, 0), (-84, 145), (-84, -145), (0, 0)):
        compass += group(f.pop(t + 1.3, circle(0, 0, 12, "green")), x=x, y=y)
    return body + group(f.pop(t + .15, compass), f.tf("rotate", [(t, 0), (t + 4.5, -54)]), *centre)


def proof_agents(f: Film, t: float) -> str:
    body = paper() + '<path d="M685 0H1080V480H525Z" fill="url(#dots)" opacity=".5"/>'
    body += f.reveal(t + .23, text(44, 161, "Humanize", 89) + text(44, 248, "Proof Agents", 86))
    body += f.reveal(t + .56, text(50, 345, "Formal proofs in Lean.", 46, 700))
    tree, nodes = "", ""
    for level in range(4):
        count = 2 ** level
        for i in range(count):
            x = (i + .5) * 460 / count - 230
            y = 99 * level
            start = t + .44 + .39 * level + i * .06
            if level:
                parent = x + (1 if i % 2 == 0 else -1) * 230 / count
                draw = f.anim("stroke-dasharray", [(start - .29, (0, 190)), (start, (190, 190))])
                tree += line(f"M{n(parent)} {y - 99}L{n(x)} {y}", "ink", 5, draw)
            node = circle(0, 0, 24, "ink") + circle(0, 0, 11, "paper")
            node += f.pop(t + 2.32 + (3 - level) * .43 + i * .052, circle(0, 0, 21, "green"))
            nodes += group(f.pop(start, node), x=x, y=y)
    return body + group(tree + nodes, x=815, y=88)


def storyboard(dot: tuple[float, float, float]) -> str:
    f = Film()
    # Each scene owns the whole frame. It remains live under the following diagonal wipe.
    features = [
        ("dispatch", 5.05, dispatch, None),
        ("environments", 8.55, environments, (962, 280)),
        ("budgets", 12.45, budgets, None),
        ("recovery", 16.11, recovery, (269, 240)),
        ("fleet", 20.06, fleet, (967, 203)),
    ]
    projects = [
        ("flowverse", 23.51, flowverse, None),
        ("rlcr", 27.65, rlcr, (812, 391)),
        ("flame-chase", 31.81, flame_chase, None),
        ("hma", 36.04, hma, (964, 345)),
        ("kda", 40.18, kda, None),
        ("qda", 44.24, qda, (250, 251)),
        ("hoa", 48.46, hoa, None),
        ("proof-agents", 52.79, proof_agents, (800, 240)),
    ]
    shots = [(name, start, draw(f), origin) for name, start, draw, origin in features]
    shots.extend((name, start, draw(f, start), origin) for name, start, draw, origin in projects)
    body = opening(f, dot)
    language_window = f.anim("display", [(0, "none"), (1.93, "inline"), (5.6, "none")])
    body += f'<g id="language" display="none">{language_window}{language(f)}</g>'
    for (name, start, scene, origin), stop in zip(shots, [s[1] for s in shots[1:]] + [f.T - 2.65]):
        body += f.shot(name, start, stop, scene, origin)
    # The final disc fills the frame at exactly the radius where the opening layer takes over.
    shutter = f.anim("r", [(f.T - 2.86, 0), (f.T - 2.62, 120), (f.T - 2.17, 710)])
    body += group(circle(540, 240, 0, "green", shutter),
                  f.anim("display", [(0, "none"), (f.T - 2.86, "inline"), (f.T - 2.13, "none")]))
    return body


def film(theme: str, logo: Logo, *, still: bool = False) -> str:
    palette = {**THEMES[theme], "night": "#141a1f", "white": "#e8f0f2"}
    colours = "".join(f".{key}{{fill:{colour}}}.line-{key}{{stroke:{colour}}}" for key, colour in palette.items())
    art, dot = poster(logo)
    title = text(48, 225, HEADLINE[0], 65) + text(48, 298, HEADLINE[1], 65)
    cover = ('<use xlink:href="#orbit"/><use xlink:href="#art"/><use xlink:href="#headline"/>'
             + circle(*dot, "green"))
    motion_css = ""
    body = cover + '<use xlink:href="#brand"/>'
    if not still:
        motion_css = ('.poster{display:none}@media (prefers-reduced-motion:reduce)'
                      '{.poster{display:inline}.motion{display:none}}')
        body = f'<g class="poster">{body}</g>\n<g class="motion">{storyboard(dot)}</g>'
    return (
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-labelledby="title"><title id="title">{esc(ALT)}</title>\n'
        f'<style>{colours}svg{{fill:{palette["ink"]};font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}}'
        f'.glyph,.rule,.cross{{fill:none;stroke:{palette["ink"]}}}'
        f'.side{{fill:{palette["alt"]};stroke:{palette["ink"]};stroke-width:2}}'
        '.glyph{stroke-width:13}.rule{stroke-width:1.5;opacity:.6}.cross{stroke-width:3}'
        f'{motion_css}</style>\n'
        f'<defs><g id="brand">{brand()}</g><pattern id="dots" width="10" height="10" patternUnits="userSpaceOnUse">'
        '<circle cx="5" cy="5" r="1.35" class="ink" opacity=".45"/></pattern>'
        '<pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(18.435)">'
        '<path d="M0 0V14" stroke="#76b900" stroke-width="4" opacity=".55"/></pattern>'
        f'<g id="art">{art}</g><g id="headline">{title}</g><g id="orbit">'
        '<circle cx="844" cy="240" r="220" fill="url(#dots)"/>'
        '<circle cx="844" cy="240" r="203" fill="none" class="rule"/>'
        '<path d="M634 37h22m-11-11v22M1022 451h22m-11-11v22" class="cross"/>'
        '</g></defs>\n<rect width="100%" height="100%" class="paper"/>'
        f'{body}</svg>\n'
    )


README = """<a href="{site}">
  <picture>
    <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="./humanfia-poster-dark.svg">
    <source media="(prefers-reduced-motion: reduce)" srcset="./humanfia-poster-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="./humanfia-portfolio-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./humanfia-portfolio-light.svg">
    <img src="./humanfia-portfolio-light.svg" width="100%" alt="{alt}" />
  </picture>
</a>
"""


def main() -> None:
    source = os.environ.get("SITE", SITE).rstrip("/")
    data = fetch_bytes(source + "/logo.svg")
    if not data:
        sys.exit("gen_portfolio: missing logo; leaving the profile as it is")
    logo = parse_logo(data.decode("utf-8"))
    if not logo.body or not logo.dot:
        sys.exit("gen_portfolio: missing mark or dot; leaving the profile as it is")
    themes = [os.environ["THEME"]] if os.environ.get("THEME") else THEMES
    outputs = {f"humanfia-portfolio-{theme}.svg": film(theme, logo) for theme in themes}
    outputs.update({f"humanfia-poster-{theme}.svg": film(theme, logo, still=True) for theme in themes})
    outputs["README.md"] = README.format(site=SITE, alt=esc(ALT))
    for name, content in outputs.items():
        (PROFILE / name).write_text(content, encoding="utf-8")
        print(f"wrote {name} ({len(content.encode()) // 1024} KB)")


if __name__ == "__main__":
    main()
