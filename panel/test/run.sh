#!/usr/bin/env bash
# All checks: offline tests, then the real mod script on a mock Panorama against throwaway services (cached data, no network). What does not depend on each other runs at the same time.
set -e; cd "$(dirname "$(readlink -f "$0")")/.."
python3 gen_mod.py; node test/undeclared.js mod/Gem/files_uncompiled/panorama/scripts/*.js
export MATCH=$(python3 -c "
import data; st = data.Store()
print(next((k.split(':')[1] for k, v in st.db.execute(\"select k, v from c where k like 'match:%'\") if 'item_0' in v), ''))")
S=(); for p in 27151 27152; do SET='{"accept":0,"newyear":2,"owntheme":4853538}' python3 preview/svc.py $p & S+=($!); done; trap 'kill "${S[@]}"' EXIT; for p in 27151 27152; do for i in $(seq 100); do (exec 3<>/dev/tcp/127.0.0.1/$p) 2>/dev/null && break; sleep .2; done; done
W=(); python3 test_overplus.py & W+=($!); BASE=http://127.0.0.1:27151/ timeout 90 node test/sim.js & W+=($!); node test/score.js 27152 & W+=($!); PART=keys BASE=http://127.0.0.1:27152/ timeout 90 node test/sim.js & W+=($!)
for w in "${W[@]}"; do wait "$w"; done; echo "all ok"
