#!/usr/bin/env python3
"""Fetch D2PT matchup/synergy payloads for every (hero, position) in the role tier list.

Cache: ~/.local/share/d2pt-grids/db/<hero>_<pos>.json (TTL 3 d). Polite: 6-8 s spacing, stops on 429/403 and
records ban_until (no requests until then). Priority: S/A tiers first so a partial run is already useful.
Usage: fetch.py [--limit N]   (run from a timer; safe to re-run, only stale entries are fetched)
"""
import json, os, random, sys, time, urllib.error, urllib.parse, urllib.request

HOME = os.path.expanduser("~/.local/share/d2pt-grids")
DB = os.path.join(HOME, "db"); os.makedirs(DB, exist_ok=True)
STATE = os.path.join(HOME, "state.json")
TTL = 3 * 86400
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
HEROES = json.load(open(os.path.expanduser("~/.local/share/d2pt-shop/constants/heroes.json")))
NAME = {h["id"]: h["localized_name"] for h in HEROES.values()}
POSN = ["CARRY", "MID", "OFFLANE", "SUPPORT", "HARD SUPPORT"]
TIERS = ["S", "A", "B", "C"]

def log(m): print(time.strftime("%F %T"), m, flush=True)
def st():
    try: return json.load(open(STATE))
    except Exception: return {}
def save(s):
    with open(STATE + ".tmp", "w") as f: json.dump(s, f)
    os.replace(STATE + ".tmp", STATE)

def targets():
    """[(prio, hero_id, pos)] from the role tier list preset (cached by sync.py's fetch or fresh)."""
    p = os.path.join(HOME, "tiers.json")
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 86400:
        raw = urllib.request.urlopen(urllib.request.Request(
            "https://dota2protracker.com/meta-hero-grids/sync/preset/role-tier-list.json", headers={"User-Agent": UA}), timeout=30).read()
        open(p, "wb").write(raw)
    d = json.load(open(p)); out = []
    for c in d["configs"][2:]:               # per-position tier lists
        pos = POSN.index(c["config_name"].split("·")[1].replace("Tier List", "").strip().upper()) + 1
        for ti, cat in enumerate(c["categories"]):
            out += [(ti, h, pos) for h in cat["hero_ids"]]
    return sorted(out)

def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**9
    s = st()
    if time.time() < s.get("ban_until", 0):
        log(f"banned for {int((s['ban_until']-time.time())/60)} more min"); return 0
    n = 0
    for _, hid, pos in targets():
        f = os.path.join(DB, f"{hid}_{pos}.json")
        if os.path.exists(f) and time.time() - os.path.getmtime(f) < TTL: continue
        if n >= limit: break
        name = NAME[hid]
        url = f"https://dota2protracker.com/hero/{urllib.parse.quote(name)}/api/matchup-payload?heroId={hid}&position=pos+{pos}"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                     "Referer": f"https://dota2protracker.com/hero/{urllib.parse.quote(name)}"})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            assert "matchups" in d and "synergies" in d
            slim = {"matchups": [[m["other_hero_id"], int(m["other_position"][-1]), m["matches"], m["wins"]] for m in d["matchups"]],
                    "synergies": [[m["other_hero_id"], int(m["other_position"][-1]), m["matches"], m["wins"]] for m in d["synergies"]]}
            json.dump(slim, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
            n += 1; log(f"ok {name} pos{pos} ({n})")
        except urllib.error.HTTPError as e:
            ra = e.headers.get("Retry-After") if e.headers else None
            secs = max(int(ra) if ra and ra.isdigit() else 3600, 900)
            if e.code in (429, 403):
                s["ban_until"] = time.time() + secs + random.uniform(30, 180); save(s)
                log(f"HTTP {e.code}: pausing {secs//60} min"); return 0
            log(f"HTTP {e.code} for {name} pos{pos}")
        except Exception as e:
            log(f"error {name} pos{pos}: {e}")
        time.sleep(random.uniform(20, 32))   # D2PT/Cloudflare bans ~13 requests in a burst (got 403 at 13 with 8 s spacing)
    log(f"done, fetched {n}")
    return 0

sys.exit(main())
