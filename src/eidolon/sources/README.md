# src/eidolon/sources/ : entrées → Candidate

| | |
|---|---|
| **Tâches** | A07 |
| **Rôle** | Transformer les entrées brutes en `Candidate` normalisés (domaine enregistrable, jokers `*.`, doublons, provenance). |
| **Lit** | `data/afnic/quotidien/*.txt` (écrit par `scripts/archiver_afnic.py`), `data/certstream/*/HH.jsonl.gz` (écrit par `scripts/enregistrer_certstream.py`) |
| **Écrit** | des `Candidate` |
| **Règle** | La PSL et le parsing d'URL existent déjà dans `cppap_lib.psl` et `cppap_lib.urls` : les appeler, ne pas les réécrire. |

| Fichier | Contenu |
|---|---|
| `afnic.py` | lecture des listes Afnic |
| `certstream.py` | lecture des archives certstream |
| `normalisation.py` | normalisation commune |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
