// The thinking mind (owner, 23 Dec 2026): a small turning globe where the source lines meet.
// Pulses run in along every line, faster for a source with more weight, and each source's colour
// fills a share of the links and points equal to its real weight for that day.
// Same drawing as ios/WeatherConsensus/Screens/ThinkingMind.swift; keep the two in step.

import { WHITE, noise, shapeOf, sourceShare, spark } from "./mind-parts.js";
import { drawOrbit } from "./orbit.js";

export { sourceShare };

const STILL = 4.5; // the frame shown under Reduce Motion

const GLOBE = shapeOf(30, 0.42);
const ICON = shapeOf(14, 0.95); // fewer points, so it reads at icon size

/** One frame. `waves`: [{ p: [x0,y0,x1,y1,x2,y2,x3,y3], c: colour, w: weight }]. */
export function drawMind(g, { x, y, r: R, waves, icon = false }, t) {
  const { nodes, links } = icon ? ICON : GLOBE;
  const weights = waves.map((wave) => wave.w);
  const color = (i) => waves[sourceShare(i, weights)].c;
  const k = icon ? R / 23 : Math.max(0.72, R / 42);

  g.globalCompositeOperation = "source-over";
  const halo = g.createRadialGradient(x, y, 0, x, y, R * 1.6);
  halo.addColorStop(0, "rgba(76, 141, 255, 0.4)");
  halo.addColorStop(1, "rgba(76, 141, 255, 0)");
  g.fillStyle = halo;
  g.fillRect(x - R * 1.6, y - R * 1.6, R * 3.2, R * 3.2);

  // Deep navy behind the globe, so it reads over bright cloud.
  const dark = g.createRadialGradient(x, y, 0, x, y, R * 1.35);
  dark.addColorStop(0, "rgba(8, 28, 80, 0.86)");
  dark.addColorStop(0.68, "rgba(8, 28, 80, 0.74)");
  dark.addColorStop(1, "rgba(8, 28, 80, 0)");
  g.fillStyle = dark;
  g.fillRect(x - R * 1.35, y - R * 1.35, R * 2.7, R * 2.7);

  g.globalCompositeOperation = "lighter";
  g.lineCap = "round";
  waves.forEach(({ p, c, w }, i) => {
    if (!p) return;
    for (let j = 0; j < 2; j++) {
      const f = (t * (0.16 + w * 1.1) + j / 2 + noise(i)) % 1;
      const m = 1 - f;
      const at = (o) => m ** 3 * p[o] + 3 * m * m * f * p[o + 2] + 3 * m * f * f * p[o + 4] + f ** 3 * p[o + 6];
      spark(g, at(0), at(1), (7 + w * 22) * k, c, f * 8);
    }
  });

  const a = t * 0.35;
  const points = nodes.map(([nx, ny, nz]) => {
    const X = nx * Math.cos(a) + nz * Math.sin(a);
    const Z = -nx * Math.sin(a) + nz * Math.cos(a);
    return [X, ny * Math.cos(0.35) - Z * Math.sin(0.35), ny * Math.sin(0.35) + Z * Math.cos(0.35)];
  });
  links.forEach(([from, to], i) => {
    const A = points[from];
    const B = points[to];
    const z = (A[2] + B[2]) / 2;
    const on = 0.5 + 0.5 * Math.sin(t * 1.1 + i * 1.7);
    g.strokeStyle = color(i);
    g.globalAlpha = (0.3 + 0.7 * on) * (0.62 + 0.38 * z);
    g.lineWidth = (1 + 2.2 * on) * k * (icon ? 1.5 : 1);
    g.beginPath();
    g.moveTo(x + A[0] * R, y + A[1] * R);
    g.lineTo(x + B[0] * R, y + B[1] * R);
    g.stroke();
    if (i % 3 === 0) {
      const f = (t * 0.8 + noise(i)) % 1;
      spark(g, x + (A[0] + (B[0] - A[0]) * f) * R, y + (A[1] + (B[1] - A[1]) * f) * R, 6 * k, color(i), 0.9 * (0.6 + 0.4 * z));
    }
  });
  points.forEach((v, i) => {
    const pulse = 1 + 0.5 * Math.max(0, Math.sin(t * 1.9 + i * 2.4));
    spark(g, x + v[0] * R, y + v[1] * R, (7 + 3.5 * v[2]) * pulse * k, i % (icon ? 2 : 4) ? WHITE : color(i), 0.7 + 0.3 * v[2]);
  });
  spark(g, x, y, R * (0.42 + 0.06 * Math.sin(t * 2.4)), WHITE, 0.75);
  g.globalCompositeOperation = "source-over";
}

let globes = []; // the canvases over source lines, and the Certainty tile
let icons = []; // the small globes on the Consensus tabs
let lastFrame = 0;
let request = 0;
let watchers = [];

/** The live globe at icon size, for the Consensus tab. `sources`: [{ c: colour, w: weight }]. */
export function mindIcon(sources, size) {
  const data = JSON.stringify(sources).replace(/&/g, "&amp;").replace(/"/g, "&quot;");
  return `<canvas class="mind-icon" data-size="${size}" data-sources="${data}" style="width:${size}px;height:${size}px" aria-hidden="true"></canvas>`;
}

function paintIcon(canvas, t) {
  const g = canvas.isConnected && canvas.offsetParent !== null ? canvas.getContext?.("2d") : null;
  if (!g) return;
  const size = Number(canvas.dataset.size);
  if (!canvas.mindWaves) {
    canvas.mindWaves = JSON.parse(canvas.dataset.sources);
    canvas.density = Math.min(3, window.devicePixelRatio || 1);
    canvas.width = canvas.height = Math.round(size * canvas.density);
  }
  g.setTransform(canvas.density, 0, 0, canvas.density, 0, 0);
  g.clearRect(0, 0, size, size);
  drawMind(g, { x: size / 2, y: size / 2, r: size * 0.375, waves: canvas.mindWaves, icon: true }, t);
}

const FILL_S = 1.2; // seconds for the number to count up
let orbitKey = null; // the place and Certainty last shown, so a redraw does not count up again
let orbitFrom = -99;

function paintOrbit(canvas, t) {
  const g = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!g || !width || !height) return;
  if (!canvas.mindScene) {
    const density = Math.min(3, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * density);
    canvas.height = Math.round(height * density);
    canvas.mindScene = { density, sources: JSON.parse(canvas.dataset.sources), ink: document.createElement("canvas") };
  }
  if (canvas.dataset.key !== orbitKey) {
    orbitKey = canvas.dataset.key;
    orbitFrom = t === STILL ? -99 : t;
  }
  const { density, sources, ink } = canvas.mindScene;
  const share = canvas.dataset.share === "" ? null : Number(canvas.dataset.share);
  g.setTransform(density, 0, 0, density, 0, 0);
  g.clearRect(0, 0, width, height);
  const filled = 1 - (1 - Math.min(1, Math.max(0, (t - orbitFrom) / FILL_S))) ** 3;
  drawOrbit(g, { width, height, density, ink, sources, share, filled }, t);
}

function paint(canvas, t) {
  if (canvas.classList.contains("certainty-orbit")) return paintOrbit(canvas, t);
  const svg = canvas.parentElement?.querySelector(".source-waves-svg");
  const g = canvas.getContext("2d");
  if (!svg || !g) return;
  if (!canvas.mindScene) {
    const scene = JSON.parse(canvas.dataset.mind);
    const own = canvas.getBoundingClientRect();
    const box = svg.getBoundingClientRect();
    if (!own.width || !box.width) return;
    const density = Math.min(3, window.devicePixelRatio || 1);
    canvas.width = Math.round(own.width * density);
    canvas.height = Math.round(own.height * density);
    const scale = (box.width / scene.width) * density;
    canvas.mindScene = { scene, scale, dx: (box.left - own.left) * density, dy: (box.top - own.top) * density - scene.top * scale };
  }
  const { scene, scale, dx, dy } = canvas.mindScene;
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.setTransform(scale, 0, 0, scale, dx, dy);
  drawMind(g, scene, t);
}

function tick(ms) {
  request = 0;
  const seen = globes.filter((canvas) => canvas.isConnected && canvas.mindSeen);
  if (!seen.length && !icons.some((icon) => icon.isConnected)) return; // stops by itself on another page
  if (ms - lastFrame > 30) {
    lastFrame = ms;
    for (const canvas of seen) paint(canvas, ms / 1000);
    for (const icon of icons) paintIcon(icon, ms / 1000);
  }
  request = requestAnimationFrame(tick);
}

/** Bring the page's globes to life; call after every redraw. Safe where there is no canvas. */
export function startMind(root) {
  if (typeof IntersectionObserver === "undefined" || !root?.querySelectorAll) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wake = () => {
    if (!still && !request) request = requestAnimationFrame(tick);
  };
  const now = still ? STILL : performance.now() / 1000;
  const found = [...root.querySelectorAll(".mind-icon")];
  if (found.length !== icons.length || found.some((icon, i) => icon !== icons[i])) {
    icons = found;
    for (const icon of icons) paintIcon(icon, now);
    wake();
  } else if (still) {
    for (const icon of icons) paintIcon(icon, now); // one may have come into view with a new width
  }
  const canvases = [...root.querySelectorAll(".mind-canvas, .certainty-orbit")].filter((canvas) => canvas.getContext);
  if (canvases.length === globes.length && canvases.every((canvas, i) => canvas === globes[i])) return;
  for (const watcher of watchers) watcher.disconnect();
  watchers = [];
  globes = canvases;
  for (const canvas of globes) {
    canvas.mindSeen = true;
    const eye = new IntersectionObserver((entries) => {
      canvas.mindSeen = entries.at(-1).isIntersecting;
      if (!canvas.mindSeen) return;
      if (still) paint(canvas, STILL);
      else wake();
    });
    eye.observe(canvas);
    const ruler = new ResizeObserver(() => {
      canvas.mindScene = null;
      if (still) paint(canvas, STILL);
    });
    ruler.observe(canvas);
    watchers.push(eye, ruler);
    paint(canvas, now); // no empty frame after a redraw
  }
  if (globes.length) wake();
  if (still) document.fonts?.ready.then(() => globes.forEach((canvas) => canvas.isConnected && paint(canvas, STILL))); // the number needs Inter
}
