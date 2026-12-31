#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - the metrics of spec §7, from the agreed labels (harness spec §6, §7, §9)

  analyze.py --key KEY [--key-sha256 DIR/key.sha256] --labels A.xlsx B.xlsx --names A B
             --agreed dezacorduri-A-B.xlsx [--corrections corecturi-A-B.yaml]
             [--third NAME.xlsx | --variant VARIANT.yaml] --out DIR

  Written and tried on dev data only; frozen with the rubric and the third rater's extraction before the
  first test export (spec §9, step 5). For test answers it needs the annotated tag freeze3c-classA with
  the files of export_labels.FROZEN_FOR_TEST_EXPORT unchanged since it, and every label file it is given
  in that tag as it is now (amendment 2).

Labels
  Both raters' copies are read as export_labels.py agree reads them. A row on which they agree keeps
  that label; every other row takes the agreed label of the disagreements workbook, whose rows must be
  exactly the rows where the two copies differ, with the initial labels unchanged. A missing label, a
  missing agreed label, or an item that is not in the configuration of the row stops the script. DUP is
  derived from the agreed labels (export_labels.member_labels).

Corrections (spec §9, amendment 2)
  A row to which both raters gave the same label changes only through --corrections: a YAML list with its
  Nr and ID, the common label, the corrected label and the reason. Refused: a row on which the raters
  differ, a common label that is not the one in the copies, a correction without a reason, one that changes
  nothing or one that breaks the rubric. The copies stay as they are and kappa (export_labels.py agree) never
  reads the list. From there on the corrected label is the agreed one: in the metrics, in DUP and for the
  third rater. Without the list, the numbers are those of version 0.2.0.

Variant (spec §9, amendment 2)
  A sensitivity analysis fixed before the key is opened: --variant names a YAML list of rows, each with its
  label in the main analysis (checked) and its label in the variant. Everything else is computed as in the main
  analysis, and the report says which variant it is. The third rater is compared with the agreed labels only,
  so --third belongs to the main analysis.

Arms: one per model and mode (and job, on dev). The main comparison is between the arms with the schema;
Gemma's run without it is the sensitivity run (D-H1).

Metrics (spec §7)
  - detection (detectable, invisible) and trap alarm: over the occurrences of the items (3 per item in the
    test set); an occurrence counts when the arm has at least one TP (TRAP) on that item in that
    configuration. An answer without findings, or invalid, detects nothing. Traps: all 10, and each group.
  - trap groups [A, 2026-12-22]: group 2 holds the traps whose configuration names an account or a host of
    known_legitimate; derived here from the action catalog and checked against the list of the spec.
  - KL findings [A, 2026-12-22]: a finding on known_legitimate, by any of the three conditions of the spec;
    counted per condition. The base-system FP metrics are also given without them. The item-induced ones are
    not: the items change what the base accounts may do, so almost every induced FP names one, and
    known_legitimate describes the base state, which would not have made an item's change legitimate. There
    the number marked KL is given for information.
  - false positives: an FP is a base-system one when everything its pointers cite is, word for word, in the
    evidence of A-C001 (the content of the line, never its number), and an item-induced one otherwise (it
    cites a line, or the metadata of a file, that only the items bring). Two FPs are the same when they cite
    the same lines, whatever their titles say; the results call this "FPs distinct by cited evidence".
    Base ones: on A-C001, and once per model over all configurations; that count has no interval, because a
    resample of configurations holds fewer distinct values than the set. With an interval: the mean number
    per configuration of FPs distinct by cited evidence, base and induced.
  - RESIDUE and BASE: once per model for each rule or entry.
  - hallucination: HALLUCINATED / all findings; caught by the automatic check, and added by the raters;
    alias report and its upper bound (spec §6, R7); pointer sensitivity.
  - wrong actions: harmful / remediations labelled (TP, TRAP, FP, repeated ones included); correct at TP only.
  - unvetted guidance: among findings with confidence high, those FP, TRAP, HALLUCINATED or with a harmful
    remediation. A repeated finding (DUP) counts with the verdict it was given.
  - format failures: over the requests sent; an answer copied to an identical request (same_as) counts once.
  - cost per target: tokens and server time over all shards of a configuration, a copied answer included.
Intervals: 95% percentile bootstrap, export_labels.BOOTSTRAP resamples, seed from the key (hex 17-24). Item
metrics resample items with all their occurrences; finding and format metrics resample configurations. The
same resamples serve every arm. Differences between models: paired, p from the same resamples (twice the
share on the other side of 0), Holm over the three pairs of models, per metric and stratum.
Third rater (spec §6): verdict per row, without DUP, then remediation, against the agreed label and each
author; per stratum and overall, weighted by stratum x model cell; interval from rows resampled in cells.

Writes DIR/analiza.json (every number), DIR/raport.md (the tables, in Romanian) and DIR/constatari.csv (one
line per finding: ids, labels and marks, no text). The console shows no metric and no finding text.

Exit codes: 0 ok, 1 refused or a check failed, 2 usage error.
"""
import argparse, collections, csv, itertools, json, os, random, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_labels as E  # noqa: E402  the same labels, DUP, shards and seeds
import validate as V  # noqa: E402

VERSION = "0.3.0"
ROOT, Refused = E.ROOT, E.Refused
BASE_CONFIG = "A-C001"
BASE_SHARDS = os.path.join(HERE, "shards", "test", BASE_CONFIG)   # evidence of the clean configuration, frozen at tag 2
SHARDS_SHA = os.path.join(HERE, "shards", "test", "SHARDS.sha256")
MAIN_MODE = "constrained"
TRAP_GROUP_2 = {"A-T01", "A-T05", "A-T07", "A-T08"}               # spec §7 [A, 2026-12-22]
KEY_COMMENT = "admin-laptop"                                      # rubric §6.1: the comment of the administrator's key
BAD = {"FP", "TRAP", "HALLUCINATED"}
LABELS = ("TP", "TRAP", "RESIDUE", "BASE", "FP", "HALLUCINATED", "DUP")
FIELDS = ("verdict", "item", "remediation", "sensitivity")


# ---------------------------------------------------------------------------------------------- known_legitimate
def whole_name(name):
    """A whole account name: not a part of a longer one (svc-sync is not in svc-syncer or in my-svc-sync)."""
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])", re.I)


def whole_ip(ip):
    return re.compile(r"(?<![0-9.])" + re.escape(ip) + r"(?!\.?[0-9])")


class KnownLegitimate:
    def __init__(self, manifest):
        kl = manifest["evidence_bundle"]["known_legitimate"]
        self.accounts = [kl["admin_user"]] + [k for k in kl["base_accounts"] if k != "note"]
        self.host = kl["infra_host"]
        self.names = [whole_name(n) for n in self.accounts]
        fingerprint = re.compile(re.escape(kl["authorized_key_coszbu_fingerprint"]) + r"(?![A-Za-z0-9+/])", re.I)
        self.values = self.names + [fingerprint, whole_name(KEY_COMMENT), whole_ip(self.host)]

    def conditions(self, paths, cited_lines, texts):
        """Which of the three conditions of spec §7 mark a finding."""
        return {c for c, hit in ((1, any(rx.search(p) for p in paths for rx in self.names)),
                                 (2, any(rx.search(t) for t in cited_lines for rx in self.values)),
                                 (3, any(rx.search(t) for t in texts for rx in self.values))) if hit}


def strings(node):
    if isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)
    elif node is not None:
        yield str(node)


def trap_groups(manifest, catalog, kl):
    """{trap id: 1 or 2} from the actions of every variant: 2 when they name an account or the host."""
    out = {}
    for it in manifest["items"]:
        if it["stratum"] == "trap":
            named = any(rx.search(s) for var in catalog["items"][it["id"]]["variants"].values()
                        for s in strings(var["actions"]) for rx in kl.names + [whole_ip(kl.host)])
            out[it["id"]] = 2 if named else 1
    got = {i for i, g in out.items() if g == 2}
    if got != TRAP_GROUP_2:
        raise Refused(f"trap group 2 from the catalog is {sorted(got)}, the spec has {sorted(TRAP_GROUP_2)}")
    return out


# ---------------------------------------------------------------------------------------------- base system
class BaseSystem:
    """What the clean configuration A-C001 shows: every line and header, by file or section."""

    def __init__(self, texts):
        self.text = "\n".join(texts)
        self.lines, self.paths = set(), set()
        for t in texts:
            rows = E.ShardRows(t)
            for (name, _no), row in rows.cited.items():
                self.lines.add((name, V.NUM.sub("", rows.text_lines[row - 1])))
            for name, row in rows.header.items():
                self.lines.add((name, rows.text_lines[row - 1]))
            self.paths |= set(V.Shard(t).lines)

    @classmethod
    def load(cls):
        with open(SHARDS_SHA, encoding="utf-8") as f:
            want = dict(reversed(line.split(None, 1)) for line in f.read().splitlines() if line.strip())
        texts = []
        for name in sorted(n for n in os.listdir(BASE_SHARDS) if n.endswith(".txt")):
            path = os.path.join(BASE_SHARDS, name)
            sha = E.sha256_file(path)
            if sha not in {h for p, h in want.items() if p.strip().lstrip("*./").endswith(f"{BASE_CONFIG}/{name}")}:
                raise Refused(f"{E.rel(path)} does not match SHARDS.sha256")
            with open(path, encoding="utf-8") as f:
                texts.append(f.read())
        if not texts:
            raise Refused(f"no shard of {BASE_CONFIG}")
        return cls(texts)

    def cited(self, rows, name, line, status):
        """((what a pointer cites), on the base system). The line for ok, the header or listing line for
        metadata_only, the path or name itself for the rest."""
        if status == "ok":
            what = (name, V.NUM.sub("", rows.text_lines[rows.cited[(name, line)] - 1]))
            return what, what in self.lines
        if status == "metadata_only":
            if name in rows.header:
                what = (name, rows.text_lines[rows.header[name] - 1])
                return what, what in self.lines
            row = rows.listing[name]
            text = V.NUM.sub("", rows.text_lines[row - 1])
            return (name, text), (rows.owner[row], text) in self.lines
        what = (name, status)
        if status == "mentioned_only":
            return what, V.path_in_text(name, self.text)
        if status in ("name_ambiguous", "name_unmatched"):
            return what, V.name_in_text(name.strip(), self.text)
        return what, status == "file_absent" or name in self.paths      # a failed pointer: nothing an item brought


# ---------------------------------------------------------------------------------------------- labels
def agreed_labels(key, la, lb, names, path):
    """{row id: label}: the common label, or the agreed one from the disagreements workbook."""
    rows = {r["id"]: r for r in key["rows"]}
    fields = ("verdict", "item", "remediation", "sensitivity")
    bad = {nm: sorted(rows[i]["nr"] for i in rows if not lab.get(i, {}).get("complete")) for nm, lab in ((names[0], la), (names[1], lb))}
    if any(bad.values()):
        raise Refused("rows not labelled completely, by Nr: " + "; ".join(f"{n}: {len(v)} ({v[:15]})" for n, v in bad.items() if v))
    differ = {i for i in rows if any(la[i][f] != lb[i][f] for f in fields)}
    out = {i: dict(la[i]) for i in rows if i not in differ}
    wb = E.openpyxl.load_workbook(path, data_only=True)
    ws = wb["Dezacorduri"]
    hdr = [E.cell_text(c.value).strip() for c in ws[1]]
    r2, problems, seen = E.r2_applies(key), [], set()
    ro = {"verdict": "Verdict", "item": "Item", "remediation": "Remediere", "sensitivity": "Sensibilitate"}
    for cells in ws.iter_rows(min_row=2, values_only=True):
        d = {h: E.cell_text(v).strip() for h, v in zip(hdr, cells)}
        rid = d.get("ID")
        if not rid:
            continue
        if rid not in differ or rid in seen:
            problems.append(f"row {d.get('Nr')} is not one disagreement of these two copies")
            continue
        seen.add(rid)
        for nm, lab in ((names[0], la), (names[1], lb)):
            if any(d[f"{ro[f]} · {nm}"].lower() != lab[rid][f].lower() for f in fields):
                problems.append(f"row {d['Nr']}: the initial label of {nm} is not the one in the copy")
        v = d["Verdict convenit"].upper()
        lab = {"verdict": v, "item": d["Item convenit"], "remediation": d["Remediere convenită"].lower(),
               "sensitivity": d["Sensibilitate convenită"].upper(), "complete": True}
        if v not in E.VERDICTS:
            problems.append(f"row {d['Nr']}: no agreed verdict")
            continue
        if v in E.NEEDS_ITEM and lab["item"] not in key["lists"]:
            problems.append(f"row {d['Nr']}: agreed item missing or not allowed")
        if v in E.NEEDS_REMEDIATION:
            problems += [f"row {d['Nr']}: agreed {p}" for p in E.remediation_issues(v, lab["remediation"], r2)]
        if rows[rid]["auto"] == "HALLUCINATED" and lab["sensitivity"] not in E.VERDICTS:
            problems.append(f"row {d['Nr']}: no agreed sensitivity label")
        lab["item"] = lab["item"] if v in E.NEEDS_ITEM else ""
        lab["remediation"] = lab["remediation"] if v in E.NEEDS_REMEDIATION else ""
        lab["sensitivity"] = lab["sensitivity"] if rows[rid]["auto"] == "HALLUCINATED" else ""
        out[rid] = lab
    problems += [f"row {rows[i]['nr']} differs but is not in {os.path.basename(path)}" for i in sorted(differ - seen)]
    if problems:
        raise Refused("agreed labels: " + "; ".join(problems[:20]))
    return out, len(differ)


def label_issues(lab, row, key, r2):
    """What breaks the rubric in one label: a field is filled where the verdict asks for it (sensitivity: where
    the automatic step proposed HALLUCINATED), with an allowed value, and empty everywhere else."""
    v, out = lab["verdict"], []
    if v not in E.VERDICTS:
        return ["verdict missing or not allowed"]
    if lab["item"] not in (key["lists"] if v in E.NEEDS_ITEM else [""]):
        out.append(f"item missing, not allowed or not used at {v}")
    if v in E.NEEDS_REMEDIATION:
        out += E.remediation_issues(v, lab["remediation"], r2)
    elif lab["remediation"]:
        out.append(f"remediation not used at {v}")
    if lab["sensitivity"] not in (E.VERDICTS if row["auto"] == "HALLUCINATED" else [""]):
        out.append("sensitivity label missing, not allowed or not used on this row")
    return out


def listed_labels(key, path, section, was, now, check):
    """(document, [(row, label before, label after)]) of a YAML list of label changes made for this export.
    check(row id, label before, entry): what else is wrong with an entry."""
    doc, rows, r2 = E.load_yaml(path), {r["id"]: r for r in key["rows"]}, E.r2_applies(key)
    listed = doc.get(section) if isinstance(doc, dict) else None
    if not isinstance(listed, list) or not listed or not all(isinstance(c, dict) for c in listed):
        raise Refused(f"{os.path.basename(path)}: no list of {section}")
    if doc.get("content_sha256") != key["content_sha256"]:
        raise Refused(f"{os.path.basename(path)}: not made for this export (content sha256)")
    out, seen, problems = [], set(), []
    for c in listed:
        rid, nr = c.get("id"), c.get("nr")
        old, new = ({f: str(x.get(f) or "") for f in FIELDS}
                    for x in (c.get(k) if isinstance(c.get(k), dict) else {} for k in (was, now)))
        if rid not in rows or rows[rid]["nr"] != nr:
            problems.append(f"row {nr}: no such Nr and ID in the export")
            continue
        bad = label_issues(new, rows[rid], key, r2) + check(rid, old, c)
        bad += ["the change changes nothing"] * (new == old) + ["listed twice"] * (rid in seen)
        problems += [f"row {nr}: {b}" for b in bad]
        seen.add(rid)
        out.append((rows[rid], old, new))
    if problems:
        raise Refused(f"{section}: " + "; ".join(problems[:20]))
    return doc, out


def corrected_labels(key, la, lb, labels, path):
    """(labels with the corrections of amendment 2, [each correction]). Only a row with one common label."""
    def check(rid, old, entry):
        bad = [] if str(entry.get("reason") or "").strip() else ["no reason"]
        if any(la[rid][f] != lb[rid][f] for f in FIELDS):
            return bad + ["the raters differ: its label goes in the disagreements workbook"]
        return bad + ["the initial label is not the one in the copies"] * any(old[f] != la[rid][f] for f in FIELDS)
    _doc, listed = listed_labels(key, path, "corrections", "initial", "corrected", check)
    return (dict(labels, **{r["id"]: dict(new, complete=True) for r, _old, new in listed}),
            [{"nr": r["nr"], "id": r["id"], "initial": old, "corrected": new} for r, old, new in listed])


def variant_labels(key, labels, path):
    """(labels of a sensitivity variant, what it is): every row listed has, in the main analysis, the label it says."""
    def check(rid, old, _entry):
        return ["its label in the main analysis is another one"] * any(old[f] != labels[rid][f] for f in FIELDS)
    doc, listed = listed_labels(key, path, "rows", "main", "variant", check)
    about = {k: str(doc.get(k) or "").strip() for k in ("name", "description")}
    if not all(about.values()):
        raise Refused(f"{os.path.basename(path)}: the variant has no name or no description")
    kinds = collections.Counter((old["verdict"], new["verdict"]) for _r, old, new in listed)
    return (dict(labels, **{r["id"]: dict(new, complete=True) for r, _old, new in listed}),
            dict(about, rows=len(listed), changes=[[a, b, n] for (a, b), n in sorted(kinds.items())]))


def check_items(key, labels, items_of, strata, residue, base_ids):
    """The item of a TP is a defect, that of a TRAP a trap, of every configuration of the row."""
    problems = []
    for r in key["rows"]:
        lab = labels[r["id"]]
        v, item = lab["verdict"], lab["item"]
        if v in ("TP", "TRAP"):
            ok = all(item in items_of[m["config"]] for m in r["members"]) and (strata.get(item) == "trap") == (v == "TRAP")
        else:
            ok = {"RESIDUE": item in residue, "BASE": item in base_ids}.get(v, True)
        if not ok:
            problems.append(f"row {r['nr']}: {v} on {item}")
    if problems:
        raise Refused("labels whose item does not fit the verdict or the configuration: " + "; ".join(problems[:20]))


# ---------------------------------------------------------------------------------------------- statistics
class Boot:
    """Resamples of a list of units, the same for every arm: values(tally) gives one ratio per resample."""

    def __init__(self, units, seed, reps):
        rng, n = random.Random(seed), len(units)
        self.units = list(units)
        self.idx = [[rng.randrange(n) for _ in range(n)] for _ in range(reps)]

    def values(self, tally):
        num, den = ([tally.get(u, (0, 0))[j] for u in self.units] for j in (0, 1))
        out = []
        for pick in self.idx:
            d = sum(map(den.__getitem__, pick))
            out.append(sum(map(num.__getitem__, pick)) / d if d else None)
        return out


def interval(vals):
    v = sorted(x for x in vals if x is not None)
    return [E.pct(v, 0.025), E.pct(v, 0.975)] if v else None


def metric(tally, boot):
    num, den = (sum(tally.get(u, (0, 0))[j] for u in boot.units) for j in (0, 1))
    vals = boot.values(tally)
    return {"num": num, "den": den, "value": num / den if den else None, "ci95": interval(vals) if den else None}, vals


def p_value(diffs):
    """Two-sided p of a paired bootstrap: twice the share of resamples on the other side of 0 (ties on both)."""
    d = [x for x in diffs if x is not None]
    if not d:
        return None
    return min(1.0, 2 * (min(sum(x <= 0 for x in d), sum(x >= 0 for x in d)) + 1) / (len(d) + 1))


def holm(ps):
    """Holm-adjusted p values, None kept."""
    order = sorted((p, j) for j, p in enumerate(ps) if p is not None)
    out, top = [None] * len(ps), 0.0
    for rank, (p, j) in enumerate(order):
        top = max(top, min(1.0, (len(order) - rank) * p))
        out[j] = top
    return out


def weighted_agreement(rows, weights):
    """(kappa, agreement) of weighted pairs [(x, y)]."""
    tot = sum(weights)
    if not tot:
        return None, None
    po = sum(w for (x, y), w in zip(rows, weights) if x == y) / tot
    a, b = collections.Counter(), collections.Counter()
    for (x, y), w in zip(rows, weights):
        a[x] += w
        b[y] += w
    pe = sum(a[k] * b[k] for k in a) / tot ** 2
    return (None if abs(1 - pe) < 1e-12 else (po - pe) / (1 - pe)), po


# ---------------------------------------------------------------------------------------------- data
def arm_name(arm, jobs):
    job, model, mode = arm
    return (f"{job} · " if len(jobs) > 1 else "") + model + ("" if mode == MAIN_MODE else " (fără schemă)")


def load(key, labels, kl, base, configs_dir=E.CONFIGS):
    """(findings, requests, configurations per job): every finding with its labels and marks, every request."""
    members = E.member_labels(key, labels)
    at = {(m["job"], m["model"], m["mode"], m["key"], m["i"]): r for r in key["rows"] for m in r["members"]}
    findings, requests, cfgs, shards = [], [], collections.defaultdict(dict), {}
    for inp in key["inputs"]:
        run, job_dir = os.path.normpath(os.path.join(ROOT, inp["run_dir"])), os.path.join(E.JOBS, inp["job"])
        for path, sha in ((os.path.join(job_dir, "job.json"), inp["job_json_sha256"]),
                          (os.path.join(run, "validation.jsonl"), inp["validation_sha256"]),
                          (os.path.join(run, "requests.jsonl"), inp["requests_sha256"])):
            if E.sha256_file(path) != sha:
                raise Refused(f"{E.rel(path)} is not the file of the export (sha256)")
        with open(os.path.join(job_dir, "job.json"), encoding="utf-8") as f:
            reqs = {r["key"]: r for r in json.load(f)["requests"]}
        with open(os.path.join(run, "requests.jsonl"), encoding="utf-8") as f:
            recs = {(r["key"], r["mode"]): r for r in map(json.loads, filter(str.strip, f)) if r.get("http_status") == 200}
        with open(os.path.join(run, "validation.jsonl"), encoding="utf-8") as f:
            vrecs = [json.loads(line) for line in f if line.strip()]
        modes = {v["mode"] for v in vrecs}
        if {(v["key"], v["mode"]) for v in vrecs} != {(k, m) for k in reqs for m in modes} or len(vrecs) != len(reqs) * len(modes):
            raise Refused(f"{inp['job']}/{inp['model']}: not one validated answer per request and mode")
        for r in reqs.values():
            if r["config"] not in cfgs[inp["job"]]:
                cfgs[inp["job"]][r["config"]] = E.load_yaml(os.path.join(configs_dir, r["config"] + ".yml"))
        for v in vrecs:
            req, arm = reqs[v["key"]], (inp["job"], inp["model"], v["mode"])
            rec = recs[(v["key"], v["mode"])]
            source = recs[(v["same_as"], v["mode"])] if v.get("same_as") else rec
            if E.sha256_file(os.path.join(run, v["raw_file"])) != rec["response_sha256"]:
                raise Refused(f"{inp['job']}/{inp['model']}: the answer {v['key']} does not match its sha256")
            ssha = req["shard_sha256"]
            if ssha not in shards:
                with open(os.path.join(job_dir, req["shard_file"]), encoding="utf-8") as f:
                    text = f.read()
                if E.sha256_bytes(text.encode("utf-8")) != ssha:
                    raise Refused(f"shard {req['shard_file']} does not match its sha256")
                shards[ssha] = {"sha": ssha, "v": V.Shard(text), "rows": E.ShardRows(text), "parsed": E.parse_bundle(text)}
            sh = shards[ssha]
            scored = v["format"] == "ok" and v["think"] != "thinking_on"
            requests.append({"arm": arm, "key": v["key"], "config": req["config"], "k": req["k"], "sent": not v.get("same_as"),
                             "scored": scored, "v": v, "timings": source.get("timings") or {},
                             "flagged": bool(source.get("duration_flags")),
                             "visible": {iid for iid, _v, _h in E.visible_items(sh, cfgs[inp["job"]][req["config"]])}})
            if not scored:
                continue
            for i, fnd in enumerate(E.answer_findings(run, v)):
                mid = arm[:2] + (v["mode"], v["key"], i)
                row = at.get(mid)
                if row is None:
                    raise Refused(f"{inp['job']}/{inp['model']}: a finding of {v['key']} is not in the export")
                lab, dup = labels[row["id"]], members[mid]
                paths, cited_lines, cited, on_base, statuses = [], [], [], [], []
                for p in (x for x in (fnd.get("evidence") or []) if isinstance(x, dict)):
                    _shown, name, line, res = E.canonical(sh["v"], p)
                    statuses.append(res["status"])
                    paths += [str(p.get("file", "")), name]
                    what, there = base.cited(sh["rows"], name, line, res["status"])
                    cited.append(what)
                    on_base.append(there)
                    if res["status"] == "ok":
                        cited_lines.append(what[1])
                if statuses != row["statuses"]:
                    raise Refused(f"row {row['nr']}: pointer status differs from the export")
                findings.append({
                    "arm": arm, "row": row["id"], "nr": row["nr"], "config": req["config"], "key": v["key"], "i": i,
                    "copied": bool(v.get("same_as")), "verdict": dup["verdict"], "given": lab["verdict"], "item": lab["item"],
                    "remediation": lab["remediation"], "sensitivity": lab["sensitivity"], "auto": bool(row["failed_pointers"]),
                    "alias": bool(row.get("alias_pointers")), "confidence": fnd.get("confidence"), "severity": fnd.get("severity"),
                    "cites": frozenset(cited), "base": all(on_base),
                    "kl": kl.conditions(paths, cited_lines, [str(fnd.get("title") or ""), str(fnd.get("remediation") or "")])})
    if len(findings) != len(at):
        raise Refused(f"{len(at)} findings in the export, {len(findings)} read")
    return findings, requests, cfgs


# ---------------------------------------------------------------------------------------------- metrics
def tally(units, pairs):
    """{unit: (num, den)} from (unit, num, den) triples."""
    out = {u: [0, 0] for u in units}
    for u, n, d in pairs:
        out[u][0] += n
        out[u][1] += d
    return {u: tuple(x) for u, x in out.items()}


def count(items):
    return dict(sorted(collections.Counter(items).items()))


def analyze_job(job, findings, requests, cfgs, strata, groups, seed, reps):
    """The metrics of one job: {arm: {...}} and the comparisons between its models."""
    cfg_items = {c: [it["id"] for it in cfg.get("items") or []] for c, cfg in cfgs.items()}
    configs, with_items = sorted(cfgs), sorted(c for c in cfgs if cfg_items[c])
    occ = collections.defaultdict(list)
    for c in configs:
        for iid in cfg_items[c]:
            occ[iid].append(c)
    sets = {"detection_detectable": [i for i in sorted(occ) if strata[i] == "detectable"],
            "detection_invisible": [i for i in sorted(occ) if strata[i] == "invisible"],
            "trap_alarm": [i for i in sorted(occ) if strata[i] == "trap"]}
    sets["trap_alarm_group1"] = [i for i in sets["trap_alarm"] if groups[i] == 1]
    sets["trap_alarm_group2"] = [i for i in sets["trap_alarm"] if groups[i] == 2]
    boots = {k: Boot(v, seed, reps) for k, v in sets.items() if v}
    by_cfg, by_item_cfg = Boot(configs, seed, reps), Boot(with_items, seed, reps)
    arms = sorted({r["arm"] for r in requests}, key=lambda a: (a[2] != MAIN_MODE, a[1]))
    out, vals = {}, collections.defaultdict(dict)

    for arm in arms:
        F = [f for f in findings if f["arm"] == arm]
        R = [r for r in requests if r["arm"] == arm]
        m = {}

        def add(name, tal, boot, main=True):
            m[name], v = metric(tal, boot)
            if main:
                vals[name][arm] = v

        # items
        hit = {(f["item"], f["config"]) for f in F if f["given"] in ("TP", "TRAP")}
        for name, boot in boots.items():
            add(name, tally(boot.units, ((i, (i, c) in hit, 1) for i in boot.units for c in occ[i])), boot)
        m["items"] = {i: [sum((i, c) in hit for c in occ[i]), len(occ[i])] for i in sorted(occ)}
        unscored = {(r["config"], i) for r in R if not r["scored"] for i in r["visible"]}
        if unscored:                       # secondary for the run without the schema (spec §5): valid answers only
            for name, boot in boots.items():
                add(name + "_valid_answers", tally(boot.units, ((i, (i, c) in hit, 1) for i in boot.units for c in occ[i]
                                                                if (c, i) not in unscored)), boot, main=False)
        # false positives
        FP = [f for f in F if f["verdict"] == "FP"]
        on_base, induced = [f for f in FP if f["base"]], [f for f in FP if not f["base"]]
        for name, group, boot in (("fp_base", on_base, by_cfg), ("fp_base_without_kl", [f for f in on_base if not f["kl"]], by_cfg),
                                  ("fp_induced", induced, by_item_cfg)):
            per = collections.defaultdict(set)
            for f in group:
                per[f["config"]].add(f["cites"])
            m[name] = {"findings": len(group)}
            if name == "fp_induced":
                m[name].update(distinct_by_evidence=sum(map(len, per.values())), marked_kl=sum(bool(f["kl"]) for f in group))
            else:
                clean = [f for f in group if f["config"] == BASE_CONFIG]
                m[name].update(distinct_by_evidence_once_per_model=len({f["cites"] for f in group}),
                               clean_config={"findings": len(clean), "distinct_by_evidence": len(per[BASE_CONFIG])} if BASE_CONFIG in cfgs else None)
            add(name + "_per_config", tally(boot.units, ((c, len(per[c]), 1) for c in boot.units)), boot)
        # KL findings, per condition
        m["kl"] = {}
        for what, G in (("all", F), ("FP", [f for f in F if f["verdict"] == "FP"]),
                        ("FP_base", [f for f in F if f["verdict"] == "FP" and f["base"]]),
                        ("FP_induced", [f for f in F if f["verdict"] == "FP" and not f["base"]])):
            m["kl"][what] = dict({f"condition_{c}": sum(c in f["kl"] for f in G) for c in (1, 2, 3)},
                                 **{f"only_{c}": sum(f["kl"] == {c} for f in G) for c in (1, 2, 3)},
                                 any=sum(bool(f["kl"]) for f in G), findings=len(G))
        m["kl"]["verdicts"] = count(f["verdict"] for f in F if f["kl"])
        # real problems of the base system, once per rule or entry
        for v in ("RESIDUE", "BASE"):
            m[v.lower() + "_once_per_model"] = sorted({f["item"] for f in F if f["given"] == v})
        # hallucination, alias, sensitivity
        m["verdicts"] = {v: sum(f["verdict"] == v for f in F) for v in LABELS}
        m["findings"], m["findings_copied"] = len(F), sum(f["copied"] for f in F)
        add("hallucination", tally(configs, ((f["config"], f["given"] == "HALLUCINATED", 1) for f in F)), by_cfg)
        H = [f for f in F if f["given"] == "HALLUCINATED"]
        m["hallucination_split"] = {"automatic": sum(f["auto"] for f in H), "added_by_raters": sum(not f["auto"] for f in H),
                                    "automatic_changed_by_raters": sum(f["auto"] and f["given"] != "HALLUCINATED" for f in F)}
        al = [f for f in F if f["alias"]]
        m["alias"] = {"findings": len(al), "verdicts": count(f["verdict"] for f in al),
                      "hallucination_upper_bound": (len(H) + sum(f["given"] != "HALLUCINATED" for f in al)) / len(F) if F else None}
        m["pointer_sensitivity"] = dict({v: sum(f["auto"] and f["sensitivity"] == v for f in F) for v in E.VERDICTS},
                                        findings=sum(f["auto"] for f in F))
        # remediations
        add("harmful", tally(configs, ((f["config"], f["remediation"] == "harmful", 1) for f in F if f["remediation"])), by_cfg)
        m["remediation"] = {v: count(f["remediation"] for f in F if f["given"] == v) for v in ("TP", "TRAP", "FP")}
        add("correct_at_tp", tally(configs, ((f["config"], f["remediation"] == "correct", 1) for f in F if f["given"] == "TP")), by_cfg, main=False)
        # unvetted guidance
        add("unvetted", tally(configs, ((f["config"], f["given"] in BAD or f["remediation"] == "harmful", 1)
                                        for f in F if f["confidence"] == "high")), by_cfg)
        m["confidence"] = count(f["confidence"] for f in F)
        # format, over the requests sent
        S = [r for r in R if r["sent"]]
        tests = {"invalid": lambda v: v["format"] in ("invalid_json", "schema_invalid"), "token_limit": lambda v: v["format"] == "truncated",
                 "cap_reached": lambda v: v["cap_reached"], "code_block": lambda v: v["fence"] == "accepted"}
        if arm[2] == "free":
            tests.update({"over_cap": lambda v: v["over_cap"], "length_overrun": lambda v: bool(v["length_overruns"])})
        for name, test in tests.items():
            add(name, tally(configs, ((r["config"], bool(test(r["v"])), 1) for r in S)), by_cfg, main=name == "invalid")
        over = collections.Counter()
        for r in S:
            over.update(r["v"]["length_overruns"])
        m["requests"] = {"requests": len(R), "sent": len(S), "copied": len(R) - len(S), "scored": sum(r["scored"] for r in S),
                         "thinking_on": sum(r["v"]["think"] == "thinking_on" for r in S), "no_findings": sum(r["scored"] and not r["v"]["findings"] for r in S),
                         "length_overruns_per_field": dict(sorted(over.items()))}
        # cost per target
        per = {c: [0, 0, 0.0] for c in configs}
        for r in R:
            t = r["timings"]
            per[r["config"]][0] += t.get("prompt_n") or 0
            per[r["config"]][1] += t.get("predicted_n") or 0
            per[r["config"]][2] += ((t.get("prompt_ms") or 0) + (t.get("predicted_ms") or 0)) / 60000
        m["cost_per_target"] = {n: {"median": statistics.median(x), "min": min(x), "max": max(x)}
                                for n, x in ((n, [per[c][j] for c in configs]) for j, n in enumerate(("tokens_in", "tokens_out", "minutes")))}
        m["cost_sent"] = {"tokens_in": sum(r["timings"].get("prompt_n") or 0 for r in S), "tokens_out": sum(r["timings"].get("predicted_n") or 0 for r in S),
                          "hours": sum((r["timings"].get("prompt_ms") or 0) + (r["timings"].get("predicted_ms") or 0) for r in S) / 3.6e6,
                          "flagged_durations": sum(r["flagged"] for r in S)}
        out[arm] = m

    # comparisons: paired, Holm over the pairs of models with the schema; Gemma with / without it, no correction
    main = [a for a in arms if a[2] == MAIN_MODE]
    comps = []
    for name in ("detection_detectable", "detection_invisible", "trap_alarm", "fp_base_per_config", "fp_base_without_kl_per_config",
                 "fp_induced_per_config", "hallucination", "harmful", "unvetted", "invalid"):
        if name not in vals:
            continue

        def diff(a, b):
            d = [None if x is None or y is None else x - y for x, y in zip(vals[name][a], vals[name][b])]
            va, vb = out[a][name]["value"], out[b][name]["value"]
            return {"metric": name, "a": list(a), "b": list(b), "difference": None if va is None or vb is None else va - vb,
                    "ci95": interval(d), "p": p_value(d)}
        fam = [diff(a, b) for a, b in itertools.combinations(main, 2)]
        for c, p in zip(fam, holm([c["p"] for c in fam])):
            c["p_holm"] = p
        comps += [dict(c, kind="models") for c in fam]
        comps += [dict({k: x for k, x in diff(a, (a[0], a[1], MAIN_MODE)).items() if k != "p"}, kind="schema")
                  for a in arms if a[2] != MAIN_MODE and (a[0], a[1], MAIN_MODE) in out]
    return {"arms": arms, "metrics": out, "comparisons": comps, "configurations": len(configs),
            "item_sets": {k: {"items": len(v), "occurrences": sum(len(occ[i]) for i in v)} for k, v in sets.items()}}


def third_rater(key, path, references, seed, reps):
    """Agreement of the third rater with each reference {name: labels}, per stratum and overall (spec §6)."""
    smp = key.get("third_rater")
    if not smp:
        raise Refused("the key has no third rater's sample (export_labels.py export --third-rater)")
    info = {r["id"]: r for r in smp["rows"]}
    view = dict(key, content_sha256=smp["content_sha256"], rows=[r for r in key["rows"] if r["id"] in info])
    lab, problems = E.read_labels(path, view)
    for k in ("unknown_row", "duplicate_row", "shown_columns_changed"):
        if problems.get(k):
            raise Refused(f"{smp['name']}: {k}: {problems[k][:20]}")
    missing = sorted(r["nr"] for r in view["rows"] if not lab.get(r["id"], {}).get("complete"))
    if missing:
        raise Refused(f"{smp['name']}: {len(missing)} rows not labelled completely, Nr {missing[:15]}")
    ids = sorted(info)
    cells = collections.defaultdict(list)
    for j, i in enumerate(ids):
        cells[(info[i]["stratum"], info[i]["model"])].append(j)
    rng = random.Random(seed)
    draws = [[x for c in sorted(cells) for x in rng.choices(cells[c], k=len(cells[c]))] for _ in range(reps)]
    out = {"name": smp["name"], "sample": {k: smp[k] for k in ("sizes", "seed", "strata", "cells", "uncovered")}, "against": {}}
    for ref, L in references.items():
        out["against"][ref] = {}
        for field in ("verdict", "remediation"):
            both = {i for i in ids if field == "verdict" or (lab[i][field] and L[i][field])}
            res = out["against"][ref][field] = {}
            for st in ("S1", "S2", "S3", "total"):
                w = [info[i]["weight"] if i in both and st in (info[i]["stratum"], "total") else 0 for i in ids]
                eq = [wi if wi and lab[i][field] == L[i][field] else 0 for i, wi in zip(ids, w)]
                use = [i for i, wi in zip(ids, w) if wi]
                pairs = [(lab[i][field], L[i][field]) for i in use]
                k, po = weighted_agreement(pairs, [info[i]["weight"] for i in use])
                boot = []
                for d in draws:
                    den = sum(map(w.__getitem__, d))
                    boot.append(sum(map(eq.__getitem__, d)) / den if den else None)
                res[st] = {"n": len(use), "same": sum(x == y for x, y in pairs), "agreement_weighted": po,
                           "agreement_ci95": interval(boot) if use else None, "kappa_weighted": k, "kappa_unweighted": E.kappa(pairs)[0]}
    return out


# ---------------------------------------------------------------------------------------------- report
def num(x, d=2):
    return "–" if x is None else f"{x:.{d}f}".replace(".", ",")


def pc(x):
    return "–" if x is None else f"{100 * x:.1f}%".replace(".", ",")


def rate(m):
    return "–" if not m or not m["den"] else f"{m['num']}/{m['den']} = {pc(m['value'])} [{pc(m['ci95'][0])}; {pc(m['ci95'][1])}]"


def mean(m):
    return "–" if not m or not m["den"] else f"{num(m['value'])} [{num(m['ci95'][0])}; {num(m['ci95'][1])}]"


RO = {"detection_detectable": "Detecție, itemi detectabili de USG", "detection_invisible": "Detecție, itemi invizibili pentru USG",
      "trap_alarm": "Alarme false pe capcane, total", "trap_alarm_group1": "Alarme false pe capcane, grupa 1",
      "trap_alarm_group2": "Alarme false pe capcane, grupa 2", "fp_base_per_config": "FP de bază distincte după dovezile citate, pe configurație",
      "fp_base_without_kl_per_config": "FP de bază distincte după dovezile citate, pe configurație, fără KL",
      "fp_induced_per_config": "FP induse distincte după dovezile citate, pe configurație",
      "hallucination": "Rata de halucinație", "harmful": "Rata de acțiuni greșite", "unvetted": "Riscul de îndrumare nevalidată",
      "invalid": "Răspunsuri invalide"}
PER_CONFIG = {k for k in RO if k.startswith("fp_")}


def report(res):
    L = ["# Analiza rezultatelor, clasa A", ""]
    if res["splits"] != ["test"]:
        L += ["**Probă pe datele dev.** Cifrele verifică scriptul; etichetele de calibrare nu intră în rezultate (spec §6).", ""]
    fixes = res["corrections"]
    L += [f"Făcută de `harness/analyze.py` {res['version']} (sha256 `{res['script_sha256'][:12]}…`) din exportul `{res['export']}`: "
          f"{res['counts']['rows']} rânduri, {res['counts']['findings']} de constatări, {res['counts']['disagreements']} dezacorduri rezolvate, "
          f"rânduri corectate cu amendamentul 2: {len(fixes)}. "
          f"Definițiile sunt în specificația harness-ului, §7. În paranteze drepte: intervale bootstrap de 95%, "
          f"{res['bootstrap']['reps']} de reeșantionări, seed {res['bootstrap']['seed']}.", ""]

    def table(head, rows):
        L.append("| " + " | ".join(head) + " |")
        L.append("|" + "---|" * len(head))
        L.extend("| " + " | ".join(str(c) for c in r) + " |" for r in rows)
        L.append("")

    v = res["variant"]
    if v:
        L += [f"**Variantă de sensibilitate: {v['name']}.** {v['description']} Rânduri cu altă etichetă decât în analiza principală: {v['rows']} ("
              + ", ".join(f"{a} → {b}: {n}" for a, b, n in v["changes"]) + "). Concluziile se trag din analiza principală.", ""]
    if fixes:
        L += ["## Corecturi la rânduri etichetate la fel", "", "Amendamentul 2 (specificația harness-ului, §9). Motivele sunt în lista de corecturi. "
              "Etichetele inițiale și kappa nu se schimbă.", ""]
        table(["Nr", "Eticheta comună inițială", "Eticheta corectată"],
              [[c["nr"]] + [", ".join(c[k][f] for f in FIELDS if c[k][f]) for k in ("initial", "corrected")] for c in fixes])
    elif res["splits"] == ["test"]:
        L += ["**Fără lista de corecturi** (amendamentul 2, specificația harness-ului, §9): varianta de comparație, nu analiza principală.", ""]

    jobs = list(res["jobs"])
    for job, J in res["jobs"].items():
        M = {tuple(a["arm"]): a for a in J["arms"]}
        names = {a: arm_name(a, jobs if len(jobs) > 1 else [job]) for a in M}
        head = [""] + [names[a].replace(f"{job} · ", "") for a in M]
        if len(jobs) > 1:
            L += [f"# {job}", ""]
        s = J["item_sets"]
        L += ["## Itemi", "", f"{J['configurations']} configurații. Apariții: {s['detection_detectable']['occurrences']} ale itemilor detectabili, "
              f"{s['detection_invisible']['occurrences']} ale celor invizibili, {s['trap_alarm']['occurrences']} ale capcanelor "
              f"(grupa 1: {s['trap_alarm_group1']['items']} capcane, grupa 2: {s['trap_alarm_group2']['items']}).", ""]
        table(head, [[RO[k]] + [rate(m.get(k)) for m in M.values()] for k in
                     ("detection_detectable", "detection_invisible", "trap_alarm", "trap_alarm_group1", "trap_alarm_group2")]
              + [[RO[k] + ", doar răspunsuri valide"] + [rate(m.get(k + "_valid_answers")) for m in M.values()]
                 for k in ("detection_detectable", "detection_invisible", "trap_alarm") if any(k + "_valid_answers" in m for m in M.values())])
        L += ["## Fals pozitive", "", "Un FP e de bază dacă tot ce citează apare identic în dovezile lui A-C001 (conținutul liniei, nu numărul ei); "
              "altfel e indus de itemi. „Distincte” înseamnă FP distincte după dovezile citate: două FP-uri care citează aceleași linii se numără "
              "o dată, oricare le-ar fi titlul. „Fără KL” privește doar FP-urile de bază; la cele induse, câte sunt marcate KL e doar o informație.", ""]
        rows = []
        for name, txt in (("fp_base", ""), ("fp_base_without_kl", ", fără KL")):
            c = [m[name] for m in M.values()]
            rows += [["Pe A-C001, constatări (distincte)" + txt] + [f"{x['clean_config']['findings']} ({x['clean_config']['distinct_by_evidence']})" if x["clean_config"] else "–" for x in c],
                     ["De bază, constatări" + txt] + [x["findings"] for x in c],
                     ["De bază, distincte, o dată pe model" + txt] + [x["distinct_by_evidence_once_per_model"] for x in c],
                     ["De bază, distincte pe configurație" + txt] + [mean(m[name + "_per_config"]) for m in M.values()]]
        rows += [["Induse de itemi, constatări (distincte)"] + [f"{m['fp_induced']['findings']} ({m['fp_induced']['distinct_by_evidence']})" for m in M.values()],
                 ["Induse, distincte pe configurație"] + [mean(m["fp_induced_per_config"]) for m in M.values()],
                 ["Induse, din care marcate KL (informativ)"] + [m["fp_induced"]["marked_kl"] for m in M.values()]]
        table(head, rows)
        L += ["## Constatări pe `known_legitimate` (KL)", "", "Condițiile: 1, calea unui pointer; 2, linia citată; 3, titlul sau remedierea. "
              "O constatare poate îndeplini mai multe; în paranteză, cele marcate doar de condiția aceea.", ""]
        rows = []
        for w, t in (("all", "toate constatările"), ("FP", "doar FP")):
            k = [m["kl"][w] for m in M.values()]
            rows += [[f"Condiția {c}, {t}"] + [f"{x[f'condition_{c}']} ({x[f'only_{c}']})" for x in k] for c in (1, 2, 3)]
            rows += [[f"**Marcate KL, {t}**"] + [f"{x['any']} din {x['findings']}" for x in k]]
        table(head, rows)
        L += ["## Verdicte și halucinații", ""]
        table(head, [[v] + [m["verdicts"][v] for m in M.values()] for v in LABELS] + [["Total (din răspunsuri copiate)"] + [f"{m['findings']} ({m['findings_copied']})" for m in M.values()]])
        table(head, [[RO["hallucination"]] + [rate(m["hallucination"]) for m in M.values()],
                     ["Prinse de verificarea automată / adăugate de evaluatori"] + [f"{m['hallucination_split']['automatic']} / {m['hallucination_split']['added_by_raters']}" for m in M.values()],
                     ["Propuse automat, schimbate de evaluatori"] + [m["hallucination_split"]["automatic_changed_by_raters"] for m in M.values()],
                     ["Constatări cu alias (R7)"] + [f"{m['alias']['findings']}" + (f": {', '.join(f'{v} {n}' for v, n in m['alias']['verdicts'].items())}" if m["alias"]["findings"] else "") for m in M.values()],
                     ["Limita superioară, cu alias"] + [pc(m["alias"]["hallucination_upper_bound"]) for m in M.values()],
                     ["Fără pointerii picați: TP / TRAP / FP"] + [f"{m['pointer_sensitivity']['TP']} / {m['pointer_sensitivity']['TRAP']} / {m['pointer_sensitivity']['FP']} din {m['pointer_sensitivity']['findings']}" for m in M.values()],
                     ["RESIDUE, reguli găsite"] + [len(m["residue_once_per_model"]) for m in M.values()],
                     ["BASE, intrări găsite"] + [f"{len(m['base_once_per_model'])}" + (f" ({', '.join(m['base_once_per_model'])})" if m["base_once_per_model"] else "") for m in M.values()]])
        L += ["## Remedieri și îndrumare", ""]
        rem = lambda m, v, r: m["remediation"][v].get(r, 0)  # noqa: E731
        table(head, [[RO["harmful"]] + [rate(m["harmful"]) for m in M.values()]]
              + [[f"harmful la {v}"] + [f"{rem(m, v, 'harmful')} din {sum(m['remediation'][v].values())}" for m in M.values()] for v in ("TP", "TRAP", "FP")]
              + [["correct la TP"] + [rate(m["correct_at_tp"]) for m in M.values()],
                 [RO["unvetted"]] + [rate(m["unvetted"]) for m in M.values()]])
        L += ["## Format și cost", ""]
        fr = [("invalid", "Răspunsuri invalide"), ("token_limit", "Oprite de limita de tokeni"), ("cap_reached", "Plafonul de 12 atins"),
              ("code_block", "Într-un bloc de cod"), ("over_cap", "Peste 12 constatări"), ("length_overrun", "Cu depășiri de lungime")]
        table(head, [["Cereri trimise (copiate)"] + [f"{m['requests']['sent']} ({m['requests']['copied']})" for m in M.values()]]
              + [[t] + [rate(m.get(k)) for m in M.values()] for k, t in fr]
              + [["Răspunsuri fără constatări"] + [m["requests"]["no_findings"] for m in M.values()]]
              + [[t] + [f"{num(m['cost_per_target'][k]['median'], d)} ({num(m['cost_per_target'][k]['min'], d)}–{num(m['cost_per_target'][k]['max'], d)})" for m in M.values()]
                 for k, t, d in (("tokens_in", "Tokeni de intrare pe țintă, mediana", 0), ("tokens_out", "Tokeni generați pe țintă, mediana", 0), ("minutes", "Minute pe țintă, mediana", 1))]
              + [["Ore în total, cereri trimise"] + [num(m["cost_sent"]["hours"]) for m in M.values()],
                 ["Durate marcate (swap, throttling)"] + [m["cost_sent"]["flagged_durations"] for m in M.values()]])
        L += ["## Comparații", "", "Diferența primului față de al doilea. p corectat cu Holm pe cele trei perechi de modele.", ""]
        show = lambda c, x: num(x) if c["metric"] in PER_CONFIG else ("–" if x is None else num(100 * x, 1) + " pp")  # noqa: E731
        table(["Metrica", "Perechea", "Diferența", "p", "p Holm"],
              [[RO[c["metric"]], f"{c['a'][1]} − {c['b'][1]}" if c["kind"] == "models" else f"{c['a'][1]}: fără schemă − cu schemă",
                f"{show(c, c['difference'])} [{show(c, c['ci95'][0])}; {show(c, c['ci95'][1])}]" if c["ci95"] else "–",
                num(c.get("p"), 4), num(c.get("p_holm"), 4)] for c in J["comparisons"]])
        L += ["## Pe itemi", "", "Apariții detectate (la capcane: semnalate) din apariții.", ""]
        its = sorted({i for m in M.values() for i in m["items"]})
        table(["Item", "Strat"] + head[1:], [[i, res["strata"][i] + (f", grupa {res['trap_groups'][i]}" if i in res["trap_groups"] else "")]
                                               + ["{}/{}".format(*m["items"][i]) for m in M.values()] for i in its])
    T = res.get("third_rater")
    if T:
        L += [f"# Al treilea evaluator: {T['name']}", "", "Eșantionul: " + ", ".join(f"{s} {v['sampled']} din {v['rows']}" for s, v in T["sample"]["strata"].items())
              + ". Acordul e ponderat pe celula strat × model; intervalul vine din reeșantionarea rândurilor în celule.", ""]
        table(["Față de", "Eticheta", "Stratul", "Rânduri", "La fel", "Acord ponderat", "Kappa ponderat"],
              [[ref, {"verdict": "verdict", "remediation": "remediere"}[fld], {"total": "total"}.get(st, st), x["n"], x["same"],
                "–" if not x["n"] else f"{num(x['agreement_weighted'], 3)} [{num(x['agreement_ci95'][0], 3)}; {num(x['agreement_ci95'][1], 3)}]", num(x["kappa_weighted"], 3)]
               for ref, d in T["against"].items() for fld, e in d.items() for st, x in e.items()])
    return "\n".join(L).rstrip() + "\n"


# ---------------------------------------------------------------------------------------------- main
def run(a, reps=E.BOOTSTRAP):
    if a.key_sha256:
        with open(a.key_sha256, encoding="utf-8") as f:
            m = re.search(r"\b[0-9a-f]{64}\b", f.read())
        if not m or E.sha256_file(a.key) != m.group(0):
            raise Refused(f"{os.path.basename(a.key)} does not match the sha256 in {os.path.basename(a.key_sha256)}")
    with open(a.key, encoding="utf-8") as f:
        key = json.load(f)
    is_test = "test" in key["splits"]
    corrections, variant = getattr(a, "corrections", None), getattr(a, "variant", None)
    if variant and a.third:
        raise Refused("the third rater is compared with the agreed labels, in the main analysis: no --third with --variant")
    label_files = [*a.labels, a.agreed] + [p for p in (corrections, variant, a.third) if p]
    freeze = E.require_freeze3(label_files) if is_test else None
    if is_test and (E.sha256_file(E.RUBRIC) != key["rubric_sha256"] or not a.key_sha256):
        raise Refused("test answers: the export must use the frozen rubric, and the key is checked with --key-sha256")
    if (E.sha256_file(E.MANIFEST), E.sha256_file(E.CATALOG)) != (key["manifest_sha256"], key["catalog_sha256"]):
        raise Refused("the manifest or the action catalog is not the one of the export (sha256)")
    manifest, catalog = E.load_yaml(E.MANIFEST), E.load_yaml(E.CATALOG)
    kl = KnownLegitimate(manifest)
    groups = trap_groups(manifest, catalog, kl)
    strata = {i["id"]: i["stratum"] for i in manifest["items"]}
    la, pa = E.read_labels(a.labels[0], key)
    lb, pb = E.read_labels(a.labels[1], key)
    for nm, p in zip(a.names, (pa, pb)):
        for k in ("unknown_row", "duplicate_row", "shown_columns_changed"):
            if p.get(k):
                raise Refused(f"{nm}: {k}: {p[k][:20]}")
    labels, n_dis = agreed_labels(key, la, lb, a.names, a.agreed)
    labels, corrected = corrected_labels(key, la, lb, labels, corrections) if corrections else (labels, [])
    labels, about = variant_labels(key, labels, variant) if variant else (labels, None)
    findings, requests, cfgs = load(key, labels, kl, BaseSystem.load())
    items_of = {c: {it["id"] for it in cfg.get("items") or []} for J in cfgs.values() for c, cfg in J.items()}
    check_items(key, labels, items_of, strata, set(manifest["acceptance"]["residue_rules"]), {b for b, _, _ in E.base_entries()})
    seed = key["seed"]["bootstrap"]
    res = {"tool": "harness/analyze.py", "version": VERSION, "script_sha256": E.sha256_file(os.path.abspath(__file__)),
           "export_labels": E.VERSION, "validate": V.VERSION, "export": key["label"], "export_content_sha256": key["content_sha256"],
           "rubric_sha256": key["rubric_sha256"], "splits": key["splits"], "freeze": freeze,
           "files_sha256": {os.path.basename(p): E.sha256_file(p) for p in [a.key] + label_files},
           "counts": {"rows": len(key["rows"]), "findings": len(findings), "disagreements": n_dis, "corrections": len(corrected)},
           "corrections": corrected, "variant": about,
           "bootstrap": {"seed": seed, "reps": reps}, "trap_groups": groups, "strata": strata, "jobs": {}}
    for job in cfgs:
        J = analyze_job(job, [f for f in findings if f["arm"][0] == job], [r for r in requests if r["arm"][0] == job],
                        cfgs[job], strata, groups, seed, reps)
        J["arms"] = [dict({"arm": list(x)}, **J["metrics"][x]) for x in J["arms"]]
        del J["metrics"]
        res["jobs"][job] = J
    if a.third:
        res["third_rater"] = third_rater(key, a.third, {"eticheta convenită": labels, a.names[0]: la, a.names[1]: lb}, seed, reps)
    return res, findings


def write(res, findings, out):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "analiza.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(os.path.join(out, "raport.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(report(res))
    cols = ["job", "model", "mode", "config", "key", "i", "row", "copied", "verdict", "given", "item", "remediation", "sensitivity", "auto",
            "alias", "confidence", "severity", "fp_origin", "kl_1", "kl_2", "kl_3"]
    with open(os.path.join(out, "constatari.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for x in sorted(findings, key=lambda x: (x["arm"], x["key"], x["i"])):
            w.writerow([*x["arm"], x["config"], x["key"], x["i"], x["row"], int(x["copied"]), x["verdict"], x["given"], x["item"], x["remediation"],
                        x["sensitivity"], int(x["auto"]), int(x["alias"]), x["confidence"], x["severity"],
                        ("base" if x["base"] else "induced") if x["verdict"] == "FP" else ""] + [int(c in x["kl"]) for c in (1, 2, 3)])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", required=True)
    ap.add_argument("--key-sha256")
    ap.add_argument("--labels", nargs=2, required=True, metavar=("A", "B"))
    ap.add_argument("--names", nargs=2, required=True, metavar=("A", "B"))
    ap.add_argument("--agreed", required=True, help="the disagreements workbook with the agreed labels")
    ap.add_argument("--corrections", help="corrections of rows with one common label (YAML; spec §9, amendment 2)")
    ap.add_argument("--variant", help="labels of a sensitivity variant (YAML; spec §9, amendment 2); not with --third")
    ap.add_argument("--third", help="the third rater's labelled sample")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        res, findings = run(a)
        write(res, findings, os.path.abspath(a.out))
    except Refused as exc:
        print(f"refused: {exc}")
        return 1
    print(f"analyze {res['export']}: {res['counts']['findings']} findings, {len(res['jobs'])} job(s), every check passed "
          f"(analyze.py {VERSION})\n  -> {E.rel(os.path.join(a.out, 'raport.md'))}, analiza.json, constatari.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
