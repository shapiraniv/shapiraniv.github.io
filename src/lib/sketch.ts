/**
 * Helpers for code-drawn pencil hatching.
 * Everything is seeded, so the same strokes come out on every build.
 *
 * Shading is made the way a pencil makes it: rows of strokes laid side by side.
 * Each stroke ends a little early or a little late, so a shaded area trails off
 * instead of stopping on a hard edge.
 */
export type Pt = [number, number];

/** Small deterministic random generator (mulberry32). */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const lerp = (a: Pt, b: Pt, t: number): Pt => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const f = (n: number) => n.toFixed(1);

/** One slightly bowed pencil stroke from a to b, as an SVG path fragment. */
export function stroke(a: Pt, b: Pt, rand: () => number, bow = 2): string {
  const m = lerp(a, b, 0.5);
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  const off = (rand() - 0.5) * 2 * bow;
  const c: Pt = [m[0] - (dy / len) * off, m[1] + (dx / len) * off];
  return `M${f(a[0])} ${f(a[1])}Q${f(c[0])} ${f(c[1])} ${f(b[0])} ${f(b[1])}`;
}

interface HatchOptions {
  /** Margin at both ends of each row, as a fraction of the row width. */
  inset?: number;
  /** First and last row position between the top (0) and bottom (1) edge. */
  from?: number;
  to?: number;
  /** How much shorter than full width a row may end, as a fraction. */
  ragged?: number;
}

/**
 * Rows of ragged strokes filling a quad (corners clockwise from top-left).
 * Rows follow the top edge at the top and the bottom edge at the bottom,
 * so the hatching reads as lines of text on a page seen in perspective.
 */
export function hatchQuad(q: [Pt, Pt, Pt, Pt], rows: number, rand: () => number, opts: HatchOptions = {}): string {
  const { inset = 0.1, from = 0.1, to = 0.9, ragged = 0.28 } = opts;
  const [a, b, c, d] = q;
  const out: string[] = [];
  for (let i = 0; i < rows; i++) {
    const t = from + ((to - from) * i) / Math.max(rows - 1, 1);
    const start = lerp(a, d, t);
    const end = lerp(b, c, t);
    const t0 = inset + rand() * 0.04;
    const t1 = 1 - inset - rand() * ragged;
    out.push(stroke(lerp(start, end, t0), lerp(start, end, t1), rand));
  }
  return out.join('');
}

export interface AreaHatchOptions {
  /** Direction of the strokes in degrees: 0 = left to right, 90 = straight down. */
  angle: number;
  /** Distance between neighbouring strokes. Smaller = darker. */
  gap: number;
  seed: number;
  /** How far a stroke may run past, or stop short of, the edge of the area. */
  ragged?: number;
  /** Share of strokes left out (0..1). Thins the shading without changing its spacing. */
  skip?: number;
  /** Each stroke is turned by up to this many degrees either way, so rows are not ruler-parallel. */
  tilt?: number;
  bow?: number;
}

/** Rows of pencil strokes covering an area given by its corner points. */
export function hatch(area: Pt[], opts: AreaHatchOptions): string {
  const { angle, gap, seed, ragged = gap * 2.5, skip = 0, tilt = 3, bow = 1.5 } = opts;
  const rand = rng(seed);
  const a = (angle * Math.PI) / 180;
  const cos = Math.cos(a);
  const sin = Math.sin(a);
  // Turn the area so the strokes run along x, work row by row, then turn each stroke back.
  const turned = area.map(([x, y]): Pt => [x * cos + y * sin, -x * sin + y * cos]);
  const back = ([x, y]: Pt): Pt => [x * cos - y * sin, x * sin + y * cos];
  const ys = turned.map((pt) => pt[1]);
  const bottom = Math.max(...ys);
  const out: string[] = [];

  for (let y = Math.min(...ys) + gap * rand(); y < bottom; y += gap * (0.6 + 0.8 * rand())) {
    const crossings: number[] = [];
    for (let i = 0; i < turned.length; i++) {
      const from = turned[i];
      const to = turned[(i + 1) % turned.length];
      if (from[1] <= y === to[1] <= y) continue;
      crossings.push(from[0] + ((y - from[1]) / (to[1] - from[1])) * (to[0] - from[0]));
    }
    crossings.sort((m, n) => m - n);

    for (let i = 0; i + 1 < crossings.length; i += 2) {
      if (rand() < skip) continue;
      const start = crossings[i] + (rand() - 0.4) * ragged;
      const end = crossings[i + 1] - (rand() - 0.4) * ragged;
      if (end - start < gap) continue;
      const lean = (Math.tan(((rand() - 0.5) * 2 * tilt * Math.PI) / 180) * (end - start)) / 2;
      out.push(stroke(back([start, y - lean]), back([end, y + lean]), rand, bow));
    }
  }
  return out.join('');
}

/** Corner points around an ellipse (or part of one) — an area for `hatch`. Angles in degrees, 0 = right, 90 = down. */
export function oval(
  centre: Pt,
  rx: number,
  ry: number,
  opts: { from?: number; to?: number; tilt?: number; steps?: number } = {},
): Pt[] {
  const { from = 0, to = 360, tilt = 0, steps = 28 } = opts;
  const t = (tilt * Math.PI) / 180;
  const full = to - from >= 360;
  const count = full ? steps : steps + 1;
  return Array.from({ length: count }, (_, i): Pt => {
    const theta = ((from + ((to - from) * i) / steps) * Math.PI) / 180;
    const x = rx * Math.cos(theta);
    const y = ry * Math.sin(theta);
    return [centre[0] + x * Math.cos(t) - y * Math.sin(t), centre[1] + x * Math.sin(t) + y * Math.cos(t)];
  });
}

/**
 * A smooth pencil line through the given points, in order (Catmull-Rom turned into curves).
 * Tracing works by reading points off the original's grid; the line passes through every one.
 */
export function smooth(points: Pt[], closed = false): string {
  if (points.length < 2) return '';
  const at = (i: number): Pt =>
    closed ? points[(i + points.length) % points.length] : points[Math.max(0, Math.min(points.length - 1, i))];
  const segments = closed ? points.length : points.length - 1;
  let d = `M${f(points[0][0])} ${f(points[0][1])}`;
  for (let i = 0; i < segments; i++) {
    const [p0, p1, p2, p3] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    const c1: Pt = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2: Pt = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += `C${f(c1[0])} ${f(c1[1])} ${f(c2[0])} ${f(c2[1])} ${f(p2[0])} ${f(p2[1])}`;
  }
  return closed ? `${d}Z` : d;
}

/** Small pencil loops scattered over an area — curly hair. */
export function curls(area: Pt[], count: number, seed: number, size: [number, number] = [8, 18]): string {
  const rand = rng(seed);
  const xs = area.map((p) => p[0]);
  const ys = area.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const inside = ([x, y]: Pt) => {
    let hit = false;
    for (let i = 0, j = area.length - 1; i < area.length; j = i++) {
      const [xi, yi] = area[i];
      const [xj, yj] = area[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  };
  const out: string[] = [];
  for (let tries = 0; out.length < count && tries < count * 20; tries++) {
    const c: Pt = [minX + rand() * (maxX - minX), minY + rand() * (maxY - minY)];
    if (!inside(c)) continue;
    const r = size[0] + rand() * (size[1] - size[0]);
    const start = rand() * Math.PI * 2;
    const turns = 1.4 + rand() * 1.2;
    const squash = 0.55 + rand() * 0.4;
    const lean = rand() * Math.PI;
    const steps = Math.round(turns * 7);
    const pts: Pt[] = [];
    for (let k = 0; k <= steps; k++) {
      const t = start + (k / steps) * Math.PI * 2 * turns;
      // the loop tightens as it turns, like a pencil scribbling a curl
      const rr = r * (1 - 0.55 * (k / steps)) * (0.85 + 0.3 * rand());
      const x = rr * Math.cos(t);
      const y = rr * squash * Math.sin(t);
      pts.push([c[0] + x * Math.cos(lean) - y * Math.sin(lean), c[1] + x * Math.sin(lean) + y * Math.cos(lean)]);
    }
    out.push(smooth(pts));
  }
  return out.join('');
}

/**
 * The near half of a hole's rim — the part between the viewer and whatever comes out of the hole.
 * Drawn over the emerging thing, it hides its base behind a real edge instead of a cut.
 * Outer ellipse rx×ry, inner ellipse ri×rj, both centred on (cx, cy); rotate the element for a tilted hole.
 */
export function nearRim(cx: number, cy: number, rx: number, ry: number, ri: number, rj: number) {
  const band =
    `M${cx - rx} ${cy}A${rx} ${ry} 0 0 0 ${cx + rx} ${cy}` + `L${cx + ri} ${cy}A${ri} ${rj} 0 0 1 ${cx - ri} ${cy}Z`;
  const outer = `M${cx - rx} ${cy}A${rx} ${ry} 0 0 0 ${cx + rx} ${cy}`;
  const inner = `M${cx - ri} ${cy}A${ri} ${rj} 0 0 0 ${cx + ri} ${cy}`;
  return { band, outer, inner };
}
