#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - Lynis duration of every run, with and without PKGS-7392 (controller, read-only)

  lynis_timing.py [--runs runs] [--out runs/lynis-timing.tsv]

Asked by the coordinator (2026-11-24): PKGS-7392, the security-update check, waits for the
network that the targets do not have, so Lynis time is reported with and without it.
Reads every lynis-report.dat under runs/ (also _superseded/ and _aborted/). Lynis lists a
test under slow_test[] only when it is slow; a missing PKGS-7392 entry is written as
"fast" (counted as 0 in lynis_without_pkgs7392_s). From 2026-11-25 run_config.sh also
writes lynis_duration_s and lynis_pkgs7392_s into each provenance.json.
"""
import argparse, datetime, glob, os, re

F = "%Y-%m-%d %H:%M:%S"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="runs")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rows = []
    for rep in sorted(glob.glob(os.path.join(a.runs, "**", "lynis-report.dat"), recursive=True)):
        txt = open(rep, encoding="utf-8", errors="replace").read()
        d = dict(re.findall(r"^(report_datetime_(?:start|end))=(.+)$", txt, re.M))
        try:
            tot = int((datetime.datetime.strptime(d["report_datetime_end"], F)
                       - datetime.datetime.strptime(d["report_datetime_start"], F)).total_seconds())
        except (KeyError, ValueError):
            tot = None
        m = re.search(r"^slow_test\[\]=PKGS-7392,([0-9.]+)", txt, re.M)
        pk = float(m.group(1)) if m else None
        rows.append([os.path.relpath(os.path.dirname(rep), a.runs), d.get("report_datetime_start", "?"),
                     tot if tot is not None else "?", f"{pk:.0f}" if pk is not None else "fast",
                     (tot - round(pk or 0)) if tot is not None else "?"])
    text = "run\tlynis_start\tlynis_s\tpkgs7392_s\tlynis_without_pkgs7392_s\n" + \
           "".join("\t".join(str(x) for x in r) + "\n" for r in rows)
    if a.out:
        open(a.out, "w").write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
