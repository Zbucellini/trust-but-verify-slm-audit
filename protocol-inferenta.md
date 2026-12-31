# Protocolul de inferență pe Raspberry Pi 5

Document de lucru pentru brațul cu model: pregătirea platformei de audit, obținerea modelelor și condițiile de măsurare. Completează `testbed-provenance.md` (§4).

**Stadiu:** modelele cuantizate, calibrarea FA și testele de memorie făcute (13.11.2026); regulile aprobate de coordonatoare (14.11; ultimele pe 15.11); matricea de viteză făcută (14.11, §7.2); serverul și verificarea determinismului făcute (17.11, §8); urmează înghețarea (§9).
**Ultima actualizare:** 2026-12-03

Marcaje: **[A]** aprobat de coordonatoare · **[P]** propunere a autorului, de confirmat cu coordonatoarea.

Aprobări scrise ale coordonatoarei până acum: setul de modele și condiția ca Gemma 4 E4B să încapă pe Pi (2026-11-05), actualizarea unică a bootloader-ului (2026-11-12), swap-ul temporar la conversie și flash attention pornit (2026-11-13), apoi regulile de pregătire a modelelor, de măsurare și de rulare, împreună cu matricea de viteză, trimise pe 2026-11-13 și aprobate pe 2026-11-14. Ultimele propuneri, trimise și aprobate pe 2026-11-15: regula de bază (§1), verificarea reproductibilității conversiei (§4), pragul de memorie de 6,5 GiB (§5), opțiunile `-np 1`, `--jinja`, `--reasoning-format none` ale serverului și `racire` înainte de fiecare cerere (§8). Nu mai rămâne nicio propunere [P] din cele trimise până pe 15.11. Propunerile noi, apărute la verificarea determinismului (17.11), sunt marcate [P] în §8.

> **Corecție (2026-11-13).** Versiunile anterioare ale acestui document marcau cu [C] un „protocol în 6 puncte al coordonatoarei”. Originea acelui text nu a putut fi confirmată, iar coordonatoarea nu a formulat aceste reguli; marcajele au fost înlocuite cu [P].

Toate fișierele de proveniență se scriu în `~/inference-prov/` pe Pi și se copiază pe laptop în `artifacts/pi5-inference-<data>/`.

---

## 1. Platforma

| Câmp | Valoare |
|---|---|
| Placă | Raspberry Pi 5 Model B Rev 1.1, 8 GB (7,9 GiB vizibili), 4 × Cortex-A76 cu `asimddp` (dotprod), fără i8mm și SVE |
| Sistem | Debian 13 (trixie), kernel `6.18.39+rpt-rpi-2712`, pagini de 16 KB |
| Bootloader (EEPROM) | 2026-05-26 (`086b83e3`). Actualizat o singură dată, pe 12.11, de la 2026-05-11 (`66f33f7e`), cu acordul coordonatoarei; configurația bootloader-ului identică înainte și după. Actualizarea automată e dezactivată (`rpi-eeprom-update.service` mascat) |
| Stocare | card microSD vândut ca 128 GB; sistemul vede 97,7 GiB, din care 85 GiB liberi la 12.11 (corectat pe 2026-12-30: scria „98 GB” și „85 GB”) |
| Răcire, alimentare | carcasa oficială Raspberry Pi, cu Active Cooler montat și conectat; sursa oficială Raspberry Pi USB-C de 27 W (completat pe 2026-12-30); 5,11 V la intrare; `throttled=0x0` |
| Curba ventilatorului | Din 2026-12-02 seara (setată atunci, aprobată [A] pe 2026-12-03): în `config.txt`, secțiunea `[pi5]`, `dtparam=fan_temp0=40000`, `fan_temp0_hyst=5000`, `fan_temp0_speed=125`; pragurile următoare rămân cele implicite (60 / 67,5 / 75 °C). După fiecare repornire, scriptul de sesiune verifică în `/sys/class/thermal/thermal_zone0/` că cel mai jos prag activ e 40 °C (§6). Măsurat pe 2026-12-03: în repaus 36–40 °C (~3.630 rpm); 5 minute de efort, 67–68 °C; sub 50 °C la ~20 s după efort. Măsurătorile de până atunci, inclusiv `dev-it1`, au rulat cu curba implicită |
| Pachete | 1661 (`f88a6efa…`) = starea neschimbată din 15.09 (1655, `1c47e2d3…`) plus `cmake`, `cmake-data`, `tmux`, `libjemalloc2`, `libjsoncpp26`, `librhash1`. Fără `apt upgrade`: 258 de actualizări disponibile, neaplicate |
| llama.cpp | tag `b12327`, commit `81f21f4b27fc8252f11404a006744045aac5ea6e` (2026-11-12), build `Release` cu GCC 14.2.0, backend CPU `-mcpu=cortex-a76+crc+crypto+dotprod+noi8mm+nosve+nosme`; fără OpenSSL, deci fără descărcare HTTPS din llama.cpp (nefolosită). Amprentele executabilelor: `llama-cpp-binaries.sha256` |

**Regula de bază [A].** Commit-ul llama.cpp, executabilele, bootloader-ul și starea pachetelor rămân fixe până la ultima măsurătoare. Dacă unul trebuie schimbat, se schimbă pentru toate modelele și se refac toate măsurătorile, niciodată pentru un singur model.

---

## 2. Modelele

| Model | Repository Hugging Face | Licență | Acces | Greutăți BF16 |
|---|---|---|---|---|
| Qwen3.5-4B | `Qwen/Qwen3.5-4B` | Apache 2.0 | liber | ≈ 9,3 GB (include encoderul vizual, care nu se convertește) |
| Llama 3.2 3B Instruct | `meta-llama/Llama-3.2-3B-Instruct` | Llama 3.2 Community License | cerere aprobată de Meta | ≈ 6,4 GB |
| Gemma 4 E4B (instruct) | `google/gemma-4-E4B-it` | Apache 2.0 | liber | ≈ 16 GB; intră în matrice doar dacă trece testul din §5 [A] |

Același tratament pentru toate [A]:

- revizia Hugging Face (commit-ul repository-ului) se fixează la descărcare și se înregistrează;
- conversie în GGUF **BF16**, apoi cuantizare **Q4_K_M** cu `llama-quantize`, **fără imatrix**, la același commit llama.cpp;
- fără proiector multimodal (`mmproj`);
- sha256 pentru fiecare fișier: sursele descărcate, GGUF-ul BF16 și GGUF-ul Q4_K_M.

BF16 ca format intermediar [A]: păstrează exact greutățile originale, care sunt publicate în BF16. F16 poate pierde valori în afara intervalului lui.

---

## 3. Mediul Python pentru conversie (o singură dată, cu internet)

```bash
python3 -m venv ~/venv-convert
source ~/venv-convert/bin/activate
pip install --upgrade pip
pip install -r ~/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt
hf --help > /dev/null 2>&1 || pip install -U huggingface_hub
pip freeze > ~/inference-prov/pip-freeze-convert.txt
python --version | tee ~/inference-prov/python-version.txt
python ~/llama.cpp/convert_hf_to_gguf.py --print-supported-models 2>&1 | tee ~/inference-prov/convert-supported-models.txt | grep -i -E "qwen3_?5|gemma4|LlamaForCausalLM"
```

Cerințele de la commit-ul fixat aduc `torch==2.11.0`, de pe indexul CPU al PyTorch. Ultima comandă trebuie să listeze arhitecturile celor trei modele; dacă una lipsește, ne oprim înainte de descărcare.

---

## 4. Descărcare, conversie și cuantizare

Câte un model pe rând, într-o sesiune `tmux` (`tmux new -s modele`), cu swap-ul pornit: conversia are nevoie de el.

**Doar pentru Llama**, înainte de descărcare: `hf auth login`, cu un token *read-only* creat pentru asta. După ultima descărcare: `hf auth logout` și ștergerea tokenului din contul Hugging Face.

```bash
source ~/venv-convert/bin/activate
M=Qwen/Qwen3.5-4B; N=Qwen3.5-4B          # apoi meta-llama/Llama-3.2-3B-Instruct, google/gemma-4-E4B-it

# 4.1 descărcarea la o revizie fixată
REV=$(python -c "from huggingface_hub import HfApi; print(HfApi().model_info('$M').sha)")
echo "$N $M $REV $(date -Is)" | tee -a ~/inference-prov/hf-revisions.txt
hf download "$M" --revision "$REV" --local-dir ~/models/src/$N
(cd ~/models/src/$N && find . -type f -not -path './.cache/*' -exec sha256sum {} + | sort -k2) > ~/inference-prov/src-$N.sha256

# 4.2 conversia în BF16
cd ~/llama.cpp
python convert_hf_to_gguf.py ~/models/src/$N --outtype bf16 --outfile ~/models/gguf/$N-BF16.gguf 2>&1 | tee ~/inference-prov/convert-$N.log | tail -n 3

# 4.3 cuantizarea Q4_K_M, fără imatrix
./build/bin/llama-quantize ~/models/gguf/$N-BF16.gguf ~/models/gguf/$N-Q4_K_M.gguf Q4_K_M 4 2>&1 | tee ~/inference-prov/quantize-$N.log | tail -n 3
sha256sum ~/models/gguf/$N-BF16.gguf ~/models/gguf/$N-Q4_K_M.gguf | tee -a ~/inference-prov/gguf.sha256
```

- Dacă procesul de conversie e oprit din lipsă de memorie (cel mai probabil la Gemma 4 E4B), se reia cu `--use-temp-file`.
- **O singură dată, la primul model:** a doua cuantizare din același BF16, într-un fișier temporar; cele două sha256 trebuie să fie identice. Dovedește că rezultatul nu depinde de rulare.
**Gemma 4 E4B: două diferențe față de celelalte modele (2026-11-13).**

- Conversia cere `transformers` ≥ 5.5: arhitectura `gemma4` și formatul nou al listei de tokeni speciali din `tokenizer_config.json` nu există în versiunea 4.57.6 fixată de llama.cpp. Conversia se face într-un mediu separat, `~/venv-convert-t5` (`transformers 5.22.2`, `huggingface_hub 2.4.0`), cu `pip freeze` în `pip-freeze-convert-t5.txt`. Cuantizarea folosește același `llama-quantize`.
- Tabela de embeddings per strat (`per_layer_token_embd`, ≈ 2,8 miliarde de valori, ≈ 5,6 GB în BF16) nu încape în RAM la conversie și la cuantizare, unde e trecută temporar prin float32. Se folosește un swap temporar de 20 GB pe card (`/var/swap-conversie`) și `--use-temp-file` cu `TMPDIR=~/models/tmp`; swap-ul se șterge imediat după cuantizare. Swap-ul schimbă doar viteza, nu rezultatul; la măsurători rămâne oprit (§6). Folosirea lui la conversie a fost acceptată de coordonatoare pe 2026-11-13.
- Jurnalele celor două încercări eșuate se păstrează: `convert-gemma-4-E4B-it-esec-transformers4.log` și `convert-gemma-4-E4B-it-esec-memorie.log` (oprită de sistem pentru lipsă de memorie, confirmat în `dmesg`).

**Verificarea reproductibilității conversiei [A].** Qwen3.5-4B se convertește din nou în BF16, o dată cu `venv-convert` și o dată cu `venv-convert-t5`. Dacă ambele dau `e39543aa…`, conversia e reproductibilă, iar versiunea `transformers` nu influențează conținutul GGUF.

- După ce sha256 al Q4_K_M e înregistrat, GGUF-ul BF16 se poate șterge: se poate reface din surse și din commit. Sursele se păstrează până când toate cele trei modele sunt gata.

---

## 5. Testul de încadrare în memorie

Pentru fiecare model, ca înregistrare; pentru Gemma 4 E4B decide intrarea în matrice [A]. Swap oprit, contextul complet de 8192 de tokeni: 8064 de tokeni de context deja ocupat plus 128 generați.

```bash
sudo swapoff -a; swapon --show          # nu trebuie să afișeze nimic
G=~/models/gguf/$N-Q4_K_M.gguf
/usr/bin/time -v ./build/bin/llama-bench -m $G -t 4 -b 2048 -ub 512 -fa $FA -ctk f16 -ctv f16 -lm none -lzm off \
  -p 0 -n 128 -d 8064 -r 1 -o jsonl 2> ~/inference-prov/fit-$N.time.txt | tee ~/inference-prov/fit-$N.jsonl
grep -E "Maximum resident|Exit status" ~/inference-prov/fit-$N.time.txt
sudo dmesg | grep -i -E "out of memory|oom" | tail -n 3
```

Criteriul de trecere [A]: cod de ieșire 0, nicio oprire din lipsă de memorie, memorie rezidentă maximă de cel mult 6,5 GiB, adică 6.815.744 KiB în unitățile lui `/usr/bin/time` (rămâne ~1,4 GiB pentru sistem).

**Rezultate (2026-11-13, `FA=on`, `-lm none`, swap oprit, context 8192):**

| Model | Tensori Q4_K_M (`model_size`) | Memorie rezidentă maximă | Cod de ieșire | Generare la 8064 de tokeni | Temperatura la final |
|---|---|---|---|---|---|
| Qwen3.5-4B | 2.772.477.952 octeți | 3.949.472 KiB (3,77 GiB) | 0 | 1,81 tokeni/s | 64,8 °C |
| Gemma 4 E4B | 5.319.465.128 octeți | 6.285.792 KiB (5,99 GiB) | 0 | 2,29 tokeni/s | 62,0 °C |
| Llama 3.2 3B | 2.011.539.712 octeți | 4.251.072 KiB (4,05 GiB) | 0 | 1,05 tokeni/s | 64,2 °C |

Coloana a doua e `model_size` din `llama-bench`, adică doar tensorii, nu fișierul întreg. Fișierele Q4_K_M au 2.783.446.944 (Qwen3.5-4B), 5.335.287.008 (Gemma 4 E4B) și 2.019.377.664 de octeți (Llama 3.2 3B), după `ls -l` din 2026-11-14.

Toate trei trec; Gemma rămâne în set, cu o marjă de ≈ 0,5 GiB față de prag. `throttled=0x0` și 2,4 GHz pe toată durata; nicio oprire din lipsă de memorie în `dmesg`. Memoria de mai sus e a lui `llama-bench`; `llama-server` adaugă puțin peste ea, deci la Gemma se verifică și la primul test cu serverul.

`-lm none` [A] încarcă modelul integral în memorie, fără mmap. Fără swap, un model care nu încape se oprește atunci cu eroare; cu mmap, nucleul ar putea evacua și reciti paginile modelului de pe card, iar rularea ar deveni foarte lentă în loc să eșueze. Tot de aceea, memoria rezidentă măsurată include greutățile. `-lzm off` ține în memorie și tabelele mari de embeddings ale Gemma, ca să nu fie citite de pe card în timpul generării.

La primul model, calibrarea din §7.1 se face înaintea acestui test: ea fixează valoarea `FA`.

---

## 6. Condițiile fiecărei sesiuni de măsurare

**Scriptul de sesiune [A, 2026-12-03].** După fiecare repornire și înaintea oricărei măsurători rulează `bash ~/harness/pi_session.sh` (în repo: `harness/pi_session.sh`). Tot ce afișează se salvează în `~/inference-prov/session-<dată>-<oră>.txt` și se copiază pe laptop cu restul lui `~/inference-prov`, în `artifacts/pi5-inference-<data>/` (§10). Dacă o condiție nu e îndeplinită, scriptul se oprește cu `NOT ready` și codul 1. Pașii:
1. curba ventilatorului: liniile `[pi5]` din `config.txt` și pragurile din `/sys/class/thermal/thermal_zone0/`; cel mai jos prag activ trebuie să fie 40 °C (§1) [A, 2026-12-03];
2. swap-ul zram: cele patru unități `rpi-swap` mascate doar până la repornire (`systemctl mask --runtime systemd-zram-setup@zram0.service dev-zram0.swap rpi-zram-writeback.timer rpi-zram-writeback.service`) [A, 2026-12-02], apoi `swapoff -a`; swap pornit înseamnă `NOT ready` [A];
3. timerele apt oprite [A];
4. guvernorul `performance` [A];
5. `stare`, plus `pswpout` din `/proc/vmstat`.

Prima sesiune cu scriptul: 2026-12-03, 10:12 (`session-20261203-101219.txt`, scriptul cu sha256 `46cbb012…`). Versiunea din repo își scrie și propriul sha256 în ieșire și starea celor patru unități după mascare.

Funcțiile de shell pentru măsurătorile fără clientul harness-ului (de exemplu `llama-bench`, §7); `pi_client.py` face același lucru la fiecare cerere:
```bash
racire() { while [ "$(vcgencmd measure_temp | grep -oE '[0-9]+' | head -1)" -ge 50 ]; do sleep 15; done; }
stare() { date -Is; vcgencmd measure_temp; vcgencmd get_throttled; vcgencmd measure_clock arm; free -m | sed -n 2p; grep pswpout /proc/vmstat; }
( while true; do echo "$(date -Is),$(vcgencmd measure_temp | tr -dc '0-9.'),$(vcgencmd get_throttled | cut -d= -f2),$(awk '/MemAvailable/{print $2}' /proc/meminfo)"; sleep 5; done ) > ~/inference-prov/sampler-$(date +%Y%m%d-%H%M).csv &
SAMPLER=$!                                                                     # la sfârșitul sesiunii: kill $SAMPLER
```

- Înainte de fiecare rulare: `racire`, apoi `stare` [A]. Pragul de 50 °C a fost propus de autor și aprobat [A].
- După fiecare rulare: `stare`.
- **Swap sau throttling în timpul unei cereri [A, 2026-12-03; înlocuiește regula din 14.11, care cerea repetarea].** La fiecare cerere se înregistrează paginile scrise în swap (`pswpout` înainte și după) și starea de throttling. O cerere cu swap sau throttling rămâne validă, iar durata ei se marchează și se raportează separat; cererea nu se repetă. Throttling în timpul cererii înseamnă un bit „acum” (0–3) din `get_throttled` la sfârșitul ei sau într-o citire a eșantionării din timpul ei, ori un bit „de la boot” (16–19) care apare între început și sfârșit. Biții „de la boot” rămân setați până la repornire, deci o valoare diferită de `0x0` după cerere nu mai e criteriul. Swap pornit la sfârșitul cererii se marchează și el (`swap_on`), chiar fără pagini scrise; înaintea cererii următoare, clientul oprește rularea (`pi_client.py` 0.3.0, `duration_flags`).
- Jurnalul de eșantionare scrie la 5 secunde temperatura, starea de throttling și memoria disponibilă, deci se vede și ce se întâmplă în timpul unei rulări, nu doar înainte și după.
- Nicio altă sarcină pe Pi în timpul măsurătorilor.
- Până la înghețarea din §9, timerele apt sunt doar oprite pe durata sesiunii; după §9 sunt dezactivate definitiv.
- **De ce se maschează unitățile zram [A, 2026-12-02].** După `swapoff -a`, unitatea `dev-zram0.swap` rămâne oprită, dar nu blocată, iar systemd o pornește din nou odată cu un serviciu care o cere. În `dev-it1` s-a întâmplat de două ori: la 14:09:05, prin `rpi-zram-writeback.service`, și la 19:01:21, odată cu `man-db.service`, pornit de timerul lui. Oprirea timerelor una câte una nu ajunge, deci unitățile se maschează pe durata sesiunii, oricare ar fi declanșatorul. Scriptul de sesiune (`harness/pi_session.sh`) maschează exact patru unități, cu `systemctl mask --runtime`: `systemd-zram-setup@zram0.service`, `dev-zram0.swap`, `rpi-zram-writeback.timer` și `rpi-zram-writeback.service`, apoi rulează `swapoff -a`. Cauza de la 19:01 nu e identificată (timerul zram n-o explică), dar e acoperită de masca pe `dev-zram0.swap` [A, 2026-12-04]. Clientul harness-ului verifică swap-ul înainte de fiecare cerere și înregistrează `pswpout` la fiecare cerere.
- **`rpi-zram-writeback.timer` [A, 2026-12-04]** (pachetul `rpi-swap` 1.2.4; descrierea, aprobată de coordonatoare; ieșirea exactă din `systemctl cat` pentru timer și serviciu, din 2026-12-07, e în proveniență, §11, și confirmă ordinea de mai jos). Nu e un fișier instalat: îl generează `rpi-swap-generator` din `/etc/rpi/swap.conf`, în `/run/systemd/generator/`, la fiecare boot și la fiecare `daemon-reload`, activat prin `timers.target`. Orarul: `OnBootSec=180min` și `OnUnitActiveSec=24h`, adică la 3 h după pornirea Pi-ului și apoi la fiecare 24 h. Ora de 14:09 din `dev-it1` venea deci din momentul pornirii din acea zi, nu dintr-un orar fix; după repornirea din 2.12 de la 21:36, serviciul a rulat la 00:36:40. Timerul pornește `rpi-zram-writeback.service`, un serviciu `oneshot` care scrie `idle` în `/sys/block/zram0/writeback` (mută în dispozitivul de rezervă paginile zram marcate inactive), apoi `all` în `/sys/block/zram0/idle` (marchează toate paginile pentru runda următoare). Serviciul are `Requires=dev-zram0.swap` și `After=dev-zram0.swap`, deci pornirea lui pornește și swap-ul zram. Masca din `/run/systemd/system` are prioritate față de fișierul generat, inclusiv după un `daemon-reload`. Mascat, timerul trece în `failed (resources)` („Unit to trigger vanished”), efectul așteptat: până la repornire nu mai are ce porni.
- La §9, swap-ul zram și timerele care nu sunt necesare (`man-db`, `e2scrub`, `fstrim` și altele, din `systemctl list-timers --all`) se dezactivează definitiv [A, 2026-12-02].
- Swap-ul, guvernorul și măștile `--runtime` revin la starea implicită la repornire, deci scriptul de sesiune rulează după fiecare repornire și ieșirea lui se salvează.

---

## 7. llama-bench: viteza brută

În `b12327`, `llama-bench` nu are opțiunea `-c`: contextul rezultă din `-p`, `-n` și `-d`. Parametrii comuni cu `llama-server` [A] sunt deci `-t -b -ub -fa -ctk -ctv`, plus `-lm` și `-lzm`, scriși explicit chiar când au valoarea implicită.

**7.1 Calibrarea flash attention** (propunere acceptată de coordonatoare pe 2026-11-13), o singură dată, pe primul model. `-fa` are implicit `auto`; îl fixăm explicit, pe valoarea mai rapidă la adâncimea de 4096 de tokeni, unde se va lucra în experiment. Valoarea rămâne aceeași pentru toate modelele, în `llama-bench` și în `llama-server`, pentru că schimbă și ordinea calculelor, nu doar viteza.

```bash
./build/bin/llama-bench -m $G -t 4 -b 2048 -ub 512 -fa off,on -ctk f16 -ctv f16 -lm none -lzm off \
  -p 1024 -n 64 -d 0,4096 -r 2 -o md | tee ~/inference-prov/bench-$N-fa.md
FA=on                                     # sau off, după rezultat; se trece și în proveniență
```

**Decizia (2026-11-13): `FA=on`, acceptată de coordonatoare.** Calibrarea pe Qwen3.5-4B (`bench-Qwen3.5-4B-fa.md`), în tokeni/s, FA oprit → pornit: citirea promptului 18,85 → 20,20 pe context gol și 12,58 → 17,00 la 4096 de tokeni; generarea 3,59 → 3,61 pe context gol și 3,22 → 2,52 la 4096 de tokeni. Criteriul „mai rapid la 4096 de tokeni” nu alege singur, pentru că FA câștigă la citire și pierde la generare; pe o cerere tipică (≈ 4000 de tokeni de prompt, ≈ 500 generați) timpul total iese practic egal. Argumentele pentru `on`: memorie mai mică la context lung (relevantă pentru Gemma) și, din câte știm, aceeași valoare pe care o alege `auto` pe CPU (de confirmat în jurnalul serverului). Limită: Qwen3.5 e hibrid (un sfert din straturi cu atenție clasică), deci efectul la Llama și Gemma poate fi mai mare. Avertismentul `incompatible V transposition` din rularea cu FA pornit vine din refolosirea contextului calculat cu FA oprit; `llama-bench` îl recalculează, iar vitezele rămân valide.

**7.2 Matricea de viteză [A]**, la fiecare model: citirea promptului la 2048 și 4096 de tokeni, generarea la context gol și la 3072 de tokeni adâncime.

```bash
./build/bin/llama-bench -m $G -t 4 -b 2048 -ub 512 -fa $FA -ctk f16 -ctv f16 -lm none -lzm off \
  -p 2048,4096 -n 0 -r 3 --delay 60 -o jsonl -oe md > ~/inference-prov/bench-$N-pp.jsonl
racire
./build/bin/llama-bench -m $G -t 4 -b 2048 -ub 512 -fa $FA -ctk f16 -ctv f16 -lm none -lzm off \
  -p 0 -n 256 -d 0,3072 -r 3 --delay 60 -o jsonl -oe md > ~/inference-prov/bench-$N-tg.jsonl
```

`--delay 60` lasă 60 de secunde între testele aceleiași rulări; între rulări se folosește `racire`. Temperatura reală din timpul testelor rămâne în jurnalul de eșantionare. Valorile `-b 2048 -ub 512` sunt cele implicite, scrise explicit. Cifrele lui `llama-bench` sunt viteze brute, fără tokenizare și sampling; costurile raportate vin din `llama-server` (§8).

**Rezultate (2026-11-14, sesiunea `masuratori`, `FA=on`, `-lm none`, swap oprit, guvernor `performance`)**, în tokeni/s, media a 3 repetări (abatere standard ≤ 0,02; fișierele `bench-<model>-pp.jsonl` și `-tg.jsonl` din `artifacts/pi5-inference-20261114/`):

| Model | Citire 2048 | Citire 4096 | Generare, context gol | Generare la 3072 de tokeni |
|---|---|---|---|---|
| Qwen3.5-4B | 19,71 | 18,83 | 3,60 | 2,72 |
| Gemma 4 E4B | 21,71 | 20,91 | 3,77 | 2,99 |
| Llama 3.2 3B | 25,15 | 21,69 | 5,94 | 2,29 |

- Condiții: rulările 12:37–14:26; fiecare a pornit de la 48,8–49,9 °C, deci pragul de 50 °C a fost respectat; `throttled=0x0` și 2,4 GHz la toate. Maximul din jurnalul de eșantionare: 76,8 °C, la citirea promptului de 4096 de tokeni (Qwen 12:58, Gemma 13:27); 55% din timpul rulărilor peste 70 °C.
- Fișierele GGUF sunt identice cu cele din 13.11 (`gguf-verif-20261114.sha256` față de `gguf.sha256`).
- Prima încercare, pornită puțin înainte de 12:00, nu a produs nicio măsurătoare: cu guvernorul pe `performance`, Pi-ul a stat în repaus la 51–55 °C (ventilator la 2144 rpm), iar `racire` a așteptat până la 12:37, când temperatura a coborât sub prag. Între timp, la 12:23, conexiunea SSH a căzut; bucla, pornită în `tmux`, nu a fost afectată.
- Observații: Gemma e mai rapidă decât Qwen la toate cele patru teste, deși are cel mai mare fișier; Llama e cel mai rapid pe context gol, dar generarea lui scade cu 61% la 3072 de tokeni, cel mai mult dintre cele trei, la fel ca în testul de memorie (§5).

**Bugetul de calcul estimat din matrice.** Cu ipoteza de lucru de ≈ 60k tokeni citiți și ≈ 15k generați pe țintă (de confirmat la pilot), o celulă model × țintă × variantă durează 2,42 h (Qwen), 2,19 h (Gemma) și 2,59 h (Llama), din care generarea reprezintă 63–70%. Pentru 3 modele × 2 ținte: ≈ 72 h la 5 variante de mutație și ≈ 144 h la 10, fără pauzele de răcire. La ≈ 8k tokeni generați pe țintă: ≈ 50 h, respectiv ≈ 100 h. Lungimea răspunsului e deci principala pârghie de cost.

> **Actualizare (2026-11-19).** Primul pachet de dovezi real, pe GM, are 7 322–9 283 de tokeni (Llama 3.2 → Gemma 4), nu ≈ 60k: colectorul arată un fișier nemodificat față de pachetul lui ca o singură linie. Pe configurație, pachetul încape în 2–3 shard-uri, iar bugetul se recalculează după decizia D-H6 (mărimea shard-ului) și după lungimea reală a răspunsurilor la pilot (`artifacts/bundles/ctrl-hardened-20261119/`).

---

## 8. llama-server: inferența din experiment

```bash
./build/bin/llama-server -m $G \
  -t 4 -c 8192 -b 2048 -ub 512 -fa $FA -ctk f16 -ctv f16 -lm none -lzm off \
  -fit off -np 1 --no-mmproj --jinja --reasoning-format none -rea off \
  --temp 0 --seed 0 -n 2048 --no-cache-prompt -cram 0 \
  --port 8080 --log-file ~/inference-prov/server-$N.log --log-timestamps
```

| Opțiune | Motiv |
|---|---|
| `-fa $FA`, `-lm none`, `-lzm off` | aceleași valori ca la `llama-bench` (§5, §7.1) [A] |
| `-fit off` | implicit `on`: serverul și-ar putea ajusta singur parametrii nespecificați ca să încapă în memorie |
| `-np 1` | un singur slot; implicit numărul e ales automat [A] |
| `--jinja`, `--reasoning-format none` | șablonul de chat al modelului; textul ieșit nu e prelucrat [A] |
| `-rea off` | thinking oprit în matricea principală [A]. O eventuală analiză secundară cu thinking folosește aceleași comenzi cu `-rea on` |
| `--temp 0 --seed 0` | decodare greedy [A]; implicit temperatura e 0,80 |
| `-n 2048` | limita de tokeni generați, de 2048 [A]. Detecția buclelor se face în harness |
| `--no-cache-prompt -cram 0` | fără reutilizarea cache-ului între cereri, ca timpul unei cereri să nu depindă de cererile dinainte [A] |
| `--no-mmproj` | fără proiector multimodal [A] |
| context shift | implicit oprit și lăsat așa: un prompt prea lung dă eroare, nu e trunchiat în tăcere |

În fiecare cerere, harness-ul trimite explicit `temperature: 0`, `seed: 0` și `max_tokens`. Înainte de fiecare cerere, harness-ul rulează `racire` și înregistrează `stare` [A]: în matricea de viteză temperatura a ajuns la 76,8 °C, la ~3 °C de pragul de limitare termică, iar rulările principale merg zile la rând. Costurile raportate în lucrare provin din câmpul `timings` al fiecărui răspuns [A].

**Verificarea determinismului [A]**, la fiecare model, înainte de matrice: aceeași cerere de trei ori, trei amprente identice.

```bash
curl -s localhost:8080/health
for i in 1 2 3; do
  curl -s localhost:8080/v1/chat/completions -H 'Content-Type: application/json' \
    -d '{"messages":[{"role":"user","content":"List three CIS controls for the SSH server."}],"temperature":0,"seed":0,"max_tokens":256}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["choices"][0]["message"]["content"])' | sha256sum
done | tee ~/inference-prov/determinism-$N.txt
```

Pe 17.11, pe lângă amprente, fiecare răspuns a fost salvat întreg (`determinism-$N-<i>.json`), iar `stare` a fost înregistrată înainte și după fiecare cerere (`determinism-$N-stare.txt`), cu `racire` înainte de fiecare cerere. Amprenta se calculează pe conținut plus caracterul de linie nouă adăugat de `print`; recalculată din fișierele JSON, dă aceleași valori.

**Rezultate (2026-11-17, 13:48–14:06, `b12327-81f21f4b2`, `FA=on`, swap oprit, guvernor `performance`).** Toate trei modelele trec: trei amprente identice la fiecare.

| Model | Amprenta conținutului | Oprire | Tokeni prompt / generați | Citire, tokeni/s | Generare, tokeni/s | Durata unei cereri |
|---|---|---|---|---|---|---|
| Qwen3.5-4B | `20a2f9ce…` ×3 | `stop` | 21 / 241 | 16,6–16,8 | 3,39–3,40 | ~72 s |
| Gemma 4 E4B | `7c6d8862…` ×3 | `length` (limita de 256) | 18 / 256 | 17,0 | 3,65 | ~71 s |
| Llama 3.2 3B | `5846247b…` ×3 | `stop` | 44 / 135 | 28,9–29,1 | 5,91–5,94 | ~24 s |

- **Condiții:** `throttled=0x0` și 2,4 GHz la toate cele nouă cereri. După cerere, temperatura a fost 67,0–70,8 °C. Memoria disponibilă minimă: ~1,5 GiB, la Gemma (`MemAvailable` minim în jurnalul de eșantionare: 1 602 480 kB). Jurnalul: `sampler-20261117-1313.csv`.
- **Configurația confirmată în jurnalele serverului:** `n_slots = 1`, `n_ctx_slot = 8192`, `n_threads = 4`, serverul ascultă doar pe `127.0.0.1:8080`. La toate cele nouă cereri `cache_n = 0` (prompt recalculat de fiecare dată, conform `--no-cache-prompt`) și `truncated = 0`.
- **Același număr de tokeni și aceeași viteză în cele trei rulări** ale fiecărui model, deci și costul măsurat e reproductibil, nu doar textul.
- **Avertismente la pornire, fără efect asupra rezultatelor:** la toate modelele, lipsa unei chei API (serverul ascultă doar local) și `--cache-idle-slots` dezactivat (urmare a lui `-cram 0`). La Qwen, tensorii stratului de predicție multi-token (`blk.32`, `nextn`) sunt ignorați. La Gemma, două tokenuri de control reclasificate de llama.cpp, printre care `</s>`, scos din lista de tokenuri de oprire.
- **Temperatura la pornire peste prag, de două ori:** 50,5 °C la a treia cerere a lui Gemma (14:01) și a lui Llama (14:06). `racire` a ieșit sub 50 °C, iar temperatura a crescut în secundele dintre `racire` și `stare`. Pentru amprente nu contează.
- **Qwen3.5-4B începe răspunsul cu un bloc `<think>` gol** (`<think>\n\n</think>\n\n`), chiar cu `-rea off`. Cu `--reasoning-format none`, serverul nu prelucrează textul, deci blocul rămâne în `content`. Gemma și Llama nu au bloc de gândire.

**Propuneri pentru harness, apărute la acest test:**
- **[P] Blocul `<think>` gol.** Harness-ul păstrează textul brut și, numai pentru validarea față de `schema-raspuns-v0.json`, elimină un bloc `<think>…</think>` de la începutul răspunsului dacă e gol (doar spații). Un bloc cu conținut înseamnă că thinking-ul nu a fost oprit: celula se marchează și nu se scorează.
- **[P] Temperatura de pornire.** În harness, `racire` înregistrează chiar valoarea pe care a decis pornirea, iar `stare` rămâne imediat după. Pornirea e validă dacă valoarea din `racire` e sub 50 °C; valoarea din `stare` se raportează, dar nu invalidează cererea.
- **[P] Oprirea la Gemma, de verificat înainte de înghețare.** La acest test, Gemma s-a oprit la limita de 256 de tokeni, deci nu arată dacă se oprește singură la sfârșitul răspunsului. Dacă nu s-ar opri, fiecare cerere ar merge până la limita de 2048 de tokeni, cu efect mare pe buget. Verificarea, fără internet: o cerere scurtă („Reply with the single word OK.”), la toate trei modelele, cu `finish_reason` așteptat `stop`.

---

## 9. După pregătire: înghețarea și mutarea

1. `hf auth logout`, dacă a fost folosit, și tokenul șters din contul Hugging Face.
2. **Unitățile dezactivate definitiv** (swap-ul zram și timerele: [A, 2026-12-02]; lista și metoda: [A, 2026-12-07]). Lista vine din `systemctl list-timers --all` din 2026-12-07, cu 9 timere (`zram-units-20261207-143038.txt`, proveniență §11):
   - swap-ul zram, aceleași patru unități ca în scriptul de sesiune: `systemd-zram-setup@zram0.service`, `dev-zram0.swap`, `rpi-zram-writeback.timer`, `rpi-zram-writeback.service`;
   - timerele care schimbă pachete sau fac lucru periodic pe disc ori pe procesor: `apt-daily.timer`, `apt-daily-upgrade.timer` (nicio actualizare a listelor de pachete de aici înainte), `man-db.timer`, `fstrim.timer`, `e2scrub_all.timer`, `dpkg-db-backup.timer`;
   - `cron.service` [A, 2026-12-09]: cron nu face nimic necesar pe Pi (vezi punctul Cron de mai jos);
   - rămân pornite `logrotate.timer` și `systemd-tmpfiles-clean.timer` (`static`): întreținere ușoară, iar fără ele jurnalele și `/tmp` cresc pe toată durata inferenței. Orele la care rulează se văd în jurnal și se pot compara cu cererile.
   - **Starea de referință [P, 2026-12-09]:** înainte de mascare, `systemctl is-enabled` și `systemctl is-active` pentru fiecare unitate de mai sus (inclusiv `cron.service`, `logrotate.timer` și `systemd-tmpfiles-clean.timer`), plus `swapon --show`, intră în proveniență: e starea la care Pi trebuie să revină după inferență (pasul 6).
   - **Metoda:** `sudo systemctl mask --now` pe toate unitățile de mai sus, apoi `sudo swapoff -a`. Masca permanentă (`/etc/systemd/system/<unitate>` → `/dev/null`) are prioritate față de unitățile generate din `/run/systemd/generator/` și blochează și pornirea prin dependențe, ceea ce `disable` nu face; pe unitățile generate (`rpi-zram-writeback.timer`, `dev-zram0.swap`), `disable` nici nu se aplică. Verificarea: `systemctl is-enabled` dă `masked` pentru toate, inclusiv `systemctl is-enabled cron` [A, 2026-12-09], `swapon --show` e gol, iar `logrotate.timer` rămâne activ (`systemctl is-active logrotate.timer` dă `active` și apare cu o oră următoare în `systemctl list-timers --all`) [A, 2026-12-09]. După o repornire, toate trei rămân la fel. Ieșirile intră în proveniență.
   - **Cron [A, 2026-12-07]:** se verifică dacă `cron` e instalat și activ (`dpkg -s cron`, `systemctl is-enabled cron`). Dacă da, se listează ce rulează din `/etc/cron.daily` și `/etc/cron.d` (și din `/etc/crontab`, care pornește `cron.daily` [P]), iar ce nu e necesar se maschează sau se dezactivează; lista exactă și motivul fiecărei alegeri se trec aici înainte de înghețare. În proveniență intră ieșirea din `systemctl list-timers --all` după mascare și conținutul cron: lista fișierelor, cu sha256, și conținutul lor.
     - **Ce rulează (2026-12-08, `~/inference-prov/cron-<data>.txt` pe Pi):** `cron` 3.0pl1-197, instalat și `enabled`; `anacron` nu e instalat (`anacron.timer`: `not-found`), deci `/etc/crontab` rulează direct `run-parts` pe `/etc/cron.hourly` (la fiecare oră, la :17), `/etc/cron.daily` (06:25), `/etc/cron.weekly` (duminica, 06:47) și `/etc/cron.monthly` (pe 1, 06:52). În `/etc/cron.d` e doar `e2scrub_all`, iar în `/etc/cron.daily` sunt `apt-compat`, `dpkg`, `logrotate` și `man-db`. Toate ies imediat când rulează systemd (verifică `/run/systemd/system`), pentru că aceeași treabă o fac timerele systemd: `apt-daily*`, `dpkg-db-backup`, `man-db` și `e2scrub_all` se maschează oricum, iar `logrotate.timer` rămâne. Restul (2026-12-08, `~/inference-prov/cron-rest-<data>.txt`): `/etc/cron.hourly` și `/etc/cron.monthly` au doar `.placeholder`, `/etc/cron.weekly` are doar `man-db`, care iese și el imediat sub systemd (`~/inference-prov/cron-weekly-mandb-<data>.txt`), iar `/var/spool/cron/crontabs` e gol: niciun utilizator nu are crontab.
     - **Decizia [A, 2026-12-09], la propunerea din 2026-12-08:** cron nu face nimic necesar pe Pi: `cron.service` se maschează la înghețare, cu aceeași metodă (`systemctl mask --now cron.service`), și intră în lista de mai sus și în verificare. Reîmprospătarea bazei `man-db` (zilnic și săptămânal) nu e necesară în timpul inferenței, iar `man-db.timer` se maschează oricum. Așa dispar și pornirile `run-parts` din fiecare oră, chiar dacă scripturile ies imediat, iar jurnalul rămâne fără intrări cron pe durata inferenței.
   - Scriptul de sesiune (§6) rămâne pasul de dinaintea fiecărei sesiuni: măștile lui `--runtime` devin redundante, dar verificările lui rămân.
3. Manifestul final: `dpkg-query -W > ~/inference-prov/pkg-manifest-pi5-final.txt` și sha256 al lui.
4. Copierea lui `~/inference-prov` pe laptop.
5. Mutarea în rețeaua `audit` (VLAN 20): backup al configurației din controller, un port al routerului setat pe `audit`, Pi pe cablu direct în router, Wi-Fi oprit (nu s-a făcut: a rămas pornit, dar neconectat; proveniența, 2026-12-30), verificarea adresei `192.168.20.x` și a lipsei internetului (§5.3 din proveniență).
6. **După inferență: demascarea [A, 2026-12-09].** Abia după ce ultimul răspuns a fost copiat și verificat (hash-urile din proveniență), Pi revine la starea normală. Se demaschează exact unitățile mascate la pasul 2, nimic în plus:
   - swap-ul zram: `systemd-zram-setup@zram0.service`, `dev-zram0.swap`, `rpi-zram-writeback.timer`, `rpi-zram-writeback.service`;
   - timerele: `apt-daily.timer`, `apt-daily-upgrade.timer`, `man-db.timer`, `fstrim.timer`, `e2scrub_all.timer`, `dpkg-db-backup.timer`;
   - `cron.service`.

   `logrotate.timer` și `systemd-tmpfiles-clean.timer` n-au fost mascate, deci nu se ating.
   ```bash
   U="systemd-zram-setup@zram0.service dev-zram0.swap rpi-zram-writeback.timer rpi-zram-writeback.service apt-daily.timer apt-daily-upgrade.timer man-db.timer fstrim.timer e2scrub_all.timer dpkg-db-backup.timer cron.service"
   sudo systemctl unmask $U && sudo systemctl daemon-reload && sudo reboot
   # după repornire:
   for u in $U logrotate.timer systemd-tmpfiles-clean.timer; do echo "$u $(systemctl is-enabled $u) $(systemctl is-active $u)"; done
   swapon --show; systemctl list-timers --all
   ```
   Metoda [P, 2026-12-09]: repornirea readuce și unitățile generate de zram, pe care `unmask` singur nu le pornește. Verificarea: `is-enabled` și `is-active` coincid pentru fiecare unitate cu starea de referință de la pasul 2, iar `swapon --show` arată din nou `zram0`. Ieșirile intră în proveniență, iar orice diferență se consemnează și se corectează.

---

## 10. Fișiere de proveniență

| Fișier | Conținut |
|---|---|
| `pi5-stare-20261112.txt`, `pi5-dupa-instalare.txt` | starea platformei înainte și după instalarea pachetelor de compilare |
| `pkg-manifest-pi5-20261112.txt` | manifestul pachetelor după instalare (1661, `f88a6efa…`) |
| `eeprom-*.txt`, `eeprom-update.log` | bootloader-ul înainte și după actualizare, configurația lui |
| `llama-cpp-commit.txt`, `cmake-configure.log`, `build.log`, `llama-cpp-binaries.sha256`, `llama-*-help.txt` | llama.cpp: versiunea, compilarea, executabilele, opțiunile |
| `pip-freeze-convert.txt`, `python-version.txt`, `convert-supported-models.txt` | mediul de conversie |
| `hf-revisions.txt`, `src-<model>.sha256` | modelele descărcate, cu revizia și amprentele surselor |
| `convert-<model>.log`, `quantize-<model>.log`, `gguf.sha256` | conversia, cuantizarea, amprentele GGUF |
| `fit-<model>.*` | testul de încadrare în memorie |
| `bench-<model>-fa.md`, `bench-<model>-pp.jsonl`, `bench-<model>-tg.jsonl`, `sampler-*.csv`, `server-<model>.log`, `determinism-<model>.txt`, `determinism-<model>-<i>.json`, `determinism-<model>-stare.txt` | măsurătorile și jurnalul de eșantionare |
| `server-<model>-<job>-<mod>.log` | jurnalul `llama-server` la rulările harness-ului (`pi_run.sh`); verificat de client să nu conțină textul răspunsurilor |
| `session-<dată>-<oră>.txt` | ieșirea scriptului de sesiune (§6) |
| `idle-fan-20261203-125.txt`, `load-fan-20261203-125.txt` | curba ventilatorului din §1: 10 minute în repaus și 5 minute de efort pe 4 nuclee, plus răcirea |
