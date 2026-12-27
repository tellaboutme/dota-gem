"""Builds the Minify mod "Gem"; --install also copies it into Minify, enables it and patches (Dota must be closed)."""
import json, os, re, shutil, subprocess, sys
import gen_skins, render, theme_css, themes

HERE = os.path.dirname(os.path.abspath(__file__)); NAME = "Gem"
OUT = os.path.join(HERE, "mod", NAME)
r1 = lambda v: round(v, 2)
sx, sy, sw, sh = render.SEARCH
XML = ("<Panel id='OPRoot' hittest='true'>"
       "<Button style='width:100%;height:100%;' onactivate='opOut()' /><Panel id='OPSnow' hittest='false' hittestchildren='false' />"
       f"<Panel id='OPPanel' hittest='true' onactivate='opMiss()'><Button id='OPWall' onactivate='opMiss()' /><Panel id='OPPics' hittest='false' /><Panel id='OPBody' hittest='false'><Panel id='OPFx' hittest='false' hittestchildren='false' /><Panel id='OPBusy' hittest='false' style='position:{100*render.X0/render.W:.3f}% 11.5% 0px;width:{100*(render.X1-render.X0)/render.W:.3f}%;' /><Panel id='OPHits' hittest='false' />"
       f"<TextEntry id='OPSearch' maxchars='120' placeholder='ID игрока или матча' oninputsubmit='opFind()' oncancel='opMiss()' style='position:{100*sx/render.W:.3f}% {100*sy/render.H:.3f}% 0px;width:{100*sw/render.W:.3f}%;height:{100*sh/render.H:.3f}%;' />"
       "<Panel id='OPTip' hittest='false' hittestchildren='false' /><Panel id='OPSkins' hittest='true' /><Panel id='OPSize' hittest='true' draggable='true' /></Panel><Panel id='OPLights' hittest='false' hittestchildren='false' /></Panel>"
       "<Label id='OPError' hittest='false' text='Gem не отвечает' />"
       "</Panel>")
GEM = ("<Panel id='OPData' hittest='false' hittestchildren='false' />",
       "<Button id='OPGem' draggable='true' onactivate='opOpen()' oncontextmenu='opGemHome()'>"
       "<Panel id='OPGemStone' hittest='false' hittestchildren='false'><Image id='OPGemGlow' /><Image id='OPGem0' class='OPGemL' /><Image id='OPGem1' class='OPGemL' /><Image id='OPGem2' class='OPGemL' /></Panel>"
       "<Panel id='OPGemText' hittest='false' hittestchildren='false' /></Button>")


FACES = ("Radiance", "Gem Rubik", "Gem Noto Sans", "Gem Inter")


def fonts():
    """The panel's own pictures are drawn in the chosen font; the live text beside them has to have it too. Dota finds the system's fonts by name."""
    return "\n".join(f"#OPSkins.OPF{i} Label, #OPSkins.OPF{i} TextEntry, #OPSkins.OPF{i} #PlaceholderText, #OPSearch.OPF{i}, #OPSearch.OPF{i} #PlaceholderText, #OPError.OPF{i} {{ font-family: {n}; }}" for i, n in enumerate(FACES)) + "\n#OPSkins #SKName { font-family: UnifrakturCook, Gem Rubik; }      /* the user's choice (2026-12-24): blackletter for the names of heroes and nowhere else; it has no Cyrillic */\n" + "\n".join(f"#OPSkins.World.OPF{i} #SKName {{ font-family: {n}; }}" for i, n in enumerate(FACES))


FONT_DIR = os.path.expanduser("~/.local/share/fonts/gem")


def font_files():
    """Dota runs in Steam's container: of the system's fonts it sees only those in the home folder. So plain copies with names of their own are put there, once; delete the folder to undo."""
    stamp = FONT_DIR + "/made-2"                                   # raise the number when this function changes: it takes 25 s
    if os.path.exists(stamp): return
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    for face, name in ((1, "Gem Rubik"), (2, "Gem Noto Sans"), (3, "Gem Inter")):
        for w, style in ((400, "Regular"), (600, "SemiBold"), (700, "Bold")):
            out = f"{FONT_DIR}/{name.replace(' ', '')}-{style}.ttf"; src = render.FONTS[face].replace("%s", style)
            if not os.path.exists(src): continue
            f = TTFont(src)
            if "fvar" in f: f = instancer.instantiateVariableFont(f, {a.axisTag: w if a.axisTag == "wght" else a.maxValue if a.axisTag == "opsz" else a.defaultValue for a in f["fvar"].axes})
            f["OS/2"].usWeightClass = w; f["OS/2"].fsSelection = f["OS/2"].fsSelection & ~0x61 | (0x20 if w == 700 else 0x40); f["head"].macStyle = int(w == 700)
            f["name"].names = [n for n in f["name"].names if n.nameID not in (1, 2, 3, 4, 6, 16, 17, 21, 22, 25)]
            for i, t in ((1, name if w != 600 else f"{name} SemiBold"), (2, "Bold" if w == 700 else "Regular"), (3, f"{name} {style}"), (4, f"{name} {style}"), (6, f"{name.replace(' ', '')}-{style}"), (16, name), (17, style)): f["name"].setName(t, i, 3, 1, 0x409)
            # Dota takes the height of a line from the win numbers and the place of the letters from hhea: where they differ (Rubik) text sat 3 px too high. The same line as Radiance (1.2), capitals in its middle
            u = f["head"].unitsPerEm; up = round(.6 * u + .47 * f["OS/2"].sCapHeight); down = round(1.2 * u) - up
            f["hhea"].ascent = f["OS/2"].sTypoAscender = f["OS/2"].usWinAscent = up; f["OS/2"].usWinDescent = down; f["hhea"].descent = f["OS/2"].sTypoDescender = -down; f["hhea"].lineGap = f["OS/2"].sTypoLineGap = 0
            os.makedirs(FONT_DIR, exist_ok=True); f.save(out + ".tmp"); os.replace(out + ".tmp", out)
    os.makedirs(FONT_DIR, exist_ok=True); open(stamp, "w").close()


def snow():
    """Dota ignores an animation length or a negative delay set from the script, so every start height is its own animation."""
    out = [".OPFlake { animation-iteration-count: infinite; animation-timing-function: linear; }"]
    out += [f".Slow{i} {{ animation-duration: {9 + 2 * i}s; }}" for i in range(5)]
    for i in range(12):
        t = i / 12; side = (60, -50, 90, -30)[i % 4]; at = lambda f: f"translateY({round(-40 + 1160 * f)}px) translateX({round(side * f)}px)"
        out.append(f".Fall{i} {{ animation-name: OPFall{i}; }}")
        out.append(f"@keyframes 'OPFall{i}' {{ 0% {{ transform: {at(t)}; }} {100 * (1 - t) - .1:.1f}% {{ transform: {at(1)}; }} " + (f"{100 * (1 - t):.1f}% {{ transform: {at(0)}; }} " if i else "") + f"100% {{ transform: {at(t) if i else at(1)}; }} }}")
    return "\n".join(out)


def build():
    shutil.rmtree(OUT, ignore_errors=True)
    sc = os.path.join(OUT, "files_uncompiled", "panorama", "scripts"); os.makedirs(sc)
    data = {"w": render.W, "h": render.H, "x0": render.X0, "x1": render.X1, "tw": render.TIP_W, "th": render.TIP_H, "zoom": themes.ZOOM, "corners": themes.CORNERS, "garland": render.GAR_H, "band": render.BAND,
            "pal": [["#%02x%02x%02x" % p[k] for k in theme_css.PAL] for p in (themes.palette({"theme": i, "accent": 0}) for i in range(themes.OWN))], "acc": [["#%02x%02x%02x" % themes.palette({"theme": i, "accent": j})["ac"] for j in range(themes.OWN_AC)] for i in range(themes.OWN)], "seeds": themes.SEEDS, "own": [themes.OWN, themes.OWN_AC],
            "home": [970, 868], "rows": [k for k, _ in render.list_rows()], "ov": themes.overlay_groups(), "binds": [[b[0], *b[2:]] for b in themes.BINDS],
             "bars": [r1(x + w / 2) for x, w in render.bars()], "hits": {k: [[h[0], *map(r1, h[1:])] for h in v] for k, v in render.hits().items()}}
    src = open(os.path.join(HERE, "mod-src", "overplus.src.js")).read().replace("/*DATA*/", "var OP_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n" + theme_css.JS)
    bar = open(os.path.join(HERE, "mod-src", "bar.src.js")).read().replace("GB_BASE", '"http://127.0.0.1:27140/"')
    open(os.path.join(sc, "d2_overplus.js"), "w").write(src + "\nvar OP_BAR_HUD = false;\n" + bar + "\n" + gen_skins.script())
    open(os.path.join(sc, "d2_gem_bar.js"), "w").write('"use strict";\n(function () {\nvar OP_BAR_HUD = true, OP_DATA = ' + json.dumps({k: data[k] for k in ("ov", "binds")}, separators=(",", ":")) + ";\n" + theme_css.JS + bar + "\n})();\n")          # closed: the shop module runs in the same layout
    json.dump({"visual": False}, open(os.path.join(OUT, "manifest.json"), "w"))
    json.dump({"panorama/layout/hud/dota_hud_shop.xml": [{"action": "add_script", "src": "s2r://panorama/scripts/d2_gem_bar.vjs"}], "panorama/layout/dashboard.xml": [
        {"action": "add_script", "src": "s2r://panorama/scripts/d2_overplus.vjs"},
        {"action": "add_child", "selector": "DOTADashboard", "xml": XML}, *({"action": "add_child", "selector": "DOTADashboard", "xml": x} for x in GEM)]}, open(os.path.join(OUT, "xml.json"), "w"), indent=2, ensure_ascii=False)
    css = open(os.path.join(HERE, "mod-src", "styling.css")).read().replace("/*SNOW*/", snow()).replace("/*FONTS*/", fonts()) + "\n" + gen_skins.css()
    bar = open(os.path.join(HERE, "mod-src", "bar.css")).read(); css += "\n" + bar + "/* g:panorama/styles/hud/hud_reborn */\n" + bar + "/* g:panorama/styles/hud/dota_hud_shop */\n" + bar
    open(os.path.join(OUT, "styling.css"), "w").write(css)
    open(os.path.join(OUT, "notes.md"), "w").write("<!-- lang:en -->\n\nGem: player statistics in the main menu.\n")
    print("built", OUT)


def install():
    if subprocess.run(["pgrep", "-x", "dota2"], capture_output=True).returncode == 0:
        sys.exit("Dota is running: close it first")
    app = os.path.expanduser("~/.local/share/minify/current/app")
    shutil.rmtree(f"{app}/mods/{NAME}", ignore_errors=True); shutil.copytree(OUT, f"{app}/mods/{NAME}")
    p = f"{app}/config/mods.json"; m = json.load(open(p)); m[NAME] = True
    with open(p, "w") as f:
        json.dump(m, f, indent=2)
    r = subprocess.run(["./Minify", "patch"], cwd=app, capture_output=True, text=True)
    print(re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)[-2500:])


if __name__ == "__main__":
    build(); theme_css.bake(); font_files()
    if "--install" in sys.argv:
        install()
