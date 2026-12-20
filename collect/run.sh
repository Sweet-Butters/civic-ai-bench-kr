#!/usr/bin/env bash
# Collector driver: one service per process. Run the three in parallel as separate processes.
#   bash run.sh <adot|eeum|toktok> [--ids ID1,ID2] [--limit N] [--test] [--force]
set -u
HERE="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"
HERE="${HERE//\\//}"
BENCH="${HERE%/collect}"
SVC="${1:-}"; shift || true
case "$SVC" in adot|eeum|toktok) ;; *) echo "usage: bash run.sh <adot|eeum|toktok> [--ids A,B] [--limit N] [--test] [--force]"; exit 2;; esac
IDS=""; LIMIT=0; TEST=0; FORCE=false
while [ $# -gt 0 ]; do
  case "$1" in
    --ids) IDS="$2"; shift 2;;
    --limit) LIMIT="$2"; shift 2;;
    --test) TEST=1; shift;;
    --force) FORCE=true; shift;;
    *) echo "unknown arg $1"; exit 2;;
  esac
done
if [ "$TEST" = 1 ]; then
  QFILES=("$HERE/test_questions.jsonl"); OUT="$BENCH/results/_test/raw"; SCR="$BENCH/results/_test/screens"; LOGD="$BENCH/results/_test/logs"
else
  QFILES=(); for f in "$BENCH"/data/questions_part*.jsonl; do [ -f "$f" ] && QFILES+=("$f"); done
  OUT="$BENCH/results/raw"; SCR="$BENCH/results/screens"; LOGD="$BENCH/results/logs"
fi
[ ${#QFILES[@]} -gt 0 ] || { echo "no question files found"; exit 2; }
mkdir -p "$LOGD"; LOG="$LOGD/$SVC.log"
log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

# id list in file order (filtered by --ids), via node
mapfile -t ALL < <(node -e '
const fs=require("fs"); const want=process.argv[1]?new Set(process.argv[1].split(",")):null;
for (const f of process.argv.slice(2)) for (const l of fs.readFileSync(f,"utf8").split(/\r?\n/)) { if(!l.trim()) continue; try{const o=JSON.parse(l); if(o.id&&(!want||want.has(o.id))) console.log(o.id);}catch{} }' "$IDS" "${QFILES[@]}" | tr -d '\r')

QJS="["; for f in "${QFILES[@]}"; do QJS+="'$f',"; done; QJS+="]"
log "start svc=$SVC n=${#ALL[@]} limit=$LIMIT test=$TEST out=$OUT"
ran=0
for id in "${ALL[@]}"; do
  if [ "$LIMIT" -gt 0 ] && [ "$ran" -ge "$LIMIT" ]; then break; fi
  # resume: skip when json exists without error (ask_one also checks)
  if [ "$FORCE" = false ] && [ -f "$OUT/$SVC/$id.json" ] && node -e 'process.exit(JSON.parse(require("fs").readFileSync(process.argv[1],"utf8")).error===null?0:1)' "$OUT/$SVC/$id.json" 2>/dev/null; then
    continue
  fi
  if [ "$ran" -gt 0 ]; then
    if [ "$SVC" = toktok ]; then gap=$((45 + RANDOM % 46)); else gap=$((10 + RANDOM % 11)); fi
    log "sleep ${gap}s"; sleep "$gap"
  fi
  res="$(ego-browser nodejs -e "globalThis.ARGS={service:'$SVC',id:'$id',questions:$QJS,out:'$OUT',screens:'$SCR',force:$FORCE}; await import('file:///$HERE/ask_one.mjs')" 2>&1)"
  ran=$((ran+1))
  line="$(printf '%s\n' "$res" | grep -E '^(RESULT|SKIP|FATAL)' | tail -1)"
  status="$(printf '%s\n' "$res" | grep -E '^\[[0-9]+ "modoo-ai-feedback"' | tail -1)"
  log "${line:-NO_RESULT} ${status:0:120}"
  if [ -z "$line" ]; then printf '%s\n' "$res" | tail -15 | tee -a "$LOG"; fi
  if printf '%s\n' "$res" | grep -qiE 'FATAL control|user_control|agentDelegatedToUser'; then log "STOP: user has control of the browser"; exit 3; fi
  if printf '%s\n' "$line" | grep -q 'error=limit'; then log "STOP: service limit reached"; exit 4; fi
done
log "done svc=$SVC ran=$ran"
