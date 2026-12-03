# A09 — Référentiel visuel (logos, wordmarks, favicons)

Référentiel *entité → domaine officiel → images*, avec licences, empreintes et statut de validation. Il est
préparé pour **B05** (ressemblance visuelle, Dan et Zoé). **Aucun algorithme de comparaison n'est fourni** :
c'est le travail de B05. Une ressemblance avec un logo de ce référentiel est un indice, jamais une preuve
d'usurpation.

- Code : [scripts/logos_lib/](../../scripts/logos_lib/), [scripts/50_collect_logos.py](../../scripts/50_collect_logos.py),
  [scripts/51_build_b05_package.py](../../scripts/51_build_b05_package.py),
  [scripts/recuperer_logos.py](../../scripts/recuperer_logos.py).
- Chargeur côté produit : [src/eidolon/reference/logos.py](../../src/eidolon/reference/logos.py).
- Tests : `tests/test_logos.py` (pipeline, faux réseau) et `tests/test_reference_logos.py` (chargeur,
  vérification des paquets, analyse de politique S3).

## 1. Utilisation

```bash
make logos                                   # dernier paquet PUBLIC → data/reference/logos/<livraison>/public, SHA-256 vérifiés
.venv/bin/python -I scripts/recuperer_logos.py --verifier data/reference/logos/<livraison>/restricted   # après copie du restreint
```

```python
from eidolon.reference.logos import LogoReference
ref = LogoReference()                                  # dernière livraison sous data/reference/logos/
ref.by_domain("www.lemonde.fr")                        # sous-domaines ramenés au domaine officiel
ref.by_entity("a05:senat.fr", image_types=("logo", "wordmark"), current_only=True)
row = ref.by_domain("agri53.fr").iloc[0]
ref.legitimate_domains(row)                            # tous les domaines du groupe si le logo est partagé
ref.open_raster(row)                                   # PIL RGBA ; None pour un SVG (rendu en bac à sable seulement)
ref.counting_units()                                   # voir § 6
```

Paquet **public** seul : le chargeur fonctionne sans le paquet restreint, qui est ignoré s'il est absent.

## 2. Sources, droits et dépendances

| Source | Rapprochement | Droits des images | Paquet |
|---|---|---|---|
| Wikidata P154 / P8972 → Wikimedia Commons | URL officielle P856 exacte (`http(s)://(www.)domaine(/)`) | Licence de chaque fichier : domaine public, CC0, CC BY, CC BY-SA ; marques déposées | public (si auteur nommé pour CC BY/BY-SA) |
| LogoTrust (`KOR-Labs/logo-trust`, logos BIMI certifiés) | domaine exact | compilation sous CC BY-SA 4.0 ; logos aux titulaires : redistribution non acquise | restreint |
| BIMI (DNS `default._bimi.<domaine>`) | DNS du domaine officiel | logo publié par le titulaire, analyse interne | restreint |
| Sites officiels (favicon, icônes d'application, manifeste, logo JSON-LD et microdonnées, logo d'en-tête) | page d'accueil du domaine officiel | droits réservés ; exception de fouille (art. L122-5-3 CPI) sans réserve détectée ; analyse interne | restreint |

Logo.dev et Brandfetch ne sont **pas utilisés** : leurs offres gratuites interdisent le stockage des logos.
LogoDet-3K et Phishpedia ne couvrent pas nos médias. Phishpedia reste une architecture de référence pour B05.

Conditions de collecte (F02, [conformite-cnil.md](../conformite-cnil.md)) :
- **Domaines collectés** : CPPAP inscrits au snapshot (976 sur 2 222), A05 et A06. Les 1 246 domaines CPPAP aux
  inscriptions échues ne sont jamais visités : ils peuvent avoir été rachetés.
- **Respect des sites** : robots.txt appliqué pour chaque URL. Toute réserve de fouille (`tdmrep.json`, en-tête
  ou meta `tdm-reservation`, `noai`) arrête la collecte du site. Aucune redirection n'est suivie hors du domaine.
- **Minimisation** : aucune photo, aucune image sociale conservée.
- **Conservation** : 30 jours pour les images de sites et BIMI (`expires_at`), puis purge (`--stages purge`).
  Ce délai est à confirmer par F02.

Dépendances : `pandas`, `pyarrow`, `numpy` (déjà dans `requirements-referentiel.txt`), **`pillow`** (ajouté).
`dig` (système) est nécessaire pour l'étape BIMI. Le reste ne demande aucune bibliothèque réseau : `urllib`
de la bibliothèque standard.

## 3. Collecte et reproduction

```bash
make donnees                                                   # CPPAP dans data/processed/cppap/
./scripts/run_logos.sh                                         # Wikidata, Commons, LogoTrust, BIMI, QC, rapport, tests
.venv/bin/python -I scripts/50_collect_logos.py --acquire-logotrust --stages logotrust,qc
.venv/bin/python -I scripts/50_collect_logos.py --stages sites,qc,report --waves w1,w2,w3,w4 --enable-site-extraction
.venv/bin/python -I scripts/51_build_b05_package.py           # data/processed/logos/b05_delivery/<id>/
```

La collecte est incrémentale : les domaines déjà interrogés et les fichiers déjà téléchargés ne sont pas repris
avant `--max-age-days`. Vagues des sites : `w1` = A05, A06 et médias CPPAP connus de Wikidata ; `w2` = régionaux ;
`w3` = locaux ; `w4` = autres inscrits.

Wikimedia limite les clients anonymes (refus 429). La variable `LOGO_REF_UA` permet de déclarer un contact
d'équipe.

## 4. Contrôle qualité et exclusions

Chaque candidat reçoit un statut : `auto_accepted`, `needs_review`, `rejected`, `validated` (revue humaine) ou
`not_downloaded`. Les drapeaux couvrent :
- l'identité : libellé Wikidata incohérent avec le domaine, plusieurs éléments Wikidata pour un domaine ;
- la qualité : résolution, fichier corrompu, image vide, SVG actif, photo ;
- les images génériques et les doublons ;
- l'historique : logos datés ;
- les droits.

**Paquets B05 : seulement `auto_accepted` et `validated`.** En sont exclus `needs_review`, `rejected` (dont les
images génériques), les images sociales, les photos, ainsi que les groupes partagés génériques ou non tranchés.

**Logos partagés** : images quasi identiques (pHash ≤ 4 bits) sur ≥ 2 domaines. La nature de chaque groupe est
décidée dans `scripts/logos_lib/review/shared_groups_review.csv` :
- `family` : groupe de presse, Marque de l'État. Livré avec `attribution_level = group` et
  `shared_group_domains`. Une correspondance désigne le groupe, jamais une entité seule. Sur un domaine **hors**
  du groupe, l'image est un indice. La liste ne contient que les membres observés (la Marianne vaut pour tout
  `gouv.fr`).
- `generic` : CMS ou hébergeur par défaut, marque d'annonceur. Rejeté.
- sans décision : exclu jusqu'à la revue.

Les icônes génériques isolées (Joomla, WordPress, Next.js par défaut) sont dans
`scripts/logos_lib/review/generic_denylist.csv`. Les décisions du 03/12/2026 viennent d'une revue visuelle
assistée et restent à confirmer par l'équipe.

## 5. Couverture (livraison `logo-ref-0.2.0_20261203T101500Z`)

| Périmètre | Entités | Public | Public + restreint | Logo complet | Favicon / icône |
|---|---:|---:|---:|---:|---:|
| **Total (domaines uniques)** | 2 309 | 155 | **790 (34,2 %)** | 682 | 681 |
| CPPAP | 2 222 | 126 | 720 (32,4 %) | 626 | 618 |
| CPPAP inscrits au snapshot | 976 | 94 | 688 (70,5 %) | 594 | 618 |
| — portée nationale ou indéterminée | 899 | 91 | 648 | 560 | 582 |
| — portée régionale | 25 | 2 | 9 | 9 | 7 |
| — portée locale | 52 | 1 | 31 | 25 | 29 |
| A05 institutions et partis | 87 | 29 | 70 (80,5 %) | 56 | 63 |
| A06 médias étrangers | 0 | — | — | — | — |

La portée vient de l'indice B02 (nom de lieu dans le domaine) : c'est un indicateur, pas une classification.
La couverture régionale est faible : 12 des 25 sites régionaux ont une réserve de fouille, respectée.
A06 est vide à la date de la livraison.

## 6. Unités de comptage

Les nombres cités ne mesurent pas la même chose. Pour la livraison ci-dessus (`ref.counting_units()`) :

| Unité | Nombre | Définition |
|---|---:|---|
| **lignes** du chargeur | 4 327 | une ligne par (entité, image source, rendu) |
| **candidats** | 4 243 | (entité, image source) = lignes − 84 lignes de second rendu (un SVG Commons et son PNG 512 px) |
| **couples (entité, fichier)** | 4 040 | lignes − 287 doublons : même fichier, même entité, atteint par plusieurs chemins (`link rel=icon` et `/favicon.ico`, site et BIMI…) |
| **fichiers distincts** (SHA-256), deux paquets confondus | 3 993 | couples − 47 : 19 logos de famille rattachés à plusieurs entités ne sont comptés qu'une fois |
| **fichiers par paquet** : 267 public + 3 727 restreint | 3 994 | fichiers distincts + 1 fichier présent dans les deux paquets (logo Commons aussi servi par le site) |
| **entités** = **domaines** exploitables | 790 | une entité CPPAP = un domaine de référence ; A05 : un domaine par entité |

Les 4 327 lignes vues par le chargeur et les 3 994 « images exploitables » sont donc deux unités différentes.
3 994 compte les fichiers de chaque paquet, 3 993 les fichiers distincts.

## 7. Limites

- **Fichiers Commons bloqués** : 46 fichiers Commons n'ont pas pu être téléchargés (limitation Wikimedia). 23
  entités n'ont donc aucune image, dont deux ministères ; la liste est dans `COVERAGE.md`.
- **Wordmarks** : ils ne sont distingués des logos que pour Commons. Sur les sites, la distinction demande une
  revue visuelle.
- **CGU** : les conditions d'utilisation n'ont pas été relues site par site. Les réserves lisibles par machine
  sont respectées. L'usage de la Marque de l'État est à confirmer.
- **Droits** : seuls 267 fichiers sont redistribuables, et sous réserve du droit des marques. Le reste est réservé
  à l'analyse interne.
- **SVG** : ils ne sont jamais rendus localement ; les rendus PNG viennent de Commons. Pour les SVG de sites,
  B05 doit les rendre en bac à sable.

## 8. Stockage S3

| Paquet | Préfixe | Accès |
|---|---|---|
| public | `s3://paquitop/eidolon/reference/logos/<livraison>/public/` (+ `examples/`, `COVERAGE.md`) | lecture anonyme (`make logos`) |
| restreint | `s3://paquitop/eidolon-prive/reference/logos/<livraison>/restricted/` | privé, identifiants requis ; **dépôt après validation F02** ; purge à `expires_at` |

Les dépôts se font avec la fonction S3 de l'équipe, `eidolon_s3`. Son interface est celle d'AWS CLI, avec un profil
dédié. On n'utilise jamais `aws` avec les identifiants par défaut. Chaque livraison contient ses commandes exactes :
`DELIVERY_COMMANDS.md`, produit par `scripts/51_build_b05_package.py` ; l'option `--commandes-seulement`
le régénère.

**Permissions effectives du préfixe privé**, à vérifier avant tout dépôt restreint :
`scripts/verifier_acces_s3.py` combine deux contrôles. Un échec du listing anonyme ne prouve rien.
1. Il analyse la politique du bucket (`eidolon_s3 s3api get-bucket-policy`). Une déclaration `Allow` anonyme dont
   la ressource couvre la clé est une fuite. Piège : `arn:aws:s3:::paquitop/eidolon*` (sans « / ») couvre aussi
   `eidolon-prive/` ; la ressource publique doit être `paquitop/eidolon/*`.
2. Il sonde **sans identifiants** un objet témoin déposé dans le préfixe privé : `GET`, `HEAD` et listing doivent
   être refusés (403, ou 404 pour le listing).

Après tout téléchargement : `make logos` (public), et `make logos VERIFIER=<dossier>` pour le restreint.
Le contrôle porte sur le SHA-256 de chaque fichier, les fichiers en trop ou manquants, et le manifeste. Il refuse
aussi un paquet public qui contiendrait des droits non redistribuables.
