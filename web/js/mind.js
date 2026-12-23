// The thinking mind (owner, 23 Dec 2026): a small turning globe where the source lines meet.
// Pulses run in along every line, faster for a source with more weight, and each source's colour
// fills a share of the links and points equal to its real weight for that day.
// Same drawing as ios/WeatherConsensus/Screens/ThinkingMind.swift; keep the two in step.

const TURN = Math.PI * 2;
const WHITE = "#EAF3FF";
const STILL = 4.5; // the frame shown under Reduce Motion

const noise = (n) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

const NODES = Array.from({ length: 30 }, (_, i) => {
  const y = 1 - (2 * (i + 0.5)) / 30;
  const r = Math.sqrt(1 - y * y);
  return [Math.cos(i * 2.39996) * r, y, Math.sin(i * 2.39996) * r];
});
const LINKS = [];
NODES.forEach((a, i) => NODES.forEach((b, j) => {
  if (j > i && (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2 < 0.42) LINKS.push([i, j]);
}));

/** Which source colours item `i`: spread evenly, so each source's share of the items follows its weight. */
export function sourceShare(i, weights) {
  const total = weights.reduce((sum, w) => sum + w, 0);
  if (!(total > 0)) return weights.length ? i % weights.length : 0;
  let left = (((i + 0.5) * 0.618034) % 1) * total;
  for (let k = 0; k < weights.length; k++) {
    left -= weights[k];
    if (left < 0) return k;
  }
  return weights.length - 1;
}

const sprites = new Map();
function sprite(color) {
  if (!sprites.has(color)) {
    const s = document.createElement("canvas");
    s.width = s.height = 64;
    const g = s.getContext("2d");
    const glow = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    glow.addColorStop(0, "#FFFFFF");
    glow.addColorStop(0.14, color);
    glow.addColorStop(0.4, `${color}55`);
    glow.addColorStop(1, `${color}00`);
    g.fillStyle = glow;
    g.fillRect(0, 0, 64, 64);
    sprites.set(color, s);
  }
  return sprites.get(color);
}

function spark(g, x, y, r, color, alpha) {
  g.globalAlpha = Math.min(1, Math.max(0, alpha));
  g.drawImage(sprite(color), x - r, y - r, r * 2, r * 2);
  g.globalAlpha = 1;
}

/** One frame. `waves`: [{ p: [x0,y0,x1,y1,x2,y2,x3,y3], c: colour, w: weight }]. */
export function drawMind(g, { x, y, r: R, waves }, t) {
  const weights = waves.map((wave) => wave.w);
  const color = (i) => waves[sourceShare(i, weights)].c;
  const k = Math.max(0.72, R / 42);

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
    for (let j = 0; j < 2; j++) {
      const f = (t * (0.16 + w * 1.1) + j / 2 + noise(i)) % 1;
      const m = 1 - f;
      const at = (o) => m ** 3 * p[o] + 3 * m * m * f * p[o + 2] + 3 * m * f * f * p[o + 4] + f ** 3 * p[o + 6];
      spark(g, at(0), at(1), (7 + w * 22) * k, c, f * 8);
    }
  });

  const a = t * 0.35;
  const points = NODES.map(([nx, ny, nz]) => {
    const X = nx * Math.cos(a) + nz * Math.sin(a);
    const Z = -nx * Math.sin(a) + nz * Math.cos(a);
    return [X, ny * Math.cos(0.35) - Z * Math.sin(0.35), ny * Math.sin(0.35) + Z * Math.cos(0.35)];
  });
  LINKS.forEach(([from, to], i) => {
    const A = points[from];
    const B = points[to];
    const z = (A[2] + B[2]) / 2;
    const on = 0.5 + 0.5 * Math.sin(t * 1.1 + i * 1.7);
    g.strokeStyle = color(i);
    g.globalAlpha = (0.3 + 0.7 * on) * (0.62 + 0.38 * z);
    g.lineWidth = (1 + 2.2 * on) * k;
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
    spark(g, x + v[0] * R, y + v[1] * R, (7 + 3.5 * v[2]) * pulse * k, i % 4 ? WHITE : color(i), 0.7 + 0.3 * v[2]);
  });
  spark(g, x, y, R * (0.42 + 0.06 * Math.sin(t * 2.4)), WHITE, 0.75);
  g.globalCompositeOperation = "source-over";
}

let running = null; // the canvas being drawn
let onScreen = true;
let lastFrame = 0;
let request = 0;
let eye = null;
let ruler = null;

function paint(t) {
  const canvas = running;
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
  if (!running?.isConnected || !onScreen) return; // stops by itself off screen or on another page
  if (ms - lastFrame > 30) {
    lastFrame = ms;
    paint(ms / 1000);
  }
  request = requestAnimationFrame(tick);
}

/** Bring the page's mind to life; call after every redraw. Safe where there is no canvas. */
export function startMind(root) {
  const canvas = root?.querySelector?.(".mind-canvas") ?? null;
  if (canvas === running) return;
  eye?.disconnect();
  ruler?.disconnect();
  running = canvas;
  if (!canvas?.getContext || typeof IntersectionObserver === "undefined") return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wake = () => {
    if (still) paint(STILL);
    else if (!request) request = requestAnimationFrame(tick);
  };
  onScreen = true;
  eye = new IntersectionObserver((entries) => {
    onScreen = entries.at(-1).isIntersecting;
    if (onScreen) wake();
  });
  eye.observe(canvas);
  ruler = new ResizeObserver(() => {
    canvas.mindScene = null;
    if (still) paint(STILL);
  });
  ruler.observe(canvas);
  paint(still ? STILL : performance.now() / 1000); // no empty frame after a redraw
  wake();
}
