# src/eidolon/sources/ : entrées → Candidate

| | |
|---|---|
| **Tâches** | A07 |
| **Rôle** | Transformer les entrées brutes en `Candidate` normalisés (domaine enregistrable, jokers `*.`, doublons, provenance). |
| **Lit** | `data/afnic/quotidien/*.txt` (écrit par `scripts/archiver_afnic.py`), `data/certstream/*/HH.jsonl.gz` (écrit par `scripts/enregistrer_certstream.py`) |
| **Écrit** | des `Candidate` |
| **Règle** | La PSL et le parsing d'URL existent déjà dans `cppap_lib.psl` et `cppap_lib.urls` : les appeler, ne pas les réécrire. Un domaine vu par plusieurs sources donne un seul `Candidate`, rangé au jour de sa plus ancienne observation ; les sorties sont régénérées à partir du brut, jamais modifiées à la main (fonction pure). Règle complète : [contrat.md, section 3](../../../docs/data/contrat.md). |

| Fichier | Contenu |
|---|---|
| `__init__.py` | `construire_candidats(afnic=[…], certstream=[…])` → `(candidats, bilan)` : point d'entrée pour T02 |
| `afnic.py` | lecture des listes Afnic : `observe_le` = date du fichier à minuit, précision « jour » |
| `certstream.py` | lecture des archives certstream : `observe_le` = réception, certificat gardé (émetteur, série, début de validité) pour B03 |
| `normalisation.py` | nettoyage d'un nom (`cppap_lib.urls.parse_url`, avec un raccourci vérifié identique pour les noms ASCII ordinaires), regroupement par domaine, écart des domaines officiels |
| `__main__.py` | `python -m eidolon.sources --afnic … --certstream … [--sortie dossier]` : bilan, et Candidate écrits par jour si demandé |

**Ce qui est écarté, et compté dans le bilan, jamais dans un champ :** noms invalides (IP, suffixe inconnu, accents illisibles), et domaines officiels (`reference/charger.domaines_officiels()` : médias de référence CPPAP, institutions de `institutions.csv`).

**Volumes mesurés** (2/12/2026) : une journée Afnic, 4 597 candidats en 0,8 s ; une heure de certstream, 2,2 millions de noms → 661 355 candidats en 46 s ; les 61 jours d'Afnic, 243 364 candidats en 3 s. Tests : `tests/test_sources.py`.


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
