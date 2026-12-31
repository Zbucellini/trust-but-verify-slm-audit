#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - an unscored diagnostic job derived from a dev job: the cap on findings raised

  diag_cap_job.py --from harness/jobs/dev-it2 --job-id diag-cap20 --cap 20 --max-tokens 2600

Asked by the advisor on 2026-12-03, outside the prompt iterations (spec §4, §5): how many
findings come after position 12 when the cap allows more, and whether any of them concerns a
dev item. Everything stays as in the source job except:
  - findings.maxItems = --cap, in the grammar schema (response_format) and in the schema the
    system message shows (the one "maxItems":12 in it);
  - generation.max_tokens = --max-tokens, so that the extra findings fit: at 89-155 tokens per
    finding in dev-it1, 2048 tokens stop at 13-16 findings. Every request must still fit in
    the 8192-token context of the server (protocol §8) for the models given with --models.
Writes harness/jobs/<job-id>/: job.json (with "diagnostic": what changed and why, the source
job and its sha256), the same shards and the requests with the new system message. Its
results are never labelled or scored.
Exit codes: 0 ok, 1 refused, 2 usage error.
"""
import argparse, copy, datetime, hashlib, json, os, shutil, sys

VERSION = "1.0.0"
N_CTX = 8192
OLD_CAP = '"maxItems":12'


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="src", required=True, help="source job directory")
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--cap", type=int, default=20)
    ap.add_argument("--max-tokens", type=int, default=2600)
    ap.add_argument("--models", nargs="+", default=["Qwen3.5-4B", "Llama-3.2-3B-Instruct"])
    ap.add_argument("--out", default=None, help="default: next to the source job")
    a = ap.parse_args(argv)

    src_job = os.path.join(a.src, "job.json")
    raw = open(src_job, "rb").read()
    job = json.loads(raw)
    out_dir = os.path.join(a.out or os.path.dirname(os.path.abspath(a.src)), a.job_id)
    if os.path.exists(out_dir):
        print(f"refused: {out_dir} exists")
        return 1

    new = copy.deepcopy(job)
    gs = new["schema"]["grammar_schema"]["properties"]["findings"]
    if gs.get("maxItems") != 12:
        print(f"refused: the source grammar schema has findings.maxItems {gs.get('maxItems')}, not 12")
        return 1
    gs["maxItems"] = a.cap
    new["generation"]["max_tokens"] = a.max_tokens

    rendered = set()
    files = {}
    for r in new["requests"]:
        body = json.loads(open(os.path.join(a.src, r["request_file"]), "rb").read())
        sysmsg = body["messages"][0]
        if sysmsg["role"] != "system" or sysmsg["content"].count(OLD_CAP) != 1:
            print(f"refused: {r['key']}: the system message does not show exactly one {OLD_CAP}")
            return 1
        sysmsg["content"] = sysmsg["content"].replace(OLD_CAP, f'"maxItems":{a.cap}')
        rendered.add(sha256_bytes(sysmsg["content"].encode("utf-8")))
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        files[r["request_file"]] = data
        r["messages_sha256"] = sha256_bytes(data)
        for m in a.models:
            n = (r.get("input_tokens") or {}).get(m)
            if n is None:
                print(f"refused: {r['key']}: no input token count for {m}")
                return 1
            if n + a.max_tokens > N_CTX:
                print(f"refused: {r['key']} {m}: {n} input + {a.max_tokens} max_tokens > {N_CTX}")
                return 1
    if len(rendered) != 1:
        print(f"refused: {len(rendered)} different system messages")
        return 1
    new["prompt"]["rendered_system_sha256"] = rendered.pop()
    new["job_id"] = a.job_id
    new["created"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    new["diagnostic"] = {
        "tool": f"diag_cap_job.py {VERSION}",
        "unscored": True,
        "purpose": "findings after position 12 when the cap allows more (advisor, 2026-12-03)",
        "derived_from": job["job_id"], "derived_from_sha256": sha256_bytes(raw),
        "findings_max_items": {"from": 12, "to": a.cap},
        "max_tokens": {"from": job["generation"]["max_tokens"], "to": a.max_tokens},
        "models": a.models,
        "input_tokens_note": "counts copied from the source job; only the digits of the cap changed",
    }

    os.makedirs(os.path.join(out_dir, "requests"))
    shutil.copytree(os.path.join(a.src, "shards"), os.path.join(out_dir, "shards"))
    for rel, data in files.items():
        with open(os.path.join(out_dir, rel), "wb") as f:
            f.write(data)
    with open(os.path.join(out_dir, "job.json"), "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)
        f.write("\n")
    worst = {m: max((r["input_tokens"][m] for r in new["requests"])) for m in a.models}
    print(f"job {a.job_id}: {len(files)} request(s), findings.maxItems {a.cap}, max_tokens {a.max_tokens}; "
          f"largest input + max_tokens: " + ", ".join(f"{m} {n + a.max_tokens}" for m, n in worst.items())
          + f" (context {N_CTX})")
    print(f"job.json sha256 {sha256_bytes(open(os.path.join(out_dir, 'job.json'), 'rb').read())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
