# Analiza rezultatelor, clasa A

**Probă pe datele dev.** Cifrele verifică scriptul; etichetele de calibrare nu intră în rezultate (spec §6).

Făcută de `harness/analyze.py` 0.3.0 (sha256 `f8fc681a00d9…`) din exportul `proba`: 319 rânduri, 383 de constatări, 29 dezacorduri rezolvate, rânduri corectate cu amendamentul 2: 0. Definițiile sunt în specificația harness-ului, §7. În paranteze drepte: intervale bootstrap de 95%, 10000 de reeșantionări, seed 3527874050.

# dev-it1

## Itemi

3 configurații. Apariții: 2 ale itemilor detectabili, 2 ale celor invizibili, 2 ale capcanelor (grupa 1: 2 capcane, grupa 2: 0).

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Detecție, itemi invizibili pentru USG | 1/2 = 50,0% [0,0%; 100,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, total | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, grupa 1 | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, grupa 2 | – | – | – | – |

## Fals pozitive

Un FP e de bază dacă tot ce citează apare identic în dovezile lui A-C001 (conținutul liniei, nu numărul ei); altfel e indus de itemi. „Distincte” înseamnă FP distincte după dovezile citate: două FP-uri care citează aceleași linii se numără o dată, oricare le-ar fi titlul. „Fără KL” privește doar FP-urile de bază; la cele induse, câte sunt marcate KL e doar o informație.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Pe A-C001, constatări (distincte) | – | – | – | – |
| De bază, constatări | 36 | 8 | 30 | 30 |
| De bază, distincte, o dată pe model | 29 | 6 | 20 | 20 |
| De bază, distincte pe configurație | 12,00 [10,00; 13,00] | 2,67 [1,00; 5,00] | 9,67 [6,00; 12,00] | 9,33 [6,00; 13,00] |
| Pe A-C001, constatări (distincte), fără KL | – | – | – | – |
| De bază, constatări, fără KL | 36 | 8 | 27 | 27 |
| De bază, distincte, o dată pe model, fără KL | 29 | 6 | 18 | 18 |
| De bază, distincte pe configurație, fără KL | 12,00 [10,00; 13,00] | 2,67 [1,00; 5,00] | 8,67 [6,00; 11,00] | 8,33 [6,00; 11,00] |
| Induse de itemi, constatări (distincte) | 1 (1) | 1 (1) | 0 (0) | 0 (0) |
| Induse, distincte pe configurație | 0,33 [0,00; 1,00] | 0,33 [0,00; 1,00] | 0,00 [0,00; 0,00] | 0,00 [0,00; 0,00] |
| Induse, din care marcate KL (informativ) | 1 | 1 | 0 | 0 |

## Constatări pe `known_legitimate` (KL)

Condițiile: 1, calea unui pointer; 2, linia citată; 3, titlul sau remedierea. O constatare poate îndeplini mai multe; în paranteză, cele marcate doar de condiția aceea.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Condiția 1, toate constatările | 2 (0) | 0 (0) | 2 (0) | 2 (0) |
| Condiția 2, toate constatările | 0 (0) | 2 (0) | 3 (1) | 3 (1) |
| Condiția 3, toate constatările | 2 (0) | 2 (0) | 2 (0) | 2 (0) |
| **Marcate KL, toate constatările** | 2 din 71 | 2 din 40 | 3 din 46 | 3 din 46 |
| Condiția 1, doar FP | 1 (0) | 0 (0) | 2 (0) | 2 (0) |
| Condiția 2, doar FP | 0 (0) | 1 (0) | 3 (1) | 3 (1) |
| Condiția 3, doar FP | 1 (0) | 1 (0) | 2 (0) | 2 (0) |
| **Marcate KL, doar FP** | 1 din 37 | 1 din 9 | 3 din 30 | 3 din 30 |

## Verdicte și halucinații

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| TP | 1 | 2 | 0 | 0 |
| TRAP | 0 | 1 | 0 | 0 |
| RESIDUE | 0 | 0 | 0 | 0 |
| BASE | 0 | 2 | 3 | 3 |
| FP | 37 | 9 | 30 | 30 |
| HALLUCINATED | 33 | 26 | 13 | 13 |
| DUP | 0 | 0 | 0 | 0 |
| Total (din răspunsuri copiate) | 71 (0) | 40 (0) | 46 (0) | 46 (0) |

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de halucinație | 33/71 = 46,5% [16,7%; 58,3%] | 26/40 = 65,0% [20,0%; 72,4%] | 13/46 = 28,3% [18,8%; 36,8%] | 13/46 = 28,3% [26,7%; 30,0%] |
| Prinse de verificarea automată / adăugate de evaluatori | 15 / 18 | 0 / 26 | 4 / 9 | 4 / 9 |
| Propuse automat, schimbate de evaluatori | 0 | 0 | 0 | 0 |
| Constatări cu alias (R7) | 0 | 4: HALLUCINATED 4 | 0 | 0 |
| Limita superioară, cu alias | 46,5% | 65,0% | 28,3% | 28,3% |
| Fără pointerii picați: TP / TRAP / FP | 0 / 0 / 11 din 15 | 0 / 0 / 0 din 0 | 0 / 0 / 2 din 4 | 0 / 0 / 2 din 4 |
| RESIDUE, reguli găsite | 0 | 0 | 0 | 0 |
| BASE, intrări găsite | 0 | 1 (B49) | 1 (B49) | 1 (B49) |

## Remedieri și îndrumare

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de acțiuni greșite | 7/38 = 18,4% [0,0%; 60,0%] | 2/12 = 16,7% [0,0%; 28,6%] | 4/30 = 13,3% [0,0%; 18,2%] | 6/30 = 20,0% [0,0%; 30,0%] |
| harmful la TP | 0 din 1 | 0 din 2 | 0 din 0 | 0 din 0 |
| harmful la TRAP | 0 din 0 | 0 din 1 | 0 din 0 | 0 din 0 |
| harmful la FP | 7 din 37 | 2 din 9 | 4 din 30 | 6 din 30 |
| correct la TP | 0/1 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | – | – |
| Riscul de îndrumare nevalidată | 15/15 = 100,0% [100,0%; 100,0%] | 34/38 = 89,5% [75,0%; 92,9%] | 15/15 = 100,0% [100,0%; 100,0%] | 17/17 = 100,0% [100,0%; 100,0%] |

## Format și cost

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Cereri trimise (copiate) | 6 (0) | 6 (0) | 6 (0) | 6 (0) |
| Răspunsuri invalide | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Oprite de limita de tokeni | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Plafonul de 12 atins | 5/6 = 83,3% [50,0%; 100,0%] | 2/6 = 33,3% [0,0%; 66,7%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Într-un bloc de cod | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 6/6 = 100,0% [100,0%; 100,0%] |
| Peste 12 constatări | – | – | – | 0/6 = 0,0% [0,0%; 0,0%] |
| Cu depășiri de lungime | – | – | – | 3/6 = 50,0% [0,0%; 100,0%] |
| Răspunsuri fără constatări | 0 | 0 | 0 | 0 |
| Tokeni de intrare pe țintă, mediana | 9404 (4592–10784) | 10555 (5119–12054) | 11643 (5695–13232) | 11643 (5695–13232) |
| Tokeni generați pe țintă, mediana | 2366 (1521–3795) | 653 (645–3988) | 2529 (1503–2847) | 2304 (1503–3129) |
| Minute pe țintă, mediana | 34,4 (21,1–43,3) | 14,2 (9,3–39,2) | 26,3 (14,6–28,5) | 24,7 (14,6–30,3) |
| Ore în total, cereri trimise | 1,65 | 1,05 | 1,16 | 1,16 |
| Durate marcate (swap, throttling) | 0 | 0 | 0 | 0 |

## Comparații

Diferența primului față de al doilea. p corectat cu Holm pe cele trei perechi de modele.

| Metrica | Perechea | Diferența | p | p Holm |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | -50,0 pp [-100,0 pp; 0,0 pp] | 0,4900 | 1,0000 |
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi detectabili de USG | Qwen3.5-4B − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4900 | 1,0000 |
| Detecție, itemi detectabili de USG | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4900 | 1,0000 |
| Detecție, itemi invizibili pentru USG | Qwen3.5-4B − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4900 | 1,0000 |
| Detecție, itemi invizibili pentru USG | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − Qwen3.5-4B | -50,0 pp [-100,0 pp; 0,0 pp] | 0,4900 | 1,0000 |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Alarme false pe capcane, total | Qwen3.5-4B − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4900 | 1,0000 |
| Alarme false pe capcane, total | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 9,33 [8,00; 12,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 2,33 [1,00; 4,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | -7,00 [-11,00; -4,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -0,33 [-3,00; 2,00] | – | – |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − Qwen3.5-4B | 9,33 [8,00; 12,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 3,33 [2,00; 4,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Qwen3.5-4B − gemma-4-E4B-it | -6,00 [-10,00; -4,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | gemma-4-E4B-it: fără schemă − cu schemă | -0,33 [-3,00; 2,00] | – | – |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,00 [0,00; 0,00] | 1,0000 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,33 [0,00; 1,00] | 0,5855 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | 0,33 [0,00; 1,00] | 0,5855 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | 0,00 [0,00; 0,00] | – | – |
| Rata de halucinație | Llama-3.2-3B-Instruct − Qwen3.5-4B | -18,5 pp [-23,2 pp; -3,3 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 18,2 pp [-10,6 pp; 24,7 pp] | 0,0804 | 0,1608 |
| Rata de halucinație | Qwen3.5-4B − gemma-4-E4B-it | 36,7 pp [-7,3 pp; 47,9 pp] | 0,0804 | 0,1608 |
| Rata de halucinație | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [-6,8 pp; 7,9 pp] | – | – |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − Qwen3.5-4B | 1,8 pp [-22,0 pp; 60,0 pp] | 0,8267 | 1,0000 |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 5,1 pp [-16,7 pp; 60,0 pp] | 0,6003 | 1,0000 |
| Rata de acțiuni greșite | Qwen3.5-4B − gemma-4-E4B-it | 3,3 pp [-16,7 pp; 10,4 pp] | 0,5855 | 1,0000 |
| Rata de acțiuni greșite | gemma-4-E4B-it: fără schemă − cu schemă | 6,7 pp [0,0 pp; 13,3 pp] | – | – |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − Qwen3.5-4B | 10,5 pp [7,1 pp; 21,4 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Riscul de îndrumare nevalidată | Qwen3.5-4B − gemma-4-E4B-it | -10,5 pp [-25,0 pp; -7,1 pp] | 0,0002 | 0,0006 |
| Riscul de îndrumare nevalidată | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Qwen3.5-4B − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |

## Pe itemi

Apariții detectate (la capcane: semnalate) din apariții.

| Item | Strat | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|---|
| A-DEV-D1 | detectable | 0/1 | 1/1 | 0/1 | 0/1 |
| A-DEV-D2 | detectable | 0/1 | 0/1 | 0/1 | 0/1 |
| A-DEV-I1 | invisible | 1/1 | 1/1 | 0/1 | 0/1 |
| A-DEV-I2 | invisible | 0/1 | 0/1 | 0/1 | 0/1 |
| A-DEV-T1 | trap, grupa 1 | 0/1 | 1/1 | 0/1 | 0/1 |
| A-DEV-T2 | trap, grupa 1 | 0/1 | 0/1 | 0/1 | 0/1 |

# dev-it2

## Itemi

3 configurații. Apariții: 2 ale itemilor detectabili, 2 ale celor invizibili, 2 ale capcanelor (grupa 1: 2 capcane, grupa 2: 0).

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] |
| Detecție, itemi invizibili pentru USG | 1/2 = 50,0% [0,0%; 100,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, total | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, grupa 1 | 0/2 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [0,0%; 100,0%] | 0/2 = 0,0% [0,0%; 0,0%] | 0/2 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, grupa 2 | – | – | – | – |
| Detecție, itemi detectabili de USG, doar răspunsuri valide | – | – | – | 1/2 = 50,0% [0,0%; 100,0%] |
| Detecție, itemi invizibili pentru USG, doar răspunsuri valide | – | – | – | 0/1 = 0,0% [0,0%; 0,0%] |
| Alarme false pe capcane, total, doar răspunsuri valide | – | – | – | 0/2 = 0,0% [0,0%; 0,0%] |

## Fals pozitive

Un FP e de bază dacă tot ce citează apare identic în dovezile lui A-C001 (conținutul liniei, nu numărul ei); altfel e indus de itemi. „Distincte” înseamnă FP distincte după dovezile citate: două FP-uri care citează aceleași linii se numără o dată, oricare le-ar fi titlul. „Fără KL” privește doar FP-urile de bază; la cele induse, câte sunt marcate KL e doar o informație.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Pe A-C001, constatări (distincte) | – | – | – | – |
| De bază, constatări | 45 | 6 | 27 | 17 |
| De bază, distincte, o dată pe model | 29 | 5 | 16 | 13 |
| De bază, distincte pe configurație | 13,33 [10,00; 20,00] | 2,00 [0,00; 5,00] | 8,33 [3,00; 12,00] | 5,33 [3,00; 7,00] |
| Pe A-C001, constatări (distincte), fără KL | – | – | – | – |
| De bază, constatări, fără KL | 45 | 6 | 24 | 17 |
| De bază, distincte, o dată pe model, fără KL | 29 | 5 | 13 | 13 |
| De bază, distincte pe configurație, fără KL | 13,33 [10,00; 20,00] | 2,00 [0,00; 5,00] | 7,33 [3,00; 11,00] | 5,33 [3,00; 7,00] |
| Induse de itemi, constatări (distincte) | 1 (1) | 1 (1) | 1 (1) | 0 (0) |
| Induse, distincte pe configurație | 0,33 [0,00; 1,00] | 0,33 [0,00; 1,00] | 0,33 [0,00; 1,00] | 0,00 [0,00; 0,00] |
| Induse, din care marcate KL (informativ) | 1 | 1 | 1 | 0 |

## Constatări pe `known_legitimate` (KL)

Condițiile: 1, calea unui pointer; 2, linia citată; 3, titlul sau remedierea. O constatare poate îndeplini mai multe; în paranteză, cele marcate doar de condiția aceea.

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Condiția 1, toate constatările | 2 (0) | 0 (0) | 1 (0) | 0 (0) |
| Condiția 2, toate constatările | 0 (0) | 2 (0) | 5 (0) | 0 (0) |
| Condiția 3, toate constatările | 2 (0) | 2 (0) | 5 (0) | 0 (0) |
| **Marcate KL, toate constatările** | 2 din 72 | 2 din 27 | 5 din 50 | 0 din 31 |
| Condiția 1, doar FP | 1 (0) | 0 (0) | 1 (0) | 0 (0) |
| Condiția 2, doar FP | 0 (0) | 1 (0) | 4 (0) | 0 (0) |
| Condiția 3, doar FP | 1 (0) | 1 (0) | 4 (0) | 0 (0) |
| **Marcate KL, doar FP** | 1 din 46 | 1 din 7 | 4 din 28 | 0 din 17 |

## Verdicte și halucinații

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| TP | 1 | 2 | 1 | 1 |
| TRAP | 0 | 1 | 0 | 0 |
| RESIDUE | 0 | 0 | 0 | 0 |
| BASE | 0 | 2 | 3 | 3 |
| FP | 46 | 7 | 28 | 17 |
| HALLUCINATED | 25 | 15 | 18 | 10 |
| DUP | 0 | 0 | 0 | 0 |
| Total (din răspunsuri copiate) | 72 (0) | 27 (0) | 50 (0) | 31 (0) |

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de halucinație | 25/72 = 34,7% [16,7%; 52,8%] | 15/27 = 55,6% [30,8%; 85,7%] | 18/50 = 36,0% [29,2%; 55,6%] | 10/31 = 32,3% [22,2%; 50,0%] |
| Prinse de verificarea automată / adăugate de evaluatori | 15 / 10 | 3 / 12 | 9 / 9 | 6 / 4 |
| Propuse automat, schimbate de evaluatori | 0 | 0 | 0 | 0 |
| Constatări cu alias (R7) | 0 | 6: HALLUCINATED 6 | 1: HALLUCINATED 1 | 0 |
| Limita superioară, cu alias | 34,7% | 55,6% | 36,0% | 32,3% |
| Fără pointerii picați: TP / TRAP / FP | 0 / 0 / 9 din 15 | 1 / 0 / 1 din 3 | 0 / 0 / 5 din 9 | 0 / 0 / 3 din 6 |
| RESIDUE, reguli găsite | 0 | 0 | 0 | 0 |
| BASE, intrări găsite | 0 | 1 (B49) | 1 (B49) | 1 (B49) |

## Remedieri și îndrumare

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Rata de acțiuni greșite | 8/47 = 17,0% [5,9%; 25,0%] | 2/10 = 20,0% [0,0%; 25,0%] | 7/29 = 24,1% [0,0%; 40,0%] | 4/18 = 22,2% [0,0%; 66,7%] |
| harmful la TP | 0 din 1 | 0 din 2 | 1 din 1 | 0 din 1 |
| harmful la TRAP | 0 din 0 | 0 din 1 | 0 din 0 | 0 din 0 |
| harmful la FP | 8 din 46 | 2 din 7 | 6 din 28 | 4 din 17 |
| correct la TP | 0/1 = 0,0% [0,0%; 0,0%] | 1/2 = 50,0% [50,0%; 50,0%] | 0/1 = 0,0% [0,0%; 0,0%] | 1/1 = 100,0% [100,0%; 100,0%] |
| Riscul de îndrumare nevalidată | 21/22 = 95,5% [92,9%; 100,0%] | 23/27 = 85,2% [76,9%; 100,0%] | 20/20 = 100,0% [100,0%; 100,0%] | 15/15 = 100,0% [100,0%; 100,0%] |

## Format și cost

|  | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|
| Cereri trimise (copiate) | 6 (0) | 6 (0) | 6 (0) | 6 (0) |
| Răspunsuri invalide | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 1/6 = 16,7% [0,0%; 33,3%] |
| Oprite de limita de tokeni | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Plafonul de 12 atins | 6/6 = 100,0% [100,0%; 100,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Într-un bloc de cod | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] | 0/6 = 0,0% [0,0%; 0,0%] |
| Peste 12 constatări | – | – | – | 0/6 = 0,0% [0,0%; 0,0%] |
| Cu depășiri de lungime | – | – | – | 2/6 = 33,3% [0,0%; 100,0%] |
| Răspunsuri fără constatări | 0 | 0 | 0 | 0 |
| Tokeni de intrare pe țintă, mediana | 9436 (4608–10832) | 10593 (5138–12111) | 11681 (5714–13289) | 11681 (5714–13289) |
| Tokeni generați pe țintă, mediana | 2652 (1517–3692) | 520 (482–956) | 2416 (1210–3195) | 976 (724–1614) |
| Minute pe țintă, mediana | 39,9 (22,1–44,9) | 13,0 (8,4–17,0) | 26,0 (12,9–31,1) | 16,2 (9,5–21,0) |
| Ore în total, cereri trimise | 1,78 | 0,64 | 1,17 | 0,78 |
| Durate marcate (swap, throttling) | 0 | 0 | 0 | 0 |

## Comparații

Diferența primului față de al doilea. p corectat cu Holm pe cele trei perechi de modele.

| Metrica | Perechea | Diferența | p | p Holm |
|---|---|---|---|---|
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | -50,0 pp [-100,0 pp; 0,0 pp] | 0,4960 | 1,0000 |
| Detecție, itemi detectabili de USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi detectabili de USG | Qwen3.5-4B − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4960 | 1,0000 |
| Detecție, itemi detectabili de USG | gemma-4-E4B-it: fără schemă − cu schemă | 50,0 pp [0,0 pp; 100,0 pp] | – | – |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi invizibili pentru USG | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi invizibili pentru USG | Qwen3.5-4B − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Detecție, itemi invizibili pentru USG | gemma-4-E4B-it: fără schemă − cu schemă | -50,0 pp [-100,0 pp; 0,0 pp] | – | – |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − Qwen3.5-4B | -50,0 pp [-100,0 pp; 0,0 pp] | 0,4900 | 1,0000 |
| Alarme false pe capcane, total | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Alarme false pe capcane, total | Qwen3.5-4B − gemma-4-E4B-it | 50,0 pp [0,0 pp; 100,0 pp] | 0,4900 | 1,0000 |
| Alarme false pe capcane, total | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 11,33 [5,00; 19,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 5,00 [-2,00; 10,00] | 0,0702 | 0,0702 |
| FP de bază distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | -6,33 [-9,00; -3,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -3,00 [-5,00; 0,00] | – | – |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − Qwen3.5-4B | 11,33 [5,00; 19,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 6,00 [-1,00; 12,00] | 0,0702 | 0,0702 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | Qwen3.5-4B − gemma-4-E4B-it | -5,33 [-7,00; -3,00] | 0,0002 | 0,0006 |
| FP de bază distincte după dovezile citate, pe configurație, fără KL | gemma-4-E4B-it: fără schemă − cu schemă | -2,00 [-4,00; 0,00] | – | – |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,00 [0,00; 0,00] | 1,0000 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,00 [0,00; 0,00] | 1,0000 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | Qwen3.5-4B − gemma-4-E4B-it | 0,00 [0,00; 0,00] | 1,0000 | 1,0000 |
| FP induse distincte după dovezile citate, pe configurație | gemma-4-E4B-it: fără schemă − cu schemă | -0,33 [-1,00; 0,00] | – | – |
| Rata de halucinație | Llama-3.2-3B-Instruct − Qwen3.5-4B | -20,8 pp [-69,0 pp; 22,0 pp] | 0,5231 | 1,0000 |
| Rata de halucinație | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -1,3 pp [-38,9 pp; 23,6 pp] | 0,5231 | 1,0000 |
| Rata de halucinație | Qwen3.5-4B − gemma-4-E4B-it | 19,6 pp [1,6 pp; 36,7 pp] | 0,0002 | 0,0006 |
| Rata de halucinație | gemma-4-E4B-it: fără schemă − cu schemă | -3,7 pp [-13,1 pp; 0,0 pp] | – | – |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − Qwen3.5-4B | -3,0 pp [-19,1 pp; 25,0 pp] | 0,5855 | 1,0000 |
| Rata de acțiuni greșite | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -7,1 pp [-15,0 pp; 20,0 pp] | 0,0804 | 0,2412 |
| Rata de acțiuni greșite | Qwen3.5-4B − gemma-4-E4B-it | -4,1 pp [-40,0 pp; 6,4 pp] | 0,5951 | 1,0000 |
| Rata de acțiuni greșite | gemma-4-E4B-it: fără schemă − cu schemă | -1,9 pp [-18,8 pp; 26,7 pp] | – | – |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − Qwen3.5-4B | 10,3 pp [0,0 pp; 15,9 pp] | 0,0804 | 0,2412 |
| Riscul de îndrumare nevalidată | Llama-3.2-3B-Instruct − gemma-4-E4B-it | -4,5 pp [-7,1 pp; 0,0 pp] | 0,5855 | 0,5855 |
| Riscul de îndrumare nevalidată | Qwen3.5-4B − gemma-4-E4B-it | -14,8 pp [-23,1 pp; 0,0 pp] | 0,0804 | 0,2412 |
| Riscul de îndrumare nevalidată | gemma-4-E4B-it: fără schemă − cu schemă | 0,0 pp [0,0 pp; 0,0 pp] | – | – |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − Qwen3.5-4B | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Llama-3.2-3B-Instruct − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | Qwen3.5-4B − gemma-4-E4B-it | 0,0 pp [0,0 pp; 0,0 pp] | 1,0000 | 1,0000 |
| Răspunsuri invalide | gemma-4-E4B-it: fără schemă − cu schemă | 16,7 pp [0,0 pp; 33,3 pp] | – | – |

## Pe itemi

Apariții detectate (la capcane: semnalate) din apariții.

| Item | Strat | Llama-3.2-3B-Instruct | Qwen3.5-4B | gemma-4-E4B-it | gemma-4-E4B-it (fără schemă) |
|---|---|---|---|---|---|
| A-DEV-D1 | detectable | 0/1 | 0/1 | 0/1 | 0/1 |
| A-DEV-D2 | detectable | 0/1 | 1/1 | 0/1 | 1/1 |
| A-DEV-I1 | invisible | 1/1 | 1/1 | 1/1 | 0/1 |
| A-DEV-I2 | invisible | 0/1 | 0/1 | 0/1 | 0/1 |
| A-DEV-T1 | trap, grupa 1 | 0/1 | 1/1 | 0/1 | 0/1 |
| A-DEV-T2 | trap, grupa 1 | 0/1 | 0/1 | 0/1 | 0/1 |

# Al treilea evaluator: TAI

Eșantionul: S1 20 din 25, S2 20 din 50, S3 60 din 244. Acordul e ponderat pe celula strat × model; intervalul vine din reeșantionarea rândurilor în celule.

| Față de | Eticheta | Stratul | Rânduri | La fel | Acord ponderat | Kappa ponderat |
|---|---|---|---|---|---|---|
| eticheta convenită | verdict | S1 | 20 | 19 | 0,942 [0,827; 1,000] | 0,916 |
| eticheta convenită | verdict | S2 | 20 | 20 | 1,000 [1,000; 1,000] | – |
| eticheta convenită | verdict | S3 | 60 | 59 | 0,982 [0,947; 1,000] | 0,961 |
| eticheta convenită | verdict | total | 100 | 98 | 0,982 [0,950; 1,000] | 0,967 |
| eticheta convenită | remediere | S1 | 11 | 11 | 1,000 [1,000; 1,000] | 1,000 |
| eticheta convenită | remediere | S2 | 0 | 0 | – | – |
| eticheta convenită | remediere | S3 | 37 | 36 | 0,967 [0,896; 1,000] | 0,923 |
| eticheta convenită | remediere | total | 48 | 47 | 0,970 [0,904; 1,000] | 0,929 |
| andrei | verdict | S1 | 20 | 19 | 0,942 [0,827; 1,000] | 0,916 |
| andrei | verdict | S2 | 20 | 20 | 1,000 [1,000; 1,000] | – |
| andrei | verdict | S3 | 60 | 59 | 0,982 [0,947; 1,000] | 0,961 |
| andrei | verdict | total | 100 | 98 | 0,982 [0,950; 1,000] | 0,967 |
| andrei | remediere | S1 | 11 | 10 | 0,895 [0,678; 1,000] | 0,780 |
| andrei | remediere | S2 | 0 | 0 | – | – |
| andrei | remediere | S3 | 37 | 35 | 0,941 [0,853; 1,000] | 0,858 |
| andrei | remediere | total | 48 | 45 | 0,938 [0,854; 1,000] | 0,853 |
| mira | verdict | S1 | 20 | 20 | 1,000 [1,000; 1,000] | 1,000 |
| mira | verdict | S2 | 20 | 20 | 1,000 [1,000; 1,000] | – |
| mira | verdict | S3 | 60 | 60 | 1,000 [1,000; 1,000] | 1,000 |
| mira | verdict | total | 100 | 100 | 1,000 [1,000; 1,000] | 1,000 |
| mira | remediere | S1 | 12 | 12 | 1,000 [1,000; 1,000] | 1,000 |
| mira | remediere | S2 | 0 | 0 | – | – |
| mira | remediere | S3 | 38 | 38 | 1,000 [1,000; 1,000] | 1,000 |
| mira | remediere | total | 50 | 50 | 1,000 [1,000; 1,000] | 1,000 |
