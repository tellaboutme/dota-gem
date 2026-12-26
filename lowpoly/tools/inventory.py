"""Everything that stands on Dota's default map: python3 tools/inventory.py -> data/inventory.json, data/entities.json"""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from dota_mesh import *
base, whole = paks(); out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); A = Paint(base, whole); known = {}; mats = {}
read = lambda n: next((k.read(n) for k in (base, whole) if n in k), None)
def material(n):
    if n not in mats:
        b = read(n + "_c"); d = gems.data(b) if b else b""; f = sorted({x.decode() for x in re.findall(rb"F_[A-Z_0-9]{4,}", d)}); s = re.search(rb"[a-z_0-9]+\.vfx", d)
        if d[1:4] == b"3VK":
            t = gems.Tree(d).tree; f = sorted(str(q["m_name"]) for q in t.get("m_intParams") or () if q["m_nValue"] and str(q["m_name"]).startswith("F_")); s = str(t["m_shaderName"])
        else: s = s[0].decode() if s else "?"
        mats[n] = {"shader": s, "flags": f}
    return mats[n]
def shape(path):
    """What one piece weighs: triangles of the nearest view, by draw call."""
    if path in known: return known[path]
    b = read(path); r = {"tris": [], "mats": [], "size": [0, 0, 0], "lods": 1, "bones": 0, "error": None}
    if not b: r["error"] = "no file"
    else:
        try:
            m = Model(b); d = gems.Tree(next(x for k, x in m.l if k == "DATA")).tree; masks = [int(v) for v in d.get("m_refLODGroupMasks") or [255]]; meshes = m.ctrl["embedded_meshes"]; near = [q for i, q in enumerate(meshes) if i >= len(masks) or masks[i] & 1]; r["lods"] = max(1, sum(1 for v in d.get("m_lodGroupSwitchDistances") or [0])); r["bones"] = len((d.get("m_modelSkeleton") or {}).get("m_boneName") or ())
            ps = [p for p in m.parts if any(p["mesh"] is q for q in near)]; r["tris"] = [len(p["tri"]) for p in ps]; r["mats"] = [str(p["call"]["m_material"]) for p in ps]; P = np.concatenate([places(p).reshape(-1, 3) for p in ps]); r["size"] = np.ptp(P, axis=0).round().tolist()
        except Exception as e: r["error"] = f"{type(e).__name__}: {e}"[:80]
    known[path] = r; return r
t = gems.Tree(gems.data(base.read("maps/dota/worldnodes/n0.vwnod_c"))).tree; layers = [str(x) for x in t["m_layerNames"]]; rows = collections.OrderedDict()
def add(kind, model, layer, tris, n, pieces, mat, r):
    q = rows.setdefault((kind, model, layer), {"kind": kind, "model": model, "layer": layer, "count": 0, "tris_total": 0, "tris_one": 0, "draws": 0, "mats": set(), "size": r["size"], "lods": r["lods"], "bones": r["bones"], "error": r["error"]}); q["count"] += n; q["tris_total"] += tris * n; q["draws"] += pieces; q["mats"].update(mat); q["tris_one"] = max(q["tris_one"], tris)
for o, l in zip(t["m_sceneObjects"], t["m_sceneObjectLayerIndices"]):
    n = str(o["m_renderableModel"]); r = shape(n + "_c"); mm = r["mats"]; k = "scene"; name = n
    if "worldnodes/" in n: k = "overlay" if "mesh_overlay" in n else "water" if any("water" in x or "flow" in x for x in mm) else "ground"; name = " + ".join(sorted({x.split("/")[-1][:-5] for x in mm}))
    add(k, name, layers[l], sum(r["tris"]), 1, len(r["tris"]), mm, r)
for g in t["m_aggregateSceneObjects"]:
    n = str(g["m_renderableModel"]); r = shape(n + "_c"); short = re.sub(r".*_agg_(merge|prop)_|_\d+\.vmdl$", "", n); merge = "_agg_merge_" in n; m = Model(read(n + "_c"))
    for q in g["m_aggregateMeshes"]: i = q["m_nDrawCallIndex"]; mat = str(m.parts[i]["call"]["m_material"]); add("ground" if merge and "blends/" in mat else "merged" if merge else "prop", short, layers[g["m_nLayer"]], len(m.parts[i]["tri"]), 1, 1, [mat], r)
ents, spots = collections.Counter(), []
for x in sorted(k for k in base.index if k.endswith("vents_c")):
    for e in gems.Tree(gems.data(base.read(x))).tree["m_entityKeyValues"]:
        v = {str(a): b for a, b in e["keyValues3Data"]["values"].items()}; c = str(v.get("classname")); lump = x.split("/")[-1][:-8]; num = lambda a: [float(z) for z in a] if isinstance(a, list) else str(a)
        spots.append({"class": c, "lump": lump, "name": str(v.get("targetname") or ""), "origin": num(v.get("origin") or [0, 0, 0]), "angles": num(v.get("angles") or [0, 0, 0]), "scale": num(v.get("scales") or [1, 1, 1]), "model": str(v.get("model") or ""), "effect": str(v.get("effect_name") or v.get("ambientfx") or ""), "color": num(v.get("rendercolor") or [255, 255, 255])})
        if v.get("model") and str(v["model"]).endswith(".vmdl") and not c.startswith("trigger"): r = shape(str(v["model"]) + "_c"); add("entity:" + c, str(v["model"]), lump, sum(r["tris"]), 1, len(r["tris"]), r["mats"], r)
        for a in ("effect_name", "ambientfx"):
            if v.get(a): ents[c, str(v[a])] += 1
        if "light" in c: ents[c, "-"] += 1
for q in rows.values(): q["mats"] = sorted(q["mats"]); q["shader"] = sorted({material(m)["shader"] for m in q["mats"]}); q["flags"] = sorted({f for m in q["mats"] for f in material(m)["flags"]}); q["dead"] = False
json.dump({"rows": list(rows.values()), "effects": [[*k, n] for k, n in ents.most_common()]}, open(out + "/inventory.json", "w"), indent=1); json.dump(spots, open(out + "/entities.json", "w"))
s = collections.defaultdict(lambda: [0, 0, 0])
for q in rows.values(): z = s[q["kind"]]; z[0] += q["count"]; z[1] += q["tris_total"]; z[2] += q["draws"]
for k, z in sorted(s.items(), key=lambda q: -q[1][1]): print(k, z)
print("unread", [(q["model"].split("/")[-1], q["count"], q["error"]) for q in rows.values() if q["error"]][:30]); print("grass", len(base.read(next(k for k in base.index if "vgrass" in k)) if any("vgrass" in k for k in base.index) else b""))
