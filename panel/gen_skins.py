"""Mod side of the skins section: data, styles and icons for gen_mod.py."""
import json, os, subprocess
import skins, theme_css

HERE = os.path.dirname(os.path.abspath(__file__)); src = lambda n: open(os.path.join(HERE, "mod-src", n)).read()
# number of a slot inside the game, found on 2026-12-24 by asking every hero's 3D view (docs/SKINS.md)
INDEX = json.load(open(os.path.join(HERE, "mod-src", "skins-slots.json")))
MOVES = (("LOADOUT",), ("IDLE",), ("RUN",), ("ATTACK",), tuple(f"CAST_ABILITY_{n}" for n in range(1, 7)), ("TELEPORT", "GENERIC_CHANNEL_1"), ("VICTORY",), ("SPAWN",), ("DIE",))      # what the preview can be asked for: the first name that the hero has
ICONS = {"Gear": '<path d="M2 4.500h6.500M12.500 4.500H14M2 11.500h1.500M7.500 11.500H14"/><circle cx="10.500" cy="4.500" r="1.800"/><circle cx="5.500" cy="11.500" r="1.800"/>', "Search": '<circle cx="7" cy="7" r="4.6"/><path d="M10.5 10.5 14 14"/>', "Close": '<path d="M3.5 3.5l9 9M12.5 3.5l-9 9"/>', "Down": '<path d="M4 6l4 4 4-4"/>', "Near": '<circle cx="7" cy="7" r="4.600"/><path d="M10.500 10.500 14 14M5 7h4M7 5v4"/>', "Undo": '<path d="M5.5 3 2.5 6l3 3M2.5 6h7a4 4 0 0 1 0 8H7"/>', "Redo": '<path d="M10.5 3l3 3-3 3M13.5 6h-7a4 4 0 0 0 0 8H9"/>',
         "Dice": '<path d="M2 5h2.5c4 0 3.5 6 7.5 6h2M2 11h2.5c1.3 0 2.1-.6 2.7-1.5M8.7 6.500C9.300 5.600 10.100 5 11.500 5H14M12 3l2 2-2 2M12 9l2 2-2 2"/>', "Eye": '<path d="M1.500 8S4 3.500 8 3.500 14.500 8 14.500 8 12 12.500 8 12.500 1.500 8 1.500 8z"/><circle cx="8" cy="8" r="1.900"/>',
         "Grid": '<path d="M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM9 9h4v4H9z"/>', "Sort": '<path d="M2 4h12M4.500 8h7M7 12h2"/>', "Whole": '<path d="M9.500 3H13v3.500M13 3 9.300 6.700M6.500 13H3V9.500M3 13l3.700-3.700"/>', "Back": '<path d="M7 3.500 2.500 8 7 12.500M2.500 8h11"/>', "Plus": '<path d="M8 3v10M3 8h10"/>', "Star": '<path fill="#fff" d="M8 2.300l1.750 3.650 4 .550-2.900 2.800.700 3.950L8 11.350l-3.550 1.900.700-3.950-2.900-2.800 4-.550z"/>', "Copy": '<rect x="5.500" y="5.500" width="8" height="8" rx="1.600"/><path d="M3.500 10.500h-.4a.8.8 0 0 1-.8-.8V3.300a.8.8 0 0 1 .8-.8h6.400a.8.8 0 0 1 .8.8v.4"/>', "Paste": '<path d="M8 2.500v7.500M4.800 7 8 10.200 11.200 7M3 13.500h10"/>',
         "Play": '<path d="M5.500 3.500v9l7-4.500z"/>', "Pause": '<path d="M5.500 3.500v9M10.500 3.500v9"/>', "Corner": '<path d="M14 9.500 9.500 14M14 5.500 5.500 14M14 13.500l-.500.500" stroke-width="1.100"/>', "Bare": '<path d="M3 4.500h10M6.500 4.500V3h3v1.500M4.500 4.500l.6 8.500h5.800l.6-8.500"/>'}


def pic(p):
    """econ/items/a/b/b -> ~a/b/ : the names repeat a lot. skPath() in the script reads it back."""
    if not p: return ""
    p = "~" + p[11:] if p.startswith("econ/items/") else p; h, _, t = p.rpartition("/"); return h + "/" if h.rpartition("/")[2] == t else p


def data():
    """The catalogue in the short form of skins.src.js. Items of a hero stay text until the hero is opened."""
    c = skins.catalog(); short = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":")); out = []
    for h, d in sorted(c["heroes"].items(), key=lambda t: t[1]["en"]):
        slots = [s for s in skins.SLOTS if s in d["slots"]]
        row = lambda i, x: [int(i), x["en"], x["rar"], pic(x["img"]), slots.index(x["slot"]), [[k, n] for k, n, _ in x["styles"]] if len(x["styles"]) > 1 else x["styles"][0][0], 0, x["gem"] | 8 * (x["slot"] not in ("hero_base", "persona_selector") and any(a == d["model"] for a, *_ in c["files"][i].get("swap", ()))), *([c["files"][i]["taunt"]] if x["slot"].startswith("taunt") else [])]
        out.append([d["id"], h, d["en"], d["alias"], d["attr"], [[s, INDEX[s], d["slots"][s]["id"], d["slots"][s]["img"], int(s not in skins.OWN and not c["files"][str(d["slots"][s]["id"])]["m"]), *(d["slots"][s].get("name") if s != "hero_base" and d["slots"][s].get("name") else ["", ""]), c["gem"].get(str(d["slots"][s]["id"]), 0), int(s in skins.OWN and s not in ("disguise", "hero_base", "persona_selector") and not s.startswith("taunt")), 2 if s.endswith(skins.PART) else int(s not in skins.OWN or s in ("disguise", "hero_base", "taunt"))] for s in slots], short([row(i, x) for i, x in sorted(d["items"].items(), key=lambda t: t[1]["date"], reverse=True)]), short([[s["en"], s["items"]] for s in d["sets"]][::-1])])
    world = [[w, [[int(i), x["en"], x["rar"], pic(x["img"]), n, 0, x["part"], (len(c["files"].get(i, {}).get("hear", ())) or "|".join(filter(None, [c["files"].get(i, {}).get("film"), next((b for _, b, _ in c["files"].get(i, {}).get("swap", ())), "")])) if w in ("music", "announcer", "megakill", "teleport", "blink") else "")] for i, x in sorted(c["world"][w].items(), key=lambda t: (t[1]["base"], t[1]["date"]), reverse=True)]] for n, w in enumerate(skins.WORLD)]
    quote = lambda t: "'" + t.replace("\\", "\\\\").replace("'", "\\'") + "'"          # items as text in single quotes: the double ones inside need no escaping
    acts, other = ({h: [[n, next(a for a in l if a in d[k])] for n, l in enumerate(MOVES) if set(l) & set(d[k])] for h, d in c["heroes"].items()} for k in ("acts", "acts" + skins.PART))
    for h in out: h.append([[slots.index(s), en, ru, mod, act] for slots in [[s for s in skins.SLOTS if s in c["heroes"][h[1]]["slots"]]] for k, s, mod, en, ru, act in c["gems"]["dance"] if k == h[1] and s in slots])
    gem = {"c": c["gems"]["colour"], "t": [t[:2] for t in c["gems"]["trail"]], "f": [t[:2] for t in c["gems"]["rare"]]}
    return "var SK_DATA = {heroes: [" + ",".join(short(h[:6])[:-1] + "," + quote(h[6]) + "," + quote(h[7]) + "," + short(h[8]) + "," + short(acts[h[1]]) + "," + short(other[h[1]]) + "]" for h in out) + "], world: " + short(world) + ", gems: " + short(gem) + "};\n"


def script(): return src("skins.src.js").replace("/*SKDATA*/", data())


def css():
    return src("skins.css") + theme_css.expand(src("skins.rules"), "#OPSkins")


def icons(folder=skins.ICONS):
    """Run by hand after a change of ICONS: the service hands the pictures out, because Minify does not pack loose png files."""
    os.makedirs(folder, exist_ok=True)
    for n, p in ICONS.items():
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 16 16" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{p}</svg>'
        subprocess.run(["rsvg-convert", "-o", os.path.join(folder, n.lower() + ".png")], input=svg.encode(), check=True)
