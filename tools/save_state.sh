#!/usr/bin/env bash
# Commit run state to main (retry with rebase). Never deletes anything; voice audio is append-only.
set -uo pipefail
MSG="${1:-state $(date -u +%F)}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
PATHS=(drama_auto drama_assets/v3/audio drama_assets/v3/voice_bank_manifest.json drama_assets/v3/fallback_lines.json home_state state)
for p in "${PATHS[@]}"; do [ -e "$p" ] && git add -- "$p" 2>/dev/null; done
git diff --cached --quiet && { echo "no state change"; exit 0; }
git commit -q -m "$MSG"
for attempt in 1 2 3 4 5; do
  if git pull -q --rebase --autostash origin main && git push -q origin HEAD:main; then echo "state saved"; exit 0; fi
  git rebase --abort >/dev/null 2>&1 || true
  sleep $((attempt * 5))
done
echo "::error::Failed to save state to main"
exit 1
