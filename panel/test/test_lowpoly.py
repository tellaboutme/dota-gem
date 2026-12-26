"""The LowPoly map as Gem gets it, from the installed Dota: python3 test/test_lowpoly.py"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import skins, lowpoly
with tempfile.TemporaryDirectory(dir=skins.SHARE) as d:
    t = time.time(); lowpoly.make(d + "/low.vpk"); new, base = skins.Pak(d + "/low.vpk"), skins.Pak(skins.GAME + "/dota/maps/dota.vpk")
    assert "maps/dota/worldnodes/n0.vwnod_c" in new and any(k.startswith("materials/gem/lowpoly/") for k in new.index) and sum("models/props_tree/" in k for k in new.index) >= 13
    for k in new.index: assert new.read(k), k
    assert not [k for k in new.index if k.endswith((".vphys_c", ".vnmmap_c", ".gnv")) or "physics" in k or "entities" in k], "only what is seen may change: heights, passages and vision stay Dota's"
    print("lowpoly ok", len(new.index), "files", round(time.time() - t), "s")
