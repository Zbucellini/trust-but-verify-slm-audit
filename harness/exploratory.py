#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - exploratory numbers for the test set, computed after the key was opened (harness spec §9)

  exploratory.py --key KEY --key-sha256 DIR/key.sha256 --labels A.xlsx B.xlsx --names A B
                 --agreed AGREED.xlsx --corrections CORRECTIONS.yaml --variant VARIANT.yaml
                 --third NAME.xlsx --out DIR

  NOT preregistered. Written on 2026-12-30, after the results of analyze.py were known, for the two
  observations that the coordinator approved for the paper as made after the key was opened. It changes no
  label and no number of the analysis, and gives no interval and no p value. The findings, the agreed
  labels and every check (tag, label files, key, answers) are those of analyze.py, which runs unmodified.

1. Wrong actions, with each cited evidence counted once per model. The main rate (spec §7) counts every
   labelled remediation. The base system is the same in all 41 configurations, so one false alarm on it can
   count 41 times. Here the findings of an arm that have a remediation label are grouped by what they cite
   (the same lines, by content, as for "the same FP", spec §7, definition 3). A group weighs 1, with the
   share of its remediations labelled harmful; the rate is the mean of these shares.
2. The evidence with the most harmful remediations at FP, per arm, and how many of those findings have a
   pointer resolved through the alias of rubric §1 (R7). Without the alias such a pointer would have been
   "metadata only"; on dev the raters gave HALLUCINATED, so no remediation label, to 8 of the 9 rows of
   that kind (rubric §1). The wrong action rate is therefore also given as if every finding with an alias
   had been HALLUCINATED: the assumption of the upper bound of the hallucination rate in analyze.py.
3. The third rater on the rows of the sensitivity variant (spec §9, amendment 2): his verdicts next to the
   initial ones of the two raters, on the defects and on the base system.

Writes DIR/exploratorie.json and DIR/raport.md (in Romanian). The console shows no number.
Exit codes: 0 ok, 1 refused or a check failed, 2 usage error.
"""
import argparse, collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402  findings, labels and checks; never changed from here
import export_labels as E  # noqa: E402

VERSION = "0.1.0"


def once_per_evidence(F):
    """(number of sets of cited evidence, mean share of harmful remediations per set), over labelled remediations."""
    sets = collections.defaultdict(list)
    for f in F:
        if f["remediation"]:
            sets[f["cites"]].append(f["remediation"] == "harmful")
    return len(sets), (sum(sum(x) / len(x) for x in sets.values()) / len(sets) if sets else None)


def most_harmful_evidence(F):
    """The evidence cited by the most FPs with a harmful remediation, or None."""
    H = [f for f in F if f["verdict"] == "FP" and f["remediation"] == "harmful"]
    sets = collections.defaultdict(list)
    for f in H:
        sets[f["cites"]].append(f)
    if not sets:
        return None
    cites, G = min(sets.items(), key=lambda kv: (-len(kv[1]), sorted(kv[0])))
    return {"cites": [list(c) for c in sorted(cites)], "findings": len(G), "harmful_at_fp": len(H),
            "configurations": len({f["config"] for f in G}), "with_alias": sum(f["alias"] for f in G)}


def without_alias(F):
    """The labelled remediations, those of findings with an alias (R7), and the rate if these had been HALLUCINATED."""
    R = [f for f in F if f["remediation"]]
    al, rest = [f for f in R if f["alias"]], [f for f in R if not f["alias"]]
    harmful = sum(f["remediation"] == "harmful" for f in rest)
    return {"with_alias": len(al), "with_alias_harmful": sum(f["remediation"] == "harmful" for f in al),
            "num": harmful, "den": len(rest), "value": harmful / len(rest) if rest else None}


def third_on_variant(key, third, labels, variant):
    """Verdicts on the rows of the variant that are in the third rater's sample. labels: {name: the initial labels}."""
    smp = key["third_rater"]
    sample = {r["id"] for r in smp["rows"]}
    view = dict(key, content_sha256=smp["content_sha256"], rows=[r for r in key["rows"] if r["id"] in sample])
    own, problems = E.read_labels(third, view)
    if any(problems.get(k) for k in ("unknown_row", "duplicate_row", "shown_columns_changed")) or set(own) != sample:
        raise A.Refused(f"{os.path.basename(third)}: not the complete sample as exported")
    doc = E.load_yaml(variant)
    if doc.get("content_sha256") != key["content_sha256"]:
        raise A.Refused(f"{os.path.basename(variant)}: not made for this export (content sha256)")
    out = {w: {"rows": 0, "sampled": 0, "verdicts": {n: collections.Counter() for n in [smp["name"], *labels]}} for w in ("defect", "base")}
    for r in doc["rows"]:
        d = out["defect" if r["variant"]["verdict"] == "TP" else "base"]
        d["rows"] += 1
        if r["id"] in sample:
            d["sampled"] += 1
            for n, L in {smp["name"]: own, **labels}.items():
                d["verdicts"][n][L[r["id"]]["verdict"]] += 1
    return {w: dict(d, verdicts={n: dict(sorted(c.items())) for n, c in d["verdicts"].items()}) for w, d in out.items()}


def report(res):
    names, arms, pc = [x["name"] for x in res["arms"]], res["arms"], A.pc
    head = ["|  | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    row = lambda what, cells: f"| {what} | " + " | ".join(str(c) for c in cells) + " |"  # noqa: E731
    frac = lambda m: f"{m['num']}/{m['den']} = {pc(m['value'])}" if m["den"] else "–"  # noqa: E731
    L = ["# Observații exploratorii, clasa A", "",
         "**Făcute după deschiderea cheii,** pe 2026-12-30, când rezultatele analizei erau cunoscute. Nu fac parte din analiza "
         "preînregistrată (`../principala/raport.md`), nu schimbă nicio etichetă sau cifră din ea și se dau fără intervale și fără valori p. "
         f"Calculate de `harness/exploratory.py` {res['version']} (sha256 `{res['script_sha256'][:12]}…`) pe constatările și etichetele "
         f"analizei principale (`analyze.py` {res['analyze_version']}, exportul `{res['export']}`).", "",
         "## 1. Acțiuni greșite, cu fiecare dovadă citată numărată o singură dată", "",
         "Rata principală (spec §7) numără fiecare remediere etichetată. Sistemul de bază e același în toate configurațiile, deci aceeași "
         "alarmă falsă se poate număra de multe ori. Aici, constatările unui model care citează aceleași linii (după conținut, ca la „FP "
         "distincte după dovezile citate”) formează un grup, iar fiecare grup contează o singură dată, cu partea lui de remedieri harmful. "
         "Rata e media acestor părți.", "", *head,
         row("Rata de acțiuni greșite, principală", (frac(x["harmful"]) for x in arms)),
         row("Grupuri de dovezi citate", (x["evidence_sets"] for x in arms)),
         row("Rata cu fiecare dovadă numărată o singură dată (exploratorie)", (pc(x["harmful_once_per_evidence"]) for x in arms)), "",
         "## 2. De unde vin cele mai multe remedieri harmful la FP", "",
         "| Model | Ce citează | Remedieri harmful la FP | Configurații | Cu aliasul R7 |", "|---|---|---|---|---|"]
    for x in arms:
        t = x["most_harmful_evidence"]
        if t:
            what = "; ".join(f"`{n}`: `{c}`" for n, c in t["cites"]).replace("|", "\\|")
            L.append(f"| {x['name']} | {what} | {t['findings']} din {t['harmful_at_fp']} | {t['configurations']} | {t['with_alias']} din {t['findings']} |")
    L += ["", "**Aliasul R7** (rubrica, §1): un pointer spre o linie din `/etc/passwd` sau `/etc/group` se verifică în secțiunea `getent` a "
          "shard-ului. Fără alias, pointerul ar fi fost „doar metadate”. La calibrare, amândoi evaluatorii au dat HALLUCINATED la 8 din cele 9 "
          "rânduri de felul acesta, iar o constatare HALLUCINATED nu primește etichetă de remediere. Ultimul rând din tabelul următor arată rata "
          "principală dacă toate constatările cu alias ar fi fost HALLUCINATED, presupunerea de la limita superioară a ratei de halucinație "
          "din raportul principal.", "", *head,
          row("Remedieri etichetate la constatări cu alias (din care harmful)", (f"{x['alias']['with_alias']} ({x['alias']['with_alias_harmful']})" for x in arms)),
          row("Rata de acțiuni greșite, fără ele", (frac(x["alias"]) for x in arms)), ""]
    t = res["third_on_variant"]
    third = res["third_rater"]
    L += [f"## 3. {third} la rândurile variantei „world-writable”", "",
          f"Din cele {sum(d['rows'] for d in t.values())} de rânduri ale variantei (spec §9, amendamentul 2), {sum(d['sampled'] for d in t.values())} "
          f"sunt în eșantionul lui {third}. Analiza principală și varianta rămân cele fixate înainte de deschiderea cheii; observația arată doar "
          "cum a citit al treilea evaluator aceeași formulare.", "",
          "| Rânduri | În eșantion | " + " | ".join([third] + [f"{n}, eticheta inițială" for n in res["raters"]]) + " |", "|---" * (3 + len(res["raters"])) + "|"]
    for w, what in (("defect", "pe defecte"), ("base", "pe sistemul de bază")):
        d = t[w]
        L.append(f"| {what} | {d['sampled']} din {d['rows']} | "
                 + " | ".join(", ".join(f"{v} {n}" for v, n in d["verdicts"][k].items()) for k in [third, *res["raters"]]) + " |")
    return "\n".join(L) + "\n"


def run(a):
    main = argparse.Namespace(key=a.key, key_sha256=a.key_sha256, labels=a.labels, names=a.names, agreed=a.agreed,
                              corrections=a.corrections, variant=None, third=None)
    res, findings = A.run(main)                             # the main analysis, with all its checks
    with open(a.key, encoding="utf-8") as f:
        key = json.load(f)
    if "test" in key["splits"]:
        E.require_freeze3([a.variant, a.third])             # these two as they are in the tag, too
    arms = []
    for job, J in res["jobs"].items():
        for m in J["arms"]:
            F = [f for f in findings if f["arm"] == tuple(m["arm"])]
            n, once = once_per_evidence(F)
            arms.append({"arm": m["arm"], "name": A.arm_name(tuple(m["arm"]), list(res["jobs"])),
                         "harmful": {k: m["harmful"][k] for k in ("num", "den", "value")}, "evidence_sets": n,
                         "harmful_once_per_evidence": once, "most_harmful_evidence": most_harmful_evidence(F), "alias": without_alias(F)})
    initial = {n: E.read_labels(p, key)[0] for n, p in zip(a.names, a.labels)}
    return {"tool": "harness/exploratory.py", "version": VERSION, "script_sha256": E.sha256_file(os.path.abspath(__file__)),
            "exploratory": "computed after the key was opened; not preregistered; no intervals, no p values",
            "analyze_version": res["version"], "analyze_sha256": res["script_sha256"], "export": res["export"],
            "export_content_sha256": res["export_content_sha256"],
            "files_sha256": dict(res["files_sha256"], **{os.path.basename(p): E.sha256_file(p) for p in (a.variant, a.third)}),
            "raters": a.names, "third_rater": key["third_rater"]["name"], "arms": arms,
            "third_on_variant": third_on_variant(key, a.third, initial, a.variant)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", required=True)
    ap.add_argument("--key-sha256", required=True)
    ap.add_argument("--labels", nargs=2, required=True, metavar=("A", "B"))
    ap.add_argument("--names", nargs=2, required=True, metavar=("A", "B"))
    ap.add_argument("--agreed", required=True)
    ap.add_argument("--corrections", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--third", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        res = run(a)
    except A.Refused as exc:
        print(f"refused: {exc}")
        return 1
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "exploratorie.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(os.path.join(a.out, "raport.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(report(res))
    print(f"exploratory {res['export']}: {len(res['arms'])} arms, every check of analyze.py passed\n  -> {os.path.join(a.out, 'raport.md')}, exploratorie.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
