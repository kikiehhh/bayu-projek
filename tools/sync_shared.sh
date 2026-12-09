#!/usr/bin/env bash
# Pull the shared cast (roster, sifat, looks, places, character art) from the public repo kikiehhh/drama-shared
# into this repo before producing, so bayu-projek and nicolas-projek always use the same cast. No token needed.
# Never fails the job: if drama-shared is unreachable the local copy is used.
set -uo pipefail
DEST="${1:-.}"
SELF="${2:-}"     # bayu | nicol : this series' own lines are not copied back
TMP=$(mktemp -d)
if ! git clone -q --depth 1 https://github.com/kikiehhh/drama-shared "$TMP/s" 2>/dev/null; then
  echo "::warning::drama-shared tidak bisa diambil; pakai salinan lokal"; exit 0
fi
S="$TMP/s/cast"
[ -d "$S" ] || { echo "::warning::drama-shared/cast kosong"; exit 0; }
mkdir -p "$DEST/drama_auto/world" "$DEST/drama_assets/v3/chars"
for f in roster.json cast_looks.json; do [ -f "$S/$f" ] && cp "$S/$f" "$DEST/drama_auto/$f"; done
for f in bible.json komplek.json; do [ -f "$S/world/$f" ] && cp "$S/world/$f" "$DEST/drama_auto/world/$f"; done
[ -d "$S/chars" ] && cp -rn "$S/chars/." "$DEST/drama_assets/v3/chars/" 2>/dev/null
[ -d "$S/loki_art" ] && mkdir -p "$DEST/drama_auto/loki_art" && cp -rn "$S/loki_art/." "$DEST/drama_auto/loki_art/"
# shared voice bank: lines voiced by the other series are reusable here (append-only, never overwritten)
if [ -d "$TMP/s/voice_bank/audio" ]; then
  mkdir -p "$DEST/drama_assets/v3/audio/_shared"
  for d in "$TMP/s/voice_bank/audio"/*/; do
    n=$(basename "$d"); [ "$n" = "$SELF" ] && continue
    mkdir -p "$DEST/drama_assets/v3/audio/_shared/$n" && cp -rn "$d." "$DEST/drama_assets/v3/audio/_shared/$n/" 2>/dev/null
  done
  [ -f "$TMP/s/voice_bank/manifest.json" ] && cp "$TMP/s/voice_bank/manifest.json" "$DEST/drama_assets/v3/audio/_shared/manifest.json"
fi
echo "shared cast synced from drama-shared@$(git -C "$TMP/s" rev-parse --short HEAD)"
rm -rf "$TMP"
