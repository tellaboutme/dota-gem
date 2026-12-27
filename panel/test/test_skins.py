"""Skins without the game: catalogue rules, looks, the package and the way back. Run: python3 test/test_skins.py"""
import atexit, shutil, json, os, sys, tempfile, time, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import skins
T = tempfile.mkdtemp(); atexit.register(shutil.rmtree, T, True); atexit.register(shutil.rmtree, T + "_addons", True); A, B = "npc_dota_hero_a", "npc_dota_hero_b"; use = lambda *h: {x: "1" for x in h}
am = lambda *l: {f"asset_modifier{n}": dict(zip(("type", "asset", "modifier"), m)) for n, m in enumerate(l)}
G = {"prefabs": {"wearable": {}, "caped": {"item_slot": "back"}}, "items": {
    "1": {"prefab": "default_item", "used_by_heroes": use(A), "model_player": "m/a_sword.vmdl", "visuals": am(("particle_create", "", "p/a.vpcf"))},
    "2": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "head", "model_player": "m/a_head.vmdl"},
    "3": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "voice", "model_player": "m/v.vmdl"},
    "4": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "weapon_persona_1", "model_player": "m/p.vmdl"},
    "5": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "tail"},
    "6": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "belt"},
    "15": {"name": "t1", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "tail", "model_player": "m/h1.vmdl"},
    "16": {"name": "t2", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "tail", "model_player": "m/s2.vmdl"},
    "10": {"name": "s1", "prefab": "wearable", "used_by_heroes": use(A), "model_player": "m/s1.vmdl", "item_name": "#s1", "visuals": am(("particle", "p/hit.vpcf", "p/hit2.vpcf"))},
    "11": {"name": "h1", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "head", "model_player": "m/h1.vmdl", "visuals": {"styles": {"0": {"name": "#x"}, "1": {"model_player": "m/h1b.vmdl"}, "2": {"skin": "1"}}}},
    "12": {"name": "h2", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "head", "model_player": "m/none.vmdl"},
    "13": {"name": "h3", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "head", "model_player": "m/h1.vmdl", "visuals": {"skin": "2"}},
    "14": {"name": "s2", "prefab": "wearable", "used_by_heroes": use(A), "model_player": "m/s2.vmdl", "visuals": am(("particle_create", "", "p/s2.vpcf"))},
    "20": {"prefab": "ward", "baseitem": "1", "visuals": am(("entity_model", "npc_dota_observer_wards", "m/ward.vmdl"))},
    "21": {"prefab": "ward", "visuals": am(("entity_model", "npc_dota_observer_wards", "m/ward2.vmdl"))}},
    "item_sets": {"x": {"name": "#set", "items": {"s1": "1", "h1": "1", "gone": "1"}}}}
files = {f + "_c": f.encode() for f in "m/a_sword.vmdl m/a_head.vmdl m/s1.vmdl m/s2.vmdl m/h1.vmdl m/h1b.vmdl m/ward.vmdl m/ward2.vmdl p/a.vpcf p/s2.vpcf p/hit.vpcf p/hit2.vpcf".split()}
c = skins.build(G, {"s1": "Меч"}, {"s1": "Sword", "set": "Set"}, {A: dict(id=1, en="A", ru="А", attr=0), B: dict(id=2, en="B", ru="Б", attr=0)}, files.__contains__)
a = c["heroes"][A]
assert list(c["heroes"]) == [A] and set(a["slots"]) == {"weapon", "head", "tail"}, "a slot whose default has no model is there, an empty one is not; no voice, no persona, no hero without items"
assert set(a["items"]) == {"10", "11", "13", "14", "15", "16"} and a["items"]["10"]["slot"] == "weapon" and a["items"]["10"]["ru"] == "Меч", a["items"]
assert [s[0] for s in a["items"]["11"]["styles"]] == [0, 1, 2] and c["files"]["13"]["skin"] == {"0": 2} and a["sets"] == [{"en": "Set", "ru": "", "items": [10, 11]}]
# the package: written, read back, both ways of storing a file
p = T + "/x_dir.vpk"; skins.pack(files, p); r = skins.Pak(p); assert {k: r.read(k) for k in r.index} == files
# looks
os.makedirs(T + "/dota"); skins.GAME = T; skins.APP = T; os.makedirs(T + "/_internal/bin/blank-files"); open(T + "/_internal/bin/blank-files/blank.vpcf_c", "wb").write(b"blank"); skins.pack(files, T + "/dota/pak01_dir.vpk"); skins.pack({"maps/dota/world.vrman_c": b"map"}, T + "/dota/maps/dota.vpk"); atexit.register(shutil.rmtree, T + "_addons", True)
new = lambda: skins.Skins(T + "/skins.json", c, T + "/out_dir.vpk"); s = new()
assert s.pending() == 0 and s.slots(A) == ["weapon", "head", "tail"] and s.hero(1) == A and s.hero(99) is None
s.wear(A, "10.0,11.1"); assert s.pending() == 2 and s.get(A, 1, "id") == 11 and s.get(A, 1, "style") == 1
s.wear(A, "11.0,10.0,../x"); assert not s.st["heroes"][A]["looks"][0], "an item of another slot or a path is refused"
s.wear(A, "10.0,11.1"); s.wear(A, "10.0,11.1"); assert s.pending() == 2
assert s.apply() == 4 and s.pending() == 0; got = skins.Pak(T + "/out_dir.vpk"); got = {k: got.read(k) for k in got.index}
assert got == {"m/a_sword.vmdl_c": b"m/s1.vmdl", "p/a.vpcf_c": b"blank", "p/hit.vpcf_c": b"p/hit2.vpcf", "m/a_head.vmdl_c": b"m/h1b.vmdl"}, got
# without a restart of Dota: the same things in the map of a match and in the package of the demo; what the running Dota still has and the player has taken off is Valve's again
both = lambda: [{k: p.read(k) for k in p.index} for p in map(skins.Pak, (T + "/maps/dota.vpk", T + "_addons/hero_demo/pak01_dir.vpk"))]; world = {"maps/dota/world.vrman_c": b"map"}
assert both() == [{**world, **got}, got]
assert skins.others(c, s.st) == {"m/s1.vmdl_c": "m/a_sword.vmdl_c", "p/hit2.vpcf_c": "p/hit.vpcf_c", "p/s2.vpcf_c": "p/a.vpcf_c", "m/h1b.vmdl_c": "m/a_head.vmdl_c"}, "whatever sword he really has shows the look; m/s2 and m/h1 are also a tail, which the look leaves alone"
s.started(); s.wear(A, "0,11.0"); s.apply(); now = {"m/a_head.vmdl_c": b"m/h1.vmdl", "m/a_sword.vmdl_c": b"m/a_sword.vmdl", "p/a.vpcf_c": b"p/a.vpcf", "p/hit.vpcf_c": b"p/hit.vpcf"}; also = {**now, "m/h1b.vmdl_c": b"m/h1.vmdl"}; assert both() == [{**world, **also}, also], both()
s.wear(A, "0,0"); s.apply(); now["m/a_head.vmdl_c"] = b"m/a_head.vmdl"; assert both() == [{**world, **now}, now] and not os.path.exists(T + "/out_dir.vpk"), "all taken off while Dota runs"
s.started(); s.apply(); assert not os.path.exists(T + "/maps/dota.vpk") and not os.path.exists(T + "_addons/hero_demo/pak01_dir.vpk") and s.st["maps"] == [], "after a new start nothing has to be put back"
s.wear(A, "10.0,11.1"); s.apply(); os.utime(T + "/dota/pak01_dir.vpk", (1, 1)); s.started(); assert not os.path.exists(T + "/maps/dota.vpk") and skins.Pak(T + "/out_dir.vpk").index, "an update of Dota: no old map in a match"; s.apply(); assert both()[1] == got
s = new(); assert s.get(A, 0, "id") == 10 and s.pending() == 0, "survives a restart"
s.own(A, 14); s.apply(); got = skins.Pak(T + "/out_dir.vpk"); assert got.read("m/s2.vmdl_c") == b"m/s1.vmdl" and got.read("p/s2.vpcf_c") == b"blank"
s.wear(A, "14.0,0"); s.own(A, 14); s.apply(); got = skins.Pak(T + "/out_dir.vpk"); assert {k: got.read(k) for k in got.index} == {"m/a_sword.vmdl_c": b"m/s2.vmdl", "p/a.vpcf_c": b"blank"}, "the effect of the other sword is added beside, never written into the file of the usual one"
s.switch(A, 1); assert s.get(A, 0, "id") == 0 and s.pending() == 1; s.switch(A, 0); assert s.pending() == 0
s.world("ward", 21); s.world("ward", 777); assert s.world("ward") == 21 and s.pending() == 1; s.apply(); assert skins.Pak(T + "/out_dir.vpk").read("m/ward.vmdl_c") == b"m/ward2.vmdl"
del c["heroes"][A]["items"]["14"]; assert skins.plan(c, s.st)[1] == [14], "an item that a patch took away falls back to the default"
s.switch_on(0); assert s.pending() == 2; s.apply(); assert not os.path.exists(T + "/out_dir.vpk") and new().st["heroes"][A]["looks"][0], "switched off: our file is gone, the looks stay"
open(T + "/skins.json", "w").write("{broken"); assert new().st["heroes"], "a broken file: the copy before it is used"
# requests of the mod
os.replace(T + "/skins.json.bak", T + "/skins.json"); s = new(); s.switch_on(1); ask = lambda p, **q: skins.answer(s, f"/sk/{p}.png", {k: str(v) for k, v in q.items()}, lambda: started.append(1)); started = []
assert ask("wear", h=1, a="10.0,11.1") == s.pending() and ask("get", h=1, k=1, w="id") == 11 and ask("get", h=1, k=1, w="style") == 1 and ask("last") == 1
for bad in (dict(h=5, a="10.0"), dict(h="../x", a="")):
    try: ask("wear", **bad); assert False
    except ValueError: pass
import time
ask("apply", go=1)
for _ in range(100):
    if started and not s.busy: break
    time.sleep(.02)
assert started and ask("state") == 0 and os.path.exists(T + "/out_dir.vpk")
assert ask("fav", h=1) == 0 and ask("fav", h=1, w="add", a="10.0.0,11.1.0,junk") is not None and ask("fav", h=1, w="add", a="10.0.0,11.1.0") is not None and ask("fav", h=1) == 1, "a look is saved once"
assert ask("fav", h=1, n=0, k=1) == 11 and ask("fav", h=1, n=0, k=1, w="more") % 32 == 1 and ask("fav", h=1, n=9, k=0) == 0
ask("fav", h=1, w="del", a="10.0.0,11.1.0"); ask("fav", h=1, w="del", a="10.0.0,11.1.0"); assert ask("fav", h=1) == 0
assert ask("get", h=1, k=1, w="now") == 1 and ask("star", h=1, n=0) == 0 and ask("star", h=1, i=10) is not None and ask("star", h=1, n=0) == 10
look = s.text(s.hero(1)); ask("wear", h=1, a="0,0"); assert ask("marks", n=0) == 0
for bad in ("", "{}", "[1]", look.replace(s.hero(1), "nobody"), "x" * 9999): assert s.paste(bad) == 0
assert s.paste(look) == 1 and ask("get", h=1, k=1, w="id") == 11 and ask("marks", n=0) & 1
b = skins.picture(40522); assert (int.from_bytes(b[16:20], "big") - 1) + 256 * (int.from_bytes(b[20:24], "big") - 1) == 40522
# terrain: scenery of the chosen one over the default map and over the equipped one, and nothing left behind
for m in ("dota", "dota_x", "dota_y"): skins.pack({"maps/dota/world.v": m.encode(), f"maps/{m}.v": m.encode()}, f"{T}/dota/maps/{m}.vpk")
for i, m in ((30, None), (31, "dota_x"), (32, "dota_y")): c["world"]["terrain"][str(i)] = {"base": not m}; c["files"][str(i)] = {"map": m or "dota"}
s.world("terrain", 31); s.apply(); M = lambda: sorted(os.listdir(T + "/maps")) if os.path.exists(T + "/maps") else []
r = skins.Pak(T + "/maps/dota.vpk"); assert M() == ["dota.vpk"] and r.read("maps/dota/world.v") == b"dota_x" and r.read("maps/dota.v") == b"dota" and "maps/dota_x.v" not in r
s.mine("terrain", 32); assert s.pending() == 1; s.apply(); assert M() == ["dota.vpk", "dota_y.vpk"] and skins.Pak(T + "/maps/dota_y.vpk").read("maps/dota/world.v") == b"dota_x"
s.mine("terrain", 32); s.apply(); assert M() == ["dota.vpk"]; s.world("terrain", 30); s.apply(); assert M() == ["dota.vpk"] and skins.Pak(T + "/maps/dota.vpk").read("maps/dota/world.v") == b"dota", "the usual scenery, only the things are inside"
# the LowPoly map: over everything else, and off again leaves what was there
_g, n = skins.lowpoly.make, []; skins.lowpoly.make = lambda out: n.append(1) or skins.pack({"maps/dota/world.v": b"low", "models/props_tree/tree_oak_01.vmdl_c": b"tree"}, out)
s.world("terrain", 31); s.apply(); was = {k: skins.Pak(T + "/maps/dota.vpk").read(k) for k in skins.Pak(T + "/maps/dota.vpk").index}; s.low(1); q = skins.Pak(T + "/maps/dota.vpk"); assert q.read("maps/dota/world.v") == b"low" and q.read("models/props_tree/tree_oak_01.vmdl_c") == b"tree" and set(was) <= set(q.index)
s.apply(); assert skins.Pak(T + "/maps/dota.vpk").read("maps/dota/world.v") == b"low" and len(n) == 1, "kept while other things are put on, made once"
s.low(0); q = skins.Pak(T + "/maps/dota.vpk"); assert {k: q.read(k) for k in q.index} == was; s.world("terrain", 30); s.apply(); skins.lowpoly.make = _g
s.world("ward", 21); s.mine("ward", 20); s.apply(); s.switch_on(0); s.started(); s.apply(); s.started(); s.apply(); assert not os.path.exists(T + "/out_dir.vpk") and M() == []
st = {"heroes": {A: {"active": 0, "looks": [{"tail": [15, 0]}], "own": {}}}, "world": {}}; assert skins.plan(c, st)[0] == {}
st["heroes"][A]["own"] = {"tail": 16}; assert skins.plan(c, st)[0] == {"m/s2.vmdl_c": "m/h1.vmdl_c"}, "over the player's own item it is replaced"
# colours, a thing without a model that changes the body, second pieces
F = c["files"]; st = {"heroes": {A: {"active": 0, "looks": [{"head": [13, 0]}], "own": {}}}, "world": {}}; assert skins.plan(c, st)[0] == {"m/a_head.vmdl_c": "m/h1.vmdl@2_c"} and skins.raw("m/h1.vmdl@2#19090_c") == "m/h1.vmdl_c" == skins.raw("m/h1.vmdl_c")
keep, F["13"], body = F["13"], {"m": {}, "fx": [], "swap": [["m/hero.vmdl", "m/s1.vmdl", ""]], "body": {"0": 1}}, a["model"]; a["model"] = "m/hero.vmdl"
assert skins.plan(c, st)[0] == {"m/a_head.vmdl_c": "m/a_head.vmdl@hide_c", "m/hero.vmdl_c": "m/s1.vmdl@1_c"}; F["13"], a["model"] = keep, body
# an arcana changes the body by name and brings its own cut of the other items; a creature is changed by the name of its unit
G2 = {"items": {"1": {"prefab": "default_item", "used_by_heroes": use(A), "model_player": "m/a_sword.vmdl"}, "2": {"prefab": "default_item", "used_by_heroes": use(A), "item_slot": "head", "model_player": "m/a_head.vmdl"},
    "10": {"name": "s1", "prefab": "wearable", "used_by_heroes": use(A), "model_player": "m/s1.vmdl"},
    "50": {"name": "arc", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "hero_base", "visuals": {f"asset_modifier#{n}": m for n, m in enumerate([{"type": "entity_model", "asset": A, "modifier": "m/h1.vmdl"}, {"type": "model", "asset": "m/s1.vmdl", "modifier": "m/s2.vmdl"}, {"type": "model", "asset": "m/a_head.vmdl", "modifier": "m/h1b.vmdl"}, {"type": "particle", "asset": "p/a.vpcf", "modifier": "p/hit.vpcf", "style": "1"}])}},
    "51": {"name": "wolf", "prefab": "wearable", "used_by_heroes": use(A), "item_slot": "summon", "visuals": am(("entity_model", "npc_wolf", "m/s2.vmdl"))},
    "60": {"prefab": "diretowers", "visuals": am(("entity_clientside_model", "npc_tower", "m/h1.vmdl"))}, "61": {"prefab": "cursor_pack", "visuals": am(("cursor_pack", "resource/cursor/x", None))}, "62": {"prefab": "cursor_pack", "visuals": am(("cursor_pack", "resource/cursor/y", None))}}}
os.makedirs(T + "/dota/resource/cursor/x"); [open(f"{T}/dota/resource/cursor/{f}", "w").write(f) for f in ("a_vsz0.bmp", "b_vsz0.bmp", "x/a.bmp", "x/a.ani")]; os.makedirs(T + "/dota/resource/cursor/y"); open(T + "/dota/resource/cursor/y/a_vsz1.bmp", "w").write("y")
c2 = skins.build(G2, {}, {}, {A: dict(id=1, en="A", ru="А", attr=0)}, files.__contains__, {A: ["m/a_sword.vmdl"], "npc_wolf": ["m/a_head.vmdl"], "npc_tower": ["m/ward.vmdl"]})
assert set(c2["heroes"][A]["slots"]) == {"weapon", "head", "hero_base", "summon"} and c2["world"]["cursor"]["0"]["base"] and c2["files"]["61"] == {"cursor": "resource/cursor/x"}
look = lambda **l: {"heroes": {A: {"active": 0, "looks": [l], "own": {}}}, "world": {}}
assert skins.plan(c2, look(weapon=[10, 0], hero_base=[50, 0]))[0] == {"m/a_sword.vmdl_c": "m/s2.vmdl_c", "m/a_head.vmdl_c": "m/h1b.vmdl_c"}, "the arcana's cut of the chosen and of the default item"
assert skins.plan(c2, look(hero_base=[50, 0]))[0]["m/a_sword.vmdl_c"] == "m/h1.vmdl_c" and skins.plan(c2, look(summon=[51, 0]))[0] == {"m/a_head.vmdl_c": "m/s2.vmdl_c"}
_v = lambda n: bytes([n & 127 | 128 * (n > 127)]) + (_v(n >> 7) if n > 127 else b""); _f = lambda k, v: _v(k << 3 | 2) + _v(len(v)) + v if isinstance(v, bytes) else _v(k << 3) + _v(v); _i = lambda n, on: _f(1, 9 ** 9) + _f(2, 5) + _f(4, n) + (_f(18, _f(1, 1000) + _f(2, 2)) if on else b"")
assert skins.equipped(_f(1, 4) + _f(2, _f(2, _f(1, 1) + _f(2, _i(11521, 1)) + _f(2, _i(10025, 0)) + _f(2, _i(11993, 1))))) in ([11521, 11993], [11993, 11521]), "Dota's own list of what is equipped"
try: skins.equipped(b"\xff" * 40); assert False
except ValueError: pass
assert skins.plan(c2, {"heroes": {}, "world": {"dire_tower": 60}})[0] == {"m/ward.vmdl_c": "m/h1.vmdl_c"}
w = skins.Skins(T + "/w.json", c2, T + "/lang/pak65_dir.vpk"); w.st["on"] = True; w.world("cursor", 61); os.makedirs(T + "/lang/resource/cursor"); open(T + "/lang/resource/cursor/mine.ani", "w").write("mine"); w.apply(); K = T + "/lang/resource/cursor"
assert sorted(os.listdir(K)) == ["a.ani", "a.bmp", "a_vsz0.bmp", "mine.ani", "y"] and open(K + "/y/a_vsz1.bmp").read() == "x/a.bmp" and open(K + "/a_vsz0.bmp").read() == "x/a.bmp"; w.world("cursor", 0); w.apply(); assert [f for _, _, l in os.walk(K) for f in l] == ["mine.ani"], "only our files are taken away"
R = T + "/dota/resource/cursor"; os.makedirs(R + "/z"); hot = lambda **l: "".join(f'{n}\n{{\n"hotx" "{v}"\n"hoty" "{v}"\n}}\n' for n, v in l.items()); [open(f"{R}/{f}", "w").write(s) for f, s in (("cursor_db_default_vsz1.bmp", ""), ("cursor_spell_vsz1.bmp", ""), ("cursor.res", hot(cursor_spell_vsz1=24, cursor_old=7)), ("z/cursor_default.bmp", "z"), ("z/cursor_spell.bmp", "s"), ("z/cursor.res", hot(cursor_spell=14)))]
c2["files"]["61"]["cursor"] = "resource/cursor/z"; w.world("cursor", 61); w.apply(); new = " ".join(open(K + "/cursor.res").read().split()); assert open(K + "/cursor_db_default_vsz1.bmp").read() == "z", "the arrow of the menu too"; assert 'cursor_spell_vsz1 { "hotx" "14"' in new and 'cursor_old { "hotx" "7"' in new, "a cross points with its middle"; w.world("cursor", 0); w.apply(); shutil.rmtree(R + "/z"); [os.remove(f"{R}/{f}") for f in ("cursor_db_default_vsz1.bmp", "cursor_spell_vsz1.bmp", "cursor.res")]; c2["files"]["61"]["cursor"] = "resource/cursor/x"
v = skins.voices(["o/announcer_twr_01.vsnd_c", "o/announcer_twr_02.vsnd_c", "o/announcer_gone_01.vsnd_c", "n/tech_ann_twr_01.vsnd_c", "n/tech_ann_x_01.vsnd_c"], "o", "n"); assert v == {"o/announcer_twr_01.vsnd_c": "n/tech_ann_twr_01.vsnd_c", "o/announcer_twr_02.vsnd_c": "n/tech_ann_twr_01.vsnd_c"}, v
assert list(skins.kv('"a" { "asset_modifier" { "t" "1" } "asset_modifier" { "t" "2" } }')["a"].values()) == [{"t": "1"}, {"t": "2"}]
print("skins ok")
# Valve's backdrop is subtracted: on it the icon is the original again, so nothing is bitten off; with a mask the thing keeps its own grey and the smoke fades
import numpy as np
from PIL import Image
B = np.asarray(Image.open(skins.BACK).convert("RGB"), np.float32).reshape(-1, 170, 256, 3); y_, x_ = np.mgrid[:170, :256]; assert len(B) == 4
small = lambda v: np.asarray(Image.fromarray(v[4:-4, 4:-4].astype("uint8")).resize((198, 129), Image.LANCZOS), np.float32)
for b in B:
    x = b - 45 * np.exp(-((x_ - 60) ** 2 + (y_ - 60) ** 2) / 500)[..., None]; x += (255 - x) * (.6 * np.exp(-((x_ - 200) ** 2 + (y_ - 50) ** 2) / 300))[..., None] * np.array([.2, .6, 1]); x[90:130, 100:160] = b[90:130, 100:160] + 9; x[90:130, 160:166] = 15      # smoke, blue light, a blade almost as grey as the backdrop
    x = x.clip(0, 255).astype("uint8").astype(np.float32); im = Image.fromarray(x.astype("uint8")); r = np.asarray(skins.cut(im, B), np.float32); a = r[..., 3:] / 255
    assert np.abs(r[..., :3] * a + small(b) * (1 - a) - small(x)).max() < 4 and r[5, 100, 3] == 0
    m = np.zeros((170, 256), "uint8"); m[90:130, 100:166] = 255; r = np.asarray(skins.cut(im, B, Image.fromarray(m[4:-4, 4:-4]).resize((128, 84), Image.BOX)))
    k = lambda y, x: r[round((y - 4) * 129 / 162), round((x - 4) * 198 / 248)]
    assert k(110, 130)[3] == 255 and abs(k(110, 130)[:3].astype(float) - x[110, 130]).max() < 4 and k(60, 60)[3] < 60 and k(50, 200)[3] > 100 and k(20, 128)[3] == 0, (x[110, 130], k(110, 130), k(60, 60), k(50, 200), k(20, 128))
assert skins.cut(Image.new("RGB", (256, 170), (10, 90, 40)), B).mode == "RGB"
# a package bigger than the service may hold is copied file by file
import tracemalloc
big = {f"maps/dota/{i}.v": bytes([i]) * 2_000_000 for i in range(8)}; skins.pack(big, T + "/big.vpk"); del big; P = skins.Pak(T + "/big.vpk"); tracemalloc.start()
skins.pack({k: (P, k) for k in P.index}, T + "/copy.vpk"); assert tracemalloc.get_traced_memory()[1] < 5e6; tracemalloc.stop(); Q = skins.Pak(T + "/copy.vpk"); assert list(Q.index) == list(P.index) and all(Q.read(k) == P.read(k) for k in P.index)
v = b"#DefaultImage{width: 253px;height: 253px;}#LoadImage{height: 100%;visibility: collapse;overflow: clip;}"; w = skins.full_screen(v)
assert len(w) == len(v) and b"253px" not in w and w.count(b"collapse") == 1 and b"LoadImage{height: 100%;overflow" in w
# Drow's arcana: an ordinary bow goes to the bone in her hand, and Dota's own reader rules hold (built on the installed game)
import refit, struct, numpy as np
g = skins.Pak(os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/pak01_dir.vpk")); old, bone, place = skins.SEAT["19090"]; m = np.array(place, float)
for f in ("models/heroes/drow/drow_weapon", "models/items/drow/2023_crownfall_weapon/drow_scree_weapon", "models/items/drow/drow_dark_carnival/drow_dark_carnival_weapon"):      # formats 3, 4 and 5
    a = g.read(f + ".vmdl_c"); b = refit.seat(a, old, bone, m); assert struct.unpack_from("<I", b)[0] == len(b)
    mesh = lambda x: [refit.KV3(x[s:s + n]).tree["m_skeleton"]["m_bones"] for _, k, s, n in refit.blocks(x) if k == "MDAT"][0]; p, q = mesh(a), mesh(b); inv = lambda t: refit.four(t["m_invBindPose"])
    r = next(i for i, x in enumerate(p) if x["m_boneName"].lower() == old.lower()); assert q[r]["m_boneName"] == bone and all(x["m_boneName"] == bone or x["m_boneName"][0] == "~" for x in q)
    for x, y in zip(p, q): assert np.allclose(np.linalg.inv(inv(x)) @ inv(y), np.linalg.inv(inv(p[r])) @ m @ inv(p[r]), atol=2e-2), f      # every bone carries the same move
assert skins.plan({**c2, "heroes": {A: {**c2["heroes"][A], "items": {**c2["heroes"][A]["items"], "19090": {}}}}, "files": {**c2["files"], "19090": {"m": {}, "fx": [], "swap": [], "fit": {"x": "y"}}}}, look(weapon=[10, 0], hero_base=[19090, 0]))[0]["m/a_sword.vmdl_c"] == "m/s1.vmdl#19090_c"

# gems and effects that things bring: the game's own files are changed and still read back
import gems
w = g
text = lambda b: str(gems.Tree(gems.data(b)).tree["m_modelInfo"].get("m_keyValueText"))
for f in ("models/heroes/drow/drow_weapon.vmdl_c", "models/heroes/sven/sven_mask.vmdl_c"):      # a new and the oldest format
    b = gems.carry(w.read(f), [("particles/a.vpcf", "preview"), ("particles/b.vpcf", "game")]); assert text(b).count("name = resource") >= 2 and struct.unpack_from("<I", b)[0] <= len(b)
    c3 = gems.carry(b, [("particles/a.vpcf", "preview"), ("particles/c.vpcf", "preview")]); assert text(c3).count("particles/a.vpcf") == 1 and "particles/c.vpcf" in text(c3) and text(c3).count("particle_cfg_list") == 1 and "particles/c.vpcf" in dict((n, i) for i, n in gems.needs(c3))
n = 0
# an arcana's animations lie under the numbers of the usual hero, and still lean on their own poses
u, a = (w.read(f"models/heroes/terrorblade/terrorblade{x}.vmdl_c") for x in ("", "_arcana")); seq = lambda b: gems.Tree(next(b[s:s + z] for _, k, s, z in refit.blocks(b) if k == "ASEQ")).tree
act = lambda b: [next((n for n in gems.names(q) if n.startswith("ACT_")), "") for q in seq(b)["m_localS1SeqDescArray"]]; moved = gems.order(a, u); assert all(x == y or x not in act(a) for x, y in zip(act(u), act(moved)) if x) and act(a)[:len(act(u))] != act(u)
u, a = (w.read(f"models/heroes/shadow_fiend/shadow_fiend{x}.vmdl_c") for x in ("", "_arcana")); told = lambda b: [gems.names(q) for q in seq(b)["m_localS1SeqDescArray"]]; assert all(x == y for x, y in zip(told(u), told(gems.order(a, u))) if act(u) and any(n.startswith("ACT_") for n in x))
# a gem paints golden pictures too, and what Valve left white
red = gems.tint([255, 255, 255], (255, 0, 0)); assert red == [255, 0, 0], red
for f in [x for x in w.index if x.startswith("particles/econ/items/drow/") and x.endswith(".vpcf_c")][:60]: r = w.read(f); q = gems.prism(r, (10, 200, 30)); gems.Tree(gems.data(q)).tree; n += q != r
omni = w.read("particles/units/heroes/hero_juggernaut/juggernaut_omni_dash_scepter.vpcf_c"); k = gems.refit.KV3(gems.data(omni)); back = gems.refit.KV3(k.bytes({b"preview": b"another"})); assert k.h[0] == 0 and back.h[0] == 1 and b"another" in back.names and str(back.tree) == str(k.tree).replace("'preview'", "'another'")      # a block that Valve left unpacked is read, and written packed
heat = w.read("particles/econ/items/shadow_fiend/sf_fire_arcana/sf_fire_arcana_ambient_hands_heat.vpcf_c"); assert gems.Tree(gems.data(gems.prism(heat, (255, 175, 0), lambda n: "materials/gem/x.vtex"))).tree == gems.Tree(gems.data(heat)).tree, "hot air has no colour: painted, its square is seen"
assert n > 20
anim = lambda b: {str(q["m_name"]): (gems.names(q), q["m_pData"]["m_nFrames"], q["m_pData"]["m_frameblockArray"]) for q in gems.moves(b)[0].tree["m_animArray"]}
hero = w.read("models/heroes/drow/drow_base.vmdl_c"); a, b = anim(hero), anim(gems.dance(hero, ["manias_mask"])); assert gems.moves(hero)[1] == gems.moves(gems.dance(hero, ["manias_mask"]))[1], "the raw bytes are not touched"
assert a["idle_anim"][1:] != a["idle_manias_mask_anim"][1:] == b["idle_anim"][1:] and {n: x[0] for n, x in a.items()} == {n: x[0] for n, x in b.items()}, "the usual name moves like the mask's own animation"
cm = w.read("models/heroes/crystal_maiden/crystal_maiden.vmdl_c"); b = anim(gems.dance(cm, [], "freeze")); assert len({str(x[1:]) for x in b.values() if "ACT_DOTA_TAUNT" in x[0]}) == 1 and gems.dance(cm, []) == cm, "every taunt is the chosen one"
f = "particles/econ/items/naga/naga_ti8_immortal_tail/naga_ti8_immortal_ambient_glow.vpcf_c"; r = w.read(f); q = gems.unveil(r); old, now = (gems.Tree(gems.data(x)).tree for x in (r, q)); assert gems.lighten(old) and not gems.lighten(now) and len(old["m_Renderers"]) == len(now["m_Renderers"]), "nothing black behind Naga"
# teleports that are not items: pairs of start and end, no parts of an effect
e = skins.events(["particles/econ/events/ti6/teleport_start_ti6_lvl2.vpcf_c", "particles/econ/events/ti6/teleport_end_ti6_lvl2.vpcf_c", "particles/econ/events/ti6/teleport_end_ti6_lvl2_smoke.vpcf_c", "particles/econ/events/ti6/blink_dagger_start_ti6.vpcf_c"])
assert e == {("ti6", "teleport", 2): {"start": "particles/econ/events/ti6/teleport_start_ti6_lvl2.vpcf", "end": "particles/econ/events/ti6/teleport_end_ti6_lvl2.vpcf"}}, e

print("pictures and big packages ok")
# gems by Dota's own rules, on the real catalogue
real = json.load(open(os.path.expanduser("~/.local/share/d2-overplus/skins-catalog.json"))) if os.path.exists(os.path.expanduser("~/.local/share/d2-overplus/skins-catalog.json")) else None
if real and real.get("gem"):
    k = object.__new__(skins.Skins); k.st = {}; k.c = lambda: real; h = "npc_dota_hero_invoker"; i = next(i for i, x in real["heroes"][h]["items"].items() if x["slot"] == "head"); names = [x[0] for x in real["gems"]["rare"]]
    assert names[0] == "Frostbloom" and len(names) == 8 and k.gems_of(h, i, 5 + 4096) == {"colour": real["gems"]["colour"][4][2], "rare": real["gems"]["rare"][0][2]} and k.code(h, i, k.gems_of(h, i, 5 + 4096)) == 5 + 4096, "a rare effect and a colour in one number"
    G = real["gem"]; assert k.gems_of(h, real["heroes"][h]["slots"]["head"]["id"], 4096), "on the usual thing too"; assert 50 < sum(v & 3 == 2 for v in G.values()) < 1500 and all(skins.bodies(real["files"][i], "", w) for i, v in G.items() if v & 4) and {x[2] for x in real["gems"]["dance"] if x[0] == "npc_dota_hero_slark"} == {"silent_ripper"}
    import threading
    k.lock, k.save = threading.RLock(), lambda: None; n = len(real["gems"]["colour"]); assert k.own_colour("12AB9f") == n + 1 == k.own_colour("12ab9f") and k.own_colour(real["gems"]["colour"][3][2][1:]) == 4 and k.gems_of(h, i, n + 1) == {"colour": "#12ab9f"}
    k.st["gems"] = {h: {i: {"colour": "#12ab9f"}}}; l = [k.own_colour(f"0000{x:02x}") for x in range(1, 40)]; assert max(l) == 63 and min(l) > n + 1 and k.code(h, i, {"colour": "#12ab9f"}) == n + 1, "a colour in use keeps its number"
    k.st["favs"] = {"x": [k.st["colours"]]}; assert k.own_colour("abcdef") == 0, "no room"
    try: k.own_colour("zz"); raise SystemExit("took a word for a colour")
    except ValueError: pass
    print("gem rules ok")
# while a map runs every thing of a hero looks like the chosen one: "Skins" gives each its own contents back; what is applied reaches the pages of Dota's menu
if real and w.path:
    skins.GAME = os.path.dirname(os.path.dirname(w.path)); h = "npc_dota_hero_void_spirit"; os.makedirs(T + "/map"); v = skins.Skins(T + "/map.json", real, T + "/map/pak65_dir.vpk"); v.terrain = lambda *a: None; born = v.mark(); v.started(); v.wear(h, "27126.0")
    v.apply(); far = "models/items/void_spirit/void_spirit_taiji_koi_weapon/void_spirit_taiji_koi_weapon.vmdl_c"; mine_ = "models/heroes/void_spirit/void_spirit_weapon.vmdl_c"; usual = skins.Pak(skins.GAME + "/dota/pak01_dir.vpk", lambda f: f in (far, mine_)); look = lambda n: skins.Pak(f"{T}/map/maps/scenes/gem/{n}.vpk")
    demo = skins.Pak(v.addon()); assert demo.read(far) != usual.read(far), "on a map another sword looks like the chosen one"
    g = v.live(h, 0, born, True); assert look(g).read(far) == usual.read(far) and look(g).read(mine_) == usual.read(mine_) and v.live(h, g, born, True) == g, "Skins on a map: each sword is itself, asked once"
    n = v.home(0); menu = skins.Pak(v.out); on_page = {e.rpartition("/")[2] for e, _ in gems.carried(look(n).read(mine_))}; assert on_page == {"void_spirit_10th_anniversary_ambient_weapon.vpcf", "void_spirit_10th_anniversary_ambient_weapon_loadout.vpcf"} and not gems.carried(menu.read(mine_)), "the page of the hero shows the effects that are only for it"
    assert n and menu.read(mine_) != usual.read(mine_) and look(n).read(far) == usual.read(far) and v.home(n) == n == v.home(0), "the menu shows what is applied, and every other sword as it is"
    mk = "npc_dota_hero_monkey_king"; v.wear(mk, ",".join("13546.0" if s == "weapon" else "0.0" for s in v.slots(mk))); staff = real["files"][str(real["heroes"][mk]["slots"]["weapon"]["id"])]["m"][0] + "_c"; assert not any("monkey_king" in p for p in v.paged({staff: 0})), "chosen, but not applied: the page shows what a match does"
    v.apply(); n = v.home(n); assert [e for e, _ in gems.carried(look(n).read(staff))] == [real["files"]["13546"]["fx"][0]] and not gems.carried(skins.Pak(v.out).read(staff)) and not gems.carried(skins.Pak(v.addon()).read(staff)), "Monkey King shines on his page alone, in a match an effect of his crashes Dota"
    v.wear(mk, ",".join("0.0" for s in v.slots(mk))); v.apply(); n = v.home(n)
    d = v.live(h, 0, v.mark()); assert look(d).read(mine_) == usual.read(mine_) and v.live(h, d, v.mark()) == d and os.path.exists(f"{T}/map/maps/scenes/gem/{n}.vpk"), "the usual sword is itself in Skins; the package of the menu stays"
    born = v.started(); v.st["heroes"] = {}; v.apply(); n2 = v.home(n); assert look(n2).read(mine_) == usual.read(mine_), "started with the sword, taken off: Valve's own again"
    fv = "npc_dota_hero_faceless_void"; body = real["heroes"][fv]["model"] + "_c"; v.wear(fv, ",".join("18033.0" if s == "body_head" else "0.0" for s in v.slots(fv))); v.apply(); usual = skins.Pak(skins.GAME + "/dota/pak01_dir.vpk", lambda f: f == body); at_ = [v.live(fv, 0, v.mark()), v.live(fv, 0, v.mark(), True)]; assert skins.Pak(v.out).read(body) != usual.read(body) and all(look(n).read(body) == usual.read(body) for n in at_), "an arcana has replaced his body: in Skins it is his own"
    print("map and menu ok")
# the gems on the hero of the menu before "Apply": the changed files of one hero, packed as a scene of its own
if real and real.get("gem"):
    skins.GAME = os.path.dirname(os.path.dirname(w.path)); h, out = "npc_dota_hero_terrorblade", T + "/try/pak65_dir.vpk"; v = skins.Skins(T + "/try.json", real, out); start = v.mark(); assert v.live(h, 0, start) == 0, "a hero in his usual things needs nothing"
    v.wear(h, "12917.0"); assert v.live(h, 0, start) == 0, "a thing without a gem is shown by itself"
    fx = "particles/units/heroes/hero_terrorblade/terrorblade_ambient_sword_l.vpcf_c"; own = real["files"]["12917"]["m"]["0"] + "_c"; rare = real["gems"]["rare"][2][2]
    v.st["gems"] = {h: {"12917": {"colour": "#ff2020", "rare": rare}}}; n = v.live(h, 0, start); at = f"{T}/try/maps/scenes/gem"; k = skins.Pak(f"{at}/{n}.vpk"); usual = skins.Pak(skins.GAME + "/dota/pak01_dir.vpk", lambda f: f in (fx, own))
    assert n and {f"maps/scenes/gem/{n}.vmap_c", f"maps/scenes/gem/{n}/world.vwrld_c", fx, own} <= set(k.index) and k.read(fx) != usual.read(fx) and rare.encode()[:-5] in b"".join(q.encode() for _, q in gems.needs(k.read(own))) or b"particles/gem/" in k.read(own), "the scene, the red glow and the model with the effect"
    assert all(q.startswith(("materials/", f"maps/scenes/gem/{n}/")) and i == gems.number(q) for f in k.index if f.startswith("maps/") for i, q in gems.needs(k.read(f))), "the scene asks for its own files by the new name"
    assert not any(f.endswith(".vsndevts_c") for f in k.index) and sum(z[2] for z in k.index.values()) < 2e7, "no sounds, a small package"
    coin = w.read("models/particle/coin.vmdl_c"); paint = {q: f"materials/gem/{i}.vmat" for i, (_, q) in enumerate(gems.needs(coin)) if q.endswith(".vmat")}; mats = [m for g in gems.Tree(gems.data(gems.clad(coin, paint))).tree["m_materialGroups"] for m in g["m_materials"]]
    assert mats and all(m in paint.values() and getattr(m, "flag", 0) for m in mats), "a repainted model still names its materials as files: Dota refuses it otherwise"
    assert v.live(h, n, start) == n, "nothing new, nothing opened"; v.st["gems"] = {}; assert v.live(h, n, start) == 0, "the gem is taken off: the usual files again"
    v.st["gems"] = {h: {"12917": {"colour": "#2020ff"}}}; n2 = v.live(h, n, start); assert n2 not in (0, n) and sorted(os.listdir(at)) == sorted({f"{n}.vpk", f"{n2}.vpk"}), "another colour, another scene; the open one is not removed"
    v.st["applied"] = v.wanted(); assert v.live(h, 0, v.mark()) == 0, "applied and Dota started again: installed files show it"; assert v.live(h, 0, start), "applied, but the running Dota does not have it yet"; assert v.live(h, 0, -1), "nobody knows what the running Dota has"
    v.st["world"]["courier"] = i = int(next(i for i, x in real["world"]["courier"].items() if not x["base"])); v.st["gems"] = {"courier": {str(i): {"trail": real["gems"]["trail"][0][2]}}}; n3 = v.live(None, 0, v.mark()); assert any(f.endswith(".vmdl_c") for f in skins.Pak(f"{at}/{n3}.vpk").index), "the trail of a courier"
    k = real["world"]["courier"]; usual = next(real["files"][j] for j, x in k.items() if x["base"]); i = next(j for j in k if j in real["auras"] and "@" not in str(real["files"][j])); own = next(j for j in k if j != i and not k[j]["base"] and j in real["auras"] and real["auras"][j] != real["auras"][i])      # a courier brings its effects, and those of the equipped one go
    v.st["world"], v.st["mine"], v.st["gems"] = {"courier": int(i)}, {"courier": int(own)}, {"courier": {i: {"colour": "#2020ff"}}}; sw = skins.plan(real, v.st)[0]; fs = v.fetch(sw); v.alone = True; v.finish(real, sw, fs, w); v.alone = False; m = usual["courier/radiant"] + "_c"
    assert {p for p, *_ in gems.carried(fs[m])} == set(real["auras"][i]["courier/radiant"]) and all(p + "_c" in fs for p in real["auras"][i]["courier/radiant"]), "in the colour of the gem"; assert skins.BLANK in sw.values()
    assert sum("@" in str(real["files"][j]) for j in k) > 20, "golden and platinum couriers"; bare = next(j for j in k if j not in real["auras"] and not k[j]["base"]); v.st["world"], v.st["mine"], v.st["gems"] = {"courier": int(bare)}, {}, {"courier": {bare: {"colour": "#2020ff"}}}; assert v.live(None, 0, -1), "a colour is seen on one without effects too"
    i, j = [x for x in real["world"]["teleport"] if x != "0"][:2]; v.st["world"], v.st["gems"] = {"teleport": int(i)}, {}; sw = skins.plan(real, v.st)[0]; assert all(sw[b + "_c"] == real["files"][i]["swap"][n][1] + "_c" for n, (_, b, _) in enumerate(real["files"][j]["swap"][:2])), "the chosen teleport stands in for every other one"; assert v.live(None, 0, -1, False, "teleport") in (0, *range(1, 65536)) and v.gem(None, int(i), 3) == 3 and v.live(None, 0, -1, False, "teleport"), "in the colour of a gem"
    print("gems before Apply ok")
    def finished(k, sw, fs): k.finish(real, sw, fs, w); fs.update({n: b[0].read(b[1]) for n, b in fs.items() if isinstance(b, tuple) and isinstance(b[0], skins.Shelf)})      # large files wait on the disk
# effects of worn things hang on the hero: the thing is marked, his model brings the effect behind a gate, a thing in the menu keeps its own
    os.makedirs(T + "/hang"); k = skins.Skins(T + "/hang.json", real, T + "/hang/pak65_dir.vpk"); h = "npc_dota_hero_mars"; i = real["heroes"][h]["slots"]["weapon"]["id"]; k.st["heroes"] = {h: {"active": 0, "looks": [{"weapon": [23709, 0]}, {}, {}], "own": {}}}; k.st["gems"] = {h: {"23709": {"rare": real["gems"]["rare"][0][2]}}}
    fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs); usual = real["files"][str(i)]["m"][0] + "_c"; own = next(iter(real["files"]["23709"]["m"].values())) + "_c"; body = real["heroes"][h]["model"] + "_c"; on = [n for _, n in gems.needs(fs[body]) if "/gem/on/" in n]
    ice = f'particles/gem/plain/rare_{gems.number(real["gems"]["rare"][0][2]):016x}.vpcf'; deep = lambda n: [n, *(q for x in gems.children(fs[n + "_c"]) for q in deep(x))]; grow = [o for n in deep(ice) for o in gems.Tree(gems.data(fs[n + "_c"])).tree.get("m_Initializers") or () if o["_class"] == "C_INIT_CreateOnModel"]
    assert len(grow) > 4 and not any("_shadow" in q for n in deep(ice) for _, q in gems.needs(fs[n + "_c"]) if q.endswith(".vpcf") and q in gems.children(fs[n + "_c"])) and all(o["m_bUseMesh"] is False and o["m_HitboxSetName"] == gems.BOXES for o in grow) and not any(f.startswith("particles/econ/seasonal/") for f in fs), "sparks over the whole thing in a match too; the effect of other players' things stays Valve's"
    assert {"overplus_weapon", "overplus_weapon_far"} <= set(gems.spots(fs[usual])) and ice not in text(fs[usual]) and ice in text(fs[own]) and on and all(text(fs[body]).count(n) == 1 for n in on), k.note if hasattr(k, "note") else ""
    t = [gems.Tree(gems.data(fs[n + "_c"])).tree for n in on]; assert any(str(x["m_Children"][0]["m_ChildRef"]) == ice for x in t) and all(d.get("m_entityName") != "parent" for x in t for d in x["m_controlPointConfigurations"][0]["m_drivers"]); k.shelf.cleanup(); print("effects that stay ok")
    def lists(b): return [{str(x["key"]): x["value"]["m_HitBoxes"] for x in gems.Tree(b[s:s + z]).tree.get("m_hitboxsets") or ()} for _, kind, s, z in refit.blocks(b) if kind == "MDAT"]
    for f in (own, "models/heroes/terrorblade/weapon.vmdl_c", "models/items/blood_seeker/bs_grim_harvester_blade/bs_grim_harvester_blade.vmdl_c", "models/items/pudge/horrorfest_butcher/horrorfest_butcher_offhand.vmdl_c"):      # points as they are, packed in the first way, in the second one
        b = w.read(f); had = lists(b); new = lists(gems.boxes(b)); at = {n: gems.Tree(b[s:s + z]).tree["m_sceneObjects"][0] for n, (_, kind, s, z) in enumerate(refit.blocks(b)) if kind == "MDAT"}
        for n, p in gems.points(b).items(): assert np.allclose([p.min(0), p.max(0)], [[float(v) for v in at[n][q]] for q in ("m_vMinBounds", "m_vMaxBounds")], atol=.1), "the mesh is read right"
        assert [{q: l for q, l in x.items() if q != gems.BOXES} for x in new] == had and all(0 < len(x[gems.BOXES]) <= 48 for x in new) and lists(gems.boxes(gems.boxes(b))) == new, "the boxes that clicks ask for stay"
    l = [q["m_vMinBounds"] + q["m_vMaxBounds"] for q in lists(gems.boxes(w.read(own)))[0][gems.BOXES]]; assert min(q[0] for q in l) < -140 and max(q[3] for q in l) > 180 and l[0][3] - l[0][0] < 30, "sparks from end to end of the spear"; print("boxes ok")
    # the light that a thing itself gives takes the colour of its gem: the tip of the spear, not its red cloth
    k.st["gems"] = {h: {"23709": {"colour": "#4ab78d"}}}; fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs); got = lambda n: fs[n] if isinstance(fs[n], bytes) else fs[n][0].read(fs[n][1]); asks = lambda b, end: [n for _, n in gems.needs(b) if n.endswith(end)]; mat, = [n for n in asks(got(own), ".vmat") if n.startswith("materials/gem/4ab78d/lit_")]
    pic, = [n for n in asks(got(mat + "_c"), ".vtex") if "/lit_" in n]; was = set(asks(w.read(asks(w.read(own), ".vmat")[0] + "_c"), ".vtex")) - set(asks(got(mat + "_c"), ".vtex")); a, z = (gems.ends(b)[2] for b in (w.read(was.pop() + "_c"), got(pic + "_c"))); new = np.abs(a - z).max((1, 2)) > .1
    assert not was and .02 < new.mean() < .4 and z[new][..., 1].mean() > z[new][..., 0].mean() and a[new][..., 0].mean() > a[new][..., 1].mean(), "orange light, now green"
    for n in ("materials/models/heroes/terrorblade/head_arcana_color.vmat", "materials/models/items/terrorblade/dreadhunt_armor/dreadhunt_armor.vmat"):      # both ways of writing a material; these two ask for the colour of a gem themselves
        b, how = w.read(n + "_c"), []; g = gems.glow(b, [143, 75, 46], lambda c, m, *q: how.append(q) or "materials/gem/x/" + c, lambda c: c); assert how[0][2] and [q for q in asks(g, ".vtex") if "gem/x/" in q] and struct.pack("<Q", gems.number([q for q in asks(g, ".vtex") if "gem/x/" in q][0])) in g, "the picture is asked for by name and number"
    t = gems.full(d := gems.data(b)); d = gems.write(t, d[4:20]); assert gems.Tree(d).blobs and gems.full(d) == t and not int.from_bytes(d[28:32], "little"), "raw bytes stand behind the tree: inside it Dota refuses the material and draws it pink"
    # a match shows the look whatever he really has on: every other spear is the chosen one, without effects of its own; what the look needs keeps its contents, the menu's package does not know them
    wide = k.for_all(real, fs); spear, usual = "models/items/mars/mars_ti10_immortal_weapon/mars_ti10_immortal_weapon.vmdl_c", real["files"][str(real["heroes"][h]["slots"]["weapon"]["id"])]["m"][0] + "_c"; others_ = [m + "_c" for i, x in real["heroes"][h]["items"].items() if x["slot"] == "weapon" for m in real["files"][i]["m"].values()]
    assert len(others_) > 10 and sum(wide.get(m) is fs[usual] for m in others_) > len(others_) * .8 and not set(wide) & set(fs) and not {n + "_c" for b in fs.values() if isinstance(b, bytes) and b[:4] == struct.pack("<I", len(b)) for n in asks(b, ".vpcf")} & set(wide)
    skins.pack({**fs, **wide}, T + "/wide_dir.vpk"); q = skins.Pak(T + "/wide_dir.vpk"); assert len(q.index) == len(fs) + len(wide) and all(q.read(m) == fs[usual] for m in others_ if wide.get(m) is fs[usual]) and os.path.getsize(T + "/wide_dir.vpk") < 1.5 * sum(len(got(n)) for n in fs), "the same contents lie there once"
    k.st["heroes"] = {(sf := "npc_dota_hero_nevermore"): {"active": 0, "looks": [{"hero_base": [6996, 0]}, {}, {}], "own": {}}}; k.st["gems"] = {sf: {"6996": {"colour": "#0060ff"}}}; fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs)
    assert any(n.endswith("/sf_rze.vpcf_c") for n in fs), "effects that the animations start take the colour too"
    mk = "npc_dota_hero_monkey_king"; k.st["heroes"] = {mk: {"active": 0, "looks": [{"hero_base": [9050, 3], "head": [34183, 0]}, {}, {}], "own": {}}}; k.st["gems"] = {}; fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs); got = lambda p: b if isinstance(b := fs[p], bytes) else b[0].read(b[1])
    assert not gems.carried(got("models/heroes/monkey_king/monkey_king.vmdl_c")) and not gems.carried(got("models/heroes/monkey_king/monkey_king_hair.vmdl_c")), "a hero with hidden copies carries nothing: Dota crashes"
    k.st["gems"] = {mk: {"34183": {"colour": "#ffc1dc", "rare": "particles/econ/seasonal/seasonal_ambient_silver.vpcf"}}}; fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs)
    assert not [n for n in fs if n.endswith(".vmdl_c") and any("/rare_" in x or "gem/on/" in x for x in asks(got(n), ".vpcf"))], "a rare effect of a gem is an added effect too: Dota crashed after a match (2026-12-26)"
    ghost = "npc_dota_hero_spectre"; arcana = next(int(i) for i, x in real["heroes"][ghost]["items"].items() if x["en"] == "Phantom Advent"); sw = skins.plan(real, {"heroes": {ghost: {"active": 0, "looks": [{"head": [arcana, 0]}, {}, {}], "own": {}}}, "world": {}})[0]
    assert len(sw) > 10 and not any("generic_gameplay" in t or "items_fx" in t for t in sw), "everybody's illusions stay as they are"
    whose = {f: h for h, d in real["heroes"].items() for f in d["folds"]}; assert not [(h, a) for h, d in real["heroes"].items() for i in d["items"] for a, *_ in real["files"][i].get("swap", ()) if whose.get(a.rpartition("/")[0] + "/", h) != h], "a look changes nothing of another hero"
    # "Apply" makes only what has changed: a piece for each hero is kept, the others are not touched; what the player chooses is made while he is still choosing
    os.makedirs(T + "/quick/x"); q = skins.Skins(T + "/quick/s.json", real, T + "/quick/x/pak65_dir.vpk"); two = [m for m in ("npc_dota_hero_mars", "npc_dota_hero_oracle")]; q.shop = T + "/quick/looks"
    for m in two: q.st["heroes"][m] = {"active": 0, "looks": [{"weapon": [int(next(i for i, x in real["heroes"][m]["items"].items() if x["slot"] == "weapon")), 0]}, {}, {}], "own": {}}
    q.apply(); pieces = {f: os.stat(f"{q.shop}/{f}").st_ino for f in os.listdir(q.shop)}; assert len(pieces) == 3
    q.st["gems"] = {two[0]: {str(q.st["heroes"][two[0]]["looks"][0]["weapon"][0]): {"colour": "#4ab78d"}}}; q.ahead(); end = time.time() + 30
    while not all(q.ready(real, p) for p in q.parts()) and time.time() < end: time.sleep(.1)
    after = {f: os.stat(f"{q.shop}/{f}").st_ino for f in os.listdir(q.shop)}; assert len(after) == 4 and pieces.items() <= after.items() and q.pending(), "made ahead, not applied yet"
    t = time.time(); q.apply(); z = skins.Pak(q.out); assert len(os.listdir(q.shop)) == 4 and any(f.startswith("particles/gem/4ab78d/") for f in z.index) and "gates.json" not in z.index and all(zlib.crc32(z.read(f)) == z.index[f][4] for f in z.index); print("ready Apply %.1f s" % (time.time() - t))
    # the packages are made ahead too: "Apply" puts them in place, unless something has changed since; the same choice made at once gives the same files
    seen = lambda *l: [{n: e[4] for n, e in skins.Pak(f).index.items()} for f in l]; q.share = True; g = q.st["gems"][two[0]]; g[next(iter(g))] = {"colour": "#d03d33"}; was = seen(q.out, q.addon()); q.ahead(); q.soon.join(30); assert q.built and q.pending() and seen(q.out, q.addon()) == was, "made, but not in place"
    q.build = None; q.apply(); del q.build; ahead_ = seen(q.out, q.addon()); assert ahead_ != was and not q.pending() and not q.built and not [f for f in os.listdir(T + "/quick/x") if f.endswith(".next")]
    q.share = False; q.apply(); assert seen(q.out, q.addon()) == ahead_; q.share = True; g[next(iter(g))] = {"colour": "#cfab31"}; q.ahead(); q.soon.join(30); assert q.built; g[next(iter(g))] = {"colour": "#4ab78d"}; q.apply(); assert any(f.startswith("particles/gem/4ab78d/") for f in seen(q.out)[0]), "what was made ahead for another choice is not used"
    # fast.c and the Python code beside it: the same bytes, the same refusals; and the list of the game read folder by folder is the whole list
    if fast := gems.refit.FAST:
        def both(f):
            out = []
            for x in (fast, None):
                gems.refit.FAST = x; gems.shades.cache_clear(); skins.LISTS.clear(); [d.clear() for d in (skins.HUED, skins.LIGHT, gems.BUILT)]
                try: out.append(f())
                except Exception as e: out.append((type(e), str(e)))
            gems.refit.FAST = fast; assert out[0] == out[1], out if len(str(out)) < 900 else "fast.c and Python differ"; return out[0]
        lazy_t = skins.Pak(skins.GAME + "/dota/pak01_dir.vpk", lazy=True).index.t; odd = gems.Flagged("ab"); odd.flag = 1; none = gems.Flagged("x"); strange = [1.0, 0.0, -0.0, .1, float("inf"), 0, 1, 2, -5, (1 << 63) - 1, 1 << 63, -1 << 63, True, False, None, "", "ab", "\udcff", odd, none, gems.Flagged(""), b"", b"raw" * 9000, [], {}, [1.0, .5], [0, 7], [True, 1, 2.5, "q", {"k": [None]}], {"a": {"b": odd}, "": ""}]
        for t_ in (strange, {"all": strange}, *([x] for x in strange), [1 << 64], [np.float32(.5), np.int64(7)], [gems.RAW], {"a": (1, 2)}): both(lambda: gems.write(t_, bytes(16)) if not isinstance(t_, dict) or "a" not in t_ else str(t_))
        block = gems.data(w.read("models/heroes/axe/axe_belt.vmdl_c")); tree = both(lambda: gems.Tree(block).tree); whole_ = gems.write(tree, block[4:20]); assert both(lambda: gems.Tree(whole_).tree) == tree
        for n in range(0, len(whole_) - 80, max(1, len(whole_) // 300)): both(lambda: repr(gems.Tree(whole_[:72 + n] + bytes([whole_[72 + n] ^ 0x15]) + whole_[73 + n:]).tree))      # a broken block does not bring the service down
        both(lambda: {k: list(v) for k, v in skins.folders(skins.GAME + "/dota/pak01_dir.vpk", lazy_t).items()})
        one = q.parts()[0]
        def piece(): os.path.exists(f := q.kept_at(real, one)) and os.remove(f); q.kept = None; p_ = skins.Pak(q.made_part(real, one)[0].path); return {n: p_.read(n) for n in p_.index}
        assert len(both(piece)) > 20
    game_, part_ = skins.GAME + "/dota/pak01_dir.vpk", lambda f, e: f.startswith("particles/units/heroes/hero_axe/") or e == "vsndevts_c"; full_ = skins.Pak(game_, at=part_); lazy = skins.Pak(game_, at=part_, lazy=True)
    assert dict(lazy.index.items()) == full_.index and "scripts/npc/npc_heroes.txt" not in lazy and lazy.index.get("nothing") is None and set(lazy.under("particles/units/heroes/hero_axe/", "vpcf_c")) == set(full_.under("particles/units/heroes/hero_axe/", "vpcf_c")) != set()
    some = [n for i, n in enumerate(full_.index) if i % 7 == 0]; assert list(skins.Pak(game_, some[::-1] + ["nothing.txt"]).index.items()) == [(n, full_.index[n]) for n in some]; print("fast.c and lists ok")
    # effects that a thing brings inside its model: the model loses them, the hero carries them, in the colour of the gem; those inside the body of a persona stay there and are painted in their place
    name = next(n for n in w.index if n.endswith("blooming_ornaments_head.vmdl_c")); b = w.read(name); inside = [e for e, _ in gems.carried(b)]
    assert inside and any(n.endswith(".vpcf") for n in w.asks(name)) and w.asks(name) == [n for _, n in gems.needs(b)] and w.read(name, 100, 50) == b[100:150]
    less = gems.bare(b, inside); assert not gems.carried(less) and gems.bare(b, ["another"]) is b and gems.spots(less) == gems.spots(b), "only the list of effects is gone"
    assert skins.ways({"m": {"0": "a.vmdl", "1": "a.vmdl"}, "swap": [["x.vmdl", "y.vmdl", "1"], ["p.vpcf", "q.vpcf", ""]]}) == [(None, "a.vmdl"), ("1", "y.vmdl")] and skins.ways({"m": {"0": "a.vmdl", "1": "b.vmdl"}}) == [("0", "a.vmdl"), ("1", "b.vmdl")] and skins.ways({"m": ["a.vmdl"]}) == [(None, "a.vmdl")] and not skins.ways({"m": None})
    thing_ = {"fx": ["a.vpcf"], "swap": [["o.vpcf", "s1.vpcf", "1"]], "in": [["i.vpcf", None], ["j.vpcf", "1"], ["a.vpcf", None]]}; assert skins.brought(thing_, 0) == ["a.vpcf", "i.vpcf"] and skins.brought(thing_, "1") == ["a.vpcf", "s1.vpcf", "i.vpcf", "j.vpcf"] == skins.brought(thing_, "")
    k.shelf.cleanup()
    # light that is not in the picture of a thing: a strong pale rim, a blue reflection, a whirlwind with a shader of its own; gold stays gold (Razor, 2026-12-27)
    said = lambda b: {str(p["m_name"]): p.get("m_value", p.get("m_pValue")) for k_ in ("m_vectorParams", "m_textureParams") for p in gems.Tree(gems.data(b)).tree[k_]}; paint_ = lambda n: gems.glow(w.read(n + "_c"), [80, 160, 0], lambda c, *_: c, lambda c: "materials/gem/x.vtex", lambda c: gems.cold(w.read(c + "_c"))); razor = "materials/models/items/razor/"
    crest = said(paint_(razor + "razor_helmet_blade/razor_helmet_blade_arc1.vmat")); assert crest["g_vRimLightColor"][:3] == [.5, 1.0, 0.0] and crest["g_vBloomColor"][0] < crest["g_vBloomColor"][1] and crest["g_tCubeMap"] == "materials/gem/x.vtex"
    assert said(paint_(razor + "razor_arcana/razor_arcana_base.vmat"))["g_tColor"] == "materials/gem/x.vtex" and not gems.cold(w.read(next(n for n in w.index if "/gold_day_cube_psd" in n)))
    all_ = skins.Skins().c()
    # the page of a hero: the arcana's throne stands under him, with the skin of the style; what the page showed before stays inside
    mono = skins.Skins(path="/nonexistent/s.json", cat=all_, out=f"{T}/pak65_dir.vpk"); mono.fixed, mono.gates, mono.alone, mono.said, mono.game = True, {}, True, set(), lambda: w
    for h_, slot_, i_, k_, inner in (("skeleton_king", "head", 13456, 0, 0), ("pudge", "hero_base", 7756, 1, 1)):
        h_ = "npc_dota_hero_" + h_; page_ = all_["heroes"][h_]["page"][0] + "_c"; mono.st = {"on": True, "applied": {}, "world": {}, "mine": {}, "gems": {}, "heroes": {h_: {"active": 0, "looks": [{slot_: [i_, k_]}], "own": {}}}}
        put_ = skins.plan(all_, mono.st)[0]; got_ = mono.fetch(put_); assert page_ in (seen_ := mono.shown(all_, h_, w)); mono.finish(all_, put_, got_, w, seen_ | set(put_)); mono.shelf.cleanup()
        e_ = gems.Tree(gems.data(got_[page_])).tree; assert str(e_["m_Renderers"][0]["m_ModelList"][0]["m_model"]) + "_c" in (got_ if k_ else w) and len(e_.get("m_Children") or ()) == inner and "C_OP_Decay" not in str(e_["m_Operators"])
    # and he sits on it: an animation of another screen is not the one of the page
    names_ = lambda b: [(gems.names(q), str(q["m_sName"])) for q in gems.Tree(next(b[s_:s_ + z] for _, k_, s_, z in gems.refit.blocks(b) if k_ == "ASEQ")).tree["m_localS1SeqDescArray"]]
    king = gems.order(w.read("models/items/wraith_king/arcana/wraith_king_arcana.vmdl_c"), w.read("models/heroes/wraith_king/wraith_king.vmdl_c")); assert not [n for a_, n in names_(king)[:200] if "ACT_DOTA_LOADOUT" in a_ and "post_game" in n and "PostGameIdle" not in a_]
    print("light of things ok")
    # a second piece in a model: its material is in every list of paints (Dota crashes without), its hit boxes know their bones; the audit's own rules say so
    import audit
    two_ = gems.join(w.read("models/heroes/axe/axe_belt.vmdl_c"), w.read("models/items/axe/ti9_jungle_axe/axe_ti9__undie.vmdl_c")); assert not audit.inside(two_) and [len(q["m_materials"]) for q in gems.Tree(gems.data(two_)).tree["m_materialGroups"]] == [2, 2]
    k.st["heroes"] = {(am_ := "npc_dota_hero_antimage"): {"active": 0, "looks": [{"weapon": [5759, 0]}, {}, {}], "own": {}}}; assert any(n.endswith("antimage_weapon_primary.vsnap_c") for n in k.fetch(skins.plan(real, k.st)[0])), "the glow has the shape of the new blade"
    # parts of the body that a thing covers, the colours of a style, an effect of two things together
    k.st["heroes"] = {(lc_ := "npc_dota_hero_tidehunter"): {"active": 0, "looks": [{"hero_base": [37143, 0], "back": [4092, 0]}, {}, {}], "own": {}}}; sw = skins.plan(real, k.st)[0]; t_ = "models/heroes/tidehunter/tidehunter.vmdl_c"; assert sw[t_].endswith("tidehunter_arcana.vmdl%arm_l=1,spine=1,torso=1_c"), sw[t_]
    masks = [gems.Tree(gems.data(b)).tree["m_nDefaultMeshGroupMask"] for b in (w.read(skins.raw(sw[t_])), k.fetch(sw)[t_])]; assert masks[0] == 0b010101010101 and masks[1] == masks[0] ^ 0b11 << 2 ^ 0b11 << 8 ^ 0b11 << 10, masks
    k.st["heroes"] = {"npc_dota_hero_sven": {"active": 0, "looks": [{"weapon": [9449, 0]}, {}, {}], "own": {}}}; fs = k.fetch(sw := skins.plan(real, k.st)[0]); finished(k, sw, fs); assert any(isinstance(b, bytes) and b"C_OP_SetSingleControlPointPosition" in str(gems.Tree(gems.data(b)).tree).encode() and "sven_ti7_sword_ambient.vpcf" in n for n, b in fs.items())
    k.st["heroes"] = {"npc_dota_hero_pudge": {"active": 0, "looks": [{"weapon": [4007, 0], "hero_base": [7756, 0]}, {}, {}], "own": {}}}; assert skins.plan(real, k.st)[0].get("particles/econ/items/pudge/aberrant/red_arcana/aberrant_red_arcana_meathook.vpcf_c") == "particles/econ/items/pudge/pudge_dragonclaw/pudge_meathook_dragonclaw.vpcf_c"
    k.st["heroes"] = {"npc_dota_hero_faceless_void": {"active": 0, "looks": [{"weapon": [22822, 0], "body_head": [18033, 1]}, {}, {}], "own": {}}}
    sw = skins.plan(real, k.st)[0]; fs = k.fetch(sw); finished(k, sw, fs); new_ = next(b for a_, b, e_ in real["files"]["18033"]["swap"] if a_ == real["files"]["22822"]["fx"][0] and e_ == "1"); on_ = fs[f"particles/gem/on/{gems.number(real['files']['22822']['fx'][0]):016x}_.vpcf_c"]; assert sw["particles/units/heroes/hero_faceless_void/faceless_void_weapon_glow.vpcf_c"] == skins.BLANK and (on_ if isinstance(on_, bytes) else on_[0].read(on_[1])) == w.read(new_ + "_c"), "the second style of an arcana changes what its weapon brings"
    look_of = lambda h, **l: skins.plan(real, {"on": True, "world": {}, "heroes": {"npc_dota_hero_" + h: {"active": 0, "looks": [l], "own": {}}}})[0]
    assert "pedestal" not in str(skins.glow_of(real["files"]["9662"], 0)) and "pedestal" in str(skins.glow_of(real["files"]["9662"], 0, "p")), "Spectre stands on a stone only on her page"
    assert "refit" not in str(skins.glow_of(real["files"]["7816"], 0)) and "refit" in str(skins.glow_of(real["files"]["7816"], 0, "a")), "an arcana changes the effect of some things"
    assert not any("lone_druid" in t for t in look_of("rubick", back=[12451, 0])), "the arcana of Rubick leaves other heroes alone"
    assert "pa_ti8" in look_of("phantom_assassin", weapon=[7247, 0], head=[next(int(i) for i, x in real["heroes"]["npc_dota_hero_phantom_assassin"]["items"].items() if x["en"] == "Codicil of the Veiled Ones"), 0])["particles/units/heroes/hero_phantom_assassin/phantom_assassin_stifling_dagger.vpcf_c"], "an immortal comes before an arcana"
    night = look_of("night_stalker", back=[5086, 0]); assert "night_back" in night["models/heroes/nightstalker/nightstalker_wings_night.vmdl_c"] and "night_back" not in night["models/heroes/nightstalker/nightstalker_wings.vmdl_c"]
    assert look_of("omniknight", back=[9556, 1])["models/heroes/omniknight/cape.vmdl_c"].endswith("%wings=0_c"), "a style that takes a part off"
    # effects are shared out without losing one, wherever the usual one stands in the list
    for usual_, glow_ in ((["bow"], ["tail", "bow"]), (["bow"], ["bow", "tail"]), (["a", "b"], ["c"]), (["a"], ["b", "c"]), ([], ["b"]), (["a"], [])):
        now_, more_ = skins.shared(usual_, glow_); assert {now_.get(e, e) for e in usual_} - {skins.BLANK} | set(more_) == set(glow_) and not (set(usual_) - set(glow_) - set(now_))
    # a tower of a skin stands and strikes under the names of a usual one, that of Dire turned round; the layer that Dota lays over the strike moves no bone
    for side_, want_ in (("radiant", "neutral"), ("dire", "minus_179")):
        made_ = gems.order(gems.aim(w.read(f"models/props_structures/rock_golem/tower_{side_}_rock_golem.vmdl_c"), side_ == "dire"), w.read(f"models/props_structures/{side_}_tower002.vmdl_c"))
        for l_, n_ in ((seq(made_)["m_localS1SeqDescArray"], "m_sName"), (gems.moves(made_)[0].tree["m_animArray"], "m_name")):
            called_ = {a_: str(q_[n_]) for q_ in l_ for a_ in gems.names(q_) if a_ != "ACT_DOTA_CONSTANT_LAYER"}; assert called_ == {"ACT_DOTA_ATTACK": f"attack_{want_}", "ACT_DOTA_IDLE": f"idle_{want_}", "ACT_DOTA_CUSTOM_TOWER_DIE": f"death_{want_}"}, called_
        layer_ = [seq(made_)["m_localBoneMaskArray"][q_["m_nLocalWeightlist"]]["m_flBoneWeightArray"] for q_ in seq(made_)["m_localS1SeqDescArray"] if "ACT_DOTA_CONSTANT_LAYER" in gems.names(q_)]; assert len(layer_) == (side_ == "radiant") and all(l_ and not any(l_) for l_ in layer_)
    # an effect without points sits on the thing, not on the hero who carries it
    bow_ = w.read("particles/econ/items/windrunner/mh_windranger_zinogre/wr_zinogre_rainbow_weapon_ambient.vpcf_c"); assert [q_["m_iControlPoint"] for q_ in gems.drivers(bow_)["m_drivers"]] == [0]
    # a body that borrows the animations of the very model it stands in for has them itself afterwards
    tiny_ = "models/heroes/tiny/tiny_01/tiny_01.vmdl_c"; ice_ = next(n for n in w.index if "/tiny/" in n and n.endswith("_01.vmdl_c") and n != tiny_ and gems.Tree(gems.data(w.read(n))).tree.get("m_refAnimIncludeModels")); made_ = gems.adopt(w.read(ice_), [w.read(str(n) + "_c") for n in gems.Tree(gems.data(w.read(ice_))).tree["m_refAnimIncludeModels"]])
    acts_ = lambda b: {n for q in gems.Tree(next(b[s:s + z] for _, x, s, z in refit.blocks(b) if x == "ASEQ")).tree["m_localS1SeqDescArray"] for n in gems.names(q)}
    assert not gems.Tree(gems.data(made_)).tree["m_refAnimIncludeModels"] and acts_(made_) >= acts_(w.read(tiny_))
    stage_ = skins.Pak(f"{skins.GAME}/dota/{skins.STAGE}.vpk"); own_ = gems.scene({p: stage_.read(p) for p in stage_.index}, "maps/scenes/gem/7"); lumps_ = gems.Tree(gems.data(own_["maps/scenes/gem/7/world.vwrld_c"])).tree["m_entityLumps"]
    assert lumps_ and all(str(v) + "_c" in own_ and v.flag for v in lumps_), "our scene asks for its own list of things, not for that of Valve's scene, which may be closed: Dota crashed in the menu (2026-12-26)"
    lane_ = "models/creeps/lane_creeps/creep_good_siege/creep_good_siege.vmdl_c"; skin_ = next(n for n in w.index if n.endswith("creep_2021_radiant_siege.vmdl_c")); merged_ = gems.adopt(w.read(skin_), [w.read(lane_)])
    list_ = [str(n).lower() for n in gems.Tree(next(merged_[s:s + z] for _, x, s, z in refit.blocks(merged_) if x == "ASEQ")).tree["m_localSequenceNameArray"]]
    assert len(list_) == len(set(list_)), "bindPose and bindpose are one name for Dota: listed twice, it crashed on the way into a match (2026-12-26)"
    lc = w.read("models/heroes/legion_commander/legion_commander.vmdl_c"); segs = lambda b: {tuple(sorted(gems.names(q))): str({k_: v_ for k_, v_ in q.items() if k_ not in ("m_name", "m_activityArray")}) for q in gems.moves(b)[0].tree["m_animArray"] if gems.names(q)}
    was_, is_ = segs(lc), segs(gems.dance(lc, ["dualwield", "arcana"])); one, both = ("ACT_DOTA_LOADOUT",), tuple(sorted(("ACT_DOTA_LOADOUT", "dualwield", "arcana"))); assert was_[one] != was_[both] and is_[one] == was_[both], "an animation that needs both names at once"
    st_ = {"on": True, "heroes": {"npc_dota_hero_wisp": {"active": 0, "looks": [{"head": [23768, 0]}], "own": {}}}, "world": {}}; io_ = skins.Skins(); io_.st = {**io_.st, "gems": {}, **st_}; f_ = {}; io_.graft(io_.c(), f_, w)
    assert gems.Tree(gems.data(f_["models/heroes/wisp/wisp.vmdl_c"])).tree["m_modelSkeleton"]["m_boneName"][0] == "io_muerta_root", "Io's thing is his whole body"
    assert not skins.Pak(w.path, set()).index, "no names asked for are not all names"; one_ = "models/heroes/axe/axe.vmdl_c"; assert skins.Pak(w.path, {one_}).index == {one_: w.index[one_]}
    d_ = tempfile.mkdtemp(); o_ = d_ + "/a_dir.vpk"; A_ = {f"x/{i}.bin": os.urandom(3000 + i) for i in range(90)}; skins.pack(A_, o_, True); old_ = skins.Pak(o_); B_ = {**{k: (old_, k) for k in list(A_)[:50]}, "y/new.bin": os.urandom(9000)}; skins.pack(B_, o_, True); new_ = skins.Pak(o_)
    assert set(new_.index) == set(B_) and new_.read("y/new.bin") == B_["y/new.bin"] and new_.read("x/7.bin") == A_["x/7.bin"] and all(old_.read(k) == v for k, v in A_.items()), "a list read before still finds everything in the package that grew"; shutil.rmtree(d_)
    print("borrowed animations and second pieces ok")
    # the progress of "Apply": never backwards, never done before the end, the hero by name; what a step took is remembered
    p_ = skins.Skins(); clock_, p_.took = [100.0], {"axe": 2.0}; real_, skins.time.time = skins.time.time, lambda: clock_[0]
    try:
        seen_ = []; p_.begin(["axe", "lina"])
        for what_, secs_ in (("axe", 3), ("lina", 1), ("match", 1), ("write", 1)):
            p_.go(what_)
            for _ in range(secs_ * 4): seen_.append(p_.progress()); clock_[0] += .25
        p_.go(None)
    finally: skins.time.time = real_
    assert [x[0] for x in seen_] == sorted(x[0] for x in seen_) and seen_[0] == (0, 6, "axe") and 85 < seen_[-1][0] < 100 and list(dict.fromkeys(x[2] for x in seen_)) == ["axe", "lina", "match", "write"] and p_.took["match"] == 1, seen_
