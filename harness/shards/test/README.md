# Shard-urile de test

Shard-urile pe care rulează inferența de test (specificația harness-ului, §3 și §9, pasul 3). Au fost generate o singură dată, pe 2026-12-15, la cererea coordonatoarei, din pachetele colectate și acceptate (`ansible/runs/<config>/bundle.txt`, lista `ansible/runs/test-bundles.sha256`), și se îngheață la a doua înghețare.

- **Configurațiile:** A-C001 și A-TC01…A-TC40. Câte un director pentru fiecare, cu `shard-NN.txt` și `shards.json`, scrise de `shard.py split`.
- **Lista înghețată:** `SHARDS.sha256` cuprinde sha256 al fiecărui shard și al fiecărui `shards.json` (143 de fișiere). Verificare: `sha256sum -c SHARDS.sha256`.
- **Cum au fost generate:** `harness/shard.py` 1.0.0, regula `harness/shard_rule.yaml` (`cd86e3f7…`, plafonul 5.400), fără override de plafon, Python 3.10.12, biblioteca `tokenizers` 0.23.3. Fișierele de tokenizare sunt cele fixate în regulă (Llama-3.2-3B-Instruct `79e3e522…`, Qwen3.5-4B `5f9e4d49…`, gemma-4-E4B-it `91d9cf86…`). Același mediu reproduce octet cu octet shard-urile și tokenii din `harness/jobs/dev-it2/shards` pentru A-DC01…A-DC03.
- **Verificări:** `shard.py split` rulează mai întâi verificarea dovezilor și nu scrie nimic dacă ea pică. A trecut la toate cele 41 de configurații: dovezile fiecărui item sunt într-un singur shard. Fiecare `shards.json` are sha256 al pachetului colectat.
- **Câte sunt:** 102 shard-uri, adică 21 de configurații cu câte 2 și 20 cu câte 3. Conținut unic au 96. Trei conținuturi se repetă, de fiecare dată pe aceeași poziție k/n:
  - `f8915dcc…`: A-C001, A-TC03, A-TC09 și A-TC24, shard-ul 2/2;
  - `a9be7814…`: A-TC20, A-TC32 și A-TC33, shard-ul 2/2;
  - `5d96aeac…`: A-TC26 și A-TC27, shard-ul 3/3.
- **Nu se regenerează.** O împărțire refăcută, de exemplu de `prepare_job.py` la construirea jobului de test, trebuie să dea exact aceste fișiere.
