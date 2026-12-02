# Contrat de données de l'étage 1 : Candidate → Evidence → Alert, et Revue (v0.2.0)

Le format commun à toutes les briques de l'étage 1 : indices, score, chaîne de bout en bout, interface et évaluation. Chaque équipe produit ou lit ces enregistrements, et peut tester son travail sur les fixtures communes sans attendre les autres.

**Rien dans ce contrat n'est un verdict.** Une Evidence est un indice, une Alert est une piste pour un analyste, qui décide.

Code : [`src/eidolon/contract.py`](../../src/eidolon/contract.py) (bibliothèque standard uniquement). Fixtures : [`tests/fixtures/contract/`](../../tests/fixtures/contract/). Convention des indices : [`src/eidolon/indices/base.py`](../../src/eidolon/indices/base.py).

## 1. Les enregistrements

```mermaid
erDiagram
    CANDIDATE ||--|{ OBSERVATION : "rassemble"
    CANDIDATE ||--o{ EVIDENCE : "reçoit"
    CANDIDATE ||--o{ ALERT : "une par version du score"
    ALERT }o--|{ EVIDENCE : "ids_evidence"
    ALERT ||--o{ REVUE : "décisions de l'analyste (fichier séparé)"
```

### Candidate : un domaine enregistrable et tout ce qu'on en a vu

| Champ | Sens |
|---|---|
| `id_candidat` | `cand:<domaine enregistrable>` : un seul Candidate par domaine, quelles que soient les sources |
| `domaine_enregistrable` | domaine réduit par la liste des suffixes publics (`gouv.fm`) |
| `noms_hote` | noms d'hôte réellement observés (`diplomatie.gouv.fm`). La réduction fait perdre l'imitation : les indices travaillent sur ces noms |
| `observations` | au moins une ; voir ci-dessous |
| `provenance` | `nature` = `réel` ou `fictif`, et une `note` (obligatoire si fictif) |
| `version_contrat` | `contrat-0.2.0` |

Une **observation** : `source` (`certstream`, `afnic_quotidien`, `afnic_mensuel`, `crtsh`), `observe_le`, `precision_date` (`seconde` ou `jour`), `nom_hote`, `ref_brute` (fichier et ligne de l'enregistrement brut), et `certificat` facultatif (`emetteur`, `serie`, `valide_des`) pour relier les domaines d'un même certificat.

### Evidence : le résultat d'un indice

Une Evidence par Candidate, nom d'hôte, indice et version : `id_evidence` = `ev:<indice>:<version>:<nom d'hôte>`. Relancer un indice ne crée pas de doublon.

| Champ | Sens |
|---|---|
| `id_candidat`, `nom_hote` | sur quoi l'indice a tourné |
| `indice`, `version_indice` | `NOM` et `VERSION` du fichier de l'indice, par exemple `commune_presse`, `local-press-index-0.1.0` |
| `statut` | `calculé`, `absent`, `non_calculé` ou `erreur` |
| `raison` | pourquoi l'indice n'a pas tourné : `filtré`, `entrée_manquante`, `entrée_invalide`, `pas_construit` |
| `force` | échelle commune : `aucune`, `faible`, `moyenne`, `forte` |
| `explication` | phrase en français, lisible par l'analyste ; pour une erreur, le message d'erreur |
| `valeur` | détail propre à l'indice ; le score lit `statut` et `force`, pas `valeur` |
| `candidats_lies` | autres Candidates concernés par un fait de groupe (même certificat, rafale) |
| `calcule_le`, `provenance`, `version_contrat` | |

Règle de cohérence, vérifiée par la validation :

| `statut` | `raison` | `force` | `explication` |
|---|---|---|---|
| `calculé` | vide | `faible`, `moyenne` ou `forte` | obligatoire |
| `absent` | vide | `aucune` | obligatoire |
| `non_calculé` | obligatoire | vide | facultative |
| `erreur` | vide | vide | obligatoire (message d'erreur) |

**Quatre cas, jamais confondus.** « absent » : l'indice a tourné et n'a rien trouvé. « non_calculé » : il n'a pas tourné, et la raison dit pourquoi (un filtrage n'est pas une entrée manquante). « erreur » : il a planté ; le pipeline l'attrape, le score continue sans lui et l'interface l'affiche. Aucun des trois derniers ne compte comme un zéro.

### Alert : un Candidate passé par le score

| Champ | Sens |
|---|---|
| `id_alerte` | `alert:<domaine>:<version du score>` |
| `jour_alerte` | jour UTC de la plus ancienne observation du Candidate (fonction `jour_alerte`) : c'est le jour qui compte pour les alertes par jour |
| `alerte` | le score a-t-il franchi le seuil ? |
| `ids_evidence` | les Evidence utilisées, donc leurs versions |
| `score`, `version_score`, `contributions` | vides tant que le score V0 n'existe pas ; contribution de chaque indice ensuite |
| `provenance` | remonte jusqu'à l'écran : une Alert fictive s'affiche comme telle |

### Revue : la décision de l'analyste

L'interface écrit les revues dans un fichier séparé, `data/out/revues.jsonl` (`config.REVUES`), en ajoutant à la suite (`ecrire_jsonl(chemin, [revue], ajouter=True)`). Relancer le pipeline ne les efface donc jamais.

| Champ | Sens |
|---|---|
| `id_alerte` | l'alerte revue |
| `decision` | `confirmé`, `écarté` ou `indéterminé` |
| `auteur`, `revu_le` | qui, quand (ISO 8601 UTC) |
| `note` | commentaire libre ; **sans mention de vérité terrain** |

Une alerte sans revue n'a pas été revue. Si une alerte a plusieurs revues, la plus récente (`revu_le`) fait foi.

## 2. Dates

Toutes les dates sont en ISO 8601 UTC avec le suffixe `Z` (`2026-12-02T09:19:32Z`). `observe_le` est le moment où la source a rendu le domaine visible :

- certstream : heure de réception (`recu`), précision `seconde` ;
- Afnic quotidien : date de publication du fichier, à minuit, précision `jour`. Le fichier du jour J liste les domaines créés à J-1.

## 3. Vérité terrain

Les étiquettes RRN et l'appartenance à la CPPAP ne figurent dans **aucun** champ qu'un indice ou le score peut lire. Elles vivent dans un fichier à part (`etiquettes.jsonl` pour les fixtures), lu seulement par les tests et `evaluation/`. L'indice commune + presse retire `known_media_domain`, champ comme drapeau. Les notes de provenance et de revue ne citent pas non plus ces sources : elles voyagent avec le Candidate jusqu'aux Evidence. Écarter les domaines officiels des médias relève de la normalisation des entrées (A07), pas du score.

## 4. Produire et vérifier ses sorties

```python
from eidolon.contract import Evidence, lire_jsonl, ecrire_jsonl
ecrire_jsonl("data/out/evidence.jsonl.gz", mes_evidence)   # refuse d'écrire un enregistrement invalide
lire_jsonl("data/out/evidence.jsonl.gz", Evidence)          # erreur avec numéro de ligne et champ fautif
```

`enregistrement.erreurs()` renvoie la liste des problèmes d'un enregistrement. Les champs inconnus sont refusés à la lecture : un lecteur doit être au moins aussi récent que la `version_contrat` des fichiers qu'il lit.

Un indice suit [`indices/base.py`](../../src/eidolon/indices/base.py). L'indice commune + presse est le premier :

```python
from eidolon.indices import commune_presse
lot = commune_presse.evaluer_lot(candidats, {"ressources": ressources, "calcule_le": "2026-12-02T10:00:00Z"})
```

## 5. Fixtures communes

`tests/fixtures/contract/` : `candidats.jsonl`, `evidence.jsonl`, `alertes.jsonl`, `revues.jsonl`, `etiquettes.jsonl`. Chaque enregistrement dit s'il est réel ou fictif.

| Candidate | Provenance | Ce qu'il illustre |
|---|---|---|
| `liberation.xyz` | réel : ligne 396952 du flux certstream du 02/12/2026, 09h UTC | nom identique à un média sur une autre extension ; deux noms d'hôte sur un même certificat. Aucun jugement sur ce site |
| `lanouvellerepublique.fr` | réel : ligne 352333 du même fichier | sous-domaine d'un vrai quotidien régional : cas à écarter avant le score |
| `gouv.fm` | domaine réel (RRN), observation fictive | l'imitation est dans le nom d'hôte `diplomatie.gouv.fm`, pas dans le domaine enregistrable ; revue « confirmé » |
| `actu-ville-fictif.fr` | fictif | observation Afnic au jour ; indice pas encore construit ; alerte pas encore scorée |
| `boutique-fictif.fr` | fictif | écarté par le filtre de nom ; entrée manquante ; alerte non levée |
| `presse-a-fictif.fr`, `presse-b-fictif.fr` | fictifs | fait de groupe : même certificat, Evidence qui se désignent mutuellement ; revues « écarté » et « indéterminé » |
| `erreur-fictif.fr` | fictif | indice en erreur |

Les Evidence, Alert et Revue des fixtures portent des valeurs fictives (indices et score pas encore construits), marquées comme telles, y compris sur les deux candidats réels. `tests/test_contract_fixtures.py` vérifie les références, la provenance et l'absence de vérité terrain.
