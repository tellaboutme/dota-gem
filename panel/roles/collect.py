"""Collects replay-parsed ranked matches (lanes known) to fit and check the role model."""
import json, os, sys, time, urllib.error, urllib.request
API = "https://api.opendota.com/api"
OUT = os.path.expanduser("~/.local/share/d2-overplus/role_sample.jsonl")
def g(p):
    for _ in range(3):
        time.sleep(1.3)
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(API + p, headers={"User-Agent": "curl/8"}), timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(65)
    raise OSError("rate limited")
want = int(sys.argv[1])
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data import my_id
from roles_model import sample_row
have = {json.loads(l)["id"] for l in open(OUT)} if os.path.exists(OUT) else set()
old = [p["account_id"] for l in (open(OUT) if os.path.exists(OUT) else []) for p in json.loads(l)["p"] if p.get("account_id")]
queue, seen, n = [my_id()] + old, set(), 0
# snowball from my own ranked matches: same bracket and patch as the games the panel shows
with open(OUT, "a") as f:
    while queue and n < want:
        pid = queue.pop(0)
        if pid in seen: continue
        seen.add(pid)
        try: rows = g(f"/players/{pid}/matches?date=45&lobby_type=7&game_mode=22&project=lane_role&project=duration&project=start_time")
        except Exception as e: print(e, flush=True); continue
        ids = [r["match_id"] for r in rows if r.get("lane_role") and r["duration"] > 1200 and r["match_id"] not in have][:12]
        for mid in ids:
            if n >= want: break
            try: m = g(f"/matches/{mid}")
            except Exception as e: print(e, flush=True); time.sleep(5); continue
            have.add(mid)
            queue += [p["account_id"] for p in m["players"] if p.get("account_id") and p["account_id"] not in seen]
            row = sample_row(m)
            if row: f.write(json.dumps(row) + "\n"); f.flush(); n += 1
print("collected", n, "players asked", len(seen))
