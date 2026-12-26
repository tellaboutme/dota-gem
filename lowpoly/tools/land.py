"""All the ground of the map as triangles in the world: python3 tools/land.py -> ~/.local/share/d2-lowpoly-map/land.npz (P k x 3 x 3, layer, water, name number)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dota_mesh import *
OUT = os.path.expanduser("~/.local/share/d2-lowpoly-map/land.npz")


def pieces(base, t=None):
    """(name of the model, number of the part, part, layer, tint) of every mesh of the ground and the water."""
    t = t or gems.Tree(gems.data(base.read("maps/dota/worldnodes/n0.vwnod_c"))).tree
    for o, l in zip(t["m_sceneObjects"], t["m_sceneObjectLayerIndices"]):
        n = str(o["m_renderableModel"])
        if "worldnodes/" in n and "mesh_overlay" not in n:
            for i, p in enumerate(Model(base.read(n + "_c")).parts): yield n, i, p, l, o["m_vTintColor"]
    for g in t["m_aggregateSceneObjects"]:
        n = str(g["m_renderableModel"])
        if "_agg_merge_" in n:
            m = Model(base.read(n + "_c"))
            for q in g["m_aggregateMeshes"]: yield n, q["m_nDrawCallIndex"], m.parts[q["m_nDrawCallIndex"]], g["m_nLayer"], q["m_vTintColor"]


if __name__ == "__main__":
    base, _ = paks(); P, L, K, M, names = [], [], [], [], []
    for n, i, p, l, tint in pieces(base):
        mat = str(p["call"]["m_material"]); T = places(p); k = 1 if "water_generic" in mat else 2 if "flow" in mat else 3 if "black" in mat else 4 if "lava" in mat else 0
        if mat not in names: names.append(mat)
        P.append(T); L.append(np.full(len(T), l)); K.append(np.full(len(T), k)); M.append(np.full(len(T), names.index(mat)))
    P, L, K, M = map(np.concatenate, (P, L, K, M)); np.savez(OUT, P=P, layer=L, kind=K, mat=M, names=names)
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); s = np.linalg.norm(N, axis=1); nz = N[:, 2] / s.clip(1e-9); g = (K == 0) & (L == 0); print(len(P), [(names[i].split("/")[-1], int((M == i).sum()), np.unique(L[M == i]).tolist()) for i in range(len(names))])
    for a, b in ((-1, -.01), (-.01, .01), (.01, .3), (.3, .5), (.5, .9), (.9, .9999), (.9999, 2)): q = g & (nz > a) & (nz <= b); print("nz", a, b, int(q.sum()), "area", int(s[q].sum() / 2))
    v = np.abs(P[g & (nz > .9999)][:, 0]); print("xy on the grid of 64:", (np.abs(P[g][..., :2] / 64 - np.round(P[g][..., :2] / 64)) < 1e-3).all(2).mean())
