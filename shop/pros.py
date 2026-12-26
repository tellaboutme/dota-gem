"""Build source: what professionals really bought on this hero in this role, from the purchase logs of pro matches (OpenDota's public SQL page).
One request per hero, kept for a week. The result has the shape of a D2PT build, plus "pro_games": whole builds of single games with the player's name."""
import collections, json, os, statistics, time
import answers, stratz

DAYS, MIN_GAMES, TTL = 60, 10, 7 * 86400
SQL = """select m.start_time t, m.duration d, ((p.player_slot<128)=m.radiant_win) w, p.lane_role lane, p.kills k, p.deaths de, p.assists a,
array_to_json(p.purchase_log) buys, p.ability_upgrades_arr skills, n.name,
(select count(*) from player_matches q where q.match_id=p.match_id and (q.player_slot<128)=(p.player_slot<128) and q.gold_per_min>p.gold_per_min) gr
from player_matches p join matches m using(match_id) left join notable_players n on n.account_id=p.account_id
where p.hero_id={} and m.start_time>{} and p.purchase_log is not null order by m.start_time desc limit 150"""


def fetch(hero_id: int) -> list:
    return answers.ask(SQL.format(int(hero_id), int(time.time()) - DAYS * 86400))


def position(r: dict) -> int:
    """The two poorest of a team are its supports; the lane tells which one, and the same for the three cores."""
    lane = r.get("lane")
    if (r.get("gr") or 0) >= 3:
        return 5 if lane == 1 else 4
    return {1: 1, 2: 2, 3: 3}.get(lane, 1)


def bought(r: dict, c) -> dict:
    """{item id: minute of the first purchase}, real items only."""
    out = {}
    for x in r["buys"] or []:
        iid = (c.items.get(x["key"]) or {}).get("id")
        if iid and iid not in out and stratz.real(x["key"], c):
            out[iid] = max(0, x["time"]) / 60
    return out


def game(r: dict, c, parts) -> dict:
    """One whole build, without the parts that went into bigger items of the same game."""
    b = bought(r, c); used = set().union(*(parts(i) for i in b)) if b else set()
    return {"name": r.get("name") or "", "won": int(bool(r["w"])), "min": round(r["d"] / 60), "kda": [r["k"], r["de"], r["a"]],
            "items": [[i, round(t)] for i, t in sorted(b.items(), key=lambda x: x[1]) if i not in used][:11]}


def convert(rows: list, pos: int, c, hero: str, parts) -> dict | None:
    g = [r for r in rows if position(r) == pos]; n = len(g)
    if n < MIN_GAMES:
        return None
    seen = collections.defaultdict(list)
    for r in g:
        for i, t in bought(r, c).items():
            seen[i].append((t, bool(r["w"])))
    items = [{"raw_item_id": i, "count": len(x), "win_rate": sum(w for _, w in x) / len(x), "pr": len(x) / n, "avg_minute": statistics.median(t for t, _ in x)} for i, x in seen.items()]
    core = [i for i in items if i["pr"] >= .4]
    core += sorted((i for i in items if i not in core and i["avg_minute"] >= 20 and i["pr"] >= .2), key=lambda i: -i["pr"])[:max(0, 8 - len(core))]
    core, items = stratz.one_boots(core, items, c)
    wins = sum(bool(r["w"]) for r in g)

    bags = []
    for r in g:
        bag, gold = [], 600
        for x in r["buys"] or []:
            it = c.items.get(x["key"]) or {}; cost = it.get("cost") or 0
            if x["time"] <= 0 and it.get("id") and cost and cost <= gold and x["key"] != "ward_dispenser":
                bag.append(it["id"]); gold -= cost
        if bag: bags.append(tuple(sorted(bag)))
    same = lambda a, b: sum((collections.Counter(a) & collections.Counter(b)).values()) / max(len(a), len(b), 1)
    middle = lambda xs, like: max(xs, key=lambda x: sum(like(x, y) for y in xs)) if xs else []          # the real game closest to all the others
    start = middle(bags, same)
    talent = lambda a: (c.ability_key.get(a) or "special_bonus").startswith("special_bonus")
    seqs = [tuple(a for a in r["skills"] or [] if not talent(a))[:10] for r in g]
    seq = middle([s for s in seqs if len(s) == 10], lambda a, b: sum(x == y for x, y in zip(a, b)))

    picks = {}
    for r in g:
        for a in (r["skills"] or [])[:18]:       # later points take the other side as well
            if talent(a):
                x = picks.setdefault(c.ability_key.get(a), [a, 0, 0]); x[1] += 1; x[2] += bool(r["w"])
    best = sorted(g, key=lambda r: (bool(r["w"]), bool(r.get("name")), r["t"]), reverse=True)[:3]
    st = {"count": n, "win_rate": wins / n}
    return {"num_matches": n, "num_wins": wins, "facet_id": None, "build_data": {
        "est": True, "least": [.08, 3], "core_items": core, "items_mid_late": [i for i in items if i["avg_minute"] >= 10],
        "starting_items_new": [[list(start), st]] if start else [], "talents": stratz.talents(picks, c, hero, 5),
        "abilities_new": [[list(seq), st]] if seq else [], "pro_games": [game(r, c, parts) for r in best]}}


def load(hero_id: int, folder: str, fresh: bool = False, ask: bool = True) -> tuple[list, float]:
    """Games of a hero from the saved file or the site. An old file is served as it is: the background loop (fresh=True) renews it.
    ask=False: never the site, which can take a minute."""
    p = os.path.join(folder, f"pros_{hero_id}.json")
    try:
        with open(p) as f: old = json.load(f)
        if not fresh or time.time() - old["fetched_at"] < TTL: return old["data"], old["fetched_at"]
    except (OSError, ValueError, KeyError, TypeError): pass
    if not ask: raise OSError("no saved games yet")
    new = {"fetched_at": time.time(), "data": fetch(hero_id)}
    answers.save(p, new); return new["data"], new["fetched_at"]
