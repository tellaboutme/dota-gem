#!/usr/bin/env python3
"""What professionals buy more often against each hero -> ~/.local/share/d2pt-shop/answers.json (baked into the mod by gen_tables.py).
Value = log(bought / expected) * 100, where "expected" is how often the same buyer heroes own the item anyway, so a hero's usual items do not count.
Checked on 717 random public matches: the advised items are bought 1.75 times as often as by the same hero in other drafts (hand-written rules: 1.21).
It says what pros do; extra wins from it are NOT proven (+0.35 +- 0.34 points). Five requests to OpenDota's public SQL page, at most every 14 days."""
import bisect, json, os, sys, threading, time, urllib.parse, urllib.request
D = os.path.expanduser("~/.local/share/d2pt-shop"); OUT = os.path.join(D, "answers.json")
HALF, K, DAYS, FRESH = 120, 30, 90, 14          # half-life in days, shrinkage in purchases, days per request, days between refreshes
LENGTHS = (27, 32, 37, 43, 52)                   # minutes that split games by length
# Only items that can answer somebody: block, dispel, disable, pierce, cut healing, reveal, protect. Without this list chance and long games
# put Echo Sabre "against Zeus" and Hand of Midas into the advice.
ANSWERS = set("""pipe sphere aeon_disk lotus_orb crimson_guard monkey_king_bar consecrated_wraps force_staff hurricane_pike nullifier mage_slayer
skadi glimmer_cape wind_waker cyclone spirit_vessel essence_distiller crellas_crozier guardian_greaves shivas_guard solar_crest sheepstick silver_edge
manta abyssal_blade disperser diffusal_blade orchid bloodthorn rod_of_atos gungir black_king_bar assault blade_mail heavens_halberd ghost
ethereal_blade mjollnir bfury butterfly vanguard""".split())
SQL = """select m.radiant_win w, m.start_time t, m.duration d, array_agg(p.player_slot order by p.player_slot) s, array_agg(p.hero_id order by p.player_slot) h,
array_agg(concat_ws(',',item_0,item_1,item_2,item_3,item_4,item_5) order by p.player_slot) i
from matches m join player_matches p using(match_id) where m.start_time>={} and m.start_time<{} and m.duration>1200 group by m.match_id, m.radiant_win, m.start_time, m.duration"""


def ask(sql):
    req = urllib.request.Request("https://api.opendota.com/api/explorer?sql=" + urllib.parse.quote(sql), headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["rows"]


def fetch(now):
    out = []
    for k in range(4):
        out += ask(SQL.format(now - (k + 1) * DAYS * 86400, now - k * DAYS * 86400))
        time.sleep(8)
    return out


def learn(matches, now, items, names):
    """matches -> {hero: {item id: value}}, only values that say something.
    Expected purchases = the buyer's own rate x how popular the item was that month in games of that length. Without the second part a hero
    who is popular in the new patch, or whose games run long, seems to call for every new or late item (Skadi "against Earthshaker")."""
    import numpy as np                           # only here: the shop service imports this file for ask() and save()
    ii = {x: k for k, x in enumerate(sorted(items))}; hi = {}
    for m in matches:
        for h in m["h"]: hi.setdefault(h, len(hi))
    N, I, CELLS = len(hi), len(ii), 13 * 6
    seen = np.zeros((N, CELLS)); own = np.zeros((N, CELLS, I)); met = np.zeros((N, N, CELLS)); got = np.zeros((N, I))
    for m in matches:
        if len(m["h"]) != 10:
            continue
        f = .5 ** ((now - m["t"]) / 86400 / HALF); side = [s < 128 for s in m["s"]]
        c = min(int((now - m["t"]) / 86400 / 30), 12) * 6 + bisect.bisect(LENGTHS, m["d"] / 60)
        for h, s, bag in zip(m["h"], side, m["i"]):
            bag = [ii[x] for x in {int(x) for x in bag.split(",") if x} & items]; foes = [hi[e] for e, q in zip(m["h"], side) if q != s]
            h = hi[h]; seen[h, c] += f; own[h, c, bag] += f; met[foes, h, c] += f
            for e in foes: got[e, bag] += f
    factor = np.ones((CELLS, I))
    for _ in range(4):                           # the hero's rate and the month's popularity, by turns
        rate = own.sum(1) / np.maximum(seen @ factor, 1e-9)
        factor = (own.sum(0) + 2) / (seen.T @ rate + 2)
    exp = np.einsum("ehi,hi->ei", met @ factor, rate)
    value = np.rint(100 * np.log((got + K) / (exp + K))).astype(int)
    out = {}
    for h, k in hi.items():
        v = {str(x): int(value[k, n]) for x, n in ii.items() if abs(value[k, n]) >= 10}
        if v and h in names: out[names[h]] = v
    return out


def save(p, x):
    tmp = f"{p}.{threading.get_ident()}.tmp"     # two threads may save the same file
    with open(tmp, "w") as f: json.dump(x, f, separators=(",", ":"))
    os.replace(tmp, p)


def main():
    if os.path.exists(OUT) and time.time() - os.path.getmtime(OUT) < FRESH * 86400 and "--force" not in sys.argv: return print("answers are fresh")
    C = os.path.join(D, "constants"); now = int(time.time())
    items = {int(k) for k, v in json.load(open(f"{C}/item_ids.json")).items() if k.isdigit() and v in ANSWERS}
    names = {v["id"]: v["name"][14:] for v in json.load(open(f"{C}/heroes.json")).values()}
    matches = fetch(now); table = learn(matches, now, items, names)
    if len(matches) < 5000 or len(table) < 100: sys.exit(f"OpenDota answer is incomplete ({len(matches)} matches), the old table stays")
    save(OUT, table); print("answers:", len(matches), "matches,", len(table), "heroes,", sum(map(len, table.values())), "values")


if __name__ == "__main__": main()
