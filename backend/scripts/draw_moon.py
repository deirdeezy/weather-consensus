"""Paint the Moon for the readings panel: original art, computed from the Moon's own map
(seas, bright craters and rays at their real longitudes and latitudes). No photo is used.

    uv run --with pillow python backend/scripts/draw_moon.py <out.png> [pixels]
"""
import sys

import numpy as np
from PIL import Image

N = int(sys.argv[2]) if len(sys.argv) > 2 else 512
S = 2  # drawn at twice the size, then reduced
rng = np.random.default_rng(7)

# longitude, latitude, radius (degrees), darkness
SEAS = [(-57, 20, 17, .9), (-62, 5, 13, .8), (-48, 35, 11, .75), (-45, -5, 11, .7), (-17, 33, 18.5, 1), (17.5, 27.5, 11, 1),
        (31, 9, 12.5, 1), (24, 4, 8, .9), (38, 14, 7, .9), (59, 17, 8, 1.05), (51, -5, 9.5, .85), (53, -13, 6, .75),
        (35, -15, 5.5, .85), (-16, -20, 10, .85), (-9, -14, 6, .7), (-39, -24, 6.5, 1), (-23, -10, 6.5, .85), (-31, 6, 9, .75),
        (4, 13, 4, .7), (2, 2, 3.5, .55), (-35, 57, 4, .55), (-18, 60, 4, .55), (0, 57, 4, .55), (18, 56, 4, .5), (34, 54, 3.5, .5),
        (86, 13, 5, .5), (80, 56, 5, .45), (-32, 45, 5, .8), (-92, -19, 5, .6)]
# longitude, latitude, floor radius, brightness, length of the rays
BRIGHT = [(-11.2, -43.3, 1.5, 1, 48), (-20, 9.6, 1.6, .85, 15), (-38, 8.1, .9, .8, 10), (-47.5, 23.7, .9, 1, 7),
          (46.8, 16.1, .8, .8, 9), (61, -9, 2, .5, 8), (-68, -5, .9, .6, 8), (39, 33, .8, .5, 7), (17, -46, 1, .35, 9),
          (30, -5, .7, .45, 5), (-2, 62, .9, .5, 12)]
DARK = [(-9.4, 51.6, 1.6, .9), (-68.5, -5.5, 3, .9)]  # Plato, Grimaldi


def noise(n, cells, octaves=6):
    out, amp = np.zeros((n, n)), 1.0
    for _ in range(octaves):
        g = rng.standard_normal((cells + 3, cells + 3))
        t = np.linspace(0, cells, n, endpoint=False)
        i, f = t.astype(int), t - t.astype(int)
        f = f * f * (3 - 2 * f)
        rows = g[i][:, :] * (1 - f)[:, None] + g[i + 1] * f[:, None]
        out += amp * (rows[:, i] * (1 - f)[None] + rows[:, i + 1] * f[None])
        cells, amp = min(cells * 2, n // 2), amp * .55
    return out / out.std()


n = N * S
half = n * .488
yy, xx = np.mgrid[0:n, 0:n]
x, y = (xx + .5 - n / 2) / half, (n / 2 - yy - .5) / half
r = np.hypot(x, y)
z = np.sqrt(np.clip(1 - r * r, 0, 1))


def angle(lon, lat, dx=0, dy=0):
    a, b = np.radians([lon, lat])
    return np.degrees(np.arccos(np.clip((x + dx) * np.cos(b) * np.sin(a) + (y + dy) * np.sin(b) + z * np.cos(b) * np.cos(a), -1, 1)))


warp_x, warp_y, fine, broad = noise(n, 14) * .0125, noise(n, 14) * .0125, noise(n, 40), noise(n, 9)
sea = np.zeros((n, n))
for lon, lat, size, dark in SEAS:
    d = angle(lon, lat, warp_x, warp_y)
    sea = np.maximum(sea, dark / (1 + np.exp((d - size) / 1.5)))
sea = np.clip(sea, 0, 1)

# Ground height: rolling highlands and craters of every size; seas are flooded and smooth.
height = fine * .30 + noise(n, 90, 4) * .22
for _ in range(1500):
    lon, lat = rng.uniform(-88, 88), np.degrees(np.arcsin(rng.uniform(-1, 1)))
    size = min(.55 * rng.pareto(1.9) + .45, 4.5)
    a, b = np.radians([lon, lat])
    cx, cy = np.cos(b) * np.sin(a), np.sin(b)
    px, py, w = int(n / 2 + cx * half), int(n / 2 - cy * half), int(np.radians(size) * half * 2.2) + 2
    box = np.s_[max(py - w, 0):py + w, max(px - w, 0):px + w]
    if height[box].size == 0:
        continue
    cz = np.cos(b) * np.cos(a)
    d = np.degrees(np.arccos(np.clip(x[box] * cx + y[box] * cy + z[box] * cz, -1, 1))) / size
    keep = 1 - .8 * sea[box]
    height[box] += keep * size * (np.exp(-((d - 1) / .22) ** 2) * .75 - .85 * np.exp(-(d / .8) ** 4))
gy, gx = np.gradient(height)
relief = np.clip((-gx - gy) * .62 * (N / 512), -1, 1)

tone = .785 + .04 * broad + .022 * fine - sea * (.36 + .05 * broad + .03 * fine)
for lon, lat, size, light, reach in BRIGHT:
    d = angle(lon, lat, warp_x * .15, warp_y * .15)
    a, b = np.radians([lon, lat])
    east = x * np.cos(a) - z * np.sin(a)
    north = -x * np.sin(b) * np.sin(a) + y * np.cos(b) - z * np.sin(b) * np.cos(a)
    turn = np.arctan2(north, east)
    rays = np.zeros((n, n))
    for k in range(13):
        at, wide, far = rng.uniform(-np.pi, np.pi), rng.uniform(.04, .13), reach * rng.uniform(.45, 1)
        off = np.abs((turn - at + np.pi) % (2 * np.pi) - np.pi)
        rays += rng.uniform(.4, 1) * np.exp(-(off / wide) ** 2) * np.exp(-(d / far) ** 2)
    tone += light * (.075 * np.clip(rays, 0, 1.2) * (1 + .3 * fine).clip(.3, 1.7) + .17 * np.exp(-(d / (size * 2.3)) ** 2)
                     - .10 * np.exp(-(d / (size * .75)) ** 4))
for lon, lat, size, dark in DARK:
    tone -= .22 * dark / (1 + np.exp((angle(lon, lat) - size) / .35))
tone = tone * (1 + .20 * relief) * (.60 + .40 * z ** .5)
tone = np.clip((tone - .5) * 1.18 + .5, 0, 1)

shadow, light = np.array([44, 54, 82]), np.array([252, 249, 240])
rgb = shadow + (light - shadow) * tone[..., None] ** 1.05
alpha = np.clip((1 - r) * half / S + .5, 0, 1) * 255
image = Image.fromarray(np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8), "RGBA")
image.resize((N, N), Image.LANCZOS).save(sys.argv[1], optimize=True)
