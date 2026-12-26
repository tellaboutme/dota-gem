"""Where party_fit.json comes from, and how good party.guess() is.
  python3 roles/party_fit.py collect 0 2    half of the sample (run "1 2" beside it): the last games of open players met in my matches, about a minute; only the structure is kept, no names and no account numbers
  python3 roles/party_fit.py fit            the tables; my own matches are left out
  python3 roles/party_fit.py check 30       my last 30 matches, with the histories as they were before each of them
STRATZ allows about 2000 questions an hour, shared with the panel: collect takes 150, check about 3 for each match."""
import collections, glob, itertools, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import party, stratz_players as S
from data import my_id
from roles_model import picks
C = collections.Counter; me = my_id(); SAMPLE = os.path.expanduser("~/.local/share/d2-overplus/party_sample_%s.json")


def mine(n):
    out = []
    for s in range(0, n, 50):
        ms = S.ask(f"{{player(steamAccountId:{me}){{matches(request:{{take:{min(50, n - s)},skip:{s}}}){{id startDateTime lobbyType players{{steamAccountId playerSlot partyId heroId steamAccount{{name seasonRank isAnonymous guild{{guildId}}}}}}}}}}}}")["player"]["matches"]; out += ms
        if len(ms) < 50: break
    for m in out: m["players"].sort(key=lambda p: p["playerSlot"])
    return [m for m in out if len(m["players"]) == 10]


def collect(part, of):
    ms = mine(350); own = {m["id"] for m in ms}; who = {p["steamAccountId"]: m["startDateTime"] for m in reversed(ms) for p in m["players"] if p["steamAccountId"] != me and not (p["steamAccount"] or {}).get("isAnonymous", True)}
    def ask(some):
        try: r = S.ask("{" + " ".join(f"a{i}:player(steamAccountId:{a}){{matches(request:{{take:10,endDateTime:{t + 3600}}}){{id startDateTime durationSeconds gameMode lobbyType players{{steamAccountId playerSlot partyId heroId}}}}}}" for i, (a, t) in enumerate(some)) + "}")
        except (OSError, ValueError): return []
        out = []
        for i, (a, _) in enumerate(some):
            seq = []
            for g in (r.get(f"a{i}") or {}).get("matches") or []:
                P = sorted(g["players"], key=lambda p: p["playerSlot"])
                if len(P) == 10: seq.append({"id": g["id"], "mine": g["id"] in own, "t": g["startDateTime"], "d": g["durationSeconds"], "ranked": g["lobbyType"] == "RANKED", "i": next((k for k, p in enumerate(P) if p["steamAccountId"] == a), None), "party": [p["partyId"] for p in P], "hero": [p["heroId"] for p in P]})
            out.append(sorted((g for g in seq if g["i"] is not None), key=lambda g: g["t"]))
        return out
    todo = sorted(who.items())[part::of]
    with ThreadPoolExecutor(3) as x: got = [s for r in x.map(ask, [todo[i:i + 5] for i in range(0, len(todo), 5)]) for s in r]
    json.dump(got, open(SAMPLE % part, "w")); print(len(got), "players,", sum(map(len, got)), "games")


def fit():
    seqs = [s for f in glob.glob(SAMPLE % "*") for s in json.load(open(f))]; G = {g["id"]: g for s in seqs for g in s if not g["mine"]}
    def shape(t): return ",".join(map(str, sorted((v for k, v in C(t).items() if k is not None and v > 1), reverse=True)))
    def at(g): p = g["party"][g["i"]]; k = [j for j, x in enumerate(g["party"]) if x == p] if p is not None else [g["i"]]; return len(k), k.index(g["i"])
    def smooth(n, p, w): return [(v + w * q) / (sum(n) + w) for v, q in zip(n, p)]
    out = {}; shapes = ["", "2", "2,2", "3", "3,2", "4", "5"]
    for name, ranked in (("ranked", True), ("other", False)):
        g = [x for x in G.values() if x["ranked"] == ranked]; full = [x for x in g if any(p is not None for p in x["party"])]; c = C("|".join(sorted((shape(x["party"][:5]), shape(x["party"][5:])))) for x in full)
        w = {k: c[k] + (.001 if ranked and "4" in k.split("|") else .3) for k in ("|".join(sorted(p)) for p in itertools.combinations_with_replacement(shapes, 2))}; out[name] = {"alone": round(1 - len(full) / len(g), 3), "pairs": {k: round(v / sum(w.values()), 5) for k, v in w.items()}}
    L, K, base = {}, collections.defaultdict(lambda: [0, 0]), [0] * 4
    for s in seqs:
        for k in range(1, len(s)):
            if s[k]["mine"]: continue
            (n, i), (m, j) = at(s[k - 1]), at(s[k]); ago = (s[k]["t"] - s[k - 1]["t"] - s[k - 1]["d"]) / 3600; old = [at(g)[0] > 1 for g in s[max(0, k - 8):k - 1]]; key = f"{min(n, 4)},{party.age(ago)}"; base[min(m, 4) - 1] += 1
            for z in [str(min(n, 4)), key] + ([f"{key},{0 if not any(old) else 3 if all(old) else 1 if sum(old) < len(old) / 2 else 2}"] if len(old) > 1 else []): L.setdefault(z, [0] * 4)[min(m, 4) - 1] += 1
            if n > 1 and m > 1: K[f"{min(n, 4)},{min(m, 4)},{int(ago < .67)}"][j != min(i, m - 1)] += 1
    base = [b / sum(base) for b in base]; hab = {}
    for x, h in itertools.product("1234", range(5)):
        p = hab[f"{x},{h}"] = smooth(L.get(f"{x},{h}", [0] * 4), smooth(L[x], base, 4), 12)
        for q in range(4): hab[f"{x},{h},{q}"] = smooth(L.get(f"{x},{h},{q}", [0] * 4), p, 12)
    out["habit"] = {k: [round(v / b, 3) for v, b in zip(p, base)] for k, p in hab.items()}
    out["stay"] = {f"{n},{m},{r}": round((K[f"{n},{m},{r}"][0] + 6 / m) / (sum(K[f"{n},{m},{r}"]) + 6), 3) for n in (2, 3, 4) for m in (2, 3, 4) for r in (0, 1)}
    T = collections.defaultdict(lambda: [0, 0])
    for g in G.values():
        for o in (0, 5) if any(p is not None for p in g["party"]) else ():
            role = [r for r, _ in picks(g["hero"][o:o + 5])]
            for i in range(4): a, b = g["party"][o + i], g["party"][o + i + 1]; T["".join(map(str, sorted((role[i], role[i + 1]))))][a is None or a != b] += 1
    y, n = (sum(v[k] for v in T.values()) for k in (0, 1)); out["roles"] = {k: round((v[0] / y) / (v[1] / n), 2) for k, v in sorted(T.items())}; out["from"] = f"{len(G)} matches of players met in my games, {time.strftime('%Y-%m')}; how: roles/party_fit.py"
    json.dump(out, open(ROOT + "/party_fit.json", "w"), indent=0); print(out["from"], "| everybody alone:", out["ranked"]["alone"], out["other"]["alone"])


def check(n):
    ms = mine(n); seats = [[m["startDateTime"], [p["steamAccountId"] for p in m["players"]], [p["partyId"] for p in m["players"]]] for m in ms]; public = sorted({p["steamAccountId"] for m in ms for p in m["players"] if not (p["steamAccount"] or {}).get("isAnonymous", True)}); rows = {p: v["matches"] for p, v in S.fetch(public).items()}; tot = C(); odds = collections.defaultdict(list)
    for m in ms:
        P, t = m["players"], m["startDateTime"]; ids = [p["steamAccountId"] for p in P]; by = dict(zip(ids, P)); i = ids.index(me); g = P[i]["partyId"]; own = [me] + [p for p in ids if p != me and g is not None and by[p]["partyId"] == g]
        info = lambda p: {"rows": [r for r in rows.get(p, ()) if r["start_time"] < t - 60], "rank": (by[p]["steamAccount"] or {}).get("seasonRank"), "name": (by[p]["steamAccount"] or {}).get("name"), "guild": ((by[p]["steamAccount"] or {}).get("guild") or {}).get("guildId")}
        found = party.guess(ids, [p["heroId"] for p in P], info, seats, own, .75, now=t); fin = {"players": [{"player_slot": p["playerSlot"], "account_id": p["steamAccountId"], "party_id": p["partyId"]} for p in P]}
        tot.update({k: int(v) for k, v in party.check(ids, found, fin).items()})
        for x in found:
            if x["p"] < 1: odds[int(x["p"] * 10)].append((x["p"], party.check(ids, [x], fin)["right"]))
    print(len(ms), "matches:", dict(tot), "| said, came true:", {f"{k}0%": (len(v), round(sum(p for p, _ in v) / len(v), 2), round(sum(r for _, r in v) / len(v), 2)) for k, v in sorted(odds.items())})


if __name__ == "__main__":
    {"collect": collect, "fit": fit, "check": check}[sys.argv[1]](*map(int, sys.argv[2:]))
