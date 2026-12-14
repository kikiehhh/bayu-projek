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
# one shared voice registry for every series (cast/voices.json): voice + voice_style always win over roster copies
if [ -f "$S/voices.json" ] && [ -f "$DEST/drama_auto/roster.json" ]; then
python3 - "$S/voices.json" "$DEST/drama_auto/roster.json" <<'PY' || echo "::warning::voice registry overlay skipped"
import json, sys
reg = json.load(open(sys.argv[1])).get("voices", {})
r = json.load(open(sys.argv[2]))
n = 0
for c in r.get("cast", []):
    v = reg.get(c.get("id"))
    if v and v.get("voice"):
        if (c.get("voice"), c.get("voice_style")) != (v["voice"], v.get("voice_style", c.get("voice_style"))):
            n += 1
        c["voice"] = v["voice"]
        if v.get("voice_style"):
            c["voice_style"] = v["voice_style"]
open(sys.argv[2], "w", encoding="utf-8").write(json.dumps(r, indent=2, ensure_ascii=False) + "\n")
print(f"voice registry applied ({len(reg)} entries, {n} changed)")
PY
fi
# Install uniquely scoped crossover roles from the checked-out voice contract.
if [ -f "$DEST/tools/drama_voice_contract.json" ] && [ -f "$DEST/drama_auto/roster.json" ]; then
python3 - "$DEST/tools/drama_voice_contract.json" "$DEST/drama_auto/roster.json" <<'PY' || exit 1
import json, sys
from pathlib import Path
contract, roster = map(Path, sys.argv[1:])
data = json.loads(contract.read_text(encoding="utf-8"))
local = json.loads(roster.read_text(encoding="utf-8"))
additions = data.get("production_cast_additions", [])
if additions:
    edits = {r["id"]: r for r in additions}
    for cid, row in edits.items():
        identity = data["additional_voices"][cid]
        if (row["voice"], row["voice_style"]) != (identity["voice"], identity["voice_style"]):
            raise ValueError("Crossover role does not match locked voice")
    local["cast"] = [r for r in local["cast"] if r["id"] not in edits] + list(edits.values())
    roster.write_text(json.dumps(local, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
fi
[ -f "$S/world/komplek.json" ] && cp "$S/world/komplek.json" "$DEST/drama_auto/world/komplek.json"
# bible.json: only the SHARED parts (places, setting, komplek) come from drama-shared; this series' own
# memory / relations / timeline stay local. Other series' memory is readable in drama_auto/world/shared_memory/.
python3 - "$S/world/bible.json" "$DEST/drama_auto/world/bible.json" <<'PY' || echo "::warning::bible merge skipped"
import json, sys
src, dst = sys.argv[1], sys.argv[2]
try:
    s = json.load(open(src))
except Exception:
    sys.exit(0)
try:
    d = json.load(open(dst))
except Exception:
    d = {}
for k in ("places", "setting", "komplek"):
    if k in s:
        d[k] = s[k]
open(dst, "w", encoding="utf-8").write(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
PY
[ -d "$S/memory" ] && mkdir -p "$DEST/drama_auto/world/shared_memory" && cp "$S/memory/"*.json "$DEST/drama_auto/world/shared_memory/" 2>/dev/null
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
