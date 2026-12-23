"""Offline tests for the Humanfia banner generator."""

import io
import math
import re
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree as ET

import gen_portfolio as g

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><title id="t">H</title>
<rect x="6" y="4" width="13" height="56" fill="#000"/>
<g transform="translate(2 0) scale(2)"><circle id="dot" cx="25" cy="4" r="3" fill="#76b900"/></g></svg>"""


class Fetching(unittest.TestCase):
    def _http(self, code: int) -> urllib.error.HTTPError:
        return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO())  # type: ignore[arg-type]

    def test_only_404_and_410_mean_absent(self) -> None:
        for code in (404, 410):
            with mock.patch("urllib.request.urlopen", side_effect=self._http(code)):
                self.assertIsNone(g.fetch_bytes("https://example.com/logo.svg"))

    def test_other_failures_stop_the_run_after_retrying(self) -> None:
        for err in (self._http(403), self._http(429), self._http(503), TimeoutError(), ConnectionResetError()):
            with mock.patch("urllib.request.urlopen", side_effect=err) as urlopen, \
                    mock.patch("time.sleep"), self.assertRaises(SystemExit):
                g.fetch_bytes("https://example.com/logo.svg")
            self.assertEqual(urlopen.call_count, 3)

    def test_only_geometry_is_imported_and_only_the_logo_is_requested(self) -> None:
        extra = ('<desc>Benchmark 99%</desc><text>Hidden project</text><script>alert()</script>'
                 '<image href="https://example.org/face"/><use href="https://example.org/icon"/>')
        data = LOGO.replace("</svg>", extra + "</svg>").encode()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(g, "PROFILE", Path(tmp)), \
                mock.patch.object(g, "fetch_bytes", return_value=data) as fetch, \
                mock.patch.dict("os.environ", {"SITE": "https://example.org", "THEME": ""}):
            g.main()
            fetch.assert_called_once_with("https://example.org/logo.svg")
            files = {f.name: f.read_text() for f in Path(tmp).iterdir()}
        self.assertEqual(set(files), {"humanfia-portfolio-light.svg", "humanfia-portfolio-dark.svg",
                                      "humanfia-poster-light.svg", "humanfia-poster-dark.svg", "README.md"})
        self.assertIn('<a href="https://humanfia.ai">', files["README.md"])
        self.assertLess(files["README.md"].index("prefers-reduced-motion"), files["README.md"].index("portfolio"))
        for theme in ("light", "dark"):
            name = f"humanfia-poster-{theme}.svg"
            self.assertIn(name, files["README.md"])
            self.assertNotIn("<animate", files[name])
            self.assertIn(g.HEADLINE[0], files[name])
            self.assertIn(f"humanfia-portfolio-{theme}.svg", files["README.md"])
        for content in files.values():
            self.assertNotRegex(content, r"(?i)99%|benchmark|hidden project|example.org|achievements|<script|>NEW<")

    def test_incomplete_source_leaves_profile_untouched(self) -> None:
        for data in (None, b"<svg><path/></svg>"):
            with mock.patch.object(g, "fetch_bytes", return_value=data), \
                    mock.patch.object(Path, "write_text") as write, self.assertRaises(SystemExit):
                g.main()
            write.assert_not_called()


class Logo(unittest.TestCase):
    def test_finds_the_dot_through_transforms_and_removes_it(self) -> None:
        logo = g.parse_logo(LOGO)
        self.assertEqual(logo.viewbox, (0, 0, 64, 64))
        self.assertEqual(logo.dot, (52, 8, 6))
        self.assertNotIn("circle", logo.body)
        self.assertNotIn("<title", logo.body)
        self.assertNotIn("fill=", logo.body)

    def test_editor_namespaces_are_dropped_and_xlink_kept(self) -> None:
        src = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" viewBox="0 0 10 10">'
               '<defs><path id="p" d="M0 0h1z"/></defs><use xlink:href="#p" inkscape:label="x"/>'
               "<inkscape:thing/></svg>")
        logo = g.parse_logo(src)
        self.assertNotIn("inkscape", logo.body)
        self.assertIn('xlink:href="#logo-p"', logo.body)


class Wordmark(unittest.TestCase):
    def test_the_i_dot_sits_over_the_dotless_i(self) -> None:
        _, (cx, cy, r), _ = g.wordmark(0, 100, 1.0)
        self.assertAlmostEqual(cx, sum(w + 8 for _, w in g._glyphs()[:6]) + g.S / 2)
        self.assertLess(cy + r, 100 - g.XH)


class Banner(unittest.TestCase):
    projects = ("flowverse", "rlcr", "flame-chase", "hma", "kda", "qda", "hoa", "proof-agents")

    @classmethod
    def setUpClass(cls) -> None:
        logo = g.parse_logo(LOGO)
        cls.films = {theme: g.film(theme, logo) for theme in ("light", "dark")}

    def test_public_copy_and_no_results_in_generated_or_committed_banners(self) -> None:
        expected = [
            "We build the flow", "around the agents.", "humanfia.ai", "Humanize",
            "AGENT RUNTIME", "Program the flow in Python.", "Run agents in parallel.",
            "Build", "Test", "Review", "Choose", "where to", "run.", "Local", "Container", "Cluster",
            "One budget.", "Shared across", "subflows.", "Resume from a checkpoint.",
            "Save", "Continue", "Scale", "out.",
            "Flowverse", "Discover reusable", "Humanize flows.",
            "RLCR", "Plan", "Build", "Review",
            "Flame-Chase", "Fresh sessions. One shared repository.",
            "HMA", "Agents take turns", "on ML experiments.",
            "KDA", "Design and tune", "GPU kernels.",
            "QDA", "LLM quantization recipes",
            "HOA", "Olympiad problems", "in math and science.",
            "Humanize", "Proof Agents", "Formal proofs in Lean.",
        ]
        for theme, svg in self.films.items():
            committed = (g.PROFILE / f"humanfia-portfolio-{theme}.svg").read_text()
            for source in (svg, committed):
                root = ET.fromstring(source)
                self.assertEqual(root.findtext("{*}title"), g.ALT)
                self.assertCountEqual([el.text for el in root.findall(".//{*}text")], expected)

    def test_self_contained_and_in_the_brand_palette(self) -> None:
        for theme, svg in self.films.items():
            root = ET.fromstring(svg)
            ids = [el.get("id") for el in root.iter() if "id" in el.attrib]
            self.assertEqual(len(ids), len(set(ids)))
            for el in root.iter():
                for key, value in el.attrib.items():
                    if key.endswith("href"):
                        self.assertTrue(value.startswith("#") and value[1:] in ids)
            self.assertNotRegex(svg, r"<script|Gradient|@font-face|@import")
            colours = set(re.findall(r"#[\da-fA-F]{6}\b", svg))
            self.assertLessEqual(colours, set(g.THEMES[theme].values()) | {"#141a1f", "#e8f0f2"})
            self.assertTrue(all(int(el.get("font-size")) >= 34 for el in root.findall(".//{*}text")))
            self.assertIn("prefers-reduced-motion:reduce", svg)
            self.assertIn(".motion{display:none}", svg)
            self.assertIsNone(root.find(".//{*}g[@class='poster']//{*}animate"))

    def test_one_clock_with_interpolable_keyframes(self) -> None:
        for svg in self.films.values():
            root = ET.fromstring(svg)
            self.assertTrue(root.findall(".//{*}polygon/{*}animate[@attributeName='points']"))
            for el in root.iter():
                if el.tag not in (f"{{{g.SVG_NS}}}animate", f"{{{g.SVG_NS}}}animateTransform"):
                    continue
                self.assertEqual(el.get("dur"), "60s")
                self.assertEqual(el.get("repeatCount"), "indefinite")
                times = list(map(float, el.get("keyTimes").split(";")))
                values = el.get("values").split(";")
                self.assertEqual(len(times), len(values))
                self.assertEqual((times[0], times[-1]), (0, 1))
                self.assertEqual(times, sorted(set(times)))
                self.assertEqual(len({len(v.split()) for v in values}), 1)
                if el.get("attributeName") == "display":
                    self.assertEqual(values, ["none", "inline", "none", "none"])
                    continue
                self.assertTrue(all(math.isfinite(float(x)) for v in values for x in v.split()))
                if el.get("attributeName") == "points":
                    self.assertEqual(len(values[0].split()), 8)
                if el.get("attributeName") == "opacity":
                    self.assertEqual(values[0], values[-1])

    def test_projections_open_and_fold_back_to_one_ribbon(self) -> None:
        flat, wide, close = g.camera(8.9), g.camera(10.7), g.camera(12.72)
        self.assertEqual(flat.project(0, 0, 0), flat.project(0, 0, -36))
        self.assertNotEqual(wide.project(0, 0, 0), wide.project(0, 0, -36))
        self.assertLess(wide.project(150, 0, 0)[2], wide.project(-150, 0, 0)[2])
        self.assertGreater(close.zoom, wide.zoom)
        self.assertEqual(close.project(0, 0, 0), close.project(0, 0, -36))
        self.assertEqual((flat.spread, close.spread), (0, 0))
        self.assertGreater(wide.spread, 0)

    def test_scene_reveals_overlap_and_close_before_the_loop(self) -> None:
        for svg in self.films.values():
            motion = ET.fromstring(svg).find(".//{*}g[@class='motion']")
            previous_end = None
            for name in ("language", "dispatch", "environments", "budgets", "recovery", "fleet", *self.projects):
                scene = motion.find(f"{{*}}g[@id='{name}']")
                display = scene.find("{*}animate[@attributeName='display']")
                _, start, stop, _ = [float(t) * g.Film.T for t in display.get("keyTimes").split(";")]
                self.assertEqual(scene.get("display"), "none")
                if previous_end is not None:
                    self.assertGreaterEqual(previous_end - start, .50)
                    self.assertIsNotNone(motion.find(f"{{*}}clipPath[@id='wipe-{name}']"))
                self.assertGreater(stop - start, 3)
                previous_end = stop
            self.assertGreater(previous_end, 57)
            self.assertLess(previous_end, 58)
            dot = motion.findall("{*}circle[@class='green']")[-1]
            for anim in dot:
                values = anim.get("values").split(";")
                self.assertEqual(values[0], dot.get(anim.get("attributeName")))
                self.assertEqual(values[0], values[-1])

    def test_project_motion_runs_during_its_own_shot(self) -> None:
        for svg in self.films.values():
            root = ET.fromstring(svg)
            for name in self.projects:
                scene = root.find(f".//{{*}}g[@id='{name}']")
                window = scene.find("{*}animate[@attributeName='display']")
                _, start, stop, _ = [float(t) * g.Film.T for t in window.get("keyTimes").split(";")]
                # After the title has settled, the illustration must still change.
                times = [float(t) * g.Film.T for anim in scene.find("{*}g").iter()
                         if anim.get("attributeName") in ("transform", "stroke-dasharray", "width")
                         for t in anim.get("keyTimes").split(";")]
                self.assertTrue(any(start + 2.5 < t < stop for t in times), name)


if __name__ == "__main__":
    unittest.main()
