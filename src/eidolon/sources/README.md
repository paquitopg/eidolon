# sources/ : A07

**Rôle :** transformer les entrées brutes en `Candidate` normalisés.
**Lit :** `data/afnic/quotidien/*.txt` (`scripts/archiver_afnic.py`), `data/certstream/*/HH.jsonl.gz` (`scripts/enregistrer_certstream.py`).
**Règle :** la PSL et le parsing d'URL existent déjà dans `cppap_lib.psl` et `cppap_lib.urls` : les appeler, ne pas les réécrire.
