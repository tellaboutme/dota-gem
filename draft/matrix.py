#!/usr/bin/env python3
"""Turn the raw bulk files into per-position scoring tables: delta of winrate (pp) for candidate c at position P
  vs an enemy hero e (any position)      -> vs[e]
  with an ally hero a (not at position P) -> syn[a]
Each delta is shrunk toward 0 by m/(m+K) and clipped. Output: ~/.local/share/d2pt-grids/matrix.json
  {"pos": {"1": {"<hid>": [base_x10, games, [vs x10 ...], [syn x10 ...]]}}, "maxid": N}
"""
import json, os, sys
HOME = os.path.expanduser("~/.local/share/d2pt-grids"); B = os.path.join(HOME, "bulk")
K, CLIP, MINGAMES, MAXID = 150.0, 8.0, 300, 160
N0 = 1500.0     # base winrate is shrunk toward the position mean with weight N0 games (stops 500-game flukes ranking first)

def load(n):
    p = os.path.join(B, n + ".json")
    return json.load(open(p)) if os.path.exists(p) else None

def build():
    out = {"pos": {}, "maxid": MAXID, "have": {"mu": 0, "sy": 0}}
    syn_rows = {}                                  # (i,j) with i<j: rows (hero@i, other@j)
    for i in range(1, 6):
        for j in range(i + 1, 6):
            r = load(f"sy_{i}_{j}")
            if r is not None: syn_rows[(i, j)] = r; out["have"]["sy"] += 1
    for P in range(1, 6):
        vs = {}                                    # c -> e -> [m, w]
        for j in range(1, 6):
            r = load(f"mu_{P}_{j}")
            if r is None: continue
            out["have"]["mu"] += 1
            for c, e, m, w in r:
                a = vs.setdefault(c, {}).setdefault(e, [0, 0]); a[0] += m; a[1] += w
        sy = {}                                    # c -> a -> [m, w]
        for (i, j), rows in syn_rows.items():
            if P == i:
                for c, a, m, w in rows: x = sy.setdefault(c, {}).setdefault(a, [0, 0]); x[0] += m; x[1] += w
            elif P == j:
                for a, c, m, w in rows: x = sy.setdefault(c, {}).setdefault(a, [0, 0]); x[0] += m; x[1] += w
        allm = sum(v[0] for es in vs.values() for v in es.values()); allw = sum(v[1] for es in vs.values() for v in es.values())
        prior = allw / allm if allm else 0.5
        tab = {}
        for c, es in vs.items():
            tm = sum(v[0] for v in es.values()); tw = sum(v[1] for v in es.values())
            if tm / 5 < MINGAMES: continue
            base = tw / tm
            games = tm / 5
            base_s = prior + (base - prior) * games / (games + N0)
            def deltas(d):
                arr = [0] * MAXID
                if not d: return arr
                bm = sum(v[0] for v in d.values()); bw = sum(v[1] for v in d.values()); b = bw / bm if bm else base
                for h, (m, w) in d.items():
                    if h < MAXID and m > 0:
                        arr[h] = int(round(max(-CLIP, min(CLIP, (w / m - b) * 100 * m / (m + K))) * 10))
                return arr
            tab[str(c)] = [int(round(base_s * 1000)), int(tm / 5), deltas(es), deltas(sy.get(c))]
        out["pos"][str(P)] = tab
    return out

if __name__ == "__main__":
    m = build(); out = os.path.join(HOME, "matrix.json")
    if m["have"] != {"mu": 25, "sy": 10} and os.path.exists(out): sys.exit(print("only", m["have"], "of 25 and 10 files: the old table stays"))      # half a table has no supports at all
    with open(out + ".tmp", "w") as f: json.dump(m, f, separators=(",", ":"))
    os.replace(out + ".tmp", out)      # the panel reads it when it starts
    print("have", m["have"], {p: len(t) for p, t in m["pos"].items()}, os.path.getsize(os.path.join(HOME, "matrix.json")) // 1024, "KB")
