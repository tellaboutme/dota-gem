#!/usr/bin/env bash
# all.sh out.png [theme accent corners lang]: the three modules side by side, drawn from their real code and cached data
set -euo pipefail
cd "$(dirname "$0")"; OUT="$1"; TH="${2:-0}" AC="${3:-0}" CO="${4:-1}" LA="${5:-0}"; W=$(mktemp -d); trap 'rm -rf "$W"; kill $SVC 2>/dev/null || true' EXIT
mkdir "$W/data"; cp -r ~/.local/share/d2pt-shop/{cache,constants} "$W/data/"; echo '{"banned_until": 1900000000}' > "$W/data/state.json"   # own copy: no requests to D2PT, my saved choices stay as they are
python3 ../../shop/d2pt_shop.py --data "$W/data" --port 27188 --no-guide --no-prefetch >/dev/null 2>&1 & SVC=$!
sleep 1; V=$((TH * 100 + AC * 10 + CO * 2 + LA))
node shop.js "$W/shop.html" "${HERO:-void_spirit}" "${POS:-2}" "$V" 27188 >"$W/a" & A=$!; node draft.js "$W/draft.html" "$V" >"$W/b" & B=$!
(cd .. && python3 - "$W/panel.png" $TH $AC $CO $LA <<'PY'
import sys; sys.path.insert(0, "."); import data, render, themes, view
data.TTL = dict.fromkeys(data.TTL, 10 ** 10); st, me = data.Store(), data.my_id(); o, t, a, c, l = sys.argv[1], *map(int, sys.argv[2:])
D = {**themes.DEFAULT, "theme": t, "accent": a, "corners": c, "lang": l, "newyear": 0}; render.draw(view.build(st, me, "me", 30, None, False, D), D).resize((2360, 1600)).save(o)
PY
) & C=$!; wait $A; wait $B; wait $C
./shot.sh "$W/shop.html" "$W/shop.png" 540 836 & S=$!; ./shot.sh "$W/draft.html" "$W/draft.png" 200 940 & wait $S; wait $!
python3 - "$W" "$OUT" <<'PY'
import sys; from PIL import Image
w, o = sys.argv[1:]; p = [Image.open(f"{w}/{n}.png").convert("RGBA") for n in ("panel", "shop", "draft")]
s = Image.new("RGBA", (sum(i.width for i in p) + 160, max(i.height for i in p) + 80), (14, 17, 22, 255)); x = 40
for i in p: s.alpha_composite(i, (x, 40)); x += i.width + 40
s.convert("RGB").resize((s.width // 2, s.height // 2), Image.LANCZOS).save(o)
PY
