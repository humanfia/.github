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
# Editorial copy, not scraped site text. See the public papers linked in README.md.
APPLICATIONS = (("KDA", "GPU kernel design"), ("Humanize Proof Agents", "Lean proofs"))
ALT = "Humanfia: We build the flow around the agents. Humanize runs agent workflows written in Python."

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

    T = 30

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


def ease(t: float, start: float, stop: float) -> float:
    u = min(1., max(0., (t - start) / (stop - start)))
    return u * u * (3 - 2 * u)


def samples(fn: Callable, start: float = 2, stop: float = 29) -> list:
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
    lift: float
    turn: float

    def project(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        # A front-on ribbon follows the H's 1:3 slope. As it tips, the far end recedes.
        c, s = math.cos(self.turn), math.sin(self.turn)
        x, y = c * x - s * y, s * x + c * y
        k = self.zoom / (1 + self.depth * (.00065 * x - .00085 * y - .0004 * z))
        return (798 + self.pan + k * (x + (.63 + .35 * self.lift) * y * self.depth),
                221 + k * ((.82 - .22 * self.lift) * y - x / 3 - z * self.depth), k)


def camera(t: float) -> Camera:
    depth = ease(t, 4.6, 7) - ease(t, 25.6, 27.5)
    wide = ease(t, 5.3, 9) - ease(t, 25.5, 27.8)
    close = ease(t, 11.4, 13.6) - ease(t, 16, 18.6)
    spread = ease(t, 6.8, 9) - ease(t, 18.3, 20.6)
    lift = ease(t, 20.6, 22.6) - ease(t, 25, 26.8)
    turn = .32 * (ease(t, 21, 25.35) - ease(t, 25.35, 27))
    return Camera(depth, 1.28 - .42 * wide + .77 * close + .04 * lift,
                  114 * close + 28 * lift, 118 * spread, lift, turn)


def runner(t: float, lane: int) -> tuple[float, float, float]:
    view = camera(t)
    # The centre agent pauses at its checkpoint while the others continue.
    progress = (ease(t, 8.8, 13) + ease(t, 15, 18) if lane == 0
                else 2 * ease(t, 8.8 + .45 * lane, 17 - .6 * lane))
    x = -151 + 151 * progress - 151 * ease(t, 20.6, 22.6)
    x += 125 * ease(t, 25, 26.8)
    height = 89 * view.lift
    px, py, k = view.project(x, lane * view.spread, height)
    radius = 23 * k
    return px, py - radius * view.depth, radius


def track(clock: Film, lane: int) -> str:
    """A strip of paper opens into a beam. Animate the same four corners of each face."""
    def face(vertices: list, colour: str, start: float = 3, stop: float = 28) -> str:
        def points(t: float) -> tuple:
            view = camera(t)
            # On the merge, the rails widen into a stack of computing planes.
            return tuple(v for x, y, z in vertices for v in view.project(
                x * (1 - .29 * view.lift), y * (1 + 2.5 * view.lift) + lane * view.spread,
                z + lane * 89 * view.lift)[:2])
        pts = samples(points, start, stop)
        return (f'<polygon points="{_fmt(pts[0][1])}" class="{colour}">'
                f'{clock.anim("points", pts)}</polygon>\n')

    # The two extra lanes are hidden when coincident. The top face covers shared edges.
    body = (
        face([(-188, 32, 0), (188, 32, 0), (188, 32, -36), (-188, 32, -36)], "side")
        + face([(-188, -32, 0), (-188, 32, 0), (-188, 32, -36), (-188, -32, -36)], "cyan")
        + face([(-188, -32, 0), (188, -32, 0), (188, 32, 0), (-188, 32, 0)], "ink")
    )
    markings = (face([(-157, -2, 0), (157, -2, 0), (157, 2, 0), (-157, 2, 0)], "paper")
                + face([(-5, -32, 0), (5, -32, 0), (5, 32, 0), (-5, 32, 0)], "cyan"))
    body += f'<g>{clock.anim("opacity", [(20.6, 1), (21.5, 0), (26, 0), (26.8, 1)])}{markings}</g>'
    if lane == 1:
        grid = ""
        for x in (-94, 0, 94):
            grid += face([(x - 2, -32, 0), (x + 2, -32, 0), (x + 2, 32, 0), (x - 2, 32, 0)], "paper", 21, 26)
        for y in (-16, 0, 16):
            grid += face([(-188, y - .5, 0), (188, y - .5, 0), (188, y + .5, 0), (-188, y + .5, 0)], "paper", 21, 26)
        body += f'<g opacity="0">{clock.anim("opacity", [(21.5, 0), (22.6, 1), (25, 1), (26, 0)])}{grid}</g>'
    if not lane:
        return body
    visible = [(6.8, 0), (7.05, 1), (11.5, 1), (13.5, .12), (16, .12), (18.5, 1),
               (20.35, 1), (20.6, 0), (20.85, 1), (26.55, 1), (26.8, 0)]
    return f'<g opacity="0">{clock.anim("opacity", visible)}{body}</g>'


def moving_dot(clock: Film, dot: tuple[float, float, float], lane: int) -> str:
    def position(t: float) -> tuple:
        travel = ease(t, 2.2, 4.4) - ease(t, 26.6, 28.7)
        x, y, r = (a + (b - a) * travel for a, b in zip(dot, runner(t, lane)))
        return x, y - 260 * travel * (1 - travel), r + 48 * travel * (1 - travel)

    path = samples(position, 6.75, 20.75) if lane else samples(position)
    motion = "".join(clock.anim(attr, [(t, values[i]) for t, values in path])
                     for i, attr in enumerate(("cx", "cy", "r")))
    if lane:
        motion += clock.anim("opacity", [(6.8, 0), (7.8, 1), (11.5, 1), (13.5, .3),
                                         (16, .3), (18.5, 1), (19.8, 1), (20.6, 0)])
        return circle(*dot, "green", motion)

    # A pulse and a small pause/play cutout mark the checkpoint in close-up.
    follow = clock.tf("translate", [(t, v[:2]) for t, v in path if 12 <= t <= 17])
    pause = clock.anim("opacity", [(13, 0), (13.35, 1), (14.75, 1), (15, 0)])
    resume = clock.anim("opacity", [(15, 0), (15.25, 1), (15.85, 1), (16.2, 0)])
    pulse = clock.anim("r", [(13, 37), (13.55, 72), (14.2, 88)])
    fade = clock.anim("opacity", [(13, 0), (13.2, 1), (14.2, 0)])
    return (circle(*dot, "green", motion)
            + f'<g fill="#141a1f">{follow}'
            + f'<circle fill="none" stroke="#76b900" stroke-width="3" opacity="0">{pulse}{fade}</circle>'
            + f'<path opacity="0" d="M-13-15h9v30h-9zM4-15h9v30H4z">{pause}</path>'
            + f'<path opacity="0" d="M-10-17 17 0-10 17Z">{resume}</path></g>')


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


def captions(clock: Film) -> str:
    def cue(start: float, stop: float, body: str) -> str:
        opacity = clock.anim("opacity", [(start, 0), (start + .35, 1), (stop - .3, 1), (stop, 0)])
        slide = clock.tf("translate", [(start, (18, 18)), (start + .2, (3, 3)),
                                       (start + .45, (0, 0)), (stop - .3, (0, 0)), (stop, (-9, -9))])
        return f'<g opacity="0">{opacity}{slide}{body}</g>\n'

    copy = cue(3.5, 20.95, text(51, 171, "Humanize", 42)
               + '<path d="M53 185h195" stroke="#76b900" stroke-width="6"/>')
    for start, stop, first, second in [
        (3.5, 7.5, "Write flows", "in Python."),
        (7.5, 11.9, "Run agents", "in parallel."),
        (11.9, 15, "Pause at a", "checkpoint."),
        (15, 18.1, "Resume", "from there."),
        (18.1, 20.95, "Merge the", "branches."),
    ]:
        copy += cue(start, stop, text(48, 258, first, 68) + text(48, 327, second, 68))
    for i, (name, subject) in enumerate(APPLICATIONS):
        y = 180 + 114 * i
        copy += cue(21 + i * .3, 26.5, text(51, y, name, 45) + text(52, y + 43, subject, 35, 500))
    return copy


def storyboard(dot: tuple[float, float, float]) -> str:
    clock = Film()
    headline = clock.anim("opacity", [(2.95, 1), (3.5, 0), (27.75, 0), (28.4, 1)])
    cover = clock.anim("opacity", [(3, 1), (3.65, 0), (27.15, 0), (27.85, 1)])
    zoom = clock.tf("scale", [(2.2, 1), (2.7, 1.04), (3.25, 1.22), (4, 1.6),
                              (26.9, 1.6), (27.6, 1.15), (28, 1.03), (28.6, 1)])
    stage = clock.anim("opacity", [(3.05, 0), (3.65, 1), (27.15, 1), (27.75, 0)])
    planes = "".join(track(clock, lane) for lane in (-1, 0, 1))
    agents = "".join(moving_dot(clock, dot, lane) for lane in (-1, 1, 0))
    # The background moves less than the rails, giving the dolly its parallax.
    parallax = clock.tf("translate", [(0, (0, 0)), (2.2, (0, 0)), (4.4, (-49, 15)), (9, (-36, -16)),
                                      (11.4, (-36, -16)), (13.6, (32, -30)), (16, (32, -30)),
                                      (18.6, (-36, -16)), (23, (-12, 6)), (28.7, (0, 0))])
    return (
        f'<g>{parallax}<use xlink:href="#orbit"/></g>\n'
        f'<g transform="translate(844 240)">{cover}<g>{zoom}'
        '<use xlink:href="#art" x="-844" y="-240"/></g></g>\n'
        f'<g>{headline}<use xlink:href="#headline"/></g>\n'
        f'<g opacity="0">{stage}{planes}</g>\n{agents}\n{captions(clock)}'
    )


def film(theme: str, logo: Logo, *, still: bool = False) -> str:
    palette = THEMES[theme]
    colours = "".join(f".{key}{{fill:{colour}}}" for key, colour in palette.items())
    art, dot = poster(logo)
    title = text(48, 225, HEADLINE[0], 65) + text(48, 298, HEADLINE[1], 65)
    cover = ('<use xlink:href="#orbit"/><use xlink:href="#art"/><use xlink:href="#headline"/>'
             + circle(*dot, "green"))
    motion_css = ""
    body = cover
    if not still:
        motion_css = ('.poster{display:none}@media (prefers-reduced-motion:reduce)'
                      '{.poster{display:inline}.motion{display:none}}')
        body = f'<g class="poster">{cover}</g>\n<g class="motion">{storyboard(dot)}</g>'
    return (
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-labelledby="title"><title id="title">{esc(ALT)}</title>\n'
        f'<style>{colours}svg{{fill:{palette["ink"]};font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}}'
        f'.glyph,.rule,.cross{{fill:none;stroke:{palette["ink"]}}}'
        f'.side{{fill:{palette["alt"]};stroke:{palette["ink"]};stroke-width:2}}'
        '.glyph{stroke-width:13}.rule{stroke-width:1.5;opacity:.6}.cross{stroke-width:3}'
        f'{motion_css}</style>\n'
        '<defs><pattern id="dots" width="10" height="10" patternUnits="userSpaceOnUse">'
        '<circle cx="5" cy="5" r="1.35" class="ink" opacity=".45"/></pattern>'
        f'<g id="art">{art}</g><g id="headline">{title}</g><g id="orbit">'
        '<circle cx="844" cy="240" r="220" fill="url(#dots)"/>'
        '<circle cx="844" cy="240" r="203" fill="none" class="rule"/>'
        '<path d="M634 37h22m-11-11v22M1022 451h22m-11-11v22" class="cross"/>'
        '</g></defs>\n<rect width="100%" height="100%" class="paper"/>'
        f'{body}\n{brand()}</svg>\n'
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
