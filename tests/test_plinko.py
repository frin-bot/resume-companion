"""The footer Plinko board reuses the portrait drop and only links that already exist."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _footer(html: str) -> str:
    start = html.find('<footer class="foot">')
    end = html.find("</footer>", start)
    if start < 0 or end < 0:
        raise AssertionError("footer missing")
    return html[start:end]


class PlinkoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text()
        cls.css = (ROOT / "styles.css").read_text()
        cls.js = (ROOT / "app.js").read_text()
        cls.section = _footer(cls.html)

    def test_board_is_inside_the_footer(self):
        self.assertIn('class="plinko"', self.section)
        self.assertIn('class="plinko-funnels"', self.section)
        self.assertIn('class="foot-meta"', self.section)
        self.assertLess(self.section.find("foot-meta"), self.section.find('class="plinko"'))
        self.assertLess(self.html.find("</footer>"), self.html.find('id="ask-launcher"'))
        self.assertNotIn("<section", self.section)

    def test_prizes_are_existing_links(self):
        prizes = {
            "resume": 'href="uploads/Efrain_Plascencia_Resume.pdf"',
            "chat": 'href="https://chat.efrain.me"',
            "linkedin": 'href="https://linkedin.com/in/efrainp"',
            "github": 'href="https://github.com/frin-bot"',
            "email": 'href="mailto:efrain@frin.bot"',
        }
        before = self.html[: self.html.find('class="plinko"')]
        for prize, href in prizes.items():
            self.assertIn(f'data-prize="{prize}"', self.section)
            self.assertIn(href, self.section)
            self.assertIn(href, before)
        self.assertNotIn("tel:", self.section)
        self.assertNotIn("phone", self.section.lower())
        lowered = self.section.lower()
        self.assertNotIn("open to", lowered)
        self.assertNotIn("hiring", lowered)
        self.assertNotIn("job search", lowered)

    def test_accessible_board_result_and_replay(self):
        self.assertIn('aria-label="Plinko"', self.section)
        self.assertIn('aria-label="Plinko board"', self.section)
        self.assertNotIn("plinko-title", self.section)
        self.assertNotIn("plinko-note", self.section)
        self.assertNotIn(">10<", self.section)
        self.assertNotIn("The portrait drops", self.section)
        self.assertIn('id="plinko-result"', self.section)
        self.assertIn('aria-live="polite"', self.section)
        self.assertIn('id="plinko-replay"', self.section)
        self.assertIn('type="button"', self.section)
        self.assertIn("Drop again", self.section)
        self.assertIn('aria-controls="plinko-board"', self.section)

    def test_drop_still_transforms_the_avatar_that_holds_the_wreath(self):
        logo = re.search(r'<a class="floating-logo"[\s\S]*?</a>', self.html)
        self.assertIsNotNone(logo)
        self.assertIn('class="logo-wreath"', logo.group(0))
        self.assertIn("logo.style.transform", self.js)
        self.assertIn("rotate(", self.js)
        self.assertIn("prefers-reduced-motion: reduce", self.js)
        self.assertIn("plinkoPhysics.pickSlot", self.js)
        self.assertIn("plinkoPhysics.stepPlinko", self.js)
        self.assertNotIn(".logo-wreath.style.transform", self.js)
        self.assertIn("face: FACE_SLEEP", self.js)
        self.assertIn(".floating-logo.is-falling .logo-wreath", self.css)
        self.assertIn(".floating-logo.is-landed .logo-wreath", self.css)

    def test_styles_follow_the_site_palette(self):
        block = self.css[self.css.find("/* ============== PLINKO"):]
        self.assertIn(".plinko-board", block)
        self.assertIn(".plinko-pentagon", block)
        self.assertIn("fill: var(--bg-2)", block)
        self.assertIn("stroke: currentColor", block)
        self.assertIn("var(--bg-2)", block)
        self.assertIn("var(--ink)", block)
        self.assertIn("var(--accent)", block)
        self.assertIn("prefers-reduced-motion: reduce", block)
        self.assertIn(".floating-logo.is-falling", block)
        self.assertIn("pointer-events: none", block)

    def test_physics_drops_settle_in_a_slot(self):
        script = r"""
import { stepPlinko, pegLayout, isSettled, pickSlot, funnelPentagon, resolvePolygon } from './plinko-physics.mjs';

function mulberry32(a) {
  return function() {
    a |= 0;
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const layout = pegLayout(5, 5);
if (layout.length !== 28) throw new Error('expected 28 pegs for 5 rows and 5 slots');
const even = layout.filter((_, i) => i < 6).map(p => p.x);
const odd = layout.filter((_, i) => i >= 6 && i < 11).map(p => p.x);
if (even[0] !== 0 || even[5] !== 1) throw new Error('edge row should span the board');
if (odd[0] === 0) throw new Error('staggered row should sit between the edges');
for (let i = 0; i < 5; i++) {
  const rng = () => (i + 0.2) / 5;
  if (pickSlot(5, rng) !== i) throw new Error('pickSlot out of range for ' + i);
}

function run(seed, radius, width) {
  const rng = mulberry32(seed);
  const rows = 5;
  const slotCount = 5;
  const left = -width / 2;
  const pegR = 5;
  const rowGap = Math.max(radius * 2 + 28, 70);
  const height = rowGap * rows;
  const pegs = pegLayout(rows, slotCount).map(p => ({
    x: left + p.x * width,
    y: p.y * height,
    r: pegR,
  }));
  const slotTop = height + 4;
  const floor = slotTop + 24;
  const slotW = width / slotCount;
  const slots = Array.from({ length: slotCount }, (_, i) => ({
    left: left + i * slotW,
    right: left + (i + 1) * slotW,
  }));
  const boxes = [
    { left: left - 300, right: left, top: -80, bottom: floor + 50 },
    { left: left + width, right: left + width + 300, top: -80, bottom: floor + 50 },
  ];
  for (let i = 0; i < slotCount - 1; i++) {
    const boundary = slots[i].right;
    boxes.push({ left: boundary - 4, right: boundary + 4, top: slotTop, bottom: floor + radius });
  }
  const world = {
    pegs, boxes, slots, floor,
    floorLeft: left,
    floorRight: left + width,
    ay: 2200,
    ax: 0,
  };
  let state = {
    x: (rng() - 0.5) * 16,
    y: -120,
    vx: (rng() - 0.5) * 100,
    vy: 20,
    r: radius,
  };
  let pegHits = 0;
  for (let frame = 0; frame < 60 * 9; frame++) {
    state = stepPlinko(state, { ...world, dt: 1 / 60 }, rng);
    pegHits += state.pegHits;
    if (!Number.isFinite(state.x) || !Number.isFinite(state.y)) {
      throw new Error('non-finite state seed ' + seed);
    }
    if (isSettled(state)) {
      if (state.slot < 0 || state.slot > 4) throw new Error('bad slot ' + state.slot);
      return pegHits;
    }
  }
  throw new Error('did not settle seed ' + seed + ' r ' + radius + ' w ' + width + ' ' + JSON.stringify(state));
}

let hits = 0;
for (const [radius, width] of [[36, 1000], [28, 720], [18, 360], [36, 720]]) {
  for (let seed = 1; seed <= 12; seed++) hits += run(seed * 17 + radius, radius, width);
}
if (hits < 20) throw new Error('drops barely touched pegs: ' + hits);

const pentagon = funnelPentagon({ left: -30, top: 0, width: 60, height: 70 });
if (pentagon.length !== 5) throw new Error('funnel should be a pentagon');
const dropped = resolvePolygon(
  { x: 2, y: 6, vx: 0, vy: 400, r: 16 },
  pentagon,
  0.62,
);
if (!dropped) throw new Error('portrait should hit the pentagon point');
if (Math.abs(dropped.vx) < 20) throw new Error('pentagon hit should bounce sideways, vx=' + dropped.vx);

function funnelDrop(seed) {
  const rng = mulberry32(seed);
  const width = 860;
  const left = -width / 2;
  const radius = 30;
  const slotCount = 5;
  const slotW = width / slotCount;
  const pentW = slotW - (radius * 2 + 12);
  const pentH = pentW * 1.15;
  const slots = Array.from({ length: slotCount }, (_, i) => ({
    left: left + i * slotW,
    right: left + (i + 1) * slotW,
  }));
  const polygons = [];
  for (let i = 0; i <= slotCount; i++) {
    const cx = left + i * slotW;
    polygons.push(funnelPentagon({
      left: cx - pentW / 2,
      top: 80,
      width: pentW,
      height: pentH,
    }));
  }
  const floor = 80 + pentH + 40;
  const world = {
    pegs: [],
    polygons,
    boxes: [
      { left: left - 200, right: left, top: -40, bottom: floor + 20 },
      { left: left + width, right: left + width + 200, top: -40, bottom: floor + 20 },
    ],
    slots,
    floor,
    floorLeft: left,
    floorRight: left + width,
    ay: 2200,
    ax: 0,
  };
  let state = { x: (rng() - 0.5) * width * 0.7, y: -80, vx: (rng() - 0.5) * 160, vy: 80, r: radius };
  for (let frame = 0; frame < 60 * 8; frame++) {
    state = stepPlinko(state, { ...world, dt: 1 / 60 }, rng);
    if (isSettled(state)) {
      const slot = slots[state.slot];
      const cx = (slot.left + slot.right) / 2;
      if (Math.abs(state.x - cx) > radius) {
        throw new Error('landed off center seed ' + seed + ' dx ' + (state.x - cx));
      }
      return;
    }
  }
  throw new Error('funnel drop did not settle seed ' + seed);
}
for (let seed = 1; seed <= 16; seed++) funnelDrop(seed * 13);
"""
        subprocess.check_call(["node", "--input-type=module", "-e", script], cwd=ROOT)


if __name__ == "__main__":
    unittest.main()
