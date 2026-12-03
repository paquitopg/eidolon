# eidolon

> *εἴδωλον* (eidōlon) : en grec, le double, l'image trompeuse qui imite le réel.
> Les faux médias sont des eidola : des copies faites pour être prises pour l'original.

**eidolon** détecte tôt les sites qui usurpent l'identité de médias (nationaux ou locaux), puis cartographie les réseaux de comptes qui les amplifient. Le résultat est un score expliqué et un export STIX 2.1 importable dans OpenCTI.

Projet préparé pour le **hackathon Artefact Adopt AI « Désinformation et souveraineté démocratique »**, *Challenge 1 : Détecter et caractériser des menaces informationnelles et cyber* (3 jours sur place, préparation en amont).

> **Statut :** la chaîne de l'étage 1 tourne de bout en bout sur une journée Afnic réelle (~4 600 domaines en un peu plus d'une minute) : sources → indices → score → interface analyste. L'étage 2 (coordination des comptes) est suspendu tant que la collecte n'est pas validée (voir [docs/conformite-cnil.md](docs/conformite-cnil.md)).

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

> **Version interactive : https://paquitopg.github.io/eidolon/architecture-interactive.html** (lien n'est pas valide quand le repo est en privé : aller voir [`docs/architecture-interactive.html`](docs/architecture-interactive.html)). Survol pour voir les liens, clic pour le détail de chaque brique (outils, techniques DISARM, moment de préparation), filtres par étage.

```mermaid
flowchart TB
    subgraph SRC["① Sources"]
        AFNIC["Afnic<br/>nouveaux .fr, J+1"]
        CT["certstream<br/>certificats TLS, temps réel"]
        REF["Référentiels<br/>CPPAP, médias étrangers,<br/>institutions, COG"]
        RSS["Corpus RSS (A08)<br/>80 flux, 7 jours, S3 privé"]
    end

    CAND["Candidate (A07)<br/>un par domaine enregistrable"]

    subgraph E1["② Étage 1 · indices, calcul échelonné"]
        subgraph RAP["Peu coûteux · tout le flux"]
            I1["Nom (B01)<br/>marques, extensions, variantes"]
            I5["Commune + presse (B02)<br/>cppap_lib"]
            I4["Infrastructure (B03)<br/>certificat partagé, même nom<br/>· appoint"]
        end
        OU{"au moins un<br/>indice signale ?"}
        subgraph CHER["Coûteux · candidats retenus"]
            I3["Contenu reformulé (B04)<br/>méthode D3lta, e5 · appoint"]
            I2["Visuel (B05)<br/>capture, P2"]
        end
        I1 & I5 & I4 --> OU
        OU -->|oui| I3 & I2
        OU -.->|non : non calculé, filtré| S1
    end

    S1["③ Score V0 (B06)<br/>indice d'usurpation 0-100, seuil 90<br/>contribution de chaque indice"]

    subgraph OUT["④ Sorties"]
        DOUT[("data/out/<br/>Candidate, Evidence, Alert")]
        APP(["Interface analyste<br/>file d'alertes, fiche, revue<br/>FastAPI + React"])
        STIX["Export STIX 2.1<br/>DISARM-FR, P1"]
        OCTI[("OpenCTI")]
    end

    subgraph E2["Étage 2 · coordination des comptes (suspendu)"]
        COL["Telegram, Bluesky<br/>posts contenant une URL signalée"]
        S2["Co-partage, copier-coller,<br/>rafales, centralité"]
        COL --> S2
    end

    AFNIC & CT --> CAND --> I1 & I5 & I4
    REF --> I1 & I5
    RSS --> I3
    I1 & I5 & I4 & I3 & I2 --> S1
    S1 --> DOUT --> APP
    DOUT --> STIX --> OCTI
    S1 -.->|domaine signalé| COL
    S2 -.-> STIX

    classDef viginum stroke:#e8401a,stroke-width:3px
    classDef bonus stroke-dasharray:6 4
    class I3,STIX,OCTI viginum
    class I2,STIX,OCTI,COL,S2 bonus
```

**Comment lire le schéma :**

1. **Sources** : chaque nouveau domaine (Afnic, certstream) devient un `Candidate`, un par domaine enregistrable, avec ses observations ([contrat](docs/data/contrat.md)).
2. **Calcul échelonné** (décision d'équipe du 2/12) : les indices peu coûteux tournent sur tout le flux. Un candidat signalé par **au moins l'un d'eux** (un OU, pas le nom seul : les médias inventés n'imitent aucun nom) passe aux indices coûteux, qui lisent le site. Pour les autres, ces indices sont « non calculé (filtré) », jamais « absent ».
3. **Score** : moyenne pondérée des indices qui comptent (25 % chacun). Un indice non calculé ou en erreur sort du total. Les **indices d'appoint** (infrastructure, contenu) renforcent quand ils trouvent quelque chose ; absents, ils sortent du total ; seuls, ils ne déclenchent jamais d'alerte ([score.md](docs/score.md)).
4. **Sorties** : l'analyste lit une file d'alertes et une fiche par domaine (indices, explication, paires de titres mises en regard) et décide. Rien n'est automatique, et aucune sortie ne dit « faux média ».

**Légende :** bordure vermillon = brique qui reprend un outil ou un format de VIGINUM (méthode D3lta, DISARM-FR, doctrine OpenCTI) ; pointillés = pas encore construit, bonus ou suspendu.

| Brique | Tâche | État |
|---|---|---|
| Sources Afnic et certstream → `Candidate` | A01, A07 | Fait |
| Nom, commune + presse, infrastructure | B01, B02, B03 | Fait |
| Corpus RSS et contenu reformulé | A08, B04 | Fait ([réglage](evaluation/b04_seuils.md)) |
| Visuel | B05 | Bonus (P2), non construit |
| Score V0 et chaîne de bout en bout | B06, T02 | Fait : `python -m eidolon.pipeline --jour AAAA-MM-JJ` |
| Interface analyste | E02-E04 | `app/` |
| Évaluation sur RRN (seuils réglés sur 2022, mesure sur 2023-2025) | C01-C06 | `evaluation/` |
| Export STIX, étage 2, score V1 | E07, D01-D03, B07 | P1, après validation F02 pour l'étage 2 |

Détails : [docs/architecture.md](docs/architecture.md). Carte du dépôt : [docs/architecture-repo.md](docs/architecture-repo.md).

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
src/eidolon/                   le produit : sources → indices → score → alertes
  pipeline.py                  chaîne de bout en bout (T02) : python -m eidolon.pipeline --jour AAAA-MM-JJ
  sources/                     Afnic et certstream → Candidate (A07)
  indices/                     un fichier par indice : nom, commune_presse, infra, contenu, visuel
  reference/                   référentiels et liste des flux RSS (A08)
  score/regles_v0.{py,toml}    score V0 (B06) : Evidence → Alert, poids, seuil, indices d'appoint
evaluation/                    chiffres d'évaluation, seul endroit où la vérité terrain est lue
app/                           interface analyste : API FastAPI (app/api/) et front React (app/web/)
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
make demo-preparer && make demo               # démo hors ligne : la veille, puis le jour J (docs/demo.md)

# inventaire des données VIGINUM (vérité terrain)
git clone https://github.com/VIGINUM-FR/Rapports-Techniques.git data/viginum
python scripts/inventaire_donnees_viginum.py data/viginum
```

## Équipe

À compléter.
