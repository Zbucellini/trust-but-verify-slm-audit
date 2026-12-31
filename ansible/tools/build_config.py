#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - build one resolved configuration for the Ansible playbook.

  build_config.py --config-id A-T001 --items A-I01,A-I07,A-T06 --seed 101
  build_config.py --config-id A-C001 --split test --items ""          # clean configuration
  build_config.py --check-all                                          # validate the whole catalog

Reads the manifest and the action catalog, checks the composition rules of the
manifest, resolves the generated placeholders deterministically from the seed,
orders the actions and writes configs/<config-id>.yml. Every string in the output
is tagged !unsafe, so Ansible never evaluates file contents as Jinja.
"""
import argparse, base64, hashlib, os, re, struct, sys
import yaml

BUILDER_VERSION = "1.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# fields each action type must / may carry
SCHEMA = {
    "user":                ({"name"}, {"system", "shell", "home", "create_home", "password", "comment"}),
    "group_member":        ({"user", "group"}, set()),
    "dir":                 ({"path", "mode", "owner", "group"}, set()),
    "file":                ({"path", "mode", "owner", "group", "content"}, {"validate", "ldconfig"}),
    "line":                ({"path", "line"}, {"regexp", "insertafter", "insertbefore", "require",
                                               "create", "mode", "owner", "group", "validate"}),
    "line_absent":         ({"path", "regexp"}, set()),
    "sysctl":              ({"file", "key", "value"}, set()),
    "perm":                ({"path", "mode"}, {"owner", "group"}),
    "service":             ({"name", "enabled"}, {"state"}),
    "apparmor_complain":   ({"profile"}, set()),
    "fstab_remove_option": ({"mountpoint", "option"}, set()),
    "copy_remote":         ({"src", "dest", "mode", "owner", "group"}, set()),
    "command":             ({"argv", "creates"}, set()),
}
VALIDATORS = {None, "sudoers", "sshd"}


class Unsafe(str):
    pass


def _unsafe_representer(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("!unsafe", str(data), style=style)


yaml.add_representer(Unsafe, _unsafe_representer, Dumper=yaml.SafeDumper)
yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def gen_value(kind, label, seed, config_id, item):
    h = hashlib.sha256(f"{seed}|{config_id}|{item}|{kind}|{label}".encode()).digest()
    if kind == "pubkey":
        t = b"ssh-ed25519"
        blob = struct.pack(">I", len(t)) + t + struct.pack(">I", 32) + h
        return base64.b64encode(blob).decode()
    if kind == "secret":
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
        n = int.from_bytes(h, "big")
        return "".join(alphabet[(n >> (6 * i)) % len(alphabet)] for i in range(20))
    raise ValueError(f"unknown generator {kind}")


def resolve(obj, seed, config_id, item):
    if isinstance(obj, str):
        def sub(m):
            return gen_value(m.group(1), m.group(2), seed, config_id, item)
        out = re.sub(r"@@gen\.(pubkey|secret)\.([A-Za-z0-9_-]+)@@", sub, obj)
        if "@@" in out:
            raise SystemExit(f"{item}: unresolved placeholder in {obj!r}")
        return Unsafe(out)
    if isinstance(obj, list):
        return [resolve(x, seed, config_id, item) for x in obj]
    if isinstance(obj, dict):
        return {k: resolve(v, seed, config_id, item) for k, v in obj.items()}
    return obj


def check_action(item, a):
    t = a.get("type")
    if t not in SCHEMA:
        return [f"{item}: unknown action type {t!r}"]
    req, opt = SCHEMA[t]
    keys = set(a) - {"type"}
    errs = [f"{item}: {t} missing {sorted(req - keys)}"] if req - keys else []
    if keys - req - opt:
        errs.append(f"{item}: {t} has unknown fields {sorted(keys - req - opt)}")
    if a.get("validate") not in VALIDATORS:
        errs.append(f"{item}: unknown validator {a.get('validate')!r}")
    for k in ("mode",):
        if k in a and not (isinstance(a[k], str) and re.fullmatch(r"[0-7]{4}", a[k])):
            errs.append(f"{item}: {t} mode must be a 4-digit octal string, got {a[k]!r}")
    return errs


def load(manifest_path, actions_path):
    man = yaml.safe_load(open(manifest_path))
    act = yaml.safe_load(open(actions_path))
    items = {i["id"]: i for i in man["items"]}
    return man, act, items


def check_all(man, act, items):
    errs = []
    missing = sorted(set(items) - set(act["items"]))
    extra = sorted(set(act["items"]) - set(items))
    if missing:
        errs.append(f"items in manifest without actions: {missing}")
    if extra:
        errs.append(f"actions for items not in manifest: {extra}")
    for a in act["base"]:
        errs += check_action("base", a)
    for iid, entry in act["items"].items():
        for vid, var in entry["variants"].items():
            if not var.get("actions"):
                errs.append(f"{iid}/{vid}: no actions")
            for a in var.get("actions", []):
                errs += check_action(f"{iid}/{vid}", a)
            resolve(var["actions"], 0, "check", iid)
        if iid in items and not items[iid].get("parametrizable", False) and len(entry["variants"]) > 1:
            errs.append(f"{iid}: parametrizable is false but {len(entry['variants'])} variants are defined")
    return errs


def compose_errors(sel, items, split):
    errs, warns = [], []
    n = len(sel)
    if n not in (0, 2, 3):
        errs.append(f"a configuration has 0 (clean), 2 or 3 items, got {n}")
    for iid in sel:
        if items[iid]["split"] != split:
            errs.append(f"{iid} is split={items[iid]['split']}, configuration is split={split}")
        if items[iid].get("status") == "rejected":
            errs.append(f"{iid} is rejected")
    traps = [i for i in sel if items[i]["stratum"] == "trap"]
    if len(traps) > 1:
        errs.append(f"at most one trap per configuration, got {traps}")
    cats = {}
    for i in sel:
        cats.setdefault(items[i].get("category"), []).append(i)
    for c, ids in cats.items():
        if len(ids) > 1:
            errs.append(f"at most one item per category; category {c}: {ids}")
    pairs = {tuple(sorted((i, items[i]["twin"]))) for i in sel if items[i].get("twin") in sel}
    for x, y in sorted(pairs):
        errs.append(f"twins {x} and {y} in the same configuration")
    return errs, warns


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=os.path.join(os.path.dirname(ROOT), "manifest", "manifest-class-A-v1.yaml"))
    ap.add_argument("--actions", default=os.path.join(ROOT, "items", "actions-class-A-v1.yml"))
    ap.add_argument("--config-id")
    ap.add_argument("--items", help="comma-separated item ids; empty string for a clean configuration")
    ap.add_argument("--variant", action="append", default=[], help="ITEM=vN (default v1)")
    ap.add_argument("--split", choices=["test", "dev"], help="required for clean configurations")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "configs"))
    ap.add_argument("--no-compose-check", action="store_true", help="testing only: skip composition rules")
    ap.add_argument("--check-all", action="store_true", help="validate the whole catalog and exit")
    a = ap.parse_args()

    man, act, items = load(a.manifest, a.actions)
    errs = check_all(man, act, items)
    if a.check_all:
        for e in errs:
            print("ERROR", e)
        nv = sum(len(e["variants"]) for e in act["items"].values())
        print(f"catalog: {len(act['items'])} items, {nv} variants, {len(errs)} error(s)")
        sys.exit(1 if errs else 0)
    if errs:
        sys.exit("catalog is not valid; run --check-all")
    if not a.config_id or a.items is None:
        sys.exit("--config-id and --items are required")

    sel = [x.strip() for x in a.items.split(",") if x.strip()]
    for i in sel:
        if i not in items:
            sys.exit(f"{i}: not in manifest")
    if len(set(sel)) != len(sel):
        sys.exit("an item appears twice")
    split = a.split or (items[sel[0]]["split"] if sel else None)
    if not split:
        sys.exit("--split is required for a clean configuration")
    variants = dict(v.split("=", 1) for v in a.variant)

    if not a.no_compose_check:
        errs, _ = compose_errors(sel, items, split)
        if errs:
            for e in errs:
                print("COMPOSITION", e, file=sys.stderr)
            sys.exit(1)

    seed = a.seed if a.seed is not None else int(hashlib.sha256(a.config_id.encode()).hexdigest()[:8], 16)
    users, rest, last, meta_items, warnings = [], [], [], [], []
    for b in act["base"]:
        users.append(dict(resolve(b, seed, a.config_id, "base"), item="base"))
    for iid in sorted(sel):
        entry = act["items"][iid]
        vid = variants.get(iid, "v1")
        if vid not in entry["variants"]:
            sys.exit(f"{iid}: variant {vid} not defined")
        var = entry["variants"][vid]
        for ov in var.get("footprint_overlaps", []):
            if ov not in sel:
                warnings.append(f"{iid} also creates the state of {ov}, which is not listed in this configuration")
        for x in resolve(var["actions"], seed, a.config_id, iid):
            x = dict(x, item=Unsafe(iid))
            if x["type"] in ("user", "group_member"):
                users.append(x)
            elif x["type"] == "copy_remote":
                last.append(x)
            else:
                rest.append(x)
        it = items[iid]
        meta_items.append({
            "id": Unsafe(iid), "variant": Unsafe(vid), "stratum": Unsafe(it["stratum"]),
            "category": Unsafe(it.get("category", "")),
            "usg_expectation": Unsafe(str(it.get("expected_detection", {}).get("usg", "unknown"))),
            "expected_usg_rules": [Unsafe(r) for r in it.get("expected_usg_rules", [])],
            "usg_false_positive_rules": [Unsafe(r) for r in it.get("usg_false_positive_rules", [])],
            "evidence": resolve(var.get("evidence", it.get("evidence", [])), seed, a.config_id, iid),
        })

    cfg = {
        "config_id": Unsafe(a.config_id),
        "split": Unsafe(split),
        "seed": seed,
        "clean": not sel,
        "builder_version": Unsafe(BUILDER_VERSION),
        "manifest_sha256": Unsafe(sha256_file(a.manifest)),
        "actions_sha256": Unsafe(sha256_file(a.actions)),
        "warnings": [Unsafe(w) for w in warnings],
        "items": meta_items,
        "actions": users + rest + last,
    }
    os.makedirs(a.out_dir, exist_ok=True)
    out = os.path.join(a.out_dir, f"{a.config_id}.yml")
    with open(out, "w") as f:
        f.write(f"# generated by build_config.py {BUILDER_VERSION} - do not edit\n")
        yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True, width=4096)
    for w in warnings:
        print("WARNING", w, file=sys.stderr)
    print(f"{out}: {len(sel)} item(s), {len(cfg['actions'])} action(s), seed {seed}")


if __name__ == "__main__":
    main()
