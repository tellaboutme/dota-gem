"""The test pieces: python3 tools/patches.py -> refs/scheme_<piece>.png (from above: ground coloured by height, walls dark, things grey, stairs orange, water blue, trees green rings), data/patches.json (levels of ground, what stands there)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import ImageDraw
from dota_mesh import *
W, H, PX = 2800, 1800, 4                                             # one screen of the game
PIECES = {"A_river": (-300, -180), "B_height": (4100, -350), "C_roshan": (2830, -2740), "D_tormentor": (-7680, 6336), "E_flat": (3000, -6200), "F_stream_camp": (595, -4659), "G_base_edge": (-4500, -4200)}
if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); base, whole = paks(); read = lambda n: next((k.read(n) for k in (base, whole) if n in k), None); known = {}; P, Z = [], []
    def get(n):
        if n not in known:
            b = read(n); known[n] = Model(b).parts if b else []
        return known[n]
    def add(T, kind):
        lo, hi = T[..., :2].min(1), T[..., :2].max(1); near = np.zeros(len(T), bool)
        for x, y in PIECES.values(): near |= ((hi > (x - W / 2, y - H / 2)) & (lo < (x + W / 2, y + H / 2))).all(1)
        P.append(T[near]); Z.append(np.full(near.sum(), kind))
    kind = lambda n, mat: 4 if re.search("ramp_|temple_stairs", n) else 3 if re.search("water_generic|riverflow", mat) else 1 if "worldnodes/" in n and "agg_prop" not in n else 2
    t = gems.Tree(gems.data(base.read("maps/dota/worldnodes/n0.vwnod_c"))).tree
    for o in t["m_sceneObjects"]:
        n = str(o["m_renderableModel"]); w = np.array(o["m_vTransform"], float).reshape(3, 4)
        if "mesh_overlay" not in n:
            for p in get(n + "_c"): add(places(p) @ w[:, :3].T + w[:, 3], kind(n, str(p["call"]["m_material"])))
    for g in t["m_aggregateSceneObjects"]:
        n = str(g["m_renderableModel"]); at = 0; ps = get(n + "_c")
        for q in g["m_aggregateMeshes"]:
            p = ps[q["m_nDrawCallIndex"]]; T = places(p)
            if q["m_bHasTransform"]: w = np.array(g["m_fragmentTransforms"][at], float).reshape(3, 4); at += 1; T = T @ w[:, :3].T + w[:, 3]
            if not re.search("leaves|flowers|plants|mushrooms|merge_black", n): add(T, kind(n, str(p["call"]["m_material"])))
    P, Z = np.concatenate(P), np.concatenate(Z); N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); size = np.linalg.norm(N, axis=1); nz = N[:, 2] / np.maximum(size, 1e-9); mid = P.mean(1); trees = [e["origin"] for e in json.load(open(here + "/data/entities.json")) if e["class"] == "ent_dota_tree"]; out = {}
    ramp = lambda z: tuple(int(v) for v in np.interp(z, [-128, 0, 128, 256, 384, 512], [30, 60, 105, 150, 195, 240]) * np.array([1, .95, .8]))
    for name, (x, y) in PIECES.items():
        g = (np.abs(mid[:, :2] - (x, y)) < (W / 2 + 300, H / 2 + 300)).all(1); im = Image.new("RGB", (W // PX, H // PX), (90, 0, 60)); d = ImageDraw.Draw(im)
        for i in np.nonzero(g)[0][np.argsort(mid[g, 2])]:
            if nz[i] <= 0: continue
            k = Z[i]; c = (40, 90, 150) if k == 3 else (220, 130, 40) if k == 4 else (125, 125, 130) if k == 2 else ramp(mid[i, 2]) if nz[i] > .9 else (45, 35, 30); d.polygon([((v[0] - x + W / 2) / PX, (y + H / 2 - v[1]) / PX) for v in P[i]], fill=c)
        for a, b, _ in trees: u, v = (a - x + W / 2) / PX, (y + H / 2 - b) / PX; d.ellipse([u - 14, v - 14, u + 14, v + 14], outline=(70, 200, 70), width=2)
        im.save(f"{here}/refs/scheme_{name}.png"); inside = (np.abs(mid[:, :2] - (x, y)) < (W / 2, H / 2)).all(1); f = inside & (Z == 1) & (nz > .9999); lv, ar = np.unique(np.round(mid[f, 2] / 16) * 16, return_inverse=True); ar = np.bincount(ar, size[f] / 2); out[name] = {"centre": [x, y], "levels": {int(a): round(b / (W * H), 3) for a, b in zip(lv, ar) if b / (W * H) > .01}, "trees": sum(abs(a - x) < W / 2 and abs(b - y) < H / 2 for a, b, _ in trees)}; print(name, out[name])
    json.dump(out, open(here + "/data/patches.json", "w"), indent=1)
