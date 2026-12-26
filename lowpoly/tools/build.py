"""Puts the map together: .venv/bin/python tools/build.py [out.vpk] -> {path: file} of the new map; scene.npz holds all that never moves, for check.py and look.py."""
import collections, copy, csv, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props import *
X = "maps/dota/worldnodes/n0.vwnod_c"; BLOCK = 2560.0; FALL = re.compile(r"waterfall_0"); BLANK = {e: open(f"{HERE}/assets/blank{e}", "rb").read() for e in (".vmdl_c", ".vpcf_c")}
SMALL = re.compile(r"particles/(world_creature_fx/|world_environmental_fx/(?!rune_ambient)|dire_fx/dire_(lava_|lfr_)|addons_gameplay/lamp_flame)")      # fireflies, moths, foam, candles
KEEPS = re.compile(r"ward|spot|camp_marking|base_stone|aegis")      # drawings on the ground that belong to the game


def dress(p): old = p["call"]["m_material"]; p["call"]["m_material"] = gems.Flagged(NAME + ".vmat"); p["call"]["m_material"].flag = getattr(old, "flag", 0)      # its material is now the palette
def rows(p, T, C, pal): return facets({**p, "rows": np.repeat(p["rows"][:1], 3 * max(len(T), 1), 0), "tri": np.arange(3 * len(T)).reshape(-1, 3)}, lambda P, N, R, ok: C[ok] * LIGHT, pal, T) if len(T) else p["rows"][:1].repeat(3, 0)
def lift(c, low=.05): return c + (low - c.mean(1, keepdims=True)).clip(0) * .7      # the darkest stones keep their facets readable
def turn(w): return np.array(w, float).reshape(3, 4)


class Shapes(dict):
    def __missing__(self, model): f = SHAPES + short(model) + ".npz"; self[model] = dict(np.load(f)) if os.path.exists(f) else None; return self[model]


def build(base, whole, land, look="calm", tell=print):
    t0 = time.time(); say = lambda *a: tell(round(time.time() - t0, 1), *a); plan = {(q["kind"].split(":")[0], q["model"]): q["action"] for q in csv.DictReader(open(HERE + "/data/plan.csv"))}; shapes, pal, out, unknown = Shapes(), Palette(), {}, set(); b = base.read(X); t = gems.Tree(gems.data(b)).tree; layer = t["m_sceneObjectLayerIndices"]; read = lambda n: next((k.read(n) for k in (base, whole) if n in k), None); fixed = {o["m_nSceneObjectIndex"] for o in t["m_materialOverrides"]}
    C = paint(*(land[k] for k in ("T", "kind", "wet", "path", "shore", "mean")), look); solid, stay, groups, later, hosts = [(land["T"][land["L"] == 0], C[land["L"] == 0], "ground")], [], [], set(), {}; host = None; falls = []
    def put(model, i, w, tint):
        z = shapes[model]
        if z is None or f"T{i}" not in z: unknown.add(model); return False
        T, c = z[f"T{i}"], z[f"C{i}"]
        if len(T): w = turn(w); T = T @ w[:, :3].T + w[:, 3]; T = T[:, ::-1] if np.linalg.det(w[:, :3]) < 0 else T; solid.append((T, lift(c * linear(np.array(tint[:3], float))), short(model)))
        return True
    for n, o in enumerate(t["m_sceneObjects"]):
        name = str(o["m_renderableModel"]); l = layer[n]
        if "worldnodes/" in name:
            mats = [q for _, q in gems.needs(base.read(name + "_c"))]
            if "mesh_overlay" in name:
                if any(KEEPS.search(q) for q in mats): stay.append(n)
            elif any("black" in q for q in mats): stay.append(n)
            elif any(FALL.search(q) for q in mats): falls.append((name, o["m_vTransform"]))
            continue
        act = plan.get(("scene", name))
        if act == "DROP": continue
        if act == "NEW" and l == 0 and n not in fixed:
            k = sum(1 for q in (shapes[name] or {}) if q[0] == "T")
            if k and all([put(name, int(q[1:]), o["m_vTransform"], np.array(o["m_vTintColor"][:3])) for q in list(shapes[name]) if q[0] == "T"]): continue
        stay.append(n)
    for g in t["m_aggregateSceneObjects"]:
        name = str(g["m_renderableModel"]); what = re.sub(r".*_agg_(merge|prop)_|_\d+\.vmdl$", "", name); l = g["m_nLayer"]; at = 0
        if "_agg_merge_" in name:
            m = Model(base.read(name + "_c")); mats = {str(p["call"]["m_material"]) for p in m.parts}
            if any("black" in q for q in mats): groups.append(g)
            elif any(FALL.search(q) for q in mats): falls.append((name, None))
            elif l and l not in hosts: hosts[l] = name; groups.append(g)      # the ground of a layer that comes and goes with the buildings lies in its first piece
            continue
        if what == "temple_stairs001": host = copy.deepcopy(g)
        act = plan.get(("prop", what))
        if act == "DROP": continue
        if act != "NEW" or l or shapes[name] is None: groups.append(g); unknown.update([name] if act is None else []); later.update([name] if act == "NEW" else []); continue
        for q in g["m_aggregateMeshes"]:
            w = g["m_fragmentTransforms"][at] if q["m_bHasTransform"] else np.eye(3, 4); at += bool(q["m_bHasTransform"]); put(name, q["m_nDrawCallIndex"], w, np.array(q["m_vTintColor"][:3]) / 255)
    for name, w in falls:
        w = turn(w) if w is not None else np.eye(3, 4)
        for p in Model(base.read(name + "_c")).parts:
            if FALL.search(str(p["call"]["m_material"])): T = places(p) @ w[:, :3].T + w[:, 3]; solid.append((T, np.repeat([rgb("8fc0c8")], len(T), 0) * np.random.default_rng(3).uniform(.8, 1.1, (len(T), 1)), "fall"))
    say("placed", len(solid)); S = np.concatenate([q[0] for q in solid]); c = np.concatenate([q[1] for q in solid]); names = [q[2] for q in solid]; who = np.repeat(np.arange(len(solid)), [len(q[0]) for q in solid]); real = np.linalg.norm(np.cross(S[:, 1] - S[:, 0], S[:, 2] - S[:, 0]), axis=1) > 1e-2; S, c, who = S[real], c[real], who[real]
    if len(unknown): say("unknown, left as Dota has them:", sorted(unknown)[:20])
    mid = np.floor(S.mean(1)[:, :2] / BLOCK).astype(int); key, back = np.unique(mid, axis=0, return_inverse=True); order = np.argsort(back.ravel(), kind="stable"); ends = np.cumsum(np.bincount(back.ravel())); m = Model(base.read(str(host["m_renderableModel"]) + "_c")); p = m.parts[0]; parts, new, bounds = [], [], []
    for a, z in zip(np.r_[0, ends[:-1]], ends): g = order[a:z]; T = S[g]; q = {**p, "call": copy.deepcopy(p["call"])}; dress(q); parts.append(q); new.append(rows(p, T, c[g], pal)); bounds.append({"m_vMinBounds": T.min((0, 1)).tolist(), "m_vMaxBounds": T.max((0, 1)).tolist()})
    o = next(iter(m.trees.values()))["m_sceneObjects"][0]; o["m_drawCalls"], o["m_drawBounds"] = [q["call"] for q in parts], bounds; o["m_vMinBounds"], o["m_vMaxBounds"] = np.min([q["m_vMinBounds"] for q in bounds], 0).tolist(), np.max([q["m_vMaxBounds"] for q in bounds], 0).tolist(); m.parts = parts; out[str(host["m_renderableModel"]) + "_c"] = m.write(new)
    host["m_aggregateMeshes"] = [{**copy.deepcopy(host["m_aggregateMeshes"][0]), "m_bHasTransform": False, "m_nDrawCallIndex": i, "m_vTintColor": [255, 255, 255]} for i in range(len(parts))]; host["m_fragmentTransforms"] = []; groups = [g for g in groups if g["m_renderableModel"] != host["m_renderableModel"]] + [host]
    for l, name in hosts.items():
        m = Model(base.read(name + "_c")); g = land["L"] == l; new = [rows(p, land["T"][g] if i == 0 else S[:0], C[g], pal) for i, p in enumerate(m.parts)]; [dress(p) for p in m.parts]; o = next(iter(m.trees.values()))["m_sceneObjects"][0]; T = land["T"][g]; box = {"m_vMinBounds": T.min((0, 1)).tolist(), "m_vMaxBounds": T.max((0, 1)).tolist()}; o["m_drawBounds"] = [copy.deepcopy(box) for _ in o["m_drawBounds"]] if o.get("m_drawBounds") else o.get("m_drawBounds"); o.update(copy.deepcopy(box)); out[name + "_c"] = m.write(new)
    for kind, name in plan:       # things that stand on the map by themselves, trees too
        if kind == "entity" and plan[kind, name] == "NEW": later.add(name)
        if kind == "entity" and plan[kind, name] == "DROP": out[name + "_c"] = BLANK[".vmdl_c"]
    for name in sorted(later):
        z = shapes[name]
        if z is None: unknown.add(name); continue
        m = Model(read(name + "_c")); have = sorted(int(k[1:]) for k in z if k[0] == "T"); new = []
        for i, p in enumerate(m.parts): k = i if i in have else have[i % len(have)]; new.append(rows(p, z[f"T{k}"], z[f"C{k}"], pal)); dress(p)
        out[name + "_c"] = m.write(new)
    place = {i: n for n, i in enumerate(stay)}; t["m_sceneObjects"] = [t["m_sceneObjects"][i] for i in stay]; t["m_sceneObjectLayerIndices"] = [layer[i] for i in stay]; t["m_materialOverrides"] = [{**o, "m_nSceneObjectIndex": place[o["m_nSceneObjectIndex"]]} for o in t["m_materialOverrides"] if o["m_nSceneObjectIndex"] in place]; t["m_aggregateSceneObjects"] = groups; out[X] = gems.rebuild(b, {"DATA": gems.write(t, gems.data(b)[4:20])})
    for e in json.load(open(HERE + "/data/entities.json")):
        if e["effect"] and SMALL.search(e["effect"]): out[e["effect"] + "_c"] = BLANK[".vpcf_c"]
    out.update(pal.files(whole)); say("done", len(out), "files", sum(map(len, out.values())) >> 20, "MB,", len(S), "sides in", len(parts), "blocks, colours", len(pal.all), "| scene objects", len(layer), "->", len(stay), "groups", len(groups), "with", sum(len(g["m_aggregateMeshes"]) for g in groups), "pieces"); np.savez(SHARE + "scene.npz", T=S.astype("f4"), C=c.astype("f4"), who=who, names=names); return out


if __name__ == "__main__":
    base, whole = paks(); land = dict(np.load(SHARE + "ground.npz")); new = build(base, whole, land, os.environ.get("LOOK", "calm")); w = collections.Counter(); z = np.load(SHARE + "scene.npz")
    for n, k in zip(z["names"], np.bincount(z["who"])): w[str(n)] += int(k)
    print(w.most_common(30))
    if len(sys.argv) > 1: live = skins.Pak(os.environ.get("LIVE", SHARE + "backup/dota.vpk")); files = {**{x: (live, x) for x in live.index if not x.startswith("maps/")}, **{x: (base, x) for x in base.index}, **new}; skins.pack(files, sys.argv[1]); k = skins.Pak(sys.argv[1]); print("all old files there", {x for x in live.index if not x.startswith("maps/")} | set(base.index) <= set(k.index), os.path.getsize(sys.argv[1]) >> 20, "MB")
