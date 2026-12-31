# Export pentru etichetare: test-classA

- `test-classA.xlsx`: fișierul pe care îl etichetează fiecare evaluator, într-o copie proprie
  (`test-classA-<nume>.xlsx`). Instrucțiunile sunt în foaia „Citește-mă”.
- `key.sha256`: sha256 al cheii (`key.json`), apoi al cheii criptate (`key.json.gpg`). Pe durata etichetării, în repo a fost
  doar acest fișier: cheia a fost criptată cu `gpg --symmetric`, cu parola coordonatoarei, iar textul ei clar, șters.
- `key.json`, `key.json.gpg`: cheia și forma ei criptată, în repo din 2026-12-30, după ce evaluatorii au predat etichetele și
  coordonatoarea a deschis cheia (specificația harness-ului, §9). `sha256sum -c key.sha256` le verifică pe amândouă.

Acordul, după decriptare: `export_labels.py agree --key key.json --key-sha256 key.sha256 <copie A> <copie B>`.

## După predarea etichetelor (amendamentul 2, specificația harness-ului, §9)

- `test-classA-andrei.xlsx`, `test-classA-mira.xlsx`: copiile completate, cu etichetele inițiale. Nu se mai modifică.
- `dezacorduri-andrei-mira-convenit.xlsx`: cele 166 de dezacorduri, cu eticheta convenită și motivul. Făcut înainte de
  deschiderea cheii, din cele două copii și din export, cu aceeași funcție ca `agree`.
- `corecturi-andrei-mira.yaml`: corecturile la rânduri etichetate la fel, cu motivul fiecăreia.
- `varianta-world-writable.yaml`: varianta de sensibilitate, cu regula după care au fost alese rândurile. La cele 60 de rânduri
  de pe sistemul de bază, eticheta FP vine din regulă, nu de la un evaluator (specificația harness-ului, §9).
- `TAI/test-classA-TAI_Ticarat_Andrei.xlsx`: copia completată a lui TAI.

Ordinea:
1. fișierele de mai sus sunt în tag-ul `freeze3c-classA`, urcat înainte de deschiderea cheii;
2. coordonatoarea deschide cheia: `gpg --no-symkey-cache --output private/test-classA/key.json --decrypt harness/labelling/test-classA/key.json.gpg`;
3. acordul, pe etichetele inițiale: `agree --names andrei mira`, cu copiile în aceeași ordine. Scrie `agree-andrei-mira.json` și
   `dezacorduri-andrei-mira.xlsx`, cu coloanele convenite goale; fișierul `-convenit` rămâne neatins;
4. analiza, din tag, de trei ori, fiecare în alt director (`--out`), mereu cu `--agreed dezacorduri-andrei-mira-convenit.xlsx`:
   - principală: `--corrections corecturi-andrei-mira.yaml`;
   - fără corecturi: doar `--agreed`;
   - varianta: `--corrections corecturi-andrei-mira.yaml --variant varianta-world-writable.yaml`;
5. abia apoi, comparația cu TAI [A, 2026-12-30]: analiza principală încă o dată, cu
   `--third TAI/test-classA-TAI_Ticarat_Andrei.xlsx`. Restul cifrelor trebuie să rămână cele de la pasul 4.

## Rezultatele (2026-12-30)

- `agree-andrei-mira.json`, `dezacorduri-andrei-mira.xlsx`: acordul pe etichetele inițiale.
- `analiza/principala/`: analiza principală, cu comparația cu TAI (pasul 5). Din ea se trag concluziile.
- `analiza/fara-corecturi/`, `analiza/varianta-world-writable/`: cele două analize de sensibilitate.
- `analiza/exploratorie/`: observații făcute după deschiderea cheii, cu `harness/exploratory.py`; nu fac parte din analiza
  preînregistrată și se dau fără intervale și fără valori p (specificația harness-ului, §9).
- `analiza/usg-lynis/`: USG și Lynis pe aceleași apariții ca modelele, pentru Tabelul 11 și Figura 3 din articol, cu
  `ansible/usg_lynis_per_occurrence.py`. Tot după deschiderea cheii; are intervale, cu reeșantionarea din `analyze.py`, dar nu
  valori p (specificația harness-ului, §9).

## Refacerea rezultatelor dintr-o clonă

Cheia și răspunsurile modelelor (`harness/results/test-classA/`) sunt în repo, deci rezultatele se pot reface dintr-o clonă
completă, cu tot cu tag-uri. Trebuie Python 3 cu `openpyxl`, `PyYAML` și `jsonschema`. Din rădăcina clonei:

```bash
D=harness/labelling/test-classA; OUT=$(mktemp -d)
(cd $D && sha256sum -c key.sha256) && (cd harness/results && sha256sum -c --quiet test-classA.sha256)
KEY="--key $D/key.json --key-sha256 $D/key.sha256"
LAB="--labels $D/test-classA-andrei.xlsx $D/test-classA-mira.xlsx --names andrei mira --agreed $D/dezacorduri-andrei-mira-convenit.xlsx"
COR="--corrections $D/corecturi-andrei-mira.yaml"; VAR="--variant $D/varianta-world-writable.yaml"
TAI="--third $D/TAI/test-classA-TAI_Ticarat_Andrei.xlsx"
python3 harness/export_labels.py agree $KEY --names andrei mira --out $OUT $D/test-classA-andrei.xlsx $D/test-classA-mira.xlsx
python3 harness/analyze.py $KEY $LAB $COR $TAI --out $OUT/principala
python3 harness/analyze.py $KEY $LAB --out $OUT/fara-corecturi
python3 harness/analyze.py $KEY $LAB $COR $VAR --out $OUT/varianta-world-writable
python3 harness/exploratory.py $KEY $LAB $COR $VAR $TAI --out $OUT/exploratorie
(cd ansible && python3 usg_lynis_per_occurrence.py --out $OUT/usg-lynis)
diff $OUT/agree-andrei-mira.json $D/ && for a in principala fara-corecturi varianta-world-writable exploratorie usg-lynis; do diff -r $OUT/$a $D/analiza/$a; done
```

Dacă `diff` nu scrie nimic, fișierele sunt identice octet cu octet.

## Al treilea evaluator: TAI

- `TAI/test-classA-TAI.xlsx`: eșantionul lui TAI, 400 de rânduri din același export, cu același Nr și aceeași
  ordine (specificația harness-ului, §6). TAI lucrează doar în acest fișier, într-o copie proprie.
- Autorii nu-l deschid până nu predau etichetele: nu trebuie să știe ce rânduri sunt în eșantion. Straturile și
  ponderile sunt doar în cheie.
