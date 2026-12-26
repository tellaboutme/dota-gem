#!/usr/bin/env bash
# The whole life of an installation on this computer, in a box of its own: another home folder, no network, nothing of the real Steam or Gem in sight.
# local.sh            app/smoke.py with the packs of the last build, with the code as it is now
set -euo pipefail; cd "$(dirname "$(readlink -f "$0")")"; B="${GEM_BUILD:-$HOME/.cache/dota-gem}"; F="$B/feed"; rm -rf "$F" "$B/box"; mkdir -p "$F" "$B/box"
python3 - "$F" <<'P'
import glob, json, os, shutil, sys; import release as r
[shutil.rmtree(r.OUT + x) for x in ("/code", "/fonts")]; r.code(); r.fonts(); r.whole(); r.private(); d = json.load(open(r.DIST + "/build.json")); [d["packs"].update({n: [*(q := r.pack(n, k))[:1], os.path.basename(q[1]), os.path.getsize(q[1])]}) for n, k in (("code", "tgz"), ("fonts", "txz"))]; json.dump(d, open(r.DIST + "/build.json", "w"), indent=1)
text, _ = r.listing("9.0.0", {"ru": "проба", "en": "test"}, "v9.0.0", {}, "http://127.0.0.1:8765"); open(sys.argv[1] + "/gem.json", "wb").write(text); open(sys.argv[1] + "/gem.json.sig", "w").write(r.sign(text))
for f in glob.glob(r.DIST + "/*.t?z"): os.link(f, sys.argv[1] + "/" + os.path.basename(f))
P
cat > "$B/box.sh" <<'P'
python3 -m http.server 8765 --bind 127.0.0.1 -d "$1/feed" >/dev/null 2>&1 &
sleep 1; exec python3 "$2/smoke.py" http://127.0.0.1:8765/gem.json "$2/../install.sh"
P
exec bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run/user --bind "$B/box" "$HOME" --ro-bind "$B/feed" /mnt --unshare-net --unshare-pid --die-with-parent --setenv XDG_DATA_HOME "$HOME/.local/share" --unsetenv XDG_RUNTIME_DIR --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv DISPLAY --unsetenv WAYLAND_DISPLAY \
  --ro-bind "$B" /srv --ro-bind "$(realpath ..)" /opt bash /srv/box.sh /srv /opt/app
