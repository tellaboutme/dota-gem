"""Second build source: STRATZ public API (free personal token), per position and rank bracket.
Rows are turned into the same `build_data` shape D2PT serves, so the rest of the shop does not care where a build came from.
Differences the caller must know: items are independent purchase rates (not one "most played build"), the skill order is
rebuilt from the levels at which each skill is first taken and maxed."""
import json, os, re, time, urllib.error, urllib.request

TOKEN = os.path.expanduser("~/.config/d2-overplus/stratz.token")
URL = "https://api.stratz.com/graphql"
BRACKETS = ("HERALD_GUARDIAN", "CRUSADER_ARCHON", "LEGEND_ANCIENT", "DIVINE_IMMORTAL")
TOP = 3                     # index of the bracket used when it only stands in for D2PT
MIN_MATCHES = 200
QUERY = """query($h:Short!,$p:[MatchPlayerPositionType],$b:[RankBracketBasicEnum]){heroStats{
full:itemFullPurchase(heroId:$h,positionIds:$p,bracketBasicIds:$b,matchLimit:0){itemId instance time matchCount winCount}
start:itemStartingPurchase(heroId:$h,positionIds:$p,bracketBasicIds:$b){itemId instance matchCount winCount}
boot:itemBootPurchase(heroId:$h,positionIds:$p,bracketBasicIds:$b){itemId timeAverage matchCount winCount}
mn:abilityMinLevel(heroId:$h,positionIds:$p,bracketBasicIds:$b){abilityId level matchCount winCount}
mx:abilityMaxLevel(heroId:$h,positionIds:$p,bracketBasicIds:$b){abilityId level matchCount}}}"""


def ready() -> bool:
    return os.path.exists(TOKEN)


def ask(query: str, variables: dict | None = None) -> dict:
    """The heroStats part of an answer; three tries for the per-second limit."""
    with open(TOKEN) as f:
        token = f.read().strip()
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 {"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "STRATZ_API"})
    for n in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == 2:
                raise
            time.sleep(1.5 * (n + 1))
    stats = (d.get("data") or {}).get("heroStats")
    if d.get("errors") or not stats:
        raise ValueError("STRATZ: " + json.dumps(d.get("errors"))[:200])
    return stats


def fetch(hero_id: int, pos: int, bracket: int) -> dict:
    return ask(QUERY, {"h": hero_id, "p": [f"POSITION_{pos}"], "b": [BRACKETS[bracket]]})


def skills(mn: list, mx: list, names: dict, n: int = 10) -> list[int]:
    """First 10 skill points: every skill's first point at its usual level, the rest by which skill is maxed first."""
    first, last = {}, {}
    for rows, out in ((mn, first), (mx, last)):
        for r in rows:
            if not names.get(r["abilityId"], "special_bonus").startswith("special_bonus"):
                out.setdefault(r["abilityId"], {}); out[r["abilityId"]][r["level"]] = out[r["abilityId"]].get(r["level"], 0) + r["matchCount"]
    top = max((sum(v.values()) for v in first.values()), default=0)
    first = {a: v for a, v in first.items() if sum(v.values()) > top * .3}
    if not 4 <= len(first) <= 5:            # Invoker-like heroes do not follow the usual rules: show nothing rather than a guess
        return []
    mode = {a: max(v, key=v.get) for a, v in first.items()}
    mean = {a: sum(l * c for l, c in v.items()) / sum(v.values()) for a, v in last.items()}
    ult = {a for a, l in mode.items() if l >= 6}
    pts, seq = dict.fromkeys(mode, 0), []
    for lvl in range(1, n + 1):
        ok = [a for a in mode if pts[a] < (lvl // 6 if a in ult else min(4, (lvl + 1) // 2))]
        due = [a for a in ok if not pts[a] and mode[a] <= lvl]
        early = [a for a in ok if pts[a]] or ok
        if not ok:
            break
        a = max(due, key=lambda x: sum(first[x].values()) - 1e6 * mode[x]) if due else min(early, key=lambda x: mean.get(x, 99))
        pts[a] += 1; seq.append(a)
    return seq


def talents(picks: dict, c, hero: str, least: int = 30) -> list:
    """{talent name: [ability id, taken, won]} -> D2PT-like rows, one per level."""
    tal, names = [], [t["name"] for t in (c.hero_abilities.get(hero) or {}).get("talents", [])]
    for i in range(0, min(8, len(names) - 1), 2):
        right, left = (picks.get(names[i + k], [0, 0, 0]) for k in (0, 1))
        both = left[1] + right[1]
        if both >= least:
            side = lambda x: {"ability_id": x[0], "pick_rate": x[1] / both, "win_rate": x[2] / x[1] if x[1] else 0}
            tal.append({"lvl": 10 + 5 * (i // 2), "left": side(left), "right": side(right)})
    return tal


def real(key: str | None, c) -> bool:
    """A finished item worth naming: no recipes, no small parts, one Dagon and not five."""
    it = c.items.get(key) or {}; cost = it.get("cost") or 0
    return cost >= 400 and bool(it.get("created") or cost >= 1400 or key == "bottle") and not key.startswith("recipe") and (
        not re.search(r"_\d$", key) or key == "ultimate_scepter_2")


def one_boots(core: list, items: list, c) -> tuple[list, list]:
    """Rates of single items make two kinds of boots "core" at once (Techies: Tranquil 51%, Arcane 44%), nobody buys both: the most common
    one stays on the path, another one only when it is a real choice."""
    boots = sorted((i for i in items if c.item_key.get(i["raw_item_id"]) in BOOTS), key=lambda i: -i["pr"])
    core = [i for i in core if i not in boots] + [i for i in boots[:1] if i in core or i["pr"] >= .2]
    return core, [i for i in items if i not in boots[1:] or i["pr"] >= .2]


def convert(st: dict, c, hero: str) -> dict | None:
    """STRATZ rows -> a D2PT-like row, or None when there are too few matches."""
    firsts = {}
    for r in st["mn"]:
        firsts[r["abilityId"]] = firsts.get(r["abilityId"], 0) + r["matchCount"]
    most = sorted(firsts, key=firsts.get, reverse=True)[:3]        # everybody has three skills; the first one can be two merged by STRATZ (Beastmaster, Tiny) and count every game twice
    total = firsts[most[-1]] if most else 0
    if total < MIN_MATCHES:
        return None
    wins = sum(r["winCount"] for r in st["mn"] if r["abilityId"] == most[-1])

    agg = {}
    for r in st["full"]:
        if r["instance"] == 0:
            a = agg.setdefault(r["itemId"], [0, 0, 0]); a[0] += r["matchCount"]; a[1] += r["winCount"]; a[2] += r["time"] * r["matchCount"]
    for r in st["boot"]:
        agg[r["itemId"]] = [r["matchCount"], r["winCount"], r["timeAverage"] / 60 * r["matchCount"]]
    items = []
    for iid, (n, w, t) in agg.items():
        if n and real(c.item_key.get(iid), c):
            items.append({"raw_item_id": iid, "count": n, "win_rate": w / n, "pr": min(1.0, n / total), "avg_minute": t / n})
    core = [i for i in items if i["pr"] >= CORE]
    more = sorted((i for i in items if i not in core and i["avg_minute"] >= 20 and i["pr"] >= .12), key=lambda i: -i["pr"])
    core += more[:max(0, 8 - len(core))]           # a late item reaches fewer games, but is still part of the usual path
    core, items = one_boots(core, items, c)
    sit = [i for i in items if i["pr"] >= (.01 if i["avg_minute"] >= 10 else .1)]      # early on everybody buys small things: only the common ones

    cnt = {}
    for r in st["start"]:
        iid = c.items["ward_observer"]["id"] if c.item_key.get(r["itemId"]) == "ward_dispenser" else r["itemId"]        # the game's name for both kinds of wards in one slot, not a thing to buy
        a = cnt.setdefault((iid, r["instance"]), [0, 0]); a[0] += r["matchCount"]; a[1] += r["winCount"]
    bag, gold = [], 600
    for (iid, _k), (n, w) in sorted(cnt.items(), key=lambda kv: -kv[1][0]):
        cost = c.item(iid).get("cost") or 0
        if n >= total * .2 and cost <= gold and len(bag) < 9:
            bag.append(iid); gold -= cost
    starts = [[sorted(bag), {"count": total, "win_rate": wins / total}]] if bag else []

    picks = {}
    for r in st["mn"]:
        if r["level"] <= 25:                # from level 27 on people take the other side as well
            a = picks.setdefault(c.ability_key.get(r["abilityId"]), [r["abilityId"], 0, 0]); a[1] += r["matchCount"]; a[2] += r["winCount"]
    tal = talents(picks, c, hero)
    seq = skills(st["mn"], st["mx"], c.ability_key)
    return {"num_matches": total, "num_wins": wins, "facet_id": None, "build_data": {
        "est": True, "core_items": core, "items_mid_late": sit, "starting_items_new": starts, "talents": tal,
        "abilities_new": [[seq, {"count": total, "win_rate": wins / total}]] if seq else []}}


BOOTS = ("power_treads", "phase_boots", "arcane_boots", "tranquil_boots")
CORE = .35                  # independent purchase rates run lower than inside one fixed build
