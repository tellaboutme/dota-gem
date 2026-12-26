#!/bin/bash
# Gem for Dota 2, macOS and Linux:   curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash
# To remove it:                      curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash -s uninstall
set -euo pipefail
main() {
  local feed="${GEM_FEED:-https://github.com/tellaboutme/dota-gem/releases/latest/download/gem.json}" os root list
  case "$(uname -s) $(uname -m)" in
    "Darwin arm64") os=macos-arm64;;
    "Darwin x86_64") os=macos-x86_64; [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ] && os=macos-arm64;;      # a terminal under Rosetta
    "Linux x86_64") os=linux-x86_64;;
    *) echo "Gem: нет сборки для $(uname -s) $(uname -m)"; exit 1;;
  esac
  case "$os" in macos-*) root="$HOME/Library/Application Support/Gem";; *) root="${XDG_DATA_HOME:-$HOME/.local/share}/dota-gem";; esac
  root="${GEM_ROOT:-$root}"
  if [ "${1:-}" = uninstall ]; then [ -x "$root/dota-gem" ] || { echo "Gem не установлен."; exit 0; }; exec "$root/dota-gem" uninstall; fi
  pgrep -x dota2 >/dev/null && [ -z "${GEM_STEAM:-}" ] && { echo "Сначала закрой Доту."; exit 1; }
  sum() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
  mkdir -p "$root/packs"; list="$(curl -fsSL "$feed")"; echo "Gem: качаю Python и программу…"
  pack() {      # name, system -> the folder of the pack in $dir; gem.py checks the signature of the list itself and fetches the rest
    local row url sha; row="$(grep "\"name\":\"$1\",\"os\":\"$2\"" <<<"$list")"; url="$(sed 's/.*"url":"\([^"]*\)".*/\1/' <<<"$row")"; sha="$(sed 's/.*"sha256":"\([^"]*\)".*/\1/' <<<"$row")"
    dir="$root/packs/$1-${sha:0:12}"; [ -d "$dir" ] && return
    curl -fL --progress-bar "$url" -o "$dir.part"; [ "$(sum "$dir.part")" = "$sha" ] || { echo "Файл повреждён: $url"; rm -f "$dir.part"; exit 1; }
    rm -rf "$dir.new"; mkdir "$dir.new"; tar xzf "$dir.part" -C "$dir.new"; mv "$dir.new" "$dir"; rm "$dir.part"
  }
  local dir py; pack runtime "$os"; py="$dir/bin/python3"; pack code ""
  exec "$py" -X utf8 "$dir/gem.py" setup
}
main "$@"
