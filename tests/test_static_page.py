"""The committed HTML must contain the resume, and stay in sync with resume-data.js."""
from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _esc(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


_MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")


def _visible_bullet(bullet: str) -> str:
    return _MD_LINK.sub(r"\1", bullet)


def _data():
    raw = subprocess.check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            """
import fs from 'node:fs';
import vm from 'node:vm';
const ctx = {};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('resume-data.js','utf8') + '\\nthis.TIMELINE=TIMELINE; this.RESUME_META=RESUME_META;', ctx);
console.log(JSON.stringify({ meta: ctx.RESUME_META, timeline: ctx.TIMELINE }));
""",
        ],
        cwd=ROOT,
        text=True,
    )
    return json.loads(raw)


class StaticPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = _data()
        cls.html = (ROOT / "index.html").read_text()
        cls.manifest = json.loads((ROOT / "manifest.webmanifest").read_text())

    def test_committed_html_matches_resume_data(self):
        subprocess.check_call(["node", "scripts/build-static.mjs", "--check"], cwd=ROOT)

    def test_cover_navigation_and_static_fallback(self):
        ids = re.findall(r'\bid="([^"]+)"', self.html)
        self.assertEqual(len(ids), len(set(ids)))
        nav = re.search(r'<nav id="site-nav".*?</nav>', self.html, re.S).group()
        self.assertEqual(re.findall(r'href="#([^"]+)"', nav),
                         ["summary", "experience", "projects", "contact"])
        for target in re.findall(r'href="#([^"]+)"', self.html):
            self.assertIn(target, ids)
        self.assertIn('class="globe" href="#experience"', self.html)
        self.assertTrue((ROOT / "career-globe.png").is_file())
        self.assertNotIn("<noscript>", self.html.split("<!--static:experience-->")[0].split('id="experience"')[-1])
        self.assertIn('id="experience-static"', self.html)
        for region, field in (("headline", "titleLine"), ("summary", "summary")):
            markup = self.html.split(f"<!--static:{region}-->")[1].split(f"<!--/static:{region}-->")[0]
            self.assertEqual(re.sub(r"<[^>]+>", "", markup).strip(), _esc(self.payload["meta"][field]))

    def test_raw_html_contains_resume_content_without_javascript(self):
        meta = self.payload["meta"]
        html = self.html
        self.assertIn(_esc(meta["titleLine"]), html)
        self.assertIn(_esc(meta["summary"]), html)
        self.assertIn(_esc(meta["name"]), html)
        self.assertIn(f'<meta name="description" content="{_esc(meta["summary"])}">', html)
        self.assertIn(
            f'<meta property="og:title" content="{_esc(meta["name"] + " — " + meta["titleLine"])}">',
            html,
        )
        self.assertIn('property="og:description"', html)
        self.assertIn('name="twitter:description"', html)
        self.assertIn('application/ld+json', html)
        self.assertNotIn("open to", html.lower())
        self.assertNotIn("German", html)
        self.assertNotIn("Deutsch", html)
        for item in meta["competencies"]:
            self.assertIn(_esc(item), html)
        self.assertIn("Software Defined Vehicle", html)
        self.assertIn(_esc(meta["projects"][0]["tagline"]), html)
        self.assertIn("mailto:" + meta["email"], html)
        for lang in meta["languages"]:
            self.assertIn(lang["name"], html)
        self.assertEqual([lang["name"] for lang in meta["languages"]], ["English", "Spanish"])
        self.assertNotIn("300%", html)
        experience = re.search(
            r"<!--static:experience-->(.*)<!--/static:experience-->",
            html,
            re.S,
        ).group(1)
        experience_text = re.sub(r"<[^>]+>", "", experience)
        for stop in self.payload["timeline"]:
            self.assertIn(_esc(stop["title"]), html)
            self.assertIn(_esc(stop["org"]), html)
            role_bullets = list(stop["bullets"])
            for promo in stop.get("promotions") or []:
                role_bullets.extend(promo["bullets"])
            for bullet in role_bullets:
                self.assertIn(_esc(_visible_bullet(bullet)), experience_text)
                if _MD_LINK.search(bullet):
                    self.assertNotIn(bullet, html)
                for label, url in _MD_LINK.findall(bullet):
                    self.assertIn(
                        f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">{_esc(label)}</a>',
                        html,
                    )

    def test_career_gantt_between_map_and_skills(self):
        html = self.html
        experience = html.find('id="experience"')
        gantt_at = html.find('id="career-gantt"')
        skills = html.find("Technical Skills")
        self.assertLess(experience, gantt_at)
        self.assertLess(gantt_at, skills)
        region = re.search(
            r"<!--static:career-gantt-->(.*)<!--/static:career-gantt-->",
            html,
            re.S,
        ).group(1)
        self.assertIn("California State University, Long Beach", region)
        self.assertIn("2008 — 2012", region)
        self.assertNotIn("MIT xPRO", region)
        for stop in self.payload["timeline"]:
            promotions = stop.get("promotions") or []
            self.assertIn(_esc(stop["org"]), region)
            if promotions:
                for promo in promotions:
                    self.assertIn(_esc(promo["title"]), region)
                    self.assertIn(_esc(promo["dates"]), region)
            else:
                self.assertIn(_esc(stop["title"]), region)
                self.assertIn(_esc(stop["dates"]), region)

    def test_theme_is_applied_before_stylesheets(self):
        html = self.html
        head, _, _ = html.partition("</head>")
        script_at = head.find("function readCookie()")
        storage_at = head.find("localStorage.getItem('theme')")
        css_at = head.find('href="styles.css')
        fonts_at = head.find('rel="preload" href="fonts/')
        static_at = head.find("<!--static:head-->")
        self.assertGreater(script_at, 0)
        self.assertLess(script_at, storage_at)
        self.assertLess(storage_at, css_at)
        self.assertLess(script_at, fonts_at)
        self.assertLess(script_at, static_at)
        early = head[script_at:css_at]
        self.assertIn("return readCookie() || readStorage()", early)
        self.assertIn("Domain=.efrain.me", early)
        self.assertIn("Domain=.frin.bot", early)
        self.assertIn("prefers-color-scheme: dark", early)
        self.assertRegex(head, r'href="styles\.css\?v=\d+"')
        self.assertIn("data-theme", early)
        self.assertIn('name="color-scheme" content="light dark"', head[:script_at])
        css = (ROOT / "styles.css").read_text()
        self.assertNotIn("html { transition: background", css)
        self.assertIn("light-dark(", css)
        self.assertIn(':root:not([data-theme="light"]) { color-scheme: dark; }', css)

    def test_local_type_and_illustrations(self):
        css = (ROOT / "styles.css").read_text()
        font = "fonts/DepartureMono-Regular.woff2"
        self.assertIn(f'href="{font}" as="font" type="font/woff2" crossorigin', self.html)
        self.assertIn(f"url({font})", css)
        self.assertEqual((ROOT / font).read_bytes()[:4], b"wOF2")
        license_text = (ROOT / "fonts/DepartureMono-LICENSE.txt").read_text()
        self.assertIn("Helena Zhang", license_text)
        self.assertIn("SIL OPEN FONT LICENSE", license_text)
        for asset in re.findall(r"url\(([^)]+)\)", css):
            self.assertTrue((ROOT / asset).is_file(), asset)

    def test_snow_toggle_off_state_is_not_hover_accent(self):
        css = (ROOT / "styles.css").read_text()
        self.assertIn("html.snow-off .snow-toggle", css)
        self.assertIn(".snow-toggle[aria-pressed=\"false\"]", css)
        self.assertIn("@media (hover: hover)", css)
        # Hover used to restore opacity: 1 and the accent fill, so a tap
        # left the holiday toggle looking on after snowfall was disabled.
        self.assertNotIn(".snow-toggle:hover,\n.snow-toggle:focus-visible { opacity: 1; }", css)
        self.assertIn("html.snow-off .snow-toggle:hover", css)
        self.assertIn(".snow-toggle[aria-pressed=\"false\"]:hover", css)

    def test_holiday_theme_fades_wreath_and_snow(self):
        css = (ROOT / "styles.css").read_text()
        self.assertIn(".floating-logo .logo-wreath", css)
        self.assertIn("html.snow-off .floating-logo .logo-wreath", css)
        self.assertIn("opacity 480ms ease", css)
        self.assertIn("html.snow-off .snow { opacity: 0; }", css)
        self.assertIn("transition: opacity 420ms ease;", css)
        js = (ROOT / "app.js").read_text()
        self.assertIn("const FADE_MS = reduceMotion ? 0 : 420;", js)
        self.assertIn("if (!enabled) stop();", js)

    def test_manifest_description_matches_headline(self):
        self.assertEqual(self.manifest["description"], self.payload["meta"]["titleLine"])
        self.assertNotIn("Technical Lead", json.dumps(self.manifest))
        self.assertNotIn("German", json.dumps(self.manifest))


if __name__ == "__main__":
    unittest.main()
