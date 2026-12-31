#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - USG acceptance check for one configuration (runs on the controller)

  check_usg.py --config configs/A-T001.yml --baseline control.xml --results usg-results.xml

Compares the USG rule results of a configuration with a baseline audit and applies
the manifest's acceptance rule:
  - every rule in the items' expected_usg_rules must go pass -> fail;
  - a rule in an item's usg_false_positive_rules may go pass -> fail: a measured false
    positive of USG on that item (A-T09, sshd_set_max_auth_tries), recorded as KNOWN-FP;
  - no other rule may change result.
Configurations built before 2026-12-10 carry usg_expectation "unknown" for A-T09 instead;
for them, unexpected changes are still recorded as warnings, so their checks read as before.

The baseline should be the audit of a clean configuration (GM-hardened + base layer),
not the GM audit alone, so that the base layer is part of the reference.
Exit code 0 = accepted, 1 = rejected.
"""
import argparse, hashlib, os, re, sys
import yaml

yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))
PREFIX = "xccdf_org.ssgproject.content_rule_"


def results(path):
    x = open(path, encoding="utf-8").read()
    pairs = re.findall(r'<(?:\w+:)?rule-result[^>]*idref="' + PREFIX + r'([^"]+)"[^>]*>.*?<(?:\w+:)?result>([^<]+)<', x, re.S)
    if not pairs:
        sys.exit(f"{path}: no rule results found")
    return dict(pairs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--results", required=True)
    a = ap.parse_args()

    cfg = yaml.safe_load(open(a.config))
    print(f"baseline   {os.path.basename(a.baseline)} sha256 {hashlib.sha256(open(a.baseline, 'rb').read()).hexdigest()}")
    base, run = results(a.baseline), results(a.results)
    expected = {r for it in cfg["items"] for r in it.get("expected_usg_rules", [])}
    known_fp = {r: it["id"] for it in cfg["items"] for r in it.get("usg_false_positive_rules", [])}
    lenient = [it["id"] for it in cfg["items"] if it.get("usg_expectation") == "unknown"]

    changed = {r: (base.get(r, "absent"), run.get(r, "absent"))
               for r in sorted(set(base) | set(run)) if base.get(r) != run.get(r)}
    flipped = {r for r, (b, n) in changed.items() if b == "pass" and n == "fail"}
    missing = sorted(expected - flipped)
    fp = sorted(r for r in flipped - expected if r in known_fp)
    unexpected = sorted(set(changed) - expected - set(fp))

    for r in sorted(expected & flipped):
        print(f"ok         {r}: pass -> fail (expected)")
    for r in missing:
        b, n = changed.get(r, (base.get(r), run.get(r)))
        print(f"MISSING    {r}: {b} -> {n} (expected pass -> fail)")
    for r in fp:
        print(f"KNOWN-FP   {r}: pass -> fail (measured USG false positive of {known_fp[r]})")
    for r in unexpected:
        b, n = changed[r]
        tag = "WARN" if lenient else "UNEXPECTED"
        print(f"{tag:<10} {r}: {b} -> {n}")
    if lenient and unexpected:
        print(f"note: {', '.join(lenient)} has expected USG detection 'unknown'; changes above are recorded, not rejected")

    rejected = bool(missing) or (bool(unexpected) and not lenient)
    print(f"{cfg['config_id']}: {'REJECTED' if rejected else 'accepted'} "
          f"({len(expected)} expected, {len(flipped)} pass->fail, {len(changed)} changed)")
    sys.exit(1 if rejected else 0)


if __name__ == "__main__":
    main()
