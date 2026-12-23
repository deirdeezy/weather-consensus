// The turning moon (owner, 23 Dec 2026): the painted map (backend/scripts/draw_moon.py) wrapped round a ball that
// turns once every 40 seconds, far side included, with tonight's real phase held still on it.
// Same drawing as ios/WeatherConsensus/Screens/TurningMoon.swift; keep the two in step.

/** Seconds for one full turn. */
export const TURN = 40;
const FRAME = 1000 / 20;
const DARK = [44, 54, 82], LIGHT = [252, 249, 240], UNLIT = [18, 28, 56];

/** How brightly the sun lights a spot on the disc (x right, z towards us), 0 to 1, with a soft edge to the shadow. */
export function sunlight(x, z, elongation) {
  const e = (elongation * Math.PI) / 180;
  return Math.min(1, Math.max(0, (x * Math.sin(e) - z * Math.cos(e)) / 0.07 + 0.5));
}

/** Everything about each pixel that does not change as the moon turns. */
export function moonPixels(size, elongation, width, height) {
  const at = [], row = [], column = [], shade = [], lit = [], alpha = [];
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      const x = ((i + 0.5) / size) * 2 - 1, y = 1 - ((j + 0.5) / size) * 2, r = Math.hypot(x, y);
      const cover = Math.min(1, (1 - r) * (size / 2) + 0.5);
      if (cover <= 0) continue;
      const z = Math.sqrt(Math.max(0, 1 - r * r));
      at.push((j * size + i) * 4);
      row.push(Math.min(height - 1, Math.floor((0.5 - Math.asin(y) / Math.PI) * height)) * width);
      column.push((Math.atan2(x, z) / (2 * Math.PI) + 0.5) * width);
      shade.push(0.6 + 0.4 * Math.sqrt(z));
      lit.push(0.16 + 0.84 * sunlight(x, z, elongation));
      alpha.push(Math.round(cover * 255));
    }
  }
  return { at, row, column, shade, lit, alpha };
}

const TONE = Array.from({ length: 321 }, (_, i) => Math.min(1, Math.max(0, (i / 256 - 0.5) * 1.18 + 0.5)) ** 1.05);

/** One frame into RGBA `out`. `turn` is 0 to 1; the ground moves from left to right, as it does on the real ball. */
export function drawMoon(out, pixels, map, width, turn) {
  const shift = (1 - (turn % 1)) * width;
  for (let k = 0; k < pixels.at.length; k++) {
    const u = pixels.column[k] + shift, whole = Math.floor(u), part = u - whole, row = pixels.row[k];
    const ground = map[row + (whole % width)] * (1 - part) + map[row + ((whole + 1) % width)] * part;
    const tone = TONE[Math.round(ground * 1.25 * pixels.shade[k])], lit = pixels.lit[k], o = pixels.at[k];
    for (let c = 0; c < 3; c++) out[o + c] = UNLIT[c] + (DARK[c] + (LIGHT[c] - DARK[c]) * tone - UNLIT[c]) * lit;
    out[o + 3] = pixels.alpha[k];
  }
}

let map = null, loading = null, running = null, frame = null, eye = null, request = 0, last = 0, onScreen = true;

function loadMap() {
  loading ??= new Promise((done) => {
    const image = new Image();
    image.onload = () => {
      const page = document.createElement("canvas");
      [page.width, page.height] = [image.naturalWidth, image.naturalHeight];
      const g = page.getContext("2d", { willReadFrequently: true });
      g.drawImage(image, 0, 0);
      const data = g.getImageData(0, 0, page.width, page.height).data;
      map = { width: page.width, height: page.height, tone: Uint8Array.from({ length: data.length / 4 }, (_, i) => data[i * 4]) };
      done();
    };
    image.onerror = () => { loading = null; done(); };
    image.src = "img/moon-map.webp";
  });
  return loading;
}

function paint(seconds) {
  if (!running || !map) return;
  const size = Math.round(running.clientWidth * Math.min(3, window.devicePixelRatio || 1));
  if (!size) return;
  if (frame?.canvas !== running || frame.size !== size) {
    running.width = running.height = size;
    const g = running.getContext("2d");
    frame = { canvas: running, size, g, picture: g.createImageData(size, size),
      pixels: moonPixels(size, Number(running.dataset.moon), map.width, map.height) };
  }
  drawMoon(frame.picture.data, frame.pixels, map.tone, map.width, seconds / TURN);
  frame.g.putImageData(frame.picture, 0, 0);
}

function tick(now) {
  request = 0;
  if (!running?.isConnected || !onScreen) return;
  request = requestAnimationFrame(tick);
  if (now - last < FRAME - 2) return;
  last = now;
  paint(now / 1000);
}

/** Call after every page draw. Stops off screen; stands still, on the face we know, under Reduce Motion. */
export function startMoon(root) {
  const canvas = root?.querySelector?.(".moon-disc") ?? null;
  if (canvas === running) return;
  eye?.disconnect();
  running = canvas;
  if (!canvas?.getContext || typeof IntersectionObserver === "undefined") return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wake = () => {
    paint(still ? 0 : performance.now() / 1000);
    if (!still && !request) request = requestAnimationFrame(tick);
  };
  onScreen = true;
  eye = new IntersectionObserver((entries) => {
    onScreen = entries.at(-1).isIntersecting;
    if (onScreen) wake();
  });
  eye.observe(canvas);
  if (map) wake();
  else loadMap().then(() => { if (canvas === running) wake(); });
}
