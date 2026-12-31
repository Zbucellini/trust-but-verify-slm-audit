#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - are two runs of a configuration identical? (controller, read-only)

  compare_runs.py runs/_superseded/A-C001-20261125T1400 runs/A-C001

Compares the three outputs agreed with the coordinator (2026-11-25), as used for A-C001
after the move to VLAN 30:
  bundle   bundle.txt byte for byte (sha256)
  usg      every USG rule result (usg-results.xml), rule by rule
  lynis    every warning[], suggestion[] and details[] line of lynis-report.dat
Prints the differences and exits 0 only when all three are identical.
"""
import hashlib, os, re, sys

PREFIX = "xccdf_org.ssgproject.content_rule_"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def usg(p):
    x = open(p, encoding="utf-8").read()
    return dict(re.findall(r'<(?:\w+:)?rule-result[^>]*idref="' + PREFIX
                           + r'([^"]+)"[^>]*>.*?<(?:\w+:)?result>([^<]+)<', x, re.S))


def lynis(p):
    return {l.rstrip("\n") for l in open(p, encoding="utf-8", errors="replace")
            if re.match(r"^(warning|suggestion|details)\[\]=", l)}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = sys.argv[1:]
    ok = True

    sa, sb = sha(os.path.join(a, "bundle.txt")), sha(os.path.join(b, "bundle.txt"))
    same = sa == sb
    ok &= same
    print(f"bundle  {'identical' if same else 'DIFFERENT'}  {sa[:16]} / {sb[:16]}")

    ua, ub = usg(os.path.join(a, "usg-results.xml")), usg(os.path.join(b, "usg-results.xml"))
    diff = {r: (ua.get(r, "absent"), ub.get(r, "absent")) for r in sorted(set(ua) | set(ub)) if ua.get(r) != ub.get(r)}
    ok &= not diff
    print(f"usg     {'identical' if not diff else 'DIFFERENT'}  {len(ua)} / {len(ub)} rules, {len(diff)} differ")
    for r, (x, y) in diff.items():
        print(f"        {r}: {x} -> {y}")

    la, lb = lynis(os.path.join(a, "lynis-report.dat")), lynis(os.path.join(b, "lynis-report.dat"))
    only_a, only_b = sorted(la - lb), sorted(lb - la)
    ok &= not (only_a or only_b)
    print(f"lynis   {'identical' if not (only_a or only_b) else 'DIFFERENT'}  {len(la)} / {len(lb)} lines")
    for l in only_a:
        print(f"        - {l[:160]}")
    for l in only_b:
        print(f"        + {l[:160]}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
