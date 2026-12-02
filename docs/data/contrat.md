# Contrat de données de l'étage 1 : Candidate → Evidence → Alert, et Revue (v0.5.0)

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
    CANDIDATE ||--o{ REVUE : "décisions de l'analyste (fichier séparé)"
    REVUE }o--|| ALERT : "alerte vue"
```

### Candidate : un domaine enregistrable et tout ce qu'on en a vu

| Champ | Sens |
|---|---|
| `id_candidat` | `cand:<domaine enregistrable>` : un seul Candidate par domaine, quelles que soient les sources |
| `domaine_enregistrable` | domaine réduit par la liste des suffixes publics (`gouv.fm`) |
| `noms_hote` | noms d'hôte réellement observés (`diplomatie.gouv.fm`). La réduction fait perdre l'imitation : les indices travaillent sur ces noms |
| `observations` | au moins une ; voir ci-dessous |
| `domaine_unicode` | forme lisible quand le domaine a des accents (`éclair-fictif.fr` pour `xn--clair-fictif-ceb.fr`), sinon vide |
| `provenance` | `nature` = `réel` ou `fictif`, et une `note` (obligatoire si fictif) |
| `version_contrat` | `contrat-0.5.0` |

Une **observation** : `source` (`certstream`, `afnic_quotidien`, `afnic_mensuel`, `crtsh`), `observe_le`, `precision_date` (`seconde` ou `jour`), `nom_hote`, `ref_brute` (fichier et ligne de l'enregistrement brut), et `certificat` facultatif (`emetteur`, `serie`, `valide_des`) pour relier les domaines d'un même certificat.

### Evidence : le résultat d'un indice

Une Evidence par Candidate, nom d'hôte, indice et version : `id_evidence` = `ev:<indice>:<version>:<nom d'hôte>`. Relancer un indice ne crée pas de doublon.

| Champ | Sens |
|---|---|
| `id_candidat`, `nom_hote` | sur quoi l'indice a tourné |
| `indice`, `version_indice` | `NOM` et `VERSION` du fichier de l'indice, par exemple `commune_presse`, `local-press-index-0.1.0` |
| `statut` | `calculé`, `absent`, `non_calculé` ou `erreur` |
| `raison` | pourquoi l'indice n'a pas tourné : `filtré`, `entrée_manquante`, `entrée_invalide`, `pas_construit` |
| `force` | échelle commune, pour l'analyste : `aucune`, `faible`, `moyenne`, `forte` |
| `valeur` | nombre de 0 à 1, pour le score |
| `cible` | la référence imitée, avec son identifiant du référentiel (`dom:lemonde.fr`), quand l'indice en désigne une |
| `explication` | phrase en français, lisible par l'analyste ; pour une erreur, le message d'erreur |
| `details` | dictionnaire libre, propre à l'indice (distance d'édition, mots trouvés…) ; le score ne le lit pas |
| `candidats_lies` | autres Candidates concernés par un fait de groupe (même certificat, rafale) |
| `calcule_le`, `provenance`, `version_contrat` | |

Règle de cohérence, vérifiée par la validation :

| `statut` | `raison` | `force` | `valeur` | `explication` |
|---|---|---|---|---|
| `calculé` | vide | `faible`, `moyenne` ou `forte` | de 0 à 1, obligatoire | obligatoire |
| `absent` | vide | `aucune` | vide ou 0 | obligatoire |
| `non_calculé` | obligatoire | vide | vide | facultative |
| `erreur` | vide | vide | vide | obligatoire (message d'erreur) |

**Quatre cas, jamais confondus.** « absent » : l'indice a tourné et n'a rien trouvé. « non_calculé » : il n'a pas tourné, et la raison dit pourquoi (un filtrage n'est pas une entrée manquante). « erreur » : il a planté ; le pipeline l'attrape, le score continue sans lui et l'interface l'affiche. Aucun des trois derniers ne compte comme un zéro.

### Alert : un Candidate passé par le score

| Champ | Sens |
|---|---|
| `id_alerte` | `alert:<domaine>:<version du score>`, ou `:none` avant le score |
| `jour_alerte` | jour UTC de la plus ancienne observation du Candidate (fonction `jour_alerte`) : c'est le jour qui compte pour les alertes par jour |
| `alerte` | le score a-t-il franchi le seuil ? |
| `ids_evidence` | les Evidence utilisées, donc leurs versions |
| `indice_usurpation` | de 0 à 100 ; « indice » plutôt que « score », pour ne pas confondre avec Vigiscore. Vide tant que le score V0 n'existe pas |
| `contributions` | part de chaque indice dans le total (`{"nom": 50, "infra": 22}`) |
| `explication` | résumé lisible, obligatoire dès qu'il y a un indice d'usurpation ; jamais « faux média » |
| `versions` | versions du score (obligatoire avec un indice d'usurpation), des indices et des référentiels, pour reproduire le résultat |
| `provenance` | remonte jusqu'à l'écran : une Alert fictive s'affiche comme telle |

### Revue : la décision de l'analyste

L'interface écrit les revues dans un fichier séparé, `data/out/revues.jsonl` (`config.REVUES`), en ajoutant à la suite (`ecrire_jsonl(chemin, [revue], ajouter=True)`). Relancer le pipeline ne les efface donc jamais.

| Champ | Sens |
|---|---|
| `id_candidat` | le domaine jugé (`cand:<domaine>`) : la décision s'y rattache |
| `id_alerte` | l'alerte que l'analyste avait sous les yeux, avec sa version du score |
| `decision` | `confirmé`, `à approfondir`, `écarté` ou `indéterminé` ; une qualification proposée, jamais un verdict |
| `auteur`, `revu_le` | qui, quand (ISO 8601 UTC) |
| `note` | justification courte ; **sans mention de vérité terrain** |
| `elements_manquants` | facultatif (0.5) : ce qu'il manque pour trancher, surtout avec `à approfondir` |

**L'analyste juge un domaine, pas une version du score.** Un candidat sans revue n'a pas été revu : l'interface l'affiche « à examiner » (maquette E01), qui n'est pas une valeur de `decision`. S'il a plusieurs revues, la plus récente (`revu_le`) fait foi, quelle que soit l'alerte : `revues_courantes(revues)` renvoie cette décision pour chaque `id_candidat`. Une décision prise sur une alerte du score V0 reste donc valable après le passage au V1 ; l'interface peut signaler qu'elle porte sur une version précédente du score (`id_alerte`).

## 2. Où vont les sorties

`pipeline.py` écrit un fichier par jour d'observation : `data/out/candidates/AAAA-MM-JJ.jsonl.gz`, `data/out/evidence/…`, `data/out/alerts/…` (`config.SORTIES_CANDIDATS`, `SORTIES_EVIDENCE`, `SORTIES_ALERTES`). Un seul format, le JSONL du contrat : `lire_jsonl` les valide, et l'interface peut aussi les lire avec `pandas.read_json(chemin, lines=True)`. Les revues restent à part dans `data/out/revues.jsonl`. L'interface ne lit que `data/out/` et ne calcule rien.

## 3. Un domaine vu par plusieurs sources (A07)

Un domaine vu par l'Afnic le 1/12 puis par certstream le 2/12 donne **un seul Candidate**, avec une Observation par source. Jamais deux fichiers du jour avec le même `id_candidat`, sinon le domaine compterait deux fois dans les alertes par jour (C04).

- Le Candidate va dans le fichier du jour de son `jour_alerte`, c'est-à-dire de sa plus ancienne observation. L'ordre des sources n'est pas fixé : certstream peut voir un domaine avant l'Afnic, le minimum sur `observe_le` règle le cas.
- Les fichiers de `data/out/` sont **régénérés à partir des entrées brutes, jamais modifiés à la main**. A07 est une fonction pure : même entrée brute, même sortie. Une observation arrivée plus tard (le domaine vu par certstream le 2/12 apparaît dans la liste Afnic publiée le 3/12) régénère le fichier du jour passé ; son `jour_alerte` ne bouge pas, donc C04 ne le compte qu'une fois.
- Rejeu (T04) : pour simuler la date D, on garde les observations dont `observe_le` est avant D.
- Les Evidence qui dépendent de la fusion (infrastructure, certificat partagé) sont recalculées après elle. Leur identifiant ne contient pas de date, donc pas de doublon.

## 4. Dates

Toutes les dates sont en ISO 8601 UTC avec le suffixe `Z` (`2026-12-02T09:19:32Z`). `observe_le` est le moment où la source a rendu le domaine visible :

- certstream : heure de réception (`recu`), précision `seconde` ;
- Afnic quotidien : date de publication du fichier, à minuit, précision `jour`. Le fichier du jour J liste les domaines **créés à J-1** : `observe_le` n'est donc pas la date de création. L'évaluation la retrouve, si besoin, à partir de `ref_brute` (nom du fichier).

## 5. Vérité terrain

Les étiquettes RRN et l'appartenance à la CPPAP ne figurent dans **aucun** champ qu'un indice ou le score peut lire. Elles vivent dans un fichier à part (`etiquettes.jsonl` pour les fixtures), lu seulement par les tests et `evaluation/`. L'indice commune + presse retire `known_media_domain`, champ comme drapeau. Les notes de provenance et de revue ne citent pas non plus ces sources : elles voyagent avec le Candidate jusqu'aux Evidence. Écarter les domaines officiels des médias relève de la normalisation des entrées (A07), pas du score.

## 6. Produire et vérifier ses sorties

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

## 7. Fixtures communes

`tests/fixtures/contract/` : `candidats.jsonl`, `evidence.jsonl`, `alertes.jsonl`, `revues.jsonl`, `etiquettes.jsonl`. 20 candidats, chacun réel ou fictif, avec ses Evidence, son alerte et parfois une revue.

| Candidate | Provenance | Ce qu'il illustre |
|---|---|---|
| `liberation.xyz` | réel : ligne 396952 du flux certstream du 02/12/2026, 09h UTC | nom identique à un média sur une autre extension ; deux noms d'hôte sur un même certificat. Aucun jugement sur ce site |
| `lanouvellerepublique.fr` | réel : ligne 352333 du même fichier | sous-domaine d'un vrai quotidien régional : cas à écarter avant le score |
| `gouv.fm` | domaine réel (RRN), observation fictive | l'imitation est dans le nom d'hôte `diplomatie.gouv.fm`, pas dans le domaine enregistrable ; revue « confirmé » |
| `actu-ville-fictif.fr` | fictif | observation Afnic au jour ; indice pas encore construit ; alerte pas encore scorée |
| `boutique-fictif.fr` | fictif | écarté par le filtre de nom ; entrée manquante ; alerte non levée |
| `presse-a-fictif.fr`, `presse-b-fictif.fr` | fictifs | fait de groupe : même certificat, Evidence qui se désignent mutuellement ; revues « écarté » et « indéterminé » |
| `erreur-fictif.fr` | fictif | indice en erreur |
| `echo-de-ville-fictif.fr`, `gazette-bourg-fictif.fr`, `infos-vallee-fictif.fr`, `journal-port-fictif.fr` | fictifs | noms de presse locale vus par l'Afnic : indice commune + presse calculé, sans autre indice |
| `quotidien-exemple-fictif.xyz`, `hebdo-exemple-fictif.ltd`, `radio-exemple-fictif.pics`, `quotidiens-exemple-fictif.online` | fictifs | imitations d'un média fictif (même nom sur une autre extension, lettre ajoutée) : indice de nom avec sa `cible`, alerte levée ; revue « à approfondir » avec ses éléments manquants sur `quotidiens-exemple-fictif.online` |
| `xn--clair-fictif-ceb.fr` | fictif | domaine accentué avec `domaine_unicode` |
| `plombier-fictif.fr`, `cuisine-fictif.fr` | fictifs | bruit ordinaire du flux ; candidat filtré pas encore scoré |
| `revue-fictif.fr` | fictif | nom d'hôte joker (`*.`) conservé tel qu'observé ; indice pas encore construit |

Les Evidence, Alert et Revue des fixtures portent des valeurs fictives (indices et score pas encore construits), marquées comme telles, y compris sur les deux candidats réels. `tests/test_contract_fixtures.py` vérifie les références, la provenance et l'absence de vérité terrain.
