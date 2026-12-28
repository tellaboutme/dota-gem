"""Player data for the Dota menu panel: STRATZ (all players in one request), OpenDota for the rest and as the fallback. Public match history only."""
import collections, glob, http.client, json, os, queue, re, sqlite3, threading, time, urllib.request
import stratz_players

HOME = os.path.expanduser("~/.local/share/d2-overplus")
API = "https://api.opendota.com/api"
FIELDS = "hero_id start_time duration kills deaths assists party_size last_hits gold_per_min xp_per_min lane_role game_mode lobby_type".split()
WINDOWS = (7, 30, 180)
MINUTE = 50                  # OpenDota free tier: 60 requests a minute, 3000 a day; ten players of a match may be asked for at once
PATIENCE = 1.5               # seconds that STRATZ gets before OpenDota is asked beside it
TTL = {"matches": 1800, "peers": 6 * 3600, "player": 86400, "match": 10 ** 9, "shared": 6 * 3600, "heroes": 86400}


def join(new, old):
    """Two lists of one player's games. The rows that are here already win: they may know more (STRATZ tells who was in which party)."""
    rows = {m["match_id"]: m for m in sorted((m for part in (new, old) for m in (part if isinstance(part, list) else ())), key=lambda m: not m.get("game"))}      # what only the game's screen has told gives way to any source
    return sorted((m for m in rows.values() if m["start_time"] > time.time() - (2 if m.get("game") else 181) * 86400), key=lambda m: -m["start_time"])


class Store:
    def __init__(self, path=None):
        os.makedirs(HOME, exist_ok=True)
        self.db = self._open(path or os.path.join(HOME, "cache.db"))
        self.lock, self.net, self.sent, self.blocked = threading.Lock(), threading.Lock(), collections.deque(maxlen=MINUTE), 0.0
        self.log = lambda kind, /, **kw: None; self.want, self.tried = set(), {}
        self.ended, self.wake = threading.Lock(), lambda: None; self.blocked = min(time.time() + 3600, self.cached("pause:opendota")[1] or 0.0)      # a restart of the service does not forget that OpenDota has asked us to wait
        self.jobs, self.queued, self.version, self.failed = None, set(), 0, {}; self.asking = set(); self.quick, self.tl, self.why, self.art, self.retry = None, threading.local(), {}, None, 0

    @staticmethod
    def _open(path):
        """The cache holds nothing that cannot be loaded again: a broken file is put aside, or the service would not start any more. What nobody has asked for in a month goes, or a year of matches would make a gigabyte."""
        for again in (False, True):
            db = sqlite3.connect(path, check_same_thread=False)
            try:
                db.execute("create table if not exists c(k text primary key, t real, v text)")
                if db.execute("pragma quick_check(1)").fetchone()[0] != "ok": raise sqlite3.DatabaseError("broken")
                with db: db.execute("delete from c where t > 0 and t < ? - 86400 * case when k like 'match:%' or k like 'asked:%' then 200 else 30 end", (time.time(),))
                return db
            except sqlite3.DatabaseError as e:
                db.close()
                if again or isinstance(e, sqlite3.OperationalError): raise      # busy, a full disk: the file itself is whole
                os.replace(path, path + ".bad")

    def start_worker(self):
        """From now on get() never waits for the network: it returns what is cached and refreshes in the background."""
        self.jobs, self.quick = queue.Queue(), queue.Queue()                # OpenDota has to wait between requests; STRATZ must not stand in that line
        for q in (*[self.jobs] * 4, *[self.quick] * 4):
            threading.Thread(target=self._work, args=(q,), daemon=True).start()

    def _work(self, jobs):
        while True:
            key, fn = jobs.get()
            try:
                if fn():
                    self.changed()
            except Exception as e:                       # one bad answer must not stop the loader
                self.log("worker_error", job=key.split(":")[0], err=repr(e))
            finally:
                self.queued.discard(key)

    def changed(self):
        self.version += 1; self.wake()

    def later(self, key, fn, line=None):
        if key not in self.queued:
            self.queued.add(key); (line or self.jobs).put((key, fn))

    def cached(self, key):
        with self.lock:
            r = self.db.execute("select t, v from c where k=?", (key,)).fetchone()
        return (r[0], json.loads(r[1])) if r else (0, None)

    def get(self, kind, ident, path):
        """Fresh cache, else network, else stale cache (None if there is nothing at all)."""
        key = f"{kind}:{ident}"
        t, v = self.cached(key)
        if v is not None and time.time() - t < TTL[kind]:
            return v
        if self.spare(v):
            return v
        if self.jobs is None:
            return self._fetch(kind, key, path, v)
        if time.time() >= self.blocked and time.time() - self.failed.get(key, 0) > 60:
            self.later(key, lambda: self._fetch(kind, key, path, v) is not v)
        return v

    def spare(self, v):
        """A page is only being prepared (the cursor is over its button): nothing may be asked for it. A page that lacks something is not kept."""
        if getattr(self.tl, "spare", False):
            self.tl.missed = self.tl.missed or v is None; return True
        return False

    def _turn(self):
        """Waits until OpenDota may be asked. Only the turn is waited for, the questions themselves run side by side."""
        with self.net:
            full = self.sent[0] + 60 - time.monotonic() if len(self.sent) == MINUTE else 0      # monotonic: a clock set back by an hour must not stop the line for an hour
            time.sleep(max(0, full, min(65, self.blocked - time.time()))); self.sent.append(time.monotonic())

    def _fetch(self, kind, key, path, old):
        if self.jobs is not None and time.time() < self.blocked:      # do not hold up the line until the limit is over
            return old
        self._turn(); t0 = time.time()
        try:
            req = urllib.request.Request(API + path, headers={"User-Agent": "curl/8"})
            new = json.load(urllib.request.urlopen(req, timeout=20))
        except (OSError, ValueError, http.client.HTTPException) as e:      # the last one: an answer cut off half-way
            self.failed[key] = time.time(); self.log("load_failed", what=kind, err=repr(e))
            if getattr(e, "code", 0) == 404:
                self.failed[key + ":404"] = time.time()
                if kind == "player":      # unknown there: asked again in a month, there were 158 such questions a day
                    with self.lock, self.db: self.db.execute("replace into c values(?,?,?)", (key, time.time() + 29 * 86400, json.dumps(old or {})))
            if getattr(e, "code", 0) in (403, 429):
                left = e.headers.get("X-Rate-Limit-Remaining-Day", "") if e.headers else ""
                day = left.lstrip("-").isdigit() and int(left) <= 0      # the day's requests are used up (all programs on this address share them): asking every minute only makes it worse
                self.blocked = time.time() + (3600 if day else 900 if e.code == 403 else 65)
                with self.lock, self.db: self.db.execute("replace into c values(?,?,?)", ("pause:opendota", time.time(), json.dumps(self.blocked)))
            return old
        with self.lock, self.db:
            if kind == "matches":
                was = self.db.execute("select v, t from c where k=?", (key,)).fetchone()
                if new or was and was[1] >= t0: new = join(new, was and json.loads(was[0]))      # an empty list = the player has closed his history: nothing older stays, except what STRATZ has told meanwhile
            self.db.execute("replace into c values(?,?,?)", (key, time.time(), json.dumps(new)))
        if kind == "match":
            self._spread([new]); self._learn(new)
        return new

    def _learn(self, m):
        """Every parsed match of mine becomes a new example for roles/check.py and a check of the current guesses."""
        import roles_model as R
        row = R.sample_row(m)
        if not row:
            return
        for t in (row["p"][:5], row["p"][5:]):
            full, blind = R.assign(t, row["dur"])[0], R.picks([p["hero_id"] for p in t])
            self.log("roles", match=row["id"], heroes=[p["hero_id"] for p in t], replay=full, picks_only=[b[0] for b in blind],
                     right=sum(a == b[0] for a, b in zip(full, blind)))
        with open(os.path.join(HOME, "role_sample.jsonl"), "a+") as f:
            f.seek(0)
            if not any(l.startswith(f'{{"id": {row["id"]},') for l in f):
                f.write(json.dumps(row) + "\n")

    def _list(self, pid): return f"/players/{int(pid)}/matches?date=180&significant=0&" + "&".join("project=" + f for f in FIELDS)

    def matches(self, pid):
        if self.jobs is None or not stratz_players.ready() or time.time() - self.tried.get(pid, 0) < 300:      # STRATZ has just failed for this player
            return self.get("matches", f"v5:{pid}", self._list(pid))
        t, v = self.cached(f"matches:v5:{pid}")
        if (v is None or not -60 < time.time() - t < TTL["matches"]) and not self.spare(v):
            if int(pid) not in self.asking: self.want.add(int(pid)); self.later("bulk", self._bulk, self.quick)
        return v

    def _again(self, pids):
        """STRATZ has failed for these players: ask once more a little later, four times in a row at most."""
        self.retry += 1
        if self.jobs is None or self.retry > 4: return
        def ask(): self.want.update(pids); self.later("bulk", self._bulk, self.quick)
        t = threading.Timer(10 * self.retry, ask); t.daemon = True; t.start()

    def _beside(self, pids, got):
        """STRATZ is slow or down (28.12.2026: 43 s, then "no list" for 8 of 9): whoever has nothing to show yet comes from OpenDota meanwhile. Parties are added when STRATZ answers."""
        ask = lambda p, k: p not in got and self._fetch("matches", k, self._list(p), None) is not None
        for p in pids if self.jobs is not None and time.time() >= self.blocked else ():
            if p not in got: self.later(k := f"matches:v5:{p}", lambda p=p, k=k: ask(p, k))

    def _bulk(self):
        """Everyone the panel is waiting for. Older rows stay: each source misses some games."""
        time.sleep(.05)                                  # the panel names its players one by one
        done = False
        while pids := sorted(self.want - self.asking):
            self.want -= set(pids); self.asking |= set(pids); self.queued.discard("bulk"); done = True; t0 = time.time()      # whoever is named from now on is asked for at once, beside these
            try:
                here = {p: self.cached(f"matches:v5:{p}") for p in pids}
                since = {p: t - 2 * 86400 for p, (t, v) in here.items() if v and t and "with" in v[-1]}      # only what is new: two days back also catches games the source learned late. A list that OpenDota began has no parties: all of it again
                there = set(); beside = threading.Timer(PATIENCE, self._beside, ([p for p in pids if not here[p][1]], there)); beside.daemon = True; beside.start()
                def show(got): self._keep(list(got), got, t0); there.update(p for p in got if not got[p].get("failed")); self.changed()
                got = stratz_players.fetch(pids, since, show=show); there.update(p for p in pids if not got[p].get("failed")); self._keep(pids, got, t0); self._late(pids)
                bad = [p for p in pids if got[p].get("failed")]
                for p in bad: self.tried[p] = time.time()      # the next look goes to OpenDota
                if bad: self._again(bad); self.log("load_failed", what="stratz", err=got[bad[0]]["failed"])
                else: self.retry = 0
                self.log("bulk", players=len(pids), failed=len(bad), ms=round(1000 * (time.time() - t0)))
            finally: self.want -= set(pids); self.asking -= set(pids)
        return done

    def _keep(self, pids, got, t0):
        with self.lock, self.db:
            for p in pids:
                g = got[p]
                if g.get("failed") and not g["matches"]: continue
                old = self.db.execute("select v from c where k=?", (f"matches:v5:{p}",)).fetchone()
                rows = {m["match_id"]: m for m in (json.loads(old[0]) if old else []) or [] if isinstance(m, dict) and m["start_time"] > t0 - (2 if m.get("game") else 181) * 86400}      # no source has it after two days: that was no public match
                rows.update({m["match_id"]: m for m in g["matches"]})
                t = 0 if g.get("more") or g.get("failed") else time.time()      # 0: a part of the list, the next question asks for all of it again
                self.db.execute("replace into c values(?,?,?)", (f"matches:v5:{p}", t, json.dumps(sorted(rows.values(), key=lambda m: -m["start_time"]))))
                if "guild" in g: self.db.execute("replace into c values(?,?,?)", (f"guild:{p}", time.time(), json.dumps(g["guild"])))
                if g.get("player"):                      # name and medal came along. They can be months old at STRATZ (seen: Crusader for a Legend), so they only fill a gap until OpenDota answers
                    self.db.execute("insert or ignore into c values(?,?,?)", (f"player:{p}", 0, json.dumps(g["player"])))

    def after_match(self, me, mid=0):
        """A match has just ended: ask until a source knows it (often a minute, at times a quarter of an hour), then load its players before anybody opens the panel.
        mid comes from the game's own GSI (draft.py passes it on). One small question by number then replaces the slow list of my games."""
        if not self.ended.acquire(blocking=False): return      # this match is being waited for already
        try:
            newest = lambda: max((m["match_id"] for m in self.cached(f"matches:v5:{me}")[1] or [] if not m.get("game")), default=0)
            was, t0, n, m = newest(), time.time(), 0, None
            if mid and mid <= was: return
            while not m and time.time() - t0 < (1200 if mid else 300):
                if mid:
                    m = self.match_now(mid, n % 3 == 0)      # OpenDota from the first question on: asked at the sixth only, it knew every match by then (27 s, 2026-12)
                else:
                    self.want.add(int(me)); self._bulk()
                    if newest() == was and n % 3 == 2: self._merge_recent(me)      # now and then the other source
                    if newest() != was: m = self.match_now(newest()) or {"players": []}
                n += 1
                if not m: time.sleep(5 if n < 12 else 15)
            self.log("after_match", found=bool(m), by="id" if mid else "list", asked=n, wait=round(time.time() - t0))
            if not m: return
            if mid: self._mine(me, m)
            self.changed()                                    # my new game is on the page before the other nine have loaded
            self.want.update(p["account_id"] for p in m["players"] if p.get("account_id")); self._bulk(); self.changed()
        finally: self.ended.release()

    def game_over(self, m):
        """The score of a match as the game itself showed it at the end: in the lists of its players at once, until a source gives the same match with everything in it."""
        with self.lock, self.db: self.db.execute("replace into c values(?,?,?)", (f"game:{m['match_id']}", time.time(), json.dumps(m)))
        self._spread([m]); self.changed()

    @staticmethod
    def _row(p, m):
        """The row of player p from the match m, as in the list of their games."""
        told = m.get("from") == "stratz"; size = sum(q.get("party_id") == p["party_id"] for q in m["players"]) if told and p.get("party_id") is not None else 1      # OpenDota may give nobody a party, or all ten the same one
        return {**({"game": 1} if m.get("from") == "game" else {}), **{k: p.get(k, m.get(k)) for k in FIELDS}, **({"party_size": size, "party": p.get("party_id"), "party_at": p.get("party_at")} if told else {}), "match_id": m["match_id"], "player_slot": p["player_slot"], "radiant_win": m["radiant_win"], "pos": p.get("pos")}

    def _spread(self, matches, pids=None):
        """The rows of finished matches go into the lists of their players too: STRATZ can learn of a match hours later than OpenDota (seen 2026-12-27: an hour and a half). A closed or not yet loaded list stays as it is."""
        with self.lock, self.db:
            for m in matches:
                for p in m.get("players") or [] if m and m.get("start_time") and m.get("radiant_win") is not None else ():
                    a = p.get("account_id"); got = a and (pids is None or a in pids) and self.db.execute("select t, v from c where k=?", (f"matches:v5:{a}",)).fetchone(); l = got and json.loads(got[1])
                    if not isinstance(l, list) or not l or any(r["match_id"] == m["match_id"] and (not r.get("game") or m.get("from") == "game") for r in l): continue
                    self.db.execute("replace into c values(?,?,?)", (f"matches:v5:{a}", got[0], json.dumps(join([self._row(p, m)], l))))

    def _late(self, pids):
        """The matches that were loaded last, for lists that have just come from a source that may not know them yet."""
        with self.lock: l = self.db.execute("select v from (select v, t from c where k like 'match:%' order by t desc limit 5) union all select v from c where k like 'game:%' and t > ?", (time.time() - 2 * 86400,)).fetchall()
        self._spread([json.loads(v) for v, in l], set(pids))

    def _mine(self, me, m):
        """My own row of a finished match goes into my list at once: the list at the source learns of the match later than the match itself is there."""
        p = next((p for p in m["players"] if p.get("account_id") == me), None); key = f"matches:v5:{me}"
        if not p: return
        told = m.get("from") == "stratz"; row = self._row(p, m)
        with self.lock, self.db:
            old = self.db.execute("select t, v from c where k=?", (key,)).fetchone(); rows = [r for r in (json.loads(old[1]) if old else []) if r["match_id"] != m["match_id"]]
            self.db.execute("replace into c values(?,?,?)", (key, old[0] if old else 0, json.dumps(sorted([row, *rows], key=lambda r: -r["start_time"]))))
            ten = sorted(m["players"], key=lambda q: q["player_slot"]); was = self.db.execute("select t, v from c where k=?", (f"seats:{me}",)).fetchone()
            if was and told and len(ten) == 10: self.db.execute("replace into c values(?,?,?)", (f"seats:{me}", was[0], json.dumps([[m["start_time"], [q.get("account_id") for q in ten], [q.get("party_id") for q in ten]], *(x for x in json.loads(was[1]) if x[0] != m["start_time"])])))

    def _merge_recent(self, me):
        q = "&".join("project=" + f for f in FIELDS); key = f"matches:v5:{me}"
        new = self._fetch("recent", f"recent:{me}", f"/players/{int(me)}/matches?limit=5&significant=0&{q}", None) or []
        with self.lock, self.db:
            old = self.db.execute("select v from c where k=?", (key,)).fetchone(); self.db.execute("replace into c values(?,?,?)", (key, time.time(), json.dumps(join(new, old and json.loads(old[0])))))

    def match_now(self, mid, both=True):
        """The match itself: STRATZ (a quarter of a second, no daily shortage), or OpenDota while STRATZ does not have it yet."""
        m = None
        if stratz_players.ready():
            try: m = stratz_players.match(mid)
            except (OSError, ValueError) as e: self.log("load_failed", what="stratz match", err=repr(e)[:200])
        if m:
            if self.art: self.art(m)
            with self.lock, self.db: self.db.execute("replace into c values(?,?,?)", (f"match:{mid}", time.time(), json.dumps(m)))
            self._spread([m])
        elif both and time.time() >= self.blocked:
            m = self._fetch("match", f"match:{mid}", f"/matches/{int(mid)}", None)
        return m if m and m.get("players") else None

    def peers(self, pid):
        """Who I play with: STRATZ counts it from my games of 180 days (OpenDota has fewer of them), OpenDota is the fallback."""
        key = f"peers:{pid}"; t, v = self.cached(key)
        if v is not None and time.time() - t < TTL["peers"] and (self.cached(f"seats:{pid}")[0] or not stratz_players.ready()) or self.spare(v): return v or []
        if self.jobs is None or not stratz_players.ready() or time.time() - self.tried.get(key, 0) < 300:
            return self.get("peers", pid, f"/players/{int(pid)}/peers?date=180&significant=0") or []
        self.later(key, lambda: self._peers(pid, key, v), self.quick)
        return v or []

    def _peers(self, pid, key, old):
        try: new, seats = stratz_players.peers(int(pid))
        except (OSError, ValueError) as e: self.tried[key] = time.time(); self.log("load_failed", what="stratz peers", err=repr(e)[:200]); return True
        names = {p["account_id"]: p["personaname"] for p in old or [] if p.get("personaname")}      # OpenDota's names are fresher
        for p in new: p["personaname"] = names.get(p["account_id"]) or p["personaname"]
        with self.lock, self.db:
            was = self.db.execute("select v from c where k=?", (f"seats:{pid}",)).fetchone(); newest = max((x[0] for x in seats), default=0)
            seats = [x for x in (json.loads(was[0]) if was else []) if x[0] > newest] + seats      # a match that _mine() put there: their list learns of it later
            self.db.executemany("replace into c values(?,?,?)", [(key, time.time(), json.dumps(new)), (f"seats:{pid}", time.time(), json.dumps(seats))])
        return new != old

    def guild(self, pid):
        """Dota shows a player's guild to everybody, like the medal; 0 = none or not known."""
        return self.cached(f"guild:{pid}")[1] or 0

    def score(self, add=(0, 0)):
        """How good the guesses about parties have been in my own matches: [shown, right]."""
        was = self.cached("party:score")[1] or [0, 0]; new = [a + b for a, b in zip(was, add)]
        if any(add):
            with self.lock, self.db: self.db.execute("replace into c values('party:score', 0, ?)", (json.dumps(new),))
        return new

    def seats(self, pid):
        """Who sat where in my games of 180 days and who was in a party with whom, see stratz_players.peers()."""
        return self.cached(f"seats:{pid}")[1] or []

    def player(self, pid):
        return self.get("player", pid, f"/players/{int(pid)}") or {}

    def shared(self, me, pid):
        """My matches that this player was also in; works for hidden profiles too when OpenDota knows the id."""
        return self.get("shared", f"{me}:{pid}", f"/players/{int(me)}/matches?included_account_id={int(pid)}&significant=0")

    def match(self, mid):
        """Finished matches never change, except that lanes appear once OpenDota has parsed the replay."""
        t, v = self.cached(f"match:{mid}")
        if self.spare(v):
            return v
        young = v and time.time() - v["start_time"] < 2 * 86400
        if young and not v.get("version") and time.time() - t > 600:
            with self.lock, self.db:
                self.db.execute("update c set t=0 where k=?", (f"match:{mid}",))
        if v is None and self.jobs is not None:
            if time.time() - self.failed.get(f"match:{mid}", 0) > 20:
                self.later(f"match:{mid}", lambda: self.match_now(mid) is not None, self.quick)
            return None
        return self.get("match", mid, f"/matches/{int(mid)}")

    def detail(self, mid):
        """See _full(); while no source has the match: its score as the game has shown it."""
        m, why = self._full(mid); g = None if m else self.cached(f"game:{mid}")[1]; return (g, "") if g else (m, why)

    def _full(self, mid):
        """One match with items and net worth for the match page: (match or None, "" | "loading" | "none" | "later").
        STRATZ first (no daily shortage), OpenDota only when the user has really opened the match."""
        key, spare = f"match:{mid}", getattr(self.tl, "spare", False)
        m = self.cached(key)[1]
        if m and any("item_0" in p for p in m.get("players", [])):
            for p in m["players"] if m.get("from") == "stratz" else ():      # see _bulk: OpenDota's names and medals are fresher
                q = self.cached(f"player:{p['account_id']}")[1] if p.get("account_id") else None
                if q and q.get("profile"): p["personaname"], p["rank_tier"] = q["profile"].get("personaname") or p["personaname"], q.get("rank_tier") or p["rank_tier"]
            return m, ""
        if spare: self.tl.missed = True                  # what is prepared now is not the final page
        if self.jobs is None:
            return None, "later"
        t, why = self.why.get(mid, (0, ""))
        if time.time() - t < (600 if why == "none" else 60) and (spare or why != "stratz"):
            return None, why if why != "stratz" else "loading"
        self.later(f"detail:{mid}{'+' * (not spare)}", lambda: self._detail(mid, spare), self.quick)
        return None, "loading"

    def _detail(self, mid, spare):
        m, why = None, self.why.get(mid, (0, ""))
        if stratz_players.ready() and not (why[1] and time.time() - why[0] < 60):
            try: m = stratz_players.match(mid)
            except Exception as e: self.log("load_failed", what="stratz match", err=repr(e)[:200])
        if m:
            if self.art: self.art(m)                     # item pictures, before anybody can see the match
            with self.lock, self.db: self.db.execute("replace into c values(?,?,?)", (f"match:{mid}", time.time(), json.dumps(m)))
        elif spare:
            self.why[mid] = (time.time(), "stratz"); return False
        else:
            key = f"match:{mid}"; m = self._fetch("match", key, f"/matches/{int(mid)}", None)
            if not (m and m.get("players")):
                self.why[mid] = (time.time(), "none" if time.time() - self.failed.get(key + ":404", 0) < 60 else "later"); return True
            if self.art: self.art(m)
        return not spare                                 # nobody is waiting for a match that was only pointed at

    def known_rows(self, mid):
        """What the match histories already here say about a match no source has given: [(player id, row)]."""
        with self.lock:
            got = self.db.execute("select k, v from c where k like 'matches:v5:%' and instr(v, ?)", (str(int(mid)),)).fetchall()
        return [(int(k.rsplit(":", 1)[1]), r) for k, v in got for r in json.loads(v) or [] if isinstance(r, dict) and r["match_id"] == mid]

    def ask_parse(self, mid):
        """Asks OpenDota to parse the replay (free, public service), once per match."""
        key = f"asked:{mid}"
        if self.cached(key)[1] or time.time() < self.blocked:
            return
        self._turn()
        try: urllib.request.urlopen(urllib.request.Request(f"{API}/request/{int(mid)}", method="POST", headers={"User-Agent": "curl/8"}), timeout=20).read()
        except (OSError, http.client.HTTPException): return
        with self.lock, self.db:
            self.db.execute("replace into c values(?,?,?)", (key, time.time(), "1"))


def my_id():
    """The Steam account that used Dota last (folder name only; no files are opened)."""
    dirs = glob.glob(os.path.expanduser("~/.local/share/Steam/userdata/[1-9]*/570"))
    return int(max(dirs, key=os.path.getmtime).split(os.sep)[-2]) if dirs else None


def real(m):
    """Normal games only: no events (mode 19, lobby 12), practice lobbies (1) or bots (4)."""
    return m.get("radiant_win") is not None and m.get("game_mode") != 19 and m.get("lobby_type") not in (1, 4, 12)


def won(m):
    return (m["player_slot"] < 128) == bool(m["radiant_win"])


def summary(rows, days, now=None):
    """Everything the card shows for one time window."""
    now = now or time.time()
    ms = sorted((m for m in rows if m["start_time"] > now - days * 86400 and real(m)),
                key=lambda m: -m["start_time"])
    wr = lambda x: round(100 * sum(map(won, x)) / len(x)) if x else None
    heroes = {}
    for m in ms:
        heroes.setdefault(m["hero_id"], []).append(m)
    kda = lambda x: (sum(m["kills"] + m["assists"] for m in x) / max(1, sum(m["deaths"] for m in x))) if x else None
    avg = lambda x, f: round(sum(m.get(f) or 0 for m in x) / len(x)) if x else None
    solo = [m for m in ms if m.get("party_size") == 1]
    party = [m for m in ms if (m.get("party_size") or 0) > 1]
    return {"games": len(ms), "wins": sum(map(won, ms)), "wr": wr(ms), "kda": kda(ms), "gpm": avg(ms, "gold_per_min"), "xpm": avg(ms, "xp_per_min"),
            "solo": (len(solo), wr(solo)), "party": (len(party), wr(party)), "form": [won(m) for m in ms[:20]], "rows": ms,
            "heroes": [(h, len(x), wr(x), kda(x)) for h, x in sorted(heroes.items(), key=lambda i: (-len(i[1]), i[0]))]}


def parse_id(text):
    """Dota ID, SteamID64 or a profile link (Dotabuff, OpenDota, Steam) -> account id. Digits that belong to a name ("Nick2007", steamcommunity.com/id/nick2007) are not an ID."""
    n = re.findall(r"(?:players?|profiles)/(\d{1,17})\b", text or "") or re.findall(r"(?<!\w)\d{4,17}(?!\w)", text or "")
    n = int(n[-1]) if n else 0
    n = n - 76561197960265728 if n > 76561197960265728 else n
    return n if 0 < n < 2 ** 32 else None


def parse_find(text):
    """What the search field holds: ("match", id), ("player", id) or None. Match numbers have long been larger than any account number."""
    m = re.search(r"match(?:es)?/(\d{6,12})", text or "")
    if m: return "match", int(m[1])
    pid = parse_id(text)
    if pid: return "player", pid
    n = re.findall(r"(?<!\w)\d{10,12}(?!\w)", text or ""); n = int(n[-1]) if n else 0
    return ("match", n) if 2 ** 32 <= n < 10 ** 12 else None
