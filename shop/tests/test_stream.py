"""Offline tests for the v2 number stream. Run: python3 -I -m unittest discover -s tests -v

Uses a temp COPY of ~/.local/share/d2pt-shop (constants + cache); every network call is refused,
except where a test installs a fake urlopen that serves the cached JSON.
"""
import sys
import importlib.util
import json
import os
import shutil
import struct
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "d2pt_shop.py")
REAL_DATA = os.path.expanduser("~/.local/share/d2pt-shop")
HEROES = {"npc_dota_hero_naga_siren": 89, "npc_dota_hero_antimage": 1}


def _blocked(*a, **k):
    raise urllib.error.URLError("network disabled in tests")


urllib.request.urlopen = _blocked
spec = importlib.util.spec_from_file_location("d2pt_shop_under_test", SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.log = lambda msg: None      # keep test output clean


def parse(v):
    """Python port of d2ptParse (src/d2pt_shop.src.js); also returns how many values it consumed."""
    i = 0

    def n():
        nonlocal i
        i += 1
        return v[i - 1]

    def take(k):
        nonlocal i
        i += k
        return v[i - k:i]

    def items():
        return [{"id": n(), "wr": n() / 1000, "min": n() / 10, "pr": n() / 1000} for _ in range(n())]

    d = {"ver": n(), "pos": n(), "ban": n()}
    if i >= len(v):
        return d, i
    d["age"] = n()
    d["has"] = n()
    if not d["has"]:
        return d, i
    d["wr"] = n() / 1000
    hi, lo = n(), n()
    d["matches"] = hi * 10000 + lo
    d["roles"] = [{"pos": p, "share": n() / 1000, "wr": n() / 1000} for p in range(1, 6)]
    d["starts"] = []
    for _ in range(n()):
        ids = take(n())
        d["starts"].append({"ids": ids, "wr": n() / 1000, "count": n(), "lane": (n() - 5000) / 10})
    d["core"] = items()
    d["sit"] = items()
    d["late"] = take(n())
    d["seq"] = take(n())
    d["seqWr"] = n() / 1000
    d["seqCount"] = n()
    d["tal"] = [{"lvl": n(), "side": n(), "aid": n(), "pr": n() / 1000, "wr": n() / 1000} for _ in range(n())]
    d["lvl"] = []
    if i < len(v):
        for _ in range(n()):
            d["lvl"].append([{"aid": n(), "share": n() / 1000} for _ in range(n())])
    d["pro"] = None
    if i < len(v):
        k = n()
        if k:
            pro = {"ids": take(k), "count": n(), "name": ""}
            nl = n()
            if nl:
                pro["name"] = "".join(chr(c) for c in take(nl))
                pro.update(mmr=n(), k=n(), d=n(), a=n(), minutes=n())
            elif i < len(v):
                pass
            d["pro"] = pro
    if i < len(v):
        d["src"] = n()
        d["lift"] = [(n() - 5000) / 1000 for _ in d["core"] + d["sit"]]
        d["pool"] = [(n(), n(), n()) for _ in range(n())]
        d["late_min"] = [n() for _ in d["late"]]
        d["pros"] = [{"name": "".join(map(chr, take(n()))), "won": n(), "min": n(), "kda": take(3), "items": [(n(), n()) for _ in range(n())]} for _ in range(n())]
    return d, i


def png_value(b: bytes) -> int:
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", b[16:24])
    return (w - 1) + 100 * (h - 1)


@unittest.skipUnless(os.path.isdir(os.path.join(REAL_DATA, "cache")), "no local d2pt-shop cache")
class StreamTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="d2pt-test-")
        for sub in ("constants", "cache"):
            shutil.copytree(os.path.join(REAL_DATA, sub), os.path.join(self.tmp, sub))
        m.set_data(self.tmp)
        m.WRITE_GUIDES = False
        self.app = m.App()
        self.app.client.banned_until = 0
        self.app.client.last = 0
        self._min = m.MIN_INTERVAL

    def tearDown(self):
        m.MIN_INTERVAL = self._min
        urllib.request.urlopen = _blocked
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _have(self, hid, p=1):
        return os.path.exists(os.path.join(self.tmp, "cache", f"builds_{hid}_{p}.json"))

    def test_whole(self):
        """Perseverance built into Mage Slayer at once is hidden, Magic Wand carried for ten minutes stays, unsold items go."""
        c = m.Constants(); c.shop = c.shop or set(c.items); b = m.Builds(c, None)
        it = lambda k, pr, t: {"raw_item_id": c.items[k]["id"], "pr": pr, "avg_minute": t}
        rows = [it("pers", .5, 16), it("mage_slayer", .5, 16), it("magic_wand", .9, 5), it("holy_locket", .8, 17), it("eternal_shroud", .5, 20)]
        got = [c.item_key[i["raw_item_id"]] for i in b.whole({"bd": {}}, rows)]
        self.assertEqual(got, ["mage_slayer", "magic_wand", "holy_locket"])

    def test_value_png_roundtrip(self):
        for v in (0, 1, 42, 99, 100, 101, 5467, 9998, 9999):
            self.assertEqual(png_value(m.value_png(v)), v)
        self.assertEqual(png_value(m.value_png(123456)), 9999)
        self.assertEqual(png_value(m.value_png(-5)), 0)
        self.assertIs(m.value_png(77), m.value_png(77))     # cached bytes

    def test_stratz(self):
        """What people of my own rank buy, from STRATZ."""
        m.MIN_INTERVAL = 0
        rows = {"full": [{"itemId": 1, "instance": 0, "time": 20, "matchCount": 700, "winCount": 400},
                         {"itemId": 36, "instance": 0, "time": 5, "matchCount": 900, "winCount": 450}],
                "start": [{"itemId": 44, "instance": 0, "matchCount": 900, "winCount": 450}],
                "boot": [{"itemId": 63, "timeAverage": 480, "matchCount": 800, "winCount": 410}],
                "mn": [{"abilityId": a, "level": l, "matchCount": 1000, "winCount": 520} for a, l in ((5003, 1), (5004, 2), (7314, 4), (5006, 6))],
                "mx": [{"abilityId": a, "level": l, "matchCount": 1000} for a, l in ((5003, 7), (5004, 11), (7314, 15))]}
        asked = []
        old = m.stratz.fetch, m.stratz.ready, m.my_bracket; m.my_bracket = lambda: 2
        m.pros.fetch = lambda h: []; m.stratz.fetch, m.stratz.ready = lambda h, p, b: asked.append((h, p, b)) or rows, lambda: True
        try:
            for f in os.listdir(os.path.join(self.tmp, "cache")):
                if f.startswith(("stratz", "pros_", "builds_1_2.")):
                    os.remove(os.path.join(self.tmp, "cache", f))
            npc = "npc_dota_hero_antimage"
            def load(pos, n):
                s = self.app.v2_stream(npc, pos, n)
                d, used = parse(s[1:])
                self.assertEqual(used, len(s) - 1)
                return d
            self.app.client.banned_until = time.time() + 999
            d = load("2", "b")
            self.assertEqual((d["src"], d["matches"], d["pos"] % 10), (3, 1000, 2))
            self.assertEqual({x["id"] for x in d["core"]}, {1, 36, 63} & {x["id"] for x in d["core"]})
            self.assertEqual(d["seq"][:6], [5003, 5004, 5003, 7314, 5003, 5006])
            self.assertEqual(asked, [(1, 2, 2)])
        finally:
            m.stratz.fetch, m.stratz.ready, m.my_bracket = old

    def test_stratz_rates(self):
        """An ability counted twice (Beastmaster) does not halve every rate; one kind of boots on the path; one Dagon; Aghanim's Scepter is shown
        next to its Blessing, a cheap part of a listed item is not."""
        c = self.app.c; i = lambda k: c.items[k]["id"]; m_ = lambda k, n, t: {"itemId": i(k), "instance": 0, "time": t, "matchCount": n, "winCount": n // 2}
        st = {"full": [m_("black_king_bar", 700, 27), m_("dagon", 300, 25), m_("dagon_2", 290, 27), m_("ultimate_scepter", 200, 31), m_("ultimate_scepter_2", 90, 48), m_("lesser_crit", 160, 33), m_("greater_crit", 100, 41)],
              "start": [{"itemId": i("ward_dispenser"), "instance": 0, "matchCount": 900, "winCount": 450}],
              "boot": [{"itemId": i(k), "timeAverage": 480, "matchCount": n, "winCount": n // 2} for k, n in (("tranquil_boots", 510), ("arcane_boots", 440), ("phase_boots", 40))],
              "mn": [{"abilityId": a, "level": 1, "matchCount": n, "winCount": n // 2} for a, n in ((1, 2000), (2, 1000), (3, 1000), (4, 990))], "mx": []}
        row = m.stratz.convert(st, c, "npc_dota_hero_beastmaster"); bd = row["build_data"]; b = {"bd": bd, "row": row}; B = self.app.builds
        self.assertEqual((row["num_matches"], row["num_wins"]), (1000, 500))
        name = lambda l: [c.item_key[x["raw_item_id"]] for x in l]
        self.assertIn("tranquil_boots", name(bd["core_items"])); self.assertNotIn("arcane_boots", name(bd["core_items"]))
        self.assertIn("arcane_boots", name(bd["items_mid_late"])); self.assertNotIn("phase_boots", name(bd["items_mid_late"])); self.assertNotIn("dagon_2", name(bd["items_mid_late"]))
        self.assertEqual(bd["starting_items_new"][0][0], [i("ward_observer")])
        bd["core_items"] = [x for x in bd["core_items"] if x["avg_minute"] < 30]; bd["least"] = [.01, 30]; late = [c.item_key[x] for x in B.late(b)]
        self.assertIn("ultimate_scepter", late); self.assertIn("greater_crit", late); self.assertNotIn("lesser_crit", late)

    def test_same_number_in_another_match(self):
        """The mod counted its loads from 1 in every match: an old stream must not come back."""
        npc = "npc_dota_hero_antimage"; pages = [{"empty": True, "pos": 1, "fetched": 0}, {"empty": True, "pos": 2, "fetched": 0}]
        self.app.ensure = lambda *a, **k: (pages[0], None, None)
        a = self.app.v2_stream(npc, "auto", "1"); pages.pop(0); self.assertIs(self.app.v2_stream(npc, "auto", "1"), a)
        for e in self.app.v2cache.values(): e[0] -= m.V2_TTL + 1
        self.assertEqual(self.app.v2_stream(npc, "auto", "1")[2], 2)

    def test_drafted_role_nobody_plays(self):
        self.app.role = ("5", time.time()); self.app.ensure = lambda npc, pos, wait=0: ({"empty": True, "pos": 5 if pos == "5" else 1, "fetched": 0}, None, None)
        self.assertEqual(self.app.v2_stream("npc_dota_hero_antimage", "auto", "z")[2], 1)

    def test_empty_beats_failing(self):
        """Too few games at my rank is an answer; a main source that is down is not."""
        b = object.__new__(m.Builds); old = m.stratz.ready; m.stratz.ready = lambda: True
        def boom(*a): raise OSError("down")
        try:
            b.stratz_build = b.pros_build = lambda *a: {"empty": True}; b.d2pt_build = boom; self.assertTrue(b.build("npc", "1")["empty"])
            b.stratz_build = boom; self.assertRaises(OSError, b.build, "npc", "1")
        finally:
            m.stratz.ready = old

    def test_small_differences_are_luck(self):
        st = lambda wr, n: {"win_rate": wr, "count": n}
        first = lambda *l: m.Builds.starts(None, {"bd": {"starting_items_new": [[[k], x] for k, x in enumerate(l)]}})[0][0]
        self.assertEqual(first(st(.50, 1000), st(.53, 100)), [0])
        self.assertEqual(first(st(.50, 1000), st(.60, 500)), [1])

    def test_answers_ignore_usual_items(self):
        spec = importlib.util.spec_from_file_location("answers", os.path.join(HERE, "..", "answers.py")); a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
        # hero 1 always owns item 50; item 60 only against hero 9
        g = lambda foe: {"w": True, "t": 0, "d": 2400, "s": [0, 1, 2, 3, 4, 128, 129, 130, 131, 132], "h": [1, 2, 3, 4, 5, foe, 11, 12, 13, 14], "i": ["50,60" if foe == 9 else "50"] + [""] * 9}
        r = a.learn([g(9)] * 200 + [g(10)] * 200, 0, {50, 60}, {9: "nine", 10: "ten"})
        self.assertNotIn("50", r.get("nine", {})); self.assertGreater(r["nine"]["60"], 40); self.assertLess(r["ten"]["60"], -40)
        # a new patch: everybody starts buying item 60, and hero 9 becomes popular in the same month; that is not an answer to hero 9
        day = 86400
        p = lambda foe, t, on: {"w": True, "t": t, "d": 2400, "s": [0, 1, 2, 3, 4, 128, 129, 130, 131, 132], "h": [1, 2, 3, 4, 5, foe, 11, 12, 13, 14], "i": ["60" if on else ""] + [""] * 9}
        r = a.learn([p(9, 0, k % 2) for k in range(300)] + [p(10, 0, k % 2) for k in range(60)] + [p(9, -90 * day, k % 20 == 0) for k in range(60)] + [p(10, -90 * day, k % 20 == 0) for k in range(300)],
                    0, {60}, {9: "nine", 10: "ten"})
        self.assertLess(abs(r.get("nine", {}).get("60", 0)), 12); self.assertLess(abs(r.get("ten", {}).get("60", 0)), 12)

    def test_my_bracket(self):
        """The medal the Gem panel saved for the account that played last; no medal: the top group."""
        home = tempfile.mkdtemp(); old = os.environ["HOME"]; os.environ["HOME"] = home
        try:
            self.assertEqual(m.my_bracket(), 3)
            os.makedirs(home + "/.local/share/Steam/userdata/7/570"); os.makedirs(home + "/.local/share/d2-overplus")
            db = m.sqlite3.connect(home + "/.local/share/d2-overplus/cache.db"); db.execute("create table c (k, v)")
            for tier, want in ((11, 0), (25, 0), (31, 1), (45, 1), (51, 2), (65, 2), (71, 3), (80, 3), (None, 3)):
                db.execute("delete from c"); db.execute("insert into c values ('player:7', ?)", (json.dumps({"rank_tier": tier}),)); db.commit()
                self.assertEqual(m.my_bracket(), want, tier)
            db.close()
        finally:
            os.environ["HOME"] = old; shutil.rmtree(home)

    def test_source_order(self):
        """My rank (STRATZ) first, then pros, D2PT last; a source that fails is only skipped."""
        b = object.__new__(m.Builds); old = m.stratz.ready; m.stratz.ready = lambda: True
        def boom(*a): raise OSError("down")
        try:
            b.with_pros = lambda x, npc: x
            b.pros_build, b.stratz_build, b.d2pt_build = (lambda *a: {"src": 5}), (lambda *a: {"src": 3}), (lambda *a: {"src": 0})
            self.assertEqual(b.build("npc", "1")["src"], 3)
            b.stratz_build = boom; self.assertEqual(b.build("npc", "1")["src"], 5)
            b.pros_build = lambda *a: {"empty": True}; self.assertEqual(b.build("npc", "1")["src"], 0)
            b.d2pt_build = boom; self.assertRaises(OSError, b.build, "npc", "1")
        finally:
            m.stratz.ready = old

    def test_pro_games(self):
        c = self.app.c
        buys = [{"key": k, "time": t} for k, t in (("tango", -80), ("boots", 200), ("arcane_boots", 720), ("staff_of_wizardry", 1000), ("force_staff", 1500), ("force_staff", 1900))]
        g = {"t": 1, "d": 2400, "w": True, "lane": 1, "k": 1, "de": 2, "a": 3, "buys": buys, "skills": [], "name": "pro", "gr": 4}
        r = m.pros.convert([g] * 12, 5, c, "npc_dota_hero_witch_doctor", self.app.builds.parts)
        self.assertEqual([(c.item_key[i], t) for i, t in r["build_data"]["pro_games"][0]["items"]], [("arcane_boots", 12), ("force_staff", 25)])
        self.assertEqual([m.pros.position({"gr": a, "lane": b}) for a, b in ((4, 1), (3, 3), (0, 1), (1, 2), (2, 3))], [5, 4, 1, 2, 3])
        self.assertIsNone(m.pros.convert([g] * 9, 5, c, "npc_dota_hero_witch_doctor", self.app.builds.parts))

    def test_skill_order_has_no_talents(self):
        key = {1: "a_q", 2: "a_w", 3: "special_bonus_x"}
        fake = type("B", (), {"c": type("C", (), {"ability_key": key})(), "starts": lambda s, b: [], "core": lambda s, b: [], "situational": lambda s, b, x: [], "late": lambda s, b: []})()
        self.assertEqual(m.build_model(fake, {"bd": {"abilities_new": [[[1, 2, 1, 3], {"count": 5}]]}})["skills"], [1, 2, 1])

    def test_stream_from_cache(self):
        m.MIN_INTERVAL = 0      # builds older than 20 h first try the (blocked) network; do not wait for the request gap
        for npc, hid in HEROES.items():
            if not self._have(hid):
                continue
            with self.subTest(hero=npc):
                s = self.app.v2_stream(npc, "auto", "t1")
                self.assertEqual(s[0], len(s) - 1)
                self.assertTrue(all(isinstance(x, int) and 0 <= x <= 9999 for x in s), "value out of range")
                d, used = parse(s[1:])
                self.assertEqual(used, len(s) - 1, "parser must consume the stream exactly")
                self.assertEqual(d["ver"], 2)
                self.assertIn(d["pos"], range(1, 6))
                self.assertEqual(d["has"], 1)
                self.assertTrue(0.3 < d["wr"] < 0.8)
                self.assertGreater(d["matches"], 0)
                self.assertAlmostEqual(sum(r["share"] for r in d["roles"]), 1.0, delta=0.02)
                # auto = most played position
                best = max(d["roles"], key=lambda r: r["share"])["pos"]
                self.assertEqual(d["pos"], best)
                self.assertTrue(d["core"] and d["seq"])
                for it in d["core"] + d["sit"]:
                    self.assertTrue(0 <= it["wr"] <= 1 and 0 <= it["pr"] <= 1 and it["id"] > 0)
                for st in d["starts"]:
                    self.assertTrue(1 <= len(st["ids"]) <= 10)
                # the same nonce is frozen; the png endpoint decodes to the same numbers
                self.assertIs(self.app.v2_stream(npc, "auto", "t1"), s)
                q = lambda i: {"k": ["v2"], "hero": [npc], "pos": ["auto"], "n": ["t1"], "i": [str(i)]}
                self.assertEqual([png_value(self.app.piece(q(i))) for i in range(len(s))], s)
                self.assertEqual(png_value(self.app.piece(q(len(s) + 5))), 0)
                self.assertEqual(png_value(self.app.piece(q(-1))), 0)

    def test_bad_input_is_cheap_and_bounded(self):
        s = self.app.v2_stream("npc_dota_hero_nope", "auto", "x")
        self.assertEqual(s, [3, 2, 0, 0])                        # "no data" -> the mod retries later
        self.app.v2_stream("npc_dota_hero_antimage", "../../etc", "x")
        self.assertTrue(all(k[1] in m.POSITIONS for k in self.app.v2cache))
        self.assertEqual(self.app.inflight, {})
        for n in range(m.V2_MAX * 3):
            self.app.v2_stream("npc_dota_hero_nope", "auto", str(n))
        self.assertLessEqual(len(self.app.v2cache), m.V2_MAX)

    def test_banned_without_cache(self):
        os.remove(os.path.join(self.tmp, "cache", "page_89.json")) if os.path.exists(
            os.path.join(self.tmp, "cache", "page_89.json")) else None
        for f in os.listdir(os.path.join(self.tmp, "cache")):
            if f.startswith(("builds_89_", "pros_89", "stratz4_89_")):
                os.remove(os.path.join(self.tmp, "cache", f))
        self.app.client.banned_until = time.time() + 1800
        s = self.app.v2_stream("npc_dota_hero_naga_siren", "auto", "b")
        self.assertEqual(s[:3], [3, 2, 0])
        self.assertIn(s[3], (30, 31))                            # ban minutes for the HUD

    def test_parallel_requests_share_one_fetch(self):
        hid = 89
        if not self._have(hid):
            self.skipTest("no naga cache")
        src = os.path.join(self.tmp, "cache", f"builds_{hid}_1.json")
        with open(src) as f:
            body = json.dumps(json.load(f)["data"]).encode()
        os.remove(src)
        calls = []

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return body

        def fake(req, timeout=None):
            calls.append(req.full_url)
            time.sleep(0.3)
            if "/builds" not in req.full_url:
                raise urllib.error.URLError("unexpected request " + req.full_url)
            return Resp()

        urllib.request.urlopen = fake
        m.MIN_INTERVAL = 0
        out = [None] * 200
        ts = [threading.Thread(target=lambda k=k: out.__setitem__(k, self.app.v2_stream(
            "npc_dota_hero_naga_siren", "1", "p"))) for k in range(200)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(calls), len(set(calls)), calls)      # each source is asked once, however many callers wait
        self.assertTrue(all(o is out[0] for o in out))
        self.assertEqual(parse(out[0][1:])[0]["has"], 1)
        # cached hero stays instant while another hero's fetch is running
        urllib.request.urlopen = lambda *a, **k: (time.sleep(2), _blocked())[1]
        self.app.client.banned_until = 0
        th = threading.Thread(target=self.app.ensure, args=("npc_dota_hero_lina", "3"))
        th.start()
        t0 = time.perf_counter()
        self.app.v2_stream("npc_dota_hero_naga_siren", "1", "p2")
        self.assertLess(time.perf_counter() - t0, 0.5)
        th.join()


if __name__ == "__main__":
    unittest.main()
