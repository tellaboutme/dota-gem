#!/usr/bin/env bash
# shot.sh in.html out.png width height: picture of a preview page (own throwaway browser profile)
P=$(mktemp -d); chromium --headless=new --user-data-dir="$P" --allow-file-access-from-files --hide-scrollbars --force-device-scale-factor=1 --virtual-time-budget=3000 --window-size="$3,$4" --screenshot="$2" "file://$1" >/dev/null 2>&1; rm -rf "$P"
