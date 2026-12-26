"""How much of the map one screen holds: python3 tools/density.py -> data/density.npz (triangles, pieces per 128-unit cell and kind), prints the heaviest screens and the test pieces."""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from dota_mesh import *
CELL, N, OFF = 128, 180, 11520; base, whole = paks(); here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); K = ["tree", "prop", "single", "dynamic", "ground", "decal", "water"]; tri = np.zeros((len(K), N, N)); obj = np.zeros((len(K), N, N)); names = collections.defaultdict(list); known = {}
read = lambda n: next((k.read(n) for k in (base, whole) if n in k), None)
def model(n):
    if n not in known:
        try: m = Model(read(n)); d = gems.Tree(next(x for k, x in m.l if k == "DATA")).tree; masks = [int(v) for v in d.get("m_refLODGroupMasks") or [255]]; near = [q for i, q in enumerate(m.ctrl["embedded_meshes"]) if i >= len(masks) or masks[i] & 1]; known[n] = [p for p in m.parts if any(p["mesh"] is q for q in near)]
        except Exception: known[n] = []
    return known[n]
def put(k, xy, t, o, name=None):
    xy = np.atleast_2d(xy); i = np.floor((xy + OFF) / CELL).astype(int).clip(0, N - 1); np.add.at(tri[K.index(k)], (i[:, 0], i[:, 1]), t); np.add.at(obj[K.index(k)], (i[:, 0], i[:, 1]), o)
    if name: names[name] += xy.tolist()
t = gems.Tree(gems.data(base.read("maps/dota/worldnodes/n0.vwnod_c"))).tree
for o in t["m_sceneObjects"]:
    n = str(o["m_renderableModel"]); ps = model(n + "_c"); w = np.array(o["m_vTransform"], float).reshape(3, 4)
    for p in ps:
        P = places(p) @ w[:, :3].T + w[:, 3]; mat = str(p["call"]["m_material"]); k = "decal" if "overlay" in n else "water" if "water_generic" in mat or "flow" in mat else "ground" if "worldnodes/" in n else "single"; put(k, P.mean(1)[:, :2], 1, 0); put(k, P.mean((0, 1))[:2], 0, 1, None if "worldnodes/" in n else n.split("/")[-1][:-5])
for g in t["m_aggregateSceneObjects"]:
    n = str(g["m_renderableModel"]); m = Model(read(n + "_c")); at = 0; short = re.sub(r".*_agg_(merge|prop)_|_\d+\.vmdl$", "", n)
    for q in g["m_aggregateMeshes"]:
        p = m.parts[q["m_nDrawCallIndex"]]
        if q["m_bHasTransform"]: w = np.array(g["m_fragmentTransforms"][at], float).reshape(3, 4); at += 1; put("prop", places(p).mean((0, 1)) @ w[:, :3].T[:, :2] + w[:2, 3], len(p["tri"]), 1, short)
        else: P = places(p); put("ground", P.mean(1)[:, :2], 1, 0); put("ground", P.mean((0, 1))[:2], 0, 1)
for e in json.load(open(here + "/data/entities.json")):
    if not e["model"].endswith(".vmdl") or e["class"].startswith("trigger") or not isinstance(e["origin"], list): continue
    ps = model(e["model"] + "_c"); put("tree" if e["class"] == "ent_dota_tree" else "dynamic", e["origin"][:2], sum(len(p["tri"]) for p in ps), len(ps), e["class"] + ":" + e["model"].split("/")[-1][:-5])
np.savez_compressed(here + "/data/density.npz", tri=tri, obj=obj); json.dump(names, open(here + "/data/spots.json", "w"))
W, H = 22, 14        # one screen: about 2800 x 1800 units
box = lambda a: sum(a[i:N - W + 1 + i, j:N - H + 1 + j] for i in range(W) for j in range(H)); T, O = box(tri.sum(0)), box(obj.sum(0)); live = O > 100
print("screen median/90%/max: triangles", np.percentile(T[live], [50, 90, 100]).astype(int), "pieces", np.percentile(O[live], [50, 90, 100]).astype(int))
for a, w in ((T, "triangles"), (O, "pieces")): i, j = np.unravel_index(a.argmax(), a.shape); print("heaviest by", w, "centre", int((i + W / 2) * CELL - OFF), int((j + H / 2) * CELL - OFF), {k: (int(tri[n, i:i + W, j:j + H].sum()), int(obj[n, i:i + W, j:j + H].sum())) for n, k in enumerate(K)})
