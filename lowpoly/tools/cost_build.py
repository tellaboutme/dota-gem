"""Maps with one kind of thing missing, to learn what each costs: python3 tools/cost_build.py -> ~/.local/share/d2-lowpoly-map/cost/<name>.vpk (Dota's own map with everything else of the installed package)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dota_mesh import *
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); out = os.path.expanduser("~/.local/share/d2-lowpoly-map/cost/"); LIVE = GAME + "/dota_dutch/maps/dota.vpk"
X = "maps/dota/worldnodes/n0.vwnod_c"; BLANK = {e: open(f"{here}/assets/blank{e}", "rb").read() for e in (".vmdl_c", ".vpcf_c")}
ents = json.load(open(here + "/data/entities.json")); named = lambda c, k="model": {e[k] + "_c" for e in ents if re.search(c, e["class"]) and e[k]}
TREES = named("^ent_dota_tree$"); MOVING = named("^(ambient_creatures|prop_dynamic_clientside)$"); FX = named("^(dota_world_particle_system|info_particle_system|ambient_creatures)$", "effect")


def scene(b, gone):
    """The list of the map without the things for which gone(kind) is true."""
    t = gems.Tree(gems.data(b)).tree; lay = t["m_sceneObjectLayerIndices"]
    def kind(n, water=False): return "decal" if "mesh_overlay" in n else "water" if water else "ground" if "worldnodes/" in n and "_agg_prop_" not in n else "prop"
    stay = [i for i, o in enumerate(t["m_sceneObjects"]) if not gone(kind(str(o["m_renderableModel"]), str(o["m_renderableModel"]) in WATER))]; place = {i: n for n, i in enumerate(stay)}
    t["m_sceneObjects"] = [t["m_sceneObjects"][i] for i in stay]; t["m_sceneObjectLayerIndices"] = [lay[i] for i in stay]; t["m_materialOverrides"] = [{**o, "m_nSceneObjectIndex": place[o["m_nSceneObjectIndex"]]} for o in t["m_materialOverrides"] if o["m_nSceneObjectIndex"] in place]
    t["m_aggregateSceneObjects"] = [g for g in t["m_aggregateSceneObjects"] if not gone(kind(str(g["m_renderableModel"])))]; return gems.rebuild(b, {"DATA": gems.write(t, gems.data(b)[4:20])})


if __name__ == "__main__":
    base = skins.Pak(GAME + "/dota/maps/dota.vpk"); live = skins.Pak(LIVE); b = base.read(X); under = {**{x: (live, x) for x in live.index if not x.startswith("maps/")}, **{x: (base, x) for x in base.index}}; os.makedirs(out, exist_ok=True)
    names = {str(o["m_renderableModel"]) for o in gems.Tree(gems.data(b)).tree["m_sceneObjects"]}; WATER = {n for n in names if "worldnodes/" in n and "overlay" not in n and any("water" in q or "flow" in q for _, q in gems.needs(base.read(n + "_c")))}
    blank = lambda s: {n: BLANK[n[-7:]] for n in s if n[-7:] in BLANK}
    make = {"none": {}, "trees": blank(TREES), "props": {X: scene(b, lambda k: k == "prop")}, "decals": {X: scene(b, lambda k: k == "decal")}, "particles": blank(FX), "moving": blank(MOVING), "water": {X: scene(b, lambda k: k == "water")}, "all": {**blank(TREES | FX | MOVING), X: scene(b, lambda k: k in ("prop", "decal", "water"))}}
    print("water objects", len(WATER), "trees", len(TREES), "effects", len(FX), "moving", len(MOVING))
    for n, new in make.items(): skins.pack({**under, **new}, out + n + ".vpk"); k = skins.Pak(out + n + ".vpk"); print(n, len(new), "new files, all old there", set(under) <= set(k.index), os.path.getsize(out + n + ".vpk") >> 20, "MB", flush=True)
