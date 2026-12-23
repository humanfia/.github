"""Offline tests for the Humanfia banner generator."""

import io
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


if __name__ == "__main__":
    unittest.main()
