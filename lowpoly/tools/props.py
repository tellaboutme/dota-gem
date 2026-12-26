"""New bodies for the things of the map: .venv/bin/python tools/props.py [part of a name] -> shapes/<model>.npz (per part T, C), docs/models/*.png is made by sheet().
Every loose stone becomes a simple closed body; what is hollow or bent goes through sculta (remesh, then decimate), so nothing is torn."""
import csv, hashlib, subprocess, sys, tempfile, concurrent.futures as cf
from ground import *
from scipy.spatial import ConvexHull, cKDTree
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHAPES = HERE + "/shapes/"; WORK = SHARE + "sculta/"
LONG = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)


def lumps(T):
    """Which of the separate bodies of a thing each triangle belongs to."""
    idx = np.unique(np.round(T.reshape(-1, 3) * 8).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), return_inverse=True)[1].reshape(-1, 3); now = np.arange(idx.max() + 1)
    while True:
        new = now.copy(); np.minimum.at(new, idx.ravel(), np.repeat(now[idx].min(1), 3)); new = new[new]
        if (new == now).all(): return np.unique(now[idx[:, 0]], return_inverse=True)[1]
        now = new


def volume(T): return (T[:, 0] * np.cross(T[:, 1], T[:, 2])).sum() / 6


def shell(V):
    """The closed body around points, all sides facing out."""
    h = ConvexHull(V); T = V[h.simplices]; N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); bad = (N * h.equations[:, :3]).sum(1) < 0; T[bad] = T[bad][:, ::-1]; return T


def stone(V, big):
    """A simple closed body from the outermost points of V: a slab keeps its eight corners in its own axes, anything round gets points on all sides."""
    r = shapely.minimum_rotated_rectangle(shapely.multipoints(V[:, :2])); a = shapely.get_coordinates(r); e = a[1] - a[0] if len(a) > 2 else np.array([1., 0]); e = e / max(np.linalg.norm(e), 1e-9); R = np.array([[e[0], e[1], 0], [-e[1], e[0], 0], [0, 0, 1]]); W = V @ R.T; mid = (W.max(0) + W.min(0)) / 2; size = np.maximum(np.ptp(W, axis=0) / 2, 1e-3); U = (W - mid) / size
    try: slab = ConvexHull(V).volume > .70 * 8 * size.prod()
    except Exception: slab = True
    n = 13 if big < 60 else 18 if big < 170 else 24; k = np.arange(n) + .5; h = 1 - 2 * k / n; turn = np.pi * (1 + 5 ** .5) * k; ways = LONG if slab else np.stack([np.cos(turn) * np.sqrt(1 - h * h), np.sin(turn) * np.sqrt(1 - h * h), h], 1); Q = V[np.unique((U @ ways.T).argmax(0))]
    if len(Q) < 4 or min(np.ptp(Q, axis=0)) < .3: Q = np.concatenate([Q, Q + [0, 0, max(1., .05 * size.max())]])
    try: return fit(shell(Q), V)
    except Exception: return np.zeros((0, 3, 3))


def stick(T):
    """A long thin thing, a bone or a rope, as a few plain bodies one behind the other."""
    V = T.reshape(-1, 3); mid = V.mean(0); axes = np.linalg.svd(V - mid, full_matrices=False)[2]; U = (V - mid) @ axes.T; size = np.ptp(U, axis=0); n = int(np.clip(size[0] / max(1.6 * size[1], 1e-3), 1, 5)) if size[0] > 60 else 1; cuts = np.linspace(U[:, 0].min(), U[:, 0].max(), n + 1); at = U[:, 0].reshape(-1, 3); out = []
    for a, b in zip(cuts, cuts[1:]):
        g = (at.max(1) >= a - 1e-3) & (at.min(1) <= b + 1e-3)
        if g.any(): q = T[g].reshape(-1, 3); w = (q - mid) @ axes.T; w[:, 0] = w[:, 0].clip(a, b); out.append(stone(w @ axes + mid, 40))
    return out


def branchy(T):
    V = T.reshape(-1, 3)
    try: return abs(volume(T - V.mean(0))) / ConvexHull(V).volume < .09 and np.sort(np.ptp(V, axis=0))[1] > 60
    except Exception: return False


def twigs(T, n=11):
    """Ribs and the like: groups of near triangles, each a small body."""
    M = T.mean(1); c = [M[M[:, 0].argmin()]]
    for _ in range(n - 1): c.append(M[np.min([np.linalg.norm(M - q, axis=1) for q in c], 0).argmax()])
    c = np.array(c)
    for _ in range(12): own = np.linalg.norm(M[:, None] - c, axis=2).argmin(1); c = np.array([M[own == i].mean(0) if (own == i).any() else c[i] for i in range(n)])
    return [s for i in range(n) if (own == i).sum() > 5 for s in stick(T[own == i])]


def fit(T, V):
    """Gives the new body the old one's bounds back."""
    a, b, c, d = T.min((0, 1)), T.max((0, 1)), V.min(0), V.max(0); return (T - a) / np.maximum(b - a, 1e-6) * (d - c) + c


def sculpt(T, many, voxel=0.0):
    """Through sculta: one tight body, then `many` sides."""
    os.makedirs(WORK, exist_ok=True); v, i = np.unique(np.round(T.reshape(-1, 3), 3), axis=0, return_inverse=True); i = i.reshape(-1, 3); i = i[(i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])]; key = hashlib.sha1(v.tobytes() + i.tobytes() + f"{many} {voxel}".encode()).hexdigest()[:16]; f = WORK + key
    if not os.path.exists(f + ".glb"):
        open(f + ".obj", "w").write("".join("v %g %g %g\n" % tuple(x) for x in v) + "".join("f %d %d %d\n" % tuple(x + 1) for x in i))
        def run(ops): open(f + ".sculta", "w").write(f'a = load("{key}.obj"){ops} | flat()\n'); return subprocess.run(["sculta", "eval", "--allow-import-dir", WORK, "--scene", "--out", f + ".tmp.glb", f + ".sculta"], capture_output=True, text=True, cwd=WORK, timeout=100)
        r = run(f" | remesh({voxel or ''})"); n = re.search(r" F=(\d+)", r.stdout)
        if not n: raise RuntimeError((r.stdout + r.stderr)[-200:])
        r = run(f" | remesh({voxel or ''}) | decimate(ratio={min(1, many / int(n[1]) / 2):.5f})")
        if r.returncode: raise RuntimeError((r.stdout + r.stderr)[-200:])
        os.replace(f + ".tmp.glb", f + ".glb")
    b = open(f + ".glb", "rb").read(); import json; n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); d = b[28 + n:]; p = j["meshes"][0]["primitives"][0]; acc = lambda k, kind, w: np.frombuffer(d, kind, j["accessors"][k]["count"] * w, j["bufferViews"][j["accessors"][k]["bufferView"]].get("byteOffset", 0) + j["accessors"][k].get("byteOffset", 0))
    P = acc(p["attributes"]["POSITION"], "<f4", 3).reshape(-1, 3).astype(float); P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1); t = acc(p["indices"], {5125: "<u4", 5123: "<u2"}[j["accessors"][p["indices"]]["componentType"]], 1).reshape(-1, 3) if "indices" in p else np.arange(len(P)).reshape(-1, 3); T = P[t]; a, b = np.ptp(T, axis=(0, 1)), np.ptp(v, axis=0)
    if (np.abs(a - b) > np.maximum(.14 * b, 7)).any(): raise RuntimeError("something was lost")
    return fit(T if volume(T - T.mean((0, 1))) > 0 else T[:, ::-1], T0 := v)


def colours(new, T, c, seed):
    """The new sides take the mean colour of the old ones around them, a little apart from each other."""
    size = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) + 1e-6; k = min(12, len(T)); d, i = cKDTree(T.mean(1)).query(new.mean(1), k=k); d, i = d.reshape(len(new), -1), i.reshape(len(new), -1); w = size[i] / (d + 4); C = (c[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True); g = C @ [.3, .59, .11]; C = np.maximum(g[:, None] + (C - g[:, None]) * 1.12, 0); return C * (1 + np.random.default_rng(seed).uniform(-.05, .05, (len(C), 1)))


def body(T, c, many, name, seed):
    """(sides, colours) of the new shape for the old one T with the colours c."""
    own = lumps(T); out = []; whole = np.linalg.norm(np.ptp(T.reshape(-1, 3), axis=0)); area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); rest = []
    for i in range(own.max() + 1):
        g = own == i; V = T[g].reshape(-1, 3); big = np.linalg.norm(np.ptp(V, axis=0))
        if big < min(26, .3 * whole): continue
        try: full = abs(volume(T[g] - V.mean(0))) / ConvexHull(V).volume
        except Exception: full = 0
        if big < 45 or full > (.62 if big < 260 else .9) or own.max() > 5 and big < 200: out.append(stone(V, big)); continue
        rest.append(T[g])
    if rest:
        R = np.concatenate(rest); wide = np.linalg.norm(np.ptp(R.reshape(-1, 3), axis=0))
        for voxel in (0, wide / 45, wide / 70, None):      # thin things vanish in a coarse net: a finer one, and at last a plain body for each piece
            if voxel is None: out += [s for q in rest for s in (twigs(q) if branchy(q) else stick(q))]; break
            try: out.append(sculpt(R, many, round(float(voxel), 2))); break
            except RuntimeError: pass
    new = np.concatenate([q for q in out if len(q)] or [np.zeros((0, 3, 3))]); return new, colours(new, T, c, seed) if len(new) else np.zeros((0, 3))


def before(p, A):
    """(sides, colours) of a part as Dota has it."""
    T = places(p); c, full = A.at(str(p["call"]["m_material"]), corner(p)); return (T, np.full((len(T), 3), .2), np.ones(len(T))) if c is None else (T, c, full)


WIRES = {("dark_statue", 0)}      # thin vines: they fall apart into crumbs, the body carries the look


def make(model, many, base, whole, A):
    path = model + "_c"; b = next((k.read(path) for k in (base, whole) if path in k), None); m = Model(b); d = gems.Tree(next(x for k, x in m.l if k == "DATA")).tree; masks = [int(v) for v in d.get("m_refLODGroupMasks") or [255]]; near = [q for i, q in enumerate(m.ctrl["embedded_meshes"]) if i >= len(masks) or masks[i] & 1]; out = {}
    for n, p in enumerate(m.parts):
        if not any(p["mesh"] is q for q in near): continue
        T, c, full = before(p, A); g = full > .4; T, c = T[g], c[g]
        out[f"T{n}"], out[f"C{n}"] = body(T, c, many, model, n) if len(T) and (short(model), n) not in WIRES else (np.zeros((0, 3, 3)), np.zeros((0, 3)))
    return out


def short(model): return re.sub(r"^.*_agg_prop_|_\d$", "", model.split("/")[-1][:-5])


if __name__ == "__main__":
    base, whole = paks(); A = Paint(base, whole); os.makedirs(SHAPES, exist_ok=True); want = sys.argv[1] if len(sys.argv) > 1 else "."; names = {}
    for q in csv.DictReader(open(HERE + "/data/plan.csv")):
        if q["action"] == "NEW" and "tree" not in q["kind"] and re.search(want, q["model"]): names[q["model"]] = int(q["new_tris"])
    full = {re.sub(r".*_agg_prop_|_\d+\.vmdl_c$", "", n): n[:-2] for n in base.index if "_agg_prop_" in n}
    def one(kv):
        n, many = kv; model = n if "/" in n else full.get(n)
        try: r = make(model, many, base, whole, A); np.savez_compressed(SHAPES + short(model) + ".npz", model=model, **r); return f"{short(model)}: {[len(v) for k, v in r.items() if k[0] == 'T']}"
        except Exception as e: return f"FAIL {n} {type(e).__name__} {str(e)[:160]}"
    with cf.ThreadPoolExecutor(int(os.environ.get("JOBS", 5))) as ex:
        for s in ex.map(one, names.items()): print(s, flush=True)
