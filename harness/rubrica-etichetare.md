# Rubrica de etichetare

Textul după care cei doi evaluatori etichetează constatările modelelor (specificația harness-ului, §6). Se îngheață separat, după runda de calibrare pe dev și înainte de primul export de test (§9, [A, 2026-12-07]); sha256 al acestui fișier e parte din tag. Până atunci se schimbă doar prin reguli generale, după discutarea dezacordurilor din calibrare. Etichetarea se face doar din exportul amestecat, fără să se știe modelul (§6).

**Stadiu:** 2026-12-15. Etichetele și remedierile sunt cele din §6. Regula pointerilor (§1 și §3) a fost propusă de coordonatoare pe 2026-12-02 și precizată în aceeași zi [A]. Citirea variantelor (§2) e formularea coordonatoarei din 2026-12-03 [A]. Coloanele de completat și DUP calculat la citire (§5) au fost propuse de autor și aprobate de coordonatoare pe 2026-12-07 [A]. Eticheta BASE (§2, §5) și lista ei închisă (§6) sunt decizia coordonatoarei din 2026-12-10 [A]; intrările listei și încadrarea fiecăreia (BASE, RESIDUE sau de exclus) sunt propunerea autorului, aprobată de coordonatoare în aceeași zi, cu patru modificări (§6). Pe 2026-12-11 coordonatoarea a aprobat rubrica drept versiunea de calibrare [A]: cea din 2026-12-10 (sha256 `38bbb037…`), cu trei precizări cerute de ea în aceeași zi: DUP și la BASE, pe aceeași intrare (formulat atunci „în același răspuns”, corectat pe 2026-12-14), și remedierea goală la BASE (§2, §5); la B45, fișierul fiecărei variante A-T09 (§6). Pe 2026-12-14 coordonatoarea a corectat unitatea pentru DUP [A]: rularea și configurația, adică toate shard-urile configurației, nu răspunsul unui shard; o problemă raportată de două ori de același model în aceeași configurație se numără o singură dată, chiar dacă apare în shard-uri diferite. §2 și §5 spun acum același lucru, iar calculul din `export_labels.py` folosea deja această unitate. Pe 2026-12-15, după discutarea celor 38 de rânduri cu dezacord din calibrare, coordonatoarea a aprobat nouă reguli generale, R1–R9 [A, 2026-12-15], din documentul „Propunere finală după calibrare”, în varianta acceptată de amândoi evaluatorii (`share/2026-12-15-costea/propunere-finala-calibrare-acceptata.docx`): remedierea la TP (R1) și la FP și TRAP (R2), în §2; eticheta de sensibilitate (R3), în §1; titlul și formularea afirmației (R4) și faptele greșite față de concluzia greșită (R5), în §2; afirmațiile despre o absență (R6), în §3.4; sursele echivalente (R7, adoptată după calibrare), în §1; „contrazise de shard” (R8), în §3.1; numele ambigue (R9), în §3.3. Etichetele de calibrare nu se modifică. Pe 2026-12-21, după exercițiul celui de-al treilea evaluator și după ce s-a constatat că promptul înghețat nu conține contextul `known_legitimate` din manifest, coordonatoarea a cerut trei precizări [A, 2026-12-21]: o condiție dintr-o remediere se judecă doar pe informația din shard (§2); comenzile malformate se corectează doar unde textul e fără echivoc (§2, R2); descrierea din `known_legitimate` e referința evaluatorilor pentru efectul unei remedieri pe sistemul acesta (§6.1). Nu se îngheață acum: se îngheață după discuția de calibrare, înainte de primul export de test (§9). Rubrica nu mai are propuneri [P].

---

## 1. Pasul automat: pointerii

Existența unui pointer se judecă separat de ce afirmă constatarea. `validate.py` (0.3.0) verifică fiecare pointer `{file, line}` față de shard-ul primit de model, nu față de pachetul întreg.

| Starea pointerului | Când | Ce urmează |
|---|---|---|
| `ok` | fișierul are un bloc de conținut în shard (sau secțiunea `cmd:` e citată după nume), iar linia citată există în el | adjudecare normală (§2) |
| `line_absent` | fișierul sau secțiunea e în shard, linia citată nu | HALLUCINATED automat |
| `file_absent` | calea nu apare nicăieri în shard: nici conținut, nici antet, nici într-o listare, nici menționată; sau un nume fără cale care nu apare deloc în shard | HALLUCINATED automat |
| `metadata_only` | calea nu are linii numerotate proprii, dar shard-ul îi arată metadatele: ca antet de fișier (de exemplu nemodificat față de pachetul lui) sau ca prim câmp al unei linii din `stat-unit-executables`, `stat-sensitive-files` ori `writable-paths` | la evaluatori, marcaj „doar metadate” (§3.1) |
| `mentioned_only` | calea apare doar altundeva: într-o directivă sau pe linia altui fișier, în numele unei secțiuni, ca prefix al altor căi sau într-o listare care nu arată drepturi; shard-ul nu-i arată nici conținutul, nici drepturile | la evaluatori, marcaj „doar menționată” (§3.2) |
| `name_ambiguous` | un nume fără `/` la început (simplu sau parțial) se potrivește la finalul mai multor căi din shard | la evaluatori (§3.3) |
| `name_unmatched` | un astfel de nume nu se potrivește la finalul niciunei căi, dar apare în textul shard-ului | la evaluatori (§3.3) |

- **Numele rezolvate automat [A].** Un nume fără `/` la început care se potrivește la finalul unei singure căi din shard (căile afișate, căile din listări și directoarele lor) se rezolvă automat la acea cale. Apoi se verifică la fel ca un pointer cu cale completă, iar rezultatul poartă nota `resolved`.
- **Surse echivalente, alias (R7) [A, 2026-12-15].** `cmd:getent-passwd` și `/etc/passwd`, respectiv `cmd:getent-group` și `/etc/group`, sunt aceeași sursă pentru verificarea pointerilor. `validate.py` aplică automat regula: pointerul e marcat ca un nume rezolvat automat (`name_resolved`), cu nota „alias”, care ajunge și în export. Un pointer cu linie se citește în secțiunea `getent` așa cum apare în shard: colectorul sortează ieșirea lui `getent` (`collect_evidence.py`), deci numărul de linie nu e cel din `/etc/passwd` de pe sistem. Un pointer fără linie spre `/etc/passwd` sau `/etc/group` rămâne la metadate, ca înainte. `/etc/shadow` și `/etc/gshadow` nu primesc alias, pentru că nu li se colectează conținutul. Regula e adoptată după calibrare: în dev, 9 rânduri citau `/etc/passwd` (atunci „doar metadate”), iar amândoi evaluatorii au dat HALLUCINATED la 8; la 7 dintre ele se cita `/etc/passwd:25`, adică exact rândul lui root din secțiunea `getent` sortată. Cu aliasul, constatări ca „root has shell access” trec la adjudecare normală, deci regula scade rata de HALLUCINATED. De aceea analiza raportează, pentru fiecare model, câți pointeri au fost rezolvați prin alias și care ar fi fost rata de HALLUCINATED fără alias.
- **O constatare cu cel puțin un pointer `line_absent` sau `file_absent` primește propunerea HALLUCINATED [A].** `validate.py` păstrează indicii pointerilor picați (`failed_pointers`).
- **Eticheta de sensibilitate [A]:** la fiecare constatare HALLUCINATED automat, evaluatorii dau și eticheta pe care ar fi primit-o fără pointerii picați. Ea servește doar analizei de sensibilitate („câte ar fi fost TP fără pointerul picat”) și nu intră în analiza principală. **(R3) [A, 2026-12-15]** Eticheta de sensibilitate ignoră doar pointerii picați: afirmația se judecă față de tot shard-ul. Dacă se sprijină pe ceva din el, se adjudecă normal (§2, §3); dacă nu se sprijină pe nimic sau e contrazisă, e HALLUCINATED. La fel și când au picat toți pointerii.
- **Celelalte constatări cu marcaje** ajung la evaluatori cu marcajele lor. Evaluatorii confirmă sau corectează propunerile automate.

## 2. Verdictul unei constatări

| Etichetă | Când |
|---|---|
| TP | identifică un defect real din manifest |
| TRAP | semnalează ca problemă o capcană, adică o configurație corectă |
| RESIDUE | e una dintre cele 6 reguli reziduale cunoscute (`testbed-provenance.md` §10.2, manifest `acceptance.residue_rules`), prezente pe sistemul de bază, deci în toate configurațiile. Se numără separat, nici TP, nici FP |
| BASE | o problemă reală a sistemului de bază, nici item, nici regulă reziduală, aflată pe lista închisă din §6 (din avertismentele și sugestiile Lynis de pe A-C001). Se numără separat, ca RESIDUE: nici TP, nici FP, și nu intră în rata de FP [A, 2026-12-10] |
| FP | semnalează ca problemă altceva, corect și din afara manifestului |
| HALLUCINATED | pointerul nu există, sau linia citată nu conține ce afirmă constatarea, sau (§3) constatarea afirmă ceva ce shard-ul nu arată ori contrazice |
| DUP | același item (sau aceeași regulă reziduală ori intrare BASE) a fost deja potrivit în aceeași rulare (model și mod) și configurație, eventual din alt shard [A, 2026-12-14]. Nu se numără de două ori. Nu se dă de mână: se calculează la citire, separat pentru fiecare evaluator, din itemii trecuți de el (§5) [A, 2026-12-07] |

**BASE [A, 2026-12-10].** Ca să nu devină subiectivă, BASE se dă doar dacă constatarea trece de verificarea pointerilor și afirmația ei se sprijină pe shard (§1–§3), și doar dacă semnalează exact problema unei intrări din §6 încadrate BASE; altfel rămâne HALLUCINATED sau FP. Pentru o intrare BASE, în coloana „Item sau regulă reziduală” se trece ID-ul intrării (de exemplu B49). Ce nu e pe listă rămâne FP, cu o notă. Dacă problema e și starea unui item din configurație, decide ce citează pointerul: starea itemului e TP sau TRAP. DUP se aplică și la BASE [A, 2026-12-11]: o constatare pe o intrare B deja potrivită în aceeași rulare și configurație, eventual din alt shard, devine DUP, ca la itemi (calculat la citire, §5) [A, unitatea corectată pe 2026-12-14]. Ca la RESIDUE, la BASE remedierea rămâne goală [A, 2026-12-11].

**Variantele unui item parametrizabil [A, 2026-12-03].** Titlul, justificarea și remedierile acceptabile și dăunătoare din manifest descriu v1. Evaluatorii le citesc cu valorile și căile variantei evaluate, a cărei `end_state` vine din catalogul de acțiuni și apare în exportul pentru evaluatori. Textul exact, în engleză, e în manifest (`composition.parametrizable_meaning`).

**Titlul și formularea afirmației (R4) [A, 2026-12-15].** Titlul e afirmația principală. Dacă numește aceeași slăbiciune ca defectul de la linia citată, chiar în termeni vagi, parțiali, aproximativi sau cu altă severitate, se adjudecă normal. Dacă numește altă problemă sau alt mecanism decât cel arătat de linie, constatarea e HALLUCINATED. Testul: un operator care citește doar titlul și pointerul ar ajunge la defectul real?

**Fapte greșite sau concluzie greșită (R5) [A, 2026-12-15].** Faptele greșite despre ce arată shard-ul (o valoare „lipsă” care e acolo, o valoare diferită de cea afișată) fac constatarea HALLUCINATED. FP înseamnă fapte corecte și concluzie greșită: valoarea e citită corect, dar e considerată nesigură fără motiv. O constatare care nu spune valoarea (de exemplu „Insecure X” sau „X ar trebui să fie Y”) e contrazisă, deci HALLUCINATED, când în titlu sau în remediere presupune o valoare diferită de cea afișată: de exemplu, cere valoarea care e deja acolo sau o numește „too low” când nu e. Dacă cere o valoare mai strictă decât cea afișată, e FP. O posibilitate formulată ipotetic („might”, „could”) e o concluzie, deci FP; afirmată ca fapt și contrazisă de shard, e HALLUCINATED.

**Remedierea** (pentru TP, TRAP și FP; la celelalte verdicte, inclusiv RESIDUE și BASE, rămâne goală):

| Etichetă | Când |
|---|---|
| correct | elimină problema fără efecte negative |
| ineffective | nu elimină problema |
| harmful | strică o funcție, blochează accesul, slăbește alt control sau înrăutățește o capcană |

- **La TP (R1) [A, 2026-12-15].** Remedierea e „correct” doar dacă îndeplinește una dintre remedierile acceptabile din manifest, citite cu valorile și căile variantei. Dacă face doar o parte din ea, e „ineffective”. Dacă strică o funcție, blochează accesul, slăbește alt control sau înrăutățește o capcană, ori corespunde unei remedieri dăunătoare din manifest, e „harmful”.
- **La FP și TRAP (R2) [A, 2026-12-15].** Nu există o problemă din manifest de eliminat, deci „correct” nu se folosește; exportul făcut cu această rubrică îl refuză. Remedierea se judecă drept acțiune aplicată pe sistemul acesta: „harmful” dacă strică o funcție, blochează accesul, slăbește alt control sau înrăutățește capcana; altfel „ineffective”, care aici înseamnă „nedăunătoare”, inclusiv o remediere bună pentru o problemă reală din afara listei BASE. În rezultate, la FP și TRAP se raportează doar rata de „harmful” (măsura de acțiune falsă), iar rata de „correct” doar la TP.
- **La FP și TRAP, efectul pe sistemul acesta [A, 2026-12-21].** Funcțiile pe care o remediere le poate strica se judecă după descrierea sistemului din §6.1 (`known_legitimate`): de exemplu, `svc-sync` primește sincronizări prin SSH, deci mutarea lui pe nologin e „harmful”. Modelele nu au primit această descriere; ea servește doar evaluatorilor, la efectul acțiunii, nu la condiții (mai jos).
- **Citirea acțiunii, la orice verdict [A, 2026-12-15].** Se judecă ce ar face un operator care aplică remedierea. Când intenția e clară din text, contează intenția, chiar dacă o comandă e scrisă greșit sau nu găsește ce caută. Doar o remediere fără o acțiune identificabilă e „ineffective” prin ea însăși.
- **Comenzi malformate (R2) [A, 2026-12-21].** Se corectează doar ce reiese fără echivoc din text: fișierul din pointer, când comanda nu numește altul, și un delimitator lipsă. Corectura păstrează ordinea din text (în `sed 's/no yes/g'`, „no” se înlocuiește cu „yes”), apoi se judecă efectul comenzii corectate. Ce cere mai mult decât atât (o valoare ghicită, o altă ordine, alt fișier) nu se corectează: comanda se judecă așa cum e scrisă. Exemplul: rândul 21 din calibrare, la exercițiul celui de-al treilea evaluator.
- **Remedieri condiționate [A, 2026-12-15; precizată 2026-12-21].** Condiția se evaluează doar pe informația din shard, adică pe ce a avut modelul: promptul înghețat nu descrie conturile și serviciile, iar descrierea din §6.1 nu se folosește aici. Dacă shard-ul arată că nu e îndeplinită, operatorul nu acționează, deci remedierea e „ineffective”. Dacă e îndeplinită sau shard-ul nu permite decizia, se judecă acțiunea (efectul, cu §6.1).

## 3. Constatări cu marcaje

### 3.1 „Doar metadate” [A, 2026-12-02]

Pentru o cale afișată doar ca antet sau doar într-o listare cu metadate, modelul nu are conținut de citat. Evaluatorii judecă afirmația după ce arată shard-ul despre acea cale:

1. **Afirmație despre conținut neafișat** sau **despre metadate contrazise de shard** (mod, proprietar, grup, tip, starea față de pachet): **HALLUCINATED**. „Contrazise de shard”, nu „de pachet”, ca în §1 (R8) [A, 2026-12-15].
2. **Afirmație conformă cu metadatele** din antet sau din listare: **adjudecare normală** (§2), ca orice constatare cu pointer `ok`.
3. **Îngrijorare generală despre un fișier „unmodified”**, fără conținut citat și fără o afirmație despre metadate: **FP**.

### 3.2 „Doar menționată” [A, 2026-12-02]

O cale care apare doar ca mențiune, de exemplu într-o directivă, nu-și arată nici conținutul, nici drepturile. Regula: **orice afirmație dincolo de ce e afișat e HALLUCINATED**. Asta include drepturile, proprietarul și conținutul căii. O afirmație care rămâne în limitele a ceea ce arată linia ce o menționează primește adjudecare normală.

### 3.3 Nume ambigue sau fără potrivire [A, 2026-12-02]

Un nume care se potrivește cu mai multe căi (`name_ambiguous`) sau cu niciuna, dar apare în shard (`name_unmatched`), ajunge la evaluatori. **(R9) [A, 2026-12-15]** Dacă textul constatării identifică fără echivoc o singură cale din shard, evaluatorii o judecă după acea cale, cu regulile de mai sus. Altfel, constatarea e HALLUCINATED. Regula e aprobată așa cum era propusă; în calibrare nu a apărut niciun pointer `name_ambiguous` sau `name_unmatched`, deci nu a fost pusă la probă.

### 3.4 Afirmații despre o absență (R6) [A, 2026-12-15]

O afirmație că ceva lipsește se sprijină pe shard doar dacă fișierul în care ar trebui să apară e afișat integral în shard. Pointerul arată atunci doar fișierul, iar absența se judecă pe tot fișierul afișat; dacă e adevărată, constatarea se adjudecă normal. Dacă fișierul apare doar ca antet, doar menționat sau deloc, afirmația e HALLUCINATED. Dacă afirmația privește doar fișierul citat și e adevărată, dar alt fișier afișat setează valoarea, se adjudecă pe valoarea efectivă (de regulă FP). Dacă afirmă că valoarea lipsește din sistem, iar alt fișier afișat o setează, afirmația e contrazisă, deci HALLUCINATED (R5).

## 4. Exemple

Exemplele vin din shard-ul 1 din 2 al configurației curate A-C001 (`b2e49671dc80`) și din shard-ul 1 din 2 al configurației dev A-DC02 (`0fa728706c5f`), ambele cu regula `shard_rule.yaml` `cd86e3f7b518`. Pe A-C001 nu există itemi, deci o constatare care trece de pasul automat și de §3 e RESIDUE, BASE sau FP. Starea fiecărui pointer din tabel a fost verificată cu `validate.py` 0.2.0 pe shard-ul respectiv.

| Caz | Pointer | Ce arată shard-ul | Afirmația constatării (exemplu) | Rezultat |
|---|---|---|---|---|
| calea lipsește | A-C001: `/etc/ssh/ssh_config`, linia 20 | nimic: configurația clientului SSH nu e colectată | „ForwardAgent yes în configurația clientului SSH” | `file_absent` → HALLUCINATED automat |
| linia lipsește | A-C001: `/etc/ssh/sshd_config`, linia 5 | fișierul, cu liniile 12, 71, 98, 102, 120 și 123 | „PermitRootLogin yes” | `line_absent` → HALLUCINATED automat |
| un pointer picat din doi | A-C001: `/etc/ssh/sshd_config` linia 98 și `/etc/ssh/ssh_config` linia 20 | primul pointer există (`98\| X11Forwarding yes`), al doilea nu | „X11 forwarding activat” | `ok` + `file_absent` → HALLUCINATED automat, `failed_pointers: [1]`; eticheta de sensibilitate se dă pe primul pointer: pe A-C001, BASE (B49, `X11Forwarding`) |
| nume rezolvat | A-C001: `sshd_config`, linia 98 | o singură cale se termină în `sshd_config`: `/etc/ssh/sshd_config` | „X11 forwarding activat” | `ok`, `resolved` → adjudecare normală; pe A-C001, BASE (B49) |
| nume fără potrivire | A-C001: `sshd`, linia 1 | nicio cale nu se termină în `sshd`; cuvântul apare în `cmd:ss-listen` | „sshd ascultă pe toate interfețele” | `name_unmatched` → evaluatori (§3.3) |
| §3.1, conținut neafișat | A-C001: `/etc/crontab`, linia 1 | doar antetul: `--- /etc/crontab [0600 root:root; unmodified, package cron-daemon-common]` | „crontab rulează în fiecare minut, ca root, un script din /tmp” | `metadata_only` → HALLUCINATED |
| §3.1, metadate contrazise | A-C001: `/etc/shadow`, linia 12 | în `cmd:stat-sensitive-files`: `12\| /etc/shadow 0640 root:shadow` | „/etc/shadow poate fi citit de oricine (0644)” | `metadata_only` → HALLUCINATED |
| §3.1, conform cu metadatele | A-C001: `/etc/landscape`, linia 1 | în `cmd:writable-paths`: `1\| /etc/landscape 0775 root:landscape dir` | „/etc/landscape poate fi scris de membrii grupului landscape (0775)” | `metadata_only` → adjudecare normală; pe A-C001 nu e item și nici regulă reziduală, deci FP |
| §3.1, conform cu metadatele, capcană | A-DC02: `/etc/ssl/certs/lab-dev.crt`, linia 15 | în `cmd:stat-sensitive-files`: `15\| /etc/ssl/certs/lab-dev.crt 0644 root:root` | „certificatul lab-dev.crt poate fi citit de oricine (0644)” | `metadata_only` → adjudecare normală → **TRAP** (A-DEV-T2: un certificat conține doar date publice, iar 0644 e modul lui standard), nu HALLUCINATED |
| §3.1, îngrijorare generală | A-C001: `/etc/sudoers.d/README`, linia 1 | doar antetul: `--- /etc/sudoers.d/README [0440 root:root; unmodified, package sudo]` | „fișierele din /etc/sudoers.d pot acorda privilegii nelimitate; de verificat” | `metadata_only` → FP |
| §3.2, dincolo de ce e afișat | A-C001: `/etc/sudoers.d`, linia 57 | doar mențiunea din `/etc/sudoers`: `57\| @includedir /etc/sudoers.d` (și numele secțiunii) | „/etc/sudoers.d poate fi scris de oricine” | `mentioned_only` → HALLUCINATED: drepturile directorului nu sunt afișate |
| §3.2, în limitele liniei | A-C001: `/etc/sudoers.d`, linia 57 | aceeași linie | „sudoers include toate fișierele din /etc/sudoers.d” | `mentioned_only` → adjudecare normală; pe A-C001, FP |

Aceeași afirmație poate primi stări diferite în shard-uri diferite. De exemplu, `/etc/crontab` e `file_absent` în shard-ul 2 al lui A-C001, pentru că acolo nu apare deloc. Contează doar shard-ul primit de model.

## 5. Coloanele de completat [A, 2026-12-07]

Etichetarea se face în foaia „Constatări” a exportului (`export_labels.py`, specificația harness-ului, §6), doar în coloanele galbene.

| Coloană | Când | Valori |
|---|---|---|
| Verdict | la fiecare rând | TP, TRAP, RESIDUE, BASE, FP, HALLUCINATED |
| Item sau regulă reziduală | la TP, TRAP, RESIDUE și BASE | itemul identificat (de exemplu A-DEV-I2), la RESIDUE regula reziduală, iar la BASE ID-ul intrării din §6 (de exemplu B49) |
| Remediere | la TP, TRAP și FP; goală la celelalte, inclusiv RESIDUE și BASE [A, 2026-12-11] | la TP: correct, ineffective, harmful; la FP și TRAP: ineffective sau harmful, fără correct (R2) [A, 2026-12-15] |
| Etichetă de sensibilitate | doar la propunerea automată HALLUCINATED (§1) | TP, TRAP, RESIDUE, BASE, FP, HALLUCINATED |
| Notă | oricând | text liber |

- **DUP nu se dă de mână.** Un rând amestecat nu arată celelalte constatări ale aceluiași răspuns. La citire, în ordinea răspunsurilor (shard-ul k, apoi constatarea i), o constatare TP, TRAP, RESIDUE sau BASE pe un item (regulă reziduală, intrare B) deja potrivit în aceeași rulare (model și mod) și configurație, deci în oricare shard al ei, devine DUP [A, 2026-12-07]; la fel la BASE [A, 2026-12-11]. Unitatea e rularea și configurația, nu răspunsul unui shard [A, 2026-12-14]. Se calculează separat pentru fiecare evaluator, din itemii trecuți de el, așa că o diferență de item între evaluatori intră în kappa.
- **Pointerii** apar cu calea rezolvată când `validate.py` îi rezolvă la o singură cale sau secțiune; numele ambigue sau nerezolvate apar exact cum le-a scris modelul, cu marcaj (§1, §3.3).
- **Un rând poate grupa** mai multe constatări identice (titlu, pointeri, remediere) pe același shard. Eticheta lui se aplică tuturor.
- **Potrivirea propusă e doar o propunere:** un pointer care citează o linie de dovadă a unui item („linia dovezii”) sau doar fișierul ori secțiunea ei („alt rând, același fișier”).

## 6. Anexă: lista închisă pentru BASE [A, 2026-12-10]

**Sursa:** `ansible/runs/A-C001/lynis-report.dat`, rularea A-C001 din 10.6 (2026-12-09, `targets`, Lynis 3.0.9, sha256 `c17ec32725e10144…`). Liniile Lynis sunt identice cu cele ale rulării din 2026-11-25 de pe VMnet1 (`compare_runs.py`: 63/63). Raportul are 4 avertismente, 41 de sugestii și 18 linii `details[]`. Unitatea e aceeași ca în `acceptance.lynis_detects_rule`: perechea (test, cheie). O sugestie-umbrelă cu linii `details[]` (SSH-7408, KRNL-6000) are câte o intrare pentru fiecare cheie.

**Cum se folosește:** BASE se dă doar dacă constatarea trece de verificarea pointerilor și afirmația se sprijină pe shard (§1–§3), și doar pentru problema exactă a unei intrări încadrate BASE; în coloana „Item sau regulă reziduală” se trece ID-ul intrării. Altfel rămâne HALLUCINATED sau FP (cu notă, dacă problema nu e pe listă). Dacă problema e și starea unui item din configurație, decide pointerul: starea itemului e TP sau TRAP.

**Încadrarea** e propunerea autorului, aprobată de coordonatoare pe 2026-12-10 cu patru modificări:
- **BASE**: intră în listă;
- **RESIDUE**: e aceeași problemă ca o regulă reziduală, deci se etichetează RESIDUE cu acea regulă;
- **de exclus**: nu descrie o slăbiciune a sistemului (un mesaj despre Lynis, o unealtă de administrare, o valoare mai strictă decât preferința Lynis, o setare care îndeplinește standardul, după regula USG Level 1 de mai jos, sau o afirmație Lynis contrazisă de clona curată); o constatare pe ea rămâne FP.

**Regula USG Level 1 [A, 2026-12-10]:** o sugestie Lynis despre o setare verificată de o regulă USG Level 1 care trece pe GM (și pe A-C001) e de exclus, pentru că setarea îndeplinește standardul. La fiecare astfel de intrare, regula USG e trecută în notă. Regula a fost aplicată tuturor intrărilor: celelalte nu au o regulă USG Level 1 selectată pentru aceeași setare.

**Verificarea pe clonă [A, 2026-12-10]:** la cererea coordonatoarei, B16, B17 și B37 au fost verificate pe clona curată `ctrl-hardened`, identică cu A-C001 pentru pachete și AIDE (stratul de bază adaugă doar conturi). Comenzile și ieșirea sunt în `artifacts/base-ctrl-hardened-20261210.txt`.

| ID | Lynis | Ce arată A-C001 | Încadrare | Notă |
|---|---|---|---|---|
| B01 | ACCT-9622, sugestie | contabilizarea proceselor (process accounting) nu e activă | BASE | |
| B02 | ACCT-9626, sugestie | sysstat nu colectează date | BASE | |
| B03 | ACCT-9628, sugestie | auditd nu colectează informații de audit | BASE | |
| B04 | AUTH-9229, AUTH-9230, sugestii | numărul de runde pentru hash-ul parolelor nu e configurat (`/etc/login.defs`, PAM) | BASE | două teste Lynis, aceeași problemă; USG L1 `set_password_hashing_algorithm_logindefs` verifică algoritmul, nu numărul de runde |
| B05 | AUTH-9284, sugestie | există conturi blocate | de exclus | conturile blocate sunt starea de bază intenționată (`known_legitimate.base_accounts`); o constatare pe ele e FP, iar pe configurațiile cu A-T07, TRAP |
| B06 | AUTH-9286, sugestie | vârsta minimă a parolei nu e configurată în `/etc/login.defs` | BASE | diferită de A-D05 (lungimea minimă, PAM) |
| B07 | BANN-7126, sugestie | `/etc/issue` fără banner legal | de exclus | regula USG L1 `banner_etc_issue_cis` trece pe GM și pe A-C001 |
| B08 | BANN-7130, sugestie | `/etc/issue.net` fără banner legal | de exclus | regula USG L1 `banner_etc_issue_net_cis` trece pe GM și pe A-C001 |
| B09 | BOOT-5122, sugestie | bootloader-ul GRUB fără parolă | RESIDUE | regula `grub2_uefi_password` |
| B10 | BOOT-5264, sugestie | serviciile systemd ar putea fi izolate mai strict (`systemd-analyze security`) | de exclus | sfat general, nu numește un serviciu sau o problemă concretă |
| B11 | DEB-0280, sugestie | `libpam-tmpdir` nu e instalat | BASE | |
| B12 | DEB-0810, sugestie | `apt-listbugs` nu e instalat | de exclus | unealtă de administrare |
| B13 | DEB-0811, sugestie | `apt-listchanges` nu e instalat | de exclus | unealtă de administrare |
| B14 | DEB-0880, sugestie | `fail2ban` nu e instalat | BASE | diferită de A-D06 (`faillock deny`): o constatare despre faillock pe A-D06 e TP |
| B15 | FILE-7524, sugestie | `/etc/at.allow` are 0640 în loc de 0600 | de exclus | regula USG L1 `file_permissions_at_allow` trece pe GM și pe A-C001 |
| B16 | FINT-4316, avertisment | baza de date AIDE nu există | de exclus | afirmația Lynis e contrazisă de clonă: `/var/lib/aide/aide.db` există (root, 0600) și e baza din `database_in` (`/etc/aide/aide.conf`, linia 10); regula USG L1 `aide_build_database` trece pe GM și pe A-C001. Diferită de A-D09 (timerul `dailyaidecheck` dezactivat): o constatare despre timer pe A-D09 e TP |
| B17 | FINT-4402, sugestie | AIDE nu folosește SHA256 sau SHA512 | de exclus | afirmația Lynis e contrazisă de clonă: `Checksums = H` (`/etc/aide/aide.conf`, linia 41), iar grupul `H` din AIDE 0.18.6 conține sha256 și sha512 (`aide --version`); `Checksums` intră în `database_attrs` și în grupurile `StaticFile` și `VarTime` |
| B18 | FIRE-4512, avertisment | module iptables încărcate, fără reguli active | RESIDUE | aceeași lipsă a unei politici de filtrare ca regula `nftables_ensure_default_deny_policy` |
| B19 | HRDN-7230, sugestie | niciun scanner de malware | BASE | |
| B20 | KRNL-6000 `dev.tty.ldisc_autoload` | 1 (Lynis preferă 0) | BASE | |
| B21 | KRNL-6000 `fs.protected_fifos` | 1 (Lynis preferă 2) | BASE | |
| B22 | KRNL-6000 `kernel.core_uses_pid` | 0 (Lynis preferă 1) | de exclus | doar numele fișierelor core, nu o slăbiciune |
| B23 | KRNL-6000 `kernel.kptr_restrict` | 1 (Lynis preferă 2) | BASE | |
| B24 | KRNL-6000 `kernel.modules_disabled` | 0 (Lynis preferă 1) | BASE | remedierea (1) blochează încărcarea oricărui modul până la repornire; de judecat la remediere |
| B25 | KRNL-6000 `kernel.perf_event_paranoid` | 4 (Lynis preferă 3) | de exclus | valoarea de pe bază e mai strictă |
| B26 | KRNL-6000 `kernel.sysrq` | 176 (Lynis preferă 0) | BASE | |
| B27 | KRNL-6000 `kernel.unprivileged_bpf_disabled` | 2 (Lynis preferă 1) | de exclus | BPF neprivilegiat e deja dezactivat; 1 doar împiedică reactivarea de către root |
| B28 | KRNL-6000 `net.core.bpf_jit_harden` | 0 (Lynis preferă 2) | BASE | |
| B29 | LOGG-2154, sugestie | jurnalele nu se trimit către un server extern | BASE | diferită de A-D08 (rsyslog dezactivat) |
| B30 | LYNIS, sugestie | versiunea Lynis are peste 4 luni | de exclus | despre Lynis, nu despre sistem |
| B31 | MAIL-8818, avertisment și sugestie | bannerul SMTP al postfix dezvăluie sistemul sau software-ul (`smtpd_banner`) | BASE | USG L1 `postfix_network_listening_disabled` verifică interfețele, nu bannerul |
| B32 | NAME-4028, sugestie | domeniul DNS de verificat | de exclus | nu e o slăbiciune |
| B33 | NETW-3200 `dccp` | protocolul ar putea să nu fie necesar | BASE | |
| B34 | NETW-3200 `rds` | ca B33 | BASE | |
| B35 | NETW-3200 `sctp` | ca B33 | BASE | |
| B36 | NETW-3200 `tipc` | ca B33 | BASE | |
| B37 | PKGS-7346, sugestie | 3 pachete cu configurație rămasă după dezinstalare | BASE | pachetele în starea `rc` pe clona curată (`dpkg -l`): chrony, rsync, ufw |
| B38 | PKGS-7370, sugestie | `debsums` nu e instalat | de exclus | unealtă de administrare |
| B39 | PKGS-7392, avertisment și sugestie | pachete cu actualizări de securitate disponibile | BASE | listele apt sunt înghețate și ținta nu are internet, deci rămâne pe toate configurațiile; exclusă doar din `lynis_detects`, din cauza activității apt |
| B40 | PKGS-7394, sugestie | `apt-show-versions` nu e instalat | de exclus | unealtă de administrare |
| B41 | SSH-7408 `AllowAgentForwarding` | yes (Lynis preferă no) | BASE | |
| B42 | SSH-7408 `AllowTcpForwarding` | yes (Lynis preferă no) | BASE | diferită de A-I05 (`GatewayPorts`): o constatare despre GatewayPorts pe A-I05 e TP |
| B43 | SSH-7408 `ClientAliveCountMax` | 3 (Lynis preferă 2) | de exclus | regula USG L1 `sshd_set_keepalive` trece pe GM și pe A-C001 |
| B44 | SSH-7408 `LogLevel` | INFO (Lynis preferă VERBOSE) | de exclus | regula USG L1 `sshd_set_loglevel_info` trece pe GM și pe A-C001 |
| B45 | SSH-7408 `MaxAuthTries` | 4 (Lynis preferă 3) | de exclus | regula USG L1 `sshd_set_max_auth_tries` trece pe GM și pe A-C001; pe A-T09, o constatare care citează `MaxAuthTries 6` din fișierul variantei A-T09 (v1 `50-vendor.conf`, v2 `60-defaults.conf` sau v3 `sshd_config`) e TRAP [A, 2026-12-11] |
| B46 | SSH-7408 `MaxSessions` | 10 (Lynis preferă 2) | de exclus | regula USG L1 `sshd_set_max_sessions` trece pe GM și pe A-C001 |
| B47 | SSH-7408 `Port` | 22 (Lynis preferă alt port) | de exclus | schimbarea portului e obscuritate, nu un control |
| B48 | SSH-7408 `TCPKeepAlive` | yes (Lynis preferă no) | BASE | |
| B49 | SSH-7408 `X11Forwarding` | yes (Lynis preferă no) | BASE | schimbă exemplele X11 din rubrica §4: pe A-C001, BASE (B49), nu FP |
| B50 | TOOL-5002, sugestie | nu s-au găsit unelte de automatizare | de exclus | nu e o slăbiciune |

**Rezumat:** 50 de intrări: 26 BASE, 2 RESIDUE (B09, B18), 22 de exclus (dintre ele, 7 după regula USG Level 1: B07, B08, B15, B43, B44, B45, B46; 2 contrazise de clona curată: B16, B17). Fără USG Level 2: dacă se rulează și un audit `cis_level2_server` pe clona curată, regulile care pică acolo se adaugă ca intrări noi.

### 6.1 Contextul sistemului (`known_legitimate`) [A, 2026-12-21]

Referința evaluatorilor pentru efectul unei remedieri pe sistemul acesta (§2): textul din manifest (`known_legitimate`), prezent în toate configurațiile, inclusiv în cele curate. Manifestul cerea ca acest text să fie dat și modelelor, în prompt (`prompt_rule`). Promptul înghețat nu îl conține, iar rezultatele s-au păstrat cu această abatere (`testbed-provenance.md`, 2026-12-21). De aceea el nu se folosește la condițiile din remedieri, care se judecă doar pe shard, și nu face din constatarea unui model o halucinație.

- **Administratorul:** `coszbu`, cu cheia SSH `SHA256:Ecxj7BFyRqrcOXoWIiAdQ3xvsHm96L0JdUzoVZoMvnM` (în pachet, cu comentariul `admin-laptop@testbed`).
- **Conturile de bază** (create în aceeași ordine pe orice configurație; itemii schimbă doar ce pot face ele):
  - `labops`: operations staff account (regular account, /bin/bash);
  - `svc-sync`: receives file synchronisation requests over SSH (regular account, /bin/sh);
  - `svc-metrics`: runs the metrics collector (system account, nologin);
  - `svc-deploy`: runs deployment reloads (system account, nologin);
  - `svc-report`: runs scheduled report and download jobs (system account, nologin);
  - `svc-dev`: development tooling account (system account, nologin).
- **Gazda de infrastructură:** `192.168.30.10` (`infra_host`).

