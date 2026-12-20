#!/usr/bin/env bash
# Wait for a service's pass to finish, retry its failed ids once, then push raw answers right away.
SVC="$1"; cd "$(dirname "$0")/.." || exit 1
until grep -q "done svc=$SVC" results/logs/$SVC.log 2>/dev/null; do sleep 60; done
mv results/logs/$SVC.log results/logs/$SVC.pass1.$(date +%H%M).log
bash collect/run.sh "$SVC" > /dev/null 2>&1
python - <<'P'
import glob
for f in glob.glob("results/raw/*/*.json"):
    s = open(f, encoding="utf-8").read()
    if "[이름 가림]" in s: open(f, "w", encoding="utf-8").write(s.replace("[이름 가림]", "[이름 가림]"))
P
git add results/raw && git -c user.name=sweetbutters commit -qm "raw: $SVC complete" ; git stash -q --include-untracked 2>/dev/null; timeout 120 git pull --rebase -q; timeout 120 git push -q; git stash pop -q 2>/dev/null
echo "$(date '+%F %T') $SVC finished and pushed" >> results/logs/sync.log
