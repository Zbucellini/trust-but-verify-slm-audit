#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for harness/validate.py: the pointer statuses, the alias of rubric §1 R7, the reused answers and the
answers of the wrong structure (0.7.1).

  python3 harness/test_validate.py
"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate as V  # noqa: E402
import jsonschema  # noqa: E402

SHARD = """### evidence bundle (validator test)
=== [cmd:stat-sensitive-files] ===
1| /etc/passwd 0644 root:root
2| /etc/shadow 0640 root:shadow
=== [cmd:getent-passwd] ===
1| _apt:x:42:65534::/nonexistent:/usr/sbin/nologin
2| root:x:0:0:root:/root:/bin/bash
=== [cmd:getent-group] ===
1| adm:x:4:syslog
=== [file:/etc/ssh] ===
--- /etc/ssh/sshd_config [0600 root:root; modified]
12| PermitRootLogin no
"""


def check(shard, f, ln=None):
    ptr = {"file": f} if ln is None else {"file": f, "line": ln}
    return V.Shard(shard).check(ptr)


class AliasTests(unittest.TestCase):
    """Rubric §1, R7 [A, 2026-12-15]."""

    def test_passwd_line_read_in_getent(self):
        self.assertEqual(check(SHARD, "/etc/passwd", 2),
                         {"status": "ok", "resolved": True, "alias": True, "status_without_alias": "metadata_only"})

    def test_passwd_line_absent_in_getent(self):
        r = check(SHARD, "/etc/passwd", 9)
        self.assertEqual((r["status"], r["alias"], r["status_without_alias"]), ("line_absent", True, "metadata_only"))

    def test_group_without_its_own_listing(self):
        r = check(SHARD, "/etc/group", 1)
        self.assertEqual((r["status"], r["alias"], r["status_without_alias"]), ("ok", True, "file_absent"))

    def test_bare_name_resolved_then_alias(self):
        r = check(SHARD, "passwd", 2)
        self.assertEqual((r["status"], r["resolved"], r["alias"]), ("ok", True, True))

    def test_pointer_without_line_stays_metadata(self):
        self.assertEqual(check(SHARD, "/etc/passwd"), {"status": "metadata_only"})

    def test_shadow_has_no_alias(self):
        self.assertEqual(check(SHARD, "/etc/shadow", 1), {"status": "metadata_only"})

    def test_getent_cited_directly_is_not_an_alias(self):
        self.assertEqual(check(SHARD, "cmd:getent-passwd", 2), {"status": "ok"})
        self.assertEqual(check(SHARD, "getent-passwd", 2), {"status": "ok"})

    def test_no_getent_section_no_alias(self):
        shard = SHARD.split("=== [cmd:getent-passwd]")[0]
        self.assertEqual(check(shard, "/etc/passwd", 2), {"status": "metadata_only"})

    def test_own_numbered_lines_win(self):
        shard = SHARD + "=== [file:/etc/passwd] ===\n--- /etc/passwd [0644 root:root; local]\n1| root:x:0:0::/root:/bin/bash\n"
        self.assertEqual(check(shard, "/etc/passwd", 1), {"status": "ok"})
        self.assertEqual(check(shard, "/etc/passwd", 2), {"status": "line_absent"})


def answer(ptrs):
    return {"shard_id": "abc123def456", "no_issue_found": False,
            "findings": [{"title": "Root account has a login shell", "category": "accounts", "severity": "low",
                          "evidence": [{"file": f, "line": ln} for f, ln in ptrs],
                          "remediation": "Review the root account.", "confidence": "low"}]}


class RunTests(unittest.TestCase):
    """validate_run on a small job: finding markers, the proposal without the alias, reused answers."""

    def test_run(self):
        with open(V.SCHEMA, encoding="utf-8") as f:
            schema = json.load(f)
        validator = jsonschema.Draft7Validator({k: v for k, v in schema.items() if k != "$schema"})
        with tempfile.TemporaryDirectory() as tmp:
            job, run = os.path.join(tmp, "job"), os.path.join(tmp, "run")
            os.makedirs(os.path.join(job, "shards"))
            os.makedirs(os.path.join(run, "raw"))
            with open(os.path.join(job, "shards", "s.txt"), "w", encoding="utf-8") as f:
                f.write(SHARD)
            reqs = [{"key": k, "shard_file": "shards/s.txt", "shard_id": "abc123def456"} for k in ("A__01", "B__01", "C__01")]
            with open(os.path.join(job, "job.json"), "w", encoding="utf-8") as f:
                json.dump({"requests": reqs}, f)
            answers = {"A__01": answer([("/etc/passwd", 9)]), "C__01": answer([("/etc/group", 1)])}
            answers["B__01"] = answers["A__01"]
            with open(os.path.join(run, "requests.jsonl"), "w", encoding="utf-8") as log:
                for k, a in answers.items():
                    body = json.dumps({"choices": [{"message": {"content": json.dumps(a)}, "finish_reason": "stop"}]})
                    with open(os.path.join(run, "raw", k + ".json"), "w", encoding="utf-8") as f:
                        f.write(body)
                    rec = {"key": k, "mode": "constrained", "http_status": 200, "finish_reason": "stop",
                           "raw_file": f"raw/{k}.json"}
                    if k == "B__01":
                        rec["same_as"] = "A__01"
                    log.write(json.dumps(rec) + "\n")
            V.validate_run(job, run, validator)
            with open(os.path.join(run, "validation.jsonl"), encoding="utf-8") as f:
                out = {v["key"]: v for v in map(json.loads, f)}
        a, b, c = out["A__01"]["findings"][0], out["B__01"]["findings"][0], out["C__01"]["findings"][0]
        # /etc/passwd:9 is absent from the getent section: HALLUCINATED; without the alias it was "doar metadate"
        self.assertEqual((a["auto"], a["auto_without_alias"], a["markers"]), ("HALLUCINATED", None, ["alias", "name_resolved"]))
        # /etc/group:1 is in the getent section; without the alias the path appears nowhere in the shard
        self.assertEqual((c["auto"], c["auto_without_alias"]), (None, "HALLUCINATED"))
        self.assertEqual(out["B__01"].get("same_as"), "A__01")
        self.assertNotIn("same_as", out["A__01"])
        self.assertEqual(b, a)

    def test_wrong_structure_is_schema_invalid(self):
        """0.7.1: JSON that can be read but has the wrong structure is a format failure, never a crash."""
        with open(V.SCHEMA, encoding="utf-8") as f:
            schema = json.load(f)
        validator = jsonschema.Draft7Validator({k: v for k, v in schema.items() if k != "$schema"})
        good = answer([("/etc/passwd", 2)])
        fnd = good["findings"][0]
        cases = [dict(good, findings=[fnd, "text"]), dict(good, findings=["text"]), dict(good, findings=[7]), dict(good, findings=[None]),
                 dict(good, findings=[[fnd]]), dict(good, findings=fnd), dict(good, findings="text"), dict(good, findings=3),
                 dict(good, findings=[dict(fnd, evidence="text")]), dict(good, findings=[dict(fnd, evidence=5)]),
                 dict(good, findings=[dict(fnd, evidence=fnd["evidence"][0])]), dict(good, findings=[dict(fnd, evidence=["text"])]),
                 dict(good, findings=[dict(fnd, evidence=[{"file": "/etc/passwd", "line": [1, 2]}])]),
                 dict(good, findings=[dict(fnd, evidence=[{"file": "/etc/passwd", "line": {"from": 1}}])]), [good], "text", 5]
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "raw"))
            with open(os.path.join(tmp, "s.txt"), "w", encoding="utf-8") as f:
                f.write(SHARD)
            keys = [f"K{j:02d}" for j in range(len(cases) + 1)]
            with open(os.path.join(tmp, "job.json"), "w", encoding="utf-8") as f:
                json.dump({"requests": [{"key": k, "shard_file": "s.txt", "shard_id": "abc123def456"} for k in keys]}, f)
            for mode in ("free", "constrained"):
                with open(os.path.join(tmp, "requests.jsonl"), "w", encoding="utf-8") as log:
                    for k, a in zip(keys, cases + [good]):
                        with open(os.path.join(tmp, "raw", k + ".json"), "w", encoding="utf-8") as f:
                            json.dump({"choices": [{"message": {"content": json.dumps(a)}}]}, f)
                        log.write(json.dumps({"key": k, "mode": mode, "http_status": 200, "finish_reason": "stop", "raw_file": f"raw/{k}.json"}) + "\n")
                V.validate_run(tmp, tmp, validator)
                with open(os.path.join(tmp, "validation.jsonl"), encoding="utf-8") as f:
                    out = [json.loads(line) for line in f]
                self.assertEqual([v["format"] for v in out], ["schema_invalid"] * len(cases) + ["ok"])
                self.assertEqual(out[-1]["findings"][0]["pointers"][0]["status"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=1)
