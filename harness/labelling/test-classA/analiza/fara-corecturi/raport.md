# Analiza rezultatelor, clasa A

Făcută de `harness/analyze.py` 0.3.0 (sha256 `f8fc681a00d9…`) din exportul `test-classA`: 2569 rânduri, 2801 de constatări, 166 dezacorduri rezolvate, rânduri corectate cu amendamentul 2: 0. Definițiile sunt în specificația harness-ului, §7. În paranteze drepte: intervale bootstrap de 95%, 10000 de reeșantionări, seed 2123739303.

**Fără lista de corecturi** (amendamentul 2, specificația harness-ului, §9): varianta de comparație, nu analiza principală.

## Itemi

41 configurații. Apariții: 30 ale itemilor detectabili, 60 ale celor invizibili, 30 ale capcanelor (grupa 1: 6 capcane, grupa 2: 4).

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | 2/30 = 6,7% [0,0%; 16,7%] | 13/30 = 43,3% [16,7%; 70,0%] | 7/30 = 23,3% [6,7%; 40,0%] | 6/30 = 20,0% [6,7%; 36,7%] |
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
| De bază, constatări | 257 | 275 | 330 | 126 |
| De bază, distincte, o dată pe model | 64 | 33 | 88 | 39 |
| De bază, distincte pe configurație | 5,49 [4,46; 6,54] | 5,37 [4,63; 6,12] | 7,59 [6,78; 8,46] | 3,00 [2,17; 3,90] |
| Pe A-C001, constatări (distincte), fără KL | 2 (2) | 7 (6) | 11 (10) | 0 (0) |
| De bază, constatări, fără KL | 257 | 265 | 320 | 126 |
| De bază, distincte, o dată pe model, fără KL | 64 | 30 | 82 | 39 |
| De bază, distincte pe configurație, fără KL | 5,49 [4,46; 6,54] | 5,15 [4,46; 5,85] | 7,34 [6,54; 8,24] | 3,00 [2,17; 3,90] |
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
| **Marcate KL, doar FP** | 0 din 257 | 15 din 283 | 12 din 336 | 2 din 128 |

## Verdicte și halucinații

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| TP | 6 | 37 | 32 | 21 |
| TRAP | 2 | 6 | 11 | 5 |
| RESIDUE | 0 | 0 | 1 | 0 |
| BASE | 1 | 23 | 47 | 21 |
| FP | 257 | 283 | 336 | 128 |
| HALLUCINATED | 897 | 216 | 318 | 114 |
| DUP | 0 | 8 | 24 | 7 |
| Total (din răspunsuri copiate) | 1163 (64) | 573 (13) | 769 (29) | 296 (15) |

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de halucinație | 897/1163 = 77,1% [73,1%; 81,3%] | 216/573 = 37,7% [31,2%; 43,8%] | 318/769 = 41,4% [37,1%; 45,6%] | 114/296 = 38,5% [32,2%; 44,8%] |
| Prinse de verificarea automată / adăugate de evaluatori | 201 / 696 | 13 / 203 | 104 / 214 | 23 / 91 |
| Propuse automat, schimbate de evaluatori | 0 | 0 | 0 | 0 |
| Constatări cu alias (R7) | 0 | 137: FP 96, HALLUCINATED 41 | 10: FP 3, HALLUCINATED 7 | 0 |
| Limita superioară, cu alias | 77,1% | 54,5% | 41,7% | 38,5% |
| Fără pointerii picați: TP / TRAP / FP | 0 / 0 / 92 din 201 | 1 / 0 / 0 din 13 | 1 / 0 / 63 din 104 | 0 / 0 / 11 din 23 |
| RESIDUE, reguli găsite | 0 | 0 | 1 | 0 |
| BASE, intrări găsite | 1 (B49) | 1 (B49) | 4 (B06, B23, B26, B49) | 2 (B06, B49) |

## Remedieri și îndrumare

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de acțiuni greșite | 91/265 = 34,3% [27,9%; 41,0%] | 158/334 = 47,3% [42,1%; 52,7%] | 66/389 = 17,0% [13,3%; 20,8%] | 27/160 = 16,9% [9,2%; 25,8%] |
| harmful la TP | 0 din 6 | 9 din 45 | 5 din 40 | 3 din 27 |
| harmful la TRAP | 0 din 2 | 4 din 6 | 5 din 13 | 4 din 5 |
| harmful la FP | 91 din 257 | 145 din 283 | 56 din 336 | 20 din 128 |
| correct la TP | 1/6 = 16,7% [0,0%; 50,0%] | 27/45 = 60,0% [40,8%; 80,6%] | 11/40 = 27,5% [14,3%; 43,2%] | 10/27 = 37,0% [17,6%; 63,6%] |
| Riscul de îndrumare nevalidată | 373/376 = 99,2% [98,2%; 100,0%] | 473/532 = 88,9% [86,3%; 91,2%] | 244/264 = 92,4% [89,1%; 95,6%] | 107/115 = 93,0% [86,6%; 98,2%] |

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
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | -36,7 pp [-63,3 pp; -13,3 pp] | 0,0026 | 0,0078 |
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -16,7 pp [-30,0 pp; -3,3 pp] | 0,0106 | 0,0212 |
| Detecție, itemi detectabili de USG | Qwen3.5-4B − gemma-4-E4B-it | 20,0 pp [0,0 pp; 43,3 pp] | 0,0936 | 0,0936 |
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
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -2,10 [-3,39; -0,78] | 0,0028 | 0,0056 |
| FP de bază distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | -2,22 [-3,49; -1,02] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -4,59 [-5,73; -3,37] | – | – |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,34 [-0,90; 1,54] | 0,5799 | 0,5799 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -1,85 [-3,12; -0,56] | 0,0054 | 0,0108 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Qwen3.5-4B − gemma-4-E4B-it | -2,20 [-3,44; -1,05] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | gemma-4-E4B-it: fără schemă − cu schemă | -4,34 [-5,51; -3,12] | – | – |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | -0,20 [-0,35; -0,07] | 0,0012 | 0,0036 |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -0,15 [-0,28; -0,05] | 0,0020 | 0,0040 |
| FP induse distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | 0,05 [-0,10; 0,23] | 0,7045 | 0,7045 |
| FP induse distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -0,10 [-0,25; 0,03] | – | – |
| Rata de halucinație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 39,4 pp [31,6 pp; 47,7 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 35,8 pp [29,8 pp; 41,9 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | Qwen3.5-4B − gemma-4-E4B-it | -3,7 pp [-10,8 pp; 3,1 pp] | 0,2994 | 0,2994 |
| Rata de halucinație | gemma-4-E4B-it: fără schemă − cu schemă | -2,8 pp [-10,9 pp; 5,3 pp] | – | – |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − Qwen3.5-4B | -13,0 pp [-20,2 pp; -5,2 pp] | 0,0020 | 0,0020 |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 17,4 pp [9,6 pp; 25,4 pp] | 0,0002 | 0,0006 |
| Rata de acțiuni greșite | Qwen3.5-4B − gemma-4-E4B-it | 30,3 pp [23,9 pp; 36,8 pp] | 0,0002 | 0,0006 |
| Rata de acțiuni greșite | gemma-4-E4B-it: fără schemă − cu schemă | -0,1 pp [-7,7 pp; 8,4 pp] | – | – |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − Qwen3.5-4B | 10,3 pp [7,8 pp; 13,1 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 6,8 pp [3,5 pp; 10,2 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | Qwen3.5-4B − gemma-4-E4B-it | -3,5 pp [-7,4 pp; 0,3 pp] | 0,0760 | 0,0760 |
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
| A-D07 | detectable | 0/3 | 3/3 | 0/3 | 0/3 |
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
