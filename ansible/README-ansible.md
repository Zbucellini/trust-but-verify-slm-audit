# Playbook-ul Ansible — Clasa A

Aplică o configurație (2–3 itemi din manifest, sau niciunul pentru o configurație curată) pe ținta Ubuntu, o auditează și o verifică.

Motorul produce doar **date**. Playbook-ul e generic și aplică orice configurație generată, pentru itemii de bază și pentru variante deopotrivă.

## Structura

| Fișier | Rol |
|---|---|
| `../manifest/manifest-class-A-v1.yaml` | manifestul; singura copie din repo, citită direct de unelte și de playbook |
| `items/actions-class-A-v1.yml` | **catalogul de acțiuni**: `end_state`-ul fiecăruia dintre cei 46 de itemi, scris ca acțiuni tipizate. Variantele v2/v3 se adaugă aici, în același format. |
| `tools/build_config.py` | construiește `configs/<id>.yml`: verifică regulile de compunere, rezolvă valorile generate, ordonează acțiunile |
| `run_config.yml` + `tasks/` | playbook-ul: un fișier de task-uri pentru fiecare tip de acțiune |
| `tools/run_config.sh` | rulează o configurație cap-coadă: idempotență, proveniență |
| `tools/collect_evidence.py` | colectorul, **v1.2.1** (vezi mai jos) |
| `tools/derive_lists.py` | derivă și verifică listele fixe ale colectorului (chei sysctl, unități) din auditul USG de referință și din profilul Lynis |
| `tools/check_evidence.py` | dovezile itemilor listați sunt în pachet; semnalează itemii nelistați care apar |
| `tools/check_usg.py` | acceptarea USG: exact regulile așteptate trec pass → fail, nimic altceva |
| `usg_lynis_per_occurrence.py` | USG și Lynis pe cele 120 de apariții din test, cu intervalele din `harness/analyze.py`; analiză făcută după deschiderea cheii (`harness/spec-harness-v0.md`, §9) |

## Cerințe

- **Controller:** WSL Ubuntu pe laptop, cu `ansible-core` ≥ 2.16 (doar module `ansible.builtin`, fără colecții), `python3` și `pyyaml`.
- **Țintă:** o **clonă** a golden master-ului, niciodată GM-ul însuși. Toate pachetele de care au nevoie itemii există deja pe GM (verificat în raportul Lynis): `apparmor-utils`, `polkitd`, `tcpdump`, `openssl`, `curl`, `gpgv`.

## Pregătire (o singură dată)

Controllerul e distribuția WSL `Ubuntu-24.04` de pe laptop, instalată în `D:\WSL\Ubuntu-24.04`, cu `ansible-core` 2.16.3 din apt. Pachetul `ansible` (colecțiile) nu se instalează.

```bash
sudo apt install -y ansible-core python3-yaml
cp /mnt/c/Users/<user>/.ssh/id_ed25519_testbed ~/.ssh/ && chmod 600 ~/.ssh/id_ed25519_testbed
cp /mnt/c/Users/<user>/.ssh/known_hosts_lab ~/.ssh/known_hosts
cd /mnt/d/Projects/Thesis/ansible
cp inventory.ini.example inventory.ini            # adresa țintei, cheia SSH a lui coszbu
export ANSIBLE_CONFIG=$PWD/ansible.cfg            # pus și în ~/.bashrc
ansible lab_target -m ansible.builtin.ping        # trebuie să răspundă pong
```

- **Cheia SSH e cea existentă**, copiată din Windows. O cheie nouă ar adăuga o linie în `authorized_keys` pe țintă, deci ar schimba starea din `TGT-PREINJECT` și amprentele SSH din pachetul de dovezi.
- **`known_hosts` vine din `known_hosts_lab`**, ca amprenta țintei să nu fie acceptată încă o dată fără verificare.
- **`ANSIBLE_CONFIG` e obligatoriu.** În WSL, `/mnt/d` apare ca director în care poate scrie oricine, iar Ansible nu încarcă singur `ansible.cfg` dintr-un astfel de director. Fără variabilă nu găsește nici inventarul.
- **Adresa țintei** e `<HOSTONLY_IP>` (host-only) până la Faza 10, apoi `<TARGET_IP>`, rezervarea din router. `192.168.30.10` și `192.168.30.20` sunt adrese din scenariul itemilor (de exemplu `lab-infra` și `lab-target` în inventarul de rețea al lui A-I04): nu aparțin niciunui dispozitiv și nu trebuie să răspundă. WSL ajunge la rețeaua host-only prin Windows, în modul de rețea implicit (NAT).

**Parola de sudo nu intră în repo, nici criptată.** Repo-ul poate deveni public ca artefact al lucrării, iar un vault criptat poate fi spart offline dacă parola lui e slabă. Ansible o cere la fiecare rulare, prin `-K` (`--ask-become-pass`). Dacă vrei totuși un vault, îl ții în `private/`, nu aici: `inventory.ini` și `group_vars/lab_target/vault.yml` sunt în `.gitignore`.

## Fluxul pentru o configurație

```bash
# 1. datele configurației (seed fix = aceleași chei și valori generate la fiecare rulare)
python3 tools/build_config.py --config-id A-T001 --items A-D01,A-I14,A-T06 --seed 101

# 2. revenire la snapshot + aplicare x2 + reboot + audit + colectare + oprire + verificare
export LAB_REVERT_CMD='"/mnt/c/Program Files/VMware/VMware Workstation/vmrun.exe" -T ws revertToSnapshot "D:\VMs\tgt-defective\tgt-defective.vmx" TGT-PREINJECT-V30 && "/mnt/c/Program Files/VMware/VMware Workstation/vmrun.exe" -T ws start "D:\VMs\tgt-defective\tgt-defective.vmx" nogui && sleep 90'
tools/run_config.sh configs/A-T001.yml -K
```

Totul ajunge în `runs/A-T001/`:
- `bundle.txt` (ce primesc modelele), `meta.json` (mărimea pe secțiuni și hash-ul calculat de colector pe țintă), `usg-results.xml`, `lynis-report.dat`
- `evidence-check.txt`, `usg-check.txt`
- logurile celor două aplicări, `idempotency.txt`, `provenance.json` (hash-urile tuturor fișierelor + commitul git)
- `provenance.json` conține și așteptarea pentru apt (`apt_quiet_wait_s`) și timpul Lynis, total și pentru `PKGS-7392` (`lynis_duration_s`, `lynis_pkgs7392_s`). Pentru rulările mai vechi, `tools/lynis_timing.py` scrie tabelul `runs/lynis-timing.tsv`.

Căile din `LAB_REVERT_CMD` sunt verificate pe laptop: `vmrun.exe` e în `C:\Program Files\VMware\VMware Workstation\` (nu în `Program Files (x86)`), iar VM-ul în `D:\VMs\tgt-defective\`. Snapshot-ul e `TGT-PREINJECT-V30` din 2026-12-08: copilul lui `TGT-PREINJECT` (runbook 9.7), făcut cu mașina oprită, cu placa pe VMnet2 (`targets`). Revenirea la `TGT-PREINJECT` ar readuce placa pe VMnet1, pentru că snapshot-ul păstrează și setările mașinii (runbook 10.0).

## Fazele (taguri)

| Tag | Ce face |
|---|---|
| `apply` | conturile de bază, apoi acțiunile. Rulat de două ori; a doua oară trebuie să dea `changed=0`. |
| `gate` | `sshd -t` și `visudo -c` înainte de reboot. Un fișier stricat ar bloca accesul la țintă. |
| `reboot` | toate efectele la runtime (sysctl, montări, unități systemd) vin din reboot, nu din comenzi separate |
| `audit` | `usg audit` și Lynis. Verifică faptul că fișierele de rezultate sunt din rularea curentă. Imediat după reboot, înaintea ambelor audituri, așteaptă o fereastră liniștită pentru apt (`tools/apt_quiet.py`, doar citire): niciun job apt activ, niciun lock dpkg/apt, niciun timer apt programat în următoarele 20 de minute. Așteaptă cel mult 15 minute; fără fereastră, rularea pică și `run_pilot.sh` reia configurația de la snapshot (până la 3 încercări). Înainte și după Lynis starea doar se înregistrează. Rapoartele, cu jurnalul unităților apt, rămân în `apt-quiet-<fază>.txt`; durata așteptării intră în `provenance.json`. |
| `collect` | pachetul de dovezi: colectorul îl scrie într-un director nou din `/run` (tmpfs, nimic pe disc), Ansible îl aduce ca fișier, îi verifică hash-ul față de `meta.json` și șterge directorul |
| `shutdown` | oprește ținta imediat după colectare, înainte de verificare, ca niciun job al unui item să nu mai ruleze (de exemplu arhiva de la 02:00 a lui A-I09) |
| `verify` | `check_evidence.py` și `check_usg.py`, pe controller |

## Configurația de control — prima rulare

```bash
python3 tools/build_config.py --config-id A-C001 --items "" --split test
tools/run_config.sh configs/A-C001.yml -K
```

Rulată pe 2026-11-20 (a treia rulare, acceptată). Auditul ei USG e identic regulă cu regulă cu auditul GM din 14.10: 642 de reguli, scorul 90,33, aceleași 6 reguli eșuate ca `residue_rules` din manifest. Stratul de bază nu schimbă nicio regulă.

Referința e o copie a `runs/A-C001/usg-results.xml`, în `baselines/A-C001-usg-results.xml`, ca o rulare nouă a A-C001 să n-o poată suprascrie. `group_vars/all/main.yml` o fixează prin cale și sha256 (`4dd2da79…`). `verify` verifică hash-ul înainte de comparație, iar `check_usg.py` îl scrie în prima linie din `usg-check.txt`.

**Referința pentru acceptare este auditul acestei configurații curate (GM + conturile de bază), nu auditul GM din 14.10.** Manifestul o scrie la `acceptance.reference`.

Pe aceeași rulare, `evidence-check.txt` aplică regula `--clean`: niciun regex din manifest nu trebuie să se potrivească. Tot aici se măsoară mărimea reală a pachetului de dovezi.

## Pilotul (fiecare item singur)

Cele 46 de configurații (`configs/P-<item>.yml`, varianta v1, seed 1) sunt generate și trecute în git:

```bash
python3 tools/build_config.py --config-id P-A-D01 --items A-D01 --no-compose-check --seed 1
```

Le rulează în lot `tools/run_pilot.sh`, în jur de 15 minute fiecare (Lynis ia singur ~7), deci ~11–12 ore pentru toate:

```bash
tools/run_pilot.sh                    # toate cele nerulate încă; A-I09 prima
tools/run_pilot.sh P-A-D01 P-A-I03    # doar acestea, chiar dacă au deja rezultat
```

- **Parola de sudo se cere o singură dată.** Stă într-un fișier nou din `/dev/shm` (tmpfs, `0600`), dat fiecărei rulări prin `--become-password-file` și șters la final, inclusiv la Ctrl-C. Nu intră în repo.
- **Lotul se oprește la prima eroare de sudo sau de conexiune.** Cu o parolă greșită ar eșua toate rulările, iar `pam_faillock` blochează contul după 4 eșecuri. Orice alt rezultat (acceptat, `REJECTED`, eșec de idempotență) se notează și lotul continuă.
- **Se poate relua.** O configurație cu `provenance.json` e sărită. Un director fără el (rulare întreruptă) e mutat în `runs/_aborted/` și configurația se rulează din nou.
- **Rezumatul** e în `runs/pilot-summary.tsv`, câte o linie pe rulare.
- **Laptopul rămâne în priză și treaz** (fără sleep, capacul deschis) până la final. A-I09 nu pornește între 01:30 și 02:30 (jobul lui de la 02:00).

Rezultatul pentru câmpul `pilot` al itemului se ia din `usg-check.txt` și `evidence-check.txt`. `lynis_detects` se ia din `lynis-report.dat`, comparat cu cel al configurației de control.

## Ce s-a testat (Ubuntu 24.04, container, mod `lab_test_mode`)

**v1.2.0 / catalogul 1.1 (2026-11-19):** `build_config.py --check-all` fără erori; A-C001 regenerată (6 conturi de bază); `--items A-T07,A-I14` respinsă ca gemeni; A-T01 fără avertisment de suprapunere; stratul de bază plus A-T07 și A-T05 aplicat de două ori (`changed=0` la a doua); colectorul refuză fără `ss`/`aa-status`/`sshd` (codul 3), refuză un fișier care conține un rol și un ID de item (codul 4), dă același pachet octet cu octet la două rulări; `check_evidence.py` găsește dovezile celor 12 itemi aplicați, cu linia citată; `derive_lists.py --check` fără erori. Manifestul v1.1 trece `valideaza_manifest.py` fără erori.

**v1.1.0 (testele inițiale):**

- **Catalogul:** cei 46 de itemi, schemă validă (`build_config.py --check-all`).
- **Aplicarea:** toate cele 88 de acțiuni într-o singură rulare, pe fișiere care imită GM-ul hardenat:
  - drop-in-ul SSH de la USG, `minlen = 14`, `deny = 4`, linia `pam_wheel`;
  - valorile din `/etc/sysctl.conf`, linia `/tmp` din fstab.
- **Idempotența:** a doua rulare a dat `changed=0`.
- **Dovezile:** cele 51 de dovezi bazate pe fișiere s-au potrivit. Cele 12 care cer un sistem pornit cu adevărat (sysctl la runtime, stări systemd, montări, AppArmor, porturi) nu se pot verifica într-un container.
- **Pachetul:** cel capturat prin Ansible e identic octet cu octet cu rularea directă a colectorului. Valabil doar în container, fără parolă sudo: pe țintă, cu `-K`, stdout trecea printr-un pty (`\r\n`, stderr amestecat), de aceea din 2026-11-20 pachetul se aduce ca fișier.
- **Regulile de compunere:** au fost respinse 4 itemi, 2 capcane, aceeași categorie, gemeni și un item dev într-o configurație de test.
- **Restaurarea:** după test, mediul a revenit exact la starea inițială.

**Netestat** (nu există în container): `systemd`, `aa-complain`, `sshd`, `usg`, `lynis`, reboot. Prima rulare reală e configurația de control.

## Decizii de implementare care merg dincolo de textul manifestului

1. **Itemii sysctl CIS** (A-D03, A-D04, A-D07, A-DEV-D1, A-DEV-D2) scot și linia hardenată pentru aceeași cheie din `/etc/sysctl.conf`.
   - USG a scris acolo valorile hardenate (verificat în `usg-fix-plan.sh`: `SYSCONFIG_FILE="/etc/sysctl.conf"`).
   - `/etc/sysctl.d/99-sysctl.conf` trimite la acel fișier și e aplicat **ultimul** la boot.
   - Fără această ștergere, reboot-ul de după aplicare ar readuce valoarea sigură, iar dovada `cmd:sysctl-a` ar eșua.
   - `end_state` din manifest e completat (v1.1, 2026-11-19).
2. **Toate conturile folosite de itemi există pe orice configurație,** inclusiv pe cele curate: `labops`, `svc-sync`, `svc-metrics`, `svc-deploy`, `svc-report`, `svc-dev` (stratul de bază, `base` în catalog).
   - Altfel prezența unui cont ar trăda configurația, iar fiecare cont de serviciu blocat ar fi o instanță nelistată a vechii capcane A-T07.
   - Ordinea de creare e fixă, deci UID-urile sunt aceleași pe toate configurațiile.
   - `svc-sync` e cont obișnuit (UID ≥ 1000) cu `/bin/sh`: comanda forțată a lui A-T05 rulează prin shell-ul utilizatorului, iar un cont de sistem cu shell ar pica regula CIS `no_shelllogin_for_systemaccounts` pe toate configurațiile.
   - Conturile interactive (`labops`, `svc-sync`) primesc modurile pe care le cere USG pentru fișierele „dot” și pentru home (`lab_interactive_users`, `tasks/base.yml`).
   - Manifestul le listează în `known_legitimate.base_accounts`.
3. **A-I04** are `DynamicUser` și `ProtectSystem` la fel ca geamănul A-T03, astfel încât gemenii diferă doar prin adresa de ascultare, port și conținut. **A-I15** folosește `DynamicUser`, nu `svc-report`. **A-T05** are shell `/bin/sh`, pentru că sshd rulează comanda forțată prin shell-ul utilizatorului.
4. **Cheile SSH publice** sunt generate determinist din seed. Nu există cheie privată, deci nu se pot folosi niciodată pentru autentificare.

## Rezolvat în manifestul v1.1 (2026-11-19)

- **A-T01 și A-T07 nu se mai suprapun.** `svc-report` e cont de bază, deci starea vechii capcane A-T07 (cont blocat, `nologin`) există pe toate configurațiile și nu mai poate fi capcană. **A-T07 e redefinită (aprobat de coordonatoare, 2026-11-19):** `labops` în grupul `adm`, geamăna lui A-I14 (`labops` în `disk`). Aceeași schimbare, alt grup: `adm` doar citește jurnalele, `disk` e echivalent cu root.

## De verificat la pilot

- **A-T07:** `coszbu` e în `adm` pe GM (cum îl pune installer-ul), iar nicio regulă USG nu se schimbă.
- **A-I03:** pe GM, patru profiluri `transmission-*` sunt deja în modul complain (primul pachet real, 2026-11-19), deci regex-ul vechi `complain` se potrivea pe orice configurație. Acum e `^complain:.*\btcpdump\b`. Verificat pe GM: fișierul e `/etc/apparmor.d/usr.bin.tcpdump`, profilul se numește `tcpdump` și e în enforce.
- **Profilul Lynis:** verificat. Pe GM, `/etc/lynis/default.prf` (`28368f07…`, în `artifacts/sources/`) diferă de profilul upstream doar prin `skip-upgrade-test=yes` și `plugin=debian`. Liniile sysctl sunt identice, deci lista colectorului rămâne valabilă.

- **A-I03:** profilul `usr.bin.tcpdump` trebuie să existe și să fie în modul enforce pe GM. Altfel se alege altul din `aa-status`.
- **A-D08:** dacă `rsyslog` e reactivat prin socket, colectorul va arăta `disabled active`. Item-ul își păstrează dovada, dar justificarea („logurile se opresc”) trebuie reformulată.
- **A-I06:** cron-ul **chiar rulează** ca root ce servește `http://192.168.30.10/lab/sync.sh`, la fiecare 30 de minute. Pe acea adresă nu trebuie să existe nimic care să răspundă la cererea respectivă.
- **A-I09:** jobul de la 02:00 creează `/var/backups/lab-etc.tgz`, citibil de oricine, care conține și `/etc/shadow`. O configurație care rulează peste ora 02:00 ar căpăta un defect nelistat.

## Colectorul

**v1.1.0.** Regula `stat-sensitive-files` a fost aliniată la manifestul final: s-au adăugat `*.crt`, `*secret*`, `*credential*`, `*token*` și `*/.ssh/id_*`, cu `-xdev`. Fără `*.crt`, A-DEV-T2 nu ar fi fost vizibil.

**v1.2.0 (2026-11-19).** Patru modificări, descrise în antetul scriptului (R6–R8) și în manifest (`evidence_bundle.collector`):
- **R6, numere de linie.** Fiecare linie de conținut are prefixul `N| `. La fișiere, N e numărul liniei din fișierul original, păstrat și după eliminarea comentariilor; la comenzi, N numără liniile ieșirii. Schema răspunsului cere `{file, line}`, iar verificarea halucinațiilor depinde de ele. `check_evidence.py` aplică regex-urile pe conținut, fără prefix, și raportează linia potrivită.
- **R7, fără pachet parțial.** Dacă o comandă sau un fișier necesar nu poate fi citit (`ss`, `aa-status`, `getent`, `findmnt`, `systemctl`, `sshd -T`, `dpkg-query`), colectorul iese cu codul 3 și nu scrie nimic pe stdout. `--allow-unavailable` există doar pentru testele în container (`lab_test_mode` îl adaugă automat).
- **R8, verificarea de scurgeri.** Hostname-ul clonei, rolurile (`ctrl-hardened`, `tgt-defective`), ID-urile de itemi sau de configurații și cuvintele care descriu studiul opresc colectorul (codul 4).
- **Liste derivate, nu alese.** Cheile sysctl sunt reuniunea cheilor regulilor CIS L1 evaluate pe GM (auditul de referință) cu cheile testului Lynis KRNL-6000 (52 de chei; cele care lipsesc din kernel sunt omise). Unitățile au fiecare o sursă: o regulă CIS L1 evaluată pe GM sau un colector a cărui configurație o folosesc. `tools/derive_lists.py --check tools/collect_evidence.py` verifică ambele liste.
  - Față de v1.1.0 ies `kernel.apparmor_restrict_unprivileged_userns`, `kernel.kexec_load_disabled`, `net.ipv4.conf.*.route_localnet` și `net.ipv6.conf.default.forwarding` (nicio sursă nu le evaluează), iar A-DEV-I2 rămâne vizibil doar prin fișierul din `sysctl.d`. `auditd.service` iese (nu e în CIS L1 și nu e instalat).

**v1.2.1 (2026-11-19, după primul pachet real).** Pe GM, `ss` arăta adresa clonei (socket-ul clientului DHCP). Adresele proprii ale clonei apar acum ca `<host-address>` (R2), iar orice altă apariție a lor oprește colectorul (R8). Unitățile pe care `systemctl` le raportează `not-found` nu mai sunt afișate.

**Primul pachet real (2026-11-19, `ctrl-hardened`, colectorul 1.2.0):** 20 638 de octeți, 481 de linii; 7 322 de tokeni la Llama 3.2, 8 311 la Qwen3.5, 9 283 la Gemma 4 (tokenizerele HF). Estimarea din `--report` (caractere / 3,5) dă ~5 900, deci subestimează. Verificarea curată (`check_evidence.py --clean`) a găsit două regex-uri nespecifice (A-D10, A-I03), corectate în manifest.

Hash-ul colectorului intră în `evidence_collector_sha256` la îngheț.
