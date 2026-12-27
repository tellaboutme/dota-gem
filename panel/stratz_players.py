"""All players of a match in ONE request to STRATZ (free personal token), in the same shape as OpenDota's answers.
OpenDota needs two requests per player and allows about 1000-3000 a day, shared with everything else on this computer."""
import http.client, json, os, threading, time, urllib.request
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

TOKEN = os.path.expanduser("~/.config/d2-overplus/stratz.token"); URL = "https://api.stratz.com/graphql"
PAGE = 100                 # STRATZ gives at most 100 matches at a time
MATCH = """id didRadiantWin startDateTime durationSeconds gameMode lobbyType all:players{partyId steamAccountId}
players(steamAccountId:$ID){playerSlot heroId kills deaths assists numLastHits goldPerMinute experiencePerMinute partyId position lane}"""      # "all" stands first: once their server has picked one player out of a match it forgets the other nine
MODE = {"ALL_PICK_RANKED": 22, "TURBO": 23, "EVENT": 19, "ALL_PICK": 1, "CAPTAINS_MODE": 2, "SINGLE_DRAFT": 4, "RANDOM_DRAFT": 3, "ALL_RANDOM": 5, "ABILITY_DRAFT": 18, "ALL_RANDOM_DEATH_MATCH": 20, "SOLO_MID": 21}
LOBBY = {"UNRANKED": 0, "PRACTICE": 1, "TOURNAMENT": 2, "COOP_VS_BOTS": 4, "TEAM_MATCH": 5, "SOLO_QUEUE": 6, "RANKED": 7, "SOLO_MID": 8, "BATTLE_CUP": 9, "EVENT": 12}
POS = {f"POSITION_{i}": i for i in range(1, 6)}


def ready() -> bool:
    return os.path.exists(TOKEN)


PACE, NEXT = threading.Lock(), [0.0]


def ask(query: str) -> dict:
    with PACE:                                       # their limit is 8 a second
        time.sleep(max(0, NEXT[0] - time.monotonic())); NEXT[0] = time.monotonic() + .15
    with open(TOKEN) as f:
        tok = f.read().strip()
    req = urllib.request.Request(URL, json.dumps({"query": query}).encode(), {"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": "STRATZ_API"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r: a = json.load(r)
    except http.client.HTTPException as e: raise OSError("STRATZ: " + repr(e)[:200])      # an answer cut off half-way: nobody above expects this kind
    if not a.get("data"):
        raise OSError("STRATZ: " + str(a.get("errors"))[:200])
    return a["data"]


def row(m: dict) -> dict | None:
    p = (m.get("players") or [None])[0]
    if not p or None in (m.get("didRadiantWin"), m.get("startDateTime"), m.get("durationSeconds")):
        return None
    pos = POS.get(p.get("position")); party = p.get("partyId"); size = 1 if party is None else max(2, sum(q.get("partyId") == party for q in m.get("all") or []))
    i = p["playerSlot"] - 123 * (p["playerSlot"] > 5); at = sum(q.get("partyId") == party for q in (m.get("all") or [])[:i]) if party is not None else 0      # which of his party he sits as: they come in the order of their places
    return {"match_id": m["id"], "player_slot": p["playerSlot"], "radiant_win": m["didRadiantWin"], "hero_id": p["heroId"], "start_time": m["startDateTime"], "duration": m["durationSeconds"],
            "kills": p["kills"], "deaths": p["deaths"], "assists": p["assists"], "party_size": size, "party": party, "party_at": at, "with": [q.get("steamAccountId") for q in m.get("all") or [] if party is not None and q.get("partyId") == party], "last_hits": p["numLastHits"], "gold_per_min": p["goldPerMinute"],
            "xp_per_min": p["experiencePerMinute"], "lane_role": {1: 1, 2: 2, 3: 3, 4: 3, 5: 1}.get(pos), "pos": pos, "game_mode": MODE.get(m["gameMode"], 0), "lobby_type": LOBBY.get(m["lobbyType"], 0)}


def fetch(pids: list[int], since: dict | None = None, days: int = 180, show=None) -> dict:
    """{pid: {"player": OpenDota-like profile, "matches": rows or [] for a hidden profile}}. since: {pid: time} for players whose older games are already here.
    One player a request, several at once, and show({pid: result so far}) after each answer: eight players in shared requests all waited for the slowest one, 12.7 s (2026-12-27). "more": older games are still to come."""
    old = int(time.time()) - days * 86400; since = since or {}; out = {}
    def part(p, s):
        q = f"{{p{p}s{s}:player(steamAccountId:{p}){{steamAccount{{name isAnonymous seasonRank guild{{guildId}}}} matches(request:{{take:{PAGE},skip:{s},startDateTime:{int(since.get(p, old))}}}){{{MATCH.replace('$ID', str(p))}}}}}}}"
        try: return ask(q)
        except (OSError, ValueError) as e: return e
    with ThreadPoolExecutor(8) as pool:
        run = {pool.submit(part, int(p), 0): (int(p), 0) for p in pids}
        while run:
            fresh = {}
            for f in wait(run, return_when=FIRST_COMPLETED)[0]:
                p, s = run.pop(f); d = f.result()
                o = out.setdefault(p, {"player": None, "matches": [], "hidden": False}); x = (d.get(f"p{p}s{s}") if isinstance(d, dict) else None) or {}; a = x.get("steamAccount") or {}; ms = x.get("matches") or []
                if a: o.update(player={"profile": {"account_id": p, "personaname": a.get("name")}, "rank_tier": a.get("seasonRank")}, hidden=bool(a.get("isAnonymous")), guild=(a.get("guild") or {}).get("guildId") or 0)
                o["matches"] += [r for r in map(row, ms) if r]; o["more"] = False; fresh[p] = o
                if x.get("matches") is None: o["failed"] = o.get("failed") or repr(d if isinstance(d, Exception) else "no list")[:200]          # their database gave up on this player: that is not a hidden profile
                if len(ms) == PAGE and s < 500: run[pool.submit(part, p, s + PAGE)] = p, s + PAGE; o["more"] = True
            if run and show: show(fresh)
    return out


def peers(pid: int, days: int = 180) -> tuple[list, list]:
    """Who this player was in a party with, in the shape of OpenDota's /peers, and who sat where in each of the games: [start, ten accounts, their parties]."""
    old = int(time.time()) - days * 86400; got = {}; seats = []
    for s in range(0, 600, PAGE):
        ms = (ask(f"{{player(steamAccountId:{int(pid)}){{matches(request:{{take:{PAGE},skip:{s},startDateTime:{old}}}){{didRadiantWin startDateTime players{{steamAccountId playerSlot isRadiant partyId steamAccount{{name}}}}}}}}}}").get("player") or {}).get("matches")
        if ms is None: raise OSError("STRATZ: no list")
        for m in ms:
            me = next((p for p in m["players"] if p["steamAccountId"] == pid), None); ten = sorted(m["players"], key=lambda p: p["playerSlot"])
            if len(ten) == 10 and m["startDateTime"]: seats.append([m["startDateTime"], [p["steamAccountId"] for p in ten], [p["partyId"] for p in ten]])
            for p in m["players"] if me and me["partyId"] is not None else ():
                if p is me or not p["steamAccountId"] or p["partyId"] != me["partyId"]: continue
                o = got.setdefault(p["steamAccountId"], {"account_id": p["steamAccountId"], "personaname": (p.get("steamAccount") or {}).get("name"), "with_games": 0, "with_win": 0})
                o["with_games"] += 1; o["with_win"] += m["didRadiantWin"] == me["isRadiant"]
        if len(ms) < PAGE: break
    return sorted(got.values(), key=lambda p: -p["with_games"]), seats


def match(mid: int) -> dict | None:
    """One finished match in OpenDota's shape."""
    m = ask(f"""{{match(id:{int(mid)}){{id didRadiantWin startDateTime durationSeconds gameMode lobbyType radiantKills direKills players{{steamAccountId playerSlot heroId kills deaths assists numLastHits
goldPerMinute experiencePerMinute partyId position networth level heroDamage item0Id item1Id item2Id item3Id item4Id item5Id neutral0Id steamAccount{{name seasonRank isAnonymous}}}}}}}}""").get("match")
    if not m or len(m.get("players") or []) != 10 or m.get("didRadiantWin") is None:
        return None
    out = {"match_id": m["id"], "radiant_win": m["didRadiantWin"], "start_time": m["startDateTime"], "duration": m["durationSeconds"], "version": None, "from": "stratz", "game_mode": MODE.get(m["gameMode"], 0), "lobby_type": LOBBY.get(m["lobbyType"], 0), "players": []}
    if m.get("radiantKills") and m.get("direKills"): out["radiant_score"], out["dire_score"] = sum(m["radiantKills"]), sum(m["direKills"])
    for p in m["players"]:
        a = p.get("steamAccount") or {}
        out["players"].append({**row({**m, "players": [p], "all": m["players"]}), "account_id": p["steamAccountId"], "personaname": a.get("name"), "rank_tier": a.get("seasonRank"), "party_id": p.get("partyId"), "net_worth": p.get("networth"), "level": p.get("level"), "hero_damage": p.get("heroDamage"),
                               **{f"item_{i}": p.get(f"item{i}Id") or 0 for i in range(6)}, "item_neutral": p.get("neutral0Id") or 0})
    return out
