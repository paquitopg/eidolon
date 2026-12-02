# eidolon

> *εἴδωλον* (eidōlon) : en grec, le double, l'image trompeuse qui imite le réel.
> Les faux médias sont des eidola : des copies faites pour être prises pour l'original.

**eidolon** détecte tôt les sites qui usurpent l'identité de médias (nationaux ou locaux), puis cartographie les réseaux de comptes qui les amplifient. Le résultat est un score expliqué et un export STIX 2.1 importable dans OpenCTI.

Projet préparé pour le **hackathon Artefact Adopt AI « Désinformation et souveraineté démocratique »**, *Challenge 1 : Détecter et caractériser des menaces informationnelles et cyber* (3 jours sur place, préparation en amont).

> **Statut :** cadrage. Ce dépôt consolide les premières pistes ; aucune ligne de code produit n'est encore écrite, en dehors d'un script d'inventaire des données.

---

## Le problème

Les campagnes d'ingérence numérique étrangère documentées par VIGINUM suivent souvent le même schéma :

1. **préparer l'infrastructure** : enregistrer des domaines qui imitent de vrais médias (`spiegel[.]ltd`, `20minuts[.]com`… pour RRN/Doppelgänger ; plus de 100 faux sites de presse locale en `.fr` lors des municipales 2026) ;
2. **produire le contenu** : articles plagiés, traduits ou reformulés par IA ;
3. **amplifier** : réseaux de comptes inauthentiques qui partagent les liens.

Aujourd'hui, la détection intervient surtout à l'étape 3, quand la campagne est déjà visible. **eidolon vise l'étape 1**, puis remonte vers l'étape 3 à partir des domaines détectés.

## La solution en une phrase

Une **sentinelle** qui surveille l'apparition de nouveaux domaines, repère ceux qui ressemblent à un média français, vérifie s'ils republient du contenu reformulé, puis un **module de coordination** qui identifie les comptes partageant leurs liens de façon synchronisée.

## Les briques du projet

> **Version interactive : https://paquitopg.github.io/eidolon/architecture-interactive.html** (lien n'est pas valide quand le repo est en privé : aller voir [`docs/architecture-interactive.html`](docs/architecture-interactive.html)). Survol pour voir les liens, clic pour le détail de chaque brique (outils, techniques DISARM, moment de préparation), filtres par étage. Source : [`docs/architecture-interactive.html`](docs/architecture-interactive.html).

```mermaid
flowchart TB
    subgraph SRC1["Sources : domaines et presse"]
        CT["Certificats TLS<br/>Certificate Transparency"]
        AFNIC["Données .fr Afnic<br/>nouveaux .fr, J+1"]
        REF["Liste de référence<br/>médias, institutions, partis"]
        RSS["Flux RSS presse<br/>nationale et locale"]
    end

    subgraph E1["Étage 1 · Sentinelle des faux médias"]
        I1["Ressemblance du nom<br/>filtre rapide sur tout le flux"]
        I3["Contenu reformulé<br/>D3lta vs flux RSS"]
        I2["Ressemblance visuelle<br/>capture + modèle de vision"]
        I4["Infrastructure<br/>rafales, hébergeur"]
        S1["Score expliqué<br/>contribution de chaque indice"]
        I1 -->|candidats| I3 & I2 & I4
        I3 & I2 & I4 --> S1
    end

    subgraph SRC2["Réseaux sociaux"]
        TG["Telegram<br/>chaînes publiques"]
        BS["Bluesky<br/>flux Jetstream"]
    end

    subgraph E2["Étage 2 · Coordination des comptes"]
        COL["Collecte ciblée<br/>posts contenant une URL signalée"]
        J1["Co-partage<br/>URL synchronisées"]
        J2["Copier-coller<br/>D3lta"]
        J3["Rafales<br/>dates de création"]
        J4["Centralité<br/>super-diffuseurs"]
        S2["Score de coordination<br/>par groupe de comptes"]
        COL --> J1 & J2 & J3 & J4
        J1 & J2 & J3 & J4 --> S2
    end

    subgraph OUT["Sorties et usage"]
        FICHE["Fiche par domaine<br/>captures, extraits comparés"]
        GRAPHE["Graphe des comptes<br/>identifiants pseudonymisés"]
        STIX["Export STIX 2.1<br/>techniques DISARM-FR"]
        OCTI[("OpenCTI<br/>doctrine VIGINUM")]
        AN(["Analyste<br/>décide, rien d'automatique"])
        VGS["Vigiscore<br/>VIGINUM · impact, hors eidolon"]
        AFU["Afnic<br/>piste · vérifier en priorité"]
        STIX --> OCTI --> AN
        OCTI -.-> VGS
        FICHE --> AN
        GRAPHE --> AN
        FICHE -.-> AFU
    end

    CT -->|nouveaux domaines| I1
    AFNIC --> I1
    REF --> I1
    RSS --> I3
    S1 -->|domaine signalé| COL
    TG & BS --> COL
    S1 --> FICHE & STIX
    S2 --> GRAPHE & STIX

    classDef viginum stroke:#e8401a,stroke-width:3px
    classDef bonus stroke-dasharray:6 4
    class I3,J2,STIX,OCTI,VGS viginum
    class VGS,AFU bonus
```

**Légende :** bordure vermillon = brique qui réutilise un outil ou un format de VIGINUM (D3lta, DISARM-FR, doctrine OpenCTI) ; pointillés = source à vérifier, ou usage hors eidolon. **Vigiscore** évalue l'impact d'une ingérence après sa détection : eidolon se place en amont ([analyse](docs/rapport-municipales-2026.md)). **Afnic** : piste pour lui indiquer quels `.fr` vérifier en priorité, comme lors de la campagne CopyCop des municipales 2026.

Briques transverses et bonus, hors du schéma :

| Brique | Rôle | Statut |
|---|---|---|
| Données VIGINUM (RRN, Portal Kombat, STIX) | Vérité terrain : RRN pour l'étage 1, Portal Kombat pour l'étage 2 (ses domaines n'imitent aucun média) | Disponible, voir `scripts/inventaire_donnees_viginum.py` |
| Évaluation | Rejeu historique RRN, découpé par catégorie de domaines, et volume d'alertes par jour ; chaînes Portal Kombat retrouvées | À préparer avant le hackathon |
| Journal des collectes | Trace de chaque collecte de l'étage 2 (délibération CNIL 2025-108) | J2 |
| Assistant d'analyse | Fiche DISARM rédigée par un modèle ouvert à partir des sorties | Bonus |
| Narratifs RU → FR | Mode traduction de D3lta sur les sites Portal Kombat | Bonus |

Détails : [docs/architecture.md](docs/architecture.md).

## Pourquoi ce projet

| Attente du challenge | Réponse d'eidolon |
|---|---|
| Identifier tôt | Détection au moment de l'enregistrement du domaine, avant l'amplification |
| Déterminer l'origine | Liens d'infrastructure entre domaines (rafales, hébergeur, bureau d'enregistrement) |
| Modéliser la propagation | Graphe de co-partage des comptes qui diffusent les liens |
| Volet « cyber » | Surveillance des journaux de certificats TLS, typosquatting |

Ce qui devrait parler à un jury institutionnel :

- **réutilisation des briques VIGINUM** : jeux de domaines publiés, outil D3lta, référentiel DISARM-FR, doctrine OpenCTI ;
- **neutralité** : on caractérise des comportements et des usurpations d'identité, jamais la véracité d'une opinion ;
- **sobriété en données personnelles** : l'étage 1 n'en traite quasiment pas ; l'étage 2 ne collecte que les publications contenant une URL déjà signalée (voir [docs/conformite-cnil.md](docs/conformite-cnil.md)) ;
- **souveraineté** : modèles ouverts exécutables sur place, pas d'appel à des API extra-européennes, code open source ;
- **analyste dans la boucle** : un score détaillé indice par indice, aucune action automatique.

## Évaluation prévue

- **Test sur des cas réels (RRN) :** sur les 637 domaines publiés par VIGINUM (créés entre 2022 et 2025), combien auraient été repérés, **par catégorie de domaines** (marques réelles sur extension exotique, mutations de slogans, médias inventés) ? Le fichier ne donne pas de date de signalement : le nombre de jours d'avance ne peut pas être calculé.
- **Volume d'alertes :** combien d'alertes par jour sur une journée réelle du flux de certificats, et combien confirmées par l'indice de contenu reformulé ?
- **Coordination (Portal Kombat) :** la méthode retrouve-t-elle les chaînes Telegram listées par VIGINUM ?
- **Démo en direct :** flux de certificats du jour, plus une rediffusion de données historiques (résultat garanti).

## Organisation du dépôt

> **Pour contribuer :** [docs/architecture-repo.md](docs/architecture-repo.md) est la carte du dépôt : pour chaque tâche du [TODO](TODO.md), où écrire ; pour chaque dossier, à quoi il sert. Chaque dossier a un README au même format (Tâches, Rôle, Lit, Écrit, Règle).

```
README.md                      ce fichier
TODO.md                        tâches, responsables, statuts
CLAUDE.md                      règles d'équipe pour Claude Code
src/eidolon/                   le produit : sources → indices → score → alertes (squelette)
  score/regles_v0.{py,toml}    score V0 (B06) : Evidence → Alert, et sa configuration (poids, seuil)
evaluation/                    chiffres d'évaluation, seul endroit où la vérité terrain est lue
app/                           interface analyste (vide tant que le front n'est pas choisi)
docs/
  contexte.md                  challenge, cadre juridique et institutionnel, menace observée
  donnees.md                   inventaire des ressources fournies et des sources externes
  certificats.md               certificats TLS et journaux Certificate Transparency : principe, usage, limites
  data/cppap.md                référentiel CPPAP des médias inscrits : provenance, méthode, résultats, limites
  data/cppap-quality.md        qualité du référentiel CPPAP
  data/press-lexicon.md        vocabulaire journalistique tiré des titres CPPAP
  data/lexicon-annotation-guide.md  guide d'annotation du lexique journalistique
  data/local-press-index.md    indice « commune + vocabulaire de presse » : interface et premiers résultats
  data/contrat.md              contrat de données Candidate → Evidence → Alert et fixtures communes
  architecture.md              les deux étages, indices, sorties, choix techniques
  architecture-repo.md         carte du dépôt : tâche → dossier, dossier → tâches, règles
  score.md                     score V0 (B06) : Evidence → Alert, poids et seuil configurables
  architecture-interactive.html  diagramme interactif des briques (publié sur GitHub Pages)
  index.md                     page d'accueil du site GitHub Pages
  rapport-municipales-2026.md  lecture du rapport VIGINUM : Vigiscore, campagne CopyCop, conséquences
  jury.md                      composition du jury et conséquences pour le pitch
  conformite-cnil.md           application de la délibération CNIL 2025-108
  plan.md                      préparation en amont / 3 jours sur place / répartition
  pistes-ecartees.md           idées étudiées et raisons de les écarter ou de les reporter
  questions-ouvertes.md        ce qu'il reste à trancher
scripts/
  inventaire_donnees_viginum.py   compte les domaines, comptes et techniques DISARM des rapports VIGINUM
  01_acquire_cppap.py ... 14_eval_local_press_index.py   référentiels : CPPAP, COG, lexique, indice commune + presse (voir docs/data/cppap.md)
  cppap_lib/                      normalisation, URL et PSL, noms de lieux, indice commune + presse
  run_cppap.sh                    reconstruit les référentiels hors ligne et lance les tests
tests/                            tests pytest (make installer ; make test) ; fixtures/ : petits jeux communs versionnés (contrat : fixtures/contract/)
```

## Démarrage rapide

```bash
make installer && make donnees && make test   # environnement, données de l'équipe, tests
make maj                                      # ensuite, après chaque fusion : tout mettre à jour d'un coup

# inventaire des données VIGINUM (vérité terrain)
git clone https://github.com/VIGINUM-FR/Rapports-Techniques.git data/viginum
python scripts/inventaire_donnees_viginum.py data/viginum
```

## Équipe

À compléter.
