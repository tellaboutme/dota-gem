"""python3 test_overplus.py  -- offline: made-up players, no network."""
import random, time
import data, render, themes, view
from data import parse_id, summary


class Fake:
    jobs, version = None, 0
    def __init__(self, hidden=()): self.hidden = hidden
    def player(self, i): return {"rank_tier": 51, "profile": {"personaname": f"Игрок с очень длинным именем {i}"}}
    def peers(self, i): return [{"account_id": 100 + k, "with_games": 9 - k, "with_win": 4, "personaname": f"mate{k}"} for k in range(4)]
    def shared(self, a, b): return self.matches(1)[:5]
    def guild(self, i): return 0
    def seats(self, i): return []
    def score(self, add=(0, 0)): return [24, 21]
    def matches(self, i):
        r = random.Random(i)
        return [] if i in self.hidden else [{"match_id": k, "player_slot": 0, "radiant_win": r.random() < .5, "hero_id": r.choice([1, 2, 5, 8, 11]), "start_time": time.time() - k * 40000,
                 "duration": 2400, "kills": 5, "deaths": 4, "assists": 9, "party_size": r.choice([1, 2, None]), "last_hits": 200, "gold_per_min": 500, "xp_per_min": 600, "lane_role": None} for k in range(300)]
    def match(self, i): return {"match_id": i, "duration": 2400, "version": 1, "players": [{"player_slot": k + (123 if k > 4 else 0), "account_id": 1 if k == 0 else 200 + k, "hero_id": [1, 11, 2, 9, 5][k % 5],
                 "personaname": f"p{k}", "party_id": k // 2, "rank_tier": 45, "last_hits": [300, 250, 200, 60, 40][k % 5]} for k in range(10)]}


def lum(c):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    return sum(w * f(v / 255) for w, v in zip((.2126, .7152, .0722), c))


def ratio(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + .05) / (b + .05)


bad = []
for i, name in enumerate(themes.T):
    p = themes.palette({**themes.DEFAULT, "theme": i})
    for fg, bg in [(f, b) for f in ("tx", "mu", "win", "loss") for b in ("bg", "s1", "s2")] + [("onfg", "on"), ("onmu", "on")]:
        if ratio(p[fg], p[bg]) < 4.5:
            bad.append((name, fg, bg, round(ratio(p[fg], p[bg]), 2)))
assert not bad, bad

for screen, hs in render.hits().items():                      # buttons stay inside and never overlap (theme/tip margins aside)
    for a in hs:
        assert a[1] >= 0 and a[2] >= 0 and a[1] + a[3] <= render.W and a[2] + a[4] <= render.H, (screen, a)
    for n, a in enumerate(hs):
        for b in hs[n + 1:]:
            assert a[1] + a[3] <= b[1] + .01 or b[1] + b[3] <= a[1] + .01 or a[2] + a[4] <= b[2] + .01 or b[2] + b[4] <= a[2] + .01, (screen, a, b)

for st in (Fake(), Fake(hidden={1, 100, 201})):
    for sel in ("me", "f0", "a1", "e4", "x", "nobody"):
        for sc in range(4):
            s = {**themes.DEFAULT, "zoom": themes.ZOOMS[sc], "theme": sc * 2, "sort": sc % 2, "newyear": sc % 3, "lang": sc % 2, "font": sc}
            v = view.build(st, 1, sel, 180, 555, sel == "x", s)
            assert render.draw(v, s).size == (round(1180 * themes.ZOOMS[sc] / 100), round((800 + (render.BAND if s["newyear"] else 0)) * themes.ZOOMS[sc] / 100))
v = view.build(Fake(), 1, "me", 30)
assert [v["rows"][f"a{i}"]["pos"] for i in range(5)] == [1, 2, 3, 4, 5]
assert summary(Fake().matches(1), 7)["games"] == 16           # one game every 40000 s, 7 days
assert parse_id("https://www.dotabuff.com/players/123456789") == parse_id("76561198083722517") == parse_id("123456789") == 123456789
assert parse_id("abc") is None and parse_id("") is None and parse_id("99999999999") is None
assert parse_id("https://www.dotabuff.com/players/123456789?hero=123456") == parse_id("[U:1:123456789]") == 123456789 and parse_id("Nick2007") is None and parse_id("steamcommunity.com/id/nick2007") is None      # digits of a name are not an ID
class Shy(Fake):                                               # the source hides my own name in the match: my side is known from my list
    def matches(self, i): return [{**m, "player_slot": 130} for m in super().matches(i)]
    def match(self, i): m = super().match(i); [p.update(account_id=None) for p in m["players"]]; return m
assert view.build(Shy(), 1)["rows"]["a0"]["name"] == "p5"

# one party of three on roles 1, 3, 5 must stand together, ordered by role
class Party(Fake):
    def match(self, i):
        m = super().match(i)
        for k, p in enumerate(m["players"]): p["party_id"] = 77 if k in (0, 2, 4) else k
        return m
r = view.build(Party(), 1)["rows"]
assert [r[f"a{i}"]["pos"] for i in range(5)] == [1, 3, 5, 2, 4] and [r[f"a{i}"]["party"] for i in range(5)] == [0, 0, 0, None, None]

import atexit, inspect, os, re, shutil, tempfile, serve                       # every Russian text must have an English one
for t in re.findall(r'tr\(s, "([^"]+)"', inspect.getsource(render) + inspect.getsource(view)): assert t in themes.EN or t in themes.EN.values(), t
for t in [*(v for v in themes.PARTS.values() if v not in ("Gem", "FPS")), *themes.PRESETS, *themes.T, *render.ROLES, *render.RANKS[1:], *(x for k, o in {**themes.OPTIONS, **themes.OVERLAY}.items() for x in ((o[0],) if k in ("lang", "key", "zoom", "font", "ovsize", "ovkey") else (o[0], *o[1])))]: assert t in themes.EN, t

d = tempfile.mkdtemp(); atexit.register(shutil.rmtree, d, True); f = os.path.join(d, "autoexec.cfg"); open(f, "w").write('// mine\nbind "F11" "d2pt_toggle"\nbind "DEL" "op_menu5; op_draft5; op_bar5" // d2-overplus hotkey\nbind home "say hi"')
serve.drop_binds(d); serve.drop_binds(d); assert open(f).read() == '// mine\nbind "F11" "d2pt_toggle"\nbind home "say hi"', open(f).read()      # only our own old lines go
serve.LOG = os.path.join(d, "log"); themes.FILE = os.path.join(d, "s")
class S(Fake): version = 10 ** 6
a = serve.App(S(), 1); a.s = {k: themes.limit(k) - 1 for k in themes.DEFAULT}
serve.BAR_POS = os.path.join(d, "bar.json"); rev = a.bar("rev")          # the bar's settings survive the trip through the numbers, a move or a click changes rev
got = {}
for i, g in enumerate(themes.overlay_groups()):
    n = a.bar(str(i)); assert 0 <= n < 9999
    for k, m in g: got[k] = n % m; n //= m
assert got == {k: a.s[k] for k in themes.MOD_KEYS}
a.move(900, 20, "g"); assert (a.bar("gx"), a.bar("gy"), a.bar("mx")) == (900, 20, 9999) and a.bar("rev") != rev; a.act("home"); assert a.bar("gx") == 9999 and a.bar("rev") == rev
a.s.update(key=0, ovkey=5); a.act("set:ovfps"); assert a.s["ovfps"] == 0; a.act("preset:1"); assert a.s["ovfill"] == 3 and a.s["ovkey"] == 5
for f in range(len(themes.OPTIONS["font"][1])):      # no name of a setting is cut or runs under its buttons, in either language
    for l in (0, 1):
        for k in (k for *_, ks in render.cards() for k in ks): n = render.tr({"lang": l}, themes.OPTIONS[k][0] if k != "key" else "Клавиша"); assert render.text_mask(n, 15, 500, f)[1] <= render.label_room(k), (n, f, render.text_mask(n, 15, 500, f)[1], render.label_room(k))
_sk, _low, _dry = getattr(a, "sk", None), [], a.dry; a.sk = type("K", (), {"low": lambda self, on: _low.append(on)})(); a.dry = True; a.act("set:lowpoly"); a.act("set:lowpoly"); time.sleep(.05); assert not _low, "a page drawn in advance switches nothing"; a.dry = False; _save, a.save = a.save, lambda: None; a.act("set:lowpoly"); time.sleep(.05); a.act("set:lowpoly"); time.sleep(.05); assert len(_low) == 2; a.sk, a.dry, a.save = _sk, _dry, _save
a.act("set:key:0"); a.act("set:ovkey:3"); a.act("set:key:2"); assert a.s["ovkey"] == 0
assert len({b[0] for b in themes.BINDS}) == len({b[1] for b in themes.BINDS}) == len({b[2] for b in themes.BINDS}) == len(themes.BINDS); a.act("bind:key"); assert a.bind == "key"; a.act("bind:key"); assert not a.bind; a.act("bind:ovkey"); a.act(f"set:ovkey:{len(themes.BINDS)}"); assert a.s["ovkey"] == len(themes.BINDS) and not a.bind; a.act("set:ovkey:0")
a.act("overlay"); a.act("gear"); assert a.settings is True; a.act("gear"); assert a.settings is False
for i, q in enumerate(({}, {"f": "57", "p": "130"}, {"f": "144", "k": "150"})):      # the bar draws with anything missing, in every look
    a.s.update(themes.PRESETS["Минимум"] if i == 1 else themes.PRESETS["Обычный"], ovcpu=1, ovtemp=1, ovram=1, theme=i * 4); assert a.overlay(q)[:4] == b"\x89PNG"
a.cpu.read = a.gpu.read = lambda: None; w = lambda f: render.bar({**themes.DEFAULT, "ovcpu": 0}, {"fps": f}).width; assert w(111) == w(144) != w(99) and a.overlay({"f": "9"})
a.s["period"] = 1; a.act("overlay"); a.act("open:overlay"); assert a.settings == "overlay"; a.act("days:180"); a.act("open:main"); assert a.days == 180 and a.settings is False; a.act("open:start"); assert a.days == 30      # comes back where it was closed
_k = a.s["ovfps"]; a.panel("set:ovfps", None, 901); a.panel("set:ovfps", None, 901); assert a.s["ovfps"] != _k, "the same picture asked for twice is one click"; a.panel("set:ovfps", None, 902); assert a.s["ovfps"] == _k
a.act("set:zoom:4"); assert a.s["zoom"] == 125; a.act("zoom:300"); assert a.s["zoom"] == 125; a.act("zoom:88"); assert a.s["zoom"] == 88
open(themes.FILE, "w").write('{"scale": 3, "ovshape": 2}'); z = themes.load(); assert z["zoom"] == 120 and "scale" not in z and "ovshape" not in z
for l in (0, 1):                                              # the overlay page draws in both languages
    o = {**themes.DEFAULT, "lang": l}; render.draw(view.build(Party(), 1, "me", 30, None, "overlay", o), o)
assert render.bars()[0][0] > render.bars()[19][0] and [h[1] for h in render.hits()["main"] if h[0] == "tip:0"][0] > 1100      # the newest game is on the right
from data import parse_find
assert parse_find("9000000001") == parse_find(" https://www.dotabuff.com/matches/9000000001 ") == ("match", 9000000001) and parse_find("123456789") == parse_find("76561198083722517") == ("player", 123456789) and parse_find("abc") is None
class G(Fake):                                                 # the match page: from the strip, to a player of the match, back; one side without items; nothing found; loading
    out = ""
    def detail(self, i): m = self.match(i); [p.update(kills=1, deaths=2, assists=3, net_worth=9000 + p["player_slot"], gold_per_min=500, item_0=1, item_neutral=0) for p in m["players"]]; m.update(radiant_win=True, start_time=time.time()); return (None if self.out else m), self.out
    def known_rows(self, i): return [(1, self.matches(1)[0])] if self.out == "later" else []
serve.my_id = lambda: 1; g = serve.App(G(), 1); g.s = dict(themes.DEFAULT); g.dry = True; g.panel("open:start"); g.panel("match:3"); assert g.game == (3, 0) and g.page() % 10 == 8 and g.v["match"]["teams"][0]["won"]
g.panel("mp:0"); assert g.sel == "me" and g.game is None and g.page() % 10 == 5; g.panel("match:0"); g.panel("mp:7"); assert g.sel == "e2" and g.want is None, g.sel
for _ in range(4): g.panel("back")
assert g.page() % 10 == 0 and g.sel == "me"; g.panel("find:abc"); assert g.v["card"]["hidden"] and g.v["sel"] == ""
for l in (0, 1):
    for G.out in ("", "loading", "later", "none"): g.s["lang"] = l; g.pages.clear(); assert g.panel(f"find:{2 ** 33 + l}")[:4] == b"\x89PNG" and g.v["match"]["state"] == G.out and len(g.v["match"]["teams"]) == (2 if G.out in ("", "later") else 0)
G.out = ""; g.pages.clear(); n = len(g.pages); g.panel(""); t = time.time(); g.panel(""); assert time.time() - t < .02 and len(g.pages) == n + 1, "a ready page is not drawn again"
assert render.text_mask("🔥", 15, 500, 0)[1] > 0 and all(len(h) == 7 for v in render.hits().values() for h in v)      # a name of emoji only is still seen; every area has its corners
import http.client, threading; web = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler); serve.Handler.app = g; threading.Thread(target=web.serve_forever, daemon=True).start()
def code(**h): c = http.client.HTTPConnection("127.0.0.1", web.server_port); c.request("GET", "/style.png", headers={k.replace("_", "-"): v for k, v in h.items()}); return c.getresponse().status
assert (code(), code(Sec_Fetch_Site="none"), code(Sec_Fetch_Site="cross-site"), code(Host="evil.example:27140")) == (200, 200, 403, 403); web.shutdown()      # a page in the browser cannot press our buttons
import threading; g.q = 5; o = []; T = [threading.Thread(target=lambda n=n: (g.turn(n), o.append(n), g.panel("", None, n))) for n in (7, 6)]; [(t.start(), time.sleep(.03)) for t in T]; [t.join() for t in T]; assert o == [6, 7], o      # clicks keep their order
def lap(r): return any(x[1] < y[1] + y[3] and y[1] < x[1] + x[3] and x[2] < y[2] + y[4] and y[2] < x[2] + x[4] for i, x in enumerate(r) for y in r[:i])
assert not any(lap([[h[0], *(v + (.5 if j < 2 else -1) for j, v in enumerate(h[1:]))] for h in v]) for v in render.hits().values()), "hit areas overlap"
a.s = {k: themes.limit(k) - 1 for k in themes.DEFAULT}
assert a.state() < 10000 and a.style() < 100000 and all(0 <= a.pool(p, i) < 10000 for p in range(1, 6) for i in range(30))
def lum(c): return sum(w * ((v / 255 / 12.92) if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), c))
def contrast(a, b): a, b = sorted((lum(a), lum(b))); return (b + .05) / (a + .05)
low = []
for t in range(len(themes.T)):                                 # numbers stay readable in every theme, also on a party card with any accent
    for ac in range(len(themes.ACCENTS)):
        p = themes.palette({"theme": t, "accent": ac}); cards = [themes.mix(p["bg"], p[k], .16) for k in ("p0", "p1")]
        low += [(list(themes.T)[t], ac, k, i, round(contrast(p[k], b), 2)) for k in ("tx", "mu", "win", "loss", "warn") for i, b in enumerate([p["bg"], p["s1"], *cards]) if contrast(p[k], b) < 4.5]
assert not low, low
# loader: everybody in one request, a dead STRATZ falls back to OpenDota, and an error never stops the queue
import os, tempfile, roles_model, stratz_players
old = stratz_players.fetch, stratz_players.ready
now, asked = int(time.time()), []
game = lambda i, **kw: {"match_id": i, "player_slot": 0, "radiant_win": True, "hero_id": 1, "start_time": now - 1000 + i, "duration": 2000, "kills": 1, "deaths": 1, "assists": 1, "game_mode": 22, "lobby_type": 7, "pos": 1, **kw}
stratz_players.ready = lambda: True
stratz_players.fetch = lambda pids, since=None, show=None: asked.append(list(pids)) or {p: {"matches": [game(k) for k in range(1, 8)] if p != 5 else []} for p in pids}
with tempfile.TemporaryDirectory() as tmp:
    st = data.Store(os.path.join(tmp, "a.db")); log = []; st.log = lambda kind, /, **kw: log.append((kind, kw)); st.start_worker()
    def wait(f):
        t = time.time()
        while time.time() - t < 5:
            if f(): return True
            time.sleep(.02)
    assert [st.matches(p) for p in range(1, 11)] == [None] * 10 and wait(lambda: st.version) and asked == [list(range(1, 11))], asked
    assert len(st.matches(1)) == 7 and st.matches(5) == []
    def dead(pids, since=None, show=None): return {p: {"matches": [], "failed": "down"} for p in pids}
    od = []; st._fetch = lambda kind, key, path, v: od.append(key) or [game(1)]
    stratz_players.fetch = dead; v = st.version; st.matches(77); assert wait(lambda: st.version > v); st.matches(77); assert wait(lambda: od) and od == ["matches:v5:77"], od
    # STRATZ hangs: whoever has nothing yet comes from OpenDota meanwhile, all at once; what STRATZ tells later is added
    own = data.Store(os.path.join(tmp, "slow.db")); import io, json; own.start_worker(); data.PATIENCE, patience = .1, data.PATIENCE; net = data.urllib.request.urlopen; data.urllib.request.urlopen = lambda q, **k: time.sleep(.1) or io.StringIO(json.dumps([game(1)]))
    def slow(pids, since=None, show=None): time.sleep(1); return {p: {"matches": [{**game(1), "party": 9}, game(2)] if p != 90 else [], **({"failed": "down"} if p == 90 else {})} for p in pids}
    stratz_players.fetch = slow; t = time.time(); [own.matches(p) for p in range(81, 91)]; assert wait(lambda: all(own.cached(f"matches:v5:{p}")[1] for p in range(81, 91))) and time.time() - t < .9, time.time() - t
    assert wait(lambda: len(own.cached("matches:v5:81")[1]) == 2) and own.cached("matches:v5:81")[1][-1].get("party", own.cached("matches:v5:81")[1][0].get("party")) == 9 and len(own.cached("matches:v5:90")[1]) == 1
    own.retry = 9; data.PATIENCE = patience; data.urllib.request.urlopen = net
    # a match has ended: found once a source knows it, then all its players at once
    stratz_players.fetch = lambda pids, since=None, show=None: asked.append(list(pids)) or {p: {"matches": [game(k) for k in range(1, 10)]} for p in pids}
    st.match_now = lambda mid: {"players": [{"account_id": p} for p in (1, 21, 22, None)]}; asked.clear(); st.after_match(1)
    assert asked == [[1], [1, 21, 22]] and st.matches(21), asked
    # one player's list timed out inside STRATZ: that must not look like a hidden profile
    stratz_players.fetch = lambda pids, since=None, show=None: {p: {"matches": [], "failed": True} for p in pids}; st.want.add(55); st._bulk(); assert st.cached("matches:v5:55")[1] is None and st.retry
    # the score from the game's own screen is in the lists at once; the source's own row then takes its place, and an old one that no source ever had goes
    ten = [1, 21, 22, 5, None, 31, 32, 33, 34, 35]; over = {"from": "game", "match_id": 40, "radiant_win": True, "start_time": now - 960, "duration": 1800, "players": [{**game(40), "start_time": now - 960, "pos": None, "party_size": None, "account_id": a, "player_slot": i if i < 5 else 123 + i} for i, a in enumerate(ten)]}
    st.game_over(over); top = lambda p: st.cached(f"matches:v5:{p}")[1][0]; assert top(1)["match_id"] == top(21)["match_id"] == 40 and top(1)["game"] and st.matches(5) == [] and view.match(st, 1, 40, None, themes.DEFAULT)["state"] == ""
    st.game_over(over); assert sum(m["match_id"] == 40 for m in st.matches(1)) == 1; st._spread([{**over, "from": "stratz"}]); assert top(21)["match_id"] == 40 and "game" not in top(21)
    st.game_over({**over, "match_id": 41, "players": [{**q, "start_time": now - 86400} for q in over["players"]]}); assert any(m.get("game") for m in st.cached("matches:v5:21")[1]); st._keep([21], {21: {"matches": [game(9)]}}, now); assert any(m.get("game") for m in st.cached("matches:v5:21")[1]); st._keep([21], {21: {"matches": [game(9)]}}, now + 2 * 86400); assert not any(m.get("game") for m in st.cached("matches:v5:21")[1])
    # a game with bots (accounts missing) is told, but not kept; the same with all ten known is
    kept = []; import types; fake = types.SimpleNamespace(lock=threading.Lock(), end={}, me=1, st=types.SimpleNamespace(player=lambda p: {}, game_over=kept.append)); rows = [[1, 2, 3, 4, 5, 6, 7]] * 10
    for ids in ([1] + [None] * 9, list(range(1, 11))): serve.App.over(fake, win=2, dur=1800, rows=rows); serve.App.over(fake, mid=7, live={"ids": ids})
    assert [m["match_id"] for m in kept] == [7] and len(kept[0]["players"]) == 10
    late = [{**game(60), "game": 1, "start_time": now - 3 * 86400}, {**game(61), "start_time": now - 3 * 86400}]; assert [m["match_id"] for m in data.join([], late)] == [61]
    told = []; fake = types.SimpleNamespace(players=lambda: {}, over=lambda **k: told.append(k)); [serve.App.score(fake, 2, 1800, ",".join(["1.2.3.4.5.6." + x] * 10)) for x in ("7", "9" * 400)]; assert len(told) == 1
    # the game names the match: asked by number, my row is in my list at once, then the other nine
    st.retry = 9; full = {"from": "stratz", "match_id": 50, "radiant_win": True, "start_time": now, "duration": 1800, "game_mode": 22, "lobby_type": 7, "players": [{**game(50), "account_id": p, "party_id": 1 if p < 3 else None} for p in (1, 2, 21)]}
    tries = []; st.match_now = lambda mid, both=True: tries.append(both) or (full if len(tries) > 1 else None); nap, data.time.sleep = data.time.sleep, lambda s: nap(min(s, .01)); st.after_match(1, 50); data.time.sleep = nap
    assert tries == [True, False] and st.cached("matches:v5:1")[1][0]["match_id"] == 50 and st.cached("matches:v5:1")[1][0]["party_size"] == 2 and any(k == "after_match" and x["by"] == "id" for k, x in log), (tries, log[-3:])
    # who I play with comes from STRATZ; names already known stay
    stratz_players.peers = lambda pid: ([{"account_id": 7, "personaname": "old", "with_games": 5, "with_win": 3}], [[1, list(range(10)), [None] * 10]])
    with st.lock, st.db: st.db.execute("replace into c values('peers:1', 0, ?)", ('[{"account_id": 7, "personaname": "new", "with_games": 2, "with_win": 1}]',))
    assert st.peers(1)[0]["with_games"] == 2 and wait(lambda: st.peers(1)[0]["with_games"] == 5) and st.peers(1)[0]["personaname"] == "new" and st.seats(1)[0][0] == 1
    st._mine(1, {**full, "players": [{**game(50), "account_id": p, "player_slot": p - 1 + 123 * (p > 5), "party_id": 3 if p < 3 else None} for p in range(1, 11)]}); assert [len(x[1]) for x in st.seats(1)] == [10, 10] and st.seats(1)[0][2][:3] == [3, 3, None], "a finished match is remembered at once"
    st._peers(1, "peers:1", []); st._mine(1, {**full, "from": None, "match_id": 51, "start_time": now + 5, "players": [{**game(51), "account_id": p, "player_slot": p - 1 + 123 * (p > 5), "party_id": 0, "party_size": 10} for p in range(1, 11)]})
    assert len(st.seats(1)) == 2 and st.cached("matches:v5:1")[1][0]["match_id"] == 51 and "party" not in st.cached("matches:v5:1")[1][0], "their list learns of the last match later; OpenDota's word about parties is not taken"
    import json
    # the match goes into the lists of the others in it at once; a closed list, one that is not loaded and an unfinished match change nothing
    st._keep([61, 62], {61: {"matches": [game(5)]}, 62: {"matches": []}}, now); last = {**full, "match_id": 70, "start_time": now + 9, "players": [{**game(70), "account_id": p, "party_id": None} for p in (61, 62, 63)]}
    ids = lambda p: [m["match_id"] for m in st.cached(f"matches:v5:{p}")[1] or []]; st._spread([last, last, {**last, "match_id": 71, "radiant_win": None}, None]); assert (ids(61), ids(62), st.cached("matches:v5:63")[1]) == ([70, 5], [], None), ids(61)
    # and once more when their list comes from a source that does not know it yet
    with st.lock, st.db: st.db.execute("replace into c values('match:70', ?, ?)", (now + 99, json.dumps(last)))
    st._keep([61], {61: {"matches": [game(5)]}}, now); st._late([61]); assert ids(61)[0] == 70
    # OpenDota steps in for STRATZ: what is known about parties stays; an empty list is a closed history
    import io, json; real = data.urllib.request.urlopen; st._keep([60], {60: {"matches": [game(5, party=9)]}}, now)
    for said, want in (([game(5), game(6)], [None, 9]), ([], [])): data.urllib.request.urlopen = lambda *a, **k: io.StringIO(json.dumps(said)); type(st)._fetch(st, "matches", "matches:v5:60", "/x", None); assert [m.get("party") for m in st.cached("matches:v5:60")[1]] == want
    data.urllib.request.urlopen = real
    # a player that OpenDota does not know is asked for once a day, not at every look at the menu
    import urllib.error; real, data.urllib.request.urlopen = data.urllib.request.urlopen, lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("", 404, "", {}, None))
    type(st)._fetch(st, "player", "player:8", "/x", None); data.urllib.request.urlopen = real; t8, v8 = st.cached("player:8"); assert v8 == {} and time.time() - t8 < 60, (t8, v8)
    # OpenDota has asked us to wait: a restart of the service remembers that
    import urllib.error; del st._fetch; real, data.urllib.request.urlopen = data.urllib.request.urlopen, lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("", 429, "", {"X-Rate-Limit-Remaining-Day": "-3"}, None))
    st._fetch("player", "player:9", "/x", None); data.urllib.request.urlopen = real; assert data.Store(os.path.join(tmp, "a.db")).blocked > time.time() + 3000
    st.jobs = None
    # a broken cache is put aside, old players leave, a clock that was wrong does not hold the sources up, an answer cut off half-way is only a failed one
    p = os.path.join(tmp, "b.db"); open(p, "w").write("garbage" * 999); b = data.Store(p); assert os.path.exists(p + ".bad")
    with b.db: b.db.executemany("insert into c values(?,?,?)", [("matches:v5:1", now - 40 * 86400, "[]"), ("match:1", now - 40 * 86400, "{}"), ("player:1", 0, "{}"), ("pause:opendota", now, str(now + 9e6))])
    b = data.Store(p); assert [k for k, in b.db.execute("select k from c order by k")] == ["match:1", "pause:opendota", "player:1"] and b.blocked < now + 3700
    import http.client; b.blocked = 0; real, data.urllib.request.urlopen = data.urllib.request.urlopen, lambda *a, **k: (_ for _ in ()).throw(http.client.IncompleteRead(b"")); assert b._fetch("matches", "matches:v5:2", "/x", None) is None and b.failed; data.urllib.request.urlopen = real
stratz_players.fetch, stratz_players.ready = old
# STRATZ: the first hundred games are shown while the rest is loading; a request that failed marks only its own players
def fake(q):
    import re
    if "p9s0" in q: raise OSError("down")
    return {f"p{p}s{s}": {"steamAccount": {"name": p}, "matches": [{"id": int(s) + k, "didRadiantWin": True, "startDateTime": now, "durationSeconds": 1, "gameMode": "TURBO", "lobbyType": "RANKED", "players": [{"playerSlot": 0, "heroId": 1, "kills": 0, "deaths": 0, "assists": 0, "numLastHits": 0, "goldPerMinute": 0, "experiencePerMinute": 0}]} for k in range(100 if p == "1" and s == "0" else 5)]} for p, s in re.findall(r"p(\d+)s(\d+):", q)}
ask, stratz_players.ask, seen = stratz_players.ask, fake, []
r = stratz_players.fetch([1, 2, 3, 9], show=lambda o: seen.extend((len(o[p]["matches"]), o[p]["more"]) for p in o if p == 1)); stratz_players.ask = ask
assert seen[0] == (100, True) and len(r[1]["matches"]) == 105 and not r[1]["more"] and r[9]["failed"] and not r[2].get("failed") and len(r[3]["matches"]) == 5, seen
# the first page is drawn before anybody asks; opening tells the mod whether the picture it has is still right
g = serve.App(G(), 1); g.st.tl = threading.local(); g.s = dict(themes.DEFAULT); g.dry = True; threading.Thread(target=g.prepare_loop, daemon=True).start(); t = time.time()
while not g.pages and time.time() - t < 20: time.sleep(.05)
assert g.pages; g.panel("open:start"); assert g.same("open:start", 1) == 1 and g.same("days:180", 2) == 0
ends = []; g.st.after_match = lambda me, mid: ends.append(mid); g.warm(77); g.warm(None); g.warm(0); g.warm(None); g.warm(None); time.sleep(.1); assert ends == [77, 0], ends      # named by the game: the mod's word adds nothing; a bot match is not looked for
h = roles_model.history([game(k, pos=1 + (k % 4 == 0)) for k in range(20)]); assert h[0] > 55 and h[1] > 15 and abs(sum(h) - 100) < 3, h
assert roles_model.history([game(1)] * 4) is None
a.foes = []; assert a.prior(0, 0) == 9999
print("ok")

# match page: a party stands together, empty item places are at the end, two parties of a team have different colours
_t = [{"player_slot": k + (128 if k > 4 else 0), "account_id": 100 + k, "hero_id": k + 1, "kills": 1, "deaths": 1, "assists": 1, "party_id": {0: 7, 4: 7, 1: 8, 3: 8}.get(k), "pos": k % 5 + 1, "net_worth": 9, "gold_per_min": 300, "last_hits": 9, **{f"item_{i}": [1, 0, 2, 0, 0, 3][i] for i in range(6)}} for k in range(10)]
class _S:
    def detail(self, mid): return {"radiant_win": True, "start_time": 0, "duration": 2000, "game_mode": 22, "lobby_type": 7, "players": _t}, ""
_old, view.assign = view.assign, lambda t, d: ([p["pos"] for p in t], 0)
_m = view.match(_S(), 100, 1, None, dict(themes.DEFAULT)); view.assign = _old
assert [p["party"] for p in _m["teams"][0]["players"]] == [0, 0, 1, 1, None] and all(p["items"] == [1, 2, 3, 0, 0, 0] for p in _m["teams"][0]["players"]), _m["teams"][0]["players"]
for t in range(len(themes.T)):
    for ac in range(len(themes.ACCENTS)): p = themes.palette({"theme": t, "accent": ac}); assert sum(abs(a - b) for a, b in zip(p["p0"], p["p1"])) > 110, (t, ac, p["p0"], p["p1"])
print("match page ok")

# the match that is on now: ten cards for the pick screen, and the list on the left shows these ten until the match ends
_l = serve.App.__new__(serve.App); _l.__dict__.update(g.__dict__); _l.live = None; _l.warm = lambda *a: serve.App.warm(_l, *a); base = _l.roster("", "", False)
_ids = ",".join(str(76561197960265728 + n) for n in range(100, 110)).replace(str(76561197960265728 + 103), "0"); assert _l.roster(_ids, "0,0,0,0,0,0,84,0,0,0", False) != base
assert _l.live["ids"][3] is None and _l.live["ids"][9] == 109 and _l.live["heroes"][6] == 84 and _l.players()
_who, _t = view.people(_l.st, 1, None, _l.s, _l.players()); _by = {v["slot"]: (k[0], v["pid"], v["hero"]) for k, v in _who.items() if "slot" in v}; assert len(_by) == 10 and _by[5] == ("a", 105, 0) and _by[6] == ("a", 106, 84) and _by[3] == ("e", None, 0) and _by[4] == ("e", 104, 0), _by
_n = _l.turns; _l.roster("", "0,0,0,0,0,0,0,0,0,18", False); assert _l.live["heroes"] == [0, 0, 0, 0, 0, 0, 84, 0, 0, 18] and _l.turns == _n + 1 and _l.live["ids"][9] == 109, "the last picks come from the match itself"; _l.roster("", "0,0,0,0,0,0,0,0,0,18", False); assert _l.turns == _n + 1; _l.live["heroes"][9] = 0
assert render.text_mask("Z\u0337o\u20de", 15, 500, 0)[1] == render.text_mask("Zo", 15, 500, 0)[1], "frames around letters of a name are left out"
_was = {**_l.live}; _l.roster(",".join("0" * 10), "0,0,0,0,0,7,0,0,0,0", True); assert _l.live["ids"] == _was["ids"] and _l.live["mine"] is False and _l.live["heroes"][5:7] == [7, 84], "after the picks an empty list comes: the ten stay"; _l.live = _was
_l.roster(",".join(["0"] * 9 + [str(76561197960265728 + 500)]), ",".join("0" * 10), True); assert _l.live["ids"] == [None] * 9 + [500], "another match replaces them"; _l.live = _was
for i in range(-1, 10): assert _l.who(i, 1.0)[:4] == b"\x89PNG"
_l.act("sel:me"); assert _l.away() and _l.page() >= 10000; _l.act("sel:me"); assert not _l.hist and _l.away(), "from player to player: the arrow is gone, the way to the match stays"
_l.act("live"); assert _l.game == "live" and not _l.away() and _l.page() < 10000
_l.live["t"] -= 9000; _l.go(); _l.act("live"); assert _l.game is None and not _l.away(), "no match, no button"; assert _l.players() is None; _l.warm(0); assert _l.live is None
for d in ({"state": ""}, {"state": "loading"}, {"state": "hidden"}, {"state": "", "hero": 84, "on": (21, 62)}, {"state": "", "hero": 84}):
    im = render.who({**themes.DEFAULT, "lang": len(d) % 2}, {"rank": 53, "wr": 54, "games": 38, "hero": 0, "on": (0, None), "top": [1, 2, 3], **d}, 1.5); assert im.size == (174, 78)
# the page of the match that is on: my party by Dota's own word, strangers by their common games
_n = time.time(); _row = lambda i, slot, size: {"match_id": i, "player_slot": slot, "party_size": size, "start_time": _n - 3600, "radiant_win": True, "hero_id": 1, "kills": 1, "deaths": 1, "assists": 1, "duration": 1800, "game_mode": 22, "lobby_type": 7, "last_hits": 1, "gold_per_min": 1, "xp_per_min": 1}
class _S:
    rows = {1: [_row(i, 0, 2) for i in range(3)], 2: [_row(i, 1, 2) for i in range(3)], 6: [_row(i, 130, 2) for i in range(5, 8)], 8: [_row(i, 129, 2) for i in range(5, 8)], 9: [_row(5, 1, 1)]}
    def matches(self, p): return self.rows.get(p, [])
    def player(self, p): return {}
    def guild(self, p): return 0
    def seats(self, p): return []
_live = {"ids": [3, 2, 1, 4, None, 6, 7, 8, 9, None], "heroes": [0] * 10, "mine": True, "t": _n}
_t = view.table(_S(), 1, {**_live, "mates": [1, 4]}); assert [p["pid"] for p in _t["a"]][:2] == [1, 4] and _t["a"][0]["party"] == _t["a"][1]["party"] == 0 and all(p["party"] != 0 for p in _t["a"][2:]), "Dota's word about my party wins over the guess"
assert {p["pid"] for p in _t["e"] if p["party"] is not None} == {6, 7, 8} and next(p["slot"] for p in _t["e"] if p["pid"] == 8) == 7, "who sits between two friends is with them"
assert _t["a"][0]["p"] == 1 > _t["e"][0]["p"] > .9 and view.reason(_t["e"][0], themes.DEFAULT) == "вместе 3\u00a0игры, последняя сегодня" or time.localtime().tm_hour < 1
# who queued together: what counts and what does not
import itertools, party
assert len(party.CUTS) == 16 and abs(sum(party.prior(.6).values()) - 1) < .01 and all(len(party.FIT["habit"][f"{a},{b}" + c]) == 4 for a in range(1, 5) for b in range(5) for c in ("", ",0", ",1", ",2", ",3"))
_g = lambda i, slot=0, size=1, grp=None, ago=9: {"match_id": i, "player_slot": slot, "party_size": size, "party": grp, "start_time": _n - ago * 3600, "duration": 1800}
_say = lambda info, **k: {tuple(g["at"]): (round(g["p"], 2), g["why"][0]) for g in party.guess(list(range(1, 11)), [0] * 10, lambda p: {"rows": None, "rank": None, "name": None, "guild": 0, **info.get(p, {})}, now=_n, **k)}
_alone = [_g(900 + i, ago=i + 5) for i in range(12)]; _pal = lambda b, **k: {"rows": [_g(1, size=2, grp=4, **k), *[{**m, "match_id": m["match_id"] * b} for m in _alone]]}
assert _say({}, own=[1]) == {} and _say({3: {"rows": _alone}, 4: {"rows": [{**m, "match_id": -m["match_id"]} for m in _alone]}}, own=[1]) == {}
assert _say({3: _pal(1), 4: _pal(2)}, own=[1])[2, 3] >= (.95, "games") and (2, 3) not in _say({3: _pal(1), 4: _pal(2, slot=130)}, own=[1]) and _say({3: _pal(1, ago=-1), 4: _pal(2, ago=-1)}, own=[1]) == {}, "on one side, in the past"
assert _say({3: {"guild": 7}, 4: {"guild": 7}})[2, 3][1] == "guild" and (4, 5) not in _say({5: {"guild": 7}, 6: {"guild": 7}}) and _say({3: {"name": "Vasya1998"}, 4: {"name": "[X] vasya 1998"}}, own=[1])[2, 3][1] == "names"
_seat = [[_n - 9e5, [7, 8, 50, 51, 52, 53, 54, 55, 56, 57], [2, 2] + [None] * 8]]; assert _say({}, own=[1], mine=_seat)[6, 7][1] == "games" and _say({}, own=[1], mine=[[_n + 9, *_seat[0][1:]]]) == {}, "my own matches remember hidden players too"
assert _say({}, own=[1, 2, 3])[0, 1, 2] == (1, "dota") and _say({}, own=[1, 5]) == {(0, 4): (1, "dota")} and _say({}, own=[1, 2, 8])[0, 1] == (1, "dota") and party.guess([None] * 10, [0] * 10, None) == []
_say2 = lambda ids, own: [g["at"] for g in party.guess(ids, [0] * 10, lambda p: {}, own=own)]; assert _say2([1, None, *range(3, 11)], [1, 2]) == [] and _say2([1, 2, None, *range(4, 11)], [1, 2, 3])[0] == [0, 1] and _say2([None, *range(2, 11)], [1, 2]) == [], "a friend whom Dota has not shown yet"
_od = lambda n, k, slot=0: [{"match_id": i, "player_slot": slot, "party_size": n, "start_time": 5 + i, "duration": 9} for i in range(k)]      # OpenDota: only how many, often nothing or a ten
assert [party.common(_od(a, k), _od(b, k, s), 99) for a, b, k, s in ((2, 2, 1, 1), (2, 2, 1, 3), (2, 3, 1, 1), (10, 10, 1, 1), (None, None, 2, 1), (None, None, 3, 1), (None, 1, 3, 1))] == [(1, 5), (0, 0), (0, 0), (None, 0), (None, 0), (3, 7), (0, 0)] and set(party.habit(_od(10, 3), 99).values()) == {1}
_two = [party.guess([1, 2, *range(3, 9), None, 10], [0] * 10, lambda p: {"guild": p in (6, 7)}, own=o) for o in ([1, 2], [1, 1, 2], [1, 2, 99])]; assert _two[0] == _two[1] != _two[2], "my party counts although a stranger's place is not known"
_e = []; _S.log = lambda self, *a, **k: _e.append(a[0]); _pg = party.guess; party.guess = lambda *a: _e.append(a[6]) or 1 / 0; assert view.parties(_S(), 1, {**_live, "mates": None}) == [] and _e == [_n, "error"], "the odds of the first minute, and a mistake costs only the frames"
party.guess = lambda *a: [{"at": [2, 3], "p": .8, "why": ("places",)}]; assert not view.now(_l.st, 1, {**_live, "mates": None}, 30, themes.DEFAULT)["party"], "a guess is not called my party"
party.guess = _pg; _r = random.Random(3)
for _ in range(200):
    _f = {p: {"rows": [_g(_r.randrange(9), _r.choice((0, 130)), *_r.choice(((1, None), (2, 1), (3, 2), (None, None))), ago=_r.random() * 90) for _ in range(_r.randrange(14))] if _r.random() < .6 else None, "rank": _r.choice((None, 11, 80)), "name": _r.choice((None, "a", "Vasya")), "guild": _r.randrange(3)} for p in range(1, 11)}
    _o = _say(_f, own=_r.choice((None, [1], [1, 2])), ranked=_r.random()); _in = [i for at in _o for i in at]; assert len(_in) == len(set(_in)) and all(party.SHOW <= p <= 1 and len(at) > 1 and at[-1] - at[0] == len(at) - 1 and at[0] // 5 == at[-1] // 5 for at, (p, _) in _o.items()), _o
_m = {"players": [{"player_slot": i + 123 * (i > 4), "account_id": i + 1, "party_id": (0, 0, 1, 1, None, 2, 2, 2, None, None)[i]} for i in range(10)]}
assert party.check(list(range(1, 11)), [{"at": [0, 1], "p": 1}, {"at": [2, 3], "p": .7}, {"at": [7, 8], "p": .6}], _m) == {"shown": 2, "right": 1, "real": 2, "order": True} and not party.check([2, 1] + [None] * 8, [], _m)["order"]
_was = {k: getattr(_l.st, k, None) for k in ("cached", "score", "changed", "after_match")}; _got = []; _l.st.cached = lambda k: (1, {"match:7": {**_m, "from": "stratz"}, "match:8": _m}.get(k)); _l.st.score = _got.append; _l.st.changed = lambda: _got.append("new"); _l.st.after_match = lambda me, mid: None
view.LAST[0] = None; party.guess = lambda *a, **k: [{"at": [2, 3], "p": .7, "why": ("places",)}, {"at": [8, 9], "p": .7, "why": ("places",)}]
for _i in (7, 8): _l.live, _l.mates = {"ids": list(range(1, 11)), "heroes": [0] * 10, "mine": True, "t": int(time.time())}, [1, 2]; _l.warm(_i); time.sleep(.2)
party.guess = _pg; assert _got == [(2, 1), "new"] and _l.live is None, _got
for k, v in _was.items(): setattr(_l.st, k, v) if v else delattr(_l.st, k)
view.LAST[0] = None; # one history is open, the other hidden: the friend's own match names them both
_h = {1: {"rows": [{"match_id": 7, "start_time": 1000, "duration": 1800, "player_slot": 0, "party": 5, "party_size": 2, "party_at": 0, "with": [1, 2]}]}}; _g = lambda now: [x["at"] for x in party.guess(list(range(1, 11)), [0] * 10, lambda p: _h.get(p, {}), now=now) if x["why"][0] == "games"]
assert _g(90000) == [[0, 1]] and _g(900) == [], "and never by a match that is still to come"
print("party ok")
assert {p["pid"] for p in view.table(_S(), 1, {**_live, "mates": None})["a"][:2]} == {1, 2} and view.table(_S(), 1, {**_live, "mates": []})["a"][0]["party"] is None
_t = view.table(_S(), 1, {**_live, "ids": [None] * 10, "mates": [1, 4]}); assert [p["pid"] for p in _t["a"]] == [1, 4, None, None, None] and _t["a"][1]["slot"] is None, "my party is there before Dota shows the players"
print("live match ok")

_l.live, _l.mates, _l.hist, _l.dry = None, [1, 100], [], True; _l.act("open:live"); assert _l.game == "live" and view.build(_l.st, 1, "me", 30, None, False, _l.s, "live", False, _l.players())["match"]["party"], "in a match the page is there before any player is"
_l.act("mp:0"); _l.live = None
# the own background of the menu: a photo, a broken file, what the mod is told, only the newest stay
import backdrop
from PIL import Image as _I
_h = tempfile.mkdtemp(); _b = _l.bg = backdrop.Backdrop(_h); _I.new("RGBA", (300, 900), (255, 0, 0, 128)).save(_h + "/a b.png"); assert _l.ground() == 0
_l.s = dict(themes.DEFAULT); _l.save = lambda: None; _b.take(_h + "/a b.png", _l.back); assert _l.s["bg"] == 1 and _b.state == "" and _l.ground() == 16 * 2, _l.ground()
_c = _I.open(__import__("io").BytesIO(backdrop.cover(_b.file(1)[0], 640, 360))); assert _c.size == (640, 360) and abs(_c.getpixel((9, 9))[0] - 128) < 4
_I.new("RGB", (1920, 1090)).save(_b.dir + "/2.jpg"); assert _b.poor(1) == (300, 900) and _b.poor(2) is _b.poor(0) is None; _b.screen = 2560, 1440; assert _b.poor(2) == (1920, 1090); os.remove(_b.dir + "/2.jpg")
_l.s["bgdim"] = 3; assert _l.ground() == 2 * 3 + 32; open(_h + "/bad.jpg", "w").write("x"); _b.take(_h + "/bad.jpg", _l.back); assert _b.state == "bad file" and _l.s["bg"] == 1
for _ in range(5): _b.take(_h + "/a b.png", _l.back)
_l.s["bg"] = 3; _b.tidy(3); assert _b.all() == [6, 5, 4, 3]; _l.act("set:bg:0"); assert _l.ground() == 6; _l.act("bgsel:1"); assert _l.s["bg"] == 5
if shutil.which("ffmpeg"):
    import subprocess; subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=300x400:r=50:d=1", _h + "/v.gif"], check=True); _b.take(_h + "/v.gif", _l.back); assert _b.file(_l.s["bg"])[1] and _l.ground() % 2 == 1 and _b.small(_l.s["bg"]).size == (960, 540)
shutil.rmtree(_h); print("menu background ok")
