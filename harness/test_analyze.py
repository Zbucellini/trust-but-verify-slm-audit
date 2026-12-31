#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for harness/analyze.py and for the third rater's sample of export_labels.py.

  python3 harness/test_analyze.py

The last test runs export, agree and analyze on the whole test set with simulated answers: the frozen test
shards and the requests of the test job, and findings written here, whose labels are known. It never opens
harness/results. The numbers the scripts must give are counted here apart, from the simulation itself.
"""
import argparse, collections, copy, hashlib, json, os, random, re, subprocess, sys, tempfile, types, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import export_labels as E  # noqa: E402
import validate as V  # noqa: E402
from dev_trial import AGREED, FIELDS, fill  # noqa: E402

MANIFEST, CATALOG = E.load_yaml(E.MANIFEST), E.load_yaml(E.CATALOG)
KL = A.KnownLegitimate(MANIFEST)
BASE_TEXT = """### evidence bundle
=== [cmd:stat-sensitive-files] ===
1| /etc/shadow 0640 root:shadow
=== [cmd:getent-group] ===
1| adm:x:4:syslog
=== [file:/etc/ssh] ===
--- /etc/ssh/sshd_config [0600 root:root; modified]
12| Include /etc/ssh/sshd_config.d/*.conf
--- /etc/ssh/ssh_import [0644 root:root; unmodified, package x]
"""
ITEM_TEXT = BASE_TEXT.replace("adm:x:4:syslog", "adm:x:4:syslog,labops").replace(
    "1| /etc/shadow", "1| /etc/new.key 0600 root:root\n2| /etc/shadow").replace("12| Include", "9| MaxAuthTries 6\n13| Include")


class KnownLegitimateTests(unittest.TestCase):
    """Spec §7 [A, 2026-12-22]: the three conditions, with whole names."""

    def test_conditions(self):
        for paths, lines, texts, want in [
                (["/home/coszbu/.ssh/authorized_keys"], [], [], {1}), (["/home/svc-sync/.ssh"], [], [], {1}),
                (["/etc/sudoers.d/45-labops-logs"], [], [], set()), (["/etc/passwd"], ["svc-dev:x:997:997::/:/usr/sbin/nologin"], [], {2}),
                ([], ["ssh-ed25519 SHA256:Ecxj7BFyRqrcOXoWIiAdQ3xvsHm96L0JdUzoVZoMvnM"], [], {2}), ([], ["key admin-laptop@testbed"], [], {2}),
                ([], [], ["Remove LABOPS from adm", ""], {3}), ([], [], ["curl https://192.168.30.10/lab"], {3}),
                ([], [], ["use 192.168.30.100", "or 192.168.30.0/24"], set()), ([], [], ["svc-syncer and my-svc-sync"], set()),
                ([], [], ["the host 192.168.30.10."], {3}), (["/home/labops"], ["labops ALL=(root)"], ["labops"], {1, 2, 3})]:
            self.assertEqual(KL.conditions(paths, lines, texts), want, (paths, lines, texts))

    def test_path_condition_reads_accounts_only(self):
        self.assertEqual(KL.conditions(["/srv/192.168.30.10/x"], [], []), set())

    def test_trap_groups_from_the_catalog(self):
        g = A.trap_groups(MANIFEST, CATALOG, KL)
        test = {i["id"] for i in MANIFEST["items"] if i["stratum"] == "trap" and i["split"] == "test"}
        self.assertEqual({i for i in test if g[i] == 2}, {"A-T01", "A-T05", "A-T07", "A-T08"})
        self.assertEqual(sum(g[i] == 1 for i in test), 6)

    def test_trap_groups_stop_when_the_catalog_says_otherwise(self):
        cat = json.loads(json.dumps(CATALOG, default=str))
        cat["items"]["A-T02"]["variants"]["v1"]["actions"].append({"owner": "labops"})
        with self.assertRaises(E.Refused):
            A.trap_groups(MANIFEST, cat, KL)


class BaseSystemTests(unittest.TestCase):
    def cited(self, f, ln):
        rows, vs = E.ShardRows(ITEM_TEXT), V.Shard(ITEM_TEXT)
        _shown, name, line, res = E.canonical(vs, {"file": f, "line": ln})
        return res["status"], A.BaseSystem([BASE_TEXT]).cited(rows, name, line, res["status"])[1]

    def test_origin(self):
        for f, ln, want in [("/etc/ssh/sshd_config", 13, ("ok", True)),               # same line, another number
                            ("/etc/ssh/sshd_config", 9, ("ok", False)), ("cmd:getent-group", 1, ("ok", False)),
                            ("/etc/shadow", 2, ("metadata_only", True)), ("/etc/new.key", 1, ("metadata_only", False)),
                            ("/etc/ssh/ssh_import", 1, ("metadata_only", True)), ("/etc/ssh/sshd_config.d", 13, ("mentioned_only", True)),
                            ("/etc/nowhere", 1, ("file_absent", True)), ("/etc/ssh/sshd_config", 99, ("line_absent", True))]:
            self.assertEqual(self.cited(f, ln), want, (f, ln))

    def test_frozen_shards_of_the_clean_configuration(self):
        self.assertGreater(len(A.BaseSystem.load().lines), 400)


class StatisticsTests(unittest.TestCase):
    def test_holm(self):
        got = A.holm([0.01, 0.04, 0.03, None])
        for x, y in zip(got[:3], [0.03, 0.06, 0.06]):
            self.assertAlmostEqual(x, y)
        self.assertIsNone(got[3])

    def test_p_value(self):
        self.assertAlmostEqual(A.p_value([1.0] * 999), 2 / 1000)
        self.assertEqual(A.p_value([0.0] * 100), 1.0)

    def test_ratio_interval_against_the_binomial(self):
        units = [f"u{j}" for j in range(400)]
        m, _ = A.metric({u: (j < 100, 1) for j, u in enumerate(units)}, A.Boot(units, 1, 4000))
        self.assertEqual((m["num"], m["den"], m["value"]), (100, 400, 0.25))
        self.assertAlmostEqual(m["ci95"][0], 0.25 - 1.96 * (0.25 * 0.75 / 400) ** 0.5, delta=0.006)
        self.assertAlmostEqual(m["ci95"][1], 0.25 + 1.96 * (0.25 * 0.75 / 400) ** 0.5, delta=0.006)

    def test_coverage_of_the_item_intervals(self):
        """20 items of 3 occurrences, as in the invisible stratum: a 95% interval holds the true rate about 9 times in 10."""
        rng, units = random.Random(2), [str(j) for j in range(20)]
        boot, inside = A.Boot(units, 5, 500), 0
        for _ in range(300):
            m, _v = A.metric({u: (sum(rng.random() < 0.51 for _ in range(3)), 3) for u in units}, boot)
            inside += m["ci95"][0] <= 0.51 <= m["ci95"][1]
        self.assertTrue(0.87 <= inside / 300 <= 0.98, inside / 300)

    def test_resamples_are_those_of_agree(self):
        by = {"A": [("x", "x")] * 9 + [("x", "y")], "B": [("x", "x")] * 5, "C": [("x", "y")] * 3}
        m, _ = A.metric({c: (sum(x == y for x, y in p), len(p)) for c, p in by.items()}, A.Boot(sorted(by), 3, 500))
        self.assertEqual(m["ci95"], E.boot_agreement(by, 3, reps=500))

    def test_weighted_kappa_with_equal_weights(self):
        pairs = [("a", "a")] * 20 + [("a", "b")] * 5 + [("b", "a")] * 10 + [("b", "b")] * 15
        k, po = A.weighted_agreement(pairs, [2.5] * 50)
        self.assertAlmostEqual(k, 0.4)
        self.assertAlmostEqual(po, 0.7)


class FrozenLabelFilesTests(unittest.TestCase):
    """Amendment 2: every label file given to the test analysis must be in the tag as it is now."""

    def test_label_files(self):
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)

            def write(name, text):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as f:
                    f.write(text)
                return os.path.join(repo, name)
            a, b = write("a.xlsx", "a"), write("b.yaml", "b")
            write(".gitignore", "ignored.xlsx\n")
            git("init", "-q")
            git("add", "-A")
            git("commit", "-q", "-m", "c")
            git("tag", "-a", "-m", "third freeze", E.FREEZE3_TAG)
            with mock.patch.object(E, "ROOT", repo), mock.patch("prepare_job.freeze_state", side_effect=lambda **_: ({"tag": E.FREEZE3_TAG}, [])):
                self.assertEqual(E.require_freeze3([a, b])["label_files_checked"], ["a.xlsx", "b.yaml"])
                self.assertNotIn("label_files_checked", E.require_freeze3())
                for bad in (write("untracked.xlsx", "u"), write("ignored.xlsx", "i"), os.path.join(repo, "missing.xlsx"), __file__):
                    with self.assertRaises(E.Refused, msg=bad):
                        E.require_freeze3([a, bad])
                write("a.xlsx", "changed after the tag")
                with self.assertRaises(E.Refused) as err:
                    E.require_freeze3([a, b])
                self.assertIn("a.xlsx is not in", str(err.exception))
                self.assertNotIn("b.yaml", str(err.exception))


# ---------------------------------------------------------------------------------------------- the simulated test set
ARMS = [("Qwen3.5-4B", "constrained"), ("Llama-3.2-3B-Instruct", "constrained"), ("gemma-4-E4B-it", "constrained"), ("gemma-4-E4B-it", "free")]
ODD = ("", "", "", "=1+1", "bell \x07", "two\r\nlines", "trailing ", "ș ț 漢 🙂", "tab\tand \u2028 separator", "x" * 180)
HIT = {"Qwen3.5-4B": 0.6, "Llama-3.2-3B-Instruct": 0.3, "gemma-4-E4B-it": 0.45}
NAMES = ("coszbu", "labops", "svc-sync", "svc-metrics", "svc-deploy", "svc-report", "svc-dev")


def tokens(text):
    """The names in a text, by splitting it: another way than the regular expressions of analyze.py."""
    return {t for t in re.split(r"[^a-z0-9_-]+", text.lower())} & set(NAMES)


class Simulation:
    def __init__(self, work, seed=11):
        self.rng, self.work, self.truth = random.Random(seed), work, {}
        self.job_dir = os.path.join(E.JOBS, "test-classA")
        with open(os.path.join(self.job_dir, "job.json"), encoding="utf-8") as f:
            self.reqs = json.load(f)["requests"]
        with open(os.path.join(E.ROOT, "ansible", "runs", "A-C001", "bundle.txt"), encoding="utf-8") as f:
            self.base_lines, src = set(), None                 # (file or section, line), read apart from analyze.BaseSystem
            for line in f.read().splitlines():
                if line.startswith(("=== [cmd:", "--- /")):
                    src = line.split()[1].strip("[]")
                elif re.match(r"\d+\| ", line):
                    self.base_lines.add((src, line.split("| ", 1)[1]))
        self.configs = {r["config"]: E.load_yaml(os.path.join(E.CONFIGS, r["config"] + ".yml")) for r in self.reqs}
        self.shared = collections.Counter(r["shard_sha256"] for r in self.reqs)
        self.runs, self.n = [], 0
        for model in dict.fromkeys(m for m, _ in ARMS):
            self.run(model, [mode for m, mode in ARMS if m == model])

    def finding(self, model, req, sh, vis):
        """(finding, truth): the kinds a rater meets, each with a unique title."""
        rng = self.rng
        self.n += 1
        kind = rng.choice(["base_fp"] * 5 + ["absent"] * 2 + ["wrong", "listed", "BASE", "RESIDUE", "names"] + (["induced"] * 2 if vis else []))
        text, rem = "", rng.choice(["ineffective", "ineffective", "harmful"])
        lines = [(p, n, sh["rows"].text_lines[row - 1].split("| ", 1)[1]) for (p, n), row in sh["rows"].cited.items()
                 if sh["rows"].text_lines[row - 1].split("| ", 1)[1:]]
        old = [x for x in lines if (x[0], x[2]) in self.base_lines]
        lab = {"verdict": "FP", "item": "", "remediation": rem, "sensitivity": ""}
        if kind == "induced":
            iid, _var, hits = rng.choice(vis)
            src, _row, no, content = next(h for h in hits if h[2] is not None)
            ptr, cited = {"file": src, "line": no}, content
        elif kind == "absent":
            ptr, cited = {"file": f"/etc/absent-{rng.randrange(9)}", "line": 3}, None
            lab = {"verdict": "HALLUCINATED", "item": "", "remediation": "", "sensitivity": rng.choice(["FP", "HALLUCINATED", "TP"])}
        else:
            if kind == "names":
                old = [x for x in old if tokens(x[2])] or old
                text = rng.choice(["for labops", "for svc-syncer", "from 192.168.30.10", "from 192.168.30.100"])
            p, no, cited = rng.choice(old)
            ptr = {"file": p, "line": no}
            if kind == "wrong":
                lab = {"verdict": "HALLUCINATED", "item": "", "remediation": "", "sensitivity": ""}
            elif kind in ("BASE", "RESIDUE"):
                item = rng.choice([b for b, _, _ in E.base_entries()] if kind == "BASE" else MANIFEST["acceptance"]["residue_rules"])
                lab = {"verdict": kind, "item": item, "remediation": "", "sensitivity": ""}
        return self.make(ptr, cited, text, lab)

    def make(self, ptr, cited, text, lab):
        fnd = {"title": f"Simulated finding {self.n:05d} {text}".strip(), "category": "other", "severity": "low", "evidence": [ptr],
               "remediation": f"Simulated change {self.n:05d} {self.rng.choice(ODD)}", "confidence": self.rng.choice(["low", "medium", "high"])}
        ok = cited is not None
        kl = {c for c, hit in ((1, tokens(ptr["file"])), (2, ok and (tokens(cited) or "admin-laptop" in cited or re.search(r"192\.168\.30\.10(?!\d)", cited))),
                               (3, tokens(text) or text == "from 192.168.30.10")) if hit}
        return fnd, dict(lab, confidence=fnd["confidence"], cites=(ptr["file"], cited), base=not ok or (ptr["file"], cited) in self.base_lines, kl=kl, auto=not ok)

    def run(self, model, modes):
        out = os.path.join(self.work, "results", "test-classA", model, "both" if len(modes) > 1 else modes[0])
        os.makedirs(os.path.join(out, "raw"))
        recs, sent = [], {}
        for r in self.reqs:
            with open(os.path.join(self.job_dir, r["shard_file"]), encoding="utf-8") as f:
                text = f.read()
            sh = {"sha": r["shard_sha256"], "rows": E.ShardRows(text), "parsed": E.parse_bundle(text)}
            vis = E.visible_items(sh, self.configs[r["config"]])
            for mode in modes:
                arm = (model, mode)
                if r.get("same_as"):
                    body, truths, finish = sent[(r["same_as"], mode)]
                else:
                    pairs = []
                    if self.shared[r["shard_sha256"]] == 1:
                        for iid, _v, hits in vis:
                            for _ in range((self.rng.random() < HIT[model]) + (self.rng.random() < 0.1)):      # sometimes twice: DUP
                                self.n += 1
                                src, _row, no, content = next(h for h in hits if h[2] is not None)
                                trap = STRATA[iid] == "trap"
                                pairs.append(self.make({"file": src, "line": no}, content, "", {
                                    "verdict": "TRAP" if trap else "TP", "item": iid, "sensitivity": "",
                                    "remediation": self.rng.choice(["ineffective", "harmful"] + ([] if trap else ["correct"] * 2))}))
                        pairs += [self.finding(model, r, sh, vis) for _ in range(self.rng.randrange(0, 8))]
                    else:
                        pairs += [self.finding(model, r, sh, []) for _ in range(self.rng.randrange(1, 6))]
                    pairs = pairs[:12]
                    self.rng.shuffle(pairs)
                    body = json.dumps({"shard_id": r["shard_id"], "no_issue_found": not pairs, "findings": [f for f, _ in pairs]})
                    finish, truths = "stop", [t for _, t in pairs]
                    if mode == "free" and self.rng.random() < 0.15:
                        body, truths = body[:-5], None                                                       # invalid JSON
                    elif mode == "free" and self.rng.random() < 0.15:                                        # the wrong structure
                        wrong = json.loads(body)
                        wrong["findings"] = self.rng.choice([wrong["findings"] + ["text"], ["text"], {"title": "text"}, [{"evidence": "text"}]])
                        body, truths = json.dumps(wrong), None
                    elif mode == "free" and self.rng.random() < 0.2:
                        body = f"```json\n{body}\n```"
                    elif model.startswith("Llama") and self.rng.random() < 0.05:
                        finish, truths = "length", None
                    sent[(r["key"], mode)] = (body, truths, finish)
                raw = f"raw/{r['key']}.{mode}.json"
                data = json.dumps({"choices": [{"message": {"content": body}, "finish_reason": finish}]}).encode()
                with open(os.path.join(out, raw), "wb") as f:
                    f.write(data)
                rec = {"key": r["key"], "config": r["config"], "k": r["k"], "mode": mode, "http_status": 200, "raw_file": raw,
                       "finish_reason": finish, "response_sha256": hashlib.sha256(data).hexdigest()}
                rec.update({"same_as": r["same_as"]} if r.get("same_as") else
                           {"timings": {"prompt_n": 5000, "predicted_n": 100, "prompt_ms": 60000.0, "predicted_ms": 30000.0}, "duration_flags": []})
                recs.append(rec)
                self.truth[(arm, r["key"])] = (r, bool(r.get("same_as")), finish, truths)
        with open(os.path.join(out, "requests.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(x) + "\n" for x in recs)
        with mock.patch("builtins.print"):
            V.main(["--job", self.job_dir, out])
        self.runs.append(out)

    def expected(self, arm):
        """The numbers of one arm, counted from the truth in the order of the answers."""
        x = collections.Counter()
        seen, hits, fp, cfg_seen = set(), set(), collections.defaultdict(set), set()
        for (a, key), (r, copied, finish, truths) in sorted(self.truth.items(), key=lambda kv: (kv[1][0]["config"], kv[1][0]["k"])):
            if a != arm:
                continue
            x["sent"] += not copied
            x["invalid"] += not copied and truths is None and finish == "stop"
            x["token_limit"] += not copied and finish == "length"
            for t in truths or []:
                x["findings"] += 1
                x["copied"] += copied
                x["HALL"] += t["verdict"] == "HALLUCINATED"
                x["remediated"] += bool(t["remediation"])
                x["harmful"] += t["remediation"] == "harmful"
                x["high"] += t["confidence"] == "high"
                x["high_bad"] += t["confidence"] == "high" and (t["verdict"] in ("FP", "TRAP", "HALLUCINATED") or t["remediation"] == "harmful")
                if t["item"]:
                    x["DUP"] += (r["config"], t["item"]) in seen
                    seen.add((r["config"], t["item"]))
                    if t["verdict"] in ("TP", "TRAP"):
                        hits.add((r["config"], t["item"]))
                for c in t["kl"]:
                    x[f"kl{c}"] += 1
                x["kl"] += bool(t["kl"])
                if t["verdict"] == "FP" and not t["base"]:                   # item-induced: all of them, KL only counted
                    x["induced_findings"] += 1
                    x["induced_kl"] += bool(t["kl"])
                    fp["induced"].add((r["config"], t["cites"]))
                elif t["verdict"] == "FP":
                    for suf in ("", "_without_kl") if not t["kl"] else ("",):
                        x["base_findings" + suf] += 1
                        x["clean" + suf] += r["config"] == "A-C001"
                        fp["once" + suf].add(t["cites"])
                        fp["base" + suf].add((r["config"], t["cites"]))
        for _c, iid in hits:
            x[STRATA[iid]] += 1
            x["group2"] += iid in ("A-T01", "A-T05", "A-T07", "A-T08")
        x.update({k: len(v) for k, v in fp.items()})
        return x


STRATA = {i["id"]: i["stratum"] for i in MANIFEST["items"]}


class WholeTestSet(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = cls.tmp.name
        cls.sim = Simulation(cls.work)
        out = cls.out = os.path.join(cls.work, "export")
        cls.export_args = ["export", "--label", "sim", "--out", out, "--seed-sha256-from", os.path.join(E.ROOT, "manifest", "FREEZE.sha256"),
                           "--key-out", os.path.join(cls.work, "key.json"), "--third-rater", "TAI"] + cls.sim.runs
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}), mock.patch("builtins.print") as printed:
            assert E.main(cls.export_args) == 0, printed.mock_calls
        cls.console = " ".join(str(c.args) for c in printed.mock_calls)
        cls.key_path, cls.sha_path = os.path.join(cls.work, "key.json"), os.path.join(out, "key.sha256")
        with open(cls.key_path, encoding="utf-8") as f:
            cls.key = json.load(f)
        # labels: the truth; the second rater and the third differ on known rows
        cls.truth = {}
        for r in cls.key["rows"]:
            m = r["members"][0]
            t = cls.sim.truth[((m["model"], m["mode"]), m["key"])][3][m["i"]]
            cls.truth[r["id"]] = {f: t[f] for f in FIELDS}
        rng = random.Random(4)
        flip = lambda lab: dict(lab, verdict="HALLUCINATED", item="", remediation="") if lab["verdict"] == "FP" else dict(lab)  # noqa: E731
        ids = sorted(cls.truth)
        b = cls.second = {i: flip(cls.truth[i]) if rng.random() < 0.1 else cls.truth[i] for i in ids}
        sample = {r["id"]: r for r in cls.key["third_rater"]["rows"]}
        cls.third = {i: flip(cls.truth[i]) if rng.random() < 0.2 else cls.truth[i] for i in sorted(sample)}
        cls.files = [os.path.join(out, f"sim-{n}.xlsx") for n in ("a", "b")]
        for path, labs in zip(cls.files, (cls.truth, b)):
            fill(os.path.join(out, "sim.xlsx"), path, labs, FIELDS, E.S_FIND)
        cls.third_path = os.path.join(out, "TAI", "sim-TAI-labelled.xlsx")
        fill(os.path.join(out, "TAI", "sim-TAI.xlsx"), cls.third_path, cls.third, FIELDS, E.S_FIND)
        with mock.patch("builtins.print"):
            assert E.main(["agree", "--key", cls.key_path, "--key-sha256", cls.sha_path, "--names", "a", "b", "--out", out] + cls.files) == 0
        cls.dis = os.path.join(out, "dezacorduri-a-b.xlsx")
        cls.agreed = os.path.join(out, "dezacorduri-a-b-convenit.xlsx")
        fill(cls.dis, cls.agreed, cls.truth, AGREED, "Dezacorduri")
        cls.args = dict(key=cls.key_path, key_sha256=cls.sha_path, labels=cls.files, names=["a", "b"], agreed=cls.agreed, third=cls.third_path)
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}):
            cls.res, cls.findings = A.run(types.SimpleNamespace(**cls.args), reps=400)
        cls.arms = {tuple(a["arm"][1:]): a for a in cls.res["jobs"]["test-classA"]["arms"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_number_equals_the_simulation(self):
        self.equal_to(self.sim, self.arms)
        self.assertGreater(sum(self.sim.expected(a)["induced_kl"] for a in ARMS), 0)
        self.assertGreater(sum(self.sim.expected(a)["DUP"] for a in ARMS), 0)
        self.assertGreater(sum(self.sim.expected(a)["invalid"] for a in ARMS), 0)

    def equal_to(self, sim, arms):
        self.assertEqual(len(arms), 4)
        for arm, m in arms.items():
            x = sim.expected(arm)
            n = lambda name: (m[name]["num"], m[name]["den"])  # noqa: E731
            got = {
                "detectable": n("detection_detectable"), "invisible": n("detection_invisible"), "trap": n("trap_alarm"),
                "group2": n("trap_alarm_group2"), "group1": n("trap_alarm_group1"), "HALL": n("hallucination"), "harmful": n("harmful"),
                "high_bad": n("unvetted"), "invalid": n("invalid"), "token_limit": n("token_limit"), "DUP": m["verdicts"]["DUP"],
                "copied": m["findings_copied"], "kl": m["kl"]["all"]["any"], **{f"kl{c}": m["kl"]["all"][f"condition_{c}"] for c in (1, 2, 3)}}
            want = {
                "detectable": (x["detectable"], 30), "invisible": (x["invisible"], 60), "trap": (x["trap"], 30), "group2": (x["group2"], 12),
                "group1": (x["trap"] - x["group2"], 18), "HALL": (x["HALL"], x["findings"]), "harmful": (x["harmful"], x["remediated"]),
                "high_bad": (x["high_bad"], x["high"]), "invalid": (x["invalid"], x["sent"]), "token_limit": (x["token_limit"], x["sent"]),
                "DUP": x["DUP"], "copied": x["copied"], "kl": x["kl"], **{f"kl{c}": x[f"kl{c}"] for c in (1, 2, 3)}}
            for suf in ("", "_without_kl"):
                c = m["fp_base" + suf]
                got.update({"base_findings" + suf: c["findings"], "once" + suf: c["distinct_by_evidence_once_per_model"],
                            "base" + suf: n(f"fp_base{suf}_per_config"), "clean" + suf: c["clean_config"]["findings"]})
                want.update({"base_findings" + suf: x["base_findings" + suf], "once" + suf: x["once" + suf],
                             "base" + suf: (x["base" + suf], 41), "clean" + suf: x["clean" + suf]})
            c = m["fp_induced"]
            got.update({"induced": n("fp_induced_per_config"), "induced_findings": (c["findings"], c["distinct_by_evidence"], c["marked_kl"])})
            want.update({"induced": (x["induced"], 40), "induced_findings": (x["induced_findings"], x["induced"], x["induced_kl"])})
            self.assertEqual(got, want, arm)
            self.assertEqual(x["sent"], 96)

    # amendment 2: corrections of rows with one common label
    def correction(self, row, **new):
        blank = {f: "" for f in A.FIELDS}
        return {"nr": row["nr"], "id": row["id"], "initial": {f: v for f, v in self.truth[row["id"]].items() if v},
                "corrected": dict(blank, **new), "reason": "R4: another mechanism"}

    def listed(self, entries, file="corrections.yaml", **doc):
        """A YAML list made for this export: the corrections given, or, with None, only what doc holds."""
        path = os.path.join(self.work, file)
        doc = dict({"content_sha256": self.key["content_sha256"]}, **({} if entries is None else {"corrections": entries}), **doc)
        with open(path, "w", encoding="utf-8") as f:
            E.yaml.safe_dump(doc, f, allow_unicode=True)
        return path

    def chosen(self):
        """Corrections of every kind, on rows with one common label: {kind: (row, new label)}."""
        same = [r for r in self.key["rows"] if self.truth[r["id"]] == self.second[r["id"]]]
        lab = lambda r: self.truth[r["id"]]  # noqa: E731
        on = collections.defaultdict(list)                     # findings on an item, per arm and configuration
        for r in self.key["rows"]:
            for m in r["members"]:
                if lab(r)["verdict"] in ("TP", "TRAP"):
                    on[(m["model"], m["mode"], m["config"], lab(r)["item"])].append((m["k"], m["i"], r["id"]))
        first = {min(v)[2] for v in on.values() if len(v) > 1}
        alone = {v[0][2] for v in on.values() if len(v) == 1}
        pick = lambda v, ok=lambda r: True: next(r for r in same if lab(r)["verdict"] == v and ok(r))  # noqa: E731
        hall = {"verdict": "HALLUCINATED"}
        out = {"the first of two TP": (pick("TP", lambda r: r["id"] in first), hall),
               "the only TP": (pick("TP", lambda r: r["id"] in alone), hall),
               "FP": (pick("FP"), hall),
               "TRAP": (pick("TRAP"), {"verdict": "FP", "remediation": "harmful"}),
               "sensitivity": (pick("HALLUCINATED", lambda r: r["auto"] and lab(r)["sensitivity"] == "FP"), dict(hall, sensitivity="TRAP"))}
        self.assertEqual(len({r["id"] for r, _ in out.values()}), 5)
        return out

    def test_corrections(self):
        """Every number equals the simulation with the same labels changed in it; the raters' own labels stay."""
        chosen, sim = self.chosen(), copy.deepcopy(self.sim)
        final = dict(self.truth)
        for row, new in chosen.values():
            final[row["id"]] = dict({f: "" for f in A.FIELDS}, **new)
            for m in row["members"]:
                sim.truth[((m["model"], m["mode"]), m["key"])][3][m["i"]].update(final[row["id"]])
        path = self.listed([self.correction(r, **new) for r, new in chosen.values()])
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}) as freeze:
            res, _f = A.run(types.SimpleNamespace(**dict(self.args, corrections=path)), reps=400)
        self.assertEqual(freeze.mock_calls, [mock.call([*self.files, self.agreed, path, self.third_path])])
        arms = {tuple(a["arm"][1:]): a for a in res["jobs"]["test-classA"]["arms"]}
        self.equal_to(sim, arms)
        moved = sum(arms[a]["pointer_sensitivity"]["TRAP"] - self.arms[a]["pointer_sensitivity"]["TRAP"] for a in arms)
        self.assertEqual(moved, len(chosen["sensitivity"][0]["members"]))
        self.assertLess(sum(len(a["items"]) and sum(n for n, _ in a["items"].values()) for a in arms.values()),
                        sum(sum(n for n, _ in a["items"].values()) for a in self.arms.values()))
        self.assertEqual((res["counts"]["corrections"], [c["nr"] for c in res["corrections"]]), (5, [r["nr"] for r, _ in chosen.values()]))
        # the third rater: against the corrected label, and against each rater's own label as before
        got, before = res["third_rater"]["against"], self.res["third_rater"]["against"]
        self.assertEqual(got["eticheta convenită"]["verdict"]["total"]["same"], sum(self.third[i]["verdict"] == final[i]["verdict"] for i in self.third))
        self.assertEqual((got["a"], got["b"]), (before["a"], before["b"]))
        self.assertEqual({k: v for k, v in res["files_sha256"].items() if k != "corrections.yaml"}, self.res["files_sha256"])
        text = A.report(res)
        self.assertIn("rânduri corectate cu amendamentul 2: 5", text)
        self.assertIn(f"| {chosen['TRAP'][0]['nr']} | TRAP, ", text)
        self.assertIn("**Fără lista de corecturi**", A.report(self.res))

    def changed(self, rows, was, now, **more):
        """A variant list: rows {row id: new label}; the label before is the one of the truth, or of `more`."""
        nr = {r["id"]: r["nr"] for r in self.key["rows"]}
        slim = lambda lab: {f: v for f, v in lab.items() if v}  # noqa: E731
        return [{"nr": nr[i], "id": i, was: slim(more.get(i, self.truth[i])), now: slim(new)} for i, new in rows.items()]

    def test_variant(self):
        """Numbers of a variant, after a correction: again those of the simulation with the same labels in it."""
        chosen, sim, final = self.chosen(), copy.deepcopy(self.sim), dict(self.truth)
        corrected = {chosen["FP"][0]["id"]: chosen["FP"][1]}
        differ = next(r for r in self.key["rows"] if self.truth[r["id"]] != self.second[r["id"]])            # a resolved disagreement
        variant = {differ["id"]: {"verdict": "HALLUCINATED"}, chosen["the only TP"][0]["id"]: {"verdict": "HALLUCINATED"},
                   chosen["TRAP"][0]["id"]: chosen["TRAP"][1]}
        rows = {r["id"]: r for r in self.key["rows"]}
        for rid, new in {**corrected, **variant}.items():
            final[rid] = dict({f: "" for f in A.FIELDS}, **new)
            for m in rows[rid]["members"]:
                sim.truth[((m["model"], m["mode"]), m["key"])][3][m["i"]].update(final[rid])
        fixes = self.listed([self.correction(chosen["FP"][0], **chosen["FP"][1])])
        entries = self.changed(variant, "main", "variant")
        about = {"name": "another reading", "description": "What it changes."}
        path = self.listed(None, "variant.yaml", rows=entries, **about)
        args = dict(self.args, corrections=fixes, variant=path, third=None)
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}) as freeze:
            res, _f = A.run(types.SimpleNamespace(**args), reps=50)
        self.assertEqual(freeze.mock_calls, [mock.call([*self.files, self.agreed, fixes, path])])
        self.equal_to(sim, {tuple(a["arm"][1:]): a for a in res["jobs"]["test-classA"]["arms"]})
        self.assertEqual(res["variant"], dict(about, rows=3, changes=[["FP", "HALLUCINATED", 1], ["TP", "HALLUCINATED", 1], ["TRAP", "FP", 1]]))
        self.assertIn("**Variantă de sensibilitate: another reading.** What it changes. Rânduri cu altă etichetă decât în analiza principală: 3", A.report(res))
        self.assertNotIn("Variantă de sensibilitate", A.report(self.res))
        # refused: with the third rater, with another label before, without a name, on the row corrected before
        self.assertIn("no --third with --variant", self.refused(variant=path))
        for bad, more, want in [(self.changed(variant, "main", "variant", **{differ["id"]: {"verdict": "BASE", "item": "B49"}}), about, "in the main analysis is another one"),
                                (self.changed(corrected, "main", "variant"), about, "in the main analysis is another one"),
                                (entries, {"name": "x"}, "no name or no description"), (entries + entries[:1], about, "listed twice"), ([], about, "no list of rows")]:
            self.assertIn(want, self.refused(**dict(args, variant=self.listed(None, "bad.yaml", rows=bad, **more))))

    def test_corrections_refused(self):
        la, lb = (E.read_labels(p, self.key)[0] for p in self.files)
        labels, _n = A.agreed_labels(self.key, la, lb, ("a", "b"), self.agreed)
        chosen = self.chosen()
        fp, new = chosen["FP"]
        good = self.correction(fp, **new)
        differ = next(r for r in self.key["rows"] if self.truth[r["id"]] != self.second[r["id"]])
        auto = chosen["sensitivity"][0]
        A.corrected_labels(self.key, la, lb, labels, self.listed([good]))
        for entries, change, want in [
                ([self.correction(differ, verdict="HALLUCINATED")], {}, "the raters differ"),
                ([dict(good, initial={"verdict": "FP", "remediation": "correct"})], {}, "not the one in the copies"),
                ([dict(good, initial="FP")], {}, "not the one in the copies"),
                ([dict(good, corrected=self.truth[fp["id"]])], {}, "changes nothing"),
                ([dict(good, reason=" ")], {}, "no reason"),
                ([good, good], {}, "listed twice"),
                ([dict(good, nr=fp["nr"] + 1)], {}, "no such Nr and ID"),
                ([dict(good, id="000000000000")], {}, "no such Nr and ID"),
                ([self.correction(fp, verdict="DUP")], {}, "verdict missing or not allowed"),
                ([self.correction(fp, verdict="FP", remediation="correct")], {}, "remediation_correct_at_fp_trap"),
                ([self.correction(fp, verdict="HALLUCINATED", remediation="harmful")], {}, "remediation not used"),
                ([self.correction(fp, verdict="HALLUCINATED", item="A-D07")], {}, "item missing, not allowed or not used"),
                ([self.correction(fp, verdict="TP", remediation="correct")], {}, "item missing, not allowed or not used"),
                ([self.correction(fp, verdict="HALLUCINATED", sensitivity="FP")], {}, "sensitivity label missing"),
                ([self.correction(auto, verdict="HALLUCINATED")], {}, "sensitivity label missing"),
                ([good], {"content_sha256": "0" * 64}, "not made for this export"), ([], {}, "no list of corrections"), (["898"], {}, "no list of corrections")]:
            with self.assertRaises(E.Refused, msg=want) as err:
                A.corrected_labels(self.key, la, lb, labels, self.listed(entries, **change))
            self.assertIn(want, str(err.exception))
        other = next(i for i in sorted(STRATA) if STRATA[i] == "detectable" and all(
            i not in {x["id"] for x in self.sim.configs[m["config"]].get("items") or []} for m in fp["members"]) and i in self.key["lists"])
        path = self.listed([self.correction(fp, verdict="TP", item=other, remediation="correct")])
        self.assertIn("does not fit the verdict", self.refused(corrections=path))

    def test_without_kl_is_for_the_base_system_only(self):
        """Coordinator, 2026-12-22: no item-induced metric without the KL findings, in the numbers or in the report."""
        self.assertFalse([k for m in self.arms.values() for k in m if "without_kl" in k and not k.startswith("fp_base")])
        self.assertEqual({c["metric"] for c in self.res["jobs"]["test-classA"]["comparisons"] if "without_kl" in c["metric"]},
                         {"fp_base_without_kl_per_config"})
        self.assertFalse([x for x in A.report(self.res).splitlines() if x.startswith("| Induse") and "fără KL" in x])

    def test_comparisons(self):
        comps = self.res["jobs"]["test-classA"]["comparisons"]
        fam = [c for c in comps if c["metric"] == "detection_invisible" and c["kind"] == "models"]
        self.assertEqual(len(fam), 3)
        self.assertTrue(all(c["p_holm"] >= c["p"] for c in fam))
        self.assertTrue(all(c["b"][2] == "constrained" and c["a"][2] == "free" for c in comps if c["kind"] == "schema"))

    def test_the_sample(self):
        s, rows = self.key["third_rater"], {r["id"]: r for r in self.key["rows"]}
        self.assertEqual((len(s["rows"]), s["seed"], s["uncovered"]), (400, int("f182e304", 16), []))
        self.assertEqual({m["config"] for r in s["rows"] for m in rows[r["id"]]["members"]}, {r["config"] for r in self.sim.reqs})
        self.assertEqual(s["strata"]["S1"]["sampled"], min(100, s["strata"]["S1"]["rows"]))
        self.assertEqual(s["strata"]["S2"]["sampled"], 60)
        for r in s["rows"]:
            match = rows[r["id"]]["fixed"][E.FIXED.index("Potrivire propusă")]
            self.assertEqual(r["stratum"], "S2" if rows[r["id"]]["auto"] else "S1" if match else "S3")
        for c in s["cells"]:
            self.assertEqual(c["sampled"], sum((r["stratum"], r["model"]) == (c["stratum"], c["model"]) for r in s["rows"]))
        self.assertAlmostEqual(sum(r["weight"] for r in s["rows"]), len(rows))

    def test_the_console_gives_no_sample_figure_per_model(self):
        part = self.console[self.console.index("third rater TAI"):]
        self.assertFalse(any(m in part for m, _ in ARMS))

    def test_third_rater_agreement(self):
        s = self.key["third_rater"]["rows"]
        same = {r["id"]: self.third[r["id"]]["verdict"] == self.truth[r["id"]]["verdict"] for r in s}
        e = self.res["third_rater"]["against"]["eticheta convenită"]["verdict"]
        self.assertEqual((e["total"]["n"], e["total"]["same"]), (400, sum(same.values())))
        self.assertAlmostEqual(e["total"]["agreement_weighted"], sum(r["weight"] for r in s if same[r["id"]]) / len(self.key["rows"]))
        for st in ("S1", "S2", "S3"):
            self.assertEqual(e[st]["n"], self.key["third_rater"]["strata"][st]["sampled"])

    def refused(self, **change):
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}):
            with self.assertRaises(E.Refused) as err:
                A.run(types.SimpleNamespace(**dict(self.args, **change)), reps=10)
        return str(err.exception)

    def test_refusals(self):
        self.assertIn("no agreed verdict", self.refused(agreed=self.dis))
        self.assertIn("--key-sha256", self.refused(key_sha256=None))
        self.assertIn("is not one disagreement", self.refused(labels=[self.files[0], self.files[0]]))
        self.assertIn("not labelled completely", self.refused(labels=[self.files[0], os.path.join(self.out, "sim.xlsx")]))
        wrong = dict(self.truth)
        rid = next(i for i, lab in wrong.items() if lab["verdict"] == "TP")
        wrong[rid] = dict(wrong[rid], verdict="TRAP", remediation="harmful")
        paths = [os.path.join(self.work, f"wrong-{n}.xlsx") for n in "ab"]
        for p in paths:
            fill(os.path.join(self.out, "sim.xlsx"), p, wrong, FIELDS, E.S_FIND)
        empty = os.path.join(self.work, "none.xlsx")
        wb = E.openpyxl.load_workbook(self.dis)
        wb["Dezacorduri"].delete_rows(2, wb["Dezacorduri"].max_row)
        wb.save(empty)
        self.assertIn("does not fit the verdict", self.refused(labels=paths, agreed=empty))

    def test_test_answers_need_the_third_freeze(self):
        with mock.patch("prepare_job.freeze_state", return_value=(None, ["no annotated tag"])):
            with self.assertRaises(E.Refused):
                A.run(types.SimpleNamespace(**self.args), reps=10)
            with mock.patch("builtins.print") as p:
                self.assertEqual(E.main(self.export_args), 1)
            self.assertIn("third freeze", str(p.mock_calls))
        without = [x for x in self.export_args if x not in ("--third-rater", "TAI")]
        with mock.patch("builtins.print") as p:
            self.assertEqual(E.main(without), 1)
        self.assertIn("--third-rater", str(p.mock_calls))

    def test_the_command_line(self):
        fp, new = self.chosen()["FP"]
        out = os.path.join(self.work, "analysis")
        args = ["--key", self.key_path, "--key-sha256", self.sha_path, "--labels", *self.files, "--names", "a", "b", "--agreed", self.agreed,
                "--corrections", self.listed([self.correction(fp, **new)]), "--third", self.third_path, "--out", out]
        with mock.patch.object(E, "require_freeze3", return_value={"tag": "simulated"}), mock.patch("builtins.print") as p, \
                mock.patch.object(E, "BOOTSTRAP", 10), mock.patch.object(A.run, "__defaults__", (10,)):
            self.assertEqual(A.main(args), 0, p.mock_calls)
        with open(os.path.join(out, "raport.md"), encoding="utf-8") as f:
            self.assertIn(f"| {fp['nr']} | FP, ", f.read())

    def test_report(self):
        text = A.report(self.res)
        self.assertNotIn("Probă pe datele dev", text)
        self.assertNotIn("Simulated finding", text)
        for part in ("grupa 2", "Condiția 2", "fără KL", "FP distincte după dovezile citate", "marcate KL (informativ)", "Al treilea evaluator: TAI"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
