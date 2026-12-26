#!/usr/bin/env bash
# sweep.sh: up to 45 saved pro builds and many drafts through the real layouts, faults only (~1 min). Own data copy, no requests to D2PT.
set -uo pipefail; cd "$(dirname "$0")"; ./extract.sh; W=$(mktemp -d); export W; trap 'kill $SVC 2>/dev/null; rm -rf "$W"' EXIT
mkdir "$W/data"; cp -r ~/.local/share/d2pt-shop/{cache,constants} "$W/data/"; echo '{"banned_until": 1900000000}' > "$W/data/state.json"
python3 ../../shop/d2pt_shop.py --data "$W/data" --port 27188 --no-guide --no-prefetch >/dev/null 2>&1 & SVC=$!; sleep 1
python3 - > "$W/jobs" <<'PY'
import glob, json, os, re, random
C = os.path.expanduser("~/.local/share/d2pt-shop/"); H = {v["id"]: v["name"][14:] for v in json.load(open(C + "constants/heroes.json")).values()}; random.seed(7); hs = sorted(H.values())
states = [dict(minute=3, gold=120, level=2, items=[]), dict(minute=24, gold=300, level=10, items=["magic_wand"]), dict(minute=48, gold=99999, level=25, items=["power_treads", "magic_wand"]), dict(minute=70, gold=10, level=30, items=[])]
import sys; sys.path.insert(0, "../../shop"); import pros, collections
pages = [(int(re.findall(r"\d+", os.path.basename(f))[0]), p) for f in sorted(glob.glob(C + "cache/pros_*.json")) for p, k in sorted(collections.Counter(map(pros.position, json.load(open(f))["data"])).items()) if k >= pros.MIN_GAMES]
for n, (a, p) in enumerate(random.sample(pages, min(45, len(pages)))):
    s = dict(states[n % 4], enemies=random.sample(hs, [0, 3, 5, 5][n % 4])); print("shop", H[a], p, [2, 3, 43, 85][n % 4], json.dumps(s), sep="\t")
for n in range(12):
    t = random.sample(hs, 9); e, a = [5, 1, 3, 4][n % 4], [4, 0, 2, 3][n % 4]; print("draft", n, 0, [2, 3, 43, 85][n % 4], json.dumps(dict(enemies=(t[:e] + [""] * 5)[:5], allies=([""] + t[5:5 + a] + [""] * 5)[:5])), sep="\t")
PY
one() { IFS=$'\t' read -r k h p st state <<<"$1"; o="$W/$k-$h-$p"; if [ $k = shop ]; then STATE="$state" timeout 60 node real_shop.js $o.html $h $p $st 27188 >$o.log 2>&1; r=D2PTWrap; else STATE="$state" node real_draft.js $o.html $st >$o.log 2>&1; r=D2PTDraft; fi
  timeout 40 ./boxes.sh $o.html > $o.json; echo "$k $h $p style=$st: $(python3 check.py $o.json $r | tr '\n' '|') $(grep -v 'status state' $o.log | grep -c -iE 'typeerror|tick error')"; }
export -f one; xargs -P 6 -d '\n' -I{} bash -c 'one "$1"' _ {} < "$W/jobs" > "$W/out"; echo "scenes $(wc -l < "$W/out"), clean $(grep -c 'faults 0' "$W/out"), empty $(grep -c 'panels 0' "$W/out")"; grep -v "faults 0" "$W/out" | cut -c1-900
