// The Certainty tile's picture (owner, 26 Dec 2026, look H3.1): the sources circle the live globe and feed it, a bigger
// dot for more weight. The number stands inside the globe, tinted by the sources as they pass, with the near links
// crossing it. "Certainty" sits on a glass tag at the globe's foot, its rim in the same light.
// Same picture as ios/WeatherConsensus/Screens/CertaintyOrbit.swift; keep the two in step.

import { MISSING } from "./format.js";
import { WHITE, noise, shapeOf, sourceShare, spark } from "./mind-parts.js";

const TURN = Math.PI * 2;
const GLOBE = shapeOf(52, 0.33);
const CENTER_Y = 118;
const GLOBE_R = 54;
const RING_R = 76;
const DIGITS = 41; // px, Inter ExtraBold
const CAP = 0.727; // cap height of Inter

/** Where source `i` of `count` sits round the ring, in turns: far from its neighbours in weight, evenly spaced. */
export function orbitSeat(i, count) {
  const divides = (a, b) => (b ? divides(b, a % b) : a);
  let step = Math.max(1, Math.floor((count - 1) / 2));
  while (divides(count, step) !== 1) step -= 1;
  return ((i * step) % count) / count;
}

const alpha = (color, a) => color + Math.round(Math.min(1, Math.max(0, a)) * 255).toString(16).padStart(2, "0");
const pale = (color, m) =>
  "#" + [1, 3, 5].map((i) => Math.round(parseInt(color.slice(i, i + 2), 16) * (1 - m) + 255 * m).toString(16).padStart(2, "0")).join("");

function disc(g, x, y, r, stops) {
  const fill = g.createRadialGradient(x, y, 0, x, y, r);
  for (const [at, color] of stops) fill.addColorStop(at, color);
  g.fillStyle = fill;
  g.fillRect(x - r, y - r, 2 * r, 2 * r);
}

function font(g, weight, size, spacing = 0) {
  g.font = `${weight} ${size}px Inter, system-ui, sans-serif`;
  g.letterSpacing = `${spacing}px`;
}

/** Text drawn with its ink centred on x. Returns how far the ink reaches to the right of x. */
function centred(g, text, x, y) {
  g.textAlign = "left";
  g.textBaseline = "alphabetic";
  const m = g.measureText(text);
  g.fillText(text, x - (m.actualBoundingBoxRight - m.actualBoundingBoxLeft) / 2, y);
  return (m.actualBoundingBoxRight + m.actualBoundingBoxLeft) / 2;
}

/** The number in white with each side tinted by the sources passing there. The % is left out of the centring. */
function drawNumber(scene, seats, x, y, t) {
  const { ink, width, height, density, sources, share, filled } = scene;
  if (ink.width !== Math.round(width * density) || ink.height !== Math.round(height * density)) {
    ink.width = Math.round(width * density);
    ink.height = Math.round(height * density);
  }
  const g = ink.getContext("2d");
  g.setTransform(density, 0, 0, density, 0, 0);
  g.globalCompositeOperation = "source-over";
  g.clearRect(0, 0, width, height);
  g.fillStyle = "#FFFFFF";
  const base = y + (CAP * DIGITS) / 2;
  font(g, 800, DIGITS, -DIGITS * 0.035);
  if (share == null) centred(g, MISSING, x, base);
  else {
    const reach = centred(g, String(Math.round(share * filled)), x, base);
    const small = DIGITS * 0.46;
    font(g, 800, small);
    g.fillText("%", x + reach + DIGITS * 0.045, base - CAP * (DIGITS - small));
  }
  g.globalCompositeOperation = "source-atop";
  sources.forEach(({ c, w }, i) => {
    const color = pale(c, 0.3);
    const u = x + 4 + Math.cos(seats[i]) * 42;
    const v = y + Math.sin(seats[i]) * 25;
    disc(g, u, v, 17 + 30 * Math.sqrt(w), [[0, alpha(color, 0.9)], [0.5, alpha(color, 0.56)], [1, alpha(color, 0)]]);
  });
}

/** One frame. `sources`: [{ c: colour, w: weight }]; `share`: whole percent or null; `filled`: 0 to 1 while it counts up. */
export function drawOrbit(g, scene, t) {
  const { width, height, density, filled } = scene;
  const total = scene.sources.reduce((sum, s) => sum + s.w, 0);
  const sources = scene.sources.map((s) => ({ c: s.c, w: total > 0 ? s.w / total : 1 / scene.sources.length }));
  if (!sources.length) return;
  const x = width / 2;
  const y = CENTER_Y;
  const weights = sources.map((s) => s.w);
  const color = (i) => sources[sourceShare(i, weights)].c;
  const seats = sources.map((_, i) => orbitSeat(i, sources.length) * TURN + t * 0.14);
  const at = (a, r) => [x + Math.cos(a) * r, y + Math.sin(a) * r];
  const path = (i, f) => at(seats[i] - 0.35 * f, RING_R - (RING_R - GLOBE_R + 2) * f);
  const light = (blur, on = "#7DB4FF") => { g.shadowColor = on; g.shadowBlur = blur * density; };
  const dark = () => { g.shadowColor = "transparent"; g.shadowBlur = 0; };

  g.globalCompositeOperation = "source-over";
  disc(g, x, y, GLOBE_R * 1.5, [[0, "#4C8DFF6B"], [1, "#4C8DFF00"]]);
  g.strokeStyle = "rgba(160, 195, 255, 0.28)";
  g.lineWidth = 1;
  g.beginPath();
  g.arc(x, y, RING_R, 0, TURN);
  g.stroke();
  g.lineCap = "round";
  sources.forEach(({ c }, i) => {
    g.strokeStyle = alpha(c, 0.45 * filled);
    g.beginPath();
    for (let f = 0; f <= 10; f++) g.lineTo(...path(i, f / 10));
    g.stroke();
  });

  const turn = t * 0.35;
  const points = GLOBE.nodes.map(([nx, ny, nz]) => {
    const X = nx * Math.cos(turn) + nz * Math.sin(turn);
    const Z = -nx * Math.sin(turn) + nz * Math.cos(turn);
    return [x + X * GLOBE_R, y + (ny * 0.94 - Z * 0.34) * GLOBE_R, ny * 0.34 + Z * 0.94];
  });
  // Links on the near side are fainter, so the number behind them stays easy to read.
  const veil = (z) => 1 - 0.66 * Math.min(1, Math.max(0, z / 0.25));
  const half = (near) => {
    g.globalCompositeOperation = "lighter";
    GLOBE.links.forEach(([from, to], i) => {
      const A = points[from];
      const B = points[to];
      const z = (A[2] + B[2]) / 2;
      if (z >= 0 !== near) return;
      const on = 0.5 + 0.5 * Math.sin(t * 1.1 + i * 1.7);
      g.globalAlpha = veil(z) * (0.3 + 0.7 * on) * (0.62 + 0.38 * z);
      g.strokeStyle = color(i);
      g.lineWidth = 1.05 * (1 + 1.6 * on);
      g.beginPath();
      g.moveTo(A[0], A[1]);
      g.lineTo(B[0], B[1]);
      g.stroke();
      if (i % 3 === 0) {
        const f = (t * 0.8 + noise(i)) % 1;
        spark(g, A[0] + (B[0] - A[0]) * f, A[1] + (B[1] - A[1]) * f, 5.2, color(i), 0.9 * veil(z));
      }
    });
    points.forEach(([px, py, z], i) => {
      if (z >= 0 !== near) return;
      const pulse = 1 + 0.4 * Math.max(0, Math.sin(t * 1.9 + i * 2.4));
      spark(g, px, py, (5.6 + 2.2 * z) * pulse, i % 3 ? WHITE : color(i), veil(z) * (0.7 + 0.3 * z));
    });
    g.globalAlpha = 1;
    g.globalCompositeOperation = "source-over";
  };

  half(false);
  disc(g, x, y, GLOBE_R * 0.8, [[0, "#0A2050E6"], [1, "#0A205000"]]);
  drawNumber({ ...scene, sources }, seats, x, y - 2, t);
  light(13);
  g.drawImage(scene.ink, 0, 0, width, height);
  dark();
  half(true);

  sources.forEach(({ c, w }, i) => {
    const r = (2.3 + Math.sqrt(w) * 6.2) * filled;
    if (!(r > 0)) return;
    g.globalCompositeOperation = "lighter";
    for (let j = 1; j < 9; j++) { // the trail behind each source
      const p = at(seats[i] - j * 0.045, RING_R);
      spark(g, p[0], p[1], r * 1.5 * (1 - j * 0.08), c, 0.3 * (1 - j / 9) * filled);
    }
    const f = (t * 0.55 + noise(i + 3)) % 1; // the data it feeds in
    for (let j = 4; j >= 0; j--) {
      const u = f - j * 0.05;
      if (u < 0) continue;
      const p = path(i, u);
      spark(g, p[0], p[1], (3.4 + Math.sqrt(w) * 9) * (1 - j * 0.13), c, filled * (j ? 0.4 * (1 - j / 5) : 1) * Math.min(1, (1 - f) * 6 + 0.25));
    }
    g.globalCompositeOperation = "source-over";
    const [px, py] = at(seats[i], RING_R);
    disc(g, px, py, r * 2.8, [[0, alpha(c, 0.48)], [1, alpha(c, 0)]]);
    g.fillStyle = c;
    g.beginPath();
    g.arc(px, py, r, 0, TURN);
    g.fill();
    g.fillStyle = "rgba(255, 255, 255, 0.55)";
    g.beginPath();
    g.arc(px - r * 0.22, py - r * 0.24, r * 0.34, 0, TURN);
    g.fill();
  });

  // The tag. Its rim takes the colour of whichever source is passing on that side.
  const ty = y + GLOBE_R - 1;
  g.beginPath();
  g.roundRect(x - 41, ty - 11.5, 82, 23, 11.5);
  g.fillStyle = "rgba(13, 38, 92, 0.93)";
  g.fill();
  const rim = g.createConicGradient(seats[0], x, ty);
  const order = sources.map((s, i) => [orbitSeat(i, sources.length), s.c]).sort((a, b) => a[0] - b[0]);
  for (const [place, c] of order) rim.addColorStop(place, c);
  rim.addColorStop(1, order[0][1]);
  g.strokeStyle = rim;
  g.lineWidth = 1.5;
  light(7);
  g.stroke();
  const letters = g.createLinearGradient(0, ty - 6, 0, ty + 6);
  letters.addColorStop(0, "#FFFFFF");
  letters.addColorStop(1, "#BCD6FF");
  g.fillStyle = letters;
  light(6);
  font(g, 600, 13);
  centred(g, "Certainty", x, ty + 4.7);
  dark();
  g.letterSpacing = "0px";
}
