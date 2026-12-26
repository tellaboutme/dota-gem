#!/usr/bin/env bash
# fresh.sh dir: the installed game files with the three mods as they are built NOW (not installed yet) -> dir/ ; then ASSETS=dir/ node preview/real_*.js
# Old rules of ours stay underneath (new ones come later and win), so a deleted rule is only gone after a real install.
set -euo pipefail
A="$HOME/.local/share/d2-overplus/preview-assets/game/panorama"; rm -rf "$1"; cp -r "$A" "$1"
python3 - "$1" <<'P'
import glob, json, os, re, sys
dash = sys.argv[1] + "/layout/dashboard.xml"; s = open(dash).read()      # the menu's own panels are part of the layout file
for a in json.load(open(os.path.expanduser("~/Projects/d2-overplus/mod/Gem/xml.json")))["panorama/layout/dashboard.xml"]:
    x = a.get("xml", ""); m = re.match(r"<(\w+) id='(OP\w+)'", x)
    if m:
        i = s.index(f'id="{m[2]}"'); i = s.rindex("<", 0, i); d = 0
        for t in re.finditer(rf"<(/?){m[1]}\b[^>]*?(/?)>", s[i:]):
            d += -1 if t[1] else 0 if t[2] else 1
            if d == 0: break
        s = s[:i] + x.replace("'", '"') + s[i + t.end():]
open(dash, "w").write(s)
for f in ("dashboard", "hud/hud_reborn", "hud/dota_hud_shop"):                 # the installed bar would lie under the new one
    p = f"{sys.argv[1]}/styles/{f}.css"
    if os.path.exists(p): t = open(p).read(); open(p, "w").write(re.sub(r"(?m)^[^\n{}]*(?:#GemBar|\.GB[A-Z]|#?\.?D2PT)[^{}]*\{[^}]*\}", "", t))
for d in ("panel/mod/Gem", "shop/mod/D2PT Shop", "draft/mod/D2PT Draft"):
    d = "../../" + d
    for f in glob.glob(d + "/files_uncompiled/panorama/scripts/*"): open(sys.argv[1] + "/scripts/" + os.path.basename(f), "w").write(open(f).read())
    for path, css in re.findall(r"/\* g:panorama/(\S+) \*/\n(.*?)(?=/\* g:panorama|\Z)", open(d + "/styling.css").read(), re.S):
        p = f"{sys.argv[1]}/{path}.css"; assert os.path.exists(p), p; open(p, "a").write("\n" + css)
P
