#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - timings of a Pi run, with no response content (harness spec §5, §6)

  timing_report.py RUN_DIR [RUN_DIR ...]

RUN_DIR is <results>/<job>/<model>/<mode>, as written by pi_client.py. Reads requests.jsonl
only (never raw/), so it is safe to run during blinded labelling.

Per request: tokens read and generated, read and generation speed from the server's timings,
wall time, finish_reason, start temperature, and the duration flag of protocol §6 [A, 2026-12-03]:
swap-out or throttling during the request leaves the answer valid and flags its duration
(pi_client.py 0.3.0, duration_flags: swap_out, swap_on, throttled). For older runs the swap flags
are rebuilt from the logged state ("swap?" when client 0.1.0 did not log swap), and "thr-after?"
marks a get_throttled value other than 0x0 after the request, a raw state that keeps the "since
boot" bits.
Totals are given with and without the flagged requests; the cooling waits are counted apart from
the request durations. For a --mode both run it also gives the D-H1 measurement (spec §5): for
each request sent with and without the schema constraint, the ratio constrained/free of
generation speed, read speed and wall time, then the median and range over requests.
Reused answers (pi_client.py 0.4.0, records marked same_as: a request identical to an earlier one
of the job, not sent, its answer copied) have no measurements and are counted apart, never timed.
"""
import json, os, statistics, sys


def load(run_dir):
    with open(os.path.join(run_dir, "requests.jsonl"), encoding="utf-8") as f:
        recs = [json.loads(l) for l in f]
    sent = [r for r in recs if not r.get("same_as")]
    return [r for r in sent if r.get("http_status") == 200], [r for r in sent if r.get("http_status") != 200], \
        len(recs) - len(sent)


def t(r, k):
    return (r.get("timings") or {}).get(k)


def flag(r):
    """Duration flag: client 0.3.0 duration_flags; for older runs the same flags rebuilt from the logged
    state (swap-out pages, swap on after the request) and thr-after? for a raw throttled state after it."""
    if "duration_flags" in r:
        return ",".join(r["duration_flags"]) or "-"
    after = r.get("stare_after") or {}
    old = (["swap?"] if "swap" not in after and "swap_out_pages" not in r else []) \
        + (["swap_out"] if r.get("swap_out_pages") else []) \
        + (["swap_on"] if after.get("swap") else []) \
        + (["thr-after?"] if r.get("throttled_after") else [])
    return ",".join(old) or "-"


def table(run_dir):
    ok, bad, reused = load(run_dir)
    print(f"\n{run_dir}: {len(ok)} answered, {len(bad)} failed"
          + (f"; {reused} reused answer(s) (same_as), not sent and not timed" if reused else ""))
    print(f"{'request':<16}{'mode':<12}{'read':>6}{'gen':>6}{'read/s':>8}{'gen/s':>7}{'wall s':>8}  finish   start°C  swap pg  flag")
    for r in ok:
        print(f"{r['key']:<16}{r['mode']:<12}{t(r, 'prompt_n') or 0:>6}{t(r, 'predicted_n') or 0:>6}"
              f"{t(r, 'prompt_per_second') or 0:>8.2f}{t(r, 'predicted_per_second') or 0:>7.2f}{r['wall_s']:>8.0f}"
              f"  {str(r.get('finish_reason')):<8} {r['racire']['temp_c']:>6.1f}  {str(r.get('swap_out_pages', '?')):>7}  {flag(r)}")
    for r in bad:
        print(f"{r['key']:<16}{r['mode']:<12} HTTP {r['http_status']}")
    gen = sum(t(r, "predicted_n") or 0 for r in ok)
    read = sum(t(r, "prompt_n") or 0 for r in ok)
    wall = sum(r["wall_s"] for r in ok)
    flagged = [r for r in ok if flag(r) != "-"]
    print(f"total: {read} tokens read, {gen} generated, {wall / 3600:.2f} h of requests; "
          f"cooling waits apart: {sum(r['racire']['waited_s'] for r in ok) / 60:.0f} min")
    print(f"flagged durations (protocol §6): {len(flagged)} of {len(ok)} request(s), "
          f"{sum(r['wall_s'] for r in flagged) / 3600:.2f} h; without them {(wall - sum(r['wall_s'] for r in flagged)) / 3600:.2f} h")
    return ok


def dh1(ok):
    by = {}
    for r in ok:
        by.setdefault(r["key"], {})[r["mode"]] = r
    pairs = [(k, v["constrained"], v["free"]) for k, v in sorted(by.items()) if {"constrained", "free"} <= v.keys()]
    if not pairs:
        return
    print(f"\nD-H1, constrained / free on {len(pairs)} request(s) (spec §5):")
    print(f"{'request':<16}{'gen/s':>8}{'read/s':>8}{'wall':>8}{'gen tok c/f':>14}")
    cols = {"gen": [], "read": [], "wall": []}
    for k, c, f in pairs:
        def ratio(x, y):
            return x / y if x and y else float("nan")
        g = ratio(t(c, "predicted_per_second"), t(f, "predicted_per_second"))
        p = ratio(t(c, "prompt_per_second"), t(f, "prompt_per_second"))
        w = ratio(c["wall_s"], f["wall_s"])
        cols["gen"].append(g); cols["read"].append(p); cols["wall"].append(w)
        print(f"{k:<16}{g:>8.3f}{p:>8.3f}{w:>8.3f}{t(c, 'predicted_n'):>8}/{t(f, 'predicted_n')}")
    for name, v in cols.items():
        print(f"{name:<6} median {statistics.median(v):.3f}, range {min(v):.3f}-{max(v):.3f}")
    nf = sum(1 for _, c, f in pairs if flag(c) != "-" or flag(f) != "-")
    if nf:
        print(f"{nf} pair(s) with a flagged duration (protocol §6) are included above")
    print("A ratio below 1 for gen/s means the grammar slows generation; wall time also depends on how many "
          "tokens each mode generated.")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    for d in argv:
        dh1(table(d))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
