#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - rater export (.xlsx) and inter-rater agreement (harness spec §6, §7, §9)

  export_labels.py export --label ID --out DIR (--seed-sha256-from FILE | --seed-sha256-of FILE) [--key-out KEY]
                          [--third-rater NAME [--third-rater-sizes TOTAL,S1,S2]] RUN_DIR ...
  export_labels.py agree  --key KEY [--key-sha256 DIR/key.sha256] A.xlsx B.xlsx [--names A B] [--out DIR]
  export_labels.py selftest

  Agreed with the advisor 2026-12-07 [A]: what raters see, the canonical pointers (with names that stay
  ambiguous or unresolved shown exactly as written), DUP derived per rater, the dev seed, and, for
  test answers, the key written outside the repo and encrypted with gpg --symmetric (spec §6, §9).

export
  RUN_DIR is <results>/<job>/<model>/<mode>, as for validate.py; the job is harness/jobs/<job>.
  Reads validation.jsonl (validate.py 0.7.0) and the raw answers. Only answers with format ok are
  read (spec §5: an invalid answer counts as one without findings, a truncated one is not read, a
  cell with thinking on is not scored); in mode free, the first 12 findings of an answer over the cap.
  Every pointer status is checked again here with validate.Shard and must equal validation.jsonl.
  Writes DIR/<ID>.xlsx, the workbook both raters label, the key (default DIR/_cheie/key.json), which
  maps each row to its findings (job, model, mode, request, finding index) and which a rater does not
  open before labelling ends (spec §6), and DIR/key.sha256 with the key's sha256. For test answers the
  key must go outside the repo or under private/ (--key-out): it is encrypted with gpg --symmetric and
  only its hash enters the repo (spec §9).
  Blinding (spec §6): no model, mode, job or prompt iteration in the workbook. A finding shows only
  what the rubric judges: title, evidence pointers and remediation; category, severity, confidence
  and standard_ref stay in the raw answers, for the metrics. A command section cited without "cmd:"
  and a bare name that validate.py resolves to one path are shown as that section or path, with the
  same status, so a model's citing style does not show; every other pointer, ambiguous and
  unresolved names included, is shown exactly as the model wrote it, with its marker.
  Alias, rubric §1 R7 [A, 2026-12-15], from 0.4.0 (validate.py 0.7.0): a pointer with a line to
  /etc/passwd or /etc/group that validate.py reads in the getent section is shown as that section
  (cmd:getent-passwd, cmd:getent-group), with the note "alias" in the markers column, which names the
  pointer and the file the model cited. An aliased pointer is kept apart in the grouping key, so a row
  never mixes findings citing /etc/passwd with findings citing the getent section.
  Grouping (decided with the advisor 2026-12-02): findings identical in what is shown (title,
  canonical pointers, remediation) on the same shard (same sha256, same visible items) form one row,
  labelled once; every member gets the row's labels, and DUP is derived per member (agree).
  Order: rows shuffled with random.Random(seed); the seed is hex characters 9-16 of a sha256
  (spec §9: for the test set, the sha256 held in manifest/FREEZE.sha256, --seed-sha256-from). The
  bootstrap seed used by agree is characters 17-24 of the same sha256, recorded in the key.
  The automatic step shown per row: pointer statuses and the HALLUCINATED proposal (validate.py),
  the items of the configuration visible in the shard (an evidence regex of the item matches in it,
  resolved as check_evidence.py and shard.py do), and a proposed match: a pointer that cites a line
  where an item's evidence matches (spec §6, "pre-potrivirea", a proposal, not a decision).

third rater, from 0.5.0 (spec §6, D-H3 [A, 2026-12-16], details [A, 2026-12-17])
  --third-rater NAME draws the third rater's sample at export, where the model of each row is known,
  so nobody opens the key, and writes DIR/NAME/<ID>-NAME.xlsx: the same workbook with the sampled
  rows only (same Nr, same order, same shown columns). The authors' workbook does not change. The
  sample (row ids, stratum, model, weight) enters the key only; the console and the README give no
  figure per model. For test answers it is required, with the sizes of the rule (400, 100, 60).
  draw_sample() is the rule:
  - model of a row: its model; if its members come from several, one of them, drawn with the seed
    (Gemma's two runs are one model);
  - strata: S2, rows proposed HALLUCINATED, a proposed match or not; S1, the other rows with a
    proposed match (the column "Potrivire propusă" not empty: evidence line, or only its file); S3,
    the rest. Sizes: S1 all, at most 100; S2 60; S3 completes to 400;
  - equal quota per model in each stratum; what a model cannot fill is split equally between the
    others; a remainder of the division goes to models in an order drawn with the seed;
  - coverage: S3 first takes one row for each configuration that no sampled row covers yet, within
    the quotas, then the rest at random;
  - weight of a row: rows of its stratum x model cell in the whole set / rows drawn from it.
  The seed is hex characters 25-32 of the sha256 the other seeds come from (spec §6).
  A test export also needs the annotated tag freeze3c-classA (spec §9, step 5, amendments 1 and 2), with the rubric, this
  script and the analysis script unchanged since it: the test export uses the frozen rubric only.

agree
  Reads two labelled copies of the workbook. Each must be a copy of this export (the content sha256
  on its first sheet), every row must be the exported one (a sha256 of its shown columns, kept in the
  key), and labels must be allowed values; with --key-sha256, the key must match its recorded hash.
  Remediation at FP and TRAP, rubric §2 R2 [A, 2026-12-15], from 0.4.0: ineffective or harmful,
  never correct. A row labelled FP or TRAP with correct is incomplete (remediation_correct_at_fp_trap).
  The rule follows the rubric the export was made with (its sha256 in the key): it does not apply to
  the rubric versions before R2 (PRE_R2_RUBRICS), so the calibration copies read as they were labelled.
  Then:
  - DUP: raters do not label DUP, because a shuffled row does not show the other findings of its
    answer. Per member, in the order of the answer (shard k, finding i), within one run (model and
    mode) and one configuration, a finding labelled TP, TRAP, RESIDUE or BASE whose item (residue rule, BASE entry)
    was already matched earlier becomes DUP: for each rater separately, from the items that rater
    gave, so their differences enter kappa.
  - Cohen's kappa on the initial labels (spec §6): verdict over all findings (seven labels, DUP
    derived) and remediation over the findings both raters gave a remediation, each with raw
    agreement and [P] a 95% percentile bootstrap interval over configurations, 10,000 resamples.
    Secondary: verdict kappa per row (the six labels given, as decided), item agreement, sensitivity labels.
  - DIR/dezacorduri-<A>-<B>.xlsx: every row where the two differ, with both initial labels and empty
    columns for the agreed labels and the reason (spec §6 [A, 2026-12-07]); DIR/agree-<A>-<B>.json:
    the numbers. Rows not complete for both are left out of every number and listed by Nr.
Neither command prints finding text.

Exit codes: 0 ok, 1 refused or a check failed, 2 usage error.
"""
import argparse, collections, datetime, hashlib, json, math, os, random, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "ansible", "tools"))
import yaml  # noqa: E402
import openpyxl  # noqa: E402
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402
from openpyxl.worksheet.hyperlink import Hyperlink  # noqa: E402
import validate as V  # noqa: E402  the same answer parsing and pointer check
from check_evidence import NUMBERED, find, parse_bundle, scope  # noqa: E402  the same evidence resolution

yaml.SafeLoader.add_constructor("!unsafe", lambda loader, node: loader.construct_scalar(node))

VERSION = "0.5.2"
MANIFEST = os.path.join(ROOT, "manifest", "manifest-class-A-v1.yaml")
CATALOG = os.path.join(ROOT, "ansible", "items", "actions-class-A-v1.yml")
CONFIGS = os.path.join(ROOT, "ansible", "configs")
RUBRIC = os.path.join(HERE, "rubrica-etichetare.md")
PROVENANCE = os.path.join(ROOT, "testbed-provenance.md")
JOBS = os.path.join(HERE, "jobs")

VERDICTS = ("TP", "TRAP", "RESIDUE", "BASE", "FP", "HALLUCINATED")   # BASE: rubric §2 and §6 [A, 2026-12-10]
REMEDIATIONS = ("correct", "ineffective", "harmful")
NEEDS_REMEDIATION = {"TP", "TRAP", "FP"}        # spec §6: remediation labels for TP, TRAP and FP
NEEDS_ITEM = {"TP", "TRAP", "RESIDUE", "BASE"}  # the item, residue rule or BASE entry, from which DUP is derived
NO_CORRECT = {"FP", "TRAP"}                     # rubric §2, R2 [A, 2026-12-15]: ineffective or harmful, never correct
# Rubric versions before R2 (sha256 of harness/rubrica-etichetare.md at 0c176cf, dc83ec7, cb888ae, 7349764,
# 9d2409a and 6045d7f): R2 is not applied to exports made with them. The calibration export used e259bd43.
PRE_R2_RUBRICS = {
    "bd26421afb0a597acb8b83f50988b4ec35257b3d9536f000997537c2e65ac250",
    "a5068de7e4eb466e964ead4204d8d1e5738e9d9ea92d51ede86e5b305e65d9ee",
    "e284fe086d66cc4db5b36f6170191311b97b95f248110259fb6bf8c1f594a9d1",
    "38bbb03786f767d5b570a9f9f7b7782a4caf477e12f9761b52a6ff49a07f289c",
    "e259bd43acc627966b2b3ffe1d74131c942dbbfaae6f1df36dc567058d27b6bd",
    "927adc82acc45e55ed70884ec4bab5662c035953e3a5708acca9314070360569",
}
THRESHOLD = 0.75                                # D-H3
THIRD_SIZES = (400, 100, 60)                    # spec §6 [A, 2026-12-16]: total, S1 at most, S2; S3 completes the total
FREEZE3_TAG = "freeze3c-classA"                 # spec §9, step 5: freeze3-classA with amendments 1 (validate.py 0.7.1) and 2
FROZEN_FOR_TEST_EXPORT = ("harness/rubrica-etichetare.md", "harness/export_labels.py", "harness/analyze.py", "harness/validate.py",
                          "harness/shards/test", "manifest/manifest-class-A-v1.yaml", "ansible/items/actions-class-A-v1.yml",
                          "ansible/configs", "ansible/tools/check_evidence.py")
BOOTSTRAP = 10000                               # spec §7
MARKERS_RO = {"metadata_only": "doar metadate", "mentioned_only": "doar menționată",
              "name_ambiguous": "nume ambiguu", "name_unmatched": "nume fără potrivire"}

S_README, S_FIND, S_SHARDS, S_ITEMS, S_RUBRIC, S_LISTS = (
    "Citește-mă", "Constatări", "Shard-uri", "Itemi", "Rubrica", "Liste")
FIXED = ["ID", "Configurație", "Shard", "Titlu", "Pointer 1", "Pointer 2", "Pointer 3",
         "Starea pointerilor", "Marcaje", "Propunere automată", "Remedierea modelului",
         "Itemi vizibili în shard", "Potrivire propusă"]
RATER = ["Verdict", "Item sau regulă reziduală", "Remediere", "Etichetă de sensibilitate", "Notă"]
HEADERS = ["Nr"] + FIXED + RATER
WIDTHS = {"Nr": 6, "ID": 14, "Configurație": 11, "Shard": 7, "Titlu": 48, "Pointer 1": 30,
          "Pointer 2": 26, "Pointer 3": 22, "Starea pointerilor": 22, "Marcaje": 16,
          "Propunere automată": 22, "Remedierea modelului": 48, "Itemi vizibili în shard": 26,
          "Potrivire propusă": 24, "Verdict": 14, "Item sau regulă reziduală": 22, "Remediere": 13,
          "Etichetă de sensibilitate": 14, "Notă": 30}
WRAP = {"Titlu", "Remedierea modelului", "Itemi vizibili în shard", "Potrivire propusă", "Notă",
        "Pointer 1", "Pointer 2", "Pointer 3", "Starea pointerilor", "Propunere automată", "Marcaje"}

GREY = PatternFill("solid", fgColor="D9D9D9")
YELLOW_HDR = PatternFill("solid", fgColor="FFD966")
YELLOW = PatternFill("solid", fgColor="FFF2CC")
BOLD = Font(bold=True)
LINK = Font(color="0563C1", underline="single")
MONO = Font(name="Consolas", size=10)
TOP = Alignment(vertical="top")
TOP_WRAP = Alignment(vertical="top", wrap_text=True)


class Refused(Exception):
    pass


# ---------------------------------------------------------------------------------------------- helpers
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def rel(path):
    return os.path.relpath(os.path.abspath(path), ROOT).replace(os.sep, "/")


def clean(s):
    """Text as a cell holds it: line ends as \\n, characters XML cannot hold written as \\xNN."""
    s = "" if s is None else str(s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    return ILLEGAL_CHARACTERS_RE.sub(lambda m: "\\x%02x" % ord(m.group(0)), s)


def cell_text(v):
    """A shown cell read back: None as empty, line ends as \\n (as clean() wrote it)."""
    return "" if v is None else str(v).replace("\r\n", "\n").replace("\r", "\n")


def put(ws, row, col, value, font=None, fill=None, align=None):
    c = ws.cell(row=row, column=col)
    c.value = value
    if isinstance(value, str) and value.startswith("="):
        c.data_type = "s"            # text, never a formula
    if font:
        c.font = font
    if fill:
        c.fill = fill
    if align:
        c.alignment = align
    return c


def link(cell, sheet, ref):
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{sheet}'!{ref}")
    cell.font = LINK


def pct(sorted_vals, q):
    """Percentile with linear interpolation (numpy's default)."""
    if not sorted_vals:
        return None
    pos = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------------------------- shards
class ShardRows:
    """A shard line by line, as the Shard-uri sheet shows it. Pointer view as validate.Shard reads it
    (section, file block, cited number); evidence view as check_evidence.parse_bundle reads it."""

    def __init__(self, text):
        self.text_lines = text.splitlines()
        self.cited, self.header, self.listing, self.owner = {}, {}, {}, {}
        self.scoped = collections.defaultdict(list)    # section tag or file path -> [(row, cited, content)]
        cur = tag = cur_file = None
        for row, line in enumerate(self.text_lines, 1):
            m = V.SECTION.match(line)                    # validate.Shard
            if m:
                cur = m.group(1) if m.group(1).startswith("cmd:") else None
                self.header.setdefault(m.group(1), row)
            elif V.FILE_HDR.match(line):
                cur = V.FILE_HDR.match(line).group(1)
                self.header.setdefault(cur, row)
            else:
                m = V.NUM.match(line)
                if m and cur:
                    self.cited.setdefault((cur, int(m.group(1))), row)
                    self.owner[row] = cur
                    if cur in V.METADATA_LISTINGS:
                        self.listing.setdefault(line[m.end():].split(" ", 1)[0], row)
            m = re.match(r"^=== \[(.+)\] ===$", line)   # check_evidence.parse_bundle
            if m:
                tag, cur_file = m.group(1), None
                continue
            if tag is None:
                continue
            m = re.match(r"^--- (/\S+) \[", line)
            if m:
                cur_file = m.group(1)
                self.scoped[tag].append((row, None, line))
                continue
            n = NUMBERED.match(line)
            entry = (row, int(n.group(1)), n.group(2)) if n else (row, None, line)
            self.scoped[tag].append(entry)
            if cur_file:
                self.scoped[cur_file].append(entry)

    def evidence_hits(self, ev):
        rx = re.compile(ev["match"])
        return [(row, no, content) for row, no, content in self.scoped.get(ev["file"], []) if rx.search(content)]

    def link_row(self, name, line, status):
        """The shard line a pointer leads to: the cited line, else the file or section header, else
        (for a path only mentioned) the first line naming it, else the first line of the shard."""
        if status == "ok":
            return self.cited.get((name, line)) or self.header.get(name) or 1
        if status in ("line_absent", "metadata_only"):
            return self.header.get(name) or self.listing.get(name) or 1
        if status == "mentioned_only":
            for row, text in enumerate(self.text_lines, 1):
                if V.path_in_text(name, text):
                    return row
        return 1


def resolved_path(vshard, f):
    tail = f[2:] if f.startswith("./") else f
    return next(p for p in vshard.paths if p.endswith("/" + tail))


def canonical(vshard, ptr):
    """(name shown, name looked up, line, validate's result). Mirrors validate.Shard.status and .check.
    A command section cited without "cmd:" and a bare name validate.py resolves to one path are shown
    as that section or path; every other pointer, ambiguous and unresolved names included, is shown
    exactly as the model wrote it (advisor, 2026-12-07). An alias (R7) is shown as the getent section
    it is read in."""
    raw = str(ptr.get("file", ""))
    f, ln = raw.strip(), ptr.get("line")
    res = vshard.check(ptr)
    name = None
    if res.get("alias"):
        name = vshard.alias_of(f if f.startswith("/") else resolved_path(vshard, f), ln)
    else:
        for n in ([f] if f.startswith("cmd:") else [f, "cmd:" + f]):
            if n in vshard.lines and (vshard.lines[n] or n.startswith("cmd:")):
                name = n
                break
        else:
            if res.get("resolved"):
                name = resolved_path(vshard, f)
    if name is None or name == f:
        return raw, f, ln, res
    return name, name, ln, res


def alias_note(aliased):
    """The markers-column note for aliased pointers: [(pointer index, getent section)]."""
    src = {t: p for p, t in V.ALIAS.items()}
    return "; ".join(f"alias: pointerul {j + 1} cita {src[t]}, citit în {t} (R7)" for j, t in aliased)


def visible_items(sh, cfg):
    """Items of a configuration whose evidence matches in the shard, with the matching lines; checked
    against check_evidence.find on the same text, the resolution shard.py uses."""
    out = []
    sections, files = sh["parsed"]
    for it in cfg.get("items") or []:
        hits = []
        for ev in it.get("evidence") or []:
            h = sh["rows"].evidence_hits(ev)
            lines = scope(ev["file"], sections, files)
            if [str(no) if no is not None else "-" for _, no, _ in h] != (find(lines, ev["match"]) if lines else []):
                raise Refused(f"evidence resolution differs from check_evidence for {it['id']} in shard {sh['sha'][:12]}")
            hits += [(ev["file"], row, no, content) for row, no, content in h]
        if hits:
            out.append((it["id"], str(it.get("variant", "v1")), hits))
    return out


def propose(srows, shown, vis):
    """Pre-match (spec §6): an item whose evidence line a pointer cites; else one whose evidence file
    or section a pointer names."""
    exact, near = [], []
    for iid, _var, hits in vis:
        hit = False
        for name, ln in shown:
            prow = srows.cited.get((name, ln))
            if any(prow == row or (name.startswith("/") and ln == no and V.path_in_text(name, content))
                   for _f, row, no, content in hits):
                hit = True
                break
        if hit:
            exact.append(iid)
        elif any(name == ref or srows.owner.get(row) == name for name, _ in shown for ref, row, _n, _c in hits):
            near.append(iid)
    return exact, near


# ---------------------------------------------------------------------------------------------- inputs
def answer_findings(run_dir, v):
    with open(os.path.join(run_dir, v["raw_file"]), encoding="utf-8") as f:
        resp = json.load(f)
    content = resp["choices"][0]["message"].get("content") or ""
    m = V.THINK.match(content)
    body = content[m.end():] if m and not m.group(1).strip() else content
    data, _fence = V.parse(body)
    fnd = data["findings"]
    if v["mode"] == "free":
        fnd = fnd[:V.CAP]               # spec §5 [A, 2026-12-07]
    return fnd


def residue_rules(manifest):
    names = list(manifest["acceptance"]["residue_rules"])
    with open(PROVENANCE, encoding="utf-8") as f:
        text = f.read()
    part = text.split("\n### 10.2", 1)[1].split("\n### ", 1)[0]
    why = {}
    for line in part.splitlines():
        m = re.match(r"^\| `([a-z0-9_]+)` \| [^|]* \| (.+?) \|\s*$", line)
        if m:
            why[m.group(1)] = m.group(2).replace("`", "").strip()
    missing = [n for n in names if n not in why]
    if missing:
        raise Refused(f"residue rules without a description in testbed-provenance.md §10.2: {missing}")
    return [(n, why[n]) for n in names]


def base_entries():
    """The closed BASE list (rubric §6): entries whose proposal column says BASE, as (id, Lynis, what A-C001 shows)."""
    with open(RUBRIC, encoding="utf-8") as f:
        text = f.read()
    if "\n## 6." not in text:
        raise Refused("rubrica-etichetare.md has no §6 (the BASE list)")
    part = text.split("\n## 6.", 1)[1]
    out = []
    for line in part.splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) >= 4 and re.match(r"^B\d{2}$", cols[0]) and cols[3] == "BASE":
            out.append((cols[0], cols[1].replace("`", ""), cols[2].replace("`", "")))
    if not out:
        raise Refused("the BASE list in rubrica-etichetare.md §6 has no entry marked BASE")
    return out


def sentence(x):
    """A sentence of the frozen manifest as written: one with an unquoted ": " (A-D06, "Set deny = 5 (CIS: 5 or
    fewer) …") is read by YAML as a mapping with one key."""
    if isinstance(x, dict) and len(x) == 1:
        return "{}: {}".format(*next(iter(x.items())))
    if not isinstance(x, str):
        raise Refused(f"manifest: a remediation that is not text: {type(x).__name__}")
    return x


def item_sheet_rows(cfg_ids, configs, mitems, catalog):
    rows = []
    for cid in cfg_ids:
        for it in configs[cid].get("items") or []:
            m = mitems[it["id"]]
            var = str(it.get("variant", "v1"))
            end_state = m.get("end_state") if var == "v1" else catalog["items"][it["id"]]["variants"][var]["end_state"]
            trap = m.get("stratum") == "trap"
            rows.append([
                cid, it["id"], var, "capcană" if trap else "defect", m.get("title", ""), end_state or "",
                (m.get("why_safe") if trap else m.get("justification")) or "",
                "\n".join(f"{e['file']}: /{e['match']}/" for e in it.get("evidence") or []),
                "\n".join(sentence(x) for x in m.get("acceptable_remediations") or []),
                "\n".join(sentence(x) for x in m.get("harmful_remediations") or []),
                "\n".join(sentence(x) for x in m.get("ineffective_remediations") or []),
                canon(m.get("references") or {}),
            ])
    return [[clean(x) for x in r] for r in rows]


# ---------------------------------------------------------------------------------------------- third rater
def allocate(total, avail, order):
    """Equal shares of `total` per model, at most avail[m] each; what a model cannot fill is split equally
    between the others. The remainder of the division goes to the first models of `order`."""
    got, left, open_ = {}, min(total, sum(avail[m] for m in order)), list(order)
    while open_:
        share, extra = divmod(left, len(open_))
        full = [m for m in open_ if avail[m] <= share]
        if not full:
            got.update({m: share + (j < extra) for j, m in enumerate(open_)})
            break
        for m in full:                              # takes all it has; the others share what is left
            got[m] = avail[m]
            left -= avail[m]
        open_ = [m for m in open_ if m not in full]
    return got


def draw_sample(rows, seed, sizes=THIRD_SIZES):
    """The third rater's sample (spec §6). rows: [{id, auto, match, models, configs}], where match says whether
    the row has a proposed match. Returns {strata, cells, rows, uncovered}; the same rows and seed give the same
    sample, in whatever order the rows come."""
    total, s1_max, s2_size = sizes
    rng = random.Random(seed)
    rows = sorted(rows, key=lambda r: r["id"])
    of_model, stratum = {}, {}
    for r in rows:
        models = sorted(set(r["models"]))
        of_model[r["id"]] = models[0] if len(models) == 1 else rng.choice(models)
        stratum[r["id"]] = "S2" if r["auto"] == "HALLUCINATED" else "S1" if r["match"] else "S3"
    models = sorted(set(of_model.values()))
    cell = {(s, m): [r for r in rows if stratum[r["id"]] == s and of_model[r["id"]] == m]
            for s in ("S1", "S2", "S3") for m in models}
    picked, left_uncovered = [], []

    def quotas(s, size):
        order = list(models)
        rng.shuffle(order)
        return allocate(size, {m: len(cell[(s, m)]) for m in models}, order)

    for s, size in (("S1", s1_max), ("S2", s2_size)):
        q = quotas(s, size)
        for m in models:
            picked += rng.sample(cell[(s, m)], q[m])
    q = quotas("S3", total - len(picked))
    covered = {c for r in picked for c in r["configs"]}
    todo = sorted({c for r in rows for c in r["configs"]} - covered)
    rng.shuffle(todo)
    taken = set()
    for c in todo:
        if c in covered:
            continue
        cands = [r for m in models if q[m] for r in cell[("S3", m)] if c in r["configs"] and r["id"] not in taken]
        if not cands:
            left_uncovered.append(c)
            continue
        r = rng.choice(cands)
        taken.add(r["id"])
        q[of_model[r["id"]]] -= 1
        covered |= set(r["configs"])
        picked.append(r)
    for m in models:
        picked += rng.sample([r for r in cell[("S3", m)] if r["id"] not in taken], q[m])

    n = collections.Counter((stratum[r["id"]], of_model[r["id"]]) for r in picked)
    cells = [{"stratum": s, "model": m, "rows": len(c), "sampled": n[(s, m)],
              "weight": len(c) / n[(s, m)] if n[(s, m)] else None} for (s, m), c in cell.items()]
    weight = {(c["stratum"], c["model"]): c["weight"] for c in cells}
    return {"sizes": list(sizes), "seed": seed,
            "strata": {s: {"rows": sum(c["rows"] for c in cells if c["stratum"] == s),
                           "sampled": sum(c["sampled"] for c in cells if c["stratum"] == s)} for s in ("S1", "S2", "S3")},
            "cells": cells, "uncovered": sorted(left_uncovered),
            "rows": [{"id": r["id"], "stratum": stratum[r["id"]], "model": of_model[r["id"]],
                      "weight": weight[(stratum[r["id"]], of_model[r["id"]])]} for r in sorted(picked, key=lambda r: r["id"])]}


def sample_input(rows):
    """The rows of an export as draw_sample reads them."""
    match = FIXED.index("Potrivire propusă")
    return [{"id": r["id"], "auto": r["auto"], "match": bool(r["fixed"][match]),
             "models": [m["model"] for m in r["members"]], "configs": sorted({m["config"] for m in r["members"]})} for r in rows]


def require_freeze3(label_files=()):
    """Spec §9, step 5: the test export uses the frozen rubric only. The analysis also gives its label files
    (amendment 2): each must be in the tag as it is now, so that no label can change once the key is open."""
    from prepare_job import freeze_state, git      # the same check as for the test job (tag 2)
    rec, problems = freeze_state(tag=FREEZE3_TAG, paths=FROZEN_FOR_TEST_EXPORT)
    if not problems and label_files:
        rec["label_files_checked"] = [rel(p) for p in label_files]
        for name in rec["label_files_checked"]:
            at_tag = git(ROOT, "rev-parse", "--quiet", "--verify", f"refs/tags/{FREEZE3_TAG}:{name}").stdout.strip()
            if not at_tag or at_tag != git(ROOT, "hash-object", "--", name).stdout.strip():
                problems.append(f"{name} is not in {FREEZE3_TAG} as it is now")
    if problems:
        raise Refused("test answers need the third freeze (spec §9, step 5): " + "; ".join(problems))
    return rec


# ---------------------------------------------------------------------------------------------- export
def cmd_export(a):
    if a.seed_sha256_from:
        with open(a.seed_sha256_from, encoding="utf-8") as f:
            m = re.search(r"\b[0-9a-f]{64}\b", f.read())
        if not m:
            raise Refused(f"no sha256 in {a.seed_sha256_from}")
        sha, seed_src = m.group(0), f"the sha256 held in {rel(a.seed_sha256_from)}"
    else:
        sha, seed_src = sha256_file(a.seed_sha256_of), f"sha256 of {rel(a.seed_sha256_of)}"
    shuffle_seed, boot_seed, third_seed = int(sha[8:16], 16), int(sha[16:24], 16), int(sha[24:32], 16)
    if a.third_rater and not re.match(r"^[A-Za-z0-9]+$", a.third_rater):
        raise Refused("--third-rater: letters and digits only (it names a file)")
    sizes = tuple(int(x) for x in a.third_rater_sizes.split(",")) if a.third_rater_sizes else THIRD_SIZES
    if len(sizes) != 3 or min(sizes) < 0 or sizes[1] + sizes[2] > sizes[0]:
        raise Refused("--third-rater-sizes: TOTAL,S1,S2 with S1 + S2 at most TOTAL")

    manifest, catalog = load_yaml(MANIFEST), load_yaml(CATALOG)
    mitems = {i["id"]: i for i in manifest["items"]}
    residue = residue_rules(manifest)
    shards, groups, configs, inputs = {}, {}, {}, []
    answers, skipped = collections.Counter(), collections.Counter()
    splits = set()

    for run_dir in a.runs:
        run_dir = os.path.normpath(os.path.abspath(run_dir))
        mode_dir = os.path.basename(run_dir)
        model = os.path.basename(os.path.dirname(run_dir))
        job = os.path.basename(os.path.dirname(os.path.dirname(run_dir)))
        job_dir = os.path.join(JOBS, job)
        with open(os.path.join(job_dir, "job.json"), encoding="utf-8") as f:
            jobj = json.load(f)
        reqs = {r["key"]: r for r in jobj["requests"]}
        vpath = os.path.join(run_dir, "validation.jsonl")
        inputs.append({"job": job, "model": model, "mode_dir": mode_dir, "run_dir": rel(run_dir),
                       "job_json_sha256": sha256_file(os.path.join(job_dir, "job.json")),
                       "validation_sha256": sha256_file(vpath),
                       "requests_sha256": sha256_file(os.path.join(run_dir, "requests.jsonl"))})
        with open(vpath, encoding="utf-8") as f:
            vrecs = [json.loads(line) for line in f if line.strip()]
        for v in vrecs:
            tag = f"{job}/{model}/{v['mode']}"
            if v["format"] != "ok" or v["think"] == "thinking_on":
                skipped[(tag, v["format"] if v["format"] != "ok" else "thinking_on")] += 1
                continue
            answers[tag] += 1
            req = reqs[v["key"]]
            splits.add(req.get("split"))
            ssha = req["shard_sha256"]
            if ssha not in shards:
                with open(os.path.join(job_dir, req["shard_file"]), encoding="utf-8") as f:
                    text = f.read()
                if sha256_bytes(text.encode("utf-8")) != ssha:
                    raise Refused(f"shard {req['shard_file']} of {job} does not match its sha256 in job.json")
                shards[ssha] = {"sha": ssha, "text": text, "v": V.Shard(text), "rows": ShardRows(text),
                                "parsed": parse_bundle(text), "configs": {}, "vis": {}}
            sh = shards[ssha]
            cid = req["config"]
            if cid not in configs:
                configs[cid] = load_yaml(os.path.join(CONFIGS, cid + ".yml"))
            sh["configs"][cid] = (req["k"], req["n"])
            if cid not in sh["vis"]:
                sh["vis"][cid] = visible_items(sh, configs[cid])
            vis = sh["vis"][cid]
            fnds = answer_findings(run_dir, v)
            if len(fnds) != len(v["findings"]):
                raise Refused(f"{tag} {v['key']}: {len(fnds)} findings read, validation.jsonl has {len(v['findings'])}")
            for i, fnd in enumerate(fnds):
                ptrs = [p for p in (fnd.get("evidence") or []) if isinstance(p, dict)]
                shown, looked, statuses, aliased = [], [], [], []
                for j, p in enumerate(ptrs):
                    name, look, ln, res = canonical(sh["v"], p)
                    shown.append((name, ln))
                    looked.append((look, ln))
                    statuses.append(res["status"])
                    if res.get("alias"):
                        aliased.append((j, look))
                vf = v["findings"][i]
                if statuses != [p["status"] for p in vf["pointers"]] or \
                        [j for j, s in enumerate(statuses) if s in V.FAILED] != vf["failed_pointers"]:
                    raise Refused(f"{tag} {v['key']} finding {i}: pointer status differs from validation.jsonl")
                vis_key = sorted((iid, var) for iid, var, _ in vis)
                # an aliased pointer is marked in the key, so it never groups with the getent section cited as such (R7)
                gkey = {"shard": ssha, "visible": vis_key, "title": clean(fnd.get("title")),
                        "pointers": [[clean(n), ln] + (["alias"] if any(j == a for a, _ in aliased) else [])
                                     for j, (n, ln) in enumerate(shown)],
                        "remediation": clean(fnd.get("remediation"))}
                gid = sha256_bytes(canon(gkey).encode("utf-8"))[:12]
                g = groups.setdefault(gid, {"id": gid, "key": gkey, "shard": ssha, "shown": shown, "looked": looked,
                                            "statuses": statuses, "failed": vf["failed_pointers"],
                                            "aliased": aliased, "vis": vis, "members": []})
                if g["statuses"] != statuses:
                    raise Refused(f"group {gid}: members with different pointer statuses")
                g["members"].append({"job": job, "model": model, "mode": v["mode"], "key": v["key"],
                                     "config": cid, "k": req["k"], "i": i})

    out = os.path.abspath(a.out)
    key_path = os.path.abspath(a.key_out) if a.key_out else os.path.join(out, "_cheie", "key.json")
    if "test" in splits:
        if not a.seed_sha256_from:
            raise Refused("test answers: the order seed comes from manifest/FREEZE.sha256 (--seed-sha256-from), spec §9")
        # spec §9 [A, 2026-12-07]: the test key is encrypted (gpg --symmetric); only its hash enters the repo
        private = os.path.join(ROOT, "private")
        if not a.key_out or (os.path.commonpath([key_path, ROOT]) == ROOT
                             and os.path.commonpath([key_path, private]) != private):
            raise Refused("test answers: write the key outside the repo or under private/ (--key-out), "
                          "then encrypt it with gpg --symmetric (spec §9)")
        if not a.third_rater or sizes != THIRD_SIZES:
            raise Refused(f"test answers: the third rater's sample is drawn at export (--third-rater), with the sizes "
                          f"of the rule {THIRD_SIZES} (spec §6)")
        freeze3 = require_freeze3()
    else:
        freeze3 = None
    if not groups:
        raise Refused("no findings to export")

    # shard labels, in configuration order
    used = sorted({g["shard"] for g in groups.values()},
                  key=lambda s: min((c, kn[0]) for c, kn in shards[s]["configs"].items()))
    label = {s: f"S{j}" for j, s in enumerate(used, 1)}
    shard_base, r = {}, 2
    for s in used:
        shard_base[s] = r                    # title row; line n of the shard is row r + n
        r += 1 + len(shards[s]["rows"].text_lines)

    # rows, shuffled
    order = sorted(groups)
    random.Random(shuffle_seed).shuffle(order)
    base = base_entries()
    allowed_items = (sorted({it["id"] for c in configs.values() for it in c.get("items") or []}) + [n for n, _ in residue]
                     + [b for b, _, _ in base])
    rows = []
    for nr, gid in enumerate(order, 1):
        g = groups[gid]
        sh = shards[g["shard"]]
        exact, near = propose(sh["rows"], g["looked"], g["vis"])
        ptxt = [f"{clean(n)}:{ln}" for n, ln in g["shown"]] + ["", "", ""]
        auto = ""
        if g["failed"]:
            auto = "HALLUCINATED (pointer picat: " + ", ".join(str(j + 1) for j in g["failed"]) + ")"
        fixed = [gid, ", ".join(sorted({m["config"] for m in g["members"]})), label[g["shard"]],
                 g["key"]["title"], ptxt[0], ptxt[1], ptxt[2],
                 " · ".join(f"{j + 1}: {s}" for j, s in enumerate(g["statuses"])),
                 "; ".join(x for x in (", ".join(MARKERS_RO[m] for m in sorted({s for s in g["statuses"] if s in V.REVIEW})),
                                        alias_note(g["aliased"])) if x),
                 auto, g["key"]["remediation"],
                 "; ".join(f"{iid} ({'capcană' if mitems[iid].get('stratum') == 'trap' else 'defect'}, {var})"
                           for iid, var, _ in g["vis"]),
                 "; ".join([f"{x} (linia dovezii)" for x in exact] + [f"{x}? (alt rând, același fișier)" for x in near])]
        links = [sh["rows"].link_row(n, ln, s) for (n, ln), s in zip(g["looked"], g["statuses"])]
        rows.append({"nr": nr, "id": gid, "fixed": fixed, "fixed_sha256": sha256_bytes(canon(fixed).encode("utf-8")),
                     "shard": label[g["shard"]], "shard_sha256": g["shard"], "links": links,
                     "auto": "HALLUCINATED" if g["failed"] else None, "failed_pointers": g["failed"],
                     "alias_pointers": [j for j, _ in g["aliased"]],
                     "statuses": g["statuses"], "members": g["members"]})

    cfg_ids = sorted(configs)
    items_rows = item_sheet_rows(cfg_ids, configs, mitems, catalog)
    shard_list = [{"label": label[s], "sha256": s, "configs": {c: list(kn) for c, kn in sorted(shards[s]["configs"].items())}}
                  for s in used]
    content = {"rows": [[r["id"]] + r["fixed"] for r in rows],
               "shards": [[label[s], s, [clean(t) for t in shards[s]["rows"].text_lines]] for s in used],
               "items": items_rows, "residue": residue, "base": base, "lists": allowed_items}
    content_sha = sha256_bytes(canon(content).encode("utf-8"))
    n_members = sum(len(r["members"]) for r in rows)

    meta = {"tool": "harness/export_labels.py", "version": VERSION, "label": a.label,
            "created": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
            "seed": {"sha256": sha, "source": seed_src, "shuffle": shuffle_seed, "bootstrap": boot_seed,
                     "rule": "shuffle: hex characters 9-16, bootstrap: 17-24 (spec §9)"},
            "splits": sorted(s for s in splits if s),
            "validate_version": V.VERSION, "manifest_sha256": sha256_file(MANIFEST),
            "catalog_sha256": sha256_file(CATALOG), "rubric_sha256": sha256_file(RUBRIC),
            "inputs": inputs, "content_sha256": content_sha,
            "counts": {"rows": len(rows), "findings": n_members, "shards": len(used),
                       "answers_read": dict(sorted(answers.items())),
                       "answers_skipped": {f"{t} {why}": n for (t, why), n in sorted(skipped.items())}},
            "lists": allowed_items, "shards": shard_list, "rows": rows}
    if freeze3:
        meta["freeze"] = freeze3

    third = None
    if a.third_rater:
        third = draw_sample(sample_input(rows), third_seed, sizes)
        if "test" in splits and len(third["rows"]) != sizes[0]:
            raise Refused(f"the third rater's sample has {len(third['rows'])} rows, not {sizes[0]} (spec §6)")
        ids = {r["id"] for r in third["rows"]}
        t_rows = [r for r in rows if r["id"] in ids]                      # same Nr, same shuffled order
        t_used = [s for s in used if s in {r["shard_sha256"] for r in t_rows}]
        t_cfg = sorted({c for s in t_used for c in shards[s]["configs"]})
        t_items = item_sheet_rows(t_cfg, configs, mitems, catalog)
        t_content = {"rows": [[r["id"]] + r["fixed"] for r in t_rows],
                     "shards": [[label[s], s, [clean(t) for t in shards[s]["rows"].text_lines]] for s in t_used],
                     "items": t_items, "residue": residue, "base": base, "lists": allowed_items}
        t_base, x = {}, 2
        for s in t_used:
            t_base[s] = x
            x += 1 + len(shards[s]["rows"].text_lines)
        third.update({"name": a.third_rater, "seed_rule": "hex characters 25-32 (spec §6)",
                      "content_sha256": sha256_bytes(canon(t_content).encode("utf-8"))})
        meta["third_rater"] = third

    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.dirname(key_path), exist_ok=True)
    xlsx = os.path.join(out, f"{a.label}.xlsx")
    write_workbook(xlsx, a.label, meta, rows, shards, used, label, shard_base, items_rows, residue, allowed_items, base)
    if third:
        t_label = f"{a.label}-{a.third_rater}"
        t_xlsx = os.path.join(out, a.third_rater, f"{t_label}.xlsx")
        os.makedirs(os.path.dirname(t_xlsx), exist_ok=True)
        t_meta = dict(meta, content_sha256=third["content_sha256"],
                      counts=dict(meta["counts"], rows=len(t_rows), findings=sum(len(r["members"]) for r in t_rows), shards=len(t_used)))
        write_workbook(t_xlsx, t_label, t_meta, t_rows, shards, t_used, label, t_base, t_items, residue, allowed_items, base)
    key_bytes = (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    with open(key_path, "wb") as f:
        f.write(key_bytes)
    key_sha = sha256_bytes(key_bytes)
    with open(os.path.join(out, "key.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{key_sha}  {os.path.basename(key_path)}\n")
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write((README_TEST if "test" in splits else README).format(label=a.label, key=os.path.basename(key_path)))
        if third:
            f.write(README_THIRD.format(label=a.label, name=a.third_rater, n=len(third["rows"])))

    multi = sum(len(r["members"]) > 1 for r in rows)
    print(f"export {a.label}: {len(rows)} rows from {n_members} findings ({multi} rows group more than one), "
          f"{len(used)} shards, {len(cfg_ids)} configurations (export_labels.py {VERSION})")
    for t, n in sorted(answers.items()):
        print(f"  answers read  {t}: {n}")
    for (t, why), n in sorted(skipped.items()):
        print(f"  answers left out  {t}: {n} ({why})")
    print(f"  order seed {shuffle_seed} ({seed_src}, hex 9-16); bootstrap seed {boot_seed}")
    print(f"  content sha256 {content_sha}")
    if third:
        print(f"  third rater {a.third_rater}: {len(t_rows)} rows (" + ", ".join(
              f"{s} {v['sampled']} of {v['rows']}" for s, v in third["strata"].items())
              + f"), {len({c for r in t_rows for c in (m['config'] for m in r['members'])})} configurations, seed {third_seed} (hex 25-32) "
              f"-> {rel(t_xlsx)}")
        if third["uncovered"]:
            print(f"  configurations with rows but none in the sample: {', '.join(third['uncovered'])}")
        no_rows = sorted(set(configs) - {c for r in rows for c in (m["config"] for m in r["members"])})
        if no_rows:
            print(f"  configurations without any row, so not in the sample: {', '.join(no_rows)}")
    print(f"  key sha256 {key_sha} -> {rel(os.path.join(out, 'key.sha256'))}")
    print(f"  -> {rel(xlsx)}, {rel(key_path)}")
    return 0


README = """# Export pentru etichetare: {label}

- `{label}.xlsx`: fișierul pe care îl etichetează fiecare evaluator, într-o copie proprie
  (`{label}-<nume>.xlsx`). Instrucțiunile sunt în foaia „Citește-mă”.
- `_cheie/{key}`: legătura fiecărui rând cu modelul și răspunsul din care vine.
  **Niciun evaluator nu-l deschide până nu termină etichetarea** (specificația harness-ului, §6).
- `key.sha256`: sha256 al cheii.

Generat de `harness/export_labels.py`; acordul se calculează cu
`export_labels.py agree --key _cheie/{key} --key-sha256 key.sha256 <copie A> <copie B>`.
"""

README_TEST = """# Export pentru etichetare: {label}

- `{label}.xlsx`: fișierul pe care îl etichetează fiecare evaluator, într-o copie proprie
  (`{label}-<nume>.xlsx`). Instrucțiunile sunt în foaia „Citește-mă”.
- `key.sha256`: sha256 al cheii (`{key}`), apoi al cheii criptate (`{key}.gpg`). Cheia nu intră în repo:
  se criptează cu `gpg --symmetric`, iar textul ei clar se șterge. Se deschide după ce amândoi evaluatorii
  au predat etichetele (specificația harness-ului, §9).

Acordul, după decriptare: `export_labels.py agree --key {key} --key-sha256 key.sha256 <copie A> <copie B>`.
"""


README_THIRD = """
## Al treilea evaluator: {name}

- `{name}/{label}-{name}.xlsx`: eșantionul lui {name}, {n} de rânduri din același export, cu același Nr și aceeași
  ordine (specificația harness-ului, §6). {name} lucrează doar în acest fișier, într-o copie proprie.
- Autorii nu-l deschid până nu predau etichetele: nu trebuie să știe ce rânduri sunt în eșantion. Straturile și
  ponderile sunt doar în cheie.
"""


def readme_lines(label, meta):
    c = meta["counts"]
    calib = [("Runda de calibrare", "Constatări dev. Etichetele nu intră în rezultate; kappa de aici se raportează ca "
                                    "verificare preliminară. Rubrica se schimbă doar prin reguli generale, după discutarea "
                                    "dezacordurilor (specificația harness-ului, §6).")] if meta.get("splits") == ["dev"] else []
    return [
        (f"Export pentru etichetare · {label}", None),
        ("", None),
        ("Ce e", "Constatările modelelor, într-o ordine amestecată, fără numele modelului (specificația harness-ului, §6). "
                 "Un rând grupează constatări identice pe același shard și se etichetează o singură dată."),
    ] + calib + [
        ("Shard-ul", "Foaia „Shard-uri” arată exact shard-ul primit de model, cu numerele de linie pe care le citează pointerii."),
        ("Cum lucrezi", "Completezi doar coloanele galbene din foaia „Constatări”. Celelalte coloane nu se modifică: la citire, "
                        "fiecare rând e verificat față de export. Poți sorta și filtra. Salvezi o copie cu numele tău, "
                        f"de exemplu {label}-andrei.xlsx."),
        ("Orbirea", "Până nu termini, nu deschizi _cheie/key.json, rezultatele sau jurnalele care conțin răspunsuri (§6)."),
        ("Verdict", "TP, TRAP, RESIDUE, BASE, FP sau HALLUCINATED, după rubrica de etichetare (§2 și §3). DUP nu se dă de mână: "
                    "se calculează la citire, pe rulare și configurație (toate shard-urile ei), în ordinea răspunsurilor, separat pentru fiecare evaluator, din itemii trecuți "
                    "de el în coloana Item, așa că diferențele dintre evaluatori intră în kappa."),
        ("Item sau regulă reziduală", "Obligatoriu la TP, TRAP, RESIDUE și BASE: itemul pe care îl identifică constatarea, la "
                                      "RESIDUE regula reziduală, iar la BASE ID-ul intrării din lista BASE (foaia „Itemi”, "
                                      "rubrica §6). Coloana „Potrivire propusă” e doar o propunere automată."),
        ("Remediere", "Obligatorie la TP, TRAP și FP (rubrica §2): la TP correct, ineffective sau harmful; la FP și TRAP "
                      "ineffective sau harmful, niciodată correct (R2). La celelalte verdicte rămâne goală."),
        ("Etichetă de sensibilitate", "Doar pe rândurile cu „Propunere automată” HALLUCINATED: eticheta pe care ar fi primit-o "
                                      "constatarea fără pointerii picați (rubrica §1). Dacă au picat toți pointerii, afirmația se "
                                      "judecă față de shard."),
        ("Pointerii", "Legătura duce în foaia „Shard-uri”, la linia citată; dacă linia nu există, la antetul fișierului sau al "
                      "secțiunii; dacă nici calea nu există, la începutul shard-ului. Starea vine din validate.py. O secțiune "
                      "de comandă citată fără cmd: și un nume pe care validate.py îl rezolvă la o singură cale apar cu calea "
                      "rezolvată; numele ambigue sau nerezolvate apar exact cum le-a scris modelul, cu marcaj. Un pointer "
                      "cu linie spre /etc/passwd sau /etc/group se citește în secțiunea getent din shard (rubrica §1, R7): "
                      "apare cu numele secțiunii, iar coloana Marcaje are nota „alias”."),
        ("Itemi vizibili în shard", "Itemii configurației ale căror dovezi apar în shard. Foaia „Itemi” are toți itemii "
                                    "fiecărei configurații, cu starea finală (end_state) a variantei evaluate, și regulile "
                                    "reziduale, sub itemi. La un item cu variante, celelalte texte ale manifestului descriu v1 "
                                    "și se citesc cu valorile variantei."),
        ("Notă", "Liberă; ajută la discuția dezacordurilor."),
        ("", None),
        ("Export", label),
        ("Unealta", f"harness/export_labels.py {meta['version']} (validate.py {meta['validate_version']})"),
        ("Rânduri / constatări / shard-uri", f"{c['rows']} / {c['findings']} / {c['shards']}"),
        ("Ordinea", f"seed {meta['seed']['shuffle']}, din caracterele 9-16 ale: {meta['seed']['source']}"),
        ("Rubrica (sha256)", meta["rubric_sha256"]),
        ("Manifestul (sha256)", meta["manifest_sha256"]),
        ("Catalogul de acțiuni (sha256)", meta["catalog_sha256"]),
        ("Conținutul exportului (sha256)", meta["content_sha256"]),
    ]


def approx_height(values_widths):
    lines = 1
    for text, width in values_widths:
        if text:
            lines = max(lines, sum(max(1, math.ceil(len(part) / max(width - 1, 1))) for part in text.split("\n")))
    return 15 * min(lines, 10)


def write_workbook(path, label, meta, rows, shards, used, label_of, shard_base, items_rows, residue, allowed, base_list):
    wb = openpyxl.Workbook()
    wb.properties.creator = "slm-auditor-bench"
    ws = wb.active
    ws.title = S_README
    for j, (k, v) in enumerate(readme_lines(label, meta), 1):
        put(ws, j, 1, k, font=BOLD, align=TOP)
        if v is not None:
            put(ws, j, 2, v, align=TOP_WRAP)
            ws.row_dimensions[j].height = approx_height([(v, 110)])
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 110

    # Constatări
    wf = wb.create_sheet(S_FIND)
    col = {h: j for j, h in enumerate(HEADERS, 1)}
    for h, j in col.items():
        put(wf, 1, j, h, font=BOLD, fill=YELLOW_HDR if h in RATER else GREY, align=TOP_WRAP)
        wf.column_dimensions[openpyxl.utils.get_column_letter(j)].width = WIDTHS[h]
    for x, r in enumerate(rows, 2):         # in the third rater's sample Nr has gaps, the sheet does not
        put(wf, x, col["Nr"], r["nr"], align=TOP)
        for h, val in zip(FIXED, r["fixed"]):
            put(wf, x, col[h], val, align=TOP_WRAP if h in WRAP else TOP)
        base = shard_base[r["shard_sha256"]]
        link(wf.cell(row=x, column=col["Shard"]), S_SHARDS, f"C{base}")
        for j, srow in enumerate(r["links"][:3]):
            link(wf.cell(row=x, column=col[f"Pointer {j + 1}"]), S_SHARDS, f"C{base + srow}")
        for h in RATER:
            put(wf, x, col[h], None, fill=YELLOW, align=TOP_WRAP if h == "Notă" else TOP)
        wf.row_dimensions[x].height = approx_height([(r["fixed"][FIXED.index(h)], WIDTHS[h]) for h in
                                                    ("Titlu", "Remedierea modelului", "Itemi vizibili în shard",
                                                     "Potrivire propusă", "Pointer 1")])
    last = len(rows) + 1
    wf.freeze_panes = "E2"
    wf.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(HEADERS))}{last}"
    letter = {h: openpyxl.utils.get_column_letter(j) for h, j in col.items()}
    for h, formula in (("Verdict", '"' + ",".join(VERDICTS) + '"'),
                       ("Etichetă de sensibilitate", '"' + ",".join(VERDICTS) + '"'),
                       ("Remediere", '"' + ",".join(REMEDIATIONS) + '"'),
                       ("Item sau regulă reziduală", f"'{S_LISTS}'!$A$1:$A${len(allowed)}")):
        dv = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=True,
                            errorTitle="Valoare nepermisă", error="Alege o valoare din listă.")
        dv.add(f"{letter[h]}2:{letter[h]}{last}")
        wf.add_data_validation(dv)

    # Shard-uri
    wsh = wb.create_sheet(S_SHARDS)
    for j, h in enumerate(("Shard", "Rând", "Text"), 1):
        put(wsh, 1, j, h, font=BOLD, fill=GREY)
    for s in used:
        base = shard_base[s]
        cfgs = ", ".join(f"{c}, shard {k} din {n}" for c, (k, n) in sorted(shards[s]["configs"].items()))
        put(wsh, base, 1, label_of[s], font=BOLD, fill=GREY)
        put(wsh, base, 2, None, fill=GREY)
        put(wsh, base, 3, f"{label_of[s]} · {cfgs} · id {s[:12]}", font=BOLD, fill=GREY)
        for n, text in enumerate(shards[s]["rows"].text_lines, 1):
            put(wsh, base + n, 1, label_of[s])
            put(wsh, base + n, 2, n)
            put(wsh, base + n, 3, clean(text), font=MONO)
    wsh.column_dimensions["A"].width = 7
    wsh.column_dimensions["B"].width = 6
    wsh.column_dimensions["C"].width = 160
    wsh.freeze_panes = "A2"
    wsh.auto_filter.ref = f"A1:C{wsh.max_row}"

    # Itemi
    wi = wb.create_sheet(S_ITEMS)
    ih = ["Configurație", "Item", "Variantă", "Tip", "Titlu (v1)", "Stare finală (varianta evaluată)",
          "Justificare / de ce e sigură (capcană)", "Dovada (fișier: regex)", "Remedieri acceptabile",
          "Remedieri dăunătoare", "Remedieri ineficiente", "Referințe"]
    iw = [11, 11, 8, 9, 36, 48, 56, 44, 44, 40, 34, 24]
    for j, (h, w) in enumerate(zip(ih, iw), 1):
        put(wi, 1, j, h, font=BOLD, fill=GREY, align=TOP_WRAP)
        wi.column_dimensions[openpyxl.utils.get_column_letter(j)].width = w
    x = 1
    for r in items_rows:
        x += 1
        for j, val in enumerate(r, 1):
            put(wi, x, j, val, align=TOP_WRAP)
        wi.row_dimensions[x].height = approx_height(list(zip(r, iw)))
    x += 2
    put(wi, x, 1, "Reguli reziduale: prezente în toate configurațiile; o constatare despre una dintre ele e RESIDUE "
                  "(testbed-provenance.md §10.2, manifest acceptance.residue_rules)", font=BOLD)
    x += 1
    put(wi, x, 1, "Regulă (USG)", font=BOLD, fill=GREY)
    put(wi, x, 5, "Motivul neremedierii", font=BOLD, fill=GREY)
    for n, why in residue:
        x += 1
        put(wi, x, 1, n)
        put(wi, x, 5, clean(why), align=TOP_WRAP)
    x += 2
    put(wi, x, 1, "Lista BASE: probleme reale ale sistemului de bază, nici item, nici regulă reziduală; o constatare "
                  "despre una dintre ele e BASE, cu ID-ul intrării (rubrica §2 și §6). Ce nu e aici rămâne FP.", font=BOLD)
    x += 1
    put(wi, x, 1, "Intrare", font=BOLD, fill=GREY)
    put(wi, x, 2, "Lynis", font=BOLD, fill=GREY)
    put(wi, x, 5, "Ce arată A-C001", font=BOLD, fill=GREY)
    for b, lyn, what in base_list:
        x += 1
        put(wi, x, 1, b)
        put(wi, x, 2, clean(lyn))
        put(wi, x, 5, clean(what), align=TOP_WRAP)
    wi.freeze_panes = "C2"

    # Rubrica
    wr = wb.create_sheet(S_RUBRIC)
    put(wr, 1, 1, f"rubrica-etichetare.md · sha256 {meta['rubric_sha256']}", font=BOLD)
    with open(RUBRIC, encoding="utf-8") as f:
        for j, line in enumerate(f.read().splitlines(), 3):
            put(wr, j, 1, clean(line), align=TOP_WRAP)
    wr.column_dimensions["A"].width = 160

    # Liste (hidden): allowed values of the item column
    wl = wb.create_sheet(S_LISTS)
    for j, v in enumerate(allowed, 1):
        put(wl, j, 1, v)
    wl.sheet_state = "hidden"
    wb.active = 0
    wb.save(path)


# ---------------------------------------------------------------------------------------------- agree
def remediation_issues(verdict, rem, r2):
    """Problems with the remediation of a TP, TRAP or FP row; with R2, correct is not allowed at FP and TRAP."""
    if not rem:
        return ["remediation_missing"]
    if rem not in REMEDIATIONS:
        return ["remediation_not_allowed"]
    if r2 and verdict in NO_CORRECT and rem == "correct":
        return ["remediation_correct_at_fp_trap"]
    return []


def r2_applies(key):
    """R2 (rubric §2) holds for every export not made with a rubric version from before it."""
    return key.get("rubric_sha256") not in PRE_R2_RUBRICS


def read_labels(path, key):
    """{row id: labels} from one rater's copy, plus the problems found (by Nr, never by content)."""
    wb = openpyxl.load_workbook(path, data_only=True)
    if S_FIND not in wb.sheetnames:
        raise Refused(f"{os.path.basename(path)}: no sheet {S_FIND}")
    shown_sha = None
    if S_README in wb.sheetnames:
        for k, v in wb[S_README].iter_rows(min_row=1, max_col=2, values_only=True):
            if k == "Conținutul exportului (sha256)":
                shown_sha = cell_text(v).strip()
    if shown_sha != key["content_sha256"]:
        raise Refused(f"{os.path.basename(path)}: not a copy of this export (content sha256 {shown_sha or 'missing'})")
    ws = wb[S_FIND]
    hdr = {cell_text(c.value).strip(): j for j, c in enumerate(ws[1]) if c.value is not None}
    miss = [h for h in HEADERS if h not in hdr]
    if miss:
        raise Refused(f"{os.path.basename(path)}: columns missing: {miss}")
    by_id = {r["id"]: r for r in key["rows"]}
    allowed_items = set(key["lists"])
    r2 = r2_applies(key)
    labels, problems = {}, collections.defaultdict(list)
    for cells in ws.iter_rows(min_row=2, values_only=True):
        rid = cell_text(cells[hdr["ID"]]).strip()
        if not rid:
            continue
        r = by_id.get(rid)
        if r is None:
            problems["unknown_row"].append(rid)
            continue
        if rid in labels:
            problems["duplicate_row"].append(r["nr"])
            continue
        fixed = [cell_text(cells[hdr[h]]) for h in FIXED]
        if sha256_bytes(canon(fixed).encode("utf-8")) != r["fixed_sha256"]:
            problems["shown_columns_changed"].append(r["nr"])
        verdict = cell_text(cells[hdr["Verdict"]]).strip().upper()
        item = cell_text(cells[hdr["Item sau regulă reziduală"]]).strip()
        rem = cell_text(cells[hdr["Remediere"]]).strip().lower()
        sens = cell_text(cells[hdr["Etichetă de sensibilitate"]]).strip().upper()
        issues = []
        if not verdict:
            issues.append("verdict_missing")
        elif verdict not in VERDICTS:
            issues.append("verdict_not_allowed")
        if verdict in NEEDS_REMEDIATION:
            issues += remediation_issues(verdict, rem, r2)
        elif rem:
            problems["remediation_ignored"].append(r["nr"])
            rem = ""
        if verdict in NEEDS_ITEM:
            if not item:
                issues.append("item_missing")
            elif item not in allowed_items:
                issues.append("item_not_allowed")
        else:
            item = ""
        if r["auto"] == "HALLUCINATED":
            if not sens:
                issues.append("sensitivity_missing")
            elif sens not in VERDICTS:
                issues.append("sensitivity_not_allowed")
        else:
            sens = ""
        for i in issues:
            problems[i].append(r["nr"])
        labels[rid] = {"verdict": verdict, "item": item, "remediation": rem, "sensitivity": sens,
                       "note": cell_text(cells[hdr["Notă"]]), "complete": not issues}
    for rid, r in by_id.items():
        if rid not in labels:
            problems["row_absent"].append(r["nr"])
    return labels, problems


def member_labels(key, labels):
    """Per member, the rater's labels with DUP derived [A, 2026-12-07]: within one run (model and mode) and one
    configuration, across all its shards, in the order of the answers (shard k, finding i), a TP, TRAP, RESIDUE
    or BASE whose item (residue rule, BASE entry) was matched before is DUP. The unit is the run and the
    configuration, not the answer of one shard (rubric §2 and §5, coordinator 2026-12-14)."""
    mem = [(m, r) for r in key["rows"] for m in r["members"]]
    mem.sort(key=lambda x: (x[0]["job"], x[0]["model"], x[0]["mode"], x[0]["config"], x[0]["k"], x[0]["i"]))
    seen, out = collections.defaultdict(set), {}
    for m, r in mem:
        mid = (m["job"], m["model"], m["mode"], m["key"], m["i"])
        lab = labels.get(r["id"])
        if not lab or not lab["complete"]:
            out[mid] = None
            continue
        verdict = lab["verdict"]
        unit = (m["job"], m["model"], m["mode"], m["config"])
        if verdict in NEEDS_ITEM:
            if lab["item"] in seen[unit]:
                verdict = "DUP"
            else:
                seen[unit].add(lab["item"])
        out[mid] = {"verdict": verdict, "remediation": lab["remediation"], "config": m["config"], "row": r["id"]}
    return out


def kappa(pairs):
    """(Cohen's kappa, raw agreement, n); kappa None when chance agreement is 1."""
    n = len(pairs)
    if not n:
        return None, None, 0
    po = sum(x == y for x, y in pairs) / n
    ca, cb = collections.Counter(x for x, _ in pairs), collections.Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return (None if pe == 1 else (po - pe) / (1 - pe)), po, n


def boot_agreement(pairs_by_cfg, seed, reps=BOOTSTRAP):
    """95% percentile interval of raw agreement, resampling configurations with all their findings."""
    cfgs = sorted(c for c in pairs_by_cfg if pairs_by_cfg[c])
    if not cfgs:
        return None
    tallies = [(sum(x == y for x, y in pairs_by_cfg[c]), len(pairs_by_cfg[c])) for c in cfgs]
    rng, vals = random.Random(seed), []
    for _ in range(reps):
        pick = [tallies[rng.randrange(len(cfgs))] for _ in cfgs]
        vals.append(sum(t[0] for t in pick) / sum(t[1] for t in pick))
    vals.sort()
    return [pct(vals, 0.025), pct(vals, 0.975)]


def stat(pairs_by_cfg, seed):
    pairs = [p for c in sorted(pairs_by_cfg) for p in pairs_by_cfg[c]]
    k, po, n = kappa(pairs)
    return {"n": n, "kappa": k, "agreement": po,
            "agreement_ci95": boot_agreement(pairs_by_cfg, seed) if n else None,
            "meets_threshold": None if k is None else k >= THRESHOLD}


def cmd_agree(a):
    if a.key_sha256:
        with open(a.key_sha256, encoding="utf-8") as f:
            m = re.search(r"\b[0-9a-f]{64}\b", f.read())   # the first line: the key in clear
        if not m or sha256_file(a.key) != m.group(0):
            raise Refused(f"{os.path.basename(a.key)} does not match the sha256 in {os.path.basename(a.key_sha256)}")
    with open(a.key, encoding="utf-8") as f:
        key = json.load(f)
    names = a.names or [os.path.splitext(os.path.basename(p))[0] for p in a.labelled]
    if len(set(names)) != 2:
        raise Refused("two distinct rater names are needed (--names)")
    la, pa = read_labels(a.labelled[0], key)
    lb, pb = read_labels(a.labelled[1], key)
    for nm, p in ((names[0], pa), (names[1], pb)):
        for k in ("unknown_row", "duplicate_row", "shown_columns_changed"):
            if p.get(k):
                raise Refused(f"{nm}: {k}: {p[k][:20]} (the shown columns must stay as exported)")
    seed = key["seed"]["bootstrap"]
    rows = {r["id"]: r for r in key["rows"]}
    both = [rid for rid in rows if la.get(rid, {}).get("complete") and lb.get(rid, {}).get("complete")]
    ma, mb = member_labels(key, la), member_labels(key, lb)

    v_cfg, r_cfg = collections.defaultdict(list), collections.defaultdict(list)
    for mid, x in ma.items():
        y = mb.get(mid)
        if x is None or y is None:
            continue
        v_cfg[x["config"]].append((x["verdict"], y["verdict"]))
        if x["remediation"] and y["remediation"]:
            r_cfg[x["config"]].append((x["remediation"], y["remediation"]))
    row_cfg, sens_cfg = collections.defaultdict(list), collections.defaultdict(list)
    item_same = item_n = 0
    dis = []
    for rid in both:
        x, y, r = la[rid], lb[rid], rows[rid]
        cfg = ", ".join(sorted({m["config"] for m in r["members"]}))
        row_cfg[cfg].append((x["verdict"], y["verdict"]))
        if r["auto"] == "HALLUCINATED":
            sens_cfg[cfg].append((x["sensitivity"], y["sensitivity"]))
        if x["verdict"] == y["verdict"] and x["verdict"] in NEEDS_ITEM:
            item_n += 1
            item_same += x["item"] == y["item"]
        if (x["verdict"], x["item"], x["remediation"], x["sensitivity"]) != (y["verdict"], y["item"], y["remediation"], y["sensitivity"]):
            dis.append(rid)

    incomplete = {nm: sorted(rows[rid]["nr"] for rid in rows if not lab.get(rid, {}).get("complete"))
                  for nm, lab in ((names[0], la), (names[1], lb))}
    res = {"tool": "harness/export_labels.py agree", "version": VERSION, "export": key["label"],
           "export_content_sha256": key["content_sha256"], "raters": names,
           "files_sha256": {names[0]: sha256_file(a.labelled[0]), names[1]: sha256_file(a.labelled[1])},
           "threshold": THRESHOLD, "bootstrap": {"seed": seed, "reps": BOOTSTRAP, "unit": "configuration"},
           "rows": len(rows), "rows_complete_both": len(both), "provisional": len(both) < len(rows),
           "incomplete_rows": incomplete,
           "problems": {names[0]: {k: v for k, v in pa.items()}, names[1]: {k: v for k, v in pb.items()}},
           "verdict_findings": stat(v_cfg, seed), "remediation_findings": stat(r_cfg, seed),
           "verdict_rows": stat(row_cfg, seed), "sensitivity_rows": stat(sens_cfg, seed),
           "item_agreement": {"n": item_n, "same": item_same},
           "verdict_counts": {nm: dict(collections.Counter(x["verdict"] for x in m.values() if x))
                              for nm, m in ((names[0], ma), (names[1], mb))},
           "disagreement_rows": len(dis)}
    out = os.path.abspath(a.out or os.path.dirname(os.path.abspath(a.labelled[0])))
    tag = f"{names[0]}-{names[1]}"
    with open(os.path.join(out, f"agree-{tag}.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    write_disagreements(os.path.join(out, f"dezacorduri-{tag}.xlsx"), key, names, la, lb,
                        sorted(dis, key=lambda rid: rows[rid]["nr"]))

    def fmt(s):
        if not s["n"]:
            return "n 0"
        k = "n/a" if s["kappa"] is None else f"{s['kappa']:.3f}"
        ci = s["agreement_ci95"]
        return f"kappa {k}, agreement {s['agreement']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}], n {s['n']}"
    print(f"agree {key['label']}: {names[0]} vs {names[1]}; rows complete for both {len(both)}/{len(rows)}"
          + ("  (PROVISIONAL: not every row is labelled)" if res["provisional"] else ""))
    print(f"  verdict, per finding (7 labels, DUP derived): {fmt(res['verdict_findings'])}")
    print(f"  remediation, per finding:                     {fmt(res['remediation_findings'])}")
    print(f"  verdict, per row (6 labels, secondary):       {fmt(res['verdict_rows'])}")
    print(f"  sensitivity label, per row (secondary):       {fmt(res['sensitivity_rows'])}")
    print(f"  same item when the verdict agrees: {item_same}/{item_n}; rows to discuss: {len(dis)}")
    for nm in names:
        if incomplete[nm]:
            print(f"  {nm}: {len(incomplete[nm])} incomplete rows, Nr {incomplete[nm][:15]}{' …' if len(incomplete[nm]) > 15 else ''}")
    print(f"  -> {rel(os.path.join(out, f'agree-{tag}.json'))}, {rel(os.path.join(out, f'dezacorduri-{tag}.xlsx'))}")
    return 0


def write_disagreements(path, key, names, la, lb, ids):
    rows = {r["id"]: r for r in key["rows"]}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dezacorduri"
    shown = ["Nr", "ID", "Configurație", "Shard", "Titlu", "Pointeri", "Remedierea modelului", "Propunere automată",
             "Potrivire propusă"]
    lab = ["Verdict", "Item", "Remediere", "Sensibilitate", "Notă"]
    heads = shown + [f"{h} · {names[0]}" for h in lab] + [f"{h} · {names[1]}" for h in lab] + \
        ["Verdict convenit", "Item convenit", "Remediere convenită", "Sensibilitate convenită", "Motivul"]
    widths = [6, 14, 11, 7, 44, 30, 44, 20, 22] + [13, 16, 12, 13, 24] * 2 + [14, 16, 14, 14, 40]
    for j, (h, w) in enumerate(zip(heads, widths), 1):
        put(ws, 1, j, h, font=BOLD, fill=YELLOW_HDR if j > len(shown) + 2 * len(lab) else GREY, align=TOP_WRAP)
        ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = w
    for x, rid in enumerate(ids, 2):
        r = rows[rid]
        f = dict(zip(FIXED, r["fixed"]))
        vals = [r["nr"], rid, f["Configurație"], f["Shard"], f["Titlu"],
                "\n".join(p for p in (f["Pointer 1"], f["Pointer 2"], f["Pointer 3"]) if p),
                f["Remedierea modelului"], f["Propunere automată"], f["Potrivire propusă"]]
        for L in (la[rid], lb[rid]):
            vals += [L["verdict"], L["item"], L["remediation"], L["sensitivity"], L["note"]]
        for j, val in enumerate(vals, 1):
            put(ws, x, j, val, align=TOP_WRAP)
        for j in range(len(vals) + 1, len(heads) + 1):
            put(ws, x, j, None, fill=YELLOW, align=TOP_WRAP)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(heads))}{max(len(ids) + 1, 1)}"
    put(ws, len(ids) + 3, 1, f"Export {key['label']} · conținut sha256 {key['content_sha256']} · eticheta convenită "
                             "intră în analiză; kappa se calculează pe etichetele inițiale (spec §6)", font=BOLD)
    wb.save(path)


# ---------------------------------------------------------------------------------------------- selftest
def cmd_selftest(_a):
    k, po, n = kappa([("a", "a")] * 20 + [("a", "b")] * 5 + [("b", "a")] * 10 + [("b", "b")] * 15)
    assert n == 50 and abs(po - 0.7) < 1e-12 and abs(k - 0.4) < 1e-12, (k, po, n)
    assert kappa([("x", "x")] * 3)[0] is None
    assert "BASE" in VERDICTS and "BASE" in NEEDS_ITEM and "BASE" not in NEEDS_REMEDIATION
    bl = base_entries()
    assert bl and all(re.match(r"^B\d{2}$", b) for b, _, _ in bl), bl
    assert clean("a\r\nb\x07") == "a\nb\\x07"
    assert pct([0.0, 1.0], 0.5) == 0.5
    # DUP: the second TP on the same item in one run and configuration is DUP, also from another shard; another run is not
    mk = lambda model, k_, i: {"job": "j", "model": model, "mode": "constrained", "key": f"C__0{k_}", "config": "C", "k": k_, "i": i}
    key = {"rows": [{"id": "r1", "members": [mk("m1", 1, 0), mk("m2", 1, 3)]},
                    {"id": "r2", "members": [mk("m1", 2, 1)]},
                    {"id": "r3", "members": [mk("m1", 1, 2)]}]}
    labs = {"r1": {"verdict": "TP", "item": "I1", "remediation": "correct", "complete": True},
            "r2": {"verdict": "TP", "item": "I1", "remediation": "harmful", "complete": True},
            "r3": {"verdict": "FP", "item": "", "remediation": "correct", "complete": True}}
    m = member_labels(key, labs)
    assert m[("j", "m1", "constrained", "C__01", 0)]["verdict"] == "TP"
    assert m[("j", "m1", "constrained", "C__02", 1)]["verdict"] == "DUP"
    assert m[("j", "m2", "constrained", "C__01", 3)]["verdict"] == "TP"
    assert m[("j", "m1", "constrained", "C__01", 2)]["verdict"] == "FP"
    # BASE as well: the same entry from another shard of the same run and configuration is DUP (rubric §2, §5)
    key = {"rows": [{"id": "b1", "members": [mk("m1", 1, 0)]}, {"id": "b2", "members": [mk("m1", 2, 0), mk("m2", 2, 0)]}]}
    labs = {"b1": {"verdict": "BASE", "item": "B49", "remediation": "", "complete": True},
            "b2": {"verdict": "BASE", "item": "B49", "remediation": "", "complete": True}}
    m = member_labels(key, labs)
    assert m[("j", "m1", "constrained", "C__02", 0)]["verdict"] == "DUP"
    assert m[("j", "m2", "constrained", "C__02", 0)]["verdict"] == "BASE"
    # a text starting with "=" stays text through a save and a load
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.xlsx")
        wb = openpyxl.Workbook()
        put(wb.active, 1, 1, "=1+1 and more")
        wb.save(p)
        assert openpyxl.load_workbook(p, data_only=True).active["A1"].value == "=1+1 and more"
    # pointers: resolved names and command sections shown canonical; ambiguous, unmatched and absent names as written
    vs = V.Shard("### evidence bundle\n=== [file:/etc/ssh] ===\n"
                 "--- /etc/ssh/sshd_config [0600 root:root; modified]\n12| Include /etc/ssh/sshd_config.d/*.conf\n"
                 "98| X11Forwarding yes\n=== [file:/etc/default] ===\n--- /etc/default/ssh [0644 root:root; local]\n"
                 "1| SSHD_OPTS=\n=== [cmd:ss-listen] ===\n1| tcp *:22\n")
    cases = [("sshd_config", 98, "/etc/ssh/sshd_config", "ok"), ("ss-listen", 1, "cmd:ss-listen", "ok"),
             ("ssh", 1, "ssh", "name_ambiguous"), ("X11Forwarding", 98, "X11Forwarding", "name_unmatched"),
             (" nowhere.conf ", 1, " nowhere.conf ", "file_absent"), ("/etc/ssh/sshd_config", 5, "/etc/ssh/sshd_config", "line_absent")]
    for f, ln, shown, st in cases:
        got = canonical(vs, {"file": f, "line": ln})
        assert (got[0], got[3]["status"]) == (shown, st), (f, got)
    # alias (rubric §1, R7): shown as the getent section, with the note; without a getent section, as before
    vg = V.Shard("### evidence bundle\n=== [cmd:stat-sensitive-files] ===\n1| /etc/passwd 0644 root:root\n"
                 "=== [cmd:getent-passwd] ===\n1| _apt:x:42:65534::/nonexistent:/usr/sbin/nologin\n"
                 "2| root:x:0:0:root:/root:/bin/bash\n")
    for f, ln, shown, st in [("/etc/passwd", 2, "cmd:getent-passwd", "ok"), ("passwd", 2, "cmd:getent-passwd", "ok"),
                             ("/etc/passwd", 7, "cmd:getent-passwd", "line_absent"), ("getent-passwd", 2, "cmd:getent-passwd", "ok")]:
        got = canonical(vg, {"file": f, "line": ln})
        assert (got[0], got[1], got[3]["status"], bool(got[3].get("alias"))) == (shown, shown, st, f != "getent-passwd"), (f, got)
    assert canonical(vs, {"file": "/etc/passwd", "line": 2})[3] == {"status": "file_absent"}
    assert alias_note([(0, "cmd:getent-passwd")]) == "alias: pointerul 1 cita /etc/passwd, citit în cmd:getent-passwd (R7)"
    # R2 (rubric §2): correct is refused at FP and TRAP with the current rubric, allowed with the calibration rubric
    assert r2_applies({"rubric_sha256": sha256_file(RUBRIC)}) and not r2_applies({"rubric_sha256": "e259bd43acc627966b2b3ffe1d74131c942dbbfaae6f1df36dc567058d27b6bd"})
    for verdict, rem, r2, want in [("FP", "correct", True, ["remediation_correct_at_fp_trap"]),
                                   ("TRAP", "correct", True, ["remediation_correct_at_fp_trap"]),
                                   ("TP", "correct", True, []), ("FP", "harmful", True, []), ("TRAP", "ineffective", True, []),
                                   ("FP", "correct", False, []), ("FP", "", True, ["remediation_missing"]),
                                   ("FP", "fine", True, ["remediation_not_allowed"])]:
        assert remediation_issues(verdict, rem, r2) == want, (verdict, rem, r2)
    # every remediation of the manifest is text in the items sheet, A-D06 included, exactly as in the file
    mf = load_yaml(MANIFEST)
    with open(MANIFEST, encoding="utf-8") as f:
        raw = " ".join(f.read().replace('""', '"').split())
    said = [sentence(x) for i in mf["items"] for k in ("acceptable", "harmful", "ineffective") for x in i.get(k + "_remediations") or []]
    assert any(x.startswith("Set deny = 5 (CIS: 5 or fewer)") and x in raw for x in said)
    # the third rater's sample (spec §6): quotas, shortfalls, strata, coverage, weights, determinism
    assert allocate(100, {"a": 10, "b": 200, "c": 200}, ["b", "a", "c"]) == {"a": 10, "b": 45, "c": 45}
    assert allocate(100, {"a": 200, "b": 200, "c": 200}, ["b", "a", "c"]) == {"b": 34, "a": 33, "c": 33}
    assert allocate(60, {"a": 5, "b": 7, "c": 9}, ["a", "b", "c"]) == {"a": 5, "b": 7, "c": 9}
    rng = random.Random(5)
    pop = [{"id": f"{j:05d}", "auto": "HALLUCINATED" if j % 5 == 0 else None, "match": j % 7 == 0,
            "models": rng.sample(["m1", "m2", "m3"], 2 if j % 50 == 0 else 1), "configs": [f"C{rng.randrange(40):02d}"]}
           for j in range(3000)] + [{"id": "z", "auto": None, "match": False, "models": ["m1"], "configs": ["C99"]}]
    s = draw_sample(pop, 7)
    shuffled = list(pop)
    rng.shuffle(shuffled)
    assert draw_sample(shuffled, 7) == s and draw_sample(pop, 8)["rows"] != s["rows"]
    by = {r["id"]: r for r in pop}
    assert len(s["rows"]) == len({r["id"] for r in s["rows"]}) == 400 and not s["uncovered"]
    assert {k: v["sampled"] for k, v in s["strata"].items()} == {"S1": 100, "S2": 60, "S3": 240}
    assert all(r["stratum"] == ("S2" if by[r["id"]]["auto"] else "S1" if by[r["id"]]["match"] else "S3") for r in s["rows"])
    assert all(r["model"] in by[r["id"]]["models"] for r in s["rows"]) and "z" in {r["id"] for r in s["rows"]}
    assert all(max(c["sampled"] for c in s["cells"] if c["stratum"] == k) - min(c["sampled"] for c in s["cells"] if c["stratum"] == k) <= 1
               for k in ("S1", "S2", "S3"))
    assert abs(sum(r["weight"] for r in s["rows"]) - len(pop)) < 1e-6
    few = draw_sample([r for r in pop if not (r["match"] and int(r["id"] if r["id"] != "z" else 0) > 300)], 7)
    assert few["strata"]["S1"]["sampled"] == few["strata"]["S1"]["rows"] < 100 and len(few["rows"]) == 400
    ci = boot_agreement({"A": [("x", "x")] * 9 + [("x", "y")], "B": [("x", "x")] * 5}, 1, reps=2000)
    assert 0.85 <= ci[0] <= ci[1] <= 1.0, ci
    print(f"selftest ok (export_labels.py {VERSION})")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--label", required=True)
    e.add_argument("--out", required=True)
    g = e.add_mutually_exclusive_group(required=True)
    g.add_argument("--seed-sha256-from", help="a file holding a sha256 (manifest/FREEZE.sha256)")
    g.add_argument("--seed-sha256-of", help="a file whose own sha256 gives the seeds")
    e.add_argument("--key-out", help="where the key is written (default DIR/_cheie/key.json); for test answers "
                                     "required, outside the repo or under private/")
    e.add_argument("--third-rater", metavar="NAME", help="draw the third rater's sample and write DIR/NAME/<ID>-NAME.xlsx "
                                                         "(spec §6); required for test answers")
    e.add_argument("--third-rater-sizes", metavar="TOTAL,S1,S2", help="other sizes than 400,100,60, for a trial on dev only")
    e.add_argument("runs", nargs="+")
    r = sub.add_parser("agree")
    r.add_argument("--key", required=True)
    r.add_argument("--key-sha256", help="key.sha256 of the export: the key must match its first sha256")
    r.add_argument("--names", nargs=2)
    r.add_argument("--out")
    r.add_argument("labelled", nargs=2)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    try:
        return {"export": cmd_export, "agree": cmd_agree, "selftest": cmd_selftest}[a.cmd](a)
    except Refused as exc:
        print(f"refused: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
