"""Colours for the net of terrain.py, and all layers of the map: .venv/bin/python tools/ground.py [--look x y] -> ~/.local/share/d2-lowpoly-map/ground.npz"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from terrain import *
rgb = lambda s: linear([int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)])
LOOKS = {"calm": ("425c30 4e6936 5a743d", "5d5a42 68674c 737356", "53554e 5e6058 6a6b63", "383a3c 424546 4c4f50", "2f3734 39413d 434c46", "2b2930 35333b 403d44", "173542 204853 346067"),       # dark, middle, light: grass, path, rock of the Radiant; earth, path, rock of the Dire; water
         "warm": ("6f8a3a 82a03f 97b34a", "a08455 b39764 c4a974", "7d7a6a 8c8979 9c9988", "665766 746473 82727f", "4c4f45 595c50 67695c", "433c45 514952 5f5660", "1f5f68 2c7f86 52a5a4")}
LIGHT = .62


def dice(a, b, seed): n = a * 374761393 + b * 668265263 + seed * 1442695041 & 0xffffffff; n = (n ^ n >> 13) * 1274126177 & 0xffffffff; return ((n ^ n >> 16) & 0xffff) / 65535


def hills(P, size, seed):
    """Smooth chance, 0 to 1, over the map."""
    q = P / size; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f); a, b = i[:, 0], i[:, 1]; return (dice(a, b, seed) * (1 - f[:, 0]) + dice(a + 1, b, seed) * f[:, 0]) * (1 - f[:, 1]) + (dice(a, b + 1, seed) * (1 - f[:, 0]) + dice(a + 1, b + 1, seed) * f[:, 0]) * f[:, 1]


def paint(T, kind, wet, path, shore, mean, look="calm"):
    """One colour a facet. High ground is lighter, walls are dark, paths have one tone, neighbours differ by a few per cent."""
    R = np.array([[rgb(c) for c in r.split()] for r in LOOKS[look]]); mid = T.mean(1); q = np.round(mid[:, :2]).astype(np.int64); t = ((hills(mid[:, :2], 1900, 1) * .6 + hills(mid[:, :2], 700, 2) * .4 - .5) * 1.5 + .5 + (dice(q[:, 0], q[:, 1], 3) - .5) * .24).clip(0, 1) * 2; m = mean[:, :7].copy(); dire = m[:, 3:6].sum(1) / np.maximum(m[:, :6].sum(1), 1e-6); dire = 1 / (1 + np.exp(-9 * (dire - .5)))
    m[:, [PATH, D_PATH]] *= .25; m[:, [ROCK, D_ROCK]] *= .8; side = np.stack([m[:, 0], m[:, 1], m[:, 2]], 1), np.stack([m[:, 3], m[:, 4], m[:, 5]], 1); w = np.zeros((len(T), 7)); soft = lambda s: (lambda e: e / e.sum(1, keepdims=True))(np.exp(6 * s / np.maximum(s.sum(1, keepdims=True), 1e-6))); w[:, :3] = soft(side[0]) * (1 - dire)[:, None]; w[:, 3:6] = soft(side[1]) * dire[:, None]
    on = np.zeros_like(w); on[:, PATH], on[:, D_PATH] = 1 - dire, dire; w[path] = on[path]; rock = np.zeros_like(w); rock[:, ROCK], rock[:, D_ROCK] = 1 - dire, dire; w[kind == 2] = rock[kind == 2]; w[wet] = 0; w[wet, WATER] = 1; t[wet] = (2 - 2 * (shore[wet] / 420).clip(0, 1) + (dice(q[wet, 0], q[wet, 1], 4) - .5) * .22).clip(0, 2)
    i = np.minimum(t.astype(int), 1); f = (t - i)[:, None]; C = sum(w[:, k:k + 1] * (R[k][i] * (1 - f) + R[k][i + 1] * f) for k in range(7)); C *= (np.interp(mid[:, 2], [-256, 0, 128, 256, 384, 640], [.70, .80, .94, 1.12, 1.24, 1.34]) * np.where(kind == 2, .52, np.where(kind == 1, .93, 1)) * (1 + (dice(q[:, 0], q[:, 1], 5) - .5) * np.where(kind == 2, .22, .07)))[:, None]
    if mean.shape[1] > 7: lava = mean[:, 7] > .5; C[lava] = rgb("c8501e") * (1 + (dice(q[lava, 0], q[lava, 1], 6) - .5) * .5)[:, None]
    return C


SKIP = re.compile(r"grass_clump|props_generic|nav_walk|black|flow|waterfall")


def read(base, whole):
    """{layer: (P, shares k x 3 x 8)}, triangles of the water."""
    A = Paint(base, whole); out, wet, known = {}, [], {}
    for n, i, p, l, tint in pieces(base):
        mat = str(p["call"]["m_material"]).replace("path_destruction", "path")
        if "water_generic" in mat: wet.append(places(p)); continue
        if SKIP.search(mat): continue
        R = p["rows"][p["tri"]]; f = p["fields"]; s = np.zeros((*R.shape[:2], 8), "f4"); four = A.material(mat)[3]
        if "lava" in mat: s[..., 7] = 1
        elif four is None: s[..., ROCK if "stone" in mat else GRASS] = 1
        else:
            at = lambda k: R[..., f["TEXCOORD", k]:f["TEXCOORD", k] + 4] / 255 if ("TEXCOORD", k) in f else np.zeros((*R.shape[:2], 4)); w = at(1) + 1e-3; w = w / w.sum(-1, keepdims=True); b = (at(2) * four[2])[..., 2]
            if "dire" in mat and "radiant" not in mat: s[..., 3], s[..., 4], s[..., 5] = w[..., 1], w[..., 2], w[..., 0] + w[..., 3]
            else: s[..., 0], s[..., 1], s[..., 2] = w[..., 1] + w[..., 2] * (1 - b), w[..., 0] + w[..., 2] * b, w[..., 3]
        out.setdefault(l, []).append((places(p), s))
    return {l: tuple(np.concatenate(q) for q in zip(*v)) for l, v in out.items()}, np.concatenate(wet)


if __name__ == "__main__":
    t0 = time.time(); say = lambda *a: print(round(time.time() - t0, 1), *a, flush=True); base, whole = paks(); land, wet = read(base, whole); say("read", {l: len(P) for l, (P, _) in land.items()}); part = None
    if "--at" in sys.argv: x, y = map(float, sys.argv[2:4]); part = lambda P: (np.abs(P[..., :2].mean(1) - (x, y)) < (1900, 1400)).all(1)
    keep = {}
    for l, (P, S) in land.items():
        if part: g = part(P); P, S = P[g], S[g]
        if not len(P): continue
        r = mesh(P, S, wet if l == 0 else wet[:0], np.random.default_rng(7 + l), tell=say); [keep.setdefault(k, []).append(v) for k, v in zip(("T", "kind", "wet", "path", "shore", "mean"), r)]; keep.setdefault("L", []).append(np.full(len(r[0]), l)); say("layer", l, len(P), "->", len(r[0]))
    np.savez(SHARE + ("part.npz" if part else "ground.npz"), **{k: np.concatenate(v) for k, v in keep.items()})
