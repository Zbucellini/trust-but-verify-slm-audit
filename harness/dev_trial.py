#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - end-to-end trial of the third rater's extraction and of analyze.py on dev (harness spec §9, step 5)

  dev_trial.py --out DIR [--work DIR]

  Reads dev data only (jobs dev-it1 and dev-it2, the calibration labels of labelling/dev-calib). In a work
  directory outside the repo:
  1. validates copies of the dev answers again with the current validate.py (the results in the repo stay as
     they are: they were validated with 0.6.0, before the alias of rubric §1, R7);
  2. exports them with the current export_labels.py, with a third rater's sample of 100 rows (S1 at most 20,
     S2 20), because dev has fewer rows than the 400 of the rule;
  3. carries the calibration labels to that export, finding by finding. The initial labels are from before
     R1-R9: a remediation "correct" at FP or TRAP becomes "ineffective" (R2); nothing else changes. The third
     rater's copy is the coordinator's one, restricted to the sample: against her it must agree on every row;
  4. runs agree, fills the agreed labels of the calibration, runs analyze.py and writes its report to DIR.
  The figures check the scripts. They are not results (spec §6).
"""
import argparse, json, os, shutil, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import export_labels as E  # noqa: E402
import validate as V  # noqa: E402

CALIB = os.path.join(HERE, "labelling", "dev-calib")
RUNS = [(job, run) for job in ("dev-it1", "dev-it2")
        for run in ("Qwen3.5-4B/constrained", "Llama-3.2-3B-Instruct/constrained", "gemma-4-E4B-it/both")]
SIZES = "100,20,20"
FIELDS = {"verdict": "Verdict", "item": "Item sau regulă reziduală", "remediation": "Remediere", "sensitivity": "Etichetă de sensibilitate"}
AGREED = {"verdict": "Verdict convenit", "item": "Item convenit", "remediation": "Remediere convenită", "sensitivity": "Sensibilitate convenită"}


def member_ids(row):
    return [(m["job"], m["model"], m["mode"], m["key"], m["i"]) for m in row["members"]]


def carry(old_key, new_key, old_labels):
    """The old label of every new row; the members of a new row must all have the same one."""
    by_member = {mid: old_labels[r["id"]] for r in old_key["rows"] for mid in member_ids(r) if r["id"] in old_labels}
    out, changed = {}, 0
    for r in new_key["rows"]:
        labs = [by_member.get(mid) for mid in member_ids(r)]
        if any(x != labs[0] for x in labs):
            raise E.Refused(f"row {r['nr']}: members with different calibration labels")
        if labs[0] is None:
            continue
        lab = dict(labs[0])
        if lab["verdict"] in E.NO_CORRECT and lab["remediation"] == "correct":
            lab["remediation"] = "ineffective"
            changed += 1
        out[r["id"]] = lab
    return out, changed


def fill(src, dst, labels, headers, sheet):
    wb = E.openpyxl.load_workbook(src)
    ws = wb[sheet]
    col = {E.cell_text(c.value).strip(): c.column for c in ws[1]}
    for x in range(2, ws.max_row + 1):
        lab = labels.get(E.cell_text(ws.cell(row=x, column=col["ID"]).value).strip())
        if lab:
            for f, h in headers.items():
                ws.cell(row=x, column=col[h]).value = lab[f] or None
    wb.save(dst)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", help="work directory (default: a temporary one, removed at the end)")
    a = ap.parse_args(argv)
    work = os.path.abspath(a.work) if a.work else tempfile.mkdtemp(prefix="dev-trial-")
    try:
        for job, run in RUNS:
            dst = os.path.join(work, "results", job, *run.split("/"))
            shutil.copytree(os.path.join(HERE, "results", job, *run.split("/")), dst, dirs_exist_ok=True)
            if V.main(["--job", os.path.join(E.JOBS, job), dst]):
                return 1
        exp = os.path.join(work, "export")
        if E.main(["export", "--label", "proba", "--out", exp, "--seed-sha256-of", os.path.join(HERE, "prompt", "system.txt"),
                   "--third-rater", "TAI", "--third-rater-sizes", SIZES] + [os.path.join(work, "results", j, *r.split("/")) for j, r in RUNS]):
            return 1
        with open(os.path.join(CALIB, "_cheie", "key.json"), encoding="utf-8") as f:
            old_key = json.load(f)
        key_path = os.path.join(exp, "_cheie", "key.json")
        with open(key_path, encoding="utf-8") as f:
            new_key = json.load(f)
        files, old = {}, {}
        for nm in ("andrei", "mira"):
            old[nm], _ = E.read_labels(os.path.join(CALIB, f"dev-calib-{nm}.xlsx"), old_key)
            labs, changed = carry(old_key, new_key, old[nm])
            print(f"calibration labels of {nm}: {len(labs)} rows, {changed} remediations 'correct' at FP or TRAP read as 'ineffective' (R2)")
            files[nm] = os.path.join(exp, f"proba-{nm}.xlsx")
            fill(os.path.join(exp, "proba.xlsx"), files[nm], labs, FIELDS, E.S_FIND)
            if nm == "mira":
                files["TAI"] = os.path.join(exp, "TAI", "proba-TAI-completat.xlsx")
                fill(os.path.join(exp, "TAI", "proba-TAI.xlsx"), files["TAI"], labs, FIELDS, E.S_FIND)
        if E.main(["agree", "--key", key_path, "--key-sha256", os.path.join(exp, "key.sha256"), "--names", "andrei", "mira", "--out", exp,
                   files["andrei"], files["mira"]]):
            return 1
        conv, _n = A.agreed_labels(old_key, old["andrei"], old["mira"], ("andrei", "mira"), os.path.join(CALIB, "dezacorduri-andrei-mira.xlsx"))
        conv, _n = carry(old_key, new_key, conv)
        dis = os.path.join(exp, "dezacorduri-andrei-mira.xlsx")
        fill(dis, dis, conv, AGREED, "Dezacorduri")
        res, findings = A.run(types.SimpleNamespace(key=key_path, key_sha256=os.path.join(exp, "key.sha256"), labels=[files["andrei"], files["mira"]],
                                                    names=["andrei", "mira"], agreed=dis, third=files["TAI"]))
        if any(e[f]["total"]["same"] != e[f]["total"]["n"] for n, e in res["third_rater"]["against"].items() if n == "mira" for f in e):
            raise E.Refused("the third rater's copy is the coordinator's, but does not agree with hers on every row")
        A.write(res, findings, os.path.abspath(a.out))
        print(f"trial done -> {E.rel(a.out)}")
        return 0
    except E.Refused as exc:
        print(f"refused: {exc}")
        return 1
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
