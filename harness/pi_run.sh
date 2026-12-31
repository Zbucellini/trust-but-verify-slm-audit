#!/usr/bin/env bash
# slm-auditor-bench - one job on the Pi 5, model after model (harness spec §1, §5; protocol §6, §8)
#
#   pi_run.sh JOB_DIR MODEL MODE [MODEL MODE ...]
#   e.g. pi_run.sh ~/jobs/dev-it1 Qwen3.5-4B constrained Llama-3.2-3B-Instruct constrained gemma-4-E4B-it both
#
# For each MODEL: starts llama-server with the protocol §8 command (only on 127.0.0.1), waits for
# /health, runs pi_client.py with MODE, stops the server. The server writes its log to
# ~/inference-prov/server-<model>-<job>-<mode>.log; its console output is discarded, so nothing of
# the answers reaches the terminal (spec §6). Run it inside tmux, after the session conditions of
# protocol §6 (swapoff, apt timers stopped, governor performance): pi_client.py refuses otherwise.
set -euo pipefail

JOB=$(readlink -f "$1"); shift
[ -f "$JOB/job.json" ] || { echo "no job.json in $JOB"; exit 2; }
[ $(( $# % 2 )) -eq 0 ] && [ $# -gt 0 ] || { echo "usage: pi_run.sh JOB_DIR MODEL MODE [MODEL MODE ...]"; exit 2; }
HERE=$(dirname "$(readlink -f "$0")")
LLAMA=~/llama.cpp/build/bin/llama-server
FA=on   # protocol §7.1 [A]

while [ $# -ge 2 ]; do
  N=$1; MODE=$2; shift 2
  G=~/models/gguf/$N-Q4_K_M.gguf
  LOG=~/inference-prov/server-$N-$(basename "$JOB")-$MODE.log
  [ -f "$G" ] || { echo "no $G"; exit 2; }
  if curl -sf localhost:8080/health >/dev/null 2>&1; then echo "a server already answers on 8080; stop it first"; exit 1; fi
  echo "$(date -Is) starting llama-server for $N"
  "$LLAMA" -m "$G" \
    -t 4 -c 8192 -b 2048 -ub 512 -fa $FA -ctk f16 -ctv f16 -lm none -lzm off \
    -fit off -np 1 --no-mmproj --jinja --reasoning-format none -rea off \
    --temp 0 --seed 0 -n 2048 --no-cache-prompt -cram 0 \
    --port 8080 --log-file "$LOG" --log-timestamps >/dev/null 2>&1 &
  SRV=$!
  until curl -sf localhost:8080/health >/dev/null 2>&1; do
    kill -0 $SRV 2>/dev/null || { echo "llama-server exited; see $LOG"; exit 1; }
    sleep 5
  done
  rc=0
  python3 "$HERE/pi_client.py" --job "$JOB" --model "$N" --mode "$MODE" --server-log "$LOG" || rc=$?
  kill $SRV; wait $SRV 2>/dev/null || true
  echo "$(date -Is) $N $MODE finished with code $rc"
  [ $rc -eq 0 ] || exit $rc
done
