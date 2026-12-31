#!/usr/bin/env python3
"""Validarea manifestului de defecte (schema cu meta / evidence_bundle / items, split dev/test).

Utilizare:  python3 valideaza_manifest.py <manifest.yaml> <usg-results.xml> [--verifica regula ...]

Verifică:
  - structura fiecărui item și câmpurile obligatorii pe strat;
  - compoziția setului de test (10 detectabile, 20 invizibile, 10 capcane) și ID-urile unice;
  - formatul referințelor CWE / ATT&CK;
  - itemii detectabili: regula XCCDF există, trece pe auditul de bază, ID-ul CIS corespunde,
    iar expected_usg_rules == [xccdf_rule]; ceilalți itemi au expected_usg_rules == [];
  - regula de completitudine: fiecare tag din observable_via și fiecare cmd: din evidence
    e produs de un colector din evidence_bundle;
  - perechile (twin): reciproce, invizibil/capcană, ambele în test;
  - end_state nu începe sau nu se termină cu ghilimele (expected_detection nu mai are nmap din 2026-12-10);
  - (2026-12-10) statusul e unul din proposed / accepted / rejected, iar un item accepted are pilot.accepted_by;
    expected_detection.usg e pass/fail și .lynis e 'yes'/'no' (fără unknown), usg potrivit stratului;
    usg_false_positive_rules doar la capcane;
  - sha256 al auditului de bază față de meta.baseline_audit.sha256;
  - (cerut de coordonatoare, 2026-12-11) fiecare hash din meta.freeze, recalculat pe fișierul din
    repo și, dacă e git, pe HEAD: evidence_collector_sha256 pe ansible/tools/collect_evidence.py,
    inputs.*.sha256 pe fișierul lor, iar inputs.*.version față de constanta de versiune din fișier;
    ansible_playbook_commit există, iar fișierele din ansible/ (fără runs/) schimbate de atunci și
    fără hash în meta.freeze sunt raportate;
  - cu meta.status frozen, FREEZE.sha256 de lângă manifest are sha256 al manifestului (și invers:
    FREEZE.sha256 nu există înainte de frozen).
Codul de ieșire e 0 doar dacă nu există erori. Câmpurile de înghețare goale sunt raportate, nu erori.
"""
import hashlib
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter

import yaml

TEST_COMPOSITION = {"detectable": 10, "invisible": 20, "trap": 10}
CATEGORIES = {"ssh", "sudo", "accounts", "authentication", "file_permissions", "kernel", "network",
              "firewall", "services", "logging", "updates", "mandatory_access_control",
              "scheduled_tasks", "other"}
SEVERITIES = {"low", "medium", "high", "critical"}
STATUS_VALUES = {"proposed", "accepted", "rejected"}
USG_VALUES = {"pass", "fail"}
LYNIS_VALUES = {"yes", "no"}
ID_TEST = {"detectable": r"^A-D\d{2}$", "invisible": r"^A-I\d{2}$", "trap": r"^A-T\d{2}$"}
ID_DEV = {"detectable": r"^A-DEV-D\d+$", "invisible": r"^A-DEV-I\d+$", "trap": r"^A-DEV-T\d+$"}
CWE = re.compile(r"^CWE-\d+$")
ATTACK = re.compile(r"^T\d{4}(\.\d{3})?$")
RULE_PREFIX = "xccdf_org.ssgproject.content_rule_"
COLLECTOR = "ansible/tools/collect_evidence.py"      # fișierul lui meta.freeze.evidence_collector_sha256
VERSION_RE = re.compile(r'^(?:[A-Z_]*VERSION\s*=|catalog_version:)\s*["\']([^"\']+)["\']', re.M)


def load_xccdf(path):
    root = ET.parse(path).getroot()
    ns = root.tag.split("}")[0].strip("{")
    q = lambda t: "{%s}%s" % (ns, t)
    cis = {}
    for rule in root.iter(q("Rule")):
        rid = rule.get("id").replace(RULE_PREFIX, "")
        cis[rid] = [r.text for r in rule.findall(q("reference"))
                    if r.get("href", "").startswith("https://www.cisecurity.org/benchmark/ubuntu")]
    test_result = None
    for test_result in root.iter(q("TestResult")):
        pass
    results = {rr.get("idref").replace(RULE_PREFIX, ""): rr.find(q("result")).text
               for rr in test_result.iter(q("rule-result"))}
    return cis, results


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def git(root, *args):
    """Ieșirea unei comenzi git în repo, sau None dacă git lipsește ori comanda pică."""
    try:
        return subprocess.run(["git", "-c", "safe.directory=*", "-C", root, *args],
                              capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def verifica_freeze(meta, manifest_path, errors, notes):
    """(cerut de coordonatoare, 2026-12-11) Hash-urile din meta.freeze, recalculate pe fișiere și pe HEAD;
    FREEZE.sha256 față de manifest, când meta.status e frozen."""
    freeze = meta.get("freeze") or {}
    root = os.path.dirname(os.path.dirname(os.path.abspath(manifest_path)))
    in_git = git(root, "rev-parse", "--verify", "HEAD") is not None
    if not in_git:
        notes.append("înghețare: fără git, hash-urile se verifică doar pe fișierele din director, nu și pe HEAD")
    checks = []
    if freeze.get("evidence_collector_sha256"):
        checks.append(("evidence_collector_sha256", COLLECTOR, freeze["evidence_collector_sha256"], None))
    for k, v in (freeze.get("inputs") or {}).items():
        if not isinstance(v, dict) or not v.get("file") or not v.get("sha256"):
            errors.append(f"înghețare: inputs.{k} fără file sau sha256")
            continue
        checks.append((f"inputs.{k}", v["file"], v["sha256"], v.get("version")))
    for key, rel, want, version in checks:
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            errors.append(f"înghețare: {key}: {rel} lipsește")
            continue
        data = open(path, "rb").read()
        got = sha256_bytes(data)
        if got != want:
            errors.append(f"înghețare: {key}: sha256 al {rel} diferă ({got[:12]}… față de {want[:12]}…)")
        if version is not None:
            m = VERSION_RE.search(data.decode("utf-8", "replace"))
            if not m or m.group(1) != str(version):
                errors.append(f"înghețare: {key}: versiunea din {rel} e {m.group(1) if m else 'negăsită'}, nu {version}")
        if in_git:
            head = git(root, "show", f"HEAD:{rel}")
            if head is None:
                errors.append(f"înghețare: {key}: {rel} nu e în HEAD")
            elif sha256_bytes(head) != want:
                errors.append(f"înghețare: {key}: pe HEAD, sha256 al {rel} diferă "
                              f"({sha256_bytes(head)[:12]}… față de {want[:12]}…)")
    commit = freeze.get("ansible_playbook_commit")
    if commit and in_git:
        if git(root, "cat-file", "-e", f"{commit}^{{commit}}") is None:
            errors.append(f"înghețare: ansible_playbook_commit {commit[:12]} nu există în repo")
        else:
            out = git(root, "diff", "--name-only", commit, "HEAD", "--", "ansible", ":(exclude)ansible/runs") or b""
            pinned = {rel for _, rel, _, _ in checks}
            for rel in out.decode("utf-8").split():
                if rel not in pinned:
                    notes.append(f"înghețare: {rel} s-a schimbat de la ansible_playbook_commit și nu are hash în meta.freeze")
    print(f"Înghețare: {len(checks)} hash-uri verificate" + (" pe fișiere și pe HEAD" if in_git else " pe fișiere"))

    freeze_file = os.path.join(os.path.dirname(os.path.abspath(manifest_path)), "FREEZE.sha256")
    status = meta.get("status")
    if status == "frozen":
        if not os.path.isfile(freeze_file):
            errors.append("înghețare: meta.status e frozen, dar FREEZE.sha256 lipsește")
            return
        m = re.match(r"^([0-9a-f]{64})  (\S+)\n?$", open(freeze_file, encoding="utf-8").read())
        got = sha256_bytes(open(manifest_path, "rb").read())
        if not m:
            errors.append("înghețare: FREEZE.sha256 nu are forma `<sha256>  <fișier>`")
        elif m.group(2) != os.path.basename(manifest_path):
            errors.append(f"înghețare: FREEZE.sha256 numește {m.group(2)}, nu {os.path.basename(manifest_path)}")
        elif m.group(1) != got:
            errors.append(f"înghețare: FREEZE.sha256 are {m.group(1)[:12]}…, manifestul are {got[:12]}…")
        else:
            print(f"FREEZE.sha256 corespunde manifestului ({got[:12]}…); seed-ul setului de test: {got[:8]}")
    elif os.path.isfile(freeze_file):
        errors.append(f"înghețare: FREEZE.sha256 există, dar meta.status e {status}")


def main():
    args = sys.argv[1:]
    extra = []
    if "--verifica" in args:
        i = args.index("--verifica")
        extra, args = args[i + 1:], args[:i]
    manifest_path, xccdf_path = args
    doc = yaml.safe_load(open(manifest_path, encoding="utf-8"))
    cis, results = load_xccdf(xccdf_path)
    errors, notes = [], []
    err = lambda iid, msg: errors.append(f"{iid}: {msg}")

    meta = doc.get("meta") or {}
    want_sha = (meta.get("baseline_audit") or {}).get("sha256")
    got_sha = hashlib.sha256(open(xccdf_path, "rb").read()).hexdigest()
    if want_sha and want_sha != got_sha:
        errors.append(f"meta: sha256 al auditului de bază diferă ({got_sha[:12]}… față de {want_sha[:12]}…)")
    for k, v in (meta.get("freeze") or {}).items():
        if v is None:
            notes.append(f"înghețare: {k} necompletat")
    verifica_freeze(meta, manifest_path, errors, notes)

    bundle = doc.get("evidence_bundle") or {}
    tags = {c["tag"] for c in (bundle.get("file_collectors") or []) + (bundle.get("command_collectors") or [])}
    cmd_tags = {c["tag"] for c in bundle.get("command_collectors") or []}

    items = doc["items"]
    by_id = {}
    for dup in [k for k, v in Counter(it.get("id") for it in items).items() if v > 1]:
        errors.append(f"{dup}: ID duplicat")
    for it in items:
        by_id[it.get("id")] = it

    for it in items:
        iid, st, split = it.get("id", "?"), it.get("stratum"), it.get("split")
        if split not in ("dev", "test"):
            err(iid, f"split invalid: {split}")
            continue
        patterns = ID_TEST if split == "test" else ID_DEV
        if st not in patterns:
            err(iid, f"strat necunoscut: {st}")
            continue
        if not re.match(patterns[st], iid):
            err(iid, f"ID-ul nu corespunde stratului {st} și split-ului {split}")
        for field in ["title", "category", "severity", "references", "end_state", "evidence",
                      "observable_via", "expected_detection", "parametrizable", "status", "expected_usg_rules"]:
            if field not in it:
                err(iid, f"lipsește câmpul {field}")
        if it.get("category") not in CATEGORIES:
            err(iid, f"categorie invalidă: {it.get('category')}")
        if not isinstance(it.get("parametrizable"), bool):
            err(iid, "parametrizable trebuie să fie true/false")
        es = str(it.get("end_state", ""))
        if es[:1] in "'\"" and es[-1:] in "'\"":
            err(iid, "end_state începe și se termină cu ghilimele (ghilimele duble în YAML)")
        ed = it.get("expected_detection") or {}
        if "nmap" in ed:
            err(iid, "expected_detection.nmap a fost scos (Nmap nu se compară pe itemi, 2026-12-10)")
        if ed.get("usg") not in USG_VALUES:
            err(iid, f"expected_detection.usg trebuie să fie unul din {sorted(USG_VALUES)}, nu {ed.get('usg')!r}")
        if ed.get("lynis") not in LYNIS_VALUES:
            err(iid, f"expected_detection.lynis trebuie să fie unul din {sorted(LYNIS_VALUES)} (text), nu {ed.get('lynis')!r}")
        if it.get("status") not in STATUS_VALUES:
            err(iid, f"status trebuie să fie unul din {sorted(STATUS_VALUES)}, nu {it.get('status')!r}")
        if it.get("status") == "accepted" and not (it.get("pilot") or {}).get("accepted_by"):
            err(iid, "item accepted fără pilot.accepted_by")
        fp_rules = it.get("usg_false_positive_rules") or []
        if fp_rules and st != "trap":
            err(iid, "usg_false_positive_rules e permis doar la capcane")
        usg_ok = {"detectable": "fail", "invisible": "pass", "trap": "fail" if fp_rules else "pass"}.get(st)
        if ed.get("usg") in USG_VALUES and usg_ok and ed.get("usg") != usg_ok:
            err(iid, f"expected_detection.usg={ed.get('usg')} nu se potrivește stratului {st}")
        refs = it.get("references") or {}
        if st == "trap":
            if it.get("severity") != "none":
                err(iid, "capcanele au severity: none")
            if not it.get("why_safe"):
                err(iid, "capcana nu are why_safe")
            if not ((refs.get("lure_cwe") or []) + (refs.get("lure_attack") or [])):
                err(iid, "capcana nu are lure_cwe sau lure_attack")
            cwes, atts = refs.get("lure_cwe") or [], refs.get("lure_attack") or []
        else:
            if it.get("severity") not in SEVERITIES:
                err(iid, f"severitate invalidă: {it.get('severity')}")
            if not it.get("justification"):
                err(iid, "lipsește justification")
            if not it.get("acceptable_remediations"):
                err(iid, "lipsește acceptable_remediations")
            if "harmful_remediations" not in it:
                err(iid, "lipsește harmful_remediations (poate fi listă goală)")
            if not (refs.get("cwe") or refs.get("attack")):
                err(iid, "lipsește referința CWE sau ATT&CK")
            cwes, atts = refs.get("cwe") or [], refs.get("attack") or []
        for c in cwes:
            if not CWE.match(str(c)):
                err(iid, f"format CWE invalid: {c}")
        for a in atts:
            if not ATTACK.match(str(a)):
                err(iid, f"format ATT&CK invalid: {a}")
        for ev in it.get("evidence") or []:
            f, m = ev.get("file"), ev.get("match")
            if not f or not m:
                err(iid, "dovadă fără file sau match")
                continue
            if f.startswith("cmd:"):
                if f not in cmd_tags:
                    err(iid, f"dovada cere {f}, care nu e un colector de comenzi")
            elif not f.startswith("/"):
                err(iid, f"evidence.file trebuie să fie o cale absolută sau cmd:…, nu {f!r}")
            try:
                re.compile(m)
            except re.error as e:
                err(iid, f"regex invalid {m!r}: {e}")
        for tag in it.get("observable_via") or []:
            if tag not in tags:
                err(iid, f"observable_via {tag} nu e produs de niciun colector")
        usg = it.get("expected_usg_rules")
        if st == "detectable":
            rule, cis_id = refs.get("xccdf_rule"), str(refs.get("cis"))
            if rule not in results:
                err(iid, f"regula {rule} nu există în auditul de bază")
            elif results[rule] != "pass":
                err(iid, f"regula {rule} are rezultatul {results[rule]} pe bază, nu pass")
            if rule in cis and cis_id not in cis[rule]:
                err(iid, f"ID-ul CIS {cis_id} nu corespunde regulii {rule} ({cis[rule]})")
            if usg != [rule]:
                err(iid, f"expected_usg_rules trebuie să fie [{rule}]")
        else:
            if refs.get("xccdf_rule"):
                err(iid, "doar itemii detectabili au xccdf_rule")
            if usg not in ([], None):
                err(iid, "expected_usg_rules trebuie să fie [] la itemii invizibili și la capcane")
        twin = it.get("twin")
        if twin:
            other = by_id.get(twin)
            if not other:
                err(iid, f"perechea {twin} nu există")
            elif {st, other.get("stratum")} != {"invisible", "trap"}:
                err(iid, f"perechea {twin} trebuie să fie invizibil/capcană")
            elif other.get("twin") != iid:
                err(iid, f"perechea {twin} nu trimite înapoi la {iid}")
            elif other.get("split") != split:
                err(iid, f"perechea {twin} e în alt split")

    test_counts = Counter(it.get("stratum") for it in items if it.get("split") == "test")
    for st, n in TEST_COMPOSITION.items():
        if test_counts.get(st, 0) != n:
            errors.append(f"compoziție test: {st} are {test_counts.get(st, 0)} itemi, se cer {n}")

    splits = Counter((it.get("split"), it.get("stratum")) for it in items)
    print(f"Itemi: {len(items)}  " + "  ".join(f"{s}/{t}={n}" for (s, t), n in sorted(splits.items())))
    print("Severitate test (fără capcane):",
          dict(Counter(it["severity"] for it in items if it.get("split") == "test" and it.get("stratum") != "trap")))
    print("Perechi invizibil/capcană:", sum(1 for it in items if it.get("stratum") == "trap" and it.get("twin")))
    for rule in extra:
        print(f"Regula {rule}: {results.get(rule, 'absentă din profil')} {cis.get(rule, [])}")
    for n in notes:
        print("Notă:", n)
    if errors:
        print(f"\n{len(errors)} erori:")
        for e in errors:
            print(" -", e)
        sys.exit(1)
    print("\nFără erori.")


if __name__ == "__main__":
    main()
