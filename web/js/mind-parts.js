// Pieces shared by the live globes: js/mind.js (source lines and icons) and js/orbit.js (the Certainty tile).

export const WHITE = "#EAF3FF";

export const noise = (n) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

/** The globe's points and links. */
export function shapeOf(count, reach) {
  const nodes = Array.from({ length: count }, (_, i) => {
    const y = 1 - (2 * (i + 0.5)) / count;
    const r = Math.sqrt(1 - y * y);
    return [Math.cos(i * 2.39996) * r, y, Math.sin(i * 2.39996) * r];
  });
  const links = [];
  nodes.forEach((a, i) => nodes.forEach((b, j) => {
    if (j > i && (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2 < reach) links.push([i, j]);
  }));
  return { nodes, links };
}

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

export function spark(g, x, y, r, color, alpha) {
  g.globalAlpha = Math.min(1, Math.max(0, alpha));
  g.drawImage(sprite(color), x - r, y - r, r * 2, r * 2);
  g.globalAlpha = 1;
}
