"""Our own trees, as high and wide as Dota's: .venv/bin/python tools/trees.py -> shapes/<tree>.npz. Every tree of Dota has three meshes: 0 the one seen in a match, 1 the stump, 2 the full one."""
from props import *
LOOK = {"oak_01": ("oak", "5d8f3f"), "oak_01b": ("oak", "6b8f45"), "oak_02": ("oak", "4b8045"), "pine_01": ("pine", "4a8455"), "pine_02": ("pine", "437a58"), "pine_03b": ("pine", "4d8350"), "bamboo_01": ("tall", "8b9a4a"), "bamboo_02": ("tall", "98a052"), "dire_tree004": ("rust", "8f5436"), "dire_tree004b": ("rust", "7a4546"), "dire_tree007": ("dead", "5b5048"), "dire_tree008": ("dead", "4f4550"), "tree_cine_02_low": ("dead", "8d8478")}; BARK = "6d5038", "4c3f3f"


def ball(rng, at, size, sides=20, rough=.13):
    """A crown: 20 or 80 facets, not quite round, flat below."""
    g = (1 + 5 ** .5) / 2; v = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)], float); v /= np.linalg.norm(v[0])
    if sides > 20: k = np.arange(26) + .5; h = 1 - 2 * k / 26; a = np.pi * (1 + 5 ** .5) * k; v = np.stack([np.cos(a) * np.sqrt(1 - h * h), np.sin(a) * np.sqrt(1 - h * h), h], 1)
    a = rng.uniform(0, 6.3); v = v @ np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]]) * (1 + rng.uniform(-rough, rough, (len(v), 1))); v[:, 2] = np.maximum(v[:, 2], -.62); return shell(v * size + at)


def cone(rng, a, b, wide, top, sides=5, bottom=True):
    """From the point a to the point b."""
    a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a); u = np.cross(d, [0, 1, 0] if abs(d[2]) > .5 else [0, 0, 1]); u /= np.linalg.norm(u); w = np.cross(d, u); t = np.arange(sides) / sides * 2 * np.pi + rng.uniform(0, 6); r = (np.cos(t)[:, None] * u + np.sin(t)[:, None] * w) * (1 + rng.uniform(-.09, .09, (sides, 1))); return shell(np.concatenate([a + r * wide, b + r * top if top else b[None]]))


def grow(name, kind, leaf, V, rng, dire, more=1.0):
    """(sides, colours) of a tree inside the space the points V of Dota's tree take."""
    high = V[:, 2].max(); far = np.linalg.norm(V[:, :2], axis=1); wide = np.percentile(far[V[:, 2] > .3 * high], 93) * more; bark = rgb(BARK[dire]); leaf = rgb(leaf); stem = np.clip(np.percentile(far[V[:, 2] < .18 * high], 60), 9, 26); T, C = [], []
    def put(t, c, up=True): m = t.mean(1)[:, 2]; T.append(t); C.append(c * (np.interp(m, [.2 * high, high], [.74, 1.2]) if up else np.full(len(t), 1.))[:, None])
    if kind == "oak":
        put(cone(rng, (0, 0, -8), (0, 0, .5 * high), stem, stem * .6), bark, False); put(ball(rng, (0, 0, .69 * high), (wide * .74, wide * .74, .31 * high), 48), leaf)
        a = rng.uniform(0, 6)
        for i in range(3): r = wide * .52; put(ball(rng, (r * np.cos(a + 2.1 * i), r * np.sin(a + 2.1 * i), high * rng.uniform(.44, .56)), (wide * .5, wide * .5, high * .21)), leaf * rng.uniform(.9, 1.08))
    elif kind == "pine":
        n = 4 if high > 380 else 3; put(cone(rng, (0, 0, -8), (0, 0, .3 * high), stem, stem * .7), bark, False)
        for i in range(n): a, b = high * (.13 + .24 * i * 3 / n), high * (.13 + .24 * i * 3 / n + (.5 if i < n - 1 else .87 - .24 * i * 3 / n)); put(cone(rng, (0, 0, a), (0, 0, min(b, high)), wide * (1 - .24 * i * 3 / n), 0, 7), leaf * (1 + .05 * i))
    elif kind == "tall":
        put(cone(rng, (0, 0, -8), (0, 0, .3 * high), stem, stem * .8), bark, False); put(ball(rng, (0, 0, .47 * high), (wide * .9, wide * .9, .3 * high), 48), leaf * .95); put(ball(rng, (wide * .1, 0, .78 * high), (wide * .6, wide * .6, .22 * high)), leaf * 1.08)
    else:
        lean = rng.uniform(-.06, .06, 2) * high; top = np.array([*lean, .62 * high if kind == "dead" else .5 * high]); put(cone(rng, (0, 0, -8), top, stem * 1.35, stem * .55, 6), bark if kind == "rust" else leaf, False); a = rng.uniform(0, 6)
        for i in range(3): d = np.array([np.cos(a + 2.1 * i), np.sin(a + 2.1 * i), 0]); put(cone(rng, d * stem * .5 + [0, 0, 6], d * stem * 2.6 + [0, 0, -8], stem * .55, 0, 4), (bark if kind == "rust" else leaf) * .9, False)      # roots
        if kind == "rust":
            put(ball(rng, (*lean, .74 * high), (wide * .82, wide * .82, .26 * high), 48), leaf)
            for i in range(2): d = np.array([np.cos(a + 3 * i), np.sin(a + 3 * i)]) * wide * .5; put(ball(rng, (*d, high * (.5 + .08 * i)), (wide * .46, wide * .46, .16 * high)), leaf * rng.uniform(.88, 1.05))
        else:
            for i in range(4): d = np.array([np.cos(a + 1.65 * i), np.sin(a + 1.65 * i)]); w = wide * (.95, .6, .8, .45)[i]; base = top * (.7 + .1 * i); knee = np.array([*(top[:2] + d * w * .62), high * (.66 + .05 * i)]); put(cone(rng, base, knee, stem * .55, stem * .36, 4), leaf * (.9 + .06 * i)); put(cone(rng, knee - (knee - base) * .06, (*(top[:2] + d * w), high * (.84, 1, .9, .97)[i]), stem * .37, stem * .1, 4), leaf * (.95 + .06 * i))      # thick bent boughs, no thorns
    T, C = np.concatenate(T), np.concatenate(C); return T, C * (1 + rng.uniform(-.06, .06, (len(C), 1)))


if __name__ == "__main__":
    base, whole = paks()
    for model in sorted({e["model"] for e in __import__("json").load(open(HERE + "/data/entities.json")) if e["class"] == "ent_dota_tree"}):
        name = model.split("/")[-1][:-5]; kind, leaf = next(v for k, v in LOOK.items() if name in (k, "tree_" + k)); m = Model(whole.read(model + "_c")); out = {}; dire = "dire" in name
        for i, p in enumerate(m.parts):
            V = places(p).reshape(-1, 3); rng = np.random.default_rng(sum(map(ord, name)) + 5)
            if len(m.parts) == 3 and i == 1: r = np.clip(np.percentile(np.linalg.norm(V[:, :2], axis=1), 45), 12, 30); T = np.concatenate([cone(rng, (0, 0, -8), (0, 0, 34), r * 1.2, r * .9, 6)]); up = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); C = np.where((up[:, 2] / np.linalg.norm(up, axis=1) > .9)[:, None], rgb("b89468" if not dire else "8a7268"), rgb(BARK[dire]))
            else:
                V = V[V[:, 2] > -9]; seed = sum(map(ord, name)) + 5 + 7 * (i == 2); more = 1.0; size = np.ptp(V, axis=0)
                for _ in range(4): T, C = grow(name, kind, leaf, V, np.random.default_rng(seed), dire, more); more *= size[:2].mean() / np.ptp(T, axis=(0, 1))[:2].mean()      # as wide as Dota's: players read the gaps between crowns
                T[..., 2] = np.where(T[..., 2] > 0, T[..., 2] * size[2] / T[..., 2].max(), T[..., 2])
            out[f"T{i}"], out[f"C{i}"] = T, C
        np.savez_compressed(SHAPES + name + ".npz", model=model, **out); print(name, [len(v) for k, v in out.items() if k[0] == "T"], "new size", np.ptp(out["T0"], axis=(0, 1)).round(), "old", np.ptp(places(m.parts[0]), axis=(0, 1)).round())
