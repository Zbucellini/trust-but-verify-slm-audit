#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for harness/shard.py on a synthetic bundle, with characters as the token count.

  python3 harness/test_shard.py
"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shard  # noqa: E402

HEADER = "### evidence bundle (collector test)\n"


def section(name, files):
    out = f"=== [{name}] ===\n"
    for path, lines in files:
        if path:
            out += f"--- {path} [0644 root:root; local]\n"
        out += "".join(f"{i}| {ln}\n" for i, ln in enumerate(lines, 1))
    return out


BUNDLE = HEADER + "".join([
    section("file:/etc/a", [("/etc/a/x.conf", ["alpha on", "beta 1"])]),
    section("file:/etc/b", [("/etc/b/y.conf", ["gamma " + "g" * 60])]),
    section("file:/etc/c", [("/etc/c/one.conf", ["delta " + "d" * 30]),
                            ("/etc/c/two.conf", [f"eps {i}" for i in range(1, 12)] + ["zeta 7"])]),
    section("cmd:runtime", [(None, ["gamma = 1", "theta = 2"])]),
    section("cmd:ref", [(None, ["/etc/a/x.conf writable"])]),
])

RULE = {"version": 1, "evidence_cap_tokens": 0, "tokenizers": [],
        "replicate_in_every_shard": ["cmd:ref"], "keep_together": []}
SIZE = {n: len(t) for n, t in shard.split_sections(BUNDLE)[1]}
FIXED = len(HEADER) + SIZE["cmd:ref"]
# room for file:/etc/b with cmd:runtime, but not for file:/etc/a with file:/etc/b, nor for file:/etc/c
CAP = FIXED + SIZE["file:/etc/b"] + SIZE["cmd:runtime"] + 2


def count(text):
    return len(text)


def item(iid, *evidence):
    return {"id": iid, "evidence": [{"file": f, "match": m} for f, m in evidence]}


class ShardTests(unittest.TestCase):
    def shards(self, cap=CAP, **rule):
        return shard.plan(BUNDLE, dict(RULE, **rule), count, cap)

    def test_fixture(self):
        room = CAP - FIXED
        self.assertGreater(SIZE["file:/etc/a"] + SIZE["file:/etc/b"], room)
        self.assertGreater(SIZE["file:/etc/c"], room)

    def test_replicated_in_every_shard_and_cap(self):
        out = self.shards()
        self.assertGreater(len(out), 2)
        for s in out:
            self.assertIn("cmd:ref", s["sections"])
            self.assertTrue(s["text"].startswith(HEADER))
            self.assertLessEqual(count(s["text"]), CAP)

    def test_every_content_line_once_except_replicated(self):
        def content(text):
            return [ln for ln in text.splitlines() if ln and ln[0].isdigit() and "writable" not in ln]
        out = self.shards()
        self.assertEqual(sorted(ln for s in out for ln in content(s["text"])), sorted(content(BUNDLE)))

    def test_sections_keep_bundle_order(self):
        names = list(SIZE)
        for s in self.shards():
            self.assertEqual(s["sections"], sorted(s["sections"], key=names.index))

    def test_replicated_evidence_joins_any_shard(self):
        out = self.shards()
        res = shard.check_evidence([item("X", ("/etc/a/x.conf", "alpha on"), ("cmd:ref", "x.conf writable"))],
                                   [s["text"] for s in out])
        self.assertEqual(res[0][1][0], "ok")

    def test_split_detected_then_fixed_by_keep_together(self):
        it = item("Y", ("/etc/b/y.conf", "gamma g"), ("cmd:runtime", "gamma = 1"))
        out = self.shards()
        self.assertEqual(shard.check_evidence([it], [s["text"] for s in out])[0][1][0], "SPLIT")
        out = self.shards(keep_together=[["file:/etc/b", "cmd:runtime"]])
        self.assertEqual(shard.check_evidence([it], [s["text"] for s in out])[0][1][0], "ok")

    def test_missing_evidence_reported(self):
        out = self.shards()
        res = shard.check_evidence([item("Z", ("/etc/a/x.conf", "no such line"))], [s["text"] for s in out])
        self.assertEqual(res[0][1][0], "MISSING")

    def test_structural_check(self):
        out = self.shards()
        res = shard.check_structural([{"id": "S", "observable_via": ["file:/etc/b", "cmd:runtime"]},
                                      {"id": "T", "observable_via": ["file:/etc/a", "cmd:ref"]}],
                                     [s["sections"] for s in out])
        self.assertEqual([r[1][0] for r in res], ["SPLIT", "ok"])

    def test_large_section_cut_at_file_boundaries(self):
        out = self.shards()
        self.assertEqual(len([s for s in out if "file:/etc/c" in s["sections"]]), 2)
        res = shard.check_evidence([item("C1", ("/etc/c/one.conf", "delta")),
                                    item("C2", ("/etc/c/two.conf", "zeta 7"))], [s["text"] for s in out])
        self.assertEqual([r[1][0] for r in res], ["ok", "ok"])

    def test_large_file_cut_at_line_boundaries(self):
        sec = dict(shard.split_sections(BUNDLE)[1])["file:/etc/c"]
        pieces = shard.cut_section("file:/etc/c", sec, 120, count)
        self.assertGreater(len(pieces), 2)
        self.assertTrue(all(p.startswith("=== [file:/etc/c] ===\n") and len(p) <= 120 for _, p in pieces))
        self.assertTrue(any("--- /etc/c/two.conf [0644 root:root; local] (lines 1-" in p for _, p in pieces))
        lines = [ln for _, p in pieces for ln in p.splitlines() if ln[0].isdigit()]
        self.assertEqual(lines, [ln for ln in sec.splitlines() if ln[0].isdigit()])

    def test_rule_errors(self):
        with self.assertRaises(shard.RuleError):
            self.shards(replicate_in_every_shard=["cmd:absent"])
        with self.assertRaises(shard.RuleError):
            self.shards(cap=FIXED)  # the replicated section and the header fill the shard
        with self.assertRaises(shard.RuleError):
            self.shards(keep_together=[["file:/etc/b", "file:/etc/c"]])  # group larger than a shard

    def test_deterministic(self):
        self.assertEqual(self.shards(), self.shards())


if __name__ == "__main__":
    unittest.main(verbosity=1)
