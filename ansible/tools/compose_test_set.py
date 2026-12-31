#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - compose the Class A test set (manifest: composition)

  compose_test_set.py --freeze ../manifest/FREEZE.sha256            # the real set, once, after the freeze
  compose_test_set.py --dummy-seed 1 --out /tmp/ts --no-build --no-pilot-check   # a trial on a dummy seed

What it makes: 40 configurations of 3 test items (A-TC01..A-TC40) in which every test item
appears exactly 3 times, a parametrizable item as v1, v2 and v3 and a non-parametrizable item
as v1 three times (manifest composition.test_set). An item with fewer than three variants in
the catalog (a variant withdrawn, or removed after failing the pilot) fills its occurrences by
repeating its variants in order: v1, v2, v1 (agreed with the advisor 2026-12-03, before the
seed commit). The seeded order then decides which occurrence gets which variant. The clean
configuration A-C001 already exists and is not touched.

Rules (manifest composition.constraints), all checked again on the result by an independent
checker before anything is written:
  - an item appears at most once in a configuration, so two variants of an item never meet;
  - twins (an invisible item and its trap) never share a configuration;
  - at most one trap per configuration;
  - at most one item per category per configuration;
  - no two items appear together in more than one configuration;
  - conflicts_with, where the manifest has it.
Items touching the same file are applied in id order by build_config.py.

Determinism: the only source of randomness is a SHA-256 counter stream on the seed, so the
same seed, manifest and catalog give the same set on any Python version. The seed is the first
8 hex digits of the sha256 in FREEZE.sha256 (manifest composition.generation). The search is a
randomised greedy construction with restarts; the attempt that succeeded is recorded. The
generator never relaxes a rule: if no attempt succeeds it stops with an error.

Before writing (real mode): every (item, variant) used must have passed the pilot, read from
runs/pilot-summary.tsv: the last row of P-<item> for v1, P-<item>-vN for vN must have exit 0,
the USG check "accepted" and the evidence check with 0 failures; no A-TC*.yml may exist yet
(a regeneration is a documented amendment).

Output: configs/test-set.yml (the composition, seed, hashes of the inputs and of this file) and,
unless --no-build, configs/A-TCnn.yml built by build_config.py with its composition check on.
Exit codes: 0 ok, 1 refused or no solution, 2 usage error.
"""
import argparse, collections, hashlib, os, re, subprocess, sys
import yaml

VERSION = "1.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # ansible/
REPO = os.path.dirname(ROOT)
MANIFEST = os.path.join(REPO, "manifest", "manifest-class-A-v1.yaml")
CATALOG = os.path.join(ROOT, "items", "actions-class-A-v1.yml")
SUMMARY = os.path.join(ROOT, "runs", "pilot-summary.tsv")
CONFIG_PREFIX = "A-TC"
N_CONFIGS, PER_CONFIG, OCCURRENCES = 40, 3, 3
MAX_ATTEMPTS = 20000

yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))


def sha256_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Stream:
    """Deterministic integers from SHA-256(seed | counter); independent of Python's random module."""

    def __init__(self, seed):
        self.seed, self.n = str(seed), 0

    def below(self, k):
        if k <= 1:
            return 0
        limit = (1 << 64) - ((1 << 64) % k)          # rejection sampling, no modulo bias
        while True:
            self.n += 1
            x = int.from_bytes(hashlib.sha256(f"{self.seed}|{self.n}".encode()).digest()[:8], "big")
            if x < limit:
                return x % k

    def shuffle(self, xs):
        xs = list(xs)
        for i in range(len(xs) - 1, 0, -1):
            j = self.below(i + 1)
            xs[i], xs[j] = xs[j], xs[i]
        return xs


# ------------------------------------------------------------------ rules

def make_rules(items):
    trap = {i: it["stratum"] == "trap" for i, it in items.items()}
    cat = {i: it.get("category") for i, it in items.items()}
    twin = {i: it.get("twin") for i, it in items.items()}
    conflicts = {i: set(it.get("conflicts_with") or []) for i, it in items.items()}

    def compatible(a, b, used_pairs):
        return (a != b and cat[a] != cat[b] and twin.get(a) != b and twin.get(b) != a
                and not (trap[a] and trap[b]) and b not in conflicts[a] and a not in conflicts[b]
                and frozenset((a, b)) not in used_pairs)
    return compatible, trap


def check(configs, items):
    """Independent check of every rule on a finished set; returns a list of violations."""
    errs = []
    count = collections.Counter(i for c in configs for i in c)
    for i in items:
        if count[i] != OCCURRENCES:
            errs.append(f"{i} appears {count[i]} times, not {OCCURRENCES}")
    if len(configs) != N_CONFIGS:
        errs.append(f"{len(configs)} configurations, not {N_CONFIGS}")
    pairs = collections.Counter()
    for k, c in enumerate(configs, 1):
        if len(c) != PER_CONFIG or len(set(c)) != len(c):
            errs.append(f"configuration {k}: {c} is not {PER_CONFIG} distinct items")
        if sum(items[i]["stratum"] == "trap" for i in c) > 1:
            errs.append(f"configuration {k}: more than one trap")
        cats = [items[i].get("category") for i in c]
        if len(set(cats)) != len(cats):
            errs.append(f"configuration {k}: two items of one category")
        for i in c:
            if items[i].get("twin") in c:
                errs.append(f"configuration {k}: twins {i} and {items[i]['twin']}")
            for j in items[i].get("conflicts_with") or []:
                if j in c:
                    errs.append(f"configuration {k}: {i} conflicts with {j}")
        for a in range(len(c)):
            for b in range(a + 1, len(c)):
                pairs[frozenset((c[a], c[b]))] += 1
    for p, n in pairs.items():
        if n > 1:
            errs.append(f"pair {sorted(p)} together in {n} configurations")
    return errs


# ------------------------------------------------------------------ search

def attempt(ids, items, rng):
    compatible, trap = make_rules(items)
    left = {i: OCCURRENCES for i in ids}
    used = set()
    configs = []
    for _ in range(N_CONFIGS):
        # most constrained first: items with most occurrences left, traps before others
        order = rng.shuffle([i for i in ids if left[i] > 0])
        order.sort(key=lambda i: (-left[i], not trap[i]))
        chosen = None
        for first in order[:6]:
            cand2 = [b for b in order if b != first and compatible(first, b, used)]
            for second in cand2:
                cand3 = [c for c in cand2 if c not in (first, second)
                         and compatible(second, c, used) and compatible(first, c, used)]
                if cand3:
                    chosen = [first, second, cand3[0]]
                    break
            if chosen:
                break
        if not chosen:
            return None
        for i in chosen:
            left[i] -= 1
        for a in range(3):
            for b in range(a + 1, 3):
                used.add(frozenset((chosen[a], chosen[b])))
        configs.append(sorted(chosen))
    return configs


def solve(items, seed):
    ids = sorted(items)
    rng = Stream(f"compose|{seed}")
    for n in range(1, MAX_ATTEMPTS + 1):
        configs = attempt(ids, items, rng)
        if configs and not check(configs, items):
            return rng.shuffle(configs), n, rng
    return None, MAX_ATTEMPTS, rng


def assign_variants(configs, items, catalog, rng):
    """The item's variants in the catalog, in order (v1, v2, v3), repeated in that order over its 3
    occurrences: v1, v2, v3; with v1 and v2 only, v1, v2, v1 (manifest composition.test_set,
    2026-12-03); then a seeded order over the occurrences. A non-parametrizable item: v1 three
    times. Returns (variants per configuration, the parametrizable items filled by repetition), or
    (None, problems) when an item has no v1 in the catalog."""
    occ = collections.defaultdict(list)
    for k, c in enumerate(configs):
        for i in c:
            occ[i].append(k)
    out = [dict() for _ in configs]
    filled, problems = [], []
    for i in sorted(occ):
        have = catalog["items"][i]["variants"]
        if "v1" not in have:
            problems.append(f"{i}: v1 not in the catalog")
            continue
        if items[i].get("parametrizable"):
            avail = [v for v in ("v1", "v2", "v3") if v in have]
            base = [avail[n % len(avail)] for n in range(OCCURRENCES)]
            if len(avail) < OCCURRENCES:
                filled.append(f"{i}: {', '.join(avail)} in the catalog, occurrences {', '.join(base)}")
            vs = rng.shuffle(base)
        else:
            vs = ["v1"] * OCCURRENCES
        for k, v in zip(occ[i], vs):
            out[k][i] = v
    if problems:
        return None, problems
    return out, filled


def pilot_status(path):
    """Last row per pilot configuration: "accepted" only with exit 0, the USG check accepted and the
    evidence check without failures; otherwise the row's own fields, to show in the refusal."""
    last = {}
    if os.path.exists(path):
        for row in open(path, encoding="utf-8").read().splitlines()[1:]:
            f = row.split("\t")
            if len(f) >= 6:
                ok = f[3] == "0" and ": accepted (" in f[4] and f[5].endswith(" 0 failure(s)")
                last[f[0]] = "accepted" if ok else f"exit {f[3]}; {f[4]}; {f[5]}"
    return last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--freeze", help="FREEZE.sha256: the seed is the first 8 hex digits of its sha256")
    g.add_argument("--dummy-seed", help="trial only: any string; the output says it is not the real set")
    ap.add_argument("--out", default=os.path.join(ROOT, "configs"))
    ap.add_argument("--no-build", action="store_true", help="write test-set.yml only, no A-TCnn.yml")
    ap.add_argument("--allow-missing-variants", action="store_true",
                    help="no effect since 1.1.0 (missing variants are filled by repetition)")
    ap.add_argument("--no-pilot-check", action="store_true", help="trial only")
    a = ap.parse_args(argv)

    trial = bool(a.dummy_seed)
    if not trial and (a.allow_missing_variants or a.no_pilot_check):
        print("refused: --allow-missing-variants and --no-pilot-check are for a trial on a dummy seed only")
        return 2
    if trial:
        seed, seed_source = a.dummy_seed, "dummy (trial, not the test set)"
    else:
        m = re.search(r"\b[0-9a-f]{64}\b", open(a.freeze, encoding="utf-8").read())
        if not m:
            print(f"refused: no sha256 in {a.freeze}")
            return 1
        seed, seed_source = m.group(0)[:8], f"{os.path.relpath(a.freeze, REPO)} characters 1-8"

    man = yaml.safe_load(open(MANIFEST, encoding="utf-8"))
    catalog = yaml.safe_load(open(CATALOG, encoding="utf-8"))
    items = {i["id"]: i for i in man["items"] if i["split"] == "test" and i.get("status") != "rejected"}
    if len(items) * OCCURRENCES != N_CONFIGS * PER_CONFIG:
        print(f"refused: {len(items)} test items x {OCCURRENCES} != {N_CONFIGS} x {PER_CONFIG}")
        return 1

    configs, attempts, rng = solve(items, seed)
    if configs is None:
        print(f"no set satisfies every rule after {attempts} attempts; the generator does not relax a rule")
        return 1
    variants, filled = assign_variants(configs, items, catalog, rng)
    if variants is None:
        print("refused:\n  " + "\n  ".join(filled))
        return 1

    if not a.no_pilot_check:
        status, bad = pilot_status(SUMMARY), []
        for v in variants:
            for i, vid in v.items():
                cid = f"P-{i}" if vid == "v1" else f"P-{i}-{vid}"
                if status.get(cid) != "accepted":
                    bad.append(f"{i} {vid} ({cid}): {status.get(cid, 'no pilot run')}")
        if bad:
            print("refused: variants without an accepted pilot run:\n  " + "\n  ".join(sorted(set(bad))))
            return 1

    os.makedirs(a.out, exist_ok=True)
    existing = [f for f in os.listdir(a.out) if f.startswith(CONFIG_PREFIX)]
    if existing and not trial:
        print(f"refused: {len(existing)} {CONFIG_PREFIX}*.yml already in {a.out}; a regeneration is an amendment")
        return 1

    set_doc = {
        "generator": f"compose_test_set.py {VERSION}",
        "generator_sha256": sha256_file(os.path.abspath(__file__)),
        "manifest_sha256": sha256_file(MANIFEST),
        "catalog_sha256": sha256_file(CATALOG),
        "seed_source": seed_source, "seed": seed, "attempt": attempts,
        "trial": trial, "filled_by_repetition": filled,
        "configs": [],
    }
    for k, (c, v) in enumerate(zip(configs, variants), 1):
        cid = f"{CONFIG_PREFIX}{k:02d}"
        cseed = int(hashlib.sha256(f"{seed}|{cid}".encode()).hexdigest()[:8], 16)
        set_doc["configs"].append({"id": cid, "seed": cseed,
                                   "items": [{"id": i, "variant": v[i], "stratum": items[i]["stratum"]} for i in c]})
    path = os.path.join(a.out, "test-set.yml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# generated by compose_test_set.py - do not edit; a regeneration is a documented amendment\n")
        yaml.safe_dump(set_doc, f, sort_keys=False, allow_unicode=True)
    print(f"{path}: {len(configs)} configurations, seed {seed} ({seed_source}), attempt {attempts}"
          + (f", {len(filled)} item(s) filled by repetition: " + "; ".join(filled) if filled else ""))

    if not a.no_build:
        for c in set_doc["configs"]:
            cmd = [sys.executable, os.path.join(HERE, "build_config.py"), "--config-id", c["id"],
                   "--items", ",".join(x["id"] for x in c["items"]), "--seed", str(c["seed"]), "--out-dir", a.out]
            for x in c["items"]:
                cmd += ["--variant", f"{x['id']}={x['variant']}"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"build_config.py failed on {c['id']}:\n{r.stdout}{r.stderr}")
                return 1
        print(f"built {len(set_doc['configs'])} configuration(s) with build_config.py (composition check on)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
