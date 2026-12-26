#!/usr/bin/env python3
"""Bulk D2PT matchup + synergy matrices via the same PostgREST-style endpoints its Hero Grid Studio uses.

Instead of 325 per-hero requests this needs ~37 (one per position pair), all heroes per request:
  /api/db/stats_matchups?hero_id=in.(<all ids>)&position=eq.pos N&other_position=eq.pos M&select=...&limit=20000
  /api/db/stats_synergies?...  (same shape; unordered pairs i<j are enough, synergy is symmetric)
Polite by design: >=12 s between requests, <=14 requests per run (timer resumes), 12 h cache, stops on 429/403/5xx and honours
Retry-After (ban state shared with fetch.py in state.json). No spoofed verification headers: the endpoints answer without them.
Usage: bulk.py [--force] [--max N]
"""
import json, os, random, sys, time, urllib.error, urllib.request

HOME = os.path.expanduser("~/.local/share/d2pt-grids"); BULK = os.path.join(HOME, "bulk"); os.makedirs(BULK, exist_ok=True)
STATE = os.path.join(HOME, "state.json")
BASE = "https://dota2protracker.com/api/db/"
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
TTL = 12 * 3600
GAP = (12, 18)
MAX_RUN = 14
SEL = "hero_id,other_hero_id,matches,wins"

def log(m): print(time.strftime("%F %T"), m, flush=True)
def st():
    try: return json.load(open(STATE))
    except Exception: return {}
def save(s):
    with open(STATE + ".tmp", "w") as f: json.dump(s, f)
    os.replace(STATE + ".tmp", STATE)

def jobs():
    out = [(f"mu_{i}_{j}", "stats_matchups", f"pos {i}", f"pos {j}") for i in range(1, 6) for j in range(1, 6)]
    out += [(f"sy_{i}_{j}", "stats_synergies", f"pos {i}", f"pos {j}") for i in range(1, 6) for j in range(i + 1, 6)]   # i==j: two cores/supports never share a pos
    age = lambda j: os.path.getmtime(p) if os.path.exists(p := os.path.join(BULK, j[0] + ".json")) else 0
    return sorted(out, key=age)      # the oldest first: with one run a day (Windows, macOS) the first 14 were always stale again and the others never came

def hero_ids():
    return list(range(1, 200))      # unknown ids just return no rows; the filter is IN(...). A saved list would miss every new hero

def fetch(table, pos, opos, ids):
    q = (f"{BASE}{table}?hero_id=in.({','.join(map(str, ids))})&position=eq.{urllib.parse.quote(pos)}"
         f"&other_position=eq.{urllib.parse.quote(opos)}&select={SEL}&limit=20000")
    req = urllib.request.Request(q, headers={"User-Agent": UA, "Accept": "application/json", "Referer": "https://dota2protracker.com/meta-hero-grids"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())

import urllib.parse
def main():
    force = "--force" in sys.argv
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else MAX_RUN
    s = st()
    if time.time() < s.get("ban_until", 0):
        log(f"paused by ban for {int((s['ban_until'] - time.time()) / 60)} more min"); return 0
    ids = hero_ids(); n = 0; pending = 0
    for name, table, pos, opos in jobs():
        f = os.path.join(BULK, name + ".json")
        if not force and os.path.exists(f) and time.time() - os.path.getmtime(f) < TTL: continue
        pending += 1
        if n >= mx: continue
        s = st(); wait = s.get('last_req', 0) + random.uniform(*GAP) - time.time()
        if wait > 0: time.sleep(wait)          # spacing also holds across separate runs
        try:
            s = st(); s['last_req'] = time.time(); save(s)
            rows = fetch(table, pos, opos, ids)
            if not isinstance(rows, list) or len(rows) < 1000: raise ValueError(f"only {len(rows)} rows: the old file stays")      # about 7000 is normal; just after a patch there is next to nothing
            if len(rows) >= 20000: log(f"WARN {name}: hit the 20000 row limit, data truncated")
            slim = [[r["hero_id"], r["other_hero_id"], r["matches"], r["wins"]] for r in rows]
            json.dump(slim, open(f + ".tmp", "w"), separators=(",", ":")); os.replace(f + ".tmp", f)
            n += 1; pending -= 1; log(f"ok {name}: {len(slim)} rows ({n})")
        except urllib.error.HTTPError as e:
            ra = e.headers.get("Retry-After") if e.headers else None
            if e.code in (429, 403) or e.code >= 500:
                secs = max(int(ra) if ra and ra.isdigit() else 3600, 900)
                s["ban_until"] = time.time() + secs + random.uniform(30, 180); save(s)
                log(f"HTTP {e.code} on {name}: stopping, pause {secs // 60} min"); return 0
            log(f"HTTP {e.code} on {name}: {e.read()[:120]!r}")
        except ValueError as e: n += 1; log(f"error on {name}: {e}")
        except Exception as e:
            log(f"error on {name}: {e}: stopping"); return 0      # no network: the next run goes on from here
    log(f"run done: fetched {n}, still pending {pending}")
    return 0

sys.exit(main())
