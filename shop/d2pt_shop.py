#!/usr/bin/env python3
"""d2pt-shop: local service that shows Dota2ProTracker builds inside the Dota 2 shop.

The Minify mod "D2PT Shop" asks for /panel.png?hero=npc_dota_hero_x&pos=auto when you pick a hero
(Panorama in the main client can only load images from localhost, not JSON).
This service fetches the build from D2PT (throttled + cached), renders it to a PNG and also rewrites
the native shop guide itembuilds/default_<hero>.txt.
"""
from __future__ import annotations

import math
import argparse
import datetime as dt
import functools
import glob
import json
import os
import pathlib
import random
import re
import shutil
import sqlite3
import struct
import subprocess
import tempfile
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.append(os.path.dirname(os.path.abspath(__file__)))     # the service runs with python -I
import answers, pros, stratz

PORT = 27120
DOTA = os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota")
ITEMBUILDS = os.path.join(DOTA, "itembuilds")
WRITE_GUIDES = True


def set_data(path: str) -> None:
    """Point every data path (cache, state, log, constants, guide backups) at `path`."""
    global DATA, CACHE, CONST, GUIDE_BACKUP, LOG
    DATA = os.path.abspath(os.path.expanduser(path))
    CACHE = os.path.join(DATA, "cache")
    CONST = os.path.join(DATA, "constants")
    GUIDE_BACKUP = os.path.join(DATA, "itembuilds-valve")
    LOG = os.path.join(DATA, "d2pt-shop.log")


set_data(os.environ.get("D2PT_SHOP_DATA") or "~/.local/share/d2pt-shop")

D2PT = "https://dota2protracker.com"
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
MIN_INTERVAL = 4.5          # seconds between D2PT requests (Cloudflare bans ~13 fast requests for 1 h)
TTL = 20 * 3600             # builds cache lifetime
FACET_TTL = 30 * 86400
STALE_OK = 7 * 86400        # serve stale data this old when D2PT is unavailable
PROS_EVERY = 600.0           # seconds between background requests for pro games: each costs about 10 of the 3000 daily OpenDota calls that the menu panel also needs
BG_INTERVAL = 10.0          # background prefetch spacing (plus jitter)
PREFETCH_EVERY = 6 * 3600
PREFETCH_TOP = 20



LOG_MAX = 2 * 1024 * 1024    # rotate d2pt-shop.log -> d2pt-shop.log.1 past this size
_log_lock = threading.Lock()


def log(msg: str) -> None:
    line = f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}"
    try:
        print(line, flush=True)
    except (OSError, ValueError):
        pass
    with _log_lock:
        try:
            if os.path.exists(LOG) and os.path.getsize(LOG) > LOG_MAX:
                os.replace(LOG, LOG + ".1")
            with open(LOG, "a") as f:
                f.write(line + "\n")
        except OSError:
            pass


# ----------------------------------------------------------------------------- constants

def shop_items() -> set[str]:
    """What the installed Dota really sells (scripts/shops.txt inside the game archive); read again after every game update.
    Empty set = unknown, nothing is filtered."""
    out = os.path.join(CONST, "shop_items.json")
    vpk = os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/pak01_dir.vpk")
    tool = os.path.expanduser("~/.local/share/minify/current/app/Source2Viewer-CLI")
    try:
        if os.path.exists(vpk) and os.path.exists(tool) and (not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(vpk)):
            with tempfile.TemporaryDirectory() as d:
                subprocess.run([tool, "-i", vpk, "-f", "scripts/shops.txt", "-o", d], capture_output=True, timeout=60)
                with open(os.path.join(d, "scripts", "shops.txt"), errors="replace") as f:
                    names = sorted({x[5:] for x in re.findall(r"item_\w+", f.read())})
            if len(names) > 100:                 # never replace a good list with a broken read
                with open(out + ".tmp", "w") as f:
                    json.dump(names, f)
                os.replace(out + ".tmp", out)
                log(f"shop list from the game: {len(names)} items")
        with open(out) as f:
            return set(json.load(f))
    except Exception as e:
        log(f"shop list: {e}")
        return set()


class Constants:
    NAMES = ("heroes", "items", "item_ids", "abilities", "ability_ids", "hero_abilities")

    @staticmethod
    def _download(name: str) -> None:
        path = os.path.join(CONST, f"{name}.json")
        try:
            url = f"https://raw.githubusercontent.com/odota/dotaconstants/master/build/{name}.json"
            with urllib.request.urlopen(url, timeout=30) as r:
                data = r.read()
            json.loads(data)                              # never replace a good copy with junk
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        except Exception as e:  # keep the old copy
            log(f"constants {name}: download failed: {e}")

    def __init__(self) -> None:
        os.makedirs(CONST, exist_ok=True)
        stale = []
        for name in self.NAMES:
            path = os.path.join(CONST, f"{name}.json")
            if not os.path.exists(path):
                self._download(name)                      # needed now
            elif time.time() - os.path.getmtime(path) > 7 * 86400:
                stale.append(name)                        # old copy works; refresh for the next start
        if stale:
            threading.Thread(target=lambda: [self._download(n) for n in stale], daemon=True).start()

        def load(n):
            with open(os.path.join(CONST, f"{n}.json")) as f:
                return json.load(f)
        self.heroes = {int(k): v for k, v in load("heroes").items()}
        self.by_npc = {v["name"]: v for v in self.heroes.values()}
        self.items = load("items")                       # key -> {id, dname, img, cost, ...}
        self.item_key = {int(k): v for k, v in load("item_ids").items()}   # id -> key
        try:
            self.abilities = load("abilities")
            self.ability_key = {int(k): v for k, v in load("ability_ids").items() if k.isdigit()}
        except Exception as e:
            log(f"abilities constants: {e}")
            self.abilities, self.ability_key = {}, {}
        self.shop = shop_items()
        try:
            self.hero_abilities = load("hero_abilities")   # talent pairs (first = right side), for STRATZ builds
        except Exception as e:
            log(f"hero_abilities constants: {e}")
            self.hero_abilities = {}

    def item(self, item_id: int) -> dict:
        key = self.item_key.get(item_id, f"unknown_{item_id}")
        info = self.items.get(key, {})
        return {"id": item_id, "key": key, "name": info.get("dname", key.replace("_", " ").title()),
                "img": info.get("img"), "cost": info.get("cost") or 0}

    def sold(self, item_id: int) -> bool:
        """In the shop of the installed Dota version (upgrade levels like Dagon 3 count as their base item)."""
        key = self.item_key.get(item_id, "")
        return not self.shop or key in self.shop or re.sub(r"_\d$", "", key) in self.shop

    def is_recipe(self, item_id: int) -> bool:
        return self.item_key.get(item_id, "").startswith("recipe")


# ----------------------------------------------------------------------------- D2PT client

class RateLimited(RuntimeError):
    pass


class D2PTClient:
    """One global request gate. Ban state survives restarts; no requests at all while banned."""

    def __init__(self) -> None:
        os.makedirs(CACHE, exist_ok=True)
        self.STATE = os.path.join(DATA, "state.json")
        self.lock = threading.Lock()          # held for the whole D2PT request: at most one at a time
        self.state_lock = threading.Lock()    # state dict + state.json
        self.last = 0.0
        self.state = {}
        try:
            with open(self.STATE) as f:
                self.state = json.load(f)
            if not isinstance(self.state, dict):
                self.state = {}
        except Exception:
            pass
        try:
            self.banned_until = float(self.state.get("banned_until", 0))
        except (TypeError, ValueError):
            self.banned_until = 0.0

    def save_state(self) -> None:
        with self.state_lock:
            self.state["banned_until"] = self.banned_until
            try:
                with open(self.STATE + ".tmp", "w") as f:
                    json.dump(self.state, f, indent=1)
                os.replace(self.STATE + ".tmp", self.STATE)
            except OSError as e:
                log(f"state save failed: {e}")

    def note_pick(self, npc: str) -> None:
        with self.state_lock:
            picks = self.state.setdefault("picks", {})
            cnt, _ts = picks.get(npc, [0, 0])
            picks[npc] = [cnt + 1, time.time()]
        self.save_state()

    def pos_pref(self, npc: str) -> str | None:
        with self.state_lock:
            return (self.state.get("pos_pref") or {}).get(npc)

    def set_pos_pref(self, npc: str, pos: str | None) -> None:
        with self.state_lock:
            prefs = self.state.setdefault("pos_pref", {})
            if prefs.get(npc) == pos:
                return
            if pos is None:
                prefs.pop(npc, None)
            else:
                prefs[npc] = pos
        log(f"position preference {npc}: {pos or 'auto'}")
        self.save_state()

    def picks(self) -> dict:
        with self.state_lock:
            return dict(self.state.get("picks", {}))

    def ban_minutes(self) -> int:
        return max(0, int((self.banned_until - time.time()) / 60) + 1)

    @staticmethod
    def _read_cache(cpath: str):
        try:
            with open(cpath) as f:
                c = json.load(f)
            float(c["fetched_at"]), c["data"]
            return c
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def get_meta(self, path: str, referer_hero: str, cache_key: str, ttl: float = TTL, text: bool = False,
                 stale_ok: float = STALE_OK, expect: str | None = None):
        """Return (data, fetched_at). Fresh cache → no request; failures fall back to stale cache.

        `expect`: substring a good text response must contain (a Cloudflare challenge page answered
        with 200 must not be cached as the hero page for a week)."""
        cpath = os.path.join(CACHE, cache_key + ".json")
        cached = self._read_cache(cpath)
        if cached and time.time() - cached["fetched_at"] < ttl:
            return cached["data"], cached["fetched_at"]
        usable = cached if cached and time.time() - cached["fetched_at"] < stale_ok else None
        if time.time() < self.banned_until:
            if usable:
                return usable["data"], usable["fetched_at"]
            raise RateLimited(f"D2PT rate-limited, retry in {self.ban_minutes()} min")
        with self.lock:
            # another thread may have fetched this very key while we waited for the gate
            cached = self._read_cache(cpath)
            if cached and time.time() - cached["fetched_at"] < ttl:
                return cached["data"], cached["fetched_at"]
            usable = cached if cached and time.time() - cached["fetched_at"] < stale_ok else None
            if time.time() < self.banned_until:     # a parallel request may have hit the ban meanwhile
                if usable:
                    return usable["data"], usable["fetched_at"]
                raise RateLimited(f"D2PT rate-limited, retry in {self.ban_minutes()} min")
            wait = self.last + MIN_INTERVAL + random.uniform(0, 1.5) - time.time()
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(D2PT + path, headers={
                "User-Agent": UA,
                "Referer": f"{D2PT}/hero/{urllib.parse.quote(referer_hero)}",
                "Accept": "text/html,application/xhtml+xml" if text else "application/json",
                "Accept-Language": "en-US,en;q=0.8",
            })
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    raw = r.read()
                data = raw.decode("utf-8", "replace") if text else json.loads(raw)
                if text and expect and expect not in data:
                    raise ValueError(f"unexpected page ({len(raw)} bytes, no {expect!r})")
            except urllib.error.HTTPError as e:
                body = b""
                try:
                    body = e.read()[:6000]
                except Exception:
                    pass
                if e.code == 429 or (e.code == 403 and (b"1015" in body or b"rate limit" in body.lower())):
                    ra = e.headers.get("Retry-After") if e.headers else None
                    secs = int(ra) if ra and ra.isdigit() else 3600
                    self.banned_until = time.time() + max(secs, 900) + random.uniform(30, 180)
                    self.save_state()
                    log(f"D2PT rate limit ({e.code}, Retry-After={ra}) on {path}: no requests for {self.ban_minutes()} min")
                elif e.code == 403 and (b"1010" in body or b"1020" in body or b"challenge" in body.lower()):
                    self.banned_until = time.time() + 6 * 3600
                    self.save_state()
                    log(f"D2PT bot-block ({e.code}) on {path}: pausing 6 h")
                else:
                    log(f"D2PT HTTP {e.code} on {path}: {body[:120]!r}")
                if usable:
                    return usable["data"], usable["fetched_at"]
                if time.time() < self.banned_until:
                    raise RateLimited(f"D2PT rate-limited, retry in {self.ban_minutes()} min")
                raise
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
                # ValueError: JSON decode error / challenge page served with 200
                log(f"D2PT bad response / network error on {path}: {e}")
                if usable:
                    return usable["data"], usable["fetched_at"]
                raise
            finally:
                self.last = time.time()
            now = time.time()
            log(f"D2PT GET {path}")
            try:
                with open(cpath + ".tmp", "w") as f:
                    json.dump({"fetched_at": now, "data": data}, f)
                os.replace(cpath + ".tmp", cpath)
            except OSError as e:
                log(f"cache write {cache_key} failed: {e}")
            return data, now

    def get(self, *a, **kw):
        return self.get_meta(*a, **kw)[0]


# ----------------------------------------------------------------------------- build model

def pct(x: float) -> str:
    return f"{x * 100:.1f}%" if x is not None else "?"


def my_bracket(unknown: int = stratz.TOP) -> int:
    """STRATZ's group of ranks for my own medal, as the Gem panel last saw it; `unknown` when there is no medal."""
    try:
        me = max(glob.glob(os.path.expanduser("~/.local/share/Steam/userdata/[1-9]*/570")), key=os.path.getmtime).split(os.sep)[-2]
        db = sqlite3.connect(pathlib.Path(os.path.expanduser("~/.local/share/d2-overplus/cache.db")).as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            tier = json.loads(db.execute("select v from c where k=?", (f"player:{me}",)).fetchone()[0])["rank_tier"]
        finally:
            db.close()
        return min(stratz.TOP, max(0, (int(tier) // 10 - 1) // 2))
    except (sqlite3.Error, ValueError, TypeError, KeyError, OSError):
        return unknown


class Builds:
    def __init__(self, const: Constants, client: D2PTClient) -> None:
        self.c = const
        self.client = client

    def hero(self, npc: str) -> dict:
        h = self.c.by_npc.get(npc)
        if not h:
            raise KeyError(f"unknown hero {npc}")
        return h

    def positions(self, h: dict) -> list[dict]:
        """Matches per position from the picker's local D2PT table (../draft, refreshed by its own timer).
        The hero page used to be read for this; D2PT refuses that page to scripts, so it is not requested any more."""
        with open(MATRIX) as f:
            tab = json.load(f)["pos"]
        rows = [(int(p), t[str(h["id"])]) for p, t in tab.items() if str(h["id"]) in t]
        total = sum(r[1] for _, r in rows) or 1
        out = [{"pos": p, "matches": r[1], "wr": r[0] / 1000, "share": r[1] / total} for p, r in rows]
        return sorted(out, key=lambda r: -r["matches"])

    def build(self, npc: str, pos: str = "auto") -> dict:
        """What people of my own rank buy (STRATZ); pro matches when that has too few games or no token; D2PT when both have nothing."""
        why, none, main = [], None, stratz.ready()
        for name, get in (("stratz", lambda n, p: self.stratz_build(n, p, my_bracket())), ("pros", self.pros_build), ("d2pt", self.d2pt_build)):
            if name == "stratz" and not main:
                continue
            try:
                b = get(npc, pos)
                if not b.get("empty"):
                    return self.with_pros(b, npc) if name == "stratz" else b
                none = b
            except Exception as e:
                why.append(e); main = main and name != "stratz"; log(f"{name} {npc} {pos}: {e}")
        if none and (main or not why):        # the main source knows that too few people play this: an answer, not a reason to ask the failing ones every 30 seconds
            return none
        raise why[-1]

    def with_pros(self, b: dict, npc: str) -> dict:
        """The three best pro games stay on the page under the items of my rank."""
        try:
            row = pros.convert(pros.load(b["hero"]["id"], CACHE, ask=False)[0], b["pos"], self.c, npc, self.parts)
        except Exception as e:
            log(f"pro games of {npc}: {e}"); row = None
        return {**b, "bd": {**b["bd"], "pro_games": row["build_data"]["pro_games"]}} if row else b

    def pros_build(self, npc: str, pos: str = "auto") -> dict:
        h = self.hero(npc); roles, p = self.roles_pos(npc, h, pos)
        rows, at = pros.load(h["id"], CACHE)
        row = pros.convert(rows, p, self.c, npc, self.parts); out = {"hero": h, "pos": p, "roles": roles, "fetched": at, "src": 5}
        return {**out, "row": row, "bd": row["build_data"], "facet": None, "other_facets": []} if row else {**out, "empty": True}

    def roles_pos(self, npc: str, h: dict, pos: str):
        try:
            roles = self.positions(h)
        except Exception as e:      # no table yet: still serve cached builds
            log(f"positions {npc}: {e}")
            roles = []
        return roles, int(pos) if pos in ("1", "2", "3", "4", "5") else roles[0]["pos"] if roles else self._cached_main_pos(h["id"])

    def stratz_build(self, npc: str, pos: str, bracket: int = stratz.TOP) -> dict:
        h = self.hero(npc)
        roles, p = self.roles_pos(npc, h, pos)
        path = os.path.join(CACHE, f"stratz4_{h['id']}_{p}_{bracket}.json")
        c = self.client._read_cache(path)
        if not c or time.time() - c["fetched_at"] > TTL:
            try:
                row = stratz.convert(stratz.fetch(h["id"], p, bracket), self.c, npc)
                c = {"fetched_at": time.time(), "data": row}
                answers.save(path, c)
            except Exception as e:
                if not c:
                    raise
                log(f"stratz {npc} pos {p}: {e}; using the saved copy")
        row = c["data"]
        out = {"hero": h, "pos": p, "roles": roles, "fetched": c["fetched_at"], "src": bracket + 1}
        return {**out, "row": row, "bd": row["build_data"], "facet": None, "other_facets": []} if row else {**out, "empty": True}

    def d2pt_build(self, npc: str, pos: str = "auto") -> dict:
        h = self.hero(npc)
        name = h["localized_name"]
        roles, p = self.roles_pos(npc, h, pos)
        rows, fetched = self.client.get_meta(f"/api/hero/{h['id']}/builds?position=pos%20{p}", name,
                                             f"builds_{h['id']}_{p}")
        if not rows:
            return {"hero": h, "pos": p, "roles": roles, "empty": True, "fetched": fetched}
        try:
            facets = self.client.get(f"/api/hero/{h['id']}/facets?position=pos%20{p}", name,
                                     f"facets_{h['id']}", ttl=FACET_TTL).get("facets", [])
        except Exception:
            facets = []
        fname = {f.get("hero_variant"): f.get("name") for f in facets}
        rows = sorted(rows, key=lambda r: -r.get("num_matches", 0))
        row = rows[0]
        bd = row["build_data"]
        return {"hero": h, "pos": p, "roles": roles, "row": row, "bd": bd, "fetched": fetched,
                "facet": fname.get(row.get("facet_id")),
                "other_facets": [(fname.get(r.get("facet_id"), f"facet {r.get('facet_id')}"), r) for r in rows[1:3]]}

    def _cached_main_pos(self, hero_id: int) -> int:
        """Without the hero page: the cached position with the most build matches, else pos 1."""
        best, best_n = 1, -1
        for p in range(1, 6):
            c = self.client._read_cache(os.path.join(CACHE, f"builds_{hero_id}_{p}.json"))
            rows = c["data"] if c and isinstance(c["data"], list) else []
            n = sum(r.get("num_matches", 0) for r in rows if isinstance(r, dict))
            if n > best_n and rows:
                best, best_n = p, n
        return best

    # --- derived lists -----------------------------------------------------
    def core(self, b: dict) -> list[dict]:
        """Core items exactly as the D2PT builds page shows them: anchor_item_stats entries bought in
        more than half of the build's matches (pr is in percent there), in purchase order (avg minute).
        Win rates come from the build's per-item lists when present (anchor_item_stats WR is the
        build's own WR, the same for every item)."""
        bd = b["bd"]
        if bd.get("est"):           # STRATZ
            return sorted(self.whole(b, bd["core_items"]), key=lambda i: i["avg_minute"])
        stats = bd.get("anchor_item_stats") or {}
        wr = {}
        for lst in ("items_mid_late", "anchor_items2", "anchor_items"):
            for i in bd.get(lst, []) or []:
                wr.setdefault(i["raw_item_id"], i)
        items = []
        for k, st in stats.items():
            try:
                iid = int(k)
            except ValueError:
                continue
            if (st.get("pr") or 0) < 50 or self.c.is_recipe(iid):
                continue
            src = wr.get(iid, {})
            items.append({"raw_item_id": iid, "count": st.get("count") or src.get("count") or 0, "avg_minute": st.get("avg_minute", 0),
                          "win_rate": src.get("win_rate", st.get("win_rate")),
                          "pr": min(1.0, src.get("pr", (st.get("pr") or 0) / 100))})
        if not items:      # older payloads: fall back to anchor_items
            items = [i for i in bd.get("anchor_items", []) if not self.c.is_recipe(i["raw_item_id"])]
        items = self.whole(b, items)
        items.sort(key=lambda i: i.get("avg_minute", 0))
        return items

    def whole(self, b: dict, items: list[dict]) -> list[dict]:
        """Drops what the game no longer sells and parts that are normally built further: Perseverance that becomes
        Mage Slayer or Linken's is one purchase, not two. A part stays when most people stop at it, or when it is carried
        for a while first (Magic Wand before Holy Locket, Maelstrom before Mjollnir): that is a step of its own."""
        at = {i["raw_item_id"]: i.get("avg_minute") or 0 for lst in ("items_mid_late", "core_items") for i in b["bd"].get(lst) or []}
        at.update({i["raw_item_id"]: i.get("avg_minute") or 0 for i in items})
        pr = {i["raw_item_id"]: i.get("pr") or 0 for lst in ("items_mid_late", "core_items") for i in b["bd"].get(lst) or []}
        pr.update({i["raw_item_id"]: max(pr.get(i["raw_item_id"], 0), i.get("pr") or 0) for i in items})
        into: dict[int, float] = {}
        for iid, p in pr.items():
            for part in self.parts(iid):
                if at.get(iid, 0) - at.get(part, 0) <= 5:
                    into[part] = into.get(part, 0) + p
        return [i for i in items if self.c.sold(i["raw_item_id"]) and into.get(i["raw_item_id"], 0) < 0.6 * (i.get("pr") or 0)]

    def pool(self, b: dict, listed: set[int], limit: int = 25) -> list[dict]:
        """Everything else people really buy on this hero: the mod answers the enemy draft only with these."""
        out = [i for i in b["bd"].get("items_mid_late") or [] if i["raw_item_id"] not in listed and (i.get("pr") or 0) >= 0.01
               and (i.get("count") or 0) >= min(30, self.least(b["bd"])[1]) and not self.c.is_recipe(i["raw_item_id"])]
        return sorted(self.whole(b, out), key=lambda i: -(i.get("pr") or 0))[:limit]

    def implied(self, b: dict, ids) -> set[int]:
        """Parts that a list with these items need not name (Crystalys next to Daedalus). An expensive part that most people have
        long before the whole is a purchase of its own: Aghanim's Scepter before the Blessing, Blink before its upgrades."""
        at = {i["raw_item_id"]: i.get("avg_minute") or 0 for i in b["bd"].get("items_mid_late") or []}
        return {p for i in ids for p in self.parts(i) if self.c.item(p)["cost"] <= 2000 or at.get(i, 0) - at.get(p, 0) <= 5}

    @staticmethod
    def least(bd: dict) -> list:
        """[share of games, games] an item needs to be shown: pro matches are few, STRATZ rows are many but noisy."""
        return bd.get("least") or ([.015, 150] if bd.get("est") else [.02, 30])

    def late(self, b: dict) -> list[int]:
        """Late items: D2PT's inventories of 55+ minute games; STRATZ has none, there it is what people buy after minute 30."""
        bd = b["bd"]
        if not bd.get("est"):
            return (bd.get("anchor_lategame_inventories") or {}).get("55+") or []
        core, least = {i["raw_item_id"] for i in bd["core_items"]}, self.least(bd)
        out = [i for i in self.whole(b, bd["items_mid_late"]) if i["raw_item_id"] not in core and i["avg_minute"] >= 30
               and i["pr"] >= least[0] and i["count"] >= least[1]]
        parts = self.implied(b, core | {i["raw_item_id"] for i in out})
        return [i["raw_item_id"] for i in sorted(out, key=lambda i: -i["pr"]) if i["raw_item_id"] not in parts][:8]

    def situational(self, b: dict, core_ids: set[int], limit: int = 10) -> list[dict]:
        bd = b["bd"]
        least = self.least(bd)
        out = [i for i in bd.get("items_mid_late", [])
               if i["raw_item_id"] not in core_ids and i.get("pr", 0) >= least[0] and i.get("count", 0) >= least[1]
               and not self.c.is_recipe(i["raw_item_id"])]
        parts = self.implied(b, core_ids | {i["raw_item_id"] for i in out})
        out = [i for i in self.whole(b, out) if i["raw_item_id"] not in parts]
        if bd.get("est"):
            late = set(self.late(b))
            out = [i for i in out if i["raw_item_id"] not in late]
            return sorted(out, key=lambda i: -i["pr"])[:16]       # thousands of games: the common ones first, the page puts them on its time line
        lift = self.lifts(b)
        out.sort(key=lambda i: -lift(i))
        return out[:limit]

    def parts(self, iid: int) -> set[int]:
        """Every component of an item, at any depth."""
        out: set[int] = set()
        for k in self.c.items.get(self.c.item_key.get(iid, ""), {}).get("components") or []:
            c = (self.c.items.get(k) or {}).get("id")
            if c and c not in out:
                out |= {c} | self.parts(c)
        return out

    @staticmethod
    def lifts(b: dict):
        """Late items win more only because the game got that far with that much gold (correlation 0.68 with the minute),
        so an item is judged against a straight line win rate ~ minute over this build's items. Few games pull it to 0."""
        rows = [(i.get("avg_minute") or 0, i.get("win_rate") or 0, i.get("count") or 1)
                for i in (b["bd"].get("items_mid_late") or []) + (b["bd"].get("core_items") or []) if (i.get("avg_minute") or 0) >= 8]
        n = sum(r[2] for r in rows)
        base = (b["row"]["num_wins"] / max(b["row"]["num_matches"], 1)) if not rows else sum(r[1] * r[2] for r in rows) / n
        mx = sum(r[0] * r[2] for r in rows) / n if rows else 0
        var = sum(r[2] * (r[0] - mx) ** 2 for r in rows)
        k = max(0.0, sum(r[2] * (r[0] - mx) * (r[1] - base) for r in rows) / var) if len(rows) >= 5 and var else 0.0

        def lift(i: dict) -> float:
            c = i.get("count") or 0
            t = max(i.get("avg_minute") or 0, 8)
            return ((i.get("win_rate") or 0) - base - k * (t - mx)) * c / (c + 150)
        return lift

    def starts(self, b: dict) -> list:
        """Starting items as the D2PT page shows them ("most common opening inventories"):
        starting_inventory_options, exact observed inventories; older payloads fall back to
        starting_items_new."""
        bd = b["bd"]
        sets = []
        for opt in bd.get("starting_inventory_options") or []:
            if not isinstance(opt, list) or len(opt) < 2 or not isinstance(opt[1], dict):
                continue
            ids = sorted(int(x["item_id"]) for x in opt[0] if isinstance(x, dict) and x.get("item_id"))
            if ids:
                sets.append([ids, opt[1]])
        if not sets:
            sets = bd.get("starting_items_new") or []
        sets = sorted(sets, key=lambda s: -s[1].get("count", 0))[:3]
        # the most common one goes first, unless another clearly wins more: small differences here are luck
        up = [s for s in sets[1:] if better(s[1], sets[0][1], 2)]
        if up:
            best = max(up, key=lambda s: s[1]["win_rate"]); sets.remove(best); sets.insert(0, best)
        return sets


def write_guide(c: Constants, builds: Builds, b: dict) -> None:
    if b.get("empty"):
        return
    npc = b["hero"]["name"]
    short = npc.replace("npc_dota_hero_", "")
    if not WRITE_GUIDES or not re.fullmatch(r"[a-z0-9_]+", short):
        return
    if not os.path.isdir(ITEMBUILDS):
        return                                  # Dota not installed here: nothing to patch
    path = os.path.join(ITEMBUILDS, f"default_{short}.txt")
    old = None
    try:
        with open(path, "rb") as f:
            old = f.read()
    except OSError:
        pass
    if old is not None and b'"author"\t\t"D2PT"' not in old:
        # Valve's guide (first run, or a game update restored it): keep the newest original
        try:
            os.makedirs(GUIDE_BACKUP, exist_ok=True)
            bak = os.path.join(GUIDE_BACKUP, f"default_{short}.txt")
            shutil.copy2(path, bak + ".tmp")
            os.replace(bak + ".tmp", bak)
        except OSError as e:
            log(f"guide backup failed: {e}")
            return                              # never overwrite an original we could not save

    def block(title, ids):
        lines = "".join(f'\t\t\t"item"\t\t"item_{c.item(i)["key"]}"\n' for i in ids)
        return f'\t\t"{title}"\n\t\t{{\n{lines}\t\t}}\n'

    starts = builds.starts(b)
    core = builds.core(b)
    sit = builds.situational(b, {i["raw_item_id"] for i in core})
    late = builds.late(b)
    secs = []
    if starts:   # same pick as the panel
        best = starts[0]
        secs.append(block(f"D2PT Start {pct(best[1].get('win_rate'))}", best[0]))
    if core:
        early = [i["raw_item_id"] for i in core if i.get("avg_minute", 0) < 12]
        mid = [i["raw_item_id"] for i in core if i.get("avg_minute", 0) >= 12]
        if early:
            secs.append(block("D2PT Early", early))
        if mid:
            secs.append(block("D2PT Core", mid))
    if sit:
        secs.append(block("D2PT Situational", [i["raw_item_id"] for i in sit]))
    shown = {i["raw_item_id"] for i in core} | {i["raw_item_id"] for i in sit}
    late = [i for k, i in enumerate(late) if i not in shown and i not in late[:k]]
    if late:
        secs.append(block("D2PT Late", late))
    row = b["row"]
    text = ('"itembuilds"\n{\n\t"author"\t\t"D2PT"\n'
            f'\t"hero"\t\t\t"{npc}"\n'
            f'\t"Title"\t\t\t"D2PT pos {b["pos"]} {pct(row["num_wins"] / max(row["num_matches"], 1))}"\n'
            '\t"Items"\n\t{\n' + "".join(secs) + "\t}\n}\n")
    data = text.encode("utf-8")
    if data == old:
        return
    try:
        with open(path + ".d2pt.tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".d2pt.tmp", path)
    except OSError as e:
        log(f"guide write failed: {e}")


def better(a: dict, b: dict, z: float) -> bool:
    """a wins more than b by more than z standard errors."""
    na, nb = a.get("count") or 0, b.get("count") or 0
    return na >= 30 and nb >= 30 and (a.get("win_rate") or 0) - (b.get("win_rate") or 0) > z * math.sqrt(.25 / na + .25 / nb)


def talent_rows(c: Constants, b: dict) -> list:
    out = []
    for t in (b.get("bd") or {}).get("talents") or []:
        sides = [t.get("left") or {}, t.get("right") or {}]
        side = max((0, 1), key=lambda k: sides[k].get("pick_rate") or sides[k].get("pr") or 0)
        best = sides[side]
        if not best:
            continue
        out.append((t.get("lvl"), best.get("ability_id"), best.get("displayName") or best.get("name", "?"),
                    best.get("pick_rate") or best.get("pr") or 0, best.get("win_rate"), side))
    return sorted(out, key=lambda r: r[0] or 0)


def build_model(builds: Builds, b: dict) -> dict:
    """Lists the mod needs, plus the flat value stream it decodes from image sizes."""
    if b.get("empty"):
        return {"values": [0], "starts": [], "core": [], "sit": [], "late": [], "skills": []}
    starts = builds.starts(b)
    core = builds.core(b)
    sit = builds.situational(b, {i["raw_item_id"] for i in core})
    late = builds.late(b)
    abil = b["bd"].get("abilities_new") or []
    seq, seq_st = (max(abil, key=lambda a: a[1].get("count", 0)) if abil else ([], {}))
    seq = [a for a in seq[:18] if not builds.c.ability_key.get(a, "").startswith("special_bonus")]      # talents have their own list
    v = [len(starts)]
    for ids, _st in starts:
        v += [len(ids)] + list(ids)
    v += [len(core)] + [i["raw_item_id"] for i in core]
    v += [len(sit)] + [i["raw_item_id"] for i in sit]
    v += [len(late)] + list(late)
    v += [len(seq)] + seq
    return {"values": [len(v)] + v, "starts": starts, "core": core, "sit": sit, "late": late,
            "skills": seq, "skills_st": seq_st}


def _q(x, mul=1000, lo=0, hi=9999) -> int:
    try:
        return max(lo, min(hi, int(round((x or 0) * mul))))
    except Exception:
        return 0


def values_v2(builds: Builds, b: dict | None, err: str | None, ban_min: int) -> list[int]:
    """Numbers-only stream for native labels. Every value is 0..9999 (one image each)."""
    if not b:
        return [2, 0, ban_min]
    v = [2, b["pos"], ban_min]
    age_h = (time.time() - b["fetched"]) / 3600 if b.get("fetched") else 0
    v += [_q(age_h, 1)]
    if b.get("empty"):
        return v + [0]
    row = b["row"]
    v += [1, _q(row["num_wins"] / max(row["num_matches"], 1)), row["num_matches"] // 10000, row["num_matches"] % 10000]
    roles = {r["pos"]: r for r in b["roles"]}
    for p in range(1, 6):
        r = roles.get(p, {})
        v += [_q(r.get("share", 0)), _q(r.get("wr", 0))]
    m = build_model(builds, b)
    v += [len(m["starts"])]
    for ids, st in m["starts"]:
        v += [len(ids)] + list(ids) + [_q(st.get("win_rate")), min(st.get("count", 0), 9999),
                                       max(0, min(9999, int(math.floor((st.get("lane_advantage") or 0) * 10 + 0.5)) + 5000))]
    for key in ("core", "sit"):
        lst = m[key]
        v += [len(lst)]
        for it in lst:
            v += [it["raw_item_id"], _q(it.get("win_rate")), _q(it.get("avg_minute"), 10), _q(it.get("pr"))]
    v += [len(m["late"])] + list(m["late"])
    st = m.get("skills_st") or {}
    v += [len(m["skills"])] + list(m["skills"]) + [_q(st.get("win_rate")), min(st.get("count", 0), 9999)]
    tal = talent_rows(builds.c, b)
    v += [len(tal)]
    for lvl, aid, _name, pr, wr, side in tal:
        v += [lvl or 0, side, aid or 0, _q(pr), _q(wr)]
    v += level_shares(b["bd"])
    v += pro_build(b["bd"])
    lift = builds.lifts(b)
    code = lambda i: max(0, min(9999, 5000 + round(1000 * lift(i))))
    pool = builds.pool(b, {i["raw_item_id"] for key in ("core", "sit") for i in m[key]})
    minute = {i["raw_item_id"]: i.get("avg_minute") for i in b["bd"].get("items_mid_late") or []}      # when a late item is usually bought, 0 = unknown
    return v + [b.get("src", 0)] + [       # 0 = D2PT, 4 = STRATZ Divine/Immortal, 5 = pro matches
        code(i) for key in ("core", "sit") for i in m[key]] + [len(pool)] + [
        x for i in pool for x in (i["raw_item_id"], min(99, round(100 * i["pr"])) * 100 + min(99, round(100 * i["win_rate"])), code(i))] + [
        round(minute.get(i) or 0) for i in m["late"]] + pro_games(b["bd"])


def pro_games(bd: dict) -> list[int]:
    """Whole builds of single pro games: name, won, minutes, kills, deaths, assists, then item and minute pairs."""
    games = bd.get("pro_games") or []; out = [len(games)]
    for g in games:
        cps = [ord(ch) if ord(ch) <= 9999 else ord("?") for ch in g["name"][:14]]
        out += [len(cps), *cps, g["won"], g["min"], *g["kda"], len(g["items"])] + [x for i in g["items"] for x in i]
    return out


def level_shares(bd: dict) -> list[int]:
    """Per skill level: which ability pros take, share by match count over all listed orders (top 3)."""
    seqs = [(s[0], (s[1] or {}).get("count") or 0) for s in (bd.get("abilities_new") or [])
            if isinstance(s, list) and len(s) == 2 and isinstance(s[0], list) and not bd.get("est")]   # one rebuilt order has no shares
    total = sum(c for _, c in seqs)
    n = max((len(q) for q, _ in seqs), default=0)
    out = [n if total else 0]
    if not total:
        return out
    for lvl in range(n):
        cnt: dict[int, int] = {}
        for q, c in seqs:
            if lvl < len(q):
                cnt[q[lvl]] = cnt.get(q[lvl], 0) + c
        top = sorted(cnt.items(), key=lambda kv: -kv[1])[:3]
        out.append(len(top))
        for aid, c in top:
            out += [int(aid), _q(c / total)]
    return out


def pro_build(bd: dict) -> list[int]:
    """Most common full purchase order + the highest-MMR player who played exactly it.
    Layout: nIds, ids..., matches, nameLen, codepoints..., mmr, kills, deaths, assists, minutes"""
    ab = bd.get("anchor_build") or []
    ids = [int(x) for x in (ab[0] if ab and isinstance(ab[0], list) else []) if isinstance(x, int)][:16]
    if not ids:
        return [0]
    out = [len(ids)] + ids + [min(int(ab[1] if len(ab) > 1 and isinstance(ab[1], int) else 0), 9999)]
    games = [m for m in (bd.get("anchor_build_matches") or []) if isinstance(m, dict)]
    best = max(games, key=lambda m: m.get("mmr") or 0, default=None)
    if not best:
        return out + [0]
    name = str((best.get("player") or {}).get("name") or "")[:20]
    cps = [ord(ch) if ord(ch) <= 9999 else ord("?") for ch in name]
    out += [len(cps)] + cps
    out.append(min(int(best.get("mmr") or 0), 9999))
    for k in ("kills", "deaths", "assists"):
        out.append(max(0, min(int(best.get(k) or 0), 9999)))
    out.append(min(int((best.get("duration") or 0) // 60), 9999))
    return out


def _png_chunk(tag: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)


@functools.lru_cache(maxsize=None)      # at most 10000 entries of ~70-200 bytes
def _value_png(v: int) -> bytes:
    w, h = v % 100 + 1, v // 100 + 1
    raw = (b"\x00" + b"\x00" * (4 * w)) * h            # filter byte + transparent RGBA pixels per row
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + _png_chunk(b"IDAT", zlib.compress(raw, 9))
            + _png_chunk(b"IEND", b""))


def value_png(v) -> bytes:
    """Encode 0..9999 as image size: width = v%100+1, height = v//100+1."""
    try:
        v = max(0, min(int(v), 9999))
    except (TypeError, ValueError):
        v = 0
    return _value_png(v)


# ----------------------------------------------------------------------------- HTTP

REFRESH = 600.0          # re-read an in-memory build (from the disk cache, or D2PT once TTL expired) this often
FAIL_BACKOFF = 30.0      # after a failed build, don't try that key again for this long
V2_TTL = 300.0           # a v2 stream stays frozen for one load (mod gives up after ~60 s); idle entries expire
V2_MAX = 256
POSITIONS = ("auto", "1", "2", "3", "4", "5")
MATRIX = os.path.expanduser("~/.local/share/d2pt-grids/matrix.json")
ROLE_TTL = 2 * 3600.0    # the draft's role is used for this match only
RESET_POS = "0"     # the mod sends pos=0 to forget the saved position and go back to auto


class App:
    def __init__(self) -> None:
        os.makedirs(DATA, exist_ok=True)
        self.c = Constants()
        self.client = D2PTClient()
        self.builds = Builds(self.c, self.client)
        self.data: dict[tuple, tuple[dict, dict, float]] = {}  # key -> (build, model, built_at)
        self.v2cache: dict[tuple, list] = {}   # (hero, pos, nonce) -> [last_used, stream], stable within one load
        self.inflight: dict[tuple, threading.Event] = {}
        self.failed_at: dict[tuple, float] = {}
        self.lock = threading.Lock()           # guards the dicts above; never held during I/O
        self.errors: dict[tuple, str] = {}
        self.role = (None, 0.0)     # position I queued for, sent by the draft helper, and when

    @staticmethod
    def norm_pos(pos: str) -> str:
        return pos if pos in POSITIONS else "auto"

    def _work(self, key):
        npc, pos = key
        b = None
        try:
            b = self.builds.build(npc, pos)
            model = build_model(self.builds, b)
            with self.lock:
                self.data[key] = (b, model, time.time())
                self.errors.pop(key, None)
                self.failed_at.pop(key, None)
        except RateLimited as e:
            log(f"build {key}: {e}")
            with self.lock:
                self.errors[key] = str(e)
                self.failed_at[key] = time.time()
        except Exception as e:
            log(f"build {key} failed: {e}\n{traceback.format_exc()}")
            with self.lock:
                self.errors[key] = str(e)
                self.failed_at[key] = time.time()
        finally:
            with self.lock:
                ev = self.inflight.pop(key, None)
            if ev:
                ev.set()        # value requests go on now; the guide file is written after
        if b is not None and (pos == "auto" or pos == self.client.pos_pref(npc)):
            try:
                write_guide(self.c, self.builds, b)
            except Exception as e:
                log(f"guide {npc}: {e}")

    def note_pick(self, npc: str) -> None:
        if npc in self.c.by_npc:
            self.client.note_pick(npc)

    def pros_loop(self) -> None:
        """Pro games of every hero, one slow request at a time (the SQL page answers 429 to anything quicker), so a pick never waits for them."""
        time.sleep(20); fails = 0
        while True:
            pause = 1800
            for h in sorted(self.c.heroes):
                p = os.path.join(CACHE, f"pros_{h}.json")
                if os.path.exists(p) and time.time() - os.path.getmtime(p) < pros.TTL:
                    continue
                try:
                    pros.load(h, CACHE, True); fails = 0; time.sleep(PROS_EVERY)
                except Exception as e:
                    log(f"pro games of hero {h}: {e}"); pause = min(3600, 300 * 2 ** fails); fails += 1      # the day's share of requests is used up: asking every 5 minutes only delays it
                    break
            time.sleep(pause)

    def prefetch_loop(self) -> None:
        """Keep builds of the most-picked heroes fresh, slowly, so picks are instant and cost no requests."""
        time.sleep(60)
        while True:
            try:
                picks = self.client.picks()
                # most picked first, recent picks break ties
                order = sorted(picks.items(), key=lambda kv: (-kv[1][0], -kv[1][1]))[:PREFETCH_TOP]
                done = 0
                for npc, _ in order:
                    if time.time() < self.client.banned_until:
                        break
                    if npc not in self.c.by_npc:
                        continue
                    t0 = self.client.last
                    try:
                        self.builds.build(npc, "auto")
                        done += 1
                    except Exception as e:
                        log(f"prefetch {npc}: {e}")
                    if self.client.last != t0:          # only pause after real D2PT requests
                        time.sleep(BG_INTERVAL + random.uniform(0, 4))
                if order:
                    log(f"prefetch pass: {done}/{len(order)} heroes checked")
            except Exception as e:
                log(f"prefetch loop error: {e}")
            time.sleep(PREFETCH_EVERY)

    def ensure(self, npc: str, pos: str, wait: float = 25.0):
        """Return (build, model, error) for the key. Cached data is returned at once (refreshed in the
        background when old); missing data starts ONE shared fetch that every caller waits on."""
        pos = self.norm_pos(pos)
        if npc not in self.c.by_npc:
            return None, None, f"unknown hero {npc[:40]}"
        key = (npc, pos)
        now = time.time()
        with self.lock:
            bm = self.data.get(key)
            if bm and now - bm[2] < REFRESH:
                return bm[0], bm[1], None
            ev = self.inflight.get(key)
            if ev is None and now - self.failed_at.get(key, 0) >= FAIL_BACKOFF:
                ev = threading.Event()
                self.inflight[key] = ev
                threading.Thread(target=self._work, args=(key,), daemon=True).start()
            err = self.errors.get(key)
        if bm:
            return bm[0], bm[1], None          # stale-while-revalidate
        if ev is None:
            return None, None, err or "loading"
        ev.wait(wait)
        with self.lock:
            bm = self.data.get(key)
            err = self.errors.get(key)
        return (bm[0], bm[1], None) if bm else (None, None, err or "loading")

    def has_build(self, npc: str, pos: str) -> bool:
        """False once D2PT is known to have no build for this hero on this position (off-role picks)."""
        with self.lock:
            hit = self.data.get((npc, pos))
        return not (hit and hit[0].get("empty"))

    def v2_stream(self, npc: str, pos: str, nonce: str) -> list[int]:
        # remembered position per hero: an explicit pick is saved, "auto" uses it, "0" forgets it
        preferred, asked, role = False, pos, None
        if npc in self.c.by_npc:
            if pos == RESET_POS:
                self.client.set_pos_pref(npc, None)
                self.role = (None, 0.0)
                pos = "auto"
            elif pos in POSITIONS and pos != "auto":
                self.client.set_pos_pref(npc, pos)
                self.role = (None, 0.0)         # a click in the shop beats the role from the draft
                preferred = True
            elif pos == "auto":
                pref = self.client.pos_pref(npc)
                role = self.role[0] if time.time() - self.role[1] < ROLE_TTL else None
                if role and self.has_build(npc, role):
                    pos = role
                else:
                    role = None
                if not role and pref in POSITIONS:
                    pos, preferred = pref, True
        pos = self.norm_pos(pos)
        ck = (npc, pos, nonce, preferred)
        now = time.time()
        with self.lock:
            hit = self.v2cache.get(ck)
            if hit is not None and now - hit[0] < V2_TTL:       # older = another match that counts its loads from the same number
                hit[0] = now
                return hit[1]
        # never hold the image request long: Panorama gives up on slow images and the mod would read a
        # placeholder size as data. Answer "loading" fast; the mod asks again with a new nonce.
        b, _m, err = self.ensure(npc, pos, wait=1.5)
        if role and b and b.get("empty"):       # nobody plays the drafted role: the usual page at once, not an empty one
            preferred = self.client.pos_pref(npc) in POSITIONS
            b, _m, err = self.ensure(npc, self.client.pos_pref(npc) or "auto", wait=1.5)
        try:
            vals = values_v2(self.builds, b, err, self.client.ban_minutes() if err and "rate" in err else 0)
            if preferred and len(vals) > 1 and vals[1]:
                vals[1] += 10           # pos + 10 = "saved by the user" marker for the mod
        except Exception as e:
            log(f"values_v2 {npc} {pos} failed: {e}\n{traceback.format_exc()}")
            vals = values_v2(self.builds, None, str(e), 0)      # "no data" -> the mod retries later
        stream = [len(vals)] + vals
        with self.lock:
            hit = self.v2cache.get(ck)
            if hit is not None and now - hit[0] < V2_TTL:                 # a parallel request won: everybody uses the same stream
                hit[0] = now
                return hit[1]
            self.v2cache[ck] = [now, stream]
            if len(self.v2cache) > V2_MAX // 2:
                for k in [k for k, e in self.v2cache.items() if now - e[0] > V2_TTL]:
                    del self.v2cache[k]
                while len(self.v2cache) > V2_MAX:
                    del self.v2cache[min(self.v2cache, key=lambda k: self.v2cache[k][0])]
        if b and asked == "auto":
            self.note_pick(npc)                 # once per hero load (the mod no longer asks for hdr)
        return stream

    def piece(self, q: dict) -> bytes:
        g = lambda k, d="": q.get(k, [d])[0]
        try:
            i = int(g("i", "0") or 0)
        except ValueError:
            i = 0
        if g("k") != "v2":
            return value_png(0)
        stream = self.v2_stream(g("hero"), g("pos", "auto"), g("n"))
        return value_png(stream[i] if 0 <= i < len(stream) else 0)


APP: App | None = None


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, ctype, data: bytes):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/p.png":
                self._send(200, "image/png", APP.piece(q))
            elif u.path == "/log.png":
                log("MOD " + q.get("m", [""])[0][:2000])
                self._send(200, "image/png", value_png(0))
            elif u.path == "/role.png":
                pos = q.get("pos", [""])[0]
                if pos in ("1", "2", "3", "4", "5"):
                    APP.role = (pos, time.time())
                    log(f"role from draft: {pos}")
                self._send(200, "image/png", value_png(0))
            elif u.path == "/health":
                self._send(200, "application/json", b'{"ok":true}')
            else:
                self._send(404, "text/plain", b"not found")
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass                                # the mod dropped the image (new load / panel deleted)
        except Exception as e:
            log(f"handler error: {e}\n{traceback.format_exc()}")
            try:
                self._send(200, "image/png", value_png(0))   # "no data": the mod retries
            except Exception:
                pass

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 512      # the mod opens ~230 connections at once; the default backlog is 5

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if not isinstance(exc, (BrokenPipeError, ConnectionResetError, TimeoutError)):
            log(f"server error from {client_address}: {exc!r}")


def main() -> None:
    global APP, PORT, WRITE_GUIDES
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--data", help="data dir (cache, state, log); default ~/.local/share/d2pt-shop "
                                   "or $D2PT_SHOP_DATA")
    ap.add_argument("--no-guide", action="store_true", help="don't write Dota itembuilds guide files")
    ap.add_argument("--no-prefetch", action="store_true", help="don't run the background prefetch loop")
    a = ap.parse_args()
    if a.data:
        set_data(a.data)
    PORT = a.port
    WRITE_GUIDES = not a.no_guide
    APP = App()
    if not a.no_prefetch:
        threading.Thread(target=APP.prefetch_loop, daemon=True).start()
        threading.Thread(target=APP.pros_loop, daemon=True).start()
    if APP.client.banned_until > time.time():
        log(f"D2PT ban remembered: no requests for {APP.client.ban_minutes()} min")
    srv = Server(("127.0.0.1", PORT), Handler)
    log(f"listening on 127.0.0.1:{PORT} (data {DATA})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
