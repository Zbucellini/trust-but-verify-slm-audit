#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - is the target quiet for apt? (runs on the target, as root, READ-ONLY)

  apt_quiet.py --horizon 1200            # exit 0 if quiet, 1 if not, 3 if a timer is unreadable
  apt_quiet.py --horizon 0 --record-only # always exit 0, only report

"Quiet" means, all at once:
  1. apt-daily.service and apt-daily-upgrade.service are not active or activating;
  2. no apt/dpkg/unattended-upgrades process runs;
  3. no lock on the dpkg/apt lock files is held (/proc/locks);
  4. neither apt timer is due within --horizon seconds.
Condition 4 matters because the timers are Persistent=true with a randomized delay:
after every boot of a reverted clone the catch-up run may start minutes later, in the
middle of an audit. The script only reads (systemctl show, /proc, journalctl): it
changes nothing on the target, so the evidence bundle is not affected.

The report goes to stdout: the checks, the timers, and the journal of the apt units
since boot, so every run keeps a record of what apt did around the audit.
"""
import argparse, os, re, subprocess, sys, time

SERVICES = ["apt-daily.service", "apt-daily-upgrade.service"]
TIMERS = ["apt-daily.timer", "apt-daily-upgrade.timer"]
PROCS = {"apt", "apt-get", "apt-check", "apt-cache", "dpkg", "unattended-upgr",
         "apt.systemd.dai", "aptitude", "apt-show-versio"}
LOCKS = ["/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock",
         "/var/lib/apt/lists/lock", "/var/cache/apt/archives/lock"]


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stdout.strip()


def show(unit, prop):
    return run(["systemctl", "show", unit, "-p", prop, "--value", "--timestamp=unix"])


def held_locks():
    want = {}
    for f in LOCKS:
        try:
            st = os.stat(f)
        except OSError:
            continue
        want[(os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)] = f
    held = []
    try:
        for line in open("/proc/locks"):
            m = re.search(r"\s(\d+)\s+([0-9a-f]+):([0-9a-f]+):(\d+)\s", line)
            if not m:
                continue
            key = (int(m.group(2), 16), int(m.group(3), 16), int(m.group(4)))
            if key in want:
                held.append(f"{want[key]} (pid {m.group(1)})")
    except OSError as e:
        held.append(f"<cannot read /proc/locks: {e}>")
    return held


def apt_procs():
    """apt/dpkg processes that are doing package work. The unattended-upgrades shutdown
    helper (unattended-upgrades.service, 'unattended-upgrade-shutdown --wait-for-signal')
    runs for the whole uptime and shares the comm 'unattended-upgr' with a real
    unattended-upgrade run: it is told apart by its command line and ignored."""
    out, ignored = [], []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            comm = open(f"/proc/{pid}/comm").read().strip()
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            continue
        if comm not in PROCS:
            continue
        if "unattended-upgrade-shutdown" in cmd:
            ignored.append(f"{comm} (pid {pid}, shutdown helper)")
        else:
            out.append(f"{comm} (pid {pid})")
    return sorted(out), sorted(ignored)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--horizon", type=int, default=1200, help="seconds an apt timer must stay away")
    ap.add_argument("--record-only", action="store_true", help="report only, always exit 0")
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("apt_quiet.py must run as root")

    now = time.time()
    reasons = []
    lines = [f"time        {time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(now))}",
             f"uptime_s    {float(open('/proc/uptime').read().split()[0]):.0f}",
             f"horizon_s   {a.horizon}"]
    for s in SERVICES:
        st = show(s, "ActiveState")
        lines.append(f"service     {s} {st}")
        if st in ("active", "activating", "reloading", "deactivating"):
            reasons.append(f"{s} is {st}")
    for t in TIMERS:
        nxt = show(t, "NextElapseUSecRealtime")
        last = show(t, "LastTriggerUSec")
        due = None
        if nxt and nxt != "n/a":
            m = re.match(r"@(\d+)", nxt)
            if m:
                epoch = int(m.group(1))
            else:                                   # older systemctl ignores --timestamp in show
                d = run(["date", "-d", nxt, "+%s"])
                if not d.isdigit():
                    print(f"cannot read NextElapseUSecRealtime of {t}: {nxt!r}")
                    sys.exit(3)
                epoch = int(d)
            due = epoch - now
        lines.append(f"timer       {t} next={nxt or '-'} last={last or '-'}"
                     + (f" due_in_s={due:.0f}" if due is not None else ""))
        if due is not None and due <= a.horizon:
            reasons.append(f"{t} due in {due:.0f} s")
    procs, ignored = apt_procs()
    lines.append(f"processes   {', '.join(procs) or '-'}")
    lines.append(f"ignored     {', '.join(ignored) or '-'}")
    if procs:
        reasons.append("apt processes running")
    locks = held_locks()
    lines.append(f"locks_held  {', '.join(locks) or '-'}")
    if locks:
        reasons.append("apt/dpkg lock held")
    quiet = not reasons
    lines.append(f"quiet       {'yes' if quiet else 'no: ' + '; '.join(reasons)}")
    lines.append("--- systemctl list-timers")
    lines.append(run(["systemctl", "list-timers", "--all", "--no-pager"] + TIMERS))
    lines.append("--- journal of the apt units, this boot")
    lines.append(run(["journalctl", "-b", "--no-pager", "-o", "short-iso"]
                     + [x for u in SERVICES + TIMERS + ["unattended-upgrades.service"] for x in ("-u", u)])
                 or "(no entries)")
    print("\n".join(lines))
    sys.exit(0 if quiet or a.record_only else 1)


if __name__ == "__main__":
    main()
