"""Everything that must hold for the new map: .venv/bin/python tools/check.py [map.vpk]. Prints what fails and where, ends with an error then. --self spoils one thing at a time and sees whether it is found."""
import collections, glob, json, sys, time
from props import *
S = 16.0


def ground(old, new, layer=0):
    """Heights: old and new triangles k x 3 x 3 -> list of faults."""
    bad = []; lo = np.floor(old[..., :2].min((0, 1)) / 64) * 64 - 64; n = tuple(np.ceil((old[..., :2].max((0, 1)) + 64 - lo) / S).astype(int)); H, a = raster(old, S, lo, n); G, b = raster(new, S, lo, n); spot = lambda m: [tuple((lo + (i + .5) * S).astype(int).tolist()) for i in np.argwhere(m)[:4]]
    ok, ok2 = a >= 0, b >= 0; deep = ndimage.binary_erosion(ok, np.ones((3, 3))); hole = deep & ~ok2; extra = ok2 & ~ndimage.binary_dilation(ok, np.ones((3, 3)))
    if hole.any(): bad.append(("holes", int(hole.sum()), spot(hole)))
    if extra.any(): bad.append(("ground where there was none", int(extra.sum()), spot(extra)))
    F = np.where(ok, H, np.nan); fill = H[tuple(ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True))]; hi, low = ndimage.maximum_filter(fill, 3), ndimage.minimum_filter(fill, 3); far_hi, far_low = ndimage.maximum_filter(fill, 5), ndimage.minimum_filter(fill, 5); both = deep & ok2; d = np.abs(G - F); flat = both & (far_hi - far_low < .5); jump = ndimage.maximum_filter(np.maximum(np.abs(np.diff(fill, axis=0, append=fill[-1:])), np.abs(np.diff(fill, axis=1, append=fill[:, -1:]))), 3); slope = both & ~flat & (jump < 9); wall = both & ~flat & ~slope      # a jump between neighbours: a step or a wall, its edge may move a little
    size = int(both.sum()); say = {"flat worst": round(float(np.nanmax(d[flat])), 2), "slope 99.9%": round(float(np.nanpercentile(d[slope], 99.9)), 2), "slope over 6, %": round(100 * float((d[slope] > 6).mean()), 2)} if slope.any() else {"flat worst": round(float(np.nanmax(d[flat])), 2)}
    m = flat & (d > 1)
    if m.sum() > max(10, size * 2e-5) or (d[flat] > 3).any(): bad.append(("level ground off by more than 1", int(m.sum()), spot(m)))
    m = slope & (d > 6)
    if m.sum() > max(20, size * 2e-3): bad.append(("slope off", int(m.sum()), spot(m)))
    m = wall & ((G > far_hi + 8) | (G < far_low - 8)); say["wall off, cells"] = int(m.sum())
    if m.sum() > size * 2e-4: bad.append(("edge of a cliff moved by more than two cells", int(m.sum()), spot(m)))
    up = np.cross(new[:, 1] - new[:, 0], new[:, 2] - new[:, 0])[:, 2] < 0
    if up.any(): bad.append(("ground facing down", int(up.sum()), new[up][:3].mean(1).astype(int).tolist()))
    return bad, say


def closed(T):
    """How many edges of a body do not have exactly two sides, and how many sides have no area."""
    if not len(T): return 0, 0
    i = np.unique(np.round(T.reshape(-1, 3) * 100).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3); e = np.sort(np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]), 1); c = np.unique(e @ [1 << 32, 1], return_counts=True)[1]; return int((c % 2 > 0).sum()), int((np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) < 1e-4).sum())


def outline(T, axis, a, b):
    Q = np.delete(T, axis, 2); a, b = np.delete(a, axis), np.delete(b, axis); step = max((b - a).max() / 64, 1e-3); Q = np.concatenate([Q, np.ones((*Q.shape[:2], 1))], 2); return raster(Q, step, a, tuple(np.ceil((b - a) / step).astype(int) + 1))[1] >= 0


def bodies():
    bad, thin = [], []; base, whole = paks(); A = Paint(base, whole)
    for f in sorted(glob.glob(SHAPES + "*.npz")):
        z = np.load(f); name = f.split("/")[-1][:-4]; path = str(z["model"]) + "_c"; m = Model(next(k.read(path) for k in (base, whole) if path in k))
        for k in z.files:
            if k[0] != "T": continue
            T = z[k]; o, none = closed(T)
            if o: bad.append(("not closed", name, k, o, none))
            if not len(T): thin.append((name, k, "empty")); continue
            if volume(T) < 0: bad.append(("inside out", name, k))
            if "tree" in name and "gnarly" not in name and "blank" not in name: continue      # trees are drawn anew, their size is checked where they are made
            p = m.parts[int(k[1:])]; O, _, full = before(p, A); O = O[full > .4]; a, b = O.min((0, 1)), O.max((0, 1)); size = np.abs(np.ptp(T, axis=(0, 1)) - (b - a)) / np.maximum(b - a, 20); same = [(lambda u, v: (u & v).sum() / max((u | v).sum(), 1))(outline(O, i, a, b), outline(T, i, a, b)) for i in range(3)]
            if np.mean(same) < .3: bad.append(("fell apart", name, k, round(float(np.mean(same)), 2)))
            if size.max() > .12 or np.mean(same) < .62: thin.append((name, k, "size off %.2f" % size.max(), "outline %.2f" % np.mean(same)))
    return bad, thin


def budget():
    z = np.load(SHARE + "scene.npz"); mid = z["T"].mean(1)[:, :2]; ents = json.load(open(HERE + "/data/entities.json")); act = {q["model"]: q["action"] for q in csv.DictReader(open(HERE + "/data/plan.csv"))}; C, N = 128, 180; T, O = np.zeros((N, N)), np.zeros((N, N)); cell = lambda q: tuple(np.floor((np.atleast_2d(q) + 11520) / C).astype(int).clip(0, N - 1).T); np.add.at(T, cell(mid), 1); known = {}
    for e in ents:
        if not e["model"].endswith(".vmdl") or e["class"].startswith("trigger") or act.get(e["model"]) != "NEW" or not isinstance(e["origin"], list): continue
        f = SHAPES + short(e["model"]) + ".npz"
        if f not in known: q = np.load(f); known[f] = [len(q[k]) for k in q.files if k[0] == "T"][:1 if "tree" in e["class"] else 9]
        np.add.at(T, cell(e["origin"][:2]), sum(known[f])); np.add.at(O, cell(e["origin"][:2]), len(known[f]))
    W, H = 22, 14; box = lambda a: sum(a[i:N - W + 1 + i, j:N - H + 1 + j] for i in range(W) for j in range(H)); t, o = box(T), box(O) + 4; live = t > 1500; return {"triangles on a screen, middle/worst": (int(np.median(t[live])), int(t.max())), "pieces, middle/worst": (int(np.median(o[live])), int(o.max()))}


def package(path):
    k = skins.Pak(path); main = skins.Pak(GAME + "/dota/pak01_dir.vpk"); core = skins.Pak(GAME + "/core/pak01_dir.vpk"); live = skins.Pak(SHARE + "backup/dota.vpk"); gone = [x for x in live.index if not x.startswith("maps/") and x not in k.index]; bad = [("missing file", x) for x in gone[:5]]; own = [x for x in k.index if x.startswith("maps/dota/worldnodes") and x.endswith(".vmdl_c")] + [x for x in k.index if x.startswith("models/props")]; lost = collections.Counter()
    for x in own:
        for _, n in gems.needs(k.read(x)):
            if n.endswith((".vmat", ".vtex")) and not any(n + "_c" in q for q in (k, main, core)): lost[n] += 1
    t = gems.Tree(gems.data(k.read("maps/dota/worldnodes/n0.vwnod_c"))).tree; names = [str(o["m_renderableModel"]) for o in t["m_sceneObjects"] + t["m_aggregateSceneObjects"]]; bad += [("model of the scene missing", n) for n in names if n + "_c" not in k and n + "_c" not in main][:5]; return bad + [("material missing", n, c) for n, c in lost.most_common(5)]


def old_ground(): base, whole = paks(); land, wet = read(base, whole); return land, wet


if __name__ == "__main__":
    t0 = time.time(); fail = []; land, _ = old_ground(); g = np.load(SHARE + "ground.npz"); new = {l: g["T"][g["L"] == l] for l in land}
    if "--self" in sys.argv:
        old, N = land[0][0], new[0]; near = (np.abs(old.mean(1)[:, :2]) < 2500).all(1); old = old[near]; N = N[(np.abs(N.mean(1)[:, :2]) < 2800).all(1)]; inner = lambda T: np.nonzero((np.abs(T.mean(1)[:, :2]) < 1500).all(1))[0]; base_, _ = ground(old, N); base_ = {b[0] for b in base_} - {"ground where there was none"}; big = max(inner(N), key=lambda i: np.linalg.norm(np.cross(N[i, 1] - N[i, 0], N[i, 2] - N[i, 0]))); up, cut, flip = N.copy(), np.delete(N, big, 0), N.copy(); up[big, :, 2] += 9; flip[big] = flip[big][::-1]; one = np.load(SHAPES + "statue001.npz")["T0"]
        for what, r in (("untouched is clean", not base_), ("raised facet", {b[0] for b in ground(old, up)[0]} >= {"level ground off by more than 1"}), ("missing facet", "holes" in {b[0] for b in ground(old, cut)[0]}), ("facet upside down", "ground facing down" in {b[0] for b in ground(old, flip)[0]}), ("open body", closed(one[1:])[0] > 0 and closed(one)[0] == 0)): print("ok  " if r else "FAIL", what); fail += [] if r else [what]
        sys.exit(bool(fail))
    for l in sorted(land): b, say = ground(land[l][0], new[l], l); [print("  level", q[2]) for q in b if q[0].startswith("level")]; print("layer", l, len(land[l][0]), "->", len(new[l]), say); fail += [(l, *q) for q in b]
    b, thin = bodies(); fail += b; print("bodies that differ from Dota's:", len(thin), thin[:40]); print(budget())
    if len(sys.argv) > 1: fail += package(sys.argv[1])
    print(round(time.time() - t0), "s"); [print("FAIL", *q) for q in fail[:40]]; print("ALL OK" if not fail else f"{len(fail)} faults"); sys.exit(bool(fail))
