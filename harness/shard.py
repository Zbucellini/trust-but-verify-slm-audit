#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - shard splitter and evidence co-location check (harness spec §3)

Splits an evidence bundle into shards by a fixed rule (harness/shard_rule.yaml), the same
shards for every model, and checks that all the evidence of every item falls in one shard.

  split  --bundle B --config ansible/configs/X.yml --out DIR
         Runs the evidence check for the configuration's items first and writes nothing if it
         fails (exit 1). Otherwise writes shard-NN.txt and shards.json (sha256 of the bundle, of
         the rule and of every shard; tokens per model).
  check  --bundle B --config ansible/configs/X.yml
         Evidence check: every evidence regex of every item of the configuration is located in
         the shards; an item passes when one shard holds all of them.
  check  --bundle B --manifest M --structural
         Prediction on a bundle's layout, for every item of the manifest (dev and test): the
         sections in an item's observable_via must share a shard.
  tokenizers --fetch
         Downloads the pinned tokenizer.json files into --tokenizers and verifies their sha256.

Common options: --rule (default harness/shard_rule.yaml), --tokenizers DIR (default
harness/.tokenizers, not in git), --cap N (overrides the rule's cap to compare shard sizes;
such a run is not a run of the frozen rule and says so).

The rule (spec §3), none of it referring to items:
  - a section's size is the maximum of its token counts over the pinned tokenizers;
  - the sections in replicate_in_every_shard appear in every shard;
  - the other sections are packed in bundle order; a new shard starts at a section boundary
    when the next section would exceed the cap; sections listed together in keep_together
    form one block;
  - a section larger than the room left is cut into consecutive pieces at file boundaries,
    then at line boundaries; every piece repeats the section header and, for a cut file, the
    file header with the line range;
  - inside a shard, sections keep their bundle order.
Exit codes: 0 ok, 1 check failed, 2 usage or rule error.
"""
import argparse, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ansible", "tools"))
import yaml  # noqa: E402
from check_evidence import parse_bundle, scope, find  # noqa: E402  same resolution as the controller check

VERSION = "1.0.0"
SECTION_START = re.compile(r"(?m)^(?==== \[[^\]]+\] ===$)")
SECTION_NAME = re.compile(r"^=== \[([^\]]+)\] ===")
LINE_NO = re.compile(r"^(\d+)\| ")


class RuleError(Exception):
    """The rule cannot be applied to this bundle; the fix is a change of the general rule."""


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


# ---------------------------------------------------------------- rule and token counting

def load_rule(path):
    rule = yaml.safe_load(open(path, encoding="utf-8"))
    for key in ("version", "evidence_cap_tokens", "tokenizers", "replicate_in_every_shard"):
        if key not in rule:
            raise RuleError(f"{path}: missing '{key}'")
    rule.setdefault("keep_together", [])
    rule["keep_together"] = rule["keep_together"] or []
    return rule


class TokenCounter:
    """Token counts with every pinned tokenizer; a text's size is the maximum."""

    def __init__(self, rule, tokdir):
        from tokenizers import Tokenizer
        self.models = []
        for t in rule["tokenizers"]:
            path = os.path.join(tokdir, f"{t['model']}.tokenizer.json")
            if not os.path.exists(path):
                raise RuleError(f"missing {path}; run: shard.py tokenizers --fetch")
            if sha256_file(path) != t["sha256"]:
                raise RuleError(f"{path}: sha256 differs from the rule")
            self.models.append((t["model"], Tokenizer.from_file(path)))
        self._cache = {}

    def per_model(self, text):
        if text not in self._cache:
            self._cache[text] = {m: len(tok.encode(text, add_special_tokens=False).ids)
                                 for m, tok in self.models}
        return self._cache[text]

    def __call__(self, text):
        return max(self.per_model(text).values())


def fetch_tokenizers(rule, tokdir):
    import urllib.request
    os.makedirs(tokdir, exist_ok=True)
    for t in rule["tokenizers"]:
        path = os.path.join(tokdir, f"{t['model']}.tokenizer.json")
        if os.path.exists(path) and sha256_file(path) == t["sha256"]:
            print(f"ok   {t['model']}: already present"); continue
        repo = t.get("fetch_from", t["repo"])
        url = f"https://huggingface.co/{repo}/resolve/{t['revision']}/tokenizer.json"
        data = urllib.request.urlopen(url, timeout=120).read()
        if sha256_bytes(data) != t["sha256"]:
            raise RuleError(f"{t['model']}: downloaded file has sha256 {sha256_bytes(data)}, rule says {t['sha256']}")
        with open(path, "wb") as f:
            f.write(data)
        print(f"ok   {t['model']}: {repo}@{t['revision'][:8]}, sha256 verified")


# ---------------------------------------------------------------- splitting

def split_sections(text):
    parts = SECTION_START.split(text)
    header, secs = parts[0], []
    for p in parts[1:]:
        if not p.endswith("\n"):
            p += "\n"
        secs.append((SECTION_NAME.match(p).group(1), p))
    names = [n for n, _ in secs]
    if len(set(names)) != len(names):
        raise RuleError("the bundle has a section name twice")
    return header, secs


def _line_no(line):
    m = LINE_NO.match(line)
    return m.group(1) if m else "?"


def _cut_file(head, block, room, count):
    """Pieces of one file block, at line boundaries, each with the file header and line range."""
    fh = block[0] if block[0].startswith("--- /") else None
    content = block[1:] if fh else block
    def text(lines):
        h = head
        if fh:
            h += fh.rstrip("\n") + f" (lines {_line_no(lines[0])}-{_line_no(lines[-1])})\n"
        return h + "".join(lines)
    widest = _line_no(content[-1]) if content else "0"  # the longest line-range suffix
    fixed = count(head) + (count(fh) + count(f" (lines {widest}-{widest})") if fh else 0)
    pieces, cur, used = [], [], 0
    for ln in content:
        t = count(ln)
        if cur and fixed + used + t > room:
            pieces.append(text(cur)); cur, used = [], 0
        cur.append(ln); used += t
    if cur:
        pieces.append(text(cur))
    for p in pieces:
        if count(p) > room:
            raise RuleError("a single line, with its headers, is larger than the room in a shard")
    return pieces


def cut_section(name, sec_text, room, count):
    """Consecutive pieces of a section: at file boundaries, then at line boundaries."""
    lines = sec_text.splitlines(keepends=True)
    head, body = lines[0], lines[1:]
    blocks, cur = [], []
    for ln in body:
        if ln.startswith("--- /") and cur:
            blocks.append(cur); cur = []
        cur.append(ln)
    if cur:
        blocks.append(cur)
    pieces, cur = [], []
    for b in blocks:
        bt = "".join(b)
        if count(head + bt) > room:
            if cur:
                pieces.append(head + "".join(cur)); cur = []
            pieces.extend(_cut_file(head, b, room, count))
            continue
        if cur and count(head + "".join(cur) + bt) > room:
            pieces.append(head + "".join(cur)); cur = []
        cur.extend(b)
    if cur:
        pieces.append(head + "".join(cur))
    return [(name, p) for p in pieces]


def plan(bundle_text, rule, count, cap):
    """Shards as dicts {sections, text}. Raises RuleError when the rule cannot be applied."""
    header, secs = split_sections(bundle_text)
    names = [n for n, _ in secs]
    text = dict(secs)
    rep = list(rule["replicate_in_every_shard"])
    for n in rep:
        if n not in text:
            raise RuleError(f"replicated section {n} is not in the bundle")
    member = {}
    for g in rule["keep_together"]:
        for n in g:
            if n not in text:
                raise RuleError(f"keep_together section {n} is not in the bundle")
            if n in rep or n in member:
                raise RuleError(f"section {n} appears twice in the rule")
            member[n] = tuple(g)
    blocks, seen = [], set()
    for n in names:
        if n in rep or n in seen:
            continue
        group = [m for m in names if m in member[n]] if n in member else [n]
        seen.update(group); blocks.append(group)

    room = cap - count(header) - sum(count(text[n]) for n in rep)
    if room <= 0:
        raise RuleError(f"the replicated sections alone exceed the cap of {cap} tokens")
    shards, used = [[]], 0
    for b in blocks:
        units = [(n, text[n]) for n in b]
        t = sum(count(u) for _, u in units)
        if t > room:
            if len(b) > 1:
                raise RuleError(f"keep_together group {b} is larger than the room in a shard ({t} > {room})")
            units = cut_section(b[0], text[b[0]], room, count)
            for u in units:
                tu = count(u[1])
                if used + tu > room and shards[-1]:
                    shards.append([]); used = 0
                shards[-1].append(u); used += tu
            continue
        if used + t > room and shards[-1]:
            shards.append([]); used = 0
        shards[-1].extend(units); used += t

    order = {n: i for i, n in enumerate(names)}
    out = []
    for sh in shards:
        units = sorted(sh + [(n, text[n]) for n in rep], key=lambda u: order[u[0]])
        sec_names = [n for n, _ in units]
        assert len(set(sec_names)) == len(sec_names), "two pieces of one section in a shard"
        out.append({"sections": sec_names, "text": header + "".join(u for _, u in units)})
    for k, s in enumerate(out, 1):
        if count(s["text"]) > cap:
            raise RuleError(f"shard {k} has {count(s['text'])} tokens, over the cap of {cap}")
    return out


# ---------------------------------------------------------------- the checks

def check_evidence(items, shard_texts):
    """Per item: ('ok' | 'SPLIT' | 'MISSING', detail)."""
    parsed = [parse_bundle(t) for t in shard_texts]
    results = []
    for it in items:
        located = []
        for ev in it.get("evidence") or []:
            hit = {k for k, (sections, files) in enumerate(parsed)
                   if (lines := scope(ev["file"], sections, files)) and find(lines, ev["match"])}
            located.append((ev["file"], hit))
        results.append((it, _verdict(located)))
    return results


def check_structural(items, shard_sections):
    results = []
    for it in items:
        located = [(sec, {k for k, names in enumerate(shard_sections) if sec in names})
                   for sec in (it.get("observable_via") or [])]
        results.append((it, _verdict(located)))
    return results


def _verdict(located):
    if not located:
        return "ok", "no evidence listed"
    missing = [ref for ref, s in located if not s]
    if missing:
        return "MISSING", "not found in any shard: " + ", ".join(missing)
    common = set.intersection(*(s for _, s in located))
    if not common:
        return "SPLIT", "; ".join(f"{ref} in shard {','.join(str(k + 1) for k in sorted(s))}"
                                  for ref, s in located)
    return "ok", "shard " + ",".join(str(k + 1) for k in sorted(common))


def report(results, label):
    bad = 0
    for it, (verdict, detail) in results:
        split = it.get("split", "")
        tag = f"{it['id']}" + (f" [{split}]" if split else "") + (f" {it['variant']}" if it.get("variant") else "")
        print(f"{verdict:<7} {tag}: {detail}")
        bad += verdict != "ok"
    print(f"{label}: {len(results)} item(s), {bad} failure(s)")
    return bad


# ---------------------------------------------------------------- command line

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["split", "check", "tokenizers"])
    ap.add_argument("--bundle")
    ap.add_argument("--config")
    ap.add_argument("--manifest")
    ap.add_argument("--structural", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--rule", default=os.path.join(HERE, "shard_rule.yaml"))
    ap.add_argument("--tokenizers", default=os.path.join(HERE, ".tokenizers"))
    ap.add_argument("--cap", type=int)
    a = ap.parse_args(argv)

    try:
        rule = load_rule(a.rule)
        if a.command == "tokenizers":
            if not a.fetch:
                ap.error("tokenizers needs --fetch")
            fetch_tokenizers(rule, a.tokenizers)
            return 0
        if not a.bundle:
            ap.error("--bundle is required")
        cap = a.cap or rule["evidence_cap_tokens"]
        count = TokenCounter(rule, a.tokenizers)
        bundle_bytes = open(a.bundle, "rb").read()
        shards = plan(bundle_bytes.decode("utf-8"), rule, count, cap)
    except RuleError as e:
        print(f"RULE ERROR: {e}")
        return 2

    rule_note = f"rule {os.path.basename(a.rule)} {sha256_file(a.rule)[:12]}, cap {cap}"
    if a.cap and a.cap != rule["evidence_cap_tokens"]:
        rule_note += f" (override; the rule says {rule['evidence_cap_tokens']}: not a run of the frozen rule)"
    sizes = [count.per_model(s["text"]) for s in shards]
    print(f"{os.path.basename(os.path.dirname(os.path.abspath(a.bundle)))}: {len(shards)} shard(s), "
          f"largest {max(max(z.values()) for z in sizes)} tokens; {rule_note}")

    if a.structural:
        if not a.manifest:
            ap.error("--structural needs --manifest")
        items = yaml.safe_load(open(a.manifest, encoding="utf-8"))["items"]
        bad = report(check_structural(items, [s["sections"] for s in shards]), "structural check")
        return 1 if bad else 0
    if not a.config:
        ap.error("give --config (evidence check) or --manifest with --structural")
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    bad = report(check_evidence(cfg["items"], [s["text"] for s in shards]),
                 f"{cfg['config_id']} evidence check")
    if a.command == "check" or bad:
        if bad and a.command == "split":
            print("refused: no shards written; the fix is a change of the general rule (spec §3)")
        return 1 if bad else 0

    os.makedirs(a.out, exist_ok=True)
    meta = {"shard_tool": VERSION, "config_id": cfg["config_id"], "bundle_sha256": sha256_bytes(bundle_bytes),
            "rule_file": os.path.relpath(a.rule, ROOT), "rule_sha256": sha256_file(a.rule),
            "cap": cap, "cap_override": bool(a.cap and a.cap != rule["evidence_cap_tokens"]),
            "tokenizers": [{"model": t["model"], "sha256": t["sha256"]} for t in rule["tokenizers"]],
            "shards": []}
    for k, (s, z) in enumerate(zip(shards, sizes), 1):
        name = f"shard-{k:02d}.txt"
        data = s["text"].encode("utf-8")
        with open(os.path.join(a.out, name), "wb") as f:
            f.write(data)
        meta["shards"].append({"file": name, "k": k, "n": len(shards), "sections": s["sections"],
                               "tokens": z, "sha256": sha256_bytes(data)})
    with open(os.path.join(a.out, "shards.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"wrote {len(shards)} shard(s) and shards.json to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
