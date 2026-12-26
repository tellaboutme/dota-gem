#!/usr/bin/env python3
"""Draft assistant: ranks heroes for your position given allies/enemies/bans from the D2PT matchup DB.

Serves http://127.0.0.1:27130/ (UI + /api/rank) and receives Dota GSI posts on the same port (draft section).
Score = hero-position winrate + shrunk delta vs each enemy + shrunk delta with each ally.
"""
import glob, json, os, re, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = os.path.expanduser("~/.local/share/d2pt-grids"); DB = os.path.join(HOME, "db")
HEROES = json.load(open(os.path.expanduser("~/.local/share/d2pt-shop/constants/heroes.json")))
BYID = {h["id"]: h for h in HEROES.values()}
BYNPC = {h["name"]: h["id"] for h in HEROES.values()}
K = 150.0          # shrinkage: a delta backed by K matches counts half
PORT = 27130
POSN = {1: "Carry", 2: "Mid", 3: "Offlane", 4: "Support", 5: "Hard Support"}

class Data:
    def __init__(self): self.mt = 0; self.d = {}
    def load(self):
        files = glob.glob(os.path.join(DB, "*.json")); stamp = max((os.path.getmtime(f) for f in files), default=0)
        if stamp == self.mt and self.d: return self.d
        d = {}
        for f in files:
            hid, pos = map(int, os.path.basename(f)[:-5].split("_"))
            j = json.load(open(f))
            def agg(rows):
                a = {}
                for o, op, m, w in rows:
                    x = a.setdefault(o, [0, 0, {}]); x[0] += m; x[1] += w
                    y = x[2].setdefault(op, [0, 0]); y[0] += m; y[1] += w
                return a
            ma, sa = agg(j["matchups"]), agg(j["synergies"])
            tm = sum(v[0] for v in ma.values()); tw = sum(v[1] for v in ma.values())
            d[(hid, pos)] = {"base": tw / tm if tm else 0.5, "n": tm, "vs": ma, "with": sa}
        self.d, self.mt = d, stamp
        return d
DATA = Data()

def delta(entry, kind, other, opos=None, skip=None):
    """skip: a partner cannot play MY position, so drop those rows from an ally's synergy."""
    r = entry[kind].get(other)
    if not r: return 0.0, 0
    if opos and opos in r[2]: m, w = r[2][opos]
    elif skip and kind == "with":
        m = sum(v[0] for k, v in r[2].items() if k != skip); w = sum(v[1] for k, v in r[2].items() if k != skip)
    else: m, w = r[0], r[1]
    if m <= 0: return 0.0, 0
    return max(-0.06, min(0.06, (w / m - entry["base"]) * m / (m + K))), m

def rank(pos, allies, enemies, banned, limit=40):
    """allies/enemies: [(hero_id, pos|None)]."""
    d = DATA.load(); taken = {h for h, _ in allies + enemies} | set(banned); out = []
    for (hid, p), e in d.items():
        if p != pos or hid in taken: continue
        vs = [(o, delta(e, "vs", o, op)) for o, op in enemies]
        wi = [(o, delta(e, "with", o, op, pos)) for o, op in allies if o != hid]
        score = e["base"] + sum(x[0] for _, x in vs) + sum(x[0] for _, x in wi)
        out.append({"id": hid, "tier": TIERS.get((hid, p), "–"), "name": BYID[hid]["localized_name"], "score": round(score * 100, 2), "base": round(e["base"] * 100, 2),
                    "games": e["n"] // 5,
                    "vs": [{"id": o, "d": round(x[0] * 100, 2), "m": x[1]} for o, x in vs],
                    "with": [{"id": o, "d": round(x[0] * 100, 2), "m": x[1]} for o, x in wi]})
    out.sort(key=lambda r: -r["score"])
    return out[:limit]

TIERS = {}
def load_tiers():
    try:
        d = json.load(open(os.path.join(HOME, "tiers.json")))
        for c in d["configs"][2:]:
            pos = [n.upper() for n in ("Carry", "Mid", "Offlane", "Support", "Hard Support")].index(c["config_name"].split("·")[1].replace("Tier List", "").strip().upper()) + 1
            for cat, t in zip(c["categories"], "SABC"):
                for h in cat["hero_ids"]: TIERS[(h, pos)] = t
    except Exception as e: print("tiers:", e, flush=True)
load_tiers()

STATE = {"draft": None, "seen": 0, "my_pos": 1, "enemies": [], "allies": [], "banned": []}
def parse_gsi(j):
    dr = j.get("draft")
    if not dr: return
    me = (j.get("player") or {}).get("team_name")      # "radiant"/"dire"
    mine = {"radiant": "team2", "dire": "team3"}.get(me)
    picks = {"team2": [], "team3": []}; bans = []
    for t in ("team2", "team3"):
        for k, v in (dr.get(t) or {}).items():
            m = re.match(r"(pick|ban)(\d+)_(id|class)$", k)
            if not m or not v: continue
            hid = v if m.group(3) == "id" else BYNPC.get(v)
            if not hid or m.group(3) == "class" and (dr[t].get(f"{m.group(1)}{m.group(2)}_id")): continue
            (picks[t] if m.group(1) == "pick" else bans).append(int(hid))
    if mine:
        STATE["allies"] = [[h, None] for h in dict.fromkeys(picks[mine])]
        STATE["enemies"] = [[h, None] for h in dict.fromkeys(picks["team3" if mine == "team2" else "team2"])]
    STATE["banned"] = list(dict.fromkeys(bans)); STATE["seen"] = time.time()

ENDED = [None]
def match_end(j):
    """The score is on the screen: Gem (d2-overplus) is told which match has ended, so it can load the game by its number at once. 0 = no number (bots, demo)."""
    m = j.get("map") or {}; over = m.get("game_state") == "DOTA_GAMERULES_STATE_POST_GAME" and (j.get("player") or {}).get("team_name") in ("radiant", "dire")
    mid = str(m.get("matchid") or "0") if over else None; new = mid is not None and mid != ENDED[0]; ENDED[0] = mid
    if new and mid.isdigit(): threading.Thread(target=tell_gem, args=(int(mid),), daemon=True).start()
    return new
def tell_gem(mid):
    try: urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:27140/warm.png?m={mid}", timeout=3).read()
    except OSError as e: print("gem:", e, flush=True)

def parse_list(s):
    out = []
    for t in (s or "").split(","):
        if t.strip().isdigit(): out.append((int(t), None))
        elif "@" in t:
            a, b = t.split("@"); out.append((int(a), int(b)))
    return out

def _ban():
    try: return json.load(open(os.path.join(HOME, "state.json"))).get("ban_until", 0)
    except Exception: return 0

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ct="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("Content-Type", ct + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            j = json.loads(self.rfile.read(n))
            match_end(j); parse_gsi(j)
        except Exception as e: print("gsi error", e, flush=True)
        self._send(200, "{}")
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
        if u.path == "/api/state":
            self._send(200, json.dumps({**STATE, "heroes": [[h["id"], h["localized_name"], h["img"], h["primary_attr"]] for h in sorted(BYID.values(), key=lambda x: x["localized_name"])],
                "have": len(DATA.load()), "total": 325, "ban_until": _ban()}))
        elif u.path == "/api/rank":
            g = lambda k: (q.get(k) or [""])[0]
            pos = int(g("pos") or 1)
            r = rank(pos, parse_list(g("allies")), parse_list(g("enemies")), [int(x) for x in g("banned").split(",") if x.isdigit()])
            self._send(200, json.dumps({"pos": POSN[pos], "rows": r, "have": len(DATA.load())}))
        elif u.path == "/":
            self._send(200, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "draft.html"), "rb").read(), "text/html")
        else: self._send(404, "{}")

if __name__ == "__main__":
    if "--test" in sys.argv:
        for r in rank(1, [(50, None)], [(2, None), (8, None)], [])[:10]: print(r["name"], r["score"], r["base"], r["vs"], r["with"])
        sys.exit()
    ThreadingHTTPServer.request_queue_size = 128
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
