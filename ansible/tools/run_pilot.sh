#!/usr/bin/env bash
# slm-auditor-bench - pilot: every item of the manifest applied alone (with the base layer)
# to the target, through tools/run_config.sh (manifest: acceptance.rule).
#
#   tools/run_pilot.sh                    # every configs/P-*.yml not run yet; A-I09 first
#   tools/run_pilot.sh P-A-D01 P-A-I03    # only these (run again even if already run)
#
# The sudo password of the target is asked ONCE. It is kept in a new file under /dev/shm
# (tmpfs: never on disk, mode 0600), passed to every run with --become-password-file and
# removed when the script ends, also on Ctrl-C. It never enters the repo.
#
# The batch STOPS at the first run that fails on sudo or cannot reach the target: a wrong
# password would fail every run, and pam_faillock locks the account after 4 failures (each
# revert to TGT-PREINJECT resets the counter). Any other result - accepted, REJECTED,
# idempotency failure, a failed task - is recorded and the next item runs.
#
# One line per run is appended to runs/pilot-summary.tsv. A run directory left without
# provenance.json (interrupted run) is moved to runs/_aborted/ before the item runs again.
# A run that gets no quiet window for apt (tasks/apt_quiet.yml) is moved to runs/_aborted/
# and the configuration runs again, up to 3 times (LAB_APT_ATTEMPTS).
set -uo pipefail
cd "$(dirname "$0")/.."
: "${LAB_REVERT_CMD:?LAB_REVERT_CMD is not set (see README-ansible.md)}"
: "${ANSIBLE_CONFIG:?ANSIBLE_CONFIG is not set (see README-ansible.md)}"
if [ -n "$(git status --porcelain --untracked-files=no -- ':(top)' ':(top,exclude)ansible/runs')" ]; then
  echo "uncommitted changes in the repo: commit them first, or every run is recorded as playbook_dirty"
  exit 1
fi

explicit=0
if [ $# -gt 0 ]; then
  explicit=1; cfgs=()
  for c in "$@"; do c="$(basename "${c%.yml}")"; cfgs+=("configs/$c.yml"); done
else
  mapfile -t cfgs < <(ls configs/P-*.yml | sort)
  # A-I09 installs a root job at 02:00: run it first, in the daytime
  first=(); rest=()
  for c in "${cfgs[@]}"; do [[ "$c" == configs/P-A-I09.yml ]] && first+=("$c") || rest+=("$c"); done
  cfgs=("${first[@]}" "${rest[@]}")
fi
todo=()
for c in "${cfgs[@]}"; do
  [ -f "$c" ] || { echo "missing: $c"; exit 1; }
  id="$(basename "$c" .yml)"
  if [ $explicit = 0 ] && [ -f "runs/$id/provenance.json" ]; then continue; fi
  todo+=("$c")
done
[ ${#todo[@]} -gt 0 ] || { echo "nothing to run: every pilot configuration has a result"; exit 0; }
echo "== ${#todo[@]} configuration(s), about $(( ${#todo[@]} * 15 / 60 )) h $(( ${#todo[@]} * 15 % 60 )) min"
echo "   keep the laptop plugged in and awake (no sleep, lid open) until the end"

pw="$(mktemp /dev/shm/lab-become.XXXXXX)" || exit 1
trap 'rm -f "$pw"' EXIT
trap 'echo; echo "== interrupted"; exit 130' INT TERM
# typed twice: there is no echo, and one typo would stop the batch at the first run
for try in 1 2 3; do
  IFS= read -rsp "sudo password of coszbu on the target: " secret </dev/tty; echo
  IFS= read -rsp "again: " again </dev/tty; echo
  if [ -z "$secret" ]; then echo "empty password"
  elif [ "$secret" != "$again" ]; then echo "the two entries differ, try again"
  else break; fi
  secret=""
done
unset again
[ -n "$secret" ] || { echo "no password entered"; exit 1; }
printf '%s' "$secret" > "$pw"; unset secret

summary=runs/pilot-summary.tsv
apt_attempts="${LAB_APT_ATTEMPTS:-3}"   # runs per configuration when apt gives no quiet window
mkdir -p runs/_aborted
[ -f "$summary" ] || printf 'config\tstart\tend\texit\tusg\tevidence\tcommit\n' > "$summary"

n=0; rows=0
for c in "${todo[@]}"; do
  n=$((n + 1)); id="$(basename "$c" .yml)"
  if [ -d "runs/$id" ]; then
    if [ -f "runs/$id/provenance.json" ]; then dest="runs/_superseded/$id-$(date +%Y%m%dT%H%M)"; mkdir -p runs/_superseded
    else dest="runs/_aborted/$id-$(date +%Y%m%dT%H%M)-partial"; fi
    mv "runs/$id" "$dest" && echo "== previous runs/$id moved to $dest"
  fi
  # a configuration with a 02:00 job must not run across 02:00 (README: A-I09)
  if grep -qE "^ *0 2 \* \* \* " "$c"; then
    hm=$((10#$(date +%H%M)))
    if [ $hm -ge 130 ] && [ $hm -lt 230 ]; then
      echo "== $id has a 02:00 job: waiting until 02:30"
      sleep $(( $(date -d 02:30 +%s) - $(date +%s) ))
    fi
  fi
  for attempt in $(seq 1 "$apt_attempts"); do
  echo; echo "########## [$n/${#todo[@]}] $id  attempt $attempt  $(date '+%F %T')"
  start="$(date -Is)"
  tools/run_config.sh "$c" --become-password-file "$pw" </dev/null
  rc=$?
  end="$(date -Is)"
  usg="$(tail -n1 "runs/$id/usg-check.txt" 2>/dev/null)"
  ev="$(tail -n1 "runs/$id/evidence-check.txt" 2>/dev/null)"
  commit="$(git rev-parse --short HEAD)"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$id" "$start" "$end" "$rc" "${usg:--}" "${ev:--}" "$commit" >> "$summary"
  rows=$((rows + 1))
  if grep -hqE "Incorrect sudo password|incorrect password attempt|Missing sudo password|UNREACHABLE!|unreachable=[1-9]" runs/"$id"/*.log 2>/dev/null; then
    echo; echo "== STOPPED at $id: sudo or connection failure (see runs/$id/). The target may still be running."
    exit 3
  fi
  # no quiet window for apt within the wait: the run is set aside and the configuration
  # runs again from the snapshot (new boot, new timer delay), it does not go on
  if grep -q "^result *NOT QUIET" "runs/$id/apt-quiet-before-audits.txt" 2>/dev/null; then
    dest="runs/_aborted/$id-$(date +%Y%m%dT%H%M%S)-apt-busy-$attempt"
    mv "runs/$id" "$dest"
    echo "== $id: no quiet window for apt, run moved to $dest"
    if [ "$attempt" -lt "$apt_attempts" ]; then continue; fi
    echo "== $id: still no quiet window after $apt_attempts attempts; left for a later run"
  fi
  break
  done
done
echo; echo "== pilot batch finished: $n run(s); results in $summary"
{ column -t -s $'\t' "$summary" 2>/dev/null || cat "$summary"; } | tail -n "$rows"
