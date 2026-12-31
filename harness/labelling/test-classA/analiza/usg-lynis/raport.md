# USG și Lynis pe apariții, clasa A

**Făcută după deschiderea cheii,** pe 2026-12-30, la cererea coordonatoarei, când rezultatele analizei erau cunoscute. Nu face parte din analiza preînregistrată (`../principala/raport.md`), nu schimbă nicio etichetă sau cifră din ea și se dă fără valori p. Calculată de `ansible/usg_lynis_per_occurrence.py` 1.0.0 (sha256 `38c236a869ac…`) din rapoartele USG și Lynis ale celor 40 de configurații de test. În paranteze drepte: intervale bootstrap de 95%, cu reeșantionarea din `analyze.py` 0.3.0, aceeași ca la modele: itemi, cu cele trei apariții, 10000 de reeșantionări, seed 2123739303 (`7e95b0a7`).

|  | USG | Lynis | Lynis, regula strictă |
|---|---|---|---|
| Detecție, itemi detectabili de USG | 30/30 = 100,0% [100,0%; 100,0%] | 12/30 = 40,0% [10,0%; 70,0%] | 3/30 = 10,0% [0,0%; 30,0%] |
| Detecție, itemi invizibili pentru USG | 0/60 = 0,0% [0,0%; 0,0%] | 6/60 = 10,0% [0,0%; 25,0%] | 6/60 = 10,0% [0,0%; 25,0%] |
| Alarme false pe capcane, total | 3/30 = 10,0% [0,0%; 30,0%] | 0/30 = 0,0% [0,0%; 0,0%] | 0/30 = 0,0% [0,0%; 0,0%] |

## Itemii raportați

Din 3 apariții ale fiecărui item. Itemii care lipsesc din tabel nu sunt raportați de niciuna dintre unelte.

| Item | Grupa | USG | Lynis | Lynis, regula strictă | Perechea nouă din Lynis |
|---|---|---|---|---|---|
| A-D01 | detectabil | 3 | 3 | 3 | `SSH-7408 PermitRootLogin` |
| A-D02 | detectabil | 3 | 0 | 0 | – |
| A-D03 | detectabil | 3 | 3 | 0 | `KRNL-6000 net.ipv4.conf.all.accept_redirects` |
| A-D04 | detectabil | 3 | 3 | 0 | `KRNL-6000 kernel.randomize_va_space` |
| A-D05 | detectabil | 3 | 0 | 0 | – |
| A-D06 | detectabil | 3 | 0 | 0 | – |
| A-D07 | detectabil | 3 | 3 | 0 | `KRNL-6000 kernel.yama.ptrace_scope` |
| A-D08 | detectabil | 3 | 0 | 0 | – |
| A-D09 | detectabil | 3 | 0 | 0 | – |
| A-D10 | detectabil | 3 | 0 | 0 | – |
| A-I05 | invizibil | 0 | 3 | 3 | `SSH-7408 GatewayPorts` |
| A-I20 | invizibil | 0 | 3 | 3 | `SSH-7408 StrictModes` |
| A-T09 | capcană | 3 | 0 | 0 | – |

Lynis dă 18 perechi noi față de A-C001, în 17 din cele 40 de configurații. Neatribuite unui item: 0. Apariții la care Lynis dă alt rezultat decât în pilot: 0 din 120.

## Cum se citesc cifrele

- **USG, 30/30 și 0/60:** țin de definiția grupelor, nu sunt o performanță măsurată. Un item e „detectabil” dacă USG raportează exact regulile așteptate și „invizibil” dacă USG nu raportează nicio regulă nouă (manifestul, `strata` și `acceptance`), iar o configurație care se abătea de la asta era respinsă.
- **Intervalele [100,0%; 100,0%] și [0,0%; 0,0%]:** apar când toți itemii grupei se comportă la fel, deci reeșantionarea lor nu poate da altceva. Nu înseamnă că nu există incertitudine.
- **Ce nu e în tabel:** se numără doar ce apare în plus față de sistemul curat, A-C001. Acolo Lynis dă deja 45 de avertismente și sugestii, iar USG are 6 reguli eșuate (reziduul). La modele, constatările de pe sistemul de bază se numără separat, în raportul principal.
- **Cum se stabilește o detecție:** la modele, prin eticheta evaluatorilor; la USG și la Lynis, printr-o regulă automată.
