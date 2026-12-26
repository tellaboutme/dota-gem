"""The new ground: one net over the whole map. .venv/bin/python tools/terrain.py [x y] -> ~/.local/share/d2-lowpoly-map/ground.npz (T k x 3 x 3, C k x 3 as light, L layer)
Dota's ground is a height field (99%), so it is meshed as one: a flat map of places (level grounds, water, paths, walls) with common edges, and a height for every point. Common points mean no cracks."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, shapely
from scipy.spatial import Delaunay
from scipy import ndimage
from dota_mesh import *
from land import pieces
SHARE = os.path.expanduser("~/.local/share/d2-lowpoly-map/"); STEP = 16.0
GRASS, PATH, ROCK, D_EARTH, D_PATH, D_ROCK, WATER = range(7)


def raster(P, step, lo, n):
    """For the middle of every square of the net: the highest triangle over it (-1: none) and its height."""
    d = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0]); top = np.full(n, -1e9); who = np.full(n, -1); Q = (P[..., :2] - lo) / step - .5
    a, b = np.ceil(Q.min(1) - 1e-6).astype(int).clip(0), np.floor(Q.max(1) + 1e-6).astype(int); b = np.minimum(b, np.array(n) - 1); w = (b - a + 1).clip(0); many = w[:, 0] * w[:, 1]; many[np.abs(d) < 1e-6] = 0
    for part in np.array_split(np.nonzero(many)[0], max(1, int(many.sum() // 4e6))):
        t = np.repeat(part, many[part]); k = np.arange(len(t)) - np.repeat(np.cumsum(many[part]) - many[part], many[part]); x, y = a[t, 0] + k % w[t, 0], a[t, 1] + k // w[t, 0]; A, B, C = Q[t, 0], Q[t, 1], Q[t, 2]; e = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
        u = ((x - A[:, 0]) * (C[:, 1] - A[:, 1]) - (y - A[:, 1]) * (C[:, 0] - A[:, 0])) / e; v = ((B[:, 0] - A[:, 0]) * (y - A[:, 1]) - (B[:, 1] - A[:, 1]) * (x - A[:, 0])) / e; ok = (u > -1e-5) & (v > -1e-5) & (u + v < 1 + 1e-5); t, x, y, u, v = (q[ok] for q in (t, x, y, u, v)); z = P[t, 0, 2] + u * (P[t, 1, 2] - P[t, 0, 2]) + v * (P[t, 2, 2] - P[t, 0, 2]); o = np.argsort(z, kind="stable"); x, y, z, t = x[o], y[o], z[o], t[o]
        g = z > top[x, y]; x, y, z, t = x[g], y[g], z[g], t[g]; top[x, y] = z; who[x, y] = t      # the last one written is the highest
    return top, who


def corners(P, Q, who):
    """Shares of the three corners of triangles P[who] at the places Q."""
    A, B, C = (P[who, i, :2] for i in range(3)); e = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0]); u = ((Q[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (Q[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])) / e; v = ((B[:, 0] - A[:, 0]) * (Q[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (Q[:, 0] - A[:, 0])) / e; return np.stack([1 - u - v, u, v], 1).clip(0, 1)


def region(F, lo, step, keep=None):
    """The ground where the field F (values at the middles of the squares) is above 0, as one shape with straight cuts between the values."""
    a, b, c, d = F[:-1, :-1], F[1:, :-1], F[1:, 1:], F[:-1, 1:]; full = (a > 0) & (b > 0) & (c > 0) & (d > 0); cross = ~full & ((a > 0) | (b > 0) | (c > 0) | (d > 0)); at = lambda i, j: np.stack([lo[0] + (i + .5) * step, lo[1] + (j + .5) * step], -1)
    runs = np.diff(np.pad(full.astype(np.int8), ((0, 0), (1, 1))), axis=1); i, j0 = np.nonzero(runs == 1); i1, j1 = np.nonzero(runs == -1); p, q = at(i, j0), at(i + 1, j1); out = [shapely.box(p[:, 0], p[:, 1], q[:, 0], q[:, 1])]
    i, j = np.nonzero(cross); V = np.stack([at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)], 1); f = np.stack([a[i, j], b[i, j], c[i, j], d[i, j]], 1)
    for t in ((0, 1, 2), (0, 2, 3)):
        v, g = V[:, t], f[:, t]; n = (g > 0).sum(1); out.append(shapely.polygons(v[n == 3]))
        for one in (True, False):            # one corner inside: a small triangle; two inside: a four-sided piece
            m = n == (1 if one else 2); w, h = v[m], g[m]; k = ((h > 0) if one else (h <= 0)).argmax(1); r = np.arange(len(k)); A, B, C = (w[r, (k + s) % 3] for s in range(3)); fa, fb, fc = (h[r, (k + s) % 3] for s in range(3)); mix = lambda P, Q, x, y: P + (Q - P) * (x / (x - y))[:, None]; X, Y = mix(A, B, fa, fb), mix(A, C, fa, fc); out.append(shapely.polygons(np.stack([A, X, Y] if one else [X, B, C, Y], 1)))
    return shapely.union_all(np.concatenate(out), grid_size=1 / 64)


def polys(g): return [p for p in shapely.get_parts(shapely.get_parts(g)) if p.geom_type == "Polygon" and p.area > 0]


def heights(P, Q):
    """The highest old ground at the places Q (nan: none) by exact look-up."""
    tree = shapely.STRtree(shapely.polygons(P[..., :2])); i, t = tree.query(shapely.points(Q), predicate="intersects"); w = corners(P, Q[i], t); z = (w * P[t, :, 2]).sum(1); out = np.full(len(Q), -1e9); np.maximum.at(out, i, z); return np.where(out < -1e8, np.nan, out)


def mesh(P, S, wet, rng, big=235.0, tell=None):
    """(triangles, kind of each: 0 level 1 slope 2 wall, wet, path, how far from the shore, mean shares). P the old ground, S its shares at the corners, wet the triangles of the water."""
    say = tell or (lambda *a: None); N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); size = np.linalg.norm(N, axis=1); up = N[:, 2] > size * .02; P, S, N, size = P[up], S[up], N[up], size[up]
    lo = np.floor(P[..., :2].min((0, 1)) / 64) * 64 - 64; n = tuple(np.ceil((P[..., :2].max((0, 1)) + 64 - lo) / STEP).astype(int)); H, who = raster(P, STEP, lo, n); ok = who >= 0; I = np.argwhere(ok); Q = lo + (I + .5) * STEP; w = who[ok]; share = (corners(P, Q, w)[..., None] * S[w]).sum(1); say("raster", len(Q))
    # level grounds
    even = N[:, 2] > size * .99999; z = np.round(P[:, :, 2].mean(1) * 4) / 4; flats = {}; above = None; seen = np.zeros(len(P), bool); seen[w] = True
    for v in sorted(set(z[even & seen]), reverse=True):
        g = even & seen & (z == v)
        if size[g].sum() / 2 < 15000: continue
        f = shapely.union_all(shapely.polygons(P[g][..., :2]), grid_size=1 / 32); f = f.buffer(1, join_style="mitre").buffer(-1, join_style="mitre")
        if above is not None: f = f.difference(above.buffer(6, join_style="mitre"))
        k = raster(P[g], STEP, lo, n)[1]; D = np.where((k >= 0) & ok, np.clip(np.where(ok, H, v) - v - 3, -8, 8), -8.0)      # a mound that lies on this level hides it
        if (D > 0).any(): f = f.difference(region(D, lo, STEP).buffer(-7, join_style="mitre").buffer(9, join_style="mitre"))
        f = shapely.MultiPolygon([p for p in polys(f) if p.area > 15000])
        if not f.is_empty: flats[float(v)] = f; above = f if above is None else shapely.union_all([above, f])
    say("levels", {k: round(f.area / 1e6, 1) for k, f in flats.items() if f.area > 1e6}); all_ = shapely.union_all(shapely.polygons(P[..., :2]), grid_size=1 / 32).buffer(3, join_style="mitre").buffer(-3, join_style="mitre")      # upright walls leave slits
    # water: where its surface is above the ground
    fill = lambda F: F[tuple(ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True))]; sea = shapely.MultiPolygon()
    if len(wet): W, k = raster(wet, STEP, lo, n); D = np.where(k >= 0, W - H, -8.0); D[~ok] = -8; sea = region(ndimage.gaussian_filter(np.clip(D, -8, 8), .6), lo, STEP); sea = shapely.MultiPolygon([shapely.Polygon(p.exterior, [r for r in p.interiors if shapely.Polygon(r).area > 6000]) for p in polys(sea) if p.area > 12000])
    # trodden paths: a smooth line around them
    F = np.zeros(n); F[ok] = share[:, PATH] + share[:, D_PATH] - .5; way = region(ndimage.gaussian_filter(fill(F), 2.6), lo, STEP).buffer(-14).buffer(28).buffer(-14); way = shapely.MultiPolygon([shapely.Polygon(p.exterior, [r for r in p.interiors if shapely.Polygon(r).area > 40000]) for p in polys(way) if p.area > 40000]).simplify(26); say("water, paths", round(sea.area / 1e6, 1), round(way.area / 1e6, 1))
    lines = shapely.union_all([all_.boundary, sea.simplify(6).intersection(all_).boundary, way.intersection(shapely.union_all(list(flats.values()))).boundary, *[f.boundary for f in flats.values()]], grid_size=1 / 16); cells = np.array(polys(shapely.polygonize(shapely.get_parts(lines)))); mid = shapely.point_on_surface(cells); cells = cells[shapely.contains(all_, mid)]; mid = shapely.point_on_surface(cells); shapely.prepare(sea); shapely.prepare(way)
    level = np.full(len(cells), np.nan)
    for v, f in flats.items(): shapely.prepare(f); level[shapely.contains(f, mid)] = v
    inwater, onpath = shapely.contains(sea, mid), shapely.contains(way, mid) & ~np.isnan(level); thin = shapely.area(cells) / shapely.length(cells) < 14; onpath[thin] = False; key = np.stack([np.nan_to_num(level, nan=-9999), inwater, onpath], 1)
    parts, tag = [], []
    for k in np.unique(key, axis=0): g = polys(shapely.union_all(cells[(key == k).all(1)], grid_size=1 / 16)); parts += g; tag += [k] * len(g)
    tag = np.array(tag); parts = shapely.coverage_simplify(np.array(parts), 22, simplify_boundary=False); say("places", len(parts), "corners", int(shapely.get_num_coordinates(parts).sum()))
    # points: corners of the places, long edges cut, loose ones inside
    ring = shapely.get_parts(shapely.get_rings(parts)); at, back = shapely.get_coordinates(ring, return_index=True); e = np.nonzero(back[1:] == back[:-1])[0]; V, idx = np.unique(np.round(at * 64) / 64, axis=0, return_inverse=True); idx = idx.ravel(); E = np.unique(np.sort(np.stack([idx[e], idx[e + 1]], 1), 1), axis=0); E = E[E[:, 0] != E[:, 1]]
    def split(E, V, bad): m = (V[E[bad, 0]] + V[E[bad, 1]]) / 2; k = len(V) + np.arange(len(m)); return np.concatenate([E[~bad], np.stack([E[bad, 0], k], 1), np.stack([k, E[bad, 1]], 1)]), np.concatenate([V, m])
    while (bad := np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) > big * 1.25).any(): E, V = split(E, V, bad)
    border = shapely.STRtree(shapely.linestrings(V[E])); s = big; g = np.mgrid[0:int((n[0] * STEP) / s) + 2, 0:int((n[1] * STEP) / (s * .87)) + 2].reshape(2, -1).T.astype(float); g = np.stack([g[:, 0] * s + g[:, 1] % 2 * s / 2, g[:, 1] * s * .87], 1) + lo + rng.uniform(-.3 * s, .3 * s, (len(g), 2)); g = g[rng.random(len(g)) > .12]; g = g[shapely.contains_xy(all_, g)]; far = border.query_nearest(shapely.points(g), return_distance=True, all_matches=False); keep = np.zeros(len(g), bool); keep[far[0][0]] = far[1] > .33 * s; V = np.concatenate([V, g[keep]]); say("points", len(V))
    def net(E, V):
        for _ in range(40):
            D = Delaunay(V); t = np.sort(D.simplices, 1).astype(np.int64); have = np.unique(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [0, 2]]]) @ [len(V), 1]); bad = ~np.isin(np.sort(E, 1) @ [len(V), 1], have) & (np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) > 3)
            if not bad.any(): break
            E, V = split(E, V, bad)
        return D, E, V, int(bad.sum())
    find = shapely.STRtree(parts); shapely.prepare(parts)
    def inside(Q): pts = shapely.points(Q); i, k = find.query(pts); g = shapely.intersects(parts[k], pts[i]); out = np.full(len(Q), -1); out[i[g]] = k[g]; return out
    home = inside(Q); rough = (home >= 0) & (tag[home, 0] == -9999); R, RH = Q[rough], H[ok][rough]
    known = np.zeros(0)
    for turn in range(13):
        D, E, V, left = net(E, V); T = D.simplices; a = V[T]; cross = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0]); T = np.where((cross < 0)[:, None], T[:, ::-1], T); lab = inside(a.mean(1)); lab[np.abs(cross) < 1] = -1; lev = np.where(lab >= 0, tag[lab, 0], -9999.0); Z = np.full(len(V), np.nan); o = np.argsort(lev, kind="stable")
        for i in o[lev[o] > -9999]: Z[T[i]] = lev[i]
        fresh = V[len(known):]; hz = heights(P, fresh); miss = np.isnan(hz)      # points are only ever added
        if miss.any(): j = np.clip(((fresh[miss] - lo) / STEP).astype(int), 0, np.array(n) - 1); hz[miss] = fill(H)[j[:, 0], j[:, 1]]
        known = np.concatenate([known, hz]); free = np.isnan(Z); Z[free] = known[free]
        if turn == 12: break
        s = D.find_simplex(R); g = s >= 0; r, h, s = R[g], RH[g], s[g]; b = np.einsum("nij,nj->ni", D.transform[s, :2], r - D.transform[s, 2]); b = np.c_[b, 1 - b.sum(1)]; zs = Z[D.simplices[s]]; A3 = np.concatenate([V[D.simplices], Z[D.simplices][..., None]], 2); nn = np.cross(A3[:, 1] - A3[:, 0], A3[:, 2] - A3[:, 0]); steep = np.abs(nn[:, 2]) / np.linalg.norm(nn, axis=1).clip(1e-9); c = steep[s]; err = np.abs((b * zs).sum(1) - h) * c; worst = err > np.where(c > .8, 3.6, 10.0); near = np.linalg.norm(V[D.simplices[s]] - r[:, None], axis=2).min(1) > np.where(err > 7, 11, 26); m = np.nonzero(worst & near)[0]
        if len(m) < 25: break
        m = m[np.argsort(-err[m])]; _, first = np.unique(s[m], return_index=True); V = np.concatenate([V, r[m[first]]])
    say("net", len(V), "points", int((lab >= 0).sum()), "triangles, edges lost", left); g = lab >= 0; T3 = np.concatenate([V[T[g]], Z[T[g]][..., None]], 2); lab, lev = lab[g], lev[g]; N = np.cross(T3[:, 1] - T3[:, 0], T3[:, 2] - T3[:, 0]); nz = N[:, 2] / np.linalg.norm(N, axis=1).clip(1e-9); kind = np.where(lev > -9999, 0, np.where(nz > .62, 1, 2)); order = np.full(len(D.simplices), -1); order[np.nonzero(g)[0]] = np.arange(g.sum()); s = order[D.find_simplex(Q)]; q = s >= 0; many = np.bincount(s[q], minlength=len(T3)); mean = np.stack([np.bincount(s[q], share[q, i], len(T3)) for i in range(share.shape[1])], 1) / np.maximum(many, 1)[:, None]
    few = many == 0; j = np.clip(((T3[few].mean(1)[:, :2] - lo) / STEP).astype(int), 0, np.array(n) - 1); full = np.zeros((*n, share.shape[1]), "f4"); full[ok] = share; mean[few] = fill(full)[j[:, 0], j[:, 1]]; shore = np.zeros(len(T3)); g = tag[lab, 1] > 0
    if g.any(): shore[g] = shapely.distance(shapely.points(T3[g].mean(1)[:, :2]), sea.boundary)
    return T3, kind, tag[lab, 1] > 0, tag[lab, 2] > 0, shore, mean
