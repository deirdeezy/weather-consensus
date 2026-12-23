"""Paint the whole Moon for the readings panel, as a map that wraps right round it: original art, computed from the
Moon's own map (seas, bright craters and rays at their real longitudes and latitudes, far side included). No photo is used.
The apps turn it (web/js/moon.js, ios/WeatherConsensus/Screens/TurningMoon.swift), adding the edge shade and tonight's phase.

    uv run --with pillow python backend/scripts/draw_moon.py <out.png|out.webp> [pixels across]
"""
import sys

import numpy as np
from PIL import Image

N = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
S = 2  # drawn at twice the size, then reduced
rng = np.random.default_rng(7)

# longitude, latitude, radius (degrees), darkness
SEAS = [(-57, 20, 17, .9), (-62, 5, 13, .8), (-48, 35, 11, .75), (-45, -5, 11, .7), (-17, 33, 18.5, 1), (17.5, 27.5, 11, 1),
        (31, 9, 12.5, 1), (24, 4, 8, .9), (38, 14, 7, .9), (59, 17, 8, 1.05), (51, -5, 9.5, .85), (53, -13, 6, .75),
        (35, -15, 5.5, .85), (-16, -20, 10, .85), (-9, -14, 6, .7), (-39, -24, 6.5, 1), (-23, -10, 6.5, .85), (-31, 6, 9, .75),
        (4, 13, 4, .7), (2, 2, 3.5, .55), (-35, 57, 4, .55), (-18, 60, 4, .55), (0, 57, 4, .55), (18, 56, 4, .5), (34, 54, 3.5, .5),
        (86, 13, 5, .5), (87.5, 1, 6, .5), (80, 56, 5, .45), (93, -39, 8, .45), (-32, 45, 5, .8), (-93, -19, 5, .6),
        # the far side: Moscoviense, Ingenii, Tsiolkovskiy, and the broad, faint South Pole-Aitken basin
        (148, 27, 4.5, .85), (163.5, -34, 4, .7), (129, -20.4, 2.6, 1), (-169, -53, 30, .3)]
# longitude, latitude, floor radius, brightness, length of the rays
BRIGHT = [(-11.2, -43.3, 1.5, 1, 48), (-20, 9.6, 1.6, .85, 15), (-38, 8.1, .9, .8, 10), (-47.5, 23.7, .9, 1, 7),
          (46.8, 16.1, .8, .8, 9), (61, -9, 2, .5, 8), (-68, -5, .9, .6, 8), (39, 33, .8, .5, 7), (17, -46, 1, .35, 9),
          (30, -5, .7, .45, 5), (-2, 62, .9, .5, 12),
          (103, 36, .6, 1, 22), (-163, 22.4, 1.2, .9, 20), (-113.5, 18.4, 1, .8, 16), (-164.5, -10.3, .9, .8, 12)]
DARK = [(-9.4, 51.6, 1.6, .9), (-68.5, -5.5, 3, .9)]  # Plato, Grimaldi


H, W = N * S // 2, N * S
lat, lon = np.meshgrid(np.pi / 2 - (np.arange(H) + .5) / H * np.pi, (np.arange(W) + .5) / W * 2 * np.pi - np.pi, indexing="ij")
P = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)])  # east, north, towards us


def noise(cells, octaves=6):
    """Value noise in space, read on the ball: no seam and no pinching at the poles."""
    out, amp = np.zeros((H, W)), 1.0
    for _ in range(octaves):
        g = rng.standard_normal((cells + 2,) * 3)
        t = (P + 1) / 2 * cells
        i = np.minimum(t.astype(int), cells - 1)
        f = t - i
        f = f * f * (3 - 2 * f)
        for c in range(8):
            o = (c & 1, c >> 1 & 1, c >> 2)
            out += amp * g[i[0] + o[0], i[1] + o[1], i[2] + o[2]] * np.prod([f[k] if o[k] else 1 - f[k] for k in range(3)], axis=0)
        cells, amp = min(cells * 2, 200), amp * .55
    return out / out.std()


def spot(lon0, lat0):
    a, b = np.radians([lon0, lat0])
    return np.array([np.cos(b) * np.sin(a), np.sin(b), np.cos(b) * np.cos(a)])


def angle(lon0, lat0, shift=None, box=np.s_[:, :]):
    p = P[(slice(None), *box)]
    if shift is not None:
        p = p + shift
    return np.degrees(np.arccos(np.clip(np.tensordot(spot(lon0, lat0), p, 1), -1, 1)))


warp = np.stack([noise(14) * .0125 for _ in range(3)])
fine, broad = noise(40), noise(9)
sea = np.zeros((H, W))
for lon0, lat0, size, dark in SEAS:
    sea = np.maximum(sea, dark / (1 + np.exp((angle(lon0, lat0, warp) - size) / (1.5 if size < 25 else 5))))
sea = np.clip(sea, 0, 1)

# Ground height: rolling highlands and craters of every size; seas are flooded and smooth.
height = fine * .30 + noise(90, 4) * .22
per = H / 180  # pixels in a degree
for _ in range(3200):
    lon0, lat0 = rng.uniform(-180, 180), np.degrees(np.arcsin(rng.uniform(-1, 1)))
    size = min(.55 * rng.pareto(1.9) + .45, 4.5)
    if abs(lat0) > 82:
        continue
    row, high = int((90 - lat0) * per), int(size * 2.2 * per) + 2
    wide = int(high / np.cos(np.radians(min(abs(lat0) + size * 2.2, 86)))) + 2
    rows = np.arange(max(row - high, 0), min(row + high, H))
    cols = np.arange(int((lon0 + 180) * per) - wide, int((lon0 + 180) * per) + wide) % W
    box = np.ix_(rows, np.unique(cols))
    d = angle(lon0, lat0, box=box) / size
    height[box] += (1 - .8 * sea[box]) * size * (np.exp(-((d - 1) / .22) ** 2) * .75 - .85 * np.exp(-(d / .8) ** 4))
down = np.gradient(height, axis=0)
along = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2 / np.maximum(np.cos(lat), .15)
relief = np.clip((-along - down) * (H / np.pi) / 500 * .62, -1, 1)

tone = .785 + .04 * broad + .022 * fine - sea * (.36 + .05 * broad + .03 * fine)
for lon0, lat0, size, light, reach in BRIGHT:
    d = angle(lon0, lat0, warp * .15)
    a, b = np.radians([lon0, lat0])
    east = P[0] * np.cos(a) - P[2] * np.sin(a)
    north = -P[0] * np.sin(b) * np.sin(a) + P[1] * np.cos(b) - P[2] * np.sin(b) * np.cos(a)
    turn = np.arctan2(north, east)
    rays = np.zeros((H, W))
    for k in range(13):
        at, wide, far = rng.uniform(-np.pi, np.pi), rng.uniform(.04, .13), reach * rng.uniform(.45, 1)
        off = np.abs((turn - at + np.pi) % (2 * np.pi) - np.pi)
        rays += rng.uniform(.4, 1) * np.exp(-(off / wide) ** 2) * np.exp(-(d / far) ** 2)
    tone += light * (.075 * np.clip(rays, 0, 1.2) * (1 + .3 * fine).clip(.3, 1.7) + .17 * np.exp(-(d / (size * 2.3)) ** 2)
                     - .10 * np.exp(-(d / (size * .75)) ** 4))
for lon0, lat0, size, dark in DARK:
    tone -= .22 * dark / (1 + np.exp((angle(lon0, lat0) - size) / .35))
tone = np.clip(tone * (1 + .20 * relief) / 1.25, 0, 1)  # the apps multiply by 1.25 again

image = Image.fromarray((tone * 255).round().astype(np.uint8), "L").resize((N, N // 2), Image.LANCZOS)
image.save(sys.argv[1], **({"quality": 82, "method": 6} if sys.argv[1].endswith("webp") else {"optimize": True}))
