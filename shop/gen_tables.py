#!/usr/bin/env python3
"""Build d2pt_shop.js = id->name tables (from dotaconstants) + d2pt_shop.src.js."""
import json, os, sys
C = os.path.expanduser("~/.local/share/d2pt-shop/constants")
R = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(R, "mod/D2PT Shop/files_uncompiled/panorama/scripts")
items = json.load(open(f"{C}/items.json"))
ids = {k: v for k, v in json.load(open(f"{C}/item_ids.json")).items() if k.isdigit()}
key2id = {v: int(k) for k, v in ids.items()}
tab = {}
for sid, key in ids.items():
    it = items.get(key, {})
    comps = [key2id[c] for c in (it.get("components") or []) if c in key2id]
    rec = key2id.get("recipe_" + key) if comps and items.get("recipe_" + key, {}).get("cost") else 0
    tab[int(sid)] = ["item_" + key, it.get("cost") or 0, comps, rec or 0]
abil = {int(k): v for k, v in json.load(open(f"{C}/ability_ids.json")).items() if k.isdigit()}
names = json.load(open(f"{C}/abilities.json"))
talents = {k: names[v]["dname"].strip() for k, v in abil.items() if v.startswith("special_bonus_") and (names.get(v) or {}).get("dname")}
slot = {}                       # place of every ability on its hero's bar
for h in json.load(open(f"{C}/hero_abilities.json")).values():
    for i, a in enumerate(h["abilities"]):
        if a != "generic_hidden": slot.setdefault(a, i)
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "panel"))
import themes
from theme_css import JS as STYLE_JS, expand          # one look for the menu panel, the draft helper and the shop
src = open(os.path.join(R, "src/d2pt_shop.src.js")).read().replace("/*STYLE*/", STYLE_JS + "var OP_ACCENT = " + json.dumps(
    [["#%02x%02x%02x" % themes.palette({"theme": i, "accent": j})["ac"] for j in range(themes.OWN_AC)] for i in range(themes.OWN)]) + ";\n")
with open(os.path.join(R, "mod/D2PT Shop/styling.css"), "w") as f:
    f.write(open(os.path.join(R, "src/styling.css")).read() + expand(open(os.path.join(R, "src/theme.rules")).read(), "#D2PTWrap") + open(os.path.join(R, "src/item.css")).read() + open(os.path.join(R, "src/hud.css")).read())
out = ('"use strict";\nvar D2PT_ITEMS = ' + json.dumps(tab, separators=(",", ":")) +
       ";\nvar D2PT_ANSWERS = " + open(os.path.expanduser("~/.local/share/d2pt-shop/answers.json")).read() +
       ";\nvar D2PT_SLOT = " + json.dumps(slot, separators=(",", ":")) +
       ";\nvar D2PT_TALENTS = " + json.dumps(talents, ensure_ascii=False, separators=(",", ":")) +
       ";\nvar D2PT_ABILS = " + json.dumps(abil, separators=(",", ":")) + ";\n" + src.replace('"use strict";\n', "", 1))
open(f"{S}/d2pt_shop.js", "w").write(out)
print(f"items={len(tab)} abilities={len(abil)} bytes={len(out)}")
