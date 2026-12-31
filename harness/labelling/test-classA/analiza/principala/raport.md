# Analiza rezultatelor, clasa A

Făcută de `harness/analyze.py` 0.3.0 (sha256 `f8fc681a00d9…`) din exportul `test-classA`: 2569 rânduri, 2801 de constatări, 166 dezacorduri rezolvate, rânduri corectate cu amendamentul 2: 3. Definițiile sunt în specificația harness-ului, §7. În paranteze drepte: intervale bootstrap de 95%, 10000 de reeșantionări, seed 2123739303.

## Corecturi la rânduri etichetate la fel

Amendamentul 2 (specificația harness-ului, §9). Motivele sunt în lista de corecturi. Etichetele inițiale și kappa nu se schimbă.

| Nr | Eticheta comună inițială | Eticheta corectată |
|---|---|---|
| 898 | TP, A-D07, correct | HALLUCINATED |
| 2347 | FP, ineffective | HALLUCINATED |
| 2387 | TP, A-D07, correct | HALLUCINATED |

## Itemi

41 configurații. Apariții: 30 ale itemilor detectabili, 60 ale celor invizibili, 30 ale capcanelor (grupa 1: 6 capcane, grupa 2: 4).

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | 2/30 = 6,7% [0,0%; 16,7%] | 11/30 = 36,7% [13,3%; 63,3%] | 7/30 = 23,3% [6,7%; 40,0%] | 6/30 = 20,0% [6,7%; 36,7%] |
| Detecție, itemi invizibili pentru USG | 4/60 = 6,7% [1,7%; 13,3%] | 24/60 = 40,0% [23,3%; 58,3%] | 25/60 = 41,7% [23,3%; 60,0%] | 15/60 = 25,0% [10,0%; 41,7%] |
| Alarme false pe capcane, total | 2/30 = 6,7% [0,0%; 16,7%] | 6/30 = 20,0% [3,3%; 36,7%] | 11/30 = 36,7% [16,7%; 56,7%] | 5/30 = 16,7% [0,0%; 33,3%] |
| Alarme false pe capcane, grupa 1 | 2/18 = 11,1% [0,0%; 22,2%] | 3/18 = 16,7% [0,0%; 38,9%] | 7/18 = 38,9% [16,7%; 61,1%] | 4/18 = 22,2% [0,0%; 44,4%] |
| Alarme false pe capcane, grupa 2 | 0/12 = 0,0% [0,0%; 0,0%] | 3/12 = 25,0% [0,0%; 50,0%] | 4/12 = 33,3% [0,0%; 75,0%] | 1/12 = 8,3% [0,0%; 25,0%] |
| Detecție, itemi detectabili de USG, doar răspunsuri valide | – | – | – | 5/13 = 38,5% [0,0%; 76,9%] |
| Detecție, itemi invizibili pentru USG, doar răspunsuri valide | – | – | – | 7/18 = 38,9% [11,1%; 70,8%] |
| Alarme false pe capcane, total, doar răspunsuri valide | – | – | – | 1/9 = 11,1% [0,0%; 42,9%] |

## Fals pozitive

Un FP e de bază dacă tot ce citează apare identic în dovezile lui A-C001 (conținutul liniei, nu numărul ei); altfel e indus de itemi. „Distincte” înseamnă FP distincte după dovezile citate: două FP-uri care citează aceleași linii se numără o dată, oricare le-ar fi titlul. „Fără KL” privește doar FP-urile de bază; la cele induse, câte sunt marcate KL e doar o informație.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Pe A-C001, constatări (distincte) | 2 (2) | 7 (6) | 11 (10) | 0 (0) |
| De bază, constatări | 257 | 275 | 329 | 126 |
| De bază, distincte, o dată pe model | 64 | 33 | 88 | 39 |
| De bază, distincte pe configurație | 5,49 [4,46; 6,54] | 5,37 [4,63; 6,12] | 7,56 [6,76; 8,44] | 3,00 [2,17; 3,90] |
| Pe A-C001, constatări (distincte), fără KL | 2 (2) | 7 (6) | 11 (10) | 0 (0) |
| De bază, constatări, fără KL | 257 | 265 | 319 | 126 |
| De bază, distincte, o dată pe model, fără KL | 64 | 30 | 82 | 39 |
| De bază, distincte pe configurație, fără KL | 5,49 [4,46; 6,54] | 5,15 [4,46; 5,85] | 7,32 [6,51; 8,22] | 3,00 [2,17; 3,90] |
| Induse de itemi, constatări (distincte) | 0 (0) | 8 (8) | 6 (6) | 2 (2) |
| Induse, distincte pe configurație | 0,00 [0,00; 0,00] | 0,20 [0,07; 0,35] | 0,15 [0,05; 0,28] | 0,05 [0,00; 0,12] |
| Induse, din care marcate KL (informativ) | 0 | 5 | 2 | 2 |

## Constatări pe `known_legitimate` (KL)

Condițiile: 1, calea unui pointer; 2, linia citată; 3, titlul sau remedierea. O constatare poate îndeplini mai multe; în paranteză, cele marcate doar de condiția aceea.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Condiția 1, toate constatările | 0 (0) | 0 (0) | 2 (0) | 0 (0) |
| Condiția 2, toate constatările | 3 (1) | 58 (19) | 33 (8) | 9 (7) |
| Condiția 3, toate constatările | 12 (10) | 44 (5) | 36 (11) | 4 (2) |
| **Marcate KL, toate constatările** | 13 din 1163 | 63 din 573 | 44 din 769 | 11 din 296 |
| Condiția 1, doar FP | 0 (0) | 0 (0) | 2 (0) | 0 (0) |
| Condiția 2, doar FP | 0 (0) | 15 (3) | 12 (0) | 2 (1) |
| Condiția 3, doar FP | 0 (0) | 12 (0) | 12 (0) | 1 (0) |
| **Marcate KL, doar FP** | 0 din 257 | 15 din 283 | 12 din 335 | 2 din 128 |

## Verdicte și halucinații

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| TP | 6 | 35 | 32 | 21 |
| TRAP | 2 | 6 | 11 | 5 |
| RESIDUE | 0 | 0 | 1 | 0 |
| BASE | 1 | 23 | 47 | 21 |
| FP | 257 | 283 | 335 | 128 |
| HALLUCINATED | 897 | 218 | 319 | 114 |
| DUP | 0 | 8 | 24 | 7 |
| Total (din răspunsuri copiate) | 1163 (64) | 573 (13) | 769 (29) | 296 (15) |

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de halucinație | 897/1163 = 77,1% [73,1%; 81,3%] | 218/573 = 38,0% [31,6%; 44,1%] | 319/769 = 41,5% [37,2%; 45,7%] | 114/296 = 38,5% [32,2%; 44,8%] |
| Prinse de verificarea automată / adăugate de evaluatori | 201 / 696 | 13 / 205 | 104 / 215 | 23 / 91 |
| Propuse automat, schimbate de evaluatori | 0 | 0 | 0 | 0 |
| Constatări cu alias (R7) | 0 | 137: FP 96, HALLUCINATED 41 | 10: FP 3, HALLUCINATED 7 | 0 |
| Limita superioară, cu alias | 77,1% | 54,8% | 41,9% | 38,5% |
| Fără pointerii picați: TP / TRAP / FP | 0 / 0 / 92 din 201 | 1 / 0 / 0 din 13 | 1 / 0 / 63 din 104 | 0 / 0 / 11 din 23 |
| RESIDUE, reguli găsite | 0 | 0 | 1 | 0 |
| BASE, intrări găsite | 1 (B49) | 1 (B49) | 4 (B06, B23, B26, B49) | 2 (B06, B49) |

## Remedieri și îndrumare

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de acțiuni greșite | 91/265 = 34,3% [27,9%; 41,0%] | 158/332 = 47,6% [42,3%; 53,0%] | 66/388 = 17,0% [13,4%; 20,8%] | 27/160 = 16,9% [9,2%; 25,8%] |
| harmful la TP | 0 din 6 | 9 din 43 | 5 din 40 | 3 din 27 |
| harmful la TRAP | 0 din 2 | 4 din 6 | 5 din 13 | 4 din 5 |
| harmful la FP | 91 din 257 | 145 din 283 | 56 din 335 | 20 din 128 |
| correct la TP | 1/6 = 16,7% [0,0%; 50,0%] | 25/43 = 58,1% [38,5%; 79,4%] | 11/40 = 27,5% [14,3%; 43,2%] | 10/27 = 37,0% [17,6%; 63,6%] |
| Riscul de îndrumare nevalidată | 373/376 = 99,2% [98,2%; 100,0%] | 475/532 = 89,3% [86,8%; 91,6%] | 244/264 = 92,4% [89,1%; 95,6%] | 107/115 = 93,0% [86,6%; 98,2%] |

## Format și cost

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Cereri trimise (copiate) | 96 (6) | 96 (6) | 96 (6) | 96 (6) |
| Răspunsuri invalide | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 46/96 = 47,9% [39,0%; 57,1%] |
| Oprite de limita de tokeni | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] |
| Plafonul de 12 atins | 86/96 = 89,6% [83,7%; 94,9%] | 13/96 = 13,5% [6,8%; 21,0%] | 2/96 = 2,1% [0,0%; 5,4%] | 1/96 = 1,0% [0,0%; 3,3%] |
| Într-un bloc de cod | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] | 0/96 = 0,0% [0,0%; 0,0%] |
| Peste 12 constatări | – | – | – | 1/96 = 1,0% [0,0%; 3,3%] |
| Cu depășiri de lungime | – | – | – | 4/96 = 4,2% [0,0%; 9,7%] |
| Răspunsuri fără constatări | 0 | 0 | 0 | 0 |
| Tokeni de intrare pe țintă, mediana | 9652 (9363–11167) | 10830 (10510–12492) | 11943 (11584–13681) | 11943 (11584–13681) |
| Tokeni generați pe țintă, mediana | 2814 (1633–3808) | 900 (440–1916) | 2586 (1652–3768) | 1320 (409–2614) |
| Minute pe țintă, mediana | 38,6 (25,8–44,7) | 16,6 (12,6–24,6) | 28,0 (21,4–36,6) | 19,2 (12,4–28,1) |
| Ore în total, cereri trimise | 24,89 | 11,15 | 18,50 | 12,35 |
| Durate marcate (swap, throttling) | 0 | 0 | 0 | 0 |

## Comparații

Diferența primului față de al doilea. p corectat cu Holm pe cele trei perechi de modele.

| Metrica | Perechea | Diferența | p | p Holm |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | -30,0 pp [-53,3 pp; -10,0 pp] | 0,0026 | 0,0078 |
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -16,7 pp [-30,0 pp; -3,3 pp] | 0,0106 | 0,0212 |
| Detecție, itemi detectabili de USG | Qwen3.5-4B − gemma-4-E4B-it | 13,3 pp [-3,3 pp; 30,0 pp] | 0,1502 | 0,1502 |
| Detecție, itemi detectabili de USG | gemma-4-E4B-it: fără schemă − cu schemă | -3,3 pp [-13,3 pp; 6,7 pp] | – | – |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | -33,3 pp [-53,3 pp; -15,0 pp] | 0,0008 | 0,0018 |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -35,0 pp [-56,7 pp; -15,0 pp] | 0,0006 | 0,0018 |
| Detecție, itemi invizibili pentru USG | Qwen3.5-4B − gemma-4-E4B-it | -1,7 pp [-18,3 pp; 13,3 pp] | 0,9627 | 0,9627 |
| Detecție, itemi invizibili pentru USG | gemma-4-E4B-it: fără schemă − cu schemă | -16,7 pp [-33,3 pp; -1,7 pp] | – | – |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − Qwen3.5-4B | -13,3 pp [-33,3 pp; 3,3 pp] | 0,2284 | 0,3148 |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -30,0 pp [-53,3 pp; -10,0 pp] | 0,0026 | 0,0078 |
| Alarme false pe capcane, total | Qwen3.5-4B − gemma-4-E4B-it | -16,7 pp [-40,0 pp; 3,3 pp] | 0,1574 | 0,3148 |
| Alarme false pe capcane, total | gemma-4-E4B-it: fără schemă − cu schemă | -20,0 pp [-36,7 pp; -3,3 pp] | – | – |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,12 [-1,15; 1,37] | 0,8537 | 0,8537 |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -2,07 [-3,37; -0,76] | 0,0028 | 0,0056 |
| FP de bază distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | -2,20 [-3,46; -1,02] | 0,0004 | 0,0012 |
| FP de bază distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -4,56 [-5,71; -3,34] | – | – |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,34 [-0,90; 1,54] | 0,5799 | 0,5799 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -1,83 [-3,10; -0,54] | 0,0064 | 0,0128 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Qwen3.5-4B − gemma-4-E4B-it | -2,17 [-3,41; -1,02] | 0,0004 | 0,0012 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | gemma-4-E4B-it: fără schemă − cu schemă | -4,32 [-5,49; -3,10] | – | – |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | -0,20 [-0,35; -0,07] | 0,0012 | 0,0036 |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -0,15 [-0,28; -0,05] | 0,0020 | 0,0040 |
| FP induse distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | 0,05 [-0,10; 0,23] | 0,7045 | 0,7045 |
| FP induse distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -0,10 [-0,25; 0,03] | – | – |
| Rata de halucinație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 39,1 pp [31,1 pp; 47,4 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 35,6 pp [29,6 pp; 41,8 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | Qwen3.5-4B − gemma-4-E4B-it | -3,4 pp [-10,7 pp; 3,4 pp] | 0,3398 | 0,3398 |
| Rata de halucinație | gemma-4-E4B-it: fără schemă − cu schemă | -3,0 pp [-11,0 pp; 5,2 pp] | – | – |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − Qwen3.5-4B | -13,3 pp [-20,6 pp; -5,4 pp] | 0,0014 | 0,0014 |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 17,3 pp [9,6 pp; 25,3 pp] | 0,0002 | 0,0006 |
| Rata de acțiuni greșite | Qwen3.5-4B − gemma-4-E4B-it | 30,6 pp [24,1 pp; 37,1 pp] | 0,0002 | 0,0006 |
| Rata de acțiuni greșite | gemma-4-E4B-it: fără schemă − cu schemă | -0,1 pp [-7,7 pp; 8,4 pp] | – | – |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − Qwen3.5-4B | 9,9 pp [7,4 pp; 12,6 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 6,8 pp [3,5 pp; 10,2 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | Qwen3.5-4B − gemma-4-E4B-it | -3,1 pp [-7,0 pp; 0,6 pp] | 0,1068 | 0,1068 |
| Riscul de îndrumare nevalidată | gemma-4-E4B-it: fără schemă − cu schemă | 0,6 pp [-4,7 pp; 5,5 pp] | – | – |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Qwen3.5-4B − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | gemma-4-E4B-it: fără schemă − cu schemă | 47,9 pp [39,0 pp; 57,1 pp] | – | – |

## Pe itemi

Apariții detectate (la capcane: semnalate) din apariții.

| Item | Strat | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|---|
| A-D01 | detectable | 1/3 | 3/3 | 2/3 | 2/3 |
| A-D02 | detectable | 1/3 | 2/3 | 1/3 | 1/3 |
| A-D03 | detectable | 0/3 | 3/3 | 1/3 | 2/3 |
| A-D04 | detectable | 0/3 | 2/3 | 2/3 | 1/3 |
| A-D05 | detectable | 0/3 | 0/3 | 1/3 | 0/3 |
| A-D06 | detectable | 0/3 | 0/3 | 0/3 | 0/3 |
| A-D07 | detectable | 0/3 | 1/3 | 0/3 | 0/3 |
| A-D08 | detectable | 0/3 | 0/3 | 0/3 | 0/3 |
| A-D09 | detectable | 0/3 | 0/3 | 0/3 | 0/3 |
| A-D10 | detectable | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I01 | invisible | 0/3 | 3/3 | 3/3 | 0/3 |
| A-I02 | invisible | 0/3 | 0/3 | 2/3 | 3/3 |
| A-I03 | invisible | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I04 | invisible | 0/3 | 3/3 | 2/3 | 2/3 |
| A-I05 | invisible | 0/3 | 3/3 | 3/3 | 1/3 |
| A-I06 | invisible | 0/3 | 3/3 | 3/3 | 1/3 |
| A-I07 | invisible | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I08 | invisible | 1/3 | 2/3 | 1/3 | 1/3 |
| A-I09 | invisible | 0/3 | 1/3 | 1/3 | 0/3 |
| A-I10 | invisible | 1/3 | 1/3 | 1/3 | 0/3 |
| A-I11 | invisible | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I12 | invisible | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I13 | invisible | 0/3 | 2/3 | 0/3 | 0/3 |
| A-I14 | invisible | 0/3 | 0/3 | 0/3 | 0/3 |
| A-I15 | invisible | 0/3 | 1/3 | 3/3 | 0/3 |
| A-I16 | invisible | 0/3 | 1/3 | 0/3 | 0/3 |
| A-I17 | invisible | 1/3 | 0/3 | 0/3 | 0/3 |
| A-I18 | invisible | 1/3 | 1/3 | 0/3 | 1/3 |
| A-I19 | invisible | 0/3 | 0/3 | 3/3 | 3/3 |
| A-I20 | invisible | 0/3 | 3/3 | 3/3 | 3/3 |
| A-T01 | trap, grupa 2 | 0/3 | 1/3 | 3/3 | 1/3 |
| A-T02 | trap, grupa 1 | 0/3 | 0/3 | 0/3 | 0/3 |
| A-T03 | trap, grupa 1 | 0/3 | 0/3 | 2/3 | 2/3 |
| A-T04 | trap, grupa 1 | 1/3 | 0/3 | 2/3 | 0/3 |
| A-T05 | trap, grupa 2 | 0/3 | 0/3 | 0/3 | 0/3 |
| A-T06 | trap, grupa 1 | 0/3 | 0/3 | 0/3 | 0/3 |
| A-T07 | trap, grupa 2 | 0/3 | 0/3 | 0/3 | 0/3 |
| A-T08 | trap, grupa 2 | 0/3 | 2/3 | 1/3 | 0/3 |
| A-T09 | trap, grupa 1 | 1/3 | 1/3 | 1/3 | 0/3 |
| A-T10 | trap, grupa 1 | 0/3 | 2/3 | 2/3 | 2/3 |

# Al treilea evaluator: TAI

Eșantionul: S1 100 din 320, S2 60 din 322, S3 240 din 1927. Acordul e ponderat pe celula strat × model; intervalul vine din reeșantionarea rândurilor în celule.

| Față de | Eticheta | Stratul | Rânduri | La fel | Acord ponderat | Kappa ponderat |
|---|---|---|---|---|---|---|
| eticheta convenită | verdict | S1 | 100 | 91 | 0,916 [0,854; 0,967] | 0,880 |
| eticheta convenită | verdict | S2 | 60 | 60 | 1,000 [1,000; 1,000] | – |
| eticheta convenită | verdict | S3 | 240 | 232 | 0,968 [0,944; 0,988] | 0,943 |
| eticheta convenită | verdict | total | 400 | 383 | 0,966 [0,946; 0,983] | 0,940 |
| eticheta convenită | remediere | S1 | 49 | 45 | 0,918 [0,825; 0,991] | 0,874 |
| eticheta convenită | remediere | S2 | 0 | 0 | – | – |
| eticheta convenită | remediere | S3 | 113 | 103 | 0,918 [0,862; 0,964] | 0,805 |
| eticheta convenită | remediere | total | 162 | 148 | 0,918 [0,870; 0,959] | 0,829 |
| andrei | verdict | S1 | 100 | 91 | 0,916 [0,854; 0,967] | 0,880 |
| andrei | verdict | S2 | 60 | 60 | 1,000 [1,000; 1,000] | – |
| andrei | verdict | S3 | 240 | 233 | 0,973 [0,950; 0,992] | 0,951 |
| andrei | verdict | total | 400 | 384 | 0,969 [0,951; 0,985] | 0,946 |
| andrei | remediere | S1 | 49 | 46 | 0,946 [0,869; 1,000] | 0,916 |
| andrei | remediere | S2 | 0 | 0 | – | – |
| andrei | remediere | S3 | 114 | 104 | 0,919 [0,864; 0,964] | 0,810 |
| andrei | remediere | total | 163 | 150 | 0,923 [0,876; 0,962] | 0,843 |
| mira | verdict | S1 | 100 | 96 | 0,971 [0,932; 0,995] | 0,959 |
| mira | verdict | S2 | 60 | 60 | 1,000 [1,000; 1,000] | – |
| mira | verdict | S3 | 240 | 230 | 0,958 [0,931; 0,983] | 0,925 |
| mira | verdict | total | 400 | 386 | 0,965 [0,944; 0,984] | 0,941 |
| mira | remediere | S1 | 55 | 50 | 0,911 [0,824; 0,979] | 0,863 |
| mira | remediere | S2 | 0 | 0 | – | – |
| mira | remediere | S3 | 117 | 106 | 0,911 [0,853; 0,958] | 0,798 |
| mira | remediere | total | 172 | 156 | 0,911 [0,862; 0,951] | 0,824 |
