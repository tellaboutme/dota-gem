#!/usr/bin/env python3
"""Draft table for MY rank bracket: five weeks of STRATZ matches, older weeks count less (counters, synergies, win rate and games per role).
Everything is in tenths of a percent of win chance, so a pick's score is a plain sum. Checked on 7271 matches
played after the table's weeks (Dec 24, all ranks 50+): winner named right 59.4% against 55.2% for the 7000+ table with hand-set weights
(AUC 0.625 / 0.581 +-0.003); fitted weights: base 1.1, counters 1.1, synergies 0.85, so a plain sum is used.
Output: ~/.local/share/d2pt-grids/rank.json   {"bracket": i, "week": w, "pos": {"1": {"<hid>": [base, games]}}, "v": {"<hid>": [..160]}, "s": {...}}"""
import json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "shop"))
import stratz
OUT = os.path.expanduser("~/.local/share/d2pt-grids/rank.json")
WEEKS, K, MAXID, DECAY = 5, 300, 160, 0.6
RANKS = (("HERALD", "GUARDIAN"), ("CRUSADER", "ARCHON"), ("LEGEND", "ANCIENT"), ("DIVINE", "IMMORTAL"))
lo = lambda p: math.log(p / (1 - p))
sg = lambda x: 1 / (1 + math.exp(-x))

def fetch(bracket, heroes, last):
    weeks = range(last - WEEKS + 1, last + 1); got = {}
    def pairs(job):
        ids, w = job
        q = " ".join(f"h{i}:matchUp(heroId:{i},bracketBasicIds:[{stratz.BRACKETS[bracket]}],take:160,matchLimit:0,week:{w * 604800})"
                     "{vs{heroId2 matchCount winCount} with{heroId2 matchCount winCount}}" for i in ids)
        d = stratz.ask("{heroStats{" + q + "}}")
        for i in ids:
            r = (d.get(f"h{i}") or [None])[0]
            for k in ("vs", "with") if r else ():
                for x in r[k]:
                    a = got.setdefault((i, k), {}).setdefault(x["heroId2"], [0, 0]); f = DECAY ** (last - w); a[0] += f * x["matchCount"]; a[1] += f * x["winCount"]
    with ThreadPoolExecutor(3) as e:
        list(e.map(pairs, [(heroes[i:i + 8], w) for w in weeks for i in range(0, len(heroes), 8)]))
    role = {}
    for p in range(1, 6):
        d = stratz.ask(f"{{heroStats{{x:winWeek(take:{WEEKS + 1},bracketIds:[{','.join(RANKS[bracket])}],positionIds:[POSITION_{p}],gameModeIds:[ALL_PICK_RANKED]){{heroId week matchCount winCount}}}}}}")
        for x in d["x"]:
            if x["week"] // 604800 in weeks or x["week"] in weeks:
                w = x["week"] // 604800 if x["week"] > 10 ** 6 else x["week"]; f = DECAY ** (last - w)
                a = role.setdefault(p, {}).setdefault(x["heroId"], [0, 0]); a[0] += f * x["matchCount"]; a[1] += f * x["winCount"]
    return got, role

def build(got, role, heroes):
    tot = {(i, k): [sum(v[j] for v in got.get((i, k), {}).values()) for j in (0, 1)] for i in heroes for k in ("vs", "with")}
    b = {i: lo((tot[i, "vs"][1] + 250) / (tot[i, "vs"][0] + 500)) for i in heroes}
    bw = {i: lo((tot[i, "with"][1] + 250) / (tot[i, "with"][0] + 500)) for i in heroes}
    m = lo(sum(t[1] for (_, k), t in tot.items() if k == "with") / sum(t[0] for (_, k), t in tot.items() if k == "with"))
    v, s = {}, {}
    for i in heroes:
        for k, out in (("vs", v), ("with", s)):
            row = [0] * MAXID
            for e, (n, w) in got.get((i, k), {}).items():
                if e in b and e < MAXID:
                    p = sg(b[i] - b[e]) if k == "vs" else sg(bw[i] + bw[e] - m)
                    row[e] = round(1000 * (w - n * p) / (n + K))
            out[str(i)] = row
    pos = {}
    for p, t in role.items():
        mean = sum(x[1] for x in t.values()) / sum(x[0] for x in t.values())
        pos[str(p)] = {str(h): [round(1000 * (w + 500 * mean) / (n + 500)), round(n)] for h, (n, w) in t.items()}
    return {"pos": pos, "v": v, "s": s}

def mine(old):
    """The group of my own medal, so that the table follows it up and down; the table's old one when the medal is not known."""
    try:
        from d2pt_shop import my_bracket
        return my_bracket(old)
    except (ImportError, TypeError): return old

def main():
    try: old = json.load(open(OUT))
    except (OSError, ValueError): old = {}
    bracket, last = mine(old.get("bracket", stratz.TOP)), int(time.time() // 604800) - 1
    if (old.get("bracket"), old.get("week")) == (bracket, last) and "--force" not in sys.argv: return print("rank table is fresh")
    heroes = sorted({int(h) for h in json.load(open(os.path.expanduser("~/.local/share/d2pt-shop/constants/heroes.json")))} | {150})
    got, role = fetch(bracket, heroes, last)
    if len(got) < 1.8 * len(heroes) or len(role) < 5 or min(len(t) for t in role.values()) < 60: sys.exit("STRATZ answer is incomplete, the old table stays")
    out = {"bracket": bracket, "week": last, **build(got, role, heroes)}
    with open(OUT + ".tmp", "w") as f: json.dump(out, f, separators=(",", ":"))
    os.replace(OUT + ".tmp", OUT); print("rank table:", stratz.BRACKETS[bracket], "week", last, {p: sum(x[1] for x in t.values()) for p, t in out["pos"].items()})

if __name__ == "__main__": main()
