# Export pentru etichetare: dev-calib

- `dev-calib.xlsx`: fișierul pe care îl etichetează fiecare evaluator, într-o copie proprie
  (`dev-calib-<nume>.xlsx`). Instrucțiunile sunt în foaia „Citește-mă”.
- `_cheie/key.json`: legătura fiecărui rând cu modelul și răspunsul din care vine.
  **Niciun evaluator nu-l deschide până nu termină etichetarea** (specificația harness-ului, §6).
- `key.sha256`: sha256 al cheii.

Generat de `harness/export_labels.py`; acordul se calculează cu
`export_labels.py agree --key _cheie/key.json --key-sha256 key.sha256 <copie A> <copie B>`.
