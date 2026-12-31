#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - USG and Lynis per occurrence on the 40 test configurations, computed after the key was opened

  python3 -I usg_lynis_per_occurrence.py [--out DIR]          run from ansible/

  NOT preregistered (harness/spec-harness-v0.md §9), like harness/exploratory.py. The coordinator's script of
  2026-12-30, written after the results of harness/analyze.py were known, for Table 11 and Figure 3 of the paper, which
  put every auditor on the same occurrences. Its provisional bootstrap was replaced with the one of analyze.py, and the
  report was added. It changes no label and no number of the analysis and gives no p value.

Reads runs/*/lynis-report.dat, runs/*/usg-check.txt, runs/pilot-results.tsv, configs/test-set.yml and the manifest.
An occurrence is one item in one of the three configurations that contain it (40 items, 120 occurrences).
  USG           detects a detectable item when every rule of its expected_usg_rules goes pass -> fail against A-C001.
                No rule is expected for an invisible item. A trap alarm is the measured false positive of A-T09.
  Lynis         detects an item when the report has a new pair (test id, key), i.e. one that A-C001 does not have, and
                the same variant of the item gave that pair in its pilot (tools/pilot_report.py; manifest,
                acceptance.lynis_detects_rule). Every new pair must belong to an item of the configuration.
  Lynis strict  only pairs from warning and suggestion lines count (acceptance.lynis_detects_strict_rule).
Intervals: Boot and metric of harness/analyze.py, imported, so the resamples are those of the models: items drawn with
their three occurrences, 10,000 times, seed 7e95b0a7 (hex 17-24 of the sha256 in manifest/FREEZE.sha256).

Prints the counts and the intervals; with --out, writes DIR/usg-lynis.json (every number) and DIR/raport.md (in
Romanian). Needs the packages of analyze.py; leave out -I if they are installed for the user only.
Exit codes: 0 ok, 1 a check failed, 2 usage error.
"""
import argparse, collections, csv, json, os, re, sys

import yaml

sys.path.insert(0, "tools")
import pilot_report as P  # noqa: E402  the pairs and the rule of the pilot
sys.path.insert(0, os.path.join("..", "harness"))
import analyze as A  # noqa: E402  Boot, tally and metric; never changed from here

VERSION, CLEAN, SEED = "1.0.0", "A-C001", 0x7e95b0a7
MANIFEST, TEST_SET, PILOT = "../manifest/manifest-class-A-v1.yaml", "configs/test-set.yml", "runs/pilot-results.tsv"
STRATA = {"detectable": A.RO["detection_detectable"], "invisible": A.RO["detection_invisible"], "trap": A.RO["trap_alarm"]}
AUDITORS = {"usg": "USG", "lynis": "Lynis", "lynis_strict": "Lynis, regula strictă"}
GROUP = {"detectable": "detectabil", "invisible": "invizibil", "trap": "capcană"}


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def pkey(i, v):
    return i if v == "v1" else f"{i}-{v}"


def pairs_of(s):
    return set() if s in ("-", "", None) else {tuple(x.split(" ", 1)) for x in s.split("; ")}


def strict_pairs(lines):
    return {P.pair(l) for l in lines if not l.startswith("details") and P.test_id(l) not in P.NOISE}


def flipped(path):
    """The rules that pass on A-C001 and fail here, from the lines written by tools/check_usg.py."""
    with open(path, encoding="utf-8") as f:
        return set(re.findall(r"^\S+\s+(\S+): pass -> fail\b", f.read(), re.M))


def occurrences():
    """One row per occurrence, the new pairs per configuration and those that belong to no item."""
    items = {i["id"]: i for i in load_yaml(MANIFEST)["items"]}
    with open(PILOT, encoding="utf-8", newline="") as f:
        pil = {r["item"]: r for r in csv.DictReader(f, delimiter="\t")}
    ctrl = P.lynis_lines(f"runs/{CLEAN}/lynis-report.dat")
    cs = strict_pairs(ctrl)
    rows, found, unattr = [], {}, []
    for c in load_yaml(TEST_SET)["configs"]:
        run = P.lynis_lines(f"runs/{c['id']}/lynis-report.dat")
        new, newS, used = set(P.lynis_diff(ctrl, run)[2]), strict_pairs(run) - cs, set()
        usg = flipped(f"runs/{c['id']}/usg-check.txt")
        for it in c["items"]:
            pr = pil[pkey(it["id"], it["variant"])]
            pp = pairs_of(pr["lynis_new_pairs"])
            hit = pp & new
            used |= hit
            exp = items[it["id"]].get("expected_usg_rules") or []
            if it["stratum"] == "detectable":
                u = bool(exp) and all(r in usg for r in exp)
            elif it["id"] == "A-T09":
                u = "sshd_set_max_auth_tries" in usg
            else:
                u = False
            rows.append({"config": c["id"], "item": it["id"], "variant": it["variant"], "stratum": it["stratum"], "usg": u,
                         "lynis": bool(hit), "lynis_strict": bool(pp & newS), "lynis_in_pilot": pr["lynis_detects"] == "true",
                         "lynis_pairs": sorted(" ".join(x) for x in hit)})
        if new:
            found[c["id"]] = sorted(" ".join(x) for x in new)
        unattr += [(c["id"], " ".join(x)) for x in sorted(new - used)]
    return rows, found, unattr, sum(not l.startswith("details") for l in ctrl)


def checks(rows, unattr):
    problems = [f"{c}: new Lynis pair of no item: {p}" for c, p in unattr]
    n = collections.Counter(r["item"] for r in rows)
    problems += [f"{i}: {k} occurrences, not 3" for i, k in sorted(n.items()) if k != 3]
    with open("../manifest/FREEZE.sha256", encoding="utf-8") as f:
        if int(f.read().split()[0][16:24], 16) != SEED:
            problems.append("the seed is not hex 17-24 of manifest/FREEZE.sha256")
    return problems


def intervals(rows):
    """{auditor: {stratum: num, den, value, ci95}}, on the resamples of analyze.py: the same units, order, seed and number."""
    out = {a: {} for a in AUDITORS}
    for s in STRATA:
        units = sorted({r["item"] for r in rows if r["stratum"] == s})
        boot = A.Boot(units, SEED, A.E.BOOTSTRAP)
        for a in AUDITORS:
            out[a][s], _ = A.metric(A.tally(units, ((r["item"], r[a], 1) for r in rows if r["stratum"] == s)), boot)
    return out


def report(res):
    names, b = list(AUDITORS.values()), res["bootstrap"]
    L = ["# USG și Lynis pe apariții, clasa A", "",
         "**Făcută după deschiderea cheii,** pe 2026-12-30, la cererea coordonatoarei, când rezultatele analizei erau cunoscute. Nu face "
         "parte din analiza preînregistrată (`../principala/raport.md`), nu schimbă nicio etichetă sau cifră din ea și se dă fără valori p. "
         f"Calculată de `ansible/usg_lynis_per_occurrence.py` {res['version']} (sha256 `{res['script_sha256'][:12]}…`) din rapoartele USG și "
         "Lynis ale celor 40 de configurații de test. În paranteze drepte: intervale bootstrap de 95%, cu reeșantionarea din `analyze.py` "
         f"{res['analyze_version']}, aceeași ca la modele: itemi, cu cele trei apariții, {b['reps']} de reeșantionări, seed {b['seed']} "
         f"(`{b['seed_hex']}`).", "", "|  | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    L += [f"| {what} | " + " | ".join(A.rate(res["auditors"][a][s]) for a in AUDITORS) + " |" for s, what in STRATA.items()]
    L += ["", "## Itemii raportați", "",
          f"Din {res['occurrences_per_item']} apariții ale fiecărui item. Itemii care lipsesc din tabel nu sunt raportați de niciuna dintre unelte.", "",
          "| Item | Grupa | " + " | ".join(names) + " | Perechea nouă din Lynis |", "|---" * (len(names) + 3) + "|"]
    L += [f"| {i} | {GROUP[d['stratum']]} | " + " | ".join(str(d[a]) for a in AUDITORS)
          + " | " + (", ".join(f"`{p}`" for p in d["lynis_pairs"]) or "–") + " |" for i, d in res["items"].items() if any(d[a] for a in AUDITORS)]
    n = res["lynis_new_pairs"]
    L += ["", f"Lynis dă {n['pairs']} perechi noi față de {CLEAN}, în {n['configurations']} din cele 40 de configurații. Neatribuite unui item: "
          f"{n['unattributed']}. Apariții la care Lynis dă alt rezultat decât în pilot: {n['differ_from_pilot']} din {n['occurrences']}.", "",
          "## Cum se citesc cifrele", "",
          "- **USG, 30/30 și 0/60:** țin de definiția grupelor, nu sunt o performanță măsurată. Un item e „detectabil” dacă USG raportează exact "
          "regulile așteptate și „invizibil” dacă USG nu raportează nicio regulă nouă (manifestul, `strata` și `acceptance`), iar o configurație "
          "care se abătea de la asta era respinsă.",
          "- **Intervalele [100,0%; 100,0%] și [0,0%; 0,0%]:** apar când toți itemii grupei se comportă la fel, deci reeșantionarea lor nu poate "
          "da altceva. Nu înseamnă că nu există incertitudine.",
          f"- **Ce nu e în tabel:** se numără doar ce apare în plus față de sistemul curat, {CLEAN}. Acolo Lynis dă deja "
          f"{res['clean']['lynis_warnings_and_suggestions']} de avertismente și sugestii, iar USG are {res['clean']['usg_residue_rules']} reguli "
          "eșuate (reziduul). La modele, constatările de pe sistemul de bază se numără separat, în raportul principal.",
          "- **Cum se stabilește o detecție:** la modele, prin eticheta evaluatorilor; la USG și la Lynis, printr-o regulă automată."]
    return "\n".join(L) + "\n"


def run():
    rows, found, unattr, clean_lines = occurrences()
    problems = checks(rows, unattr)
    items = {}
    for r in sorted(rows, key=lambda r: (r["item"], r["config"])):
        d = items.setdefault(r["item"], dict({"stratum": r["stratum"]}, **{a: 0 for a in AUDITORS}, lynis_pairs=[]))
        for a in AUDITORS:
            d[a] += r[a]
        d["lynis_pairs"] = sorted(set(d["lynis_pairs"]) | set(r["lynis_pairs"]))
    sha = A.E.sha256_file
    return {"tool": "ansible/usg_lynis_per_occurrence.py", "version": VERSION, "script_sha256": sha(os.path.abspath(__file__)),
            "exploratory": "computed after the key was opened; not preregistered; no p values", "analyze_version": A.VERSION,
            "files_sha256": {os.path.basename(p): sha(p) for p in ("../harness/analyze.py", "tools/pilot_report.py", MANIFEST, TEST_SET, PILOT)},
            "bootstrap": {"seed": SEED, "seed_hex": f"{SEED:08x}", "reps": A.E.BOOTSTRAP, "unit": "item, with its three occurrences"},
            "auditors": intervals(rows), "items": items, "occurrences_per_item": 3,
            "lynis_new_pairs": {"pairs": sum(map(len, found.values())), "configurations": len(found), "unattributed": len(unattr),
                                "differ_from_pilot": sum(r["lynis"] != r["lynis_in_pilot"] for r in rows), "occurrences": len(rows),
                                "by_configuration": found},
            "clean": {"configuration": CLEAN, "lynis_warnings_and_suggestions": clean_lines,
                      "usg_residue_rules": len(load_yaml(MANIFEST)["acceptance"]["residue_rules"])},
            "occurrences": rows}, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    res, problems = run()
    if problems:
        print("check failed: " + "; ".join(problems))
        return 1
    for name in AUDITORS:
        for s in STRATA:
            m = res["auditors"][name][s]
            print(f"{name:13s} {s:11s} {m['num']:2d}/{m['den']} = {100 * m['value']:5.1f}%  [{100 * m['ci95'][0]:.1f}, {100 * m['ci95'][1]:.1f}]")
    n = res["lynis_new_pairs"]
    print(f"new Lynis pairs: {n['pairs']} in {n['configurations']} configurations, unattributed: {n['unattributed']}, "
          f"occurrences that differ from the pilot: {n['differ_from_pilot']} of {n['occurrences']}")
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "usg-lynis.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
            f.write("\n")
        with open(os.path.join(a.out, "raport.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(report(res))
        print(f"  -> {os.path.join(a.out, 'raport.md')}, usg-lynis.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
