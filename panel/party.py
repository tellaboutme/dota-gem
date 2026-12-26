"""Who of the ten players queued together. Dota names only my own party; the others are worked out from what is public, and shown as a guess with its odds.
What helps, measured on 6100 matches of other people (party_fit.json) and checked on mine, which are not in there (docs/INTELLECT.md):
 - a party always sits side by side: 10140 of 10140. Five places can be cut into parties in only 16 ways;
 - both teams come out alike: three and two play against three and two;
 - games played in one party before, in public histories or in my own matches; two open histories without such a game: almost never a party;
 - one guild, alike names, a big gap between medals, roles that friends take (carry and hard support);
 - what a player does lately: whoever was in a party of two a quarter of an hour ago is in one now in 86%, and on the same side of the friend in 94%.
Nothing is read from a hidden history: such a player counts only by his place, medal, name, guild, by my own matches and by the open matches of the friend he played with."""
import difflib, itertools, json, math, os, re, time, unicodedata
from roles_model import picks

FIT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "party_fit.json")))
SHOW = .6                      # below this a guess is not shown
CUTS = [c for n in range(1, 6) for c in itertools.product(range(1, 6), repeat=n) if sum(c) == 5]
AT = [[(b, n, k) for b, n in enumerate(c) for k in range(n)] for c in CUTS]       # for each place: which block, how big, which place in it
SHAPE = [",".join(map(str, sorted((n for n in c if n > 1), reverse=True))) for c in CUTS]
SAME = {s: SHAPE.count(s) for s in SHAPE}


def prior(ranked):
    """{(cut of one team, cut of the other): odds}; ranked: how likely this is a ranked match."""
    out = {}
    for mode, w in (("ranked", ranked), ("other", 1 - ranked)):
        f = FIT[mode]; alone = CUTS.index((1,) * 5)
        for (x, a), (y, b) in itertools.product(enumerate(SHAPE), repeat=2):
            p = (1 - f["alone"]) * f["pairs"].get("|".join(sorted((a, b))), 0) / (1 if a == b else 2) / SAME[a] / SAME[b] + (f["alone"] if x == y == alone else 0)
            out[x, y] = out.get((x, y), 0) + w * p
    return out


def age(hours):
    return sum(hours >= x for x in (.25, .67, 3, 12))


def stack(m):
    """How many queued together with this player, himself counted; None = the source does not tell (OpenDota often has nothing, or a ten)."""
    n = m.get("party_size"); return n if n and n < 6 else None


def habit(rows, now):
    """How much more likely than usual this player is now in a party of n (1 = alone) at place k of it, from the last eight games: {(n, k): times}."""
    rows = [m for m in rows or [] if stack(m) and m["start_time"] < now][:8]
    if not rows: return dict.fromkeys(((n, k) for n in range(1, 6) for k in range(n)), 1)
    m, old = rows[0], [stack(r) > 1 for r in rows[1:]]; was, ago = min(stack(m), 4), (now - m["start_time"] - m["duration"]) / 3600; key = f"{was},{age(ago)}"
    if len(old) > 1: q = sum(old) / len(old); key += f",{0 if not q else 1 if q < .5 else 2 if q < 1 else 3}"
    size = FIT["habit"][key] + FIT["habit"][key][3:]; out = {}
    for n, k in ((n, k) for n in range(1, 6) for k in range(n)):
        stay = FIT["stay"][f"{was},{min(n, 4)},{int(ago < .67)}"] * n if was > 1 < n and m.get("party_at") is not None else None      # friends queue again in the same order
        out[n, k] = size[n - 1] * (1 if stay is None else stay if k == min(m["party_at"], n - 1) else (n - stay) / (n - 1))
    return out


def common(a, b, now):
    """Games of two public histories on one side: (how many in one party, when the last of them was). None = there are some, but the source does not tell the parties.
    Three games on one side are a party even then: 84 pairs of 84; one or two: 1 of 5."""
    b = {m["match_id"]: m for m in b}; sure, dark = [], []
    for m in a:
        o = b.get(m["match_id"])
        if not o or m["start_time"] >= now or (m["player_slot"] < 128) != (o["player_slot"] < 128): continue
        x, y = stack(m), stack(o)
        if "party" in m and "party" in o: one = m["party"] is not None and m["party"] == o["party"]
        else: one = False if 1 in (x, y) else None if None in (x, y) else x == y and abs(m["player_slot"] - o["player_slot"]) < x      # OpenDota: only how many; a party sits side by side
        if one or one is None: (sure if one else dark).append(m["start_time"])
    got = sure + dark if len(dark) > 2 else sure
    return (len(got), max(got)) if got else (None if dark else 0, 0)


def beside(rows, pid, now):
    """The same from one public history, when the other one is hidden or not here: (his games in one party with pid, when the last of them was)."""
    got = [m["start_time"] for m in rows or [] if pid in m.get("with", ()) and m["start_time"] < now]; return len(got), max(got, default=0)


def met(mine, a, b, now):
    """The same from my own matches, where Dota shows the parties of all ten after the end: (in one party, when, on one side without a party)."""
    n = last = no = 0
    for t, who, party in mine:
        if t < now and a in who and b in who:
            i, j = who.index(a), who.index(b)
            if i // 5 != j // 5: continue
            if party[i] is not None and party[i] == party[j]: n += 1; last = max(last, t)
            else: no += 1
    return n, last, no


def alike(a, b):
    if set(re.findall(r"\w{4,}", (a or "").lower())) & set(re.findall(r"\w{4,}", (b or "").lower())): return 25
    a, b = (re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", x or "").lower()) for x in (a, b))
    r = difflib.SequenceMatcher(None, a, b).ratio() if min(len(a), len(b)) > 2 else 0
    return 25 if r > .75 or len(os.path.commonprefix([a, b])) > 3 else 3 if r >= .6 else 1


def gap(a, b):
    stars = lambda r: r // 10 * 5 + r % 10
    d = abs(stars(a) - stars(b)) if a and b else 5
    return .65 if d < 2 else .77 if d < 4 else 1.16 if d < 7 else 1.75 if d < 11 else 2.3


def guess(ids, heroes, info, mine=(), own=None, ranked=.6, now=None):
    """ids: ten players, Radiant first, in the order of their places, None = not known. info(pid) -> {"rows", "rank", "name", "guild"}; rows only of an open history. mine: my own matches as met() reads them.
    own: my party as Dota names it, me first, [me] = alone, None = not known. -> [{"at": places, "p": odds, "why": (reason, ...)}], p = 1 only for my own."""
    now = now or time.time(); d = [info(p) if p else {} for p in ids]; fit = [[1.0] * 16, [1.0] * 16]; why = {}
    side = ids.index(own[0]) // 5 if own and own[0] in ids else None; my = [i for i, p in enumerate(ids) if p and i // 5 == side and p in own]      # in a lobby of friends a party can stand on both sides
    if None in ids and len(my) < len(set(own or ())): side = None      # a friend's place is not known yet: nothing follows from the places around me
    for t in (0, 1):
        five = range(5 * t, 5 * t + 5); role = [k for k, _ in picks([heroes[i] for i in five])] if all(heroes[i] for i in five) else None
        hab = [habit(d[i].get("rows"), now) for i in five]; pair = {}
        for i, j in itertools.combinations(five, 2):
            a, b, f = d[i], d[j], 1.0
            if ids[i] and ids[j]:
                n, last = common(a["rows"], b["rows"], now) if a.get("rows") and b.get("rows") else (None, 0); m, mlast, no = met(mine, ids[i], ids[j], now)
                if not n: n, last = max((n, last), beside(a.get("rows"), ids[j], now), beside(b.get("rows"), ids[i], now), key=lambda x: x[0] or 0)
                f *= 200 if n or m else .04 if n == 0 and min(len(a["rows"]), len(b["rows"])) > 9 else .3 if no else 1
                if n or m: why[i, j] = ("games", max(n or 0, m), max(last, mlast))
                if a.get("guild") and a["guild"] == b.get("guild"): f *= 300; why.setdefault((i, j), ("guild",))
                if j == i + 1:
                    x = alike(a.get("name"), b.get("name")); f *= x * gap(a.get("rank"), b.get("rank"))
                    if x > 3: why.setdefault((i, j), ("names",))
            if j == i + 1 and role: f *= FIT["roles"]["".join(map(str, sorted((role[i % 5], role[j % 5]))))]
            pair[i % 5, j % 5] = f
        for c, at in enumerate(AT):
            if side == t and any((at[i % 5][0] == at[my[0] % 5][0]) != (i in my) for i in five): fit[t][c] = 0.0; continue
            fit[t][c] = math.prod(h[n, k] for h, (_, n, k) in zip(hab, at)) * math.prod(f for (i, j), f in pair.items() if at[i][0] == at[j][0])
    odds = {k: w * fit[0][k[0]] * fit[1][k[1]] for k, w in prior(ranked).items()}; z = sum(odds.values()); out = [{"at": my, "p": 1, "why": ("dota",)}] if len(my) > 1 else []
    if not z: return out                             # my party does not sit side by side: never seen, and then nothing else holds either
    for t in (0, 1):
        q = [0.0] * 16; busy = {i % 5 for i in my if i // 5 == t and len(my) > 1}
        for k, w in odds.items(): q[k[t]] += w / z
        found = sorted(((sum(w for w, at in zip(q, AT) if at[i][0] == at[j][0]), j - i, i, j) for i, j in itertools.combinations(range(5), 2)), key=lambda x: (-x[1], -x[0]))
        for p, _, i, j in found:                     # the longest row of neighbours that holds, then the rest
            if p < SHOW or busy & set(range(i, j + 1)): continue
            busy |= set(range(i, j + 1)); at = list(range(5 * t + i, 5 * t + j + 1)); r = [why[x] for x in itertools.combinations(at, 2) if x in why]
            fresh = any((h := [m for m in d[x].get("rows") or [] if m["start_time"] < now][:1]) and (stack(h[0]) or 1) > 1 and now - h[0]["start_time"] - h[0]["duration"] < 2400 for x in at)
            out.append({"at": at, "p": min(p, .99), "why": max((x for x in r if x[0] == "games"), key=lambda x: x[1], default=None) or (r[0] if r else ("fresh",) if fresh else ("places",))})
    return out


def check(ids, found, m):
    """The guesses for a match against its real parties once it is over. order: the places in the draft were those of the match (all of this stands on it)."""
    ten = sorted(m["players"], key=lambda p: p["player_slot"]); real = [p.get("party_id") for p in ten]; mine = {i for g in found if g["p"] == 1 for i in g["at"]}; mates = {real[i] for i in mine}
    shown = [g["at"] for g in found if g["p"] < 1]; right = sum(real[at[0]] is not None and all(real[i] == real[at[0]] for i in at) for at in shown) if len(ten) == 10 else 0
    return {"shown": len(shown), "right": right, "real": len({x for x in real if x is not None and x not in mates and real.count(x) > 1}), "order": all(a == p.get("account_id") for a, p in zip(ids, ten) if a and p.get("account_id"))}
