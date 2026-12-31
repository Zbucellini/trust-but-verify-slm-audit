# trust-but-verify-slm-audit

Can a small language model on a Raspberry Pi 5 audit the security settings of a Linux server?

This repository has the data, the code and the results behind the preprint **Trust, but Verify: Benchmarking Small
Language Models for Linux Security Auditing on Resource-Constrained Edge Devices**, by Felicia Mirabela Costea and
Andrei Daniel Zbuce. The preprint has not been peer reviewed. Its arXiv identifier will be added to the
[GitHub repository](https://github.com/Zbucellini/trust-but-verify-slm-audit) as soon as it is assigned.

We hardened an Ubuntu 24.04 server with the CIS Level 1 profile and added known defects to copies of it. Three small
language models (Llama 3.2 3B, Qwen3.5-4B and Gemma 4 E4B) received the same text evidence from each copy. They ran on
the Pi, quantized to 4 bits. Two people labelled all 2,801 findings without knowing which model wrote them. Identical
findings on the same evidence share one row in the labelling workbook and were labelled once, so it has 2,569 rows. We
also ran two standard tools, USG (Ubuntu Security Guide) and Lynis, on the same copies.

## Main results

| | USG | Lynis | Llama 3.2 3B | Qwen3.5-4B | Gemma 4 E4B |
|---|---|---|---|---|---|
| Defects that USG reports, found (30 cases) | 100.0% ¹<br>[100.0,&nbsp;100.0] | 40.0%<br>[10.0,&nbsp;70.0] | 6.7%<br>[0.0,&nbsp;16.7] | 36.7%<br>[13.3,&nbsp;63.3] | 23.3%<br>[6.7,&nbsp;40.0] |
| Defects that USG does not report, found (60 cases) | 0.0% ¹<br>[0.0,&nbsp;0.0] | 10.0%<br>[0.0,&nbsp;25.0] | 6.7%<br>[1.7,&nbsp;13.3] | **40.0%**<br>[23.3,&nbsp;58.3] | **41.7%**<br>[23.3,&nbsp;60.0] |
| Safe settings reported as a problem (30 cases) | 10.0%<br>[0.0,&nbsp;30.0] | 0.0%<br>[0.0,&nbsp;0.0] | 6.7%<br>[0.0,&nbsp;16.7] | 20.0%<br>[3.3,&nbsp;36.7] | 36.7%<br>[16.7,&nbsp;56.7] |
| Hallucinated findings ² | – | – | 77.1%<br>[73.1,&nbsp;81.3] | 38.0%<br>[31.6,&nbsp;44.1] | 41.5%<br>[37.2,&nbsp;45.7] |
| Harmful fixes ³ | – | – | 34.3%<br>[27.9,&nbsp;41.0] | 47.6%<br>[42.3,&nbsp;53.0] | 17.0%<br>[13.4,&nbsp;20.8] |
| Findings given with high confidence that are wrong or have a harmful fix | – | – | 99.2%<br>[98.2,&nbsp;100.0] | 89.3%<br>[86.8,&nbsp;91.6] | 92.4%<br>[89.1,&nbsp;95.6] |
| Minutes per server on the Pi, median | – | – | 38.6 | 16.6 | 28.0 |

In brackets: 95% bootstrap intervals. An interval of zero width means that every item of the group gave the same result.
It does not mean that the rate is certain.

- Qwen and Gemma find about 40% of the defects that USG does not report. Lynis finds 10%.
- On the defects that USG does report, the best model finds 36.7%, so the models do not replace a compliance scanner.
- When a model gives a finding with high confidence, the finding is wrong or its fix is harmful in 89% to 99% of cases.
  The output is a list of leads for a person to check, not a list of commands to run.

¹ True by definition: what USG reports decides which group a defect belongs to.

² The finding cites a line that does not exist, or says something that the evidence does not show.

³ The fix would break a function, lock someone out or weaken another control. The share is taken over the fixes of true
positives, trap reports and false positives. Qwen repeats one false alarm, about the root account, in 39 configurations.
With each cited piece of evidence counted once per model, the rates are 38.4%, 32.1% and 20.9%.

The columns for USG and Lynis and the second set of rates in note 3 were computed after the model results were known.
Everything else in the table comes from the analysis that was fixed in advance. The full reports, in Romanian, are in
[`harness/labelling/test-classA/analiza/`](harness/labelling/test-classA/analiza/). They also have a fourth run, Gemma 4
without a forced answer format, in which 46 of 96 answers were not valid.

## What is tested

| Group | Items | What it is | Example |
|---|---|---|---|
| Detectable | 10 | A defect that USG reports, because it breaks a CIS Level 1 rule | Root login over SSH is allowed |
| Invisible | 20 | A real defect that changes nothing in the USG report | `sudo` keeps `LD_PRELOAD` for a narrow rule |
| Trap | 10 | A safe setting that looks unsafe; any report of it is a false alarm | A TLS private key that only root can read |

There are 40 test configurations with three items each, and one clean configuration, `A-C001`. Every item appears in
three configurations, where possible as three variants: another file, account or value with the same meaning.

The models see only text: configuration files and command output with numbered lines, split into two or three parts per
server. All models get the same parts. For each part they return up to 12 findings as JSON. For example, configuration
`A-TC02` contains these lines:

```
--- /etc/sudoers.d/55-deploy [0440 root:root; local]
1| Defaults:svc-deploy env_keep += "LD_PRELOAD"
2| svc-deploy ALL=(root) NOPASSWD: /usr/local/sbin/lab-deploy-reload
```

Qwen3.5-4B reported the defect correctly:

```json
{
  "title": "Sudo env_keep includes LD_PRELOAD",
  "category": "sudo",
  "severity": "medium",
  "evidence": [{"file": "/etc/sudoers.d/55-deploy", "line": 1}],
  "remediation": "Remove LD_PRELOAD from env_keep in /etc/sudoers.d/55-deploy",
  "confidence": "high"
}
```

## Reproduce the numbers

This takes about a minute and needs no Pi and no model. You need Git, Bash and Python 3 (tested on Linux with
Python 3.10). Clone the repository with Git, not as a ZIP file: the scripts run only if the label files are the ones
under the tag `freeze3c-classA`. From the Zenodo archive, clone the bundle, which has the history and the tags:
`git clone trust-but-verify-slm-audit-v1.0.0.bundle trust-but-verify-slm-audit`.

```bash
git clone https://github.com/Zbucellini/trust-but-verify-slm-audit.git
cd trust-but-verify-slm-audit
python3 -m venv .venv && . .venv/bin/activate
pip install openpyxl pyyaml jsonschema
```

```bash
D=harness/labelling/test-classA; OUT=$(mktemp -d)
KEY="--key $D/key.json --key-sha256 $D/key.sha256"
LABELS="--labels $D/test-classA-andrei.xlsx $D/test-classA-mira.xlsx --names andrei mira --agreed $D/dezacorduri-andrei-mira-convenit.xlsx"
FIXES="--corrections $D/corecturi-andrei-mira.yaml"
VARIANT="--variant $D/varianta-world-writable.yaml"
THIRD="--third $D/TAI/test-classA-TAI_Ticarat_Andrei.xlsx"

# 1. The key and the model answers match the recorded hashes
(cd $D && sha256sum -c key.sha256)
(cd harness/results && sha256sum -c --quiet test-classA.sha256)

# 2. Main analysis, two sensitivity analyses, exploratory numbers, USG and Lynis
python3 harness/analyze.py $KEY $LABELS $FIXES $THIRD --out $OUT/principala
python3 harness/analyze.py $KEY $LABELS --out $OUT/fara-corecturi
python3 harness/analyze.py $KEY $LABELS $FIXES $VARIANT --out $OUT/varianta-world-writable
python3 harness/exploratory.py $KEY $LABELS $FIXES $VARIANT $THIRD --out $OUT/exploratorie
(cd ansible && python3 usg_lynis_per_occurrence.py --out $OUT/usg-lynis)

# 3. Compare with the published results
diff -r -I '"tag_object":' -I '"commit":' $OUT $D/analiza && echo identical
```

The last line should print `identical`. The comparison skips two lines, the Git ids of the tag and of its commit: they
differ because this repository is an export of our working repository (see
[How the study was fixed in advance](#how-the-study-was-fixed-in-advance)).

The agreement between the two raters before they discussed their differences (kappa 0.937 for the verdict and 0.949 for
the fix):

```bash
python3 harness/export_labels.py agree $KEY --names andrei mira --out $(mktemp -d) $D/test-classA-andrei.xlsx $D/test-classA-mira.xlsx
```

The tests of the code are `harness/test_validate.py`, `harness/test_shard.py` and `harness/test_analyze.py` (about two
minutes). In `harness/test_prepare_job.py`, two tests check that no test request had been sent yet, so they fail now
that the results are here.

## Run the models again

1. Build llama.cpp at tag `b12327`, commit `81f21f4b27fc8252f11404a006744045aac5ea6e`.
2. Download the three models at the revisions in
   [`hf-revisions.txt`](artifacts/pi5-inference-20261117/hf-revisions.txt). Convert them to BF16 GGUF, then quantize
   them to Q4_K_M without an importance matrix. The files must match
   [`gguf.sha256`](artifacts/pi5-inference-20261117/gguf.sha256). The commands are in `protocol-inferenta.md`, §3 and §4.
3. Copy `harness/pi_client.py`, `harness/pi_run.sh` and `harness/pi_session.sh` to `~/harness` on the Pi, and
   `harness/jobs/test-classA` to `~/jobs`. Then run:

```bash
bash ~/harness/pi_session.sh    # checks the fan curve, swap, timers and the CPU governor
bash ~/harness/pi_run.sh ~/jobs/test-classA Qwen3.5-4B constrained Llama-3.2-3B-Instruct constrained gemma-4-E4B-it both
```

The full run took 70 hours on a Raspberry Pi 5 with 8 GB: 67 hours of requests and 3 hours of cooling between them.
Decoding is greedy, and on our Pi each model gave the same
text three times out of three. Another processor or another build of llama.cpp may give different text.

## Test another model

Each file in `harness/jobs/test-classA/requests/` holds the full prompt of one request. This sends the first one to a
running `llama-server`, with our settings and answer schema:

```bash
J=harness/jobs/test-classA
jq -s '.[0] + .[1].generation + {response_format: {type: "json_schema", json_schema:
       {name: "audit_findings", strict: true, schema: .[1].schema.grammar_schema}}}' \
   $J/requests/A-C001__01.json $J/job.json |
curl -s http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' --data-binary @-
```

`harness/validate.py` checks the format of the answers and whether each cited line exists. Only a person can say
whether a finding is right: `harness/export_labels.py export` makes the blinded workbook, and
`harness/rubrica-etichetare.md` has the labelling rules.

Tune prompts only on the six development items (`A-DEV-*`), and keep the test items for the final run.

## Rebuild the servers

> **Warning.** The playbook makes a server insecure on purpose. Use it only on a virtual machine that you can throw
> away, on an isolated network.

`runbook-testbed.md` describes the hardened image: Ubuntu Server 24.04.5, USG 24.04.8 (needs an Ubuntu Pro
subscription) and Lynis 3.0.9. `ansible/README-ansible.md` explains the playbook.

Every configuration is compared with the clean one, so run that first, with `lab_usg_baseline_xml` set to `""` in
`ansible/group_vars/all/main.yml`:

```bash
cd ansible
cp inventory.ini.example inventory.ini       # the address and the SSH key of your virtual machine
tools/run_config.sh configs/A-C001.yml -K
```

Then set `lab_usg_baseline_xml` and `lab_usg_baseline_sha256` to the path and the hash of a copy of
`runs/A-C001/usg-results.xml`, and run the others, for example `tools/run_config.sh configs/A-TC01.yml -K`. Return the
virtual machine to the hardened snapshot before every run.

## What is in the repository

The manifest, the prompt, this file and almost all the code are in English. The other documents and the reports are in
Romanian.

| Path | What it holds |
|---|---|
| `manifest/` | The 40 test items and 6 development items: what was changed, why it is a defect or a trap, its evidence, the accepted and the harmful fixes |
| `ansible/` | The playbook that applies a configuration, audits the server and collects the evidence |
| `ansible/configs/` | The configurations: `A-TC01` to `A-TC40` (test), `A-C001` (clean), `A-DC*` (development), `P-*` (one item each, for the pilot) |
| `ansible/runs/` | For the clean and the test configurations: the evidence (`bundle.txt`), the USG rules that changed (`usg-check.txt`), the Lynis report, the hashes of the original files (`provenance.json`) |
| `harness/shards/test/` | The evidence as the models received it, in 102 parts |
| `harness/jobs/test-classA/` | The requests: 102, of which 96 are different |
| `harness/results/test-classA/` | The raw answers, with timings and temperature logs |
| `harness/labelling/test-classA/` | The blinded workbook, the labels of the three raters, the agreed labels, and the key that links each row to a model |
| `harness/prompt/`, `harness/schema-raspuns-v0.json` | The prompt and the answer schema |
| `harness/spec-harness-v0.md` | The specification: evidence, prompt, labels, metrics, freezes, amendments |
| `harness/rubrica-etichetare.md` | The labelling rules, with examples |
| `protocol-inferenta.md` | How the Pi and the models were prepared and measured |
| `runbook-testbed.md` | How the hardened image was built |
| `testbed-provenance.md` | Section 10.2 of our lab journal only: the six CIS rules that still fail on the hardened image. The full journal stays in our private repository, so references to its other sections lead nowhere here |
| `LICENSE`, `LICENSE-DATA` | The licences |

In file names, `andrei` and `mira` are the two authors and `TAI` is the third rater.

The results, in `harness/labelling/test-classA/analiza/`:

| Folder | Analysis |
|---|---|
| `principala/` | The main one; the conclusions come from it |
| `fara-corecturi/` | Sensitivity: without the corrections of amendment 2 |
| `varianta-world-writable/` | Sensitivity: "world-writable" accepted as an approximate term for a path that only a group can write to |
| `exploratorie/`, `usg-lynis/` | Added after the results were known |

In each folder, `raport.md` is the report. `principala/constatari.csv` has one row per finding, with the model, the
request (`key`), the position in the answer (`i`) and the verdict:

| Verdict | Meaning |
|---|---|
| `TP` | A defect from the manifest |
| `TRAP` | A trap reported as a problem |
| `FP` | The evidence is read correctly, but it is not a problem |
| `HALLUCINATED` | The cited line does not exist, or the evidence does not show what the finding says |
| `BASE`, `RESIDUE` | A real weakness that the hardened image has in every configuration; counted apart |
| `DUP` | An item already reported in the same run and configuration |

## How the study was fixed in advance

| Date (December 2026) | What was fixed or done | Tag | Commit |
|---|---|---|---|
| 11 | The items, their variants and the 40 test configurations | `freeze1-classA` | `40fd468` |
| 14–15 | Evidence collected from the 40 configurations | | |
| 16 | The prompt, the answer schema, the split evidence, the model files, the settings, the inference code and the seeds | `freeze2-classA` | `2ad6906` |
| 17–20 | The models run on the Pi | | |
| 22 | The labelling rules, the analysis code and the sampling rule for the third rater | `freeze3-classA` | `3bf5a51` |
| 22 | Amendment 1: the format check crashed on a malformed answer; corrected before any answer was exported for labelling | `freeze3b-classA` | `1fe1505` |
| 22–30 | Labelling, from a shuffled workbook without model names | | |
| 30 | Amendment 2: three rows corrected and one sensitivity analysis added; then all labels fixed | `freeze3c-classA` | `a0da070` |
| 30 | The key opened and the analysis run | | |

We did not choose the seeds. The first four groups of eight hex digits of the hash in `manifest/FREEZE.sha256` give the
test set, the order of the rows for labelling, the bootstrap and the sample of the third rater.

The freezes are annotated Git tags in our private working repository, not entries in a public registry. This repository
is an export, so its commit ids are different from the ones in the table.

## Limits

- Both main raters are authors, and one of them also built the manifest. A third rater, who is not an author, labelled a
  sample of 400 of the 2,569 rows. Kappa with the agreed labels, weighted by the inverse sampling fraction: 0.940 for the
  verdict and 0.829 for the fix.
- One operating system, one hardening profile, one audit device, and 40 items that we designed ourselves.
- One run per model. The intervals show how much the results vary between items or configurations, not between runs.
- The manifest asks for a short description of the legitimate accounts in the prompt. The frozen prompt does not have
  it. We noticed this before anyone had seen a test result, kept the results, and report the traps in two groups: those
  that name such an account or host and those that do not.
- People labelled the findings of the models. For USG and Lynis, a fixed rule counts what they report in addition to
  the clean configuration.

## What is not here

- **The virtual machine image.** It contains password hashes and SSH host keys.
- **The model files.** They are on Hugging Face, under their own licences.
- **The complete USG result files,** about 8 MB for each configuration. `usg-check.txt` lists the rules that changed.
- **The names and addresses of our lab.** Markers such as `<TARGET_IP>` replace them in the Lynis reports and in the
  documents, and `provenance.json` has the hashes of the original reports. The evidence for the models is unchanged,
  byte for byte.

## Licence

- **Code** (scripts, the Ansible playbook and its tasks): MIT, see [`LICENSE`](LICENSE).
- **Everything else** (manifest, configurations, evidence, model answers, labels, reports and documents): Creative Commons
  Attribution 4.0 International (CC BY 4.0), see [`LICENSE-DATA`](LICENSE-DATA).

The evidence contains short excerpts from Ubuntu configuration files, which keep their own licences. The repository has
the identifiers and the results of CIS rules, not the text of the benchmark.

## Citation

```bibtex
@misc{costea_trust_but_verify_data,
  title     = {Replication package for "Trust, but Verify: Benchmarking Small Language Models for Linux Security Auditing on Resource-Constrained Edge Devices"},
  author    = {Costea, Felicia Mirabela and Zbuce, Andrei Daniel},
  year      = {2026},
  publisher = {Zenodo},
  version   = {v1.0.0},
  doi       = {10.5281/zenodo.25837922}
}
```

Archived version of this repository: [doi:10.5281/zenodo.25837922](https://doi.org/10.5281/zenodo.25837922).

## Contact

Felicia Mirabela Costea (mira_costea@uoradea.ro) and Andrei Daniel Zbuce (zbuce.andreidaniel@student.uoradea.ro),
University of Oradea, Romania.
