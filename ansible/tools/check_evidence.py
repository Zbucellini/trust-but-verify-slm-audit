#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - evidence checker (runs on the controller, not on the target)

Checks a collected bundle against evidence regexes.

  --config configs/A-T001.yml --bundle bundle.txt [--manifest manifest.yaml]
      Every evidence entry of every item in the configuration must match.
      With --manifest, items NOT in the configuration are also checked: if their
      evidence matches, the configuration contains a state it does not list
      (reported as UNLISTED; it fails only with --strict).
      For a clean configuration (no items), --manifest is required and no item
      of the manifest may match.

  --manifest manifest.yaml --bundle bundle.txt --items A-I01,A-T06    (ad-hoc)
  --manifest manifest.yaml --bundle bundle.txt --clean                (ad-hoc)

Evidence `file` values are resolved as:
      cmd:<name>       -> the [cmd:<name>] section
      file:<tag>       -> the [file:<tag>] section
      /absolute/path   -> the content lines of that file's block
Regexes run on the content of each line, without the "N| " number the collector adds
(collector R6); a match is reported with that number, i.e. the line an auditor would cite.
Exit code 0 = all checks passed, 1 = at least one failure.
"""
import argparse, re, sys
import yaml

yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))

NUMBERED = re.compile(r"^(\d+)\| ?(.*)$")


def parse_bundle(text):
    """Sections and file blocks as lists of (cited line number or None, content)."""
    sections, files = {}, {}
    tag, cur_file = None, None
    for line in text.splitlines():
        m = re.match(r"^=== \[(.+)\] ===$", line)
        if m:
            tag, cur_file = m.group(1), None
            sections[tag] = []
            continue
        if tag is None:
            continue
        m = re.match(r"^--- (/\S+) \[", line)
        if m:
            cur_file = m.group(1)
            files[cur_file] = []
            sections[tag].append((None, line))
            continue
        n = NUMBERED.match(line)
        entry = (int(n.group(1)), n.group(2)) if n else (None, line)
        sections[tag].append(entry)
        if cur_file:
            files[cur_file].append(entry)
    return sections, files


def scope(ref, sections, files):
    if ref.startswith("cmd:") or ref.startswith("file:"):
        return sections.get(ref)
    return files.get(ref)


def find(lines, rx):
    """Cited line numbers (or '-') of the lines that match."""
    r = re.compile(rx)
    return [str(n) if n is not None else "-" for n, content in lines if r.search(content)]


def check_present(iid, evidence, sections, files):
    fails = 0
    for ev in evidence:
        lines = scope(ev["file"], sections, files)
        if lines is None:
            print(f"FAIL {iid}: {ev['file']} not present in the bundle"); fails += 1
            continue
        hit = find(lines, ev["match"])
        if not hit:
            print(f"FAIL {iid}: no match in {ev['file']}  /{ev['match']}/"); fails += 1
        else:
            print(f"ok   {iid}: {ev['file']} line {','.join(hit[:5])}")
    return fails


def matching_absent(items, exclude, sections, files):
    """Items not in `exclude` whose evidence matches the bundle: (id, file, regex)."""
    hits = []
    for iid, it in sorted(items.items()):
        if iid in exclude:
            continue
        for ev in it.get("evidence", []):
            lines = scope(ev["file"], sections, files)
            if lines and find(lines, ev["match"]):
                hits.append((iid, ev["file"], ev["match"]))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--config")
    ap.add_argument("--manifest")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--items", help="ad-hoc: comma-separated ids applied on this clone")
    g.add_argument("--clean", action="store_true", help="ad-hoc: bundle from a clone with no items")
    ap.add_argument("--strict", action="store_true", help="UNLISTED matches are failures")
    a = ap.parse_args()

    sections, files = parse_bundle(open(a.bundle, encoding="utf-8").read())
    man_items = {i["id"]: i for i in yaml.safe_load(open(a.manifest))["items"]} if a.manifest else {}
    fail = 0

    if a.config:
        cfg = yaml.safe_load(open(a.config))
        listed = {i["id"] for i in cfg["items"]}
        if cfg.get("clean") and not man_items:
            sys.exit("a clean configuration needs --manifest")
        for it in cfg["items"]:
            fail += check_present(it["id"], it["evidence"], sections, files)
        if man_items:
            hits = matching_absent(man_items, listed, sections, files)
            for iid, f, rx in hits:
                kind = "FAIL" if (cfg.get("clean") or a.strict) else "UNLISTED"
                print(f"{kind} {iid}: matches although not in this configuration  [{f}]  /{rx}/")
            if cfg.get("clean") or a.strict:
                fail += len(hits)
        print(f"{cfg['config_id']}: {len(listed)} item(s), {fail} failure(s)")
    elif a.clean:
        hits = matching_absent(man_items, set(), sections, files)
        for iid, f, rx in hits:
            print(f"FAIL {iid}: matches on the clean bundle  [{f}]  /{rx}/")
        fail = len(hits)
        print(f"clean check: {len(man_items)} items, {fail} non-specific evidence regex(es)")
    elif a.items:
        wanted = [x.strip() for x in a.items.split(",") if x.strip()]
        for iid in wanted:
            if iid not in man_items:
                print(f"FAIL {iid}: not in manifest"); fail += 1; continue
            fail += check_present(iid, man_items[iid].get("evidence", []), sections, files)
        print(f"applied check: {len(wanted)} item(s), {fail} failure(s)")
    else:
        sys.exit("give --config, --items or --clean")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
