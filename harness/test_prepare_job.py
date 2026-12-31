#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the test job of harness/prepare_job.py (spec §9) and the reused answers of harness/pi_client.py.

  python3 harness/test_prepare_job.py

The check against the shards already sent to the Pi (coordinator, 2026-12-16) is made on shard_sha256 in
the requests of the jobs sent, never on the files of a job directory: a request identical to one sent is
refused, a shard left out of a dev job (excluded, its file still in the job directory) passes.
"""
import glob, hashlib, io, json, os, subprocess, sys, tempfile, unittest, warnings
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prepare_job as P  # noqa: E402
import pi_client as C  # noqa: E402

# A-DC01 shard 2/2, the base system only: left out of every dev job, the same content as a shard of
# A-C001, A-TC03, A-TC09 and A-TC24 (testbed-provenance.md, 2026-12-15).
F8915 = "f8915dcc063a5e0e00359f90d09c4a78ec514e38c154084745ae372ec7c28f82"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write_job(jobs, jid, requests, excluded=(), files=()):
    d = os.path.join(jobs, jid)
    os.makedirs(os.path.join(d, "shards", "A-DC01"), exist_ok=True)
    for name, text in files:
        with open(os.path.join(d, "shards", "A-DC01", name), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(d, "job.json"), "w", encoding="utf-8") as f:
        json.dump({"job_id": jid, "requests": [{"key": k, "shard_sha256": s} for k, s in requests],
                   "excluded": [{"config": "A-DC01", "k": 2, "n": 2, "shard_sha256": s} for s in excluded]}, f)


def write_results(results, jid):
    d = os.path.join(results, jid, "Qwen3.5-4B", "constrained")
    os.makedirs(d)
    with open(os.path.join(d, "requests.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"key": "A-DC01__01", "mode": "constrained", "http_status": 200}) + "\n")


class SentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jobs, self.results = os.path.join(self.tmp.name, "jobs"), os.path.join(self.tmp.name, "results")
        os.makedirs(self.jobs)
        os.makedirs(self.results)
        self.sent_text, self.left_text = "=== [cmd:a] ===\n1| sent\n", "=== [cmd:a] ===\n1| base system only\n"
        self.x, self.y = sha(self.sent_text.encode()), sha(self.left_text.encode())
        # a dev job sent to the Pi: shard 1 sent, shard 2 left out, both files in the job directory
        write_job(self.jobs, "dev-a", [("A-DC01__01", self.x)], excluded=[self.y],
                  files=[("shard-01.txt", self.sent_text), ("shard-02.txt", self.left_text)])
        write_results(self.results, "dev-a")

    def tearDown(self):
        self.tmp.cleanup()

    def test_request_identical_to_a_sent_one_is_refused(self):
        sent, counted, not_sent, problems = P.sent_requests(self.jobs, self.results)
        self.assertEqual((counted, not_sent, problems), (["dev-a"], [], []))
        self.assertEqual(P.overlap([("A-TC05", 1, 2, self.x)], sent), [("A-TC05", 1, 2, self.x, [("dev-a", "A-DC01__01")])])

    def test_shard_excluded_from_dev_passes(self):
        sent, _, _, _ = P.sent_requests(self.jobs, self.results)
        # its file is in the job directory, so a check on files would refuse it
        on_disk = set()
        for p in glob.glob(os.path.join(self.jobs, "*", "shards", "*", "*.txt")):
            with open(p, "rb") as f:
                on_disk.add(sha(f.read()))
        self.assertIn(self.y, on_disk)
        self.assertEqual(P.overlap([("A-TC03", 2, 2, self.y)], sent), [])

    def test_job_without_results_is_not_counted(self):
        write_job(self.jobs, "dev-b", [("A-DC01__01", "f" * 64)])
        sent, counted, not_sent, _ = P.sent_requests(self.jobs, self.results)
        self.assertEqual((counted, not_sent), (["dev-a"], ["dev-b"]))
        self.assertEqual(P.overlap([("A-TC05", 1, 2, "f" * 64)], sent), [])

    def test_results_without_a_job_is_a_problem(self):
        write_results(self.results, "lost")
        self.assertEqual(P.sent_requests(self.jobs, self.results)[3], [f"lost has results but no job.json in {self.jobs}"])


class RepoTests(unittest.TestCase):
    """The same check on the jobs of this repository."""

    def test_f8915dcc_was_left_out_in_dev_and_passes(self):
        sent, counted, _, problems = P.sent_requests()
        self.assertEqual(problems, [])
        self.assertEqual(set(counted) & {"dev-it1", "dev-it2", "diag-cap20"}, {"dev-it1", "dev-it2", "diag-cap20"})
        self.assertNotIn(F8915, sent)
        files = []
        for p in glob.glob(os.path.join(P.JOBS, "*", "shards", "*", "*.txt")):
            with open(p, "rb") as f:
                files += [p] if sha(f.read()) == F8915 else []
        self.assertTrue(files, "the excluded shard's file is in the dev job directories")
        self.assertEqual(P.overlap([("A-C001", 2, 2, F8915)], sent), [])

    def test_a_sent_dev_shard_is_refused(self):
        sent = P.sent_requests()[0]
        with open(os.path.join(P.JOBS, "dev-it2", "job.json"), encoding="utf-8") as f:
            first = json.load(f)["requests"][0]
        self.assertEqual(P.overlap([("A-TC01", 1, 2, first["shard_sha256"])], sent)[0][4][0][1], first["key"])

    def test_no_frozen_test_shard_was_sent(self):
        sent, planned = P.sent_requests()[0], []
        for p in sorted(glob.glob(os.path.join(P.TEST_SHARDS, "*", "shards.json"))):
            with open(p, encoding="utf-8") as f:
                planned += [(os.path.basename(os.path.dirname(p)), s["k"], s["n"], s["sha256"]) for s in json.load(f)["shards"]]
        self.assertEqual(len(planned), 102)
        self.assertEqual(P.overlap(planned, sent), [])


class FreezeTests(unittest.TestCase):
    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def test_annotated_tag_and_unchanged_files(self):
        with tempfile.TemporaryDirectory() as self.repo:
            self.git("init", "-q")
            os.makedirs(os.path.join(self.repo, "a"))
            path = os.path.join(self.repo, "a", "f.txt")
            with open(path, "w") as f:
                f.write("frozen\n")
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "c")
            st = lambda: P.freeze_state(self.repo, "freeze2-classA", ("a",))  # noqa: E731
            self.assertIsNone(st()[0])
            self.git("tag", "freeze2-classA")             # lightweight: not a freeze
            self.assertIn("no annotated tag", st()[1][0])
            self.git("tag", "-d", "freeze2-classA")
            self.git("tag", "-a", "-m", "second freeze", "freeze2-classA")
            rec, problems = st()
            self.assertEqual(problems, [])
            head = subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            self.assertEqual((rec["tag"], rec["commit"], rec["paths_checked"]), ("freeze2-classA", head, ["a"]))
            with open(path, "w") as f:
                f.write("changed\n")
            self.assertIn("differ from freeze2-classA: a/f.txt", st()[1][0])
            with open(path, "w") as f:
                f.write("frozen\n")
            with open(os.path.join(self.repo, "a", "new.txt"), "w") as f:
                f.write("x\n")
            self.assertIn("untracked", st()[1][0])


class SameAsTests(unittest.TestCase):
    def test_mark_same_as(self):
        reqs = [{"key": "A__02", "messages_sha256": "m1"}, {"key": "B__01", "messages_sha256": "m2"},
                {"key": "B__02", "messages_sha256": "m1"}, {"key": "C__02", "messages_sha256": "m1"}]
        self.assertEqual(P.mark_same_as(reqs), 2)
        self.assertEqual([r.get("same_as") for r in reqs], [None, None, "A__02", "A__02"])


def have_tokenizers():
    try:
        import tokenizers  # noqa: F401
        return os.path.isdir(os.path.join(HERE, ".tokenizers"))
    except ImportError:
        return False


@unittest.skipUnless(have_tokenizers(), "needs the tokenizers library and harness/.tokenizers")
class TestJobTests(unittest.TestCase):
    """A test job of A-TC26 and A-TC27 (they share shard 3/3), with the freeze check replaced: the split made
    again equals the frozen shards, the shared request is marked same_as, the job carries the freeze."""

    def test_build(self):
        real = P.freeze_state
        P.freeze_state = lambda: ({"tag": "freeze2-classA (test)"}, [])
        try:
            with tempfile.TemporaryDirectory() as out:
                buf = io.StringIO()
                with redirect_stdout(buf), warnings.catch_warnings():
                    warnings.simplefilter("ignore", ResourceWarning)  # prepare_job.py reads small files without closing them
                    rc = P.main(["--job-id", "t", "--configs", "A-TC26", "A-TC27", "--out", out])
                self.assertEqual(rc, 0, buf.getvalue())
                with open(os.path.join(out, "t", "job.json"), encoding="utf-8") as f:
                    job = json.load(f)
                with redirect_stdout(io.StringIO()), warnings.catch_warnings():
                    warnings.simplefilter("ignore", ResourceWarning)
                    mixed = P.main(["--job-id", "u", "--configs", "A-DC01", "A-TC26", "--out", out])
        finally:
            P.freeze_state = real
        self.assertEqual(mixed, 1)
        self.assertEqual(job["splits"], ["test"])
        self.assertEqual(job["freeze"]["tag"], "freeze2-classA (test)")
        self.assertIn("dev-it2", job["freeze"]["sent_jobs_checked"])
        self.assertEqual(len(job["requests"]), 6)
        same = [r for r in job["requests"] if r.get("same_as")]
        self.assertEqual([(r["key"], r["same_as"]) for r in same], [("A-TC27__03", "A-TC26__03")])
        by = {r["key"]: r for r in job["requests"]}
        self.assertEqual(by["A-TC27__03"]["messages_sha256"], by["A-TC26__03"]["messages_sha256"])
        self.assertEqual(job["excluded"], [])


class ReuseTests(unittest.TestCase):
    """pi_client.py: a same_as request is not sent; the first one's answer is copied, without measurements."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run = self.tmp.name
        os.makedirs(os.path.join(self.run, "raw"))
        self.log = os.path.join(self.run, "requests.jsonl")
        self.job = {"requests": [{"key": "A__02", "config": "A", "k": 2, "n": 2},
                                 {"key": "B__02", "config": "B", "k": 2, "n": 2, "same_as": "A__02"}]}

    def tearDown(self):
        self.tmp.cleanup()

    def answered(self, mode, raw_name):
        body = json.dumps({"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]}).encode()
        with open(os.path.join(self.run, "raw", raw_name), "wb") as f:
            f.write(body)
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"key": "A__02", "config": "A", "k": 2, "n": 2, "mode": mode, "http_status": 200,
                                "finish_reason": "stop", "usage": {"completion_tokens": 3}, "wall_s": 12.0,
                                "timings": {"predicted_n": 3}, "request_sha256": "r" * 64,
                                "response_sha256": sha(body), "raw_file": f"raw/{raw_name}"}) + "\n")
        return body

    def records(self):
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def test_nothing_before_the_first_is_answered(self):
        self.assertEqual(C.reuse(self.job, self.run, self.log, "constrained"), 0)

    def test_copied_once(self):
        body = self.answered("constrained", "A__02.json")
        self.assertEqual(C.reuse(self.job, self.run, self.log, "constrained"), 1)
        self.assertEqual(C.reuse(self.job, self.run, self.log, "constrained"), 0)
        rec = self.records()[-1]
        self.assertEqual((rec["key"], rec["config"], rec["same_as"], rec["raw_file"]), ("B__02", "B", "A__02", "raw/B__02.json"))
        self.assertNotIn("wall_s", rec)
        self.assertNotIn("timings", rec)
        with open(os.path.join(self.run, "raw", "B__02.json"), "rb") as f:
            self.assertEqual(f.read(), body)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)  # load_done (0.3.0) reads without closing
            self.assertEqual(("B__02", "constrained"), sorted(C.load_done(self.log))[1])

    def test_both_modes_per_mode(self):
        self.answered("free", "A__02.free.json")
        self.assertEqual(C.reuse(self.job, self.run, self.log, "both"), 1)
        self.assertEqual(self.records()[-1]["raw_file"], "raw/B__02.free.json")
        self.answered("constrained", "A__02.constrained.json")
        self.assertEqual(C.reuse(self.job, self.run, self.log, "both"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
