"""Local service for the Dota menu panel (127.0.0.1 only). The mod sends actions in image URLs and shows the returned pictures.
Nothing here reads the Dota client, and nothing is loaded unless the panel is open or a match has just ended."""
import collections, copy, functools, glob, json, os, re, struct, subprocess, sys, threading, time, traceback, urllib.parse, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import backdrop, hw, party, render, skins, theme_css, themes, view
from roles_model import history
from data import HOME, WINDOWS, Store, my_id, parse_find, parse_id, summary, won

PORT = int(os.environ.get("GEM_PORT", 27140))


LOG = os.path.join(HOME, "events.jsonl")
AUTOEXEC = glob.glob(os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/cfg"))
MARK = "// d2-overplus hotkey"


def event(kind, /, **kw):
    """One JSON line per event, kept for later tuning. Two files of at most 5 MB. No player ids or names."""
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 5e6:
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a") as f:
            f.write(json.dumps({"t": time.strftime("%F %T"), "e": kind, **kw}, ensure_ascii=False) + "\n")
    except OSError as e:
        print("log:", e, flush=True)


def drop_binds(folder=None):
    """Takes our old lines out of autoexec.cfg: the mod binds the chosen keys itself (opBind in overplus.src.js). Every other line stays."""
    p = os.path.join(folder or (AUTOEXEC[0] if AUTOEXEC else ""), "autoexec.cfg"); old = open(p, encoding="utf-8", errors="surrogateescape").read() if os.path.exists(p) else ""
    if MARK in old:
        with open(p + ".tmp", "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("".join(l for l in old.splitlines(True) if MARK not in l))
        os.replace(p + ".tmp", p)


@functools.lru_cache(256)
def number_png(v):
    """0..99999 as picture size (w = v%100+1, h = v//100+1): the mod cannot read text answers."""
    w, h = v % 100 + 1, v // 100 + 1
    ch = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress((b"\0" * (4 * w + 1)) * h)) + ch(b"IEND", b"")


BAR_POS = os.path.expanduser("~/.local/share/d2-overplus/bar.json")
NEWS = os.environ.get("GEM_ROOT") and os.path.join(os.environ["GEM_ROOT"], "update.json")
GEM_POS = os.path.expanduser("~/.local/share/d2-overplus/gem.json")


HINT = threading.Event()


def restart_dota():
    """Asked for by the player's own click in the menu ("Перезапустить Доту"); the mod does not ask during a match. KillMode: or systemd stops the new Dota when the script ends."""
    if "GEM_RUN" in os.environ:       # installed by app/gem.py; a group of its own outlives this service
        subprocess.Popen([sys.executable, "-X", "utf8", os.environ["GEM_RUN"], "restart"], **({"creationflags": 0x01000200} if os.name == "nt" else {"start_new_session": True})); return
    subprocess.Popen(["systemd-run", "--user", "--collect", "--quiet", "-p", "KillMode=process", os.path.expanduser("~/.local/bin/dota-restart")])


class App:
    foes, live, up = [], None, {}

    def __init__(self, store, me):
        self.st, self.me, self.s = store, me, themes.load()
        self.sel, self.want, self.settings, self.lock, self.v = "me", None, False, threading.RLock(), None
        skins.told = event; self.sk = skins.Skins()
        self.days = WINDOWS[self.s["period"]]; self.cpu, self.gpu = hw.Cpu(), hw.Gpu()
        self.fresh, self.seen = False, 0.0                                 # seen: when Dota last asked for anything
        self.tab = False                                                   # the settings were opened from the skins
        self.game, self.hist, self.dry = None, [], False                   # game = (match id, whose place) of the match page; hist = pages to go back to
        self.pages, self.doing, self.hint, self.q, self.drawn, self.order = collections.OrderedDict(), {}, None, 0, 0, threading.Condition()
        self.bg = backdrop.Backdrop(HOME, self.stir, event)
        self.mates, self.turns = None, 0                                   # mates: my party, None = Dota has not said; turns: how often the match that is on or the party has changed
        self.end = {}; self.given, self.done, self.told, store.wake = None, None, False, HINT.set          # given: the picture the mod has now; told: the game itself has named the match that ended

    def go(self, sel="me", want=None, game=None, keep=False):
        """Another page. keep: the present one can be returned to."""
        self.hist = (self.hist + [(self.sel, self.want, self.game)])[-12:] if keep else []
        self.sel, self.want, self.game, self.settings = sel, want, game, False

    def stir(self): self.turns += 1

    def news(self):
        """What app/gem.py says about versions, for the settings."""
        was = 0
        while NEWS:
            try:
                if (at := os.stat(NEWS).st_mtime_ns) != was:
                    with open(NEWS, encoding="utf-8") as f: self.up = json.load(f)
                    was = at; self.stir()
            except (OSError, ValueError): pass
            time.sleep(1)

    def back(self, n):
        """A new background of the menu is ready."""
        with self.lock: self.s["bg"] = n; self.save(); self.bg.tidy(n)

    def ground(self):
        """The background for the mod: 0 = Dota's own, else video + 2 * (darkness + 4 * (being made + 2 * number))."""
        f = self.bg.file(self.s["bg"]); return (f[1] if f else 0) + 2 * (self.s["bgdim"] + 4 * ((self.bg.state in ("pick", "work")) + 2 * (self.s["bg"] % 600 + 1 if f else 0)))

    def save(self):
        if not self.dry: themes.save(self.s)

    def games(self):
        """The games in the strip of the open page."""
        v = self.v
        return dict(v["card"]["windows"])[v["days"]]["rows"][:20] if v and not v["settings"] and not v["match"] else []

    bind = ""
    def act(self, a):
        k, _, rest = a.partition(":"); self.bind = rest if k == "bind" and rest in ("key", "ovkey") and rest != self.bind else ""      # waiting for a key
        if k in ("open", "sel", "match", "mp", "back", "find", "live"): self.tab = False
        if k == "open":                              # the panel comes back on the page it was closed on; after a start of Dota on the first one
            self.me = my_id() or self.me
            if rest == "start":
                self.go(); self.days = WINDOWS[self.s["period"]]
            if rest == "live":                      # the first opening in a match, also before Dota has shown any of its players
                if not self.players(): self.live = {"ids": [None] * 10, "heroes": [0] * 10, "mine": True, "t": int(time.time())}
                self.go(game="live"); self.days = WINDOWS[self.s["period"]]
            self.settings = {"settings": True, "overlay": "overlay", "menubg": "menubg"}.get(rest, False)
        elif k == "sel":
            if rest[:1] == "w": rest = (self.v or {}).get("slots", {}).get(rest, "me")      # a card of the pick screen names the place, the list has its own order
            self.go(rest, keep=self.game == "live")
        elif k == "match" and rest.isdigit():        # one of the last 20 games on the open page
            rows = self.games()
            if int(rest) < len(rows): self.go(self.sel, self.want, (rows[int(rest)]["match_id"], rows[int(rest)]["player_slot"]), True)
        elif k == "mp" and rest.isdigit() and self.v and self.v["match"] and not self.settings:      # a player of the open match
            i = int(rest); t = self.v["match"]["teams"]; p = (t[i // 5]["players"] if t and i < 10 else [])[i % 5:][:1]
            if p and p[0]["pid"]:
                pid = p[0]["pid"]; key = next((x for x, y in self.v["pids"].items() if y == pid and x != "x"), None)
                self.go(key or "x", None if key else pid, None, True)
        elif k == "back" and self.hist:
            self.sel, self.want, self.game = self.hist.pop(); self.settings = False
        elif k == "live":
            if self.players(): self.go(game="live")
        elif k == "days" and rest in ("7", "30", "180"):
            self.days = int(rest)
        elif k == "gear":
            self.settings = rest == "skins" or self.settings != True      # from the overlay page back to the settings; from the skins only there
            self.tab = rest == "skins"
        elif k == "find":
            kind, n = parse_find(rest) or ("", None)
            self.go(*(("me", None, (n, None)) if kind == "match" else ("x", n)), keep=not self.settings)
        elif k == "set":
            name, _, i = rest.partition(":")
            if name == "zoom" and i.isdigit() and int(i) < len(themes.ZOOMS):
                return self.act(f"zoom:{themes.ZOOMS[int(i)]}")
            if (name in themes.PARTS or themes.switch(name)) and not i:      # a part of the bar, a switch: on or off
                i = str(1 - self.s[name])
            if name in self.s and i.isdigit() and int(i) < themes.limit(name):
                self.s[name] = int(i)
                if self.s["ovkey"] == self.s["key"] + 1:                # one key cannot do both: the last choice wins, the bar gives way
                    self.s["ovkey"] = 0
                if name in ("theme", "accent") and self.s[name] == themes.limit(name) - 1 and not self.dry: self.dress()
                if name == "lowpoly" and not self.dry:                  # not when the page is only drawn in advance for a button under the cursor: the map went off while the setting stayed on (2026-12-27). Ten seconds of work: not in the way of the click
                    threading.Thread(target=self.sk.low, args=(self.s[name],), daemon=True).start()
                if name == "period":
                    self.days = WINDOWS[self.s["period"]]
                self.save()
        elif k == "own" and (m := re.fullmatch(r"([ta]):([0-9a-f]{6})", rest)):      # an own theme or accent: taken at once, with a new number so that the mods fetch it
            name = {"t": "theme", "a": "accent"}[m[1]]; self.s["own" + name] = int(m[2], 16); self.s[name] = themes.limit(name) - 1; self.s["ownrev"] = self.s["ownrev"] % 99 + 1; self.save()
            if not self.dry: self.dress()
        elif k == "zoom" and rest.isdigit():
            self.s["zoom"] = max(themes.ZOOM[0], min(themes.ZOOM[1], int(rest))); self.save()
        elif k in ("overlay", "menubg"):
            self.settings = k
        elif k == "update" and not self.dry and self.up:                 # app/gem.py does the work: "look" asks for news, an empty file for the version itself
            go = {"new": "", "fail": "", "": "look"}.get(self.up.get("state", ""))
            if go is not None:
                with open(NEWS[:-5] + ".go.tmp", "w") as f: f.write(go)
                os.replace(NEWS[:-5] + ".go.tmp", NEWS[:-5] + ".go"); self.up = {**self.up, "state": "look" if go else "load", "pc": 0}
        elif k == "bgpick" and not self.dry:
            self.bg.pick(self.back)
        elif k == "bgsel" and rest.isdigit() and int(rest) < len(self.bg.shown()):
            self.s["bg"] = self.bg.shown()[int(rest)]; self.save()
        elif k == "preset" and rest.isdigit() and int(rest) < len(themes.PRESETS):
            self.s.update(list(themes.PRESETS.values())[int(rest)]); self.save()
        elif k == "home":
            self.move(-1, -1, "m"); self.move(-1, -1, "p"); self.move(-1, -1, "g")

    def turn(self, q):
        """Quick clicks arrive on separate connections: number q waits a moment for q - 1, so that they are carried out in the order of the clicks."""
        with self.order:
            self.order.wait_for(lambda: not 0 < self.q < q - 1, 2)

    def after(self, q):
        """A question about page number q waits until that page is drawn: the mod shows a slow picture after a second even if it has not come."""
        with self.order:
            self.order.wait_for(lambda: self.drawn >= q, 3)

    def panel(self, a, zoom=None, q=0):
        """zoom: the corner is being dragged, so the same page is drawn at a passing size and nothing is saved. q = 0: the closed menu takes the picture in advance."""
        with self.lock:
            if zoom and self.v:
                return render.png(render.draw(self.v, {**self.s, "zoom": max(themes.ZOOM[0], min(themes.ZOOM[1], zoom))}))
            if a == "open:start": self.drawn = 0      # Dota has been started anew and counts its pages from 1 again
            if q and (q, a) == self.done and not a.startswith("open"): a = ""      # Dota asks for the picture of the last click once more when the panel is shown again: a switch would turn by itself (seen 2026-12-27)
            elif q: self.done = q, a
            t = time.time(); self.act(a); hit = self.key() in self.pages
            with self.order: self.q = q or self.q; self.order.notify_all()
            if hit and a.startswith("open"): self.fresh = True; HINT.set()
            self.v, out = self.page_of()
            with self.order: self.drawn = q or self.drawn; self.order.notify_all()
            event("panel", a="find" if a.startswith("find") else a, ms=round(1000 * (time.time() - t)), ready=hit, loading=self.loading())
            self.given = out; return out

    def same(self, a, q):
        """The panel opens with the picture it already has: 1 = that one is still right, 0 = it has to take the new one."""
        with self.lock:
            had = self.given; return int(self.panel(a, None, q) == had)

    def warm(self, mid):
        """A match has ended. draft.py names it as soon as the score is on the screen (0 = a match no source will ever have); the mod's own word comes later, when the player is back in the menu."""
        with self.lock:
            live = self.players(); found = live and any(live["ids"]) and (live["ids"], view.parties(self.st, self.me, live)); self.live = None
            if self.game == "live": self.go()
        if mid is None and self.told: self.told = False; return 0
        self.told = mid is not None
        if mid: self.over(mid=mid, live=live)
        if mid != 0: threading.Thread(target=self.ended, args=(mid or 0, found), daemon=True).start()
        return 0

    def score(self, win, dur, text):
        """The scoreboard at the end of a match, from the mod: ten times hero.kills.deaths.assists.last hits.gold.experience a minute, Radiant first."""
        rows = [[int(x) for x in p.split(".")] for p in text.split(",")]
        if win in (2, 3) and 0 < dur < 36000 and len(rows) == 10 and all(len(r) == 7 and all(0 <= x < 10 ** 6 for x in r) for r in rows): self.over(live=self.players(), win=win, dur=dur, rows=rows)
        return 0

    def over(self, **kw):
        """Two messages make a finished match: its number comes from draft.py, the score from the mod, in any order. Both here: the game is in everybody's list, minutes before any site knows it."""
        with self.lock:
            now = time.time(); e = self.end = {**(self.end if now - self.end.get("t", 0) < 120 else {}), **{k: v for k, v in kw.items() if v}, "t": now}
            if not all(e.get(k) for k in ("mid", "live", "rows")): return
            self.end = {}
        if not all(e["live"]["ids"]): return event("score", known=sum(map(bool, e["live"]["ids"])))      # bots have no account: a game with them is not in anybody's statistics. In a real match all ten are known by its end
        live = e["live"]; mates = {self.me, *(live.get("mates") or [])}; size = sum(p in mates for p in live["ids"] if p); names = lambda a: self.st.player(a) if a else {}
        keys = "hero_id", "kills", "deaths", "assists", "last_hits", "gold_per_min", "xp_per_min"
        ps = [{**{k: v or (None if k.endswith("min") else 0) for k, v in zip(keys, r)}, "account_id": a, "player_slot": i if i < 5 else 123 + i, "personaname": (names(a).get("profile") or {}).get("personaname"), "rank_tier": names(a).get("rank_tier"),
               "party_size": size if a and a in mates and live.get("mates") is not None else None} for i, (a, r) in enumerate(zip(live["ids"], e["rows"]))]
        self.st.game_over({"from": "game", "match_id": e["mid"], "radiant_win": e["win"] == 2, "start_time": int(e["t"]) - e["dur"], "duration": e["dur"], "players": ps}); event("score", known=sum(map(bool, live["ids"])))

    def ended(self, mid, found):
        """Loads the finished match; its real parties then tell how good the guesses were (OpenDota does not know them reliably). Only the numbers are kept."""
        self.st.after_match(self.me, mid); m = found and mid and self.st.cached(f"match:{mid}")[1]
        if m and m.get("from") == "stratz": r = party.check(*found, m); event("party_check", **r); self.st.score((r["shown"], r["right"])); self.st.changed()

    def loading(self):
        return bool(self.v) and (sum(r["hidden"] == themes.tr(self.s, "загрузка") for r in self.v["rows"].values()) + bool(self.v["match"] and self.v["match"]["state"] == "loading"))

    def key(self):
        return repr((self.bind, self.me, self.sel, self.want, self.game, self.days, self.settings, self.tab, repr(self.live), repr(self.mates), repr(self.up), self.bg.look(), bool(self.hist), sorted(self.s.items()), self.st.version, int(time.time() / 600)))

    def page_of(self):
        """(what is on the page, its picture). Ready pages are kept for ten minutes; a page being drawn right now by the other thread is waited for, not drawn twice."""
        key = self.key(); other = self.doing.get(key)
        if other: other.wait(2)
        if key in self.pages:
            self.pages.move_to_end(key); return self.pages[key]
        done = self.doing[key] = threading.Event()
        try:
            v = view.build(self.st, self.me, self.sel, self.days, self.want, self.settings, self.s, self.game, bool(self.hist), self.players()); v["tab"], v["bg"], v["update"], v["live"], v["bind"] = self.tab, self.bg, self.up, self.away(), self.bind; out = v, render.png(render.draw(v, self.s))
            if not (getattr(self.st, "tl", None) and getattr(self.st.tl, "missed", False)) and self.key() == key:
                self.pages[key] = out
                while len(self.pages) > 40: self.pages.popitem(last=False)
            return out
        finally:
            self.doing.pop(key, None); done.set()

    def prepare(self, a):
        """The cursor rests on a button: draw the page behind it now. Only the newest wish counts, nothing is saved, OpenDota is never asked."""
        self.hint = a; HINT.set(); return 0

    def hello(self):
        """Dota asks for something. After a long silence it has just been started: look for new games now, not when the panel opens."""
        if time.time() - self.seen > 600: self.fresh = True; HINT.set()
        self.seen = time.time()

    def prepare_loop(self):
        first = True
        while True:                                      # wakes for a wish, for new data, when the ages on the page change (every ten minutes), and at once after the start of the service
            woken = first or HINT.wait(min(15, 600 - time.time() % 600 + .05)); HINT.clear(); a, self.hint = self.hint, None; told = a is not None
            if not told: a = "open:" + {True: "settings", "overlay": "overlay", "menubg": "menubg"}.get(self.settings, "main")
            if not woken and time.time() - self.seen > 30: continue                      # Dota is not running
            try:
                if self.s["newyear"] and not told:       # the garland takes over a second to draw for a new colour or size
                    for l in range(3): render.garland_png(themes.palette(self.s)["ac"], self.s["zoom"], l)
                if self.fresh:                           # the menu opened with a ready picture: now look whether its data has grown old
                    self.fresh = False; self.st.tl.spare = False
                    with self.lock: view.build(self.st, self.me, self.sel, self.days, self.want, False, self.s, self.game)
                with self.lock: c = copy.copy(self); c.s, c.hist, c.lock, c.dry = dict(self.s), list(self.hist), threading.RLock(), True
                c.st.tl.spare, c.st.tl.missed = True, False
                if (a or "").split(":")[0] in ("open", "sel", "days", "gear", "overlay", "menubg", "bgsel", "back", "live", "match", "mp", "set", "preset"): c.act(a); c.v, _ = c.page_of()
                if first: first = False; c.act("match:0"); c.page_of()                   # the newest match too: the first match page is slow only because its item pictures are read from the disk
                for _ in range(20):                      # a match that had to be fetched first: draw it as soon as it is here
                    if c.game in (None, "live") or not c.st.tl.missed or HINT.wait(.1): break
                    c.st.tl.missed = False
                    if c.st.detail(c.game[0])[0]: c.page_of(); break
            except Exception: first = False; event("error", path="prepare", tb=traceback.format_exc()[-900:])

    def away(self):
        """A match is on, and the open page is another one."""
        return self.game != "live" and self.players() is not None

    def page(self):
        """Where the panel is, for the mod: page (0 player, 1 settings, 2 overlay, 3 match, 4 background) + 5 * (can go back + 2 * (still loading + 2 * (period + 3 * place in the list)))) + 960 * (there are no numbers: a closed history or still loading) + 10000 * (a match is on and this is not its page)."""
        n = {True: 1, "overlay": 2, "menubg": 4}.get(self.settings, 3 if self.game else 0); rows = [k for k, _ in render.list_rows()]; sel = self.v["sel"] if self.v else ""
        return n + 5 * (bool(self.hist) + 2 * (bool(self.loading()) + 2 * (WINDOWS.index(self.days) + 3 * (rows.index(sel) if sel in rows else 15)))) + 960 * bool(not n and self.v and self.v["card"]["hidden"]) + 10000 * self.away()

    def pool(self, pos, i):
        """Number stream for the draft helper: count, then per hero (id*51 + games up to 50), (winrate*61 + bonus step 0..60)."""
        with self.lock:
            p = view.pool(self.st, self.me, pos)
        nums = [len(p)] + [n for h, g, wr, b in p for n in (h * 51 + min(50, g), wr * 61 + round(b * 10) + 30)]
        return nums[i] if 0 <= i < len(nums) else 0

    def style(self):
        """Look shared by all three modules: theme*100 + accent*10 + corners*2 + language; with own colours in it 1000 * their number too: they are in a file of that name (theme_css.own_files)."""
        with self.lock: s = dict(self.s)      # not while act() still writes the files of an own colour: the mods ask for them as soon as they see the number
        own = s["theme"] == themes.OWN or s["accent"] == themes.OWN_AC
        return own * s["ownrev"] * 1000 + s["theme"] * 100 + s["accent"] * 10 + s["corners"] * 2 + s["lang"]

    def dress(self):
        """Writes the own colours for the mods in the game. A failure leaves them in their usual look, the panel itself is not concerned."""
        try: theme_css.own_files(self.s)
        except Exception as e: event("own colours", err=repr(e)[:200])

    def shade(self, q):
        """A colour as two halves of 12 bits. c0..c6: the look in use, in the order of gen_mod's pal; s0..s5: accents that go with the theme (themes.ideas); t0, a0: the picks themselves."""
        k, i = q["i"][0], int(q["i"][1:]); c = themes.palette(self.s)[theme_css.PAL[i]] if k == "c" else themes.ideas(self.s)[i] if k == "s" else themes.rgb("%06x" % self.s["ownaccent" if k == "a" else "owntheme"]); n = c[0] << 16 | c[1] << 8 | c[2]
        return n & 4095 if q.get("w") == "1" else n >> 12

    def look(self):
        """What a picture of the service shows by itself but the skins section has to be told: font + 4 * how see-through the panel is."""
        return self.s["font"] + 4 * self.s["opacity"]

    def bar(self, k):
        """Numbers for the bar: 0, 1, .. = the settings the mod needs (themes.overlay_groups); mx..gy = places; rev changes when anything does."""
        if k == "rev":
            return zlib.crc32(json.dumps([self.s, self.places()], sort_keys=True).encode()) % 9999
        if k.isdigit():
            n, m = 0, 1
            for x, lim in themes.overlay_groups()[int(k)]:
                n += self.s[x] * m; m *= lim
            return n
        return self.places().get(k[0], {}).get(k[1], 9999)

    def overlay(self, q):
        """The bar itself. FPS and ping come from the game, the rest is read here, and only what is shown."""
        s = dict(self.s); n = lambda k: int(q[k]) if q.get(k, "").isdigit() else None; v = {"fps": n("f"), "ping": n("p")}
        for on, a, b, dev in (("ovcpu", "cpu", "cput", self.cpu), ("ovgpu", "gpu", "gput", self.gpu)):
            x = dev.read() if s[on] else None
            if x: v[a], v[b] = x[0], x[1] or None
        if s["ovram"] or s["ovvram"]:
            m = hw.memory(self.gpu); v["ram"], v["vram"] = m // 100, None if m % 100 == 99 else m % 100
        return render.png(render.bar(s, v, max(.5, min(3, (n("k") or 100) / 100))))

    def pill(self, right, k):
        with self.lock:
            rows = self.st.matches(self.me)
        rows = rows if isinstance(rows, list) else []; d = summary(rows, WINDOWS[self.s["period"]])
        return render.png(render.pill(self.s, d["wr"], d["games"], [won(r) for r in rows[:10]], right, k))

    def form(self, k):
        """Wins of the last 20 games on the open page, ten per number, the first game in the lowest bit, with a 1 on top to keep the count."""
        rows = self.games()
        v = 1
        for r in reversed(rows[10 * k:10 * k + 10]): v = v * 2 + won(r)
        return v

    def places(self):
        try: return {k: v for k, v in json.load(open(BAR_POS)).items() if isinstance(v, dict) and all(isinstance(v.get(c), int) and 0 <= v[c] <= 1000 for c in "xy")}
        except (OSError, ValueError, AttributeError): return {}

    def button(self, k):
        """Where the user has put the Gem button, per mille of the screen."""
        try:
            return max(0, min(950 if k == "y" else 1000, int(json.load(open(GEM_POS))[k])))      # lower the button would be off the screen
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            return 9999

    def team(self, text):
        """The enemy players of the draft in slot order (SteamIDs the game itself gives to its panels): load their public matches at once."""
        self.foes = [parse_id(x) for x in text.split(",")][:5]
        with self.lock:
            for p in self.foes:
                if p: self.st.matches(p)
        event("draft_team", known=sum(p is not None for p in self.foes))
        return len(self.foes)

    def players(self):
        """The match that is on now, None after two hours: Dota was closed in the middle of it."""
        return {**self.live, "mates": self.mates} if self.live and time.time() - self.live["t"] < 7200 else None

    def roster(self, text, heroes, mine):
        """All ten players of the draft, Radiant first, and their heroes (0 = not picked yet): loads everybody's public matches. mine: I play for Radiant. Without text only the number of what who() shows now."""
        if text:
            ids, hs = ([(int(x) if x.isdigit() else 0) for x in t.split(",")][:10] for t in (text, heroes)); ids = [parse_id(str(x)) if x else None for x in ids] + [None] * (10 - len(ids)); hs += [0] * (10 - len(hs))
            was = self.players()
            if was and any(was["ids"]) and all(n is None or n == o for n, o in zip(ids, was["ids"])):      # Dota builds its screens anew after the picks, and the helper starts without a memory: it knows less than we do. A match that is over is forgotten in warm()
                mine = mine if any(ids) else was["mine"]; ids = was["ids"]; hs = [h or o for h, o in zip(hs, was["heroes"])]
            if not self.live or self.live["ids"] != ids: event("live", known=sum(p is not None for p in ids))
            self.live = {"ids": ids, "heroes": hs, "mine": mine, "t": self.live["t"] if self.live and self.live["ids"] == ids else int(time.time())}
            self.turns += 1
            with self.lock:
                for p in filter(None, ids): self.st.matches(p); self.st.player(p)
            self.prepare("open:live")
        elif heroes and self.live and len(hs := [int(x) if x.isdigit() else 0 for x in heroes.split(",")]) == 10 and (new := [h or old for h, old in zip(hs, self.live["heroes"])]) != self.live["heroes"]:      # from the match itself: the last picks and swaps, see gbHeroes()
            self.live = {**self.live, "heroes": new}; self.turns += 1; event("live_heroes", known=sum(map(bool, new))); self.prepare("open:live")
        return zlib.crc32(repr((self.live, self.mates, self.st.version, sorted(self.s.items()))).encode()) % 9999

    def party(self, text):
        """My own party as Dota's menu shows it (SteamIDs), sent when it changes; empty: I am alone."""
        got = sorted({p for p in (parse_id(x) for x in text.split(",")[:6]) if p}); got = got if len(got) > 1 else []
        if got != self.mates:
            self.mates = got; self.turns += 1; event("party", size=len(got))
            with self.lock:
                for p in got: self.st.matches(p); self.st.player(p)
        return len(got)

    def who(self, i, k, slim=False):
        live = self.players(); ok = live and 0 <= i < 10
        with self.lock:
            d = view.who(self.st, live["ids"][i] if ok else None, live["heroes"][i] if ok else 0, WINDOWS[self.s["period"]], self.s)
            if ok and self.s["party"]: d.update(next(({"party": q["party"], "sure": q["p"] == 1} for t in view.table(self.st, self.me, live).values() for q in t if q["slot"] == i), {}))
        return render.png(render.who(self.s, d, k, slim))

    def prior(self, i, k):
        """Role shares of an enemy from past games: k=0 carry*100+mid, k=1 offlane*100+support. 0 = loading, 9999 = nothing to go by."""
        p = self.foes[i] if 0 <= i < len(self.foes) else None
        rows = self.st.matches(p) if p else []
        if rows is None:
            return 0
        h = history(rows)
        return 9999 if not h else min(9998, max(1, h[2 * k] * 100 + min(99, h[2 * k + 1])))

    def move(self, x, y, w=None):
        if w in ("m", "p", "g"):                     # the bar: menu, picks, match
            d = {k: v for k, v in self.places().items() if k != w}
            if 0 <= x <= 1000 and 0 <= y <= 1000: d[w] = {"x": x, "y": y}
            with open(BAR_POS + ".tmp", "w") as f: json.dump(d, f)
            os.replace(BAR_POS + ".tmp", BAR_POS)
            return 1
        if x < 0:                                    # back to the usual place
            if os.path.exists(GEM_POS): os.remove(GEM_POS)
            return 0
        with open(GEM_POS + ".tmp", "w") as f: json.dump({"x": x, "y": y}, f)
        os.replace(GEM_POS + ".tmp", GEM_POS)
        return 1

    def tip(self, i):
        with self.lock:
            rows = self.games()
            if not 0 <= i < len(rows):
                return number_png(0)
            return render.png(render.tip(rows[i], view.best_role(rows[i]), won(rows[i]), self.s))

    def state(self):
        """Data version (0..276), then New Year mode and language packed into one number below 10000."""
        s = self.s
        return ((self.st.version + self.turns) % 277 * 3 + s["newyear"]) * 2 + s["lang"]


class Handler(BaseHTTPRequestHandler):
    app, timeout = None, 30                # a connection nobody speaks on does not keep its thread for ever

    def do_GET(self):
        # a web page open in the user's browser can ask this address too, and half of the paths change something. A browser names itself in the first header, Dota and our own programs do not send them
        if self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin") or self.headers.get("Host", "127.0.0.1").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"): return self.send_error(403)
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        self.app.hello(); kind = "image/png"
        try:
            if u.path == "/panel.png":
                n = int(q["q"]) if q.get("q", "").isdigit() else 0
                if n: self.app.turn(n)
                body = self.app.panel(q.get("a", ""), int(q["z"]) if q.get("z", "").isdigit() else None, n)
            elif u.path == "/open.png":
                n = int(q.get("q", 0)); self.app.turn(n); body = number_png(self.app.same(q.get("a", ""), n))
            elif u.path.startswith("/sk/"):
                body = skins.reply(self.app.sk, u.path, q, restart_dota)
            elif u.path == "/tip.png":
                body = self.app.tip(int(q.get("i", -1)))
            elif u.path == "/pre.png":
                body = number_png(self.app.prepare(q.get("a", "")[:60]))
            elif u.path == "/page.png":
                self.app.after(int(q.get("q", 0)))
                body = number_png(self.app.page())
            elif u.path == "/state.png":
                body = number_png(self.app.state())
            elif u.path == "/garland.png":
                body = render.garland_png(themes.palette(self.app.s)["ac"], self.app.s["zoom"], int(q.get("l", 0)))
            elif u.path == "/flake.png":
                body = render.flake(int(q.get("l", 0)) % 3)
            elif u.path == "/key.png":
                body = number_png(self.app.s["key"])
            elif u.path == "/style.png":
                body = number_png(self.app.style())
            elif u.path == "/shade.png":
                body = number_png(self.app.shade(q))
            elif u.path == "/try.png":                       # ?t= or ?a=rrggbb: a small page in the colours that this pick would make
                s = {**self.app.s, **{"own" + n: int(q[n[0]], 16) for n in ("theme", "accent") if n[0] in q}, **{n: themes.limit(n) - 1 for n in ("theme", "accent") if n[0] in q}}
                if "t" in q: s["accent"] = 0
                body = render.png(render.trial(s, max(.25, min(3, int(q.get("k", 100)) / 100))))
            elif u.path == "/look.png":
                body = number_png(self.app.look())
            elif u.path == "/gem.png":
                body = render.png(render.gem(themes.palette(self.app.s)["ac"], max(16, min(200, int(q.get("s", 40)))), int(q.get("l", 0))))
            elif u.path == "/ov.png":
                body = self.app.overlay(q)
            elif u.path == "/tabs.png":
                body = render.png(render.tabs(self.app.s, max(.25, min(3, int(q.get("k", 100)) / 100))))
            elif u.path == "/pill.png":
                body = self.app.pill(q.get("r") == "1", max(.5, min(3, int(q.get("k", 100)) / 100)))
            elif u.path == "/zoom.png":
                body = number_png(self.app.s["zoom"])
            elif u.path == "/form.png":
                self.app.after(int(q.get("q", 0)))
                body = number_png(self.app.form(int(q.get("k", 0)) & 1))
            elif u.path == "/button.png":
                body = number_png(self.app.button(q.get("k", "")))
            elif u.path == "/bar.png":
                body = number_png(self.app.bar(q.get("k", "m")))
            elif u.path == "/move.png":
                body = number_png(self.app.move(int(q.get("x", -1)), int(q.get("y", -1)), q.get("w")))
            elif u.path == "/team.png":
                body = number_png(self.app.team(q.get("a", "")))
            elif u.path == "/bg.png":
                body = number_png(self.app.ground())
            elif u.path in ("/bg.jpg", "/bg.webm"):
                f = self.app.bg.file(self.app.s["bg"])
                if not f or f[1] != (u.path == "/bg.webm"): return self.send_error(404)
                if f[1]: body, kind = open(f[0], "rb").read(), "video/webm"
                else: wh = self.app.bg.screen = tuple(max(320, min(7680, int(q.get(k, d)))) for k, d in (("w", 1920), ("h", 1080))); body, kind = backdrop.cover(f[0], *wh), "image/jpeg"
            elif u.path == "/party.png":
                body = number_png(self.app.party(q.get("a", "")))
            elif u.path == "/live.png":
                body = number_png(self.app.roster(q.get("a", ""), q.get("h", ""), q.get("m") == "1"))
            elif u.path == "/who.png":
                body = self.app.who(int(q.get("i", -1)), max(.5, min(3, int(q.get("k", 100)) / 100)), q.get("s") == "1")
            elif u.path == "/prior.png":
                body = number_png(self.app.prior(int(q.get("i", -1)), int(q.get("k", 0)) & 1))
            elif u.path == "/pool.png":
                body = number_png(self.app.pool(int(q.get("pos", 1)), int(q.get("i", 0))))
            elif u.path == "/warm.png":                      # a match has just ended: get its data ready
                body = number_png(self.app.warm(int(q["m"]) if q.get("m", "").isdigit() else None))
            elif u.path == "/score.png":
                body = number_png(self.app.score(int(q.get("w", 0)), int(q.get("t", 0)), q.get("d", "")))
            elif u.path == "/log.png":
                event("mod", m=q.get("m", "")[:900]); body = number_png(0)
            else:
                return self.send_error(404)
        except Exception:
            event("error", path=u.path, tb=traceback.format_exc()[-1500:]); return self.send_error(500)
        try:
            self.send_response(200)
            for k, v in (("Content-Type", kind), ("Cache-Control", "no-store"), ("Content-Length", str(len(body)))):
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)
        except ConnectionError:
            pass

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    me = my_id()
    if not me:
        sys.exit("no Steam account with Dota found")
    st = Store(); st.log = event; st.art = render.get_items; st.start_worker(); threading.Thread(target=render.get_items, daemon=True).start()
    Handler.app = App(st, me); threading.Thread(target=Handler.app.dress, daemon=True).start(); threading.Thread(target=Handler.app.prepare_loop, daemon=True).start(); threading.Thread(target=Handler.app.news, daemon=True).start()
    drop_binds(); event("start")
    ThreadingHTTPServer.request_queue_size = 128      # Python's own 5 is less than one row of pictures: the rest waited a whole second to be let in
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
