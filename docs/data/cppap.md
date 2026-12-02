# Référentiel CPPAP : médias de presse inscrits

Première brique de la **liste de référence** des médias (voir [architecture.md](../architecture.md) et [donnees.md](../donnees.md)) : les publications de presse et les services de presse en ligne inscrits, ou anciennement inscrits, auprès de la Commission paritaire des publications et agences de presse (CPPAP).

Qualité détaillée : [cppap-quality.md](cppap-quality.md). Vocabulaire journalistique : [press-lexicon.md](press-lexicon.md).

## 1. Source

| | |
|---|---|
| Jeu | [Liste des publications de presse et des services de presse en ligne](https://www.data.gouv.fr/datasets/liste-des-publications-de-presse-et-des-services-de-presse-en-ligne), ministère de la Culture |
| Ressource | `a98cced2-babe-45b4-95dd-ce5336155dbc` (CSV `;`, UTF-8, ressource unique) |
| Licence | Licence Ouverte 2.0 (Etalab). Mention : « Ministère de la Culture – CPPAP », avec la date de version |
| Version gelée pour le hackathon | **30/11/2026 16:08:07 UTC** (`last_modified` de la ressource) |
| Empreintes | SHA-1 `25a7347538f262b6c3d11fa124e4ebe7c269e667` · SHA-256 `d49417e7b79a8aee93f58d2fac7012f05e1e38b59568a6b1aed3edf68fed9ac9` |
| Public Suffix List | commit [`38e0f384d199`](https://github.com/publicsuffix/list/commit/38e0f384d199f2c98b7417f699adfbe1df144e49) du 30/11/2026, licence MPL-2.0 |

**Le fichier est écrasé à chaque mise à jour, sans historique** : la version du 29/11 a été remplacée dès le 30/11. Le champ `checksum` de data.gouv.fr était alors resté sur l'ancienne version ; l'empreinte recalculée (`analysis:checksum`) est la bonne. Les seules archives antérieures sont trois captures de la Wayback Machine (25/08, 03/10 et 18/11/2026).

## 2. Contenu

26 796 enregistrements, 18 colonnes : titre, type (publication imprimée ou service de presse en ligne, SPEL), statut d'inscription, numéro CPPAP, dates de décision et d'échéance, qualifications, URL du SPEL, et l'identité de l'éditeur.

| | Inscrits | Non inscrits | Total |
|---|---|---|---|
| Publications imprimées | 3 724 | 20 649 | 24 373 |
| Services de presse en ligne | 1 040 | 1 383 | 2 423 |

Le fichier mêle des titres actifs et des titres anciens (décisions de 1970 à 2026). « Non inscrit » signifie que le certificat est échu au moment de la version, même si un renouvellement est en cours : ce n'est ni un refus ni un indice d'illégitimité.

## 3. Méthode

1. **Minimisation.** Les colonnes `editeur` et `siret` sont retirées avant toute écriture sur disque : pour les entrepreneurs individuels (au moins 104 lignes), ce sont le nom et l'identifiant d'une personne physique, inutiles ici.
2. **Titres.** Normalisation Unicode (NFKC), ponctuation typographique unifiée, casse repliée ; variante sans accents ; variante sans article initial. Les valeurs originales sont conservées.
3. **URL.** Hostname en minuscules et punycode (IDNA 2008), domaine enregistrable selon la Public Suffix List figée. **Rien n'est deviné** : une valeur qui n'est pas une URL ne produit aucun domaine, et une URL écrite dans le titre n'est pas utilisée.
4. **Aucune ligne supprimée.** Les doublons sont regroupés (clusters de titres, table de liens titre ↔ domaine), jamais fusionnés.
5. **Aucun label.** Les domaines CPPAP sont des *candidats* négatifs difficiles, à valider ; ils ne sont jamais étiquetés automatiquement comme légitimes.

Le pipeline est dans `scripts/` (`01_acquire_cppap.py`, `02_build_cppap.py`, module `cppap_lib/`), testé (`tests/`) et déterministe : `scripts/run_cppap.sh` reconstruit tous les référentiels hors ligne à partir des snapshots. Les datasets sont publiés sur le S3 du projet (`s3://paquitop/eidolon/reference/`), jamais dans Git.

## 4. Datasets produits (CSV + Parquet)

| Dataset | Grain | Lignes | Usage |
|---|---|---|---|
| `cppap_clean` | enregistrement CPPAP | 26 796 | table source typée et enrichie |
| `media_reference` | enregistrement CPPAP | 26 796 | **références textuelles** : noms des médias pour la comparaison lexicale |
| `media_domains` | domaine enregistrable | 2 223 | **références de domaines** : comparaison domaine ↔ domaine, exclusion des médias connus lors du tirage de négatifs |
| `media_domain_links` | enregistrement × hostname | 2 266 | relations titre ↔ hostname ↔ domaine |
| `hard_negative_candidates` | domaine enregistrable | 2 223 | candidats négatifs difficiles, tous `candidate_unverified` |

Chaque ligne porte sa provenance : version de la source, empreinte, date de disponibilité, version de la PSL et du pipeline.

## 5. Résultats

- **2 266 URL → 2 263 hostnames → 2 223 domaines enregistrables**, 39 TLD (`.fr` 1 122, `.com` 779). Un seul domaine de plateforme (`youtube.com`) : 2 222 domaines servent de référence.
- **151 SPEL n'ont pas de site web** : leur « URL » décrit une newsletter (131) ou une application (20).
- **Pour 92 % des SPEL, le titre est le nom de domaine** (`lesechos.fr`). Les noms de médias en langage naturel viennent donc presque tous de la presse imprimée. D'où deux familles de référence distinctes : les **noms** (`media_reference`, `title_kind = name`, 24 538 titres) et les **domaines** (`media_domains`).
- 17 domaines portent plusieurs titres (groupes de presse : `newstank.fr` 8, `reussir.fr` 7, `lefigaro.fr` 4…) ; aucun titre n'est associé à plusieurs domaines.

**Candidats négatifs difficiles** :
- éligibilité : 2 204 `eligible`, 18 `needs_review` (domaine partagé entre plusieurs titres, ou identité portée par un chemin d'URL), 1 `excluded` (plateforme) ;
- revue prioritaire pour 766 domaines (`review_priority = high`) : aucun enregistrement inscrit et dernière échéance vieille de plus de 2 ans. Le nom a pu être racheté par un tiers depuis. Ce seuil sert **uniquement** à ordonner la revue.

Le passage de 868 SPEL échus depuis plus de 2 ans à 766 domaines prioritaires :

| Étape | Nombre |
|---|---|
| SPEL non inscrits, échéance > 2 ans | 868 enregistrements |
| − sans URL exploitable (newsletters, applications) | − 70 |
| = enregistrements avec domaine | 798 |
| regroupés par domaine (10 enregistrements partagent un domaine) | 788 domaines |
| − domaines portant aussi un enregistrement inscrit | − 8 |
| − domaines portant aussi un enregistrement à échéance récente | − 14 |
| **= domaines à revue prioritaire** | **766** |

## 6. Limites

1. **Absence ≠ fiction.** Beaucoup de médias légitimes ne demandent pas l'inscription (médias étrangers, blogs, pure players récents, médias associatifs).
2. **Non inscrit ≠ illégitime ; inscrit ≠ fiable.** La CPPAP vérifie des critères administratifs et économiques, pas la qualité de l'information.
3. **URL déclaratives.** Elles n'ont pas été visitées ; un domaine ancien peut être mort ou racheté.
4. **Biais de couverture** vers la presse imprimée, souvent associative, syndicale ou paroissiale.
5. **Temporalité.** La version du 30/11/2026 ne doit pas servir à évaluer une détection passée (RRN 2022-2025) comme si elle avait été connue à l'époque.
6. **Positifs.** Aucune marque n'est ajoutée à partir des domaines du benchmark. Le contrôle de recouvrement avec les domaines RRN reste à faire (`benchmark_conflict`).
7. **Hors CPPAP.** Les partis, les candidats et les sites `gouv.fr` doivent venir d'autres sources.
