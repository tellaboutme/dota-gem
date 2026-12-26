#!/usr/bin/env bash
# Builds all three modules (menu panel, draft helper, shop) and installs them with one Minify patch. Dota must be closed.
set -euo pipefail
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/d2pt-install.lock"; flock -w 900 9 || { echo "another install is running"; exit 1; }
pgrep -x dota2 >/dev/null && { echo "Dota is running: close it first"; exit 1; }
systemctl --user is-active -q dota2-minify-repatch && { echo "dota2-minify-repatch is running: wait"; exit 1; }
P="$(dirname "$(dirname "$(readlink -f "$0")")")"; APP="$HOME/.local/share/minify/current/app"
python3 "$P/panel/gen_mod.py"; python3 "$P/shop/gen_tables.py"
python3 "$P/draft/gen_draft.py" >/dev/null
find "$P/panel/mod" "$P/shop/mod" "$P/draft/mod" -name "*.js" -print0 | xargs -0 node "$P/panel/test/undeclared.js"      # one such name stops a whole mod in the game
(cd "$P/panel"; python3 skins.py pieces) || echo "skins: the looks will be made by Apply"
rm -rf "$APP/mods/D2 Overplus"                          # the name before 2026-12-24
for m in "panel/mod/Gem" "shop/mod/D2PT Shop"; do n="$(basename "$m")"; rm -rf "$APP/mods/$n"; cp -r "$P/$m" "$APP/mods/$n"; done
python3 - "$APP/config/mods.json" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d.pop("D2 Overplus", None); d["Gem"] = d["D2PT Shop"] = True
with open(p, "w") as f: json.dump(d, f, indent=2)
PY
python3 "$P/draft/gen_draft.py" --install          # also runs the patch for everything copied above
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print({k: d.get(k) for k in ("Gem","D2PT Shop","D2PT Draft")})' "$APP/config/mods.json"
systemctl --user restart d2-overplus d2pt-shop d2pt-draft
