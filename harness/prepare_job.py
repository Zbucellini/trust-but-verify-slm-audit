#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - build an inference job for the Pi 5 client (harness spec §1, §4, §5)

  prepare_job.py --job-id ID --configs A-DC01 A-DC02 A-DC03 [--out harness/jobs]

For each configuration: the accepted bundle (ansible/runs/<cfg>/bundle.txt, its sha256 checked
against meta.json), split by shard.py, which writes nothing if the evidence check fails; then
one request per shard, rendered from harness/prompt/. Writes harness/jobs/<ID>/ with job.json,
the shards and the rendered requests. The Pi client (pi_client.py) only sends what is here and
adds the schema constraint (D-H1) or not, by its --mode.

A dev shard byte-identical to a shard of any accepted test bundle (A-C001 and the test pilot
bundles) is left out and listed under "excluded" in job.json: with greedy decoding its answer
would be a test answer, read before labelling.

Test configurations (split: test), from 0.2.0 (spec §9, steps 3 and 4). A job holds dev or test
configurations, never both. A test job is built only after the second freeze:
  - the annotated tag freeze2-classA exists, and the files the job is built from or sent with
    (FROZEN_FOR_TEST_JOB: this script, pi_client.py, shard.py and its rule, the prompt, the schema,
    the test shards, the GGUF hashes, the configurations, the list of test bundles) are as at the tag,
    with nothing untracked under them; the tag, its commit and the paths checked go into job.json
    ("freeze"), which pi_client.py requires before it sends a test request;
  - every file of harness/shards/test/SHARDS.sha256 has its listed hash, and each bundle has the hash
    in ansible/runs/test-bundles.sha256;
  - the shards are split again from the bundles, as for dev, and must equal the frozen ones byte for
    byte (the shard files and shards.json, against SHARDS.sha256);
  - no test shard was sent to the Pi before [A, 2026-12-16, coordinator]: the check is made on the
    requests actually sent, i.e. on shard_sha256 in the requests of every job sent to the Pi, never on
    the files of a job directory. A job counts as sent when harness/results/<job> holds a
    requests.jsonl (results are copied back after every run). A dev job directory also keeps the
    shards it left out (excluded, e.g. the base-system shard f8915dcc of A-DC01): checking files would
    refuse exactly that shard, which is legitimate in test because it was never sent.
Requests with identical messages within one job (one test shard shared by several configurations,
at the same k/n) are kept, one per configuration; the later ones are marked same_as the first and
are not sent: pi_client.py 0.4.0 sends the first and copies its answer (spec §5, greedy decoding).

Exit codes: 0 ok, 1 refused (a configuration failed a check), 2 usage error.
"""
import argparse, datetime, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ansible", "tools"))
import yaml  # noqa: E402

# Configurations tag every string !unsafe (build_config.py); read them as plain strings, as the other tools do.
yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))

VERSION = "0.2.0"
PROMPT_DIR = os.path.join(HERE, "prompt")
SCHEMA = os.path.join(HERE, "schema-raspuns-v0.json")
SHARD_TOOL = os.path.join(HERE, "shard.py")
GGUF_SHA = os.path.join(ROOT, "artifacts", "pi5-inference-20261117", "gguf.sha256")
RUNS = os.path.join(ROOT, "ansible", "runs")
CONFIGS = os.path.join(ROOT, "ansible", "configs")
JOBS = os.path.join(HERE, "jobs")
RESULTS = os.path.join(HERE, "results")
TEST_SHARDS = os.path.join(HERE, "shards", "test")
TEST_BUNDLES = os.path.join(RUNS, "test-bundles.sha256")
FREEZE2_TAG = "freeze2-classA"
# Spec §9 step 3: what a test job is built from or sent with, checked against the second freeze tag.
FROZEN_FOR_TEST_JOB = ("harness/prepare_job.py", "harness/pi_client.py", "harness/shard.py", "harness/shard_rule.yaml",
                       "harness/prompt", "harness/schema-raspuns-v0.json", "harness/shards/test",
                       "artifacts/pi5-inference-20261117/gguf.sha256", "ansible/configs",
                       "ansible/runs/test-bundles.sha256")

# Spec §4 [P]: one neutral name for every configuration, so the name tells none of them apart.
TARGET_ALIAS = "host"
# Protocol §8 [A]: greedy, seed 0, at most 2,048 generated tokens, no prompt cache.
GENERATION = {"temperature": 0, "seed": 0, "max_tokens": 2048, "cache_prompt": False, "stream": False}
# Keys left out of the schema shown in the prompt (spec §4) and of the schema the server turns
# into a grammar (spec §5: the if/then conditions stay in the harness validation only).
PROMPT_DROP = {"description"}
GRAMMAR_DROP = {"description", "$schema", "$id", "title", "allOf"}
SHARD_ID_HEX = 12  # [P] shard id = first 12 hex characters of the shard's sha256: opaque, says nothing about the configuration
# Manifest max_input_tokens_per_request (= n_ctx 8192 - 2048 generated). The system and user messages,
# counted with every pinned tokenizer, must leave this much room for the chat template's own tokens.
MAX_INPUT_TOKENS = 6144
TEMPLATE_ROOM = 64


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def strip_keys(node, drop, in_properties=False):
    """Drops schema keywords in `drop`; keys of a `properties` map are property names and stay."""
    if isinstance(node, dict):
        return {k: strip_keys(v, drop, k == "properties" and not in_properties)
                for k, v in node.items() if in_properties or k not in drop}
    if isinstance(node, list):
        return [strip_keys(v, drop) for v in node]
    return node


def read_template(name):
    with open(os.path.join(PROMPT_DIR, name), encoding="utf-8") as f:
        return f.read().rstrip("\n")


def render(template, values):
    out = template
    for key, val in values.items():
        out = out.replace("{" + key + "}", val)
    return out


def git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "safe.directory=*", *args], capture_output=True, text=True)


def freeze_state(root=ROOT, tag=FREEZE2_TAG, paths=FROZEN_FOR_TEST_JOB):
    """(record for job.json, problems): the annotated tag exists and `paths` are as at the tag, nothing untracked."""
    t = git(root, "cat-file", "-t", f"refs/tags/{tag}")
    if t.returncode != 0 or t.stdout.strip() != "tag":
        return None, [f"no annotated tag {tag}: the second freeze is not made (spec §9)"]
    commit = git(root, "rev-parse", f"refs/tags/{tag}^{{commit}}").stdout.strip()
    tag_object = git(root, "rev-parse", f"refs/tags/{tag}").stdout.strip()
    problems = []
    d = git(root, "diff", "--name-only", f"refs/tags/{tag}", "--", *paths)
    u = git(root, "ls-files", "--others", "--exclude-standard", "--", *paths)
    if d.returncode or u.returncode:
        problems.append(f"git could not compare the files with {tag}: {(d.stderr or u.stderr).strip()}")
    changed, untracked = d.stdout.split(), u.stdout.split()
    if changed:
        problems.append(f"{len(changed)} file(s) differ from {tag}: {', '.join(changed[:5])}")
    if untracked:
        problems.append(f"{len(untracked)} untracked file(s) under the frozen paths: {', '.join(untracked[:5])}")
    if problems:
        return None, problems
    return {"tag": tag, "tag_object": tag_object, "commit": commit, "paths_checked": list(paths)}, []


def read_sha_list(path):
    """{relative path: sha256} from a sha256sum list."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                digest, name = line.rstrip("\n").split(None, 1)
                out[name.lstrip("*").strip()] = digest
    return out


def sent_requests(jobs_dir=JOBS, results_dir=RESULTS):
    """({shard sha256: [(job, request key)]}, jobs counted as sent, jobs not sent, problems), from the requests
    of every job sent to the Pi (coordinator, 2026-12-16): only job.json "requests", never the shard files of a
    job directory, which keep the shards left out too. Sent: harness/results/<job> holds a requests.jsonl."""
    sent, counted, problems = {}, [], []
    for jid in sorted(os.listdir(results_dir)) if os.path.isdir(results_dir) else []:
        jdir = os.path.join(results_dir, jid)
        if not os.path.isdir(jdir) or not any("requests.jsonl" in fs for _, _, fs in os.walk(jdir)):
            continue
        jpath = os.path.join(jobs_dir, jid, "job.json")
        if not os.path.exists(jpath):
            problems.append(f"{jid} has results but no job.json in {jobs_dir}")
            continue
        with open(jpath, encoding="utf-8") as f:
            for r in json.load(f)["requests"]:
                sent.setdefault(r["shard_sha256"], []).append((jid, r["key"]))
        counted.append(jid)
    not_sent = [j for j in sorted(os.listdir(jobs_dir)) if j not in counted
                and os.path.exists(os.path.join(jobs_dir, j, "job.json"))] if os.path.isdir(jobs_dir) else []
    return sent, counted, not_sent, problems


def overlap(planned, sent):
    """The planned (config, k, n, shard sha256) whose shard was in a request sent to the Pi."""
    return [(c, k, n, sha, sent[sha]) for c, k, n, sha in planned if sha in sent]


def mark_same_as(requests):
    """Marks every request whose messages equal an earlier one's: same_as the first; returns how many."""
    first, n = {}, 0
    for r in requests:
        key = first.setdefault(r["messages_sha256"], r["key"])
        if key != r["key"]:
            r["same_as"] = key
            n += 1
    return n


def gguf_table():
    """Q4_K_M files of the three models, as hashed on the Pi (protocol §4)."""
    models = {}
    for line in open(GGUF_SHA, encoding="utf-8"):
        digest, path = line.split()
        name = os.path.basename(path)
        if name.endswith("-Q4_K_M.gguf"):
            models[name[: -len("-Q4_K_M.gguf")]] = {"gguf": name, "sha256": digest}
    return models


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--configs", nargs="+", required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "jobs"))
    a = ap.parse_args(argv)

    job_dir = os.path.join(a.out, a.job_id)
    if os.path.exists(job_dir):
        print(f"refused: {job_dir} exists; a job is never rebuilt in place, use a new --job-id")
        return 2

    system_t, user_t = read_template("system.txt"), read_template("user.txt")
    schema = json.load(open(SCHEMA, encoding="utf-8"))
    schema_prompt = json.dumps(strip_keys(schema, PROMPT_DROP), ensure_ascii=False, separators=(",", ":"))
    schema_grammar = strip_keys(schema, GRAMMAR_DROP)
    system = render(system_t, {"schema_json": schema_prompt})

    # Checks before anything is written.
    plan, splits = [], set()
    for cfg_id in a.configs:
        cfg_path = os.path.join(CONFIGS, f"{cfg_id}.yml")
        run_dir = os.path.join(RUNS, cfg_id)
        if not os.path.exists(cfg_path):
            print(f"refused: {cfg_id}: no {os.path.relpath(cfg_path, ROOT)}")
            return 1
        cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
        if cfg.get("split") not in ("dev", "test"):
            print(f"refused: {cfg_id} has split '{cfg.get('split')}'")
            return 1
        splits.add(cfg["split"])
        bundle = os.path.join(run_dir, "bundle.txt")
        meta = os.path.join(run_dir, "meta.json")
        if not (os.path.exists(bundle) and os.path.exists(meta)):
            print(f"refused: {cfg_id}: no accepted run in {os.path.relpath(run_dir, ROOT)} (bundle.txt, meta.json)")
            return 1
        if sha256_file(bundle) != json.load(open(meta, encoding="utf-8"))["bundle_sha256"]:
            print(f"refused: {cfg_id}: bundle.txt does not match meta.json")
            return 1
        plan.append((cfg_id, cfg, bundle))
    if len(splits) > 1:
        print("refused: a job holds dev or test configurations, not both")
        return 1
    test = splits == {"test"}

    freeze, frozen = None, {}
    if test:
        # A-C001 counts as test too (D-H7). Spec §9: test configurations only after the second freeze.
        freeze, problems = freeze_state()
        if problems:
            print("refused: test configurations need the second freeze (spec §9):\n  - " + "\n  - ".join(problems))
            return 1
        frozen = read_sha_list(os.path.join(TEST_SHARDS, "SHARDS.sha256"))
        bad = [n for n, d in frozen.items() if not os.path.exists(os.path.join(TEST_SHARDS, n))
               or sha256_file(os.path.join(TEST_SHARDS, n)) != d]
        if bad:
            print(f"refused: {len(bad)} frozen test shard file(s) differ from SHARDS.sha256: {', '.join(bad[:5])}")
            return 1
        bundles = {n.split("/")[0]: d for n, d in read_sha_list(TEST_BUNDLES).items()}
        for cfg_id, _cfg, bundle in plan:
            if bundles.get(cfg_id) != sha256_file(bundle):
                print(f"refused: {cfg_id}: bundle.txt is not the one in {os.path.relpath(TEST_BUNDLES, ROOT)}")
                return 1
            if not any(n.startswith(cfg_id + "/") for n in frozen):
                print(f"refused: {cfg_id} has no frozen shards in {os.path.relpath(TEST_SHARDS, ROOT)}")
                return 1
        # Coordinator 2026-12-16: on the requests sent to the Pi, never on the files of the job directories.
        sent, counted, not_sent, problems = sent_requests()
        if problems:
            print("refused:\n  - " + "\n  - ".join(problems))
            return 1
        planned = []
        for cfg_id, _cfg, _b in plan:
            with open(os.path.join(TEST_SHARDS, cfg_id, "shards.json"), encoding="utf-8") as f:
                planned += [(cfg_id, s["k"], s["n"], s["sha256"]) for s in json.load(f)["shards"]]
        hits = overlap(planned, sent)
        print(f"checked against the requests of {len(counted)} job(s) sent to the Pi ({', '.join(counted) or 'none'}); "
              f"not sent, not counted: {', '.join(not_sent) or 'none'}")
        if hits:
            for c, k, n, sha, where in hits:
                print(f"  {c} shard {k}/{n} ({sha[:12]}…) was sent in {', '.join(f'{j} {key}' for j, key in where[:3])}")
            print(f"refused: {len(hits)} test shard(s) already sent to the Pi; their answers would be read before labelling")
            return 1
        freeze["sent_jobs_checked"], freeze["not_sent"] = counted, not_sent
        freeze["shards_sha256_list"] = sha256_file(os.path.join(TEST_SHARDS, "SHARDS.sha256"))

    sys.path.insert(0, HERE)
    import shard as shard_tool  # same pinned tokenizers as the split
    count = shard_tool.TokenCounter(shard_tool.load_rule(os.path.join(HERE, "shard_rule.yaml")),
                                    os.path.join(HERE, ".tokenizers"))

    # A dev shard byte-identical to a shard of a test bundle is test data: with greedy decoding its
    # answer is the test answer (the same reason there is no clean dev configuration, spec §9). Such
    # shards are left out of the job. Compared by sha256 only, against every accepted test bundle.
    rule = shard_tool.load_rule(os.path.join(HERE, "shard_rule.yaml"))
    test_shards = {}
    for name in sorted(os.listdir(CONFIGS)) if not test else []:
        tid = name[:-4]
        tb = os.path.join(RUNS, tid, "bundle.txt")
        if not name.endswith(".yml") or not os.path.exists(tb):
            continue
        tcfg = yaml.safe_load(open(os.path.join(CONFIGS, name), encoding="utf-8"))
        if tcfg.get("split") != "test":
            continue
        for s in shard_tool.plan(open(tb, encoding="utf-8").read(), rule, count, rule["evidence_cap_tokens"]):
            test_shards.setdefault(sha256_bytes(s["text"].encode("utf-8")), []).append(tid)
    if not test:
        print(f"compared against {len({t for v in test_shards.values() for t in v})} test bundle(s), "
              f"{len(test_shards)} distinct test shard(s)")

    os.makedirs(os.path.join(job_dir, "requests"))
    requests, shard_meta, excluded = [], {}, []
    for cfg_id, cfg, bundle in plan:
        sdir = os.path.join(job_dir, "shards", cfg_id)
        r = subprocess.run([sys.executable, SHARD_TOOL, "split", "--bundle", bundle,
                            "--config", os.path.join(CONFIGS, f"{cfg_id}.yml"), "--out", sdir],
                           capture_output=True, text=True)
        print(r.stdout.rstrip())
        if r.returncode != 0:
            print(r.stderr.rstrip())
            print(f"refused: shard.py failed on {cfg_id}; job left incomplete in {job_dir}, delete it")
            return 1
        sm = json.load(open(os.path.join(sdir, "shards.json"), encoding="utf-8"))
        shard_meta[cfg_id] = {"bundle_sha256": sm["bundle_sha256"], "rule_sha256": sm["rule_sha256"],
                              "cap": sm["cap"], "cap_override": sm["cap_override"], "n": len(sm["shards"])}
        if sm["cap_override"]:
            print(f"refused: {cfg_id} split with a cap override")
            return 1
        if test:
            # spec §9 step 3: a split made again must give the frozen shards byte for byte
            got = {f"{cfg_id}/{n}": sha256_file(os.path.join(sdir, n)) for n in sorted(os.listdir(sdir))}
            want = {n: d for n, d in frozen.items() if n.startswith(cfg_id + "/")}
            if got != want:
                diff = sorted(set(got.items()) ^ set(want.items()))
                print(f"refused: {cfg_id}: the split differs from the frozen shards ({', '.join(sorted({n for n, _ in diff}))}); "
                      f"job left incomplete in {job_dir}, delete it")
                return 1
        for s in sm["shards"]:
            if s["sha256"] in test_shards:
                excluded.append({"config": cfg_id, "k": s["k"], "n": s["n"], "shard_sha256": s["sha256"],
                                 "reason": "identical to a test shard",
                                 "test_bundles": test_shards[s["sha256"]]})
                print(f"left out: {cfg_id} shard {s['k']}/{s['n']}, identical to a shard of "
                      f"{len(test_shards[s['sha256']])} test bundle(s), {', '.join(test_shards[s['sha256']][:3])}…")
                continue
            text = open(os.path.join(sdir, s["file"]), encoding="utf-8").read().rstrip("\n")
            shard_id = s["sha256"][:SHARD_ID_HEX]
            user = render(user_t, {"target_alias": TARGET_ALIAS, "shard_id": shard_id, "k": str(s["k"]),
                                   "n": str(s["n"]), "shard_content": text})
            body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            key = f"{cfg_id}__{s['k']:02d}"
            sys_t, usr_t = count.per_model(system), count.per_model(user)
            input_tokens = {m: sys_t[m] + usr_t[m] for m in sys_t}
            if max(input_tokens.values()) > MAX_INPUT_TOKENS - TEMPLATE_ROOM:
                print(f"refused: {key} has {max(input_tokens.values())} input tokens, over "
                      f"{MAX_INPUT_TOKENS} - {TEMPLATE_ROOM}; job left incomplete in {job_dir}, delete it")
                return 1
            data = json.dumps(body, ensure_ascii=False, indent=1).encode("utf-8")
            with open(os.path.join(job_dir, "requests", f"{key}.json"), "wb") as f:
                f.write(data)
            requests.append({"key": key, "config": cfg_id, "split": cfg["split"], "k": s["k"], "n": s["n"],
                             "shard_id": shard_id, "shard_file": f"shards/{cfg_id}/{s['file']}",
                             "shard_sha256": s["sha256"], "shard_tokens": s["tokens"],
                             "input_tokens": input_tokens,
                             "request_file": f"requests/{key}.json", "messages_sha256": sha256_bytes(data)})

    same = mark_same_as(requests)
    if same:
        print(f"{same} request(s) identical to an earlier one of the job: marked same_as, sent once (pi_client.py 0.4.0)")
    rule_hashes = {m["rule_sha256"] for m in shard_meta.values()}
    job = {
        "job_id": a.job_id,
        "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "prepare_job": VERSION,
        "splits": sorted({r["split"] for r in requests}),
        "prompt": {"system_sha256": sha256_file(os.path.join(PROMPT_DIR, "system.txt")),
                   "user_sha256": sha256_file(os.path.join(PROMPT_DIR, "user.txt")),
                   "rendered_system_sha256": sha256_bytes(system.encode("utf-8")),
                   "target_alias": TARGET_ALIAS, "shard_id_hex": SHARD_ID_HEX},
        "schema": {"file_sha256": sha256_file(SCHEMA),
                   "prompt_dropped": sorted(PROMPT_DROP), "grammar_dropped": sorted(GRAMMAR_DROP),
                   "grammar_schema": schema_grammar},
        "generation": GENERATION,
        "shard_rule_sha256": sorted(rule_hashes),
        "configs": shard_meta,
        "models": gguf_table(),
        "excluded": excluded,
        "requests": requests,
    }
    if freeze:
        job["freeze"] = freeze
    with open(os.path.join(job_dir, "job.json"), "w", encoding="utf-8") as f:
        json.dump(job, f, indent=2, ensure_ascii=False)
    print(f"job {a.job_id}: {len(requests)} request(s) from {len(plan)} configuration(s), "
          f"{len(requests) - same} to send, in {job_dir}")
    print(f"job.json sha256 {sha256_file(os.path.join(job_dir, 'job.json'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
