#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - pilot results, one row per item (runs on the controller, read-only)

  pilot_report.py [--runs runs] [--control A-C001] [--out runs/pilot-results.tsv]

For every runs/P-<item>/ with a provenance.json, reads usg-check.txt, evidence-check.txt (or
the latest evidence-check-recheck-*.txt, when a wrong evidence regex was corrected and the
collected bundle checked again; the column then ends with "(re-check)"), idempotency.txt and
lynis-report.dat, and compares the Lynis report with the control
configuration's on whole lines (warning[], suggestion[], details[]), not on test ids:
a test id that already fires on the control (SSH-7408, KRNL-6000) would otherwise hide
a new finding.

lynis_detects, the rule agreed with the coordinator (2026-11-24, manifest
acceptance.lynis_detects_rule). The unit is the pair (test id, key or object flagged):
  details[]            the field: value (KRNL-6000 kernel.yama.ptrace_scope, SSH-7408 PermitRootLogin)
  warning/suggestion   the detail column without "(set X to Y)" (SSH-7408 PermitRootLogin);
                       when there is no detail, the message, digits masked (PKGS-7346 "(# found)")
An item is detected when its report has at least one pair that A-C001 does not have, as a
warning, a suggestion or a details[] line. A changed value at a pair A-C001 already flags
does not count (the operator was already sent to that key). PKGS-7390 and PKGS-7392 are
excluded (apt activity during the audit).
lynis_detects_strict, the sensitivity analysis: only new pairs from warning or suggestion
lines count.
"""
import argparse, glob, json, os, re

NOISE = {"PKGS-7390", "PKGS-7392"}


def lynis_lines(path):
    out = set()
    for line in open(path, encoding="utf-8", errors="replace"):
        if re.match(r"^(warning|suggestion|details)\[\]=", line):
            out.add(line.rstrip("\n"))
    return out


def test_id(line):
    return line.split("=", 1)[1].split("|", 1)[0]


def pair(line):
    """(test id, key or object flagged) of one report line"""
    cols = line.split("=", 1)[1].split("|")
    t = cols[0]
    if line.startswith("details"):
        m = re.search(r"field:([^;]+);", line)
        return t, (m.group(1) if m else "|".join(cols[1:]).strip("|"))
    detail = cols[2].strip() if len(cols) > 2 else ""
    if detail and detail != "-":
        return t, re.sub(r"\s*\(set .*$", "", detail)        # values may contain "|"
    return t, re.sub(r"\d+", "#", cols[1].strip() if len(cols) > 1 else "")


def lynis_diff(ctrl, run):
    """lines: sets of report lines. Returns detects, strict, new pairs, value changes, noise."""
    noise = sorted({test_id(l) for l in (run ^ ctrl) if test_id(l) in NOISE})
    c_pairs = {pair(l) for l in ctrl if test_id(l) not in NOISE}
    r_lines = [l for l in run if test_id(l) not in NOISE]
    new_pairs = sorted({pair(l) for l in r_lines if pair(l) not in c_pairs})
    new_ws = sorted({pair(l) for l in r_lines if not l.startswith("details") and pair(l) not in c_pairs})
    changed = sorted({pair(l) for l in (run ^ ctrl) if test_id(l) not in NOISE and pair(l) in c_pairs
                      and pair(l) in {pair(x) for x in r_lines}})
    return bool(new_pairs), bool(new_ws), new_pairs, changed, noise


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="runs")
    ap.add_argument("--control", default="A-C001")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ctrl = lynis_lines(os.path.join(a.runs, a.control, "lynis-report.dat"))
    rows = []
    for d in sorted(glob.glob(os.path.join(a.runs, "P-*"))):
        if not os.path.exists(os.path.join(d, "provenance.json")):
            continue
        item = os.path.basename(d)[2:]
        prov = json.load(open(os.path.join(d, "provenance.json")))
        usg = open(os.path.join(d, "usg-check.txt")).read().splitlines()
        verdict = re.search(r": (accepted|REJECTED) \((.*)\)", usg[-1])
        flips = [re.sub(r"\s+", " ", l).split(" ")[1].rstrip(":") + ("" if l.startswith("ok") else f" [{l.split()[0]}]")
                 for l in usg if re.match(r"^(ok|MISSING|UNEXPECTED|WARN|KNOWN-FP)\s", l)]
        rechecks = sorted(glob.glob(os.path.join(d, "evidence-check-recheck-*.txt")))
        ev = open(rechecks[-1] if rechecks else os.path.join(d, "evidence-check.txt")).read().splitlines()
        idem = re.search(r"changed=(\d+)", open(os.path.join(d, "idempotency.txt")).read()).group(1)
        det, strict, new_pairs, changed, noise = lynis_diff(ctrl, lynis_lines(os.path.join(d, "lynis-report.dat")))
        rows.append({
            "item": item, "usg": verdict.group(1) if verdict else "?",
            "usg_changes": "; ".join(flips) or "-",
            "evidence": (ev[-1].split(": ", 1)[1] if ev else "?") + (" (re-check)" if rechecks else ""),
            "idempotent": "yes" if idem == "0" else f"no (changed={idem})",
            "lynis_detects": str(det).lower(), "lynis_detects_strict": str(strict).lower(),
            "lynis_new_pairs": "; ".join(f"{t} {o}" for t, o in new_pairs) or "-",
            "lynis_value_changes": "; ".join(f"{t} {o}" for t, o in changed) or "-",
            "lynis_noise": "; ".join(noise) or "-",
            "exit": prov.get("exit_status"), "commit": prov.get("playbook_commit", "")[:7],
            "dirty": prov.get("playbook_dirty"),
        })
    cols = list(rows[0].keys()) if rows else []
    text = "\t".join(cols) + "\n" + "".join("\t".join(str(r[c]) for c in cols) + "\n" for r in rows)
    if a.out:
        open(a.out, "w").write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
