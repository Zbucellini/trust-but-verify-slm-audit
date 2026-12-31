#!/usr/bin/env bash
# slm-auditor-bench - run ONE configuration end to end on the target.
#
#   tools/run_config.sh configs/A-T001.yml
#
# 1. reverts the target clone to its pre-injection snapshot, if LAB_REVERT_CMD is set (a vmrun command)
# 2. apply, then apply again: the second run must report changed=0 (idempotency)
# 3. gate, reboot, audit, collect, verify, then power the target off
# 4. writes runs/<config_id>/provenance.json
# Extra ansible-playbook arguments can be passed after the config file
# (for example -K, which asks for the sudo password).
set -euo pipefail
cd "$(dirname "$0")/.."

cfg="${1:?usage: tools/run_config.sh configs/<id>.yml [ansible-playbook args]}"; shift
id="$(basename "$cfg" .yml)"
run="runs/$id"
mkdir -p "$run"
export ANSIBLE_NOCOLOR=1

if [ -n "${LAB_REVERT_CMD:-}" ]; then
  echo "== revert target: $LAB_REVERT_CMD"
  eval "$LAB_REVERT_CMD"
else
  echo "== LAB_REVERT_CMD not set: make sure the target was reverted to its pre-injection snapshot"
fi

ap() { ansible-playbook run_config.yml -e "config=$cfg" "$@"; }

echo "== apply (1/2)"
ap --tags apply "$@" | tee "$run/apply-1.log"
echo "== apply (2/2, must be changed=0)"
ap --tags apply "$@" | tee "$run/apply-2.log"
recap="$(grep -E '^[^ ].*: ok=[0-9]+' "$run/apply-2.log" | tail -1)"
if ! grep -qE '(^|\s)changed=0(\s|$)' <<<"$recap"; then
  echo "IDEMPOTENCY FAILED for $id: $recap" | tee "$run/idempotency.txt"
  exit 2
fi
echo "idempotent: $recap" > "$run/idempotency.txt"

echo "== gate, reboot, audit, collect, verify, shutdown"
set +e
ap --tags gate,reboot,audit,collect,verify,shutdown "$@" | tee "$run/run.log"
status=${PIPESTATUS[0]}
set -e

sha() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }
aqf() { awk -v k="$1" '$1==k{$1=""; sub(/^ +/,""); print; exit}' "$run/apt-quiet-before-audits.txt" 2>/dev/null || true; }
aq_wait="$(aqf waited_s)"; [[ "$aq_wait" =~ ^[0-9]+$ ]] || aq_wait=None
aq_attempts="$(aqf attempts)"; [[ "$aq_attempts" =~ ^[0-9]+$ ]] || aq_attempts=None
aq_result="$(aqf result)"
# Lynis timing (asked by the coordinator 2026-11-24): whole run, and PKGS-7392, the
# offline security-update check, so Lynis time can be reported with and without it.
# Lynis lists a test under slow_test[] only when it is slow; absent = fast (null here).
ly="$run/lynis-report.dat"
ly_s="$(python3 - "$ly" <<'PY' 2>/dev/null || true
import sys, datetime
d = dict(l.rstrip("\n").split("=", 1) for l in open(sys.argv[1]) if l.startswith("report_datetime_"))
f = "%Y-%m-%d %H:%M:%S"
print(int((datetime.datetime.strptime(d["report_datetime_end"], f) - datetime.datetime.strptime(d["report_datetime_start"], f)).total_seconds()))
PY
)"; [[ "$ly_s" =~ ^[0-9]+$ ]] || ly_s=None
ly_pkgs="$(grep -oP '^slow_test\[\]=PKGS-7392,\K[0-9.]+' "$ly" 2>/dev/null | head -1 || true)"; [[ "$ly_pkgs" =~ ^[0-9.]+$ ]] || ly_pkgs=None
python3 - "$run/provenance.json" <<EOF
import json, subprocess, sys
def out(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""
json.dump({
    "config_id": "$id",
    "config_sha256": "$(sha "$cfg")",
    "manifest_sha256": "$(sha ../manifest/manifest-class-A-v1.yaml)",
    "actions_sha256": "$(sha items/actions-class-A-v1.yml)",
    "collector_sha256": "$(sha tools/collect_evidence.py)",
    "apt_quiet_sha256": "$(sha tools/apt_quiet.py)",
    "apt_quiet_wait_s": $aq_wait,
    "apt_quiet_attempts": $aq_attempts,
    "apt_quiet_result": "$aq_result",
    "lynis_duration_s": $ly_s,
    "lynis_pkgs7392_s": $ly_pkgs,
    "playbook_commit": out(["git", "rev-parse", "HEAD"]),
    # run outputs (ansible/runs) are tracked since 2026-11-24 and the batch appends to
    # runs/pilot-summary.tsv after every run: they are not part of the playbook
    "playbook_dirty": bool(out(["git", "status", "--porcelain", "--untracked-files=no", "--", ":(top)", ":(top,exclude)ansible/runs"])),
    "ansible_version": out(["ansible-playbook", "--version"]).splitlines()[0] if out(["ansible-playbook", "--version"]) else "",
    "bundle_sha256": "$(sha "$run/bundle.txt")",
    "meta_sha256": "$(sha "$run/meta.json")",
    "usg_results_sha256": "$(sha "$run/usg-results.xml")",
    "lynis_report_sha256": "$(sha "$run/lynis-report.dat")",
    "evidence_check_sha256": "$(sha "$run/evidence-check.txt")",
    "usg_check_sha256": "$(sha "$run/usg-check.txt")",
    "exit_status": $status,
}, open(sys.argv[1], "w"), indent=2)
EOF
echo "== $id finished with status $status (details in $run/)"
exit "$status"
