// Pure Plinko step used by the portrait drop. Positions are in the same
// offset space as the avatar: +x right, +y down, origin at the resting logo.

export const PLINKO = {
  pegRestitution: 0.58,
  wallRestitution: 0.42,
  floorRestitution: 0.2,
  floorFriction: 0.08,
  maxSpeed: 1500,
  settleVx: 18,
  settleVy: 24,
  pegJitter: 110,
  pentagonRestitution: 0.62,
};

// Point-up house pentagon. `rect` is the element's box in ball space.
// The roof narrows the mouth of each prize so the portrait is bounced
// toward the middle of the slot.
export function funnelPentagon(rect) {
  const x0 = rect.left;
  const y0 = rect.top;
  const w = rect.width;
  const h = rect.height;
  const roof = y0 + h * 0.42;
  return [
    { x: x0 + w * 0.5, y: y0 },
    { x: x0 + w, y: roof },
    { x: x0 + w, y: y0 + h },
    { x: x0, y: y0 + h },
    { x: x0, y: roof },
  ];
}

export function pegLayout(rows, slotCount) {
  const pegs = [];
  const count = Math.max(2, slotCount | 0);
  const nRows = Math.max(1, rows | 0);
  for (let row = 0; row < nRows; row++) {
    const onEdge = row % 2 === 0;
    const n = onEdge ? count + 1 : count;
    const y = (row + 0.5) / nRows;
    for (let i = 0; i < n; i++) {
      const x = onEdge ? i / count : (i + 0.5) / count;
      pegs.push({ x, y });
    }
  }
  return pegs;
}

export function pickSlot(count, rng = Math.random) {
  if (count < 1) return 0;
  const index = Math.floor(rng() * count);
  return Math.min(count - 1, Math.max(0, index));
}

export function slotIndex(x, slots) {
  if (!slots || !slots.length) return -1;
  for (let i = 0; i < slots.length; i++) {
    const last = i === slots.length - 1;
    if (x >= slots[i].left && (last ? x <= slots[i].right : x < slots[i].right)) return i;
  }
  let best = 0;
  let bestDist = Infinity;
  for (let i = 0; i < slots.length; i++) {
    const cx = (slots[i].left + slots[i].right) / 2;
    const dist = Math.abs(x - cx);
    if (dist < bestDist) {
      best = i;
      bestDist = dist;
    }
  }
  return best;
}

function resolveCircle(ball, peg, restitution, jitter, rng) {
  let dx = ball.x - peg.x;
  let dy = ball.y - peg.y;
  let dist = Math.hypot(dx, dy);
  const min = ball.r + peg.r;
  if (dist >= min) return null;
  if (dist < 0.001) {
    dx = rng() - 0.5;
    dy = -1;
    dist = Math.hypot(dx, dy) || 1;
  }
  const nx = dx / dist;
  const ny = dy / dist;
  const overlap = min - dist;
  let x = ball.x + nx * overlap;
  let y = ball.y + ny * overlap;
  let vx = ball.vx;
  let vy = ball.vy;
  const vDotN = vx * nx + vy * ny;
  if (vDotN < 0) {
    const j = (1 + restitution) * vDotN;
    vx -= j * nx;
    vy -= j * ny;
    if (Math.hypot(vx, vy) < 980) {
      const tx = -ny;
      const ty = nx;
      const kick = (rng() - 0.5) * 2 * jitter;
      vx += tx * kick;
      vy += ty * kick * 0.25;
    }
  }
  // A portrait that comes to rest on a peg gets a one-time sideways nudge.
  if (ny < -0.45 && Math.abs(vx) < 40 && Math.abs(vy) < 70) {
    const dir = Math.abs(nx) > 0.18 ? Math.sign(nx) : (rng() < 0.5 ? -1 : 1);
    vx += dir * 160;
  }
  return { x, y, vx, vy };
}

function resolveAabb(ball, box, restitution) {
  const px = Math.max(box.left, Math.min(ball.x, box.right));
  const py = Math.max(box.top, Math.min(ball.y, box.bottom));
  const dx = ball.x - px;
  const dy = ball.y - py;
  const dist = Math.hypot(dx, dy);
  let nx = 0;
  let ny = 0;
  let overlap = 0;
  if (dist < ball.r && dist > 0.001) {
    overlap = ball.r - dist;
    nx = dx / dist;
    ny = dy / dist;
  } else if (dist <= 0.001) {
    const leftPen = ball.x - box.left;
    const rightPen = box.right - ball.x;
    const topPen = ball.y - box.top;
    const botPen = box.bottom - ball.y;
    const min = Math.min(leftPen, rightPen, topPen, botPen);
    if (min === topPen) { nx = 0; ny = -1; overlap = ball.r + topPen; }
    else if (min === botPen) { nx = 0; ny = 1; overlap = ball.r + botPen; }
    else if (min === leftPen) { nx = -1; ny = 0; overlap = ball.r + leftPen; }
    else { nx = 1; ny = 0; overlap = ball.r + rightPen; }
  }
  if (!overlap) return null;
  let x = ball.x + nx * overlap;
  let y = ball.y + ny * overlap;
  let vx = ball.vx;
  let vy = ball.vy;
  const vDotN = vx * nx + vy * ny;
  if (vDotN < 0) {
    const j = (1 + restitution) * vDotN;
    vx -= j * nx;
    vy -= j * ny;
  }
  return { x, y, vx, vy };
}

function closestOnSegment(px, py, ax, ay, bx, by) {
  const abx = bx - ax;
  const aby = by - ay;
  const ab2 = abx * abx + aby * aby || 1;
  let t = ((px - ax) * abx + (py - ay) * aby) / ab2;
  t = Math.max(0, Math.min(1, t));
  return { x: ax + abx * t, y: ay + aby * t };
}

// Circle against a convex polygon. Separates along the outward normal and
// reflects velocity so a hit on a pentagon roof bounces the portrait aside.
export function resolvePolygon(ball, vertices, restitution) {
  const n = vertices.length;
  if (n < 3) return null;
  let cx = 0;
  let cy = 0;
  for (const v of vertices) {
    cx += v.x;
    cy += v.y;
  }
  cx /= n;
  cy /= n;

  let inside = false;
  let bestDist = Infinity;
  let qx = ball.x;
  let qy = ball.y;
  let nx = 0;
  let ny = -1;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const a = vertices[j];
    const b = vertices[i];
    const crosses = (a.y > ball.y) !== (b.y > ball.y);
    if (crosses) {
      const xCross = ((b.x - a.x) * (ball.y - a.y)) / ((b.y - a.y) || 1e-9) + a.x;
      if (ball.x < xCross) inside = !inside;
    }
    const q = closestOnSegment(ball.x, ball.y, a.x, a.y, b.x, b.y);
    const dist = Math.hypot(ball.x - q.x, ball.y - q.y);
    if (dist < bestDist) {
      bestDist = dist;
      qx = q.x;
      qy = q.y;
      let enx = b.y - a.y;
      let eny = a.x - b.x;
      const elen = Math.hypot(enx, eny) || 1;
      enx /= elen;
      eny /= elen;
      const midX = (a.x + b.x) / 2;
      const midY = (a.y + b.y) / 2;
      if ((midX - cx) * enx + (midY - cy) * eny < 0) {
        enx = -enx;
        eny = -eny;
      }
      nx = enx;
      ny = eny;
    }
  }

  if (!inside && bestDist >= ball.r) return null;

  let outX;
  let outY;
  let overlap;
  if (inside || bestDist < 0.001) {
    outX = nx;
    outY = ny;
    overlap = ball.r + bestDist;
  } else {
    outX = (ball.x - qx) / bestDist;
    outY = (ball.y - qy) / bestDist;
    overlap = ball.r - bestDist;
  }
  let x = ball.x + outX * overlap;
  let y = ball.y + outY * overlap;
  let vx = ball.vx;
  let vy = ball.vy;
  const vDotN = vx * outX + vy * outY;
  if (vDotN < 0) {
    const j = (1 + restitution) * vDotN;
    vx -= j * outX;
    vy -= j * outY;
  }
  // Sitting on the point gets pushed toward the nearer open side.
  if (ny < -0.55 && Math.abs(vx) < 50 && Math.abs(vy) < 90) {
    vx += (ball.x >= cx ? 1 : -1) * 140;
  }
  return { x, y, vx, vy };
}

// One animation frame. `world.dt` is seconds. Returns the next ball plus
// pegHits, onFloor, and the slot index under the portrait.
export function stepPlinko(ball, world, rng = Math.random) {
  const limits = world.limits || PLINKO;
  const dt = Math.min(Math.max(world.dt || 0, 0), 0.032);
  let x = ball.x;
  let y = ball.y;
  let vx = ball.vx;
  let vy = ball.vy;
  const r = ball.r;
  const speedEstimate = Math.hypot(vx, vy) + Math.abs(world.ay || 0) * dt;
  const maxStep = Math.max(6, r * 0.45);
  const steps = Math.max(1, Math.min(6, Math.ceil((speedEstimate * dt) / maxStep) || 1));
  const sub = dt / steps;
  let pegHits = 0;
  let hardHit = false;
  let onFloor = false;

  for (let s = 0; s < steps; s++) {
    vx += (world.ax || 0) * sub;
    vy += (world.ay || 0) * sub;
    const speed = Math.hypot(vx, vy);
    if (speed > limits.maxSpeed) {
      vx = (vx / speed) * limits.maxSpeed;
      vy = (vy / speed) * limits.maxSpeed;
    }
    x += vx * sub;
    y += vy * sub;

    if (world.pegs) {
      const minX = world.floorLeft + r;
      const maxX = world.floorRight - r;
      for (const peg of world.pegs) {
        const hit = resolveCircle(
          { x, y, vx, vy, r },
          peg,
          limits.pegRestitution,
          limits.pegJitter,
          rng,
        );
        if (!hit) continue;
        if (Math.hypot(vx, vy) > 480) hardHit = true;
        // A peg that would shove the portrait through a side wall is a wedge.
        // Stay inside and keep a little inward speed so it can slide down.
        if (hit.x < minX || hit.x > maxX) {
          x = Math.min(maxX, Math.max(minX, x));
          if (x <= minX + 0.5) vx = Math.max(vx, 60);
          if (x >= maxX - 0.5) vx = Math.min(vx, -60);
          continue;
        }
        x = hit.x;
        y = hit.y;
        vx = hit.vx;
        vy = hit.vy;
        pegHits += 1;
      }
    }

    if (world.polygons) {
      for (const vertices of world.polygons) {
        const hit = resolvePolygon({ x, y, vx, vy, r }, vertices, limits.pentagonRestitution);
        if (!hit) continue;
        if (Math.hypot(vx, vy) > 480) hardHit = true;
        x = hit.x;
        y = hit.y;
        vx = hit.vx;
        vy = hit.vy;
      }
    }

    if (world.boxes) {
      for (const box of world.boxes) {
        const hit = resolveAabb({ x, y, vx, vy, r }, box, limits.wallRestitution);
        if (!hit) continue;
        x = hit.x;
        y = hit.y;
        vx = hit.vx;
        vy = hit.vy;
      }
    }

    const overFloor = world.floor != null
      && y > world.floor
      && x >= world.floorLeft
      && x <= world.floorRight;
    if (overFloor) {
      y = world.floor;
      if (vy > 0) {
        vy = -vy * limits.floorRestitution;
        if (Math.abs(vy) < 70) vy = 0;
      }
      onFloor = true;
      if (world.slots && world.slots.length) {
        const index = slotIndex(x, world.slots);
        const slot = world.slots[index];
        const cx = (slot.left + slot.right) / 2;
        const pull = Math.min(1, sub * 7);
        x += (cx - x) * pull;
        vx *= Math.pow(limits.floorFriction, sub);
        if (Math.abs(cx - x) < 1.25 && Math.abs(vx) < 48) vx = 0;
      } else {
        vx *= Math.pow(limits.floorFriction, sub);
      }
    }
  }

  const slot = slotIndex(x, world.slots || []);
  return { x, y, vx, vy, r, pegHits, hardHit, onFloor, slot };
}

export function isSettled(state, limits = PLINKO) {
  return Boolean(state.onFloor)
    && state.slot >= 0
    && Math.abs(state.vx) <= limits.settleVx
    && Math.abs(state.vy) <= limits.settleVy;
}
