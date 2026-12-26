"""Pictures without the game: view(T, C, (x, y)) draws triangles k x 3 x 3 with colours k x 3 (as light) as Dota's camera shows them, top=True from straight above."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from dota_mesh import screen
from terrain import raster
SUN = np.array([.42, -.5, .76]); SUN /= np.linalg.norm(SUN)


def view(T, C, at, size=(1280, 720), top=False, wide=2800., z0=128., dist=1700., light=True):
    ss = 2; w, h = size[0] * ss, size[1] * ss; a = np.radians(89.9 if top else 57); f = np.array([0, np.cos(a), -np.sin(a)]); r = np.array([1., 0, 0]); u = np.cross(r, f); dist = 60000. if top else dist; eye = np.array([*at, z0]) - f * dist; N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.linalg.norm(N, axis=1).clip(1e-9)[:, None]
    p = T - eye; d = p @ f; front = ((N * (eye - T.mean(1))).sum(1) > 0) & (d.min(1) > 60); p, d, c, n = p[front], d[front], C[front], N[front]; k = dist * w / wide; X = (p @ r) / d * k + w / 2; Y = (p @ u) / d * k + h / 2; on = (X.max(1) > 0) & (X.min(1) < w) & (Y.max(1) > 0) & (Y.min(1) < h); P = np.stack([X, Y, 1e6 / d], 2)[on]; c, n = c[on], n[on]
    _, who = raster(P, 1.0, np.zeros(2), (w, h)); lit = c * (.52 + .62 * np.maximum(n @ SUN, 0))[:, None] if light else c; im = np.full((w, h, 3), .012); g = who >= 0; im[g] = lit[who[g]]; im = im.reshape(size[0], ss, size[1], ss, 3).mean((1, 3)); return Image.fromarray((screen(im.transpose(1, 0, 2)[::-1]) * 255).astype(np.uint8)), int(on.sum())
