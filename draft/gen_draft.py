#!/usr/bin/env python3
"""Build the in-game "D2PT Draft" Minify mod from D2PT's grid presets (role-tier-list + d2pt-classic), no per-hero requests.
Usage: gen_draft.py [--install]   (--install: copy into Minify, enable, patch; refuses while Dota runs)"""
import json, os, re, shutil, subprocess, sys, time, urllib.request

HOME = os.path.expanduser("~/.local/share/d2pt-grids"); os.makedirs(HOME, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
BASE = "https://dota2protracker.com/meta-hero-grids/sync/preset/"

OVERPLUS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "panel"); sys.path.insert(0, OVERPLUS)
from roles_model import prior          # one role model for the menu panel and the draft helper
from theme_css import JS as STYLE_JS, expand

def preset(slug):
    p = os.path.join(HOME, {"role-tier-list": "tiers", "d2pt-classic": "classic"}[slug] + ".json")
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 86400:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(BASE + slug + ".json", headers={"User-Agent": UA}), timeout=30).read()
            if len(json.loads(raw)["configs"]) < 6: raise ValueError("too few grids")
            with open(p + ".tmp", "wb") as f: f.write(raw)
            os.replace(p + ".tmp", p)
        except (OSError, ValueError, KeyError, TypeError) as e:      # no network, or a page instead of the data: yesterday's file is good enough for a build
            if not os.path.exists(p): raise
            print("preset", slug, "not refreshed:", e, file=sys.stderr)
    return json.load(open(p))

def role_prior(hero, rank):
    """How often the hero is played on each role at my rank (a tiny floor keeps odd picks possible); without that table, the shared 7000+ model."""
    g = [(rank["pos"][str(p)].get(str(hero)) or [0, 0])[1] for p in range(1, 6)] if rank else [0]
    return [(x + .01 * sum(g) + 3) / (1.05 * sum(g) + 15) for x in g] if sum(g) > 200 else prior(hero)

def build():
    tiers, classic = preset("role-tier-list"), preset("d2pt-classic")
    tier = {}
    names = ['Carry', 'Mid', 'Offlane', 'Support', 'Hard Support']
    for pos, c in enumerate(tiers["configs"][2:], 1):
        assert names[pos - 1] in c['config_name'], c['config_name']
        tier[pos] = {str(h): t for cat, t in zip(c["categories"], "SABC") for h in cat["hero_ids"]}
    cnt = {}
    for pos, c in enumerate(classic["configs"][1:6], 1):
        assert c['config_name'].endswith(names[pos - 1]), c['config_name']
        cs = c["categories"]
        for i, h in enumerate(cs[0]["hero_ids"]):
            b = [x["hero_ids"] for x in cs[1 + i * 4: 5 + i * 4]]
            assert [x["category_name"] for x in cs[1 + i * 4: 5 + i * 4]] == ["Good Against (Lane)", "Bad Against (Lane)", "Good Against (Match)", "Bad Against (Match)"], (pos, i)
            cnt[f"{pos}:{h}"] = {"gl": b[0], "bl": b[1], "gm": b[2], "bm": b[3]}
    heroes = json.load(open(os.path.expanduser("~/.local/share/d2pt-shop/constants/heroes.json")))
    mp = os.path.join(HOME, "matrix.json")
    matrix = json.load(open(mp)) if os.path.exists(mp) else None
    rp = os.path.join(HOME, "rank.json")          # my rank's own table (rank.py); the 7000+ matrix is only the fallback
    rank = json.load(open(rp)) if os.path.exists(rp) else None
    return {"tier": tier, "cnt": cnt, "m": None if rank else matrix, "r": rank, "npc": {h["name"]: h["id"] for h in heroes.values()},
            "rp": {str(h): [round(1000 * x) for x in role_prior(h, rank)] for h in sorted({int(h) for t in (rank or matrix or {"pos": {}})["pos"].values() for h in t})}}

def main():
    data = build()
    import hashlib
    sha = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    shaf = os.path.join(HOME, "installed.sha")
    if "--check" in sys.argv:       # exit 0 = data changed since the last install, 3 = unchanged
        sys.exit(3 if os.path.exists(shaf) and open(shaf).read() == sha else 0)
    out = os.path.join(HERE, "mod", "D2PT Draft"); shutil.rmtree(out, ignore_errors=True)
    sc = os.path.join(out, "files_uncompiled", "panorama", "scripts"); os.makedirs(sc)
    classes = open(os.path.join(HERE, "mod-src", "classes.json")).read()
    src = open(os.path.join(HERE, "mod-src", "draft.src.js")).read().replace("/*DATA*/", "var DRAFT_DATA = " + json.dumps(data, separators=(",", ":")) + ";\nvar DRAFT_CLASSES = " + classes + ";")
    src = src.replace("/*STYLE*/", STYLE_JS).replace("/*DEBUG*/", open(os.path.join(HERE, "mod-src", "debug.src.js")).read())
    open(os.path.join(sc, "d2pt_draft.js"), "w").write(src)
    open(os.path.join(HERE, "test", "data.json"), "w").write(json.dumps(data))
    json.dump({"visual": False}, open(os.path.join(out, "manifest.json"), "w"))
    json.dump({"panorama/layout/hud/dota_hud_pregame.xml": [
        {"action": "add_script", "src": "s2r://panorama/scripts/d2pt_draft.vjs"},
        {"action": "add_child", "selector": "DOTAHudPreGame", "xml": "<Panel id='D2PTDraft' hittest='false'/>"}]},
        open(os.path.join(out, "xml.json"), "w"), indent=2)
    rd = lambda n: open(os.path.join(HERE, "mod-src", n)).read()
    slot, cards = (rd(n + ".css") + expand(rd(f"theme-{n}.rules"), ".D2PTThemed") for n in ("slot", "cards"))
    # a stylesheet does not reach into panels with a layout file of their own (player slots, hero grid): their rules go into their files
    css = rd("styling.css") + expand(rd("theme.rules"), "#D2PTDraft") + slot \
        + "/* g:panorama/styles/hud/dota_hud_hero_picking_player */\n" + slot + "/* g:panorama/styles/hero_grid_new */\n" + cards
    open(os.path.join(out, "styling.css"), "w").write(css)
    open(os.path.join(out, "notes.md"), "w").write("<!-- lang:en -->\n\nD2PT Draft: counter picks on the hero pick screen.\n")
    print("built", out, len(data["cnt"]), "counter entries")
    if "--install" in sys.argv:
        if subprocess.run(["pgrep", "-x", "dota2"], capture_output=True).returncode == 0: sys.exit("Dota is running: close it first")
        app = os.path.expanduser("~/.local/share/minify/current/app")
        shutil.rmtree(f"{app}/mods/D2PT Draft", ignore_errors=True); shutil.copytree(out, f"{app}/mods/D2PT Draft")
        mp = f"{app}/config/mods.json"; m = json.load(open(mp)); m["D2PT Draft"] = True; json.dump(m, open(mp, "w"), indent=2)
        r = subprocess.run(["./Minify", "patch"], cwd=app, capture_output=True, text=True); out_s = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout); print(out_s[-1500:])
        if "Patch successful" not in out_s: sys.exit("PATCH FAILED, the old build stays: see logs/resourcecompiler.txt in " + app)
        open(shaf, "w").write(sha)

if __name__ == "__main__": main()
