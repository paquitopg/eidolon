---
title: eidolon
---

# eidolon

Détection précoce des sites qui usurpent l'identité de médias, et des réseaux de comptes qui les amplifient. Projet préparé pour le hackathon Artefact Adopt AI « Désinformation et souveraineté démocratique » (Challenge 1).

**→ [État du projet](etat-projet.md) : ce qui tourne, ce qui est mesuré, ce qui reste ouvert (3/12 au soir)**
**→ [Diagramme interactif des briques du projet](architecture-interactive.html)** (état du 2/12)

## Le produit

- [Architecture](architecture.md) : les deux étages, indices, sorties, choix techniques
- [Carte du dépôt](architecture-repo.md) : où écrire, qui possède quoi
- [Contrat de données](data/contrat.md) : `Candidate`, `Evidence`, `Alert`, `Revue`
- Indices :
  - [B01, ressemblance du nom](indice-nom.md)
  - [B02, commune + presse](indice-commune-presse.md)
  - B03, infrastructure : [réglage des seuils](../evaluation/b03_reglage.md)
  - B04, contenu reformulé : [réglage des seuils](../evaluation/b04_seuils.md), [README des indices](../src/eidolon/indices/README.md)
  - [B05, ressemblance visuelle](indice-visuel.md)
- [Score B06](score.md) : V0 et méthode par corroboration
- [Priorisation P](priorisation.md) et [second axe S8](second_axe.md) : options expérimentales
- [Graphe de coordination D02](graphe-coordination.md)
- [Parcours analyste](produit/parcours-analyste.md) et [scénario de démo en 5 minutes](produit/scenario-demo.md)
- [Démo hors ligne et ouverture au jury](demo.md) · [Déploiement sur Onyxia (T05)](deploiement-onyxia.md)

## Données et référentiels

- [Données](donnees.md) : ressources fournies et sources externes
- [Certificats](certificats.md) : certificats TLS et journaux Certificate Transparency, usage et limites
- [Référentiel CPPAP](data/cppap.md) : médias de presse inscrits, méthode et résultats ([qualité](data/cppap-quality.md))
- [Référentiel visuel A09](data/logos.md) : logos, wordmarks et favicons pour B05

## Évaluation

- [Protocole d'évaluation](evaluation-protocole.md) : découpage, registre « qui a vu quoi »
- [C02, couverture](../evaluation/c02_couverture.md) et [C04, volumes sur données réelles](../evaluation/c04_volume.md)

## Cadre

- [Conformité et éthique](conformite-cnil.md) : délibération CNIL 2025-108, écarts constatés (§ 10)
- [Contexte](contexte.md) : challenge, cadre institutionnel, menace observée
- [Rapport municipales 2026](rapport-municipales-2026.md) : Vigiscore, campagne CopyCop et conséquences pour eidolon
- [Jury](jury.md) : composition et conséquences pour le pitch
- [Exemples sourcés](pitch/exemples-sources.md)
- [Pistes étudiées](pistes-ecartees.md) · [Questions ouvertes](questions-ouvertes.md)

## Historique

Documents de préparation, gardés pour mémoire : [plan de travail](plan.md), [indice commune + presse v0.1](data/local-press-index.md), [étude du vocabulaire journalistique](data/press-lexicon.md), [guide d'annotation du lexique](data/lexicon-annotation-guide.md), [plans d'implémentation](plans/).

Code source : [github.com/paquitopg/eidolon](https://github.com/paquitopg/eidolon)
