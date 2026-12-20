#!/usr/bin/env bash
# Push newly collected answers (results/raw only) every 30 min so the iMac can judge them.
# Redacts the account holder's name, which a service echoed from its user profile.
cd "$(dirname "$0")/.." || exit 1
while true; do
  python - <<'P'
import glob
for f in glob.glob("results/raw/*/*.json"):
    s = open(f, encoding="utf-8").read()
    if "[이름 가림]" in s:
        open(f, "w", encoding="utf-8").write(s.replace("[이름 가림]", "[이름 가림]"))
P
  git add results/raw
  if ! git diff --cached --quiet; then
    git -c user.name=sweetbutters commit -qm "raw: sync collected answers" && echo "$(date '+%F %T') committed"
  fi
  git pull --rebase --autostash -q && git push -q && echo "$(date '+%F %T') pushed"
  [ -f STOP_SYNC ] && exit 0
  sleep "${SYNC_INTERVAL:-600}"
done
