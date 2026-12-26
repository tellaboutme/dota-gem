#!/usr/bin/env bash
# boxes.sh in.html: sizes and places of every panel as JSON
P=$(mktemp -d); chromium --headless=new --user-data-dir="$P" --allow-file-access-from-files --hide-scrollbars --window-size=1920,1080 --virtual-time-budget=3000 --dump-dom "file://$1" 2>/dev/null | python3 -c "
import sys,re,html; s=sys.stdin.read(); m=re.search(r'<script type=\"text/plain\" id=\"boxes\">(.*?)</script>',s,re.S); print(m[1] if m else '[]')"; rm -rf "$P"
