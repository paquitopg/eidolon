# Contrat de données de l'étage 1 : Candidate → Evidence → Alert (v0.1.0)

Le format commun à toutes les briques de l'étage 1 : indices, score, chaîne de bout en bout, interface et évaluation. Chaque équipe produit ou lit ces trois enregistrements, et peut tester son travail sur les fixtures communes sans attendre les autres.

**Rien dans ce contrat n'est un verdict.** Une Evidence est un indice, une Alert est une piste pour un analyste, qui décide.

Code : [`scripts/eidolon_contract/`](../../scripts/eidolon_contract/) (bibliothèque standard uniquement). Fixtures : [`tests/fixtures/contract/`](../../tests/fixtures/contract/).

## 1. Les trois enregistrements

```mermaid
erDiagram
    CANDIDATE ||--|{ OBSERVATION : "rassemble"
    CANDIDATE ||--o{ EVIDENCE : "reçoit"
    CANDIDATE ||--o{ ALERT : "une par version du score"
    ALERT }o--|{ EVIDENCE : "evidence_ids"
```

### Candidate : un domaine enregistrable et tout ce qu'on en a vu

| Champ | Sens |
|---|---|
| `candidate_id` | `cand:<domaine enregistrable>` : un seul Candidate par domaine, quelles que soient les sources |
| `registrable_domain` | domaine réduit par la liste des suffixes publics (`gouv.fm`) |
| `hostnames` | noms d'hôte réellement observés (`diplomatie.gouv.fm`). La réduction fait perdre l'imitation : les indices travaillent sur ces noms |
| `observations` | au moins une ; voir ci-dessous |
| `provenance` | `kind` = `real` ou `synthetic`, et une `note` (obligatoire si fictif) |
| `contract_version` | `contract-0.1.0` |

Une **observation** : `source` (`certstream`, `afnic_daily`, `afnic_monthly`, `crtsh`), `observed_at`, `date_precision` (`second` ou `day`), `hostname`, `raw_ref` (fichier et ligne de l'enregistrement brut), et `cert` facultatif (`issuer`, `serial`, `not_before`) pour relier les domaines d'un même certificat.

### Evidence : le résultat d'un indice

Une Evidence par Candidate, nom d'hôte, indice et version : `evidence_id` = `ev:<indice>:<version>:<nom d'hôte>`. Relancer un indice ne crée pas de doublon.

| Champ | Sens |
|---|---|
| `candidate_id`, `hostname` | sur quoi l'indice a tourné |
| `indicator`, `indicator_version` | par exemple `local_press`, `local-press-index-0.1.0` |
| `status` | `present`, `absent` ou `not_computed` |
| `reason` | pourquoi l'indice n'a pas tourné : `filtered_out`, `missing_input`, `error`, `not_implemented` |
| `strength` | échelle commune : `none`, `weak`, `medium`, `strong` |
| `explanation` | phrase en français, lisible par l'analyste |
| `value` | détail propre à l'indice ; le score lit `status` et `strength`, pas `value` |
| `related_candidates` | autres Candidates concernés par un fait de groupe (même certificat, rafale) |
| `computed_at`, `provenance`, `contract_version` | |

Règle de cohérence, vérifiée par la validation :

| `status` | `reason` | `strength` | `explanation` |
|---|---|---|---|
| `present` | vide | `weak`, `medium` ou `strong` | obligatoire |
| `absent` | vide | `none` | obligatoire |
| `not_computed` | obligatoire | vide | facultative |

**Un indice absent n'est pas un indice non calculé.** « absent » veut dire que l'indice a tourné et n'a rien trouvé ; « not_computed » veut dire qu'on ne sait pas, et la raison dit pourquoi. Le score doit les traiter différemment.

### Alert : un Candidate passé par le score

| Champ | Sens |
|---|---|
| `alert_id` | `alert:<domaine>:<version du score>` |
| `alert_day` | jour UTC de la plus ancienne observation du Candidate (fonction `alert_day`) : c'est le jour qui compte pour les alertes par jour |
| `alerted` | le score a-t-il franchi le seuil ? |
| `evidence_ids` | les Evidence utilisées, donc leurs versions |
| `score`, `score_version`, `contributions` | vides tant que le score V0 n'existe pas ; contribution de chaque indice ensuite |
| `review` | décision de l'analyste : `unreviewed` (par défaut), `confirmed`, `dismissed`, `undetermined`, avec `reviewer`, `reviewed_at` et `note` |
| `provenance` | remonte jusqu'à l'écran : une Alert fictive s'affiche comme telle |

La décision de revue fait partie du contrat, mais rien ne la stocke encore : ce sera décidé avec l'interface.

## 2. Dates

Toutes les dates sont en ISO 8601 UTC avec le suffixe `Z` (`2026-12-02T09:19:32Z`). `observed_at` est le moment où la source a rendu le domaine visible :

- certstream : heure de réception (`recu`), précision `second` ;
- Afnic quotidien : date de publication du fichier, à minuit, précision `day`. Le fichier du jour J liste les domaines créés à J-1.

## 3. Vérité terrain

Les étiquettes RRN et l'appartenance à la CPPAP ne figurent dans **aucun** champ qu'un indice ou le score peut lire. Elles vivent dans un fichier à part (`labels.jsonl` pour les fixtures), lu seulement par les tests et l'évaluation. L'adaptateur de l'indice commune + presse retire `known_media_domain`, champ comme drapeau. Les notes de provenance et de revue ne citent pas non plus ces sources : elles voyagent avec le Candidate jusqu'aux Evidence. Écarter les domaines officiels des médias relève de la normalisation des entrées, pas du score.

## 4. Produire et vérifier ses sorties

```python
from eidolon_contract import Evidence, read_jsonl, write_jsonl
write_jsonl("sortie/evidence.jsonl.gz", mes_evidence)   # refuse d'écrire un enregistrement invalide
read_jsonl("sortie/evidence.jsonl.gz", Evidence)          # erreur avec numéro de ligne et champ fautif
```

`record.errors()` renvoie la liste des problèmes d'un enregistrement. Les champs inconnus sont refusés à la lecture : un lecteur doit être au moins aussi récent que la `contract_version` des fichiers qu'il lit.

L'indice commune + presse s'utilise déjà dans ce format :

```python
from eidolon_contract.local_press import local_press_evidence
e = local_press_evidence(candidate, "www.infos-montreuil.fr", resources, "2026-12-02T10:00:00Z")
```

## 5. Fixtures communes

`tests/fixtures/contract/` : `candidates.jsonl`, `evidence.jsonl`, `alerts.jsonl`, `labels.jsonl`. Chaque enregistrement dit s'il est réel ou fictif.

| Candidate | Provenance | Ce qu'il illustre |
|---|---|---|
| `liberation.xyz` | réel : ligne 396952 du flux certstream du 02/12/2026, 09h UTC | nom identique à un média sur une autre extension ; deux noms d'hôte sur un même certificat. Aucun jugement sur ce site |
| `lanouvellerepublique.fr` | réel : ligne 352333 du même fichier | sous-domaine d'un vrai quotidien régional (CPPAP) : cas à écarter avant le score |
| `gouv.fm` | domaine réel (RRN), observation fictive | l'imitation est dans le nom d'hôte `diplomatie.gouv.fm`, pas dans le domaine enregistrable ; Alert confirmée |
| `actu-ville-fictif.fr` | fictif | observation Afnic au jour ; indice non construit ; Alert pas encore scorée |
| `boutique-fictif.fr` | fictif | écarté par le filtre de nom ; entrée manquante ; Alert non alertée |
| `presse-a-fictif.fr`, `presse-b-fictif.fr` | fictifs | fait de groupe : même certificat, Evidence qui se désignent mutuellement ; Alert écartée et Alert indéterminée |
| `erreur-fictif.fr` | fictif | indice en erreur |

Les Evidence et Alert des fixtures portent des valeurs fictives (indices et score pas encore construits), marquées comme telles, y compris sur les deux candidats réels. `tests/test_contract_fixtures.py` vérifie les références, la provenance et l'absence de vérité terrain.
