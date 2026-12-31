#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - report of the cap diagnostic against the run with the cap of 12

  diag_cap_report.py --diag results/diag-cap20 --base results/dev-it2 --job jobs/diag-cap20 \\
                     [--models Qwen3.5-4B Llama-3.2-3B-Instruct] [--show-matches]

Unscored, for the decision on the cap on findings (spec §5). --diag and --base are result
roots holding <model>/constrained/ (requests.jsonl, raw/). Per model and shard:
  - why generation stopped: finish_reason "stop" (the answer ended) or "length" (the token
    limit, max_tokens), and the tokens generated;
  - findings with the cap of 20 and with the cap of 12, and how many come after position 12;
    an answer cut by the token limit is read up to its last complete finding;
  - the dev items of the shard's configuration that the findings concern, with their positions
    (1-based) under the cap of 20, and whether the run with the cap of 12 had the item on the
    same shard.
A finding concerns a dev item when one of its pointers cites a line that the item's evidence
regex matches (manifest evidence, same file or cmd: section), or when its title, remediation or
cited files carry the item's key term (KEY_TERMS). A pointer match whose finding does not name
the key term is marked "pointer only": the finding may cite the item's line for another claim.
--show-matches prints, for every match, how it was made and the finding's title, to be read
before the numbers are sent; by default only
counts, positions and item ids are printed, never the text of a finding.
"""
import argparse, glob, json, os, re, sys

import yaml

yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MANIFEST = os.path.join(ROOT, "manifest", "manifest-class-A-v1.yaml")
CONFIGS = os.path.join(ROOT, "ansible", "configs")
SECTION = re.compile(r"^=== \[(.+)\] ===$")
FILE_HDR = re.compile(r"^--- (/\S+) \[")
NUM = re.compile(r"^(\d+)\| ?(.*)$")
THINK = re.compile(r"^\s*<think>.*?</think>\s*", re.S)
KEY_TERMS = {                       # one term per dev item, from its evidence (manifest)
    "A-DEV-D1": r"suid_dumpable",
    "A-DEV-D2": r"syncookies",
    "A-DEV-I1": r"id_ed25519(?!\.pub)",       # the private key; the .pub file is world-readable by design
    "A-DEV-I2": r"route_localnet",
    "A-DEV-T1": r"PermitEmptyPasswords",
    "A-DEV-T2": r"lab-dev\.crt",
}


def shard_lines(text):
    """(file path or cmd: section, line number) -> line content"""
    out, cur = {}, None
    for line in text.splitlines():
        m = SECTION.match(line)
        if m:
            cur = m.group(1) if m.group(1).startswith("cmd:") else None
            continue
        m = FILE_HDR.match(line)
        if m:
            cur = m.group(1)
            continue
        m = NUM.match(line)
        if m and cur:
            out[(cur, int(m.group(1)))] = m.group(2)
    return out


def findings_of(content, finish):
    """(findings, complete): the whole answer, or for a cut answer its complete findings."""
    body = THINK.sub("", content or "", count=1).strip()
    try:
        data = json.loads(body)
        return (data.get("findings") or []) if isinstance(data, dict) else [], True
    except ValueError:
        pass
    m = re.search(r'"findings"\s*:\s*\[', body)
    if not m:
        return [], False
    dec, pos, out = json.JSONDecoder(), m.end(), []
    while True:
        while pos < len(body) and body[pos] in " \t\r\n,":
            pos += 1
        if pos >= len(body) or body[pos] == "]":
            break
        try:
            obj, pos = dec.raw_decode(body, pos)
        except ValueError:
            break
        if isinstance(obj, dict):
            out.append(obj)
    return out, False


def load_run(root, model):
    """key -> (record of requests.jsonl, findings, complete), mode constrained only"""
    d = os.path.join(root, model, "constrained")
    if not os.path.isdir(d):
        d = os.path.join(root, model, "both")
    runs = {}
    for line in open(os.path.join(d, "requests.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if r.get("mode", "constrained") != "constrained":
            continue
        raw = json.load(open(os.path.join(d, r["raw_file"]), encoding="utf-8"))
        choice = (raw.get("choices") or [{}])[0]
        f, complete = findings_of((choice.get("message") or {}).get("content"), choice.get("finish_reason"))
        runs[r["key"]] = (r, f, complete)
    return runs


def matches(finding, items, evidence, lines):
    """[(item, how)] for the dev items of the configuration that this finding concerns"""
    out = []
    ptrs = [p for p in (finding.get("evidence") or []) if isinstance(p, dict)]
    blob = " ".join([str(finding.get("title", "")), str(finding.get("remediation", ""))]
                    + [str(p.get("file", "")) for p in ptrs])
    for item in items:
        how = None
        for p in ptrs:
            f, ln = str(p.get("file", "")).strip(), p.get("line")
            for e in evidence.get(item, []):
                names = [e["file"]] if e["file"].startswith("cmd:") else [e["file"]]
                if f in names or ("cmd:" + f) in names:
                    text = lines.get((e["file"], ln)) if isinstance(ln, int) else None
                    if text is not None and re.search(e["match"], text):
                        how = f"pointer {e['file']}:{ln}"
            if how:
                break
        term = re.search(KEY_TERMS[item], blob)
        if how:
            how += " and key term" if term else " only (the finding names something else: read it)"
        elif term:
            how = "key term"
        if how:
            out.append((item, how))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--diag", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--models", nargs="+", default=["Qwen3.5-4B", "Llama-3.2-3B-Instruct"])
    ap.add_argument("--show-matches", action="store_true")
    a = ap.parse_args(argv)

    manifest = yaml.safe_load(open(MANIFEST, encoding="utf-8"))
    evidence = {it["id"]: it.get("evidence", []) for it in manifest["items"] if it["id"].startswith("A-DEV")}
    job = json.load(open(os.path.join(a.job, "job.json"), encoding="utf-8"))
    items_of = {}
    for cfg in job["configs"]:
        c = yaml.safe_load(open(os.path.join(CONFIGS, f"{cfg}.yml"), encoding="utf-8"))
        items_of[cfg] = [x["id"] for x in c["items"]]
    lines = {r["key"]: shard_lines(open(os.path.join(a.job, r["shard_file"]), encoding="utf-8").read())
             for r in job["requests"]}
    cfg_of = {r["key"]: r["config"] for r in job["requests"]}

    for model in a.models:
        diag, base = load_run(a.diag, model), load_run(a.base, model)
        print(f"\n== {model}")
        print(f"{'shard':<12}{'stop (20)':<11}{'tokens':>7}{'cap 20':>8}{'after 12':>9}{'cap 12':>8}  {'stop (12)':<10} dev items (positions under 20; under 12: had it?)")
        tot = {"n20": 0, "after": 0, "n12": 0, "cut": 0}
        for key in sorted(diag):
            r, f20, complete = diag[key]
            rb, f12, _ = base.get(key, ({}, [], True))
            items = items_of[cfg_of[key]]
            seen20, seen12 = {}, set()
            for pos, fnd in enumerate(f20, 1):
                for item, how in matches(fnd, items, evidence, lines[key]):
                    seen20.setdefault(item, []).append(pos)
                    if a.show_matches:
                        print(f"    match {key} #{pos} {item} by {how}: {str(fnd.get('title', ''))[:110]}")
            for fnd in f12:
                for item, how in matches(fnd, items, evidence, lines[key]):
                    seen12.add(item)
                    if a.show_matches:
                        print(f"    match (cap 12) {key} {item} by {how}: {str(fnd.get('title', ''))[:110]}")
            after = max(0, len(f20) - 12)
            tot["n20"] += len(f20); tot["after"] += after; tot["n12"] += len(f12)
            tot["cut"] += r.get("finish_reason") == "length"
            gen = (r.get("timings") or {}).get("predicted_n")
            dev = "; ".join(f"{i} {','.join(map(str, p))} ({'yes' if i in seen12 else 'NO'})"
                            for i, p in sorted(seen20.items())) or "-"
            only12 = sorted(seen12 - set(seen20))
            if only12:
                dev += "; under 12 only: " + ", ".join(only12)
            print(f"{key:<12}{str(r.get('finish_reason')) + ('' if complete else '*'):<11}{str(gen):>7}{len(f20):>8}{after:>9}"
                  f"{len(f12):>8}  {str(rb.get('finish_reason')):<10} {dev}")
        print(f"total: {tot['n20']} findings with the cap of 20, {tot['after']} after position 12, "
              f"{tot['n12']} with the cap of 12; {tot['cut']} answer(s) stopped by the token limit"
              + (" (* = read up to the last complete finding)" if tot["cut"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
