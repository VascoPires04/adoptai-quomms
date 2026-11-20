#!/bin/bash
# Sequential queue of Kyber-like G6K runs (one at a time, all threads each).
# Runs whose log already ends with a result are skipped, so the queue can be restarted safely.
# Cheapest runs first, so that a partial night still gives complete data for the small n.
cd "$(dirname "$0")/.." || exit 1   # repository root (/work)

THREADS=${THREADS:-16}
MAX_HOURS=${MAX_HOURS:-6}           # per run; checked between BKZ tours
QUEUE=${QUEUE:-"120:2 120:3 130:1 130:2 130:3 140:1 140:2 140:3 150:1 150:2 150:3"}

D4F=${D4F:-12}
TAG=${TAG:-}
CSV=results/g6k_kyberlike_summary${TAG}.csv

for item in $QUEUE; do
  n=${item%%:*}
  s=${item##*:}
  log=results/g6k_kyberlike${TAG}_n${n}_s${s}.log
  if grep -qE "^(Finished|FAILED)" "$log" 2>/dev/null; then
    echo "$(date '+%F %T') skip  n=$n seed=$s (already done)"
    continue
  fi
  echo "$(date '+%F %T') start n=$n seed=$s extra_dim4free=$D4F"
  python kyberlike/g6k_kyberlike.py --n "$n" --seed "$s" --threads "$THREADS" --max-hours "$MAX_HOURS" --extra-dim4free "$D4F" --csv "$CSV" > "$log" 2>&1
  echo "$(date '+%F %T') end   n=$n seed=$s (exit $?)"
done
echo "$(date '+%F %T') queue finished"
