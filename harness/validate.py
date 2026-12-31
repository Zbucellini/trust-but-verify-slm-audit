#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - format validation and pointer check of a Pi run (harness spec §5, §6)

  validate.py --job harness/jobs/<ID> RUN_DIR [RUN_DIR ...]

RUN_DIR is <results>/<job>/<model>/<mode>, as written by pi_client.py. For every answered
request it writes one line to RUN_DIR/validation.jsonl and prints counts only, never response
content, so it can run before blinded labelling.

Per response (spec §5):
  - think:     a <think>…</think> block at the start is removed for validation only when it is
               empty (protocol §8 [P], Qwen3.5 with -rea off); a block with content marks the
               cell "thinking_on", not scored
  - format:    ok | invalid_json | schema_invalid (schema-raspuns-v0.json, the if/then rules
               included) | truncated (finish_reason "length"). Invalid responses are format
               failures, never retried. Spec §5 [A, 2026-12-04]: a truncated response is "stopped
               by the token limit", reported apart and not counted with the invalid ones (a limit
               of the setup, not a failure of the model); never retried, and its findings are not
               read up to the last complete one (that is done only in diag_cap_report.py)
  - fence:     spec §6 [A, 2026-12-03]: one code block around the whole answer is accepted. The
               answer starts with ``` or ```json and ends with ```, with only whitespace outside;
               its content is validated like any answer. Any other deviation (text before or after
               the block, two blocks, another language tag, ```JSON included) stays invalid_json.
               fence = none (plain JSON, or no ``` at all) | accepted | rejected (``` present, but
               not as the one accepted block). Counted per run, i.e. per model and mode, apart
               from the format counts
  - length:    spec §5 [A, 2026-12-03], the run without the schema (mode free) only: a value
               longer than its maxLength, in any field, no longer makes the answer invalid. The
               overruns are counted per field (length_overruns, e.g. findings/*/title: 2) and the
               text is left as it is. Structural deviations stay format failures (unreadable JSON,
               a missing required field, a wrong type, a value outside an enum, an evidence list
               out of its bounds). With the schema (mode constrained) the grammar allows no
               overrun, and any schema error is schema_invalid.
               D-H1 rates, per run and mode: invalid (format invalid_json or schema_invalid), code
               block (fence accepted), length overrun (at least one overrun); stopped by the token
               limit and more than 12 findings are given beside them
  - cap:       spec §5 [A, 2026-12-04]: the cap stays 12; cap_reached when the answer has exactly 12
               findings (after the cut below); the results report, per model, how often the cap is
               reached. Spec §5 [A, 2026-12-07], mode free only: an answer with more than 12
               findings is not invalid; the first 12 are kept and checked, the rest dropped, and
               the answer is marked over_cap, with dropped_after_cap (the number dropped), reported
               apart, as the grammar does in mode constrained. In mode constrained more than 12
               findings stays schema_invalid, marked over_cap (the grammar should not allow it)
  - shard_id:  whether the answer copied the shard id of its request
  - loop:      the answer hit the token limit, or a 50-character piece of it repeats 4 times or more
Per finding (spec §6, the automatic step, rules agreed with the advisor 2026-12-02): whether a
pointer exists is judged apart from what the finding claims. Each evidence pointer {file, line}
is checked against the shard the model received:
  ok              the file has a content block (or the cmd: section is named) in the shard, with
                  that line number
  line_absent     the file block or section is there, the line number is not
  file_absent     the path appears nowhere in the shard, or a bare name matches nothing in it
  metadata_only   the path has no numbered lines of its own, but the shard shows its metadata:
                  as a file header (for example unmodified from its package) or as the first field
                  of a line in a metadata listing (stat-unit-executables, stat-sensitive-files,
                  writable-paths)
  mentioned_only  the path appears only elsewhere: in a directive or other line of another file,
                  in a section name, as the prefix of other paths, in a non-metadata listing; the
                  shard shows neither its content nor its rights
  name_ambiguous  a name without a leading "/" (bare or partial) ends more than one path of the shard
  name_unmatched  such a name ends no path of the shard but occurs in its text
A name without a leading "/" that ends exactly one path of the shard (the paths shown, the
listed paths and their parent directories) is resolved to it automatically and checked as that
path; the pointer is marked "resolved".
Alias, rubric §1 R7 [A, 2026-12-15], from 0.7.0: /etc/passwd and cmd:getent-passwd, /etc/group and
cmd:getent-group are the same source. A pointer with a line to /etc/passwd (/etc/group), cited as
such or as a name resolved to it, is checked against the getent section as the shard shows it (the
collector sorts getent's output, so the line is not the one in /etc/passwd on the system), when
the shard has that section and no numbered lines of /etc/passwd itself. The pointer is marked
"resolved" and "alias" (finding marker name_resolved, plus alias), and keeps the status it would
have had without the alias (status_without_alias); the finding keeps the proposal it would have had
without it (auto_without_alias), for the per-model report of the rubric. /etc/shadow and
/etc/gshadow get no alias: their content is not collected.
A finding with at least one file_absent or line_absent pointer is proposed HALLUCINATED, and
the indices of the failed pointers are kept (failed_pointers), so the evaluators can also give
the label it would have without them, for the sensitivity analysis (rubrica-etichetare.md §1).
Any other finding with a metadata_only, mentioned_only, name_ambiguous or name_unmatched
pointer goes to the evaluators with those markers. validation.jsonl keeps statuses and indices
only, not the cited paths.
Reused answers, from 0.7.0: a request of a test job identical to an earlier one of the same job
(same messages, prepare_job.py 0.2.0 "same_as") is sent once; pi_client.py 0.4.0 copies its answer
to the other request and marks the record "same_as". Each copy is validated against its own
configuration's shard and carries same_as in validation.jsonl, so the analysis can count the answer
once where the unit is the request.
"""
import argparse, collections, json, os, posixpath, re, sys

import jsonschema

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "schema-raspuns-v0.json")
VERSION = "0.7.1"
CAP = 12                     # findings.maxItems, spec §5 [A, 2026-12-04]

THINK = re.compile(r"^\s*<think>(.*?)</think>\s*", re.S)
SECTION = re.compile(r"^=== \[([^\]]+)\] ===")
FILE_HDR = re.compile(r"^--- (\S+) \[")
NUM = re.compile(r"^(\d+)\| ")


# Listings whose lines are "<path> <mode> <owner:group> ...": they show a path's metadata.
METADATA_LISTINGS = ("cmd:stat-unit-executables", "cmd:stat-sensitive-files", "cmd:writable-paths")
FAILED = ("file_absent", "line_absent")
# Rubric §1, R7 [A, 2026-12-15]: the same source as the getent section the collector writes (sorted).
ALIAS = {"/etc/passwd": "cmd:getent-passwd", "/etc/group": "cmd:getent-group"}
REVIEW = ("metadata_only", "mentioned_only", "name_ambiguous", "name_unmatched")


def path_in_text(path, text):
    """The path as a whole path anywhere in the shard; a directory also matches as the prefix of a path under it."""
    return re.search(r"(?<![\w./-])" + re.escape(path.rstrip("/")) + r"(?![\w.-])", text) is not None


def name_in_text(name, text):
    return re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w.-])", text) is not None


class Shard:
    def __init__(self, text):
        self.text = text
        self.lines = {}      # file path or cmd: section -> its line numbers (a header-only file: empty)
        self.listed = set()  # paths whose metadata a listing line shows
        cur = None
        for line in text.splitlines():
            m = SECTION.match(line)
            if m:
                cur = m.group(1) if m.group(1).startswith("cmd:") else None
                if cur:
                    self.lines.setdefault(cur, set())
                continue
            m = FILE_HDR.match(line)
            if m:
                cur = m.group(1)
                self.lines.setdefault(cur, set())
                continue
            m = NUM.match(line)
            if m and cur:
                self.lines[cur].add(int(m.group(1)))
                if cur in METADATA_LISTINGS:
                    self.listed.add(line[m.end():].split(" ", 1)[0])
        shown = {p for p in self.lines if p.startswith("/")} | self.listed
        self.paths = set(shown)
        for p in shown:
            d = posixpath.dirname(p)
            while d and d != "/":
                self.paths.add(d)
                d = posixpath.dirname(d)

    def status(self, f, ln):
        for n in ([f] if f.startswith("cmd:") else [f, "cmd:" + f]):
            if n in self.lines and (self.lines[n] or n.startswith("cmd:")):
                return "ok" if ln in self.lines[n] else "line_absent"
        if f in self.lines or f in self.listed:
            return "metadata_only"
        if f.startswith("/") and path_in_text(f, self.text):
            return "mentioned_only"
        return None

    def alias_of(self, path, ln):
        """The getent section a pointer with a line to /etc/passwd or /etc/group is read in (R7), or None:
        when the shard has that section and shows no numbered lines of the file itself."""
        target = ALIAS.get(path)
        if target and target in self.lines and not self.lines.get(path) \
                and isinstance(ln, int) and not isinstance(ln, bool):
            return target
        return None

    def with_alias(self, path, ln, res):
        target = self.alias_of(path, ln)
        if target is None:
            return res
        return {"status": "ok" if ln in self.lines[target] else "line_absent", "resolved": True,
                "alias": True, "status_without_alias": res["status"]}

    def check(self, ptr):
        f, ln = str(ptr.get("file", "")).strip(), ptr.get("line")
        st = self.status(f, ln)
        if st:
            return self.with_alias(f, ln, {"status": st})
        if f and not f.startswith("/"):
            tail = f[2:] if f.startswith("./") else f
            cands = [p for p in self.paths if p.endswith("/" + tail)]
            if len(cands) == 1:
                return self.with_alias(cands[0], ln, {"status": self.status(cands[0], ln), "resolved": True})
            if len(cands) > 1:
                return {"status": "name_ambiguous", "candidates": len(cands)}
            if name_in_text(f, self.text):
                return {"status": "name_unmatched"}
        return self.with_alias(f, ln, {"status": "file_absent"})


FENCE = "```"
FENCE_JSON = "```json"


def parse(body):
    """(data or None, fence status). Plain JSON first; then the one code block that spec §6 accepts
    [A, 2026-12-03]: starts with ``` or ```json, ends with ```, only whitespace outside."""
    try:
        return json.loads(body), "none"
    except ValueError:
        pass
    s = body.strip()
    if FENCE not in s:
        return None, "none"
    if len(s) >= 2 * len(FENCE) and s.startswith(FENCE) and s.endswith(FENCE):
        inner = s[len(FENCE_JSON):-len(FENCE)] if s.startswith(FENCE_JSON) else s[len(FENCE):-len(FENCE)]
        try:
            return json.loads(inner), "accepted"
        except ValueError:
            pass
    return None, "rejected"


def field_path(err):
    """findings/*/title for an error at findings[3].title"""
    return "/".join("*" if isinstance(p, int) else str(p) for p in err.absolute_path) or "(root)"


def looped(content, finish):
    if finish == "length":
        return True
    counts = collections.Counter(content[i:i + 50] for i in range(0, max(len(content) - 50, 0), 25))
    return bool(counts) and counts.most_common(1)[0][1] >= 4


def validate_run(job_dir, run_dir, validator):
    job = json.load(open(os.path.join(job_dir, "job.json"), encoding="utf-8"))
    reqs = {r["key"]: r for r in job["requests"]}
    shards = {}
    out, tally, ptr_tally = [], collections.Counter(), collections.Counter()
    mode_rates = collections.defaultdict(collections.Counter)
    for line in open(os.path.join(run_dir, "requests.jsonl"), encoding="utf-8"):
        rec = json.loads(line)
        if rec.get("http_status") != 200:
            continue
        req = reqs[rec["key"]]
        if req["shard_file"] not in shards:
            shards[req["shard_file"]] = Shard(open(os.path.join(job_dir, req["shard_file"]), encoding="utf-8").read())
        shard = shards[req["shard_file"]]
        resp = json.load(open(os.path.join(run_dir, rec["raw_file"]), encoding="utf-8"))
        content = resp["choices"][0]["message"].get("content") or ""
        finish = rec.get("finish_reason")
        v = {"key": rec["key"], "mode": rec["mode"], "raw_file": rec["raw_file"], "think": "none",
             "format": "ok", "fence": "none", "schema_errors": 0, "length_overruns": {},
             "over_cap": False, "cap_reached": False, "shard_id_ok": None, "loop": looped(content, finish), "findings": []}
        if rec.get("same_as"):
            v["same_as"] = rec["same_as"]
        body = content
        m = THINK.match(content)
        if m:
            if m.group(1).strip():
                v["think"] = "thinking_on"
            else:
                v["think"] = "empty_removed"
                body = content[m.end():]
        data, v["fence"] = parse(body)
        if data is None:
            v["format"] = "invalid_json"
        if (data is not None and rec["mode"] == "free" and isinstance(data, dict)
                and isinstance(data.get("findings"), list) and len(data["findings"]) > CAP):
            # spec §5 [A, 2026-12-07]: keep the first 12, report the overrun apart
            v["over_cap"], v["dropped_after_cap"] = True, len(data["findings"]) - CAP
            data = dict(data, findings=data["findings"][:CAP])
        if data is not None:
            errs = list(validator.iter_errors(data))
            if rec["mode"] == "free":            # spec §5 [A, 2026-12-03]: length overruns counted apart
                over = collections.Counter(field_path(e) for e in errs if e.validator == "maxLength")
                v["length_overruns"] = dict(sorted(over.items()))
                errs = [e for e in errs if e.validator != "maxLength"]
            v["over_cap"] = v["over_cap"] or any(e.validator == "maxItems" and list(e.absolute_path) == ["findings"]
                                                 and e.validator_value == CAP for e in errs)
            if errs:
                v["format"], v["schema_errors"] = "schema_invalid", len(errs)
            if isinstance(data, dict):
                v["shard_id_ok"] = data.get("shard_id") == req["shard_id"]
                v["cap_reached"] = isinstance(data.get("findings"), list) and len(data["findings"]) == CAP
                # 0.7.1: an answer of the wrong structure (a finding that is not an object, evidence that is not a
                # list, a line that is a list or an object) is schema_invalid above, and is recorded, not a crash
                for i, fnd in enumerate(data["findings"] if isinstance(data.get("findings"), list) else []):
                    ev = fnd.get("evidence") if isinstance(fnd, dict) else None
                    ev = [dict(p, line=None) if isinstance(p.get("line"), (list, dict)) else p
                          for p in (ev if isinstance(ev, list) else []) if isinstance(p, dict)]
                    res = [shard.check(p) for p in ev]
                    failed = [j for j, r in enumerate(res) if r["status"] in FAILED]
                    markers = sorted({r["status"] for r in res if r["status"] in REVIEW}
                                     | ({"name_resolved"} if any(r.get("resolved") for r in res) else set())
                                     | ({"alias"} if any(r.get("alias") for r in res) else set()))
                    fv = {"i": i, "pointers": res, "failed_pointers": failed,
                          "auto": "HALLUCINATED" if failed else None, "markers": markers}
                    if any(r.get("alias") for r in res):
                        # R7: what the automatic step would have proposed without the alias
                        fv["auto_without_alias"] = "HALLUCINATED" if any(
                            r.get("status_without_alias", r["status"]) in FAILED for r in res) else None
                    v["findings"].append(fv)
                    for r in res:
                        ptr_tally[r["status"]] += 1
                        ptr_tally["resolved"] += bool(r.get("resolved"))
                        ptr_tally["alias"] += bool(r.get("alias"))
                    ptr_tally["name_without_leading_slash"] += sum(
                        1 for p in ev if not str(p.get("file", "")).strip().startswith(("/", "cmd:"))
                        and "cmd:" + str(p.get("file", "")).strip() not in shard.lines)
                    if failed:
                        ptr_tally["finding_auto_HALLUCINATED"] += 1
                        ptr_tally["finding_HALLUCINATED_with_a_valid_pointer"] += len(failed) < len(res)
                    elif markers:
                        ptr_tally["finding_to_review_with_markers"] += 1
        if finish == "length":
            v["format"] = "truncated"
        tally[v["format"]] += 1
        tally[f"fence_{v['fence']}"] += 1
        tally["over_cap"] += v["over_cap"]
        tally["dropped_after_cap"] += v.get("dropped_after_cap", 0)
        tally["cap_reached"] += v["cap_reached"]
        for fld, n in v["length_overruns"].items():
            tally[f"overrun {fld}"] += n
        mode_rates[v["mode"]]["n"] += 1
        mode_rates[v["mode"]]["invalid"] += v["format"] in ("invalid_json", "schema_invalid")
        mode_rates[v["mode"]]["token limit"] += v["format"] == "truncated"
        mode_rates[v["mode"]]["over cap"] += v["over_cap"]
        mode_rates[v["mode"]]["code block"] += v["fence"] == "accepted"
        mode_rates[v["mode"]]["length overrun"] += bool(v["length_overruns"])
        tally[f"think_{v['think']}"] += 1
        tally["reused"] += bool(v.get("same_as"))
        tally["loop"] += v["loop"]
        tally["shard_id_wrong"] += v["shard_id_ok"] is False
        tally["findings"] += len(v["findings"])
        tally["no_findings"] += not v["findings"]
        out.append(v)
    with open(os.path.join(run_dir, "validation.jsonl"), "w", encoding="utf-8") as f:
        for v in out:
            f.write(json.dumps(v, ensure_ascii=False) + "\n")
    print(f"\n{run_dir}: {len(out)} response(s) validated (validate.py {VERSION})")
    for k in ("ok", "schema_invalid", "invalid_json", "loop", "shard_id_wrong",
              "think_empty_removed", "think_thinking_on", "findings", "no_findings"):
        print(f"  {k:<22}{tally[k]}")
    print(f"  stopped by the token limit (truncated; spec §5, reported apart, not invalid): {tally['truncated']}")
    print(f"  cap reached (exactly {CAP} findings; spec §5): {tally['cap_reached']}/{len(out)}")
    print(f"  code blocks (spec §6, reported apart): accepted {tally['fence_accepted']}, "
          f"rejected {tally['fence_rejected']}")
    overruns = {k[len("overrun "):]: n for k, n in tally.items() if k.startswith("overrun ")}
    print("  length overruns, mode free (spec §5, reported apart, per field): "
          + (", ".join(f"{k} {n}" for k, n in sorted(overruns.items())) or "none"))
    print(f"  more than {CAP} findings (over_cap; mode free: first {CAP} kept, {tally['dropped_after_cap']} dropped; "
          f"mode constrained: schema_invalid): {tally['over_cap']}")
    for mode, r in sorted(mode_rates.items()):
        print(f"  D-H1 rates, {mode}: invalid {r['invalid']}/{r['n']}, code block {r['code block']}/{r['n']}, "
              f"length overrun {r['length overrun']}/{r['n']}; stopped by the token limit {r['token limit']}/{r['n']}, "
              f"more than {CAP} findings {r['over cap']}/{r['n']}")
    print("  pointers: " + ", ".join(f"{k} {n}" for k, n in sorted(ptr_tally.items())))
    if tally["reused"]:
        print(f"  reused answers (same_as, sent once for identical requests; counted above with each request): {tally['reused']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("runs", nargs="+")
    a = ap.parse_args(argv)
    schema = json.load(open(SCHEMA, encoding="utf-8"))
    schema = {k: v for k, v in schema.items() if k != "$schema"}  # keywords used are draft-7 ones
    validator = jsonschema.Draft7Validator(schema)
    for r in a.runs:
        validate_run(a.job, r, validator)
    return 0


if __name__ == "__main__":
    sys.exit(main())
