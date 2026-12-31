#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - derive the fixed lists of the evidence collector from external sources.

The collector shows auditors a fixed set of kernel parameters and systemd units. To keep
that choice independent of the manifest (whose authors know which keys the items touch),
both lists come from what the two deterministic arms evaluate:

  sysctl keys = keys of the CIS Level 1 sysctl rules that USG evaluated on GM-hardened
                (rule-result pass or fail in the baseline XCCDF; key read from each rule's
                description, "sysctl -w <key>=")
              + keys of Lynis' KRNL-6000 test (config-data=sysctl lines of its default
                profile), Linux namespaces only (dev. fs. kernel. net.)
  units       = a table in the collector (UNIT_SOURCES), where every unit cites its source:
                xccdf:<rule> (a CIS L1 rule evaluated on GM-hardened) or file:/cmd:<tag>
                (a collector whose configuration that unit acts on). This script checks
                every citation.

  derive_lists.py --xccdf BASELINE.xml --lynis-profile default.prf            # print the lists
  derive_lists.py --xccdf BASELINE.xml --lynis-profile default.prf --check tools/collect_evidence.py

Exit code of --check: 0 = the collector's lists equal the derived ones, 1 = they differ.
Keys absent from the running kernel are skipped by the collector at run time, the same
way on every configuration of the same golden master.
"""
import argparse, hashlib, importlib.util, re, sys
import xml.etree.ElementTree as ET

RULE_PREFIX = "xccdf_org.ssgproject.content_rule_"
LINUX_NAMESPACES = ("dev.", "fs.", "kernel.", "net.core.", "net.ipv4.", "net.ipv6.")
COLLECTOR_TAGS = {
    "file:/etc/ssh", "file:authorized_keys", "file:/etc/sudoers.d", "file:/etc/cron.d",
    "file:/etc/systemd/system", "file:/etc/sysctl.d", "file:/etc/security", "file:/etc/pam.d",
    "file:/etc/apt", "file:/etc/polkit-1", "file:/etc/profile.d", "file:/etc/ld.so.conf.d",
    "file:/etc/fstab", "cmd:sysctl-a", "cmd:ss-listen", "cmd:aa-status", "cmd:getent-passwd",
    "cmd:getent-group", "cmd:systemctl-unit-files", "cmd:stat-unit-executables",
    "cmd:stat-sensitive-files", "cmd:writable-paths", "cmd:findmnt",
}


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def xccdf(path):
    root = ET.parse(path).getroot()
    ns = root.tag.split("}")[0].strip("{")
    q = lambda t: "{%s}%s" % (ns, t)
    test_result = None
    for test_result in root.iter(q("TestResult")):
        pass
    results = {rr.get("idref").replace(RULE_PREFIX, ""): rr.find(q("result")).text
               for rr in test_result.iter(q("rule-result"))}
    keys = {}
    for rule in root.iter(q("Rule")):
        rid = rule.get("id").replace(RULE_PREFIX, "")
        if not rid.startswith("sysctl_") or results.get(rid) not in ("pass", "fail"):
            continue
        desc = rule.find(q("description"))
        text = "".join(desc.itertext()) if desc is not None else ""
        m = re.search(r"sysctl -w ([A-Za-z0-9_.\-]+)=", text)
        if not m:
            sys.exit(f"{rid}: no 'sysctl -w <key>=' in the rule description")
        keys[m.group(1)] = rid
    return results, keys


def lynis_keys(path):
    keys = set()
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("config-data=sysctl;"):
            k = line.split(";")[1].strip()
            if k.startswith(LINUX_NAMESPACES):
                keys.add(k)
    return keys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xccdf", required=True, help="baseline USG results (GM-hardened)")
    ap.add_argument("--lynis-profile", required=True, help="Lynis default.prf (same version as on the GM)")
    ap.add_argument("--check", metavar="COLLECTOR", help="compare with the lists in this collector")
    a = ap.parse_args()

    results, cis = xccdf(a.xccdf)
    lyn = lynis_keys(a.lynis_profile)
    derived = sorted(set(cis) | lyn)
    print(f"# sources: xccdf {sha256(a.xccdf)[:16]}  lynis profile {sha256(a.lynis_profile)[:16]}")
    print(f"# {len(cis)} keys from CIS L1 rules, {len(lyn)} from Lynis KRNL-6000, {len(derived)} in the union")

    if not a.check:
        for k in derived:
            src = ", ".join(s for s in (cis.get(k) and f"xccdf:{cis[k]}", k in lyn and "lynis:KRNL-6000") if s)
            print(f"{k}    # {src}")
        return

    spec = importlib.util.spec_from_file_location("collector", a.check)
    col = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(col)
    errors = []
    have = sorted(col.SYSCTL_KEYS)
    if have != derived:
        missing, extra = sorted(set(derived) - set(have)), sorted(set(have) - set(derived))
        errors.append(f"SYSCTL_KEYS differ: missing {missing}, not derivable {extra}")
    if len(set(col.SYSCTL_KEYS)) != len(col.SYSCTL_KEYS):
        errors.append("SYSCTL_KEYS has duplicates")
    for unit, sources in col.UNIT_SOURCES.items():
        if not sources:
            errors.append(f"{unit}: no source")
        for s in sources:
            if s.startswith("xccdf:"):
                r = s[6:]
                if results.get(r) not in ("pass", "fail"):
                    errors.append(f"{unit}: rule {r} was not evaluated on the baseline ({results.get(r)})")
            elif s not in COLLECTOR_TAGS:
                errors.append(f"{unit}: unknown source {s}")
    for e in errors:
        print("ERROR", e)
    print(f"check: {len(have)} sysctl keys, {len(col.UNIT_SOURCES)} units, {len(errors)} error(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
