#!/usr/bin/env bash
# Dota's own layouts and styles, with the installed Minify archive on top: exactly what the game will load. Again only after an update or a new patch.
set -euo pipefail
G="$HOME/.local/share/Steam/steamapps/common/dota 2 beta/game"; A="$HOME/.local/share/d2-overplus/preview-assets/game"; CLI="$HOME/.local/share/minify/current/app/Source2Viewer-CLI"
B="$G/dota/pak01_dir.vpk"; M="$G/dota_dutch/pak66_dir.vpk"
[ "$A/.done" -nt "$B" ] && [ "$A/.done" -nt "$M" ] && exit 0
mkdir -p "$A"; if [ ! "$A/.base" -nt "$B" ]; then for d in layout styles; do "$CLI" -i "$B" -o "$A" -d -f panorama/$d >/dev/null 2>&1 & done; wait; touch "$A/.base"; mkdir -p "$A/keep"; cp -r "$A/panorama" "$A/keep/"; fi
rm -rf "$A/panorama"; cp -r "$A/keep/panorama" "$A/"
for d in layout styles scripts; do "$CLI" -i "$M" -o "$A" -d -f panorama/$d >/dev/null 2>&1; done
touch "$A/.done"
