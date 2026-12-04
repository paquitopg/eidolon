---
title: Finitions de l'interface analyste pour la démo jury (E01) - Plan
type: fix
date: 2026-12-04
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Finitions de l'interface analyste pour la démo jury (E01) - Plan

## Goal Capsule

- **Objective :** un membre du jury qui ouvre la démo (`make demo-jury SORTIES=data/evaluation/demo_dec1/front`, 412 domaines dont 12 faux sites fictifs) ne voit ni un chiffre faux, ni un chemin du serveur, ni une étiquette qui renvoie à un manque de l'API.
- **Means :** trois corrections ciblées repérées en parcourant chaque écran dans un navigateur (captures à 1440 px et 390 px) : compteur d'en-tête de la file, fraîcheur et chemin des revues exposés par `/api/sante`, lisibilité des étiquettes du graphe de coordination.
- **Autorité :** cette demande (finitions, sans framework ni dépendance nouvelle), puis [CLAUDE.md](../../CLAUDE.md) (vocabulaire « indice » / « piste », contrat T01 inchangé).
- **Arrêt :** s'arrêter et signaler si une correction exige de modifier `src/eidolon/contract.py` ou le format des sorties du pipeline.
- **Profil d'exécution :** une PR sur `fix/e01-finitions-demo`, partie de `fix/demo-jury-faux-fr` (PR #103, non fusionnée, qui introduit le statut « sous le seuil »).

---

## Product Contract

### Summary

Trois défauts visibles en démo, corrigés sans changer le contrat ni le score : le compteur de la file, la fraîcheur des données et le chemin des revues, les étiquettes du graphe de coordination.

### Problem Frame

Depuis la PR #103, seuls les domaines au-dessus du seuil sont « à examiner ». Or l'en-tête de la file affiche encore « 412 domaine(s) à examiner » alors que la carte voisine dit 12. La barre d'état et la vue d'ensemble affichent « horodatage de collecte non exposé par l'API » et « Dernière collecte : non exposée par l'API », alors que la date de première observation de chaque domaine est déjà lue par l'API. La vue d'ensemble affiche le chemin absolu du fichier de revues sur le serveur (`/home/onyxia/work/…`), sur une adresse ouverte au jury. Dans le graphe de coordination, le nom d'un domaine est barré par les liens qui passent dessous.

### Requirements

- R1. Sans filtre, l'en-tête de la file nomme ce que compte le nombre affiché (des domaines analysés), sans le présenter comme « à examiner ».
- R2. `/api/sante` donne la dernière observation connue (la plus récente des premières observations des alertes courantes) ; la barre d'état et la vue d'ensemble l'affichent, et gardent un libellé neutre quand elle manque.
- R3. `/api/sante` ne renvoie plus de chemin absolu du serveur pour le fichier de revues : chemin relatif à la racine du dépôt quand il y est, sinon le seul nom du fichier.
- R4. Les étiquettes de domaine du graphe de coordination restent lisibles par-dessus les liens.

### Scope Boundaries

- Pas de refonte de la vue mobile (tableau de la file coupé à 390 px) : c'est une refonte de mise en page, pas une finition.
- Les encarts « Extension backend requise » / « Extension future » restent : ils décrivent honnêtement ce que l'API ne fait pas, choix de la refonte E01.
- Pas de changement de score, de seuil, ni de libellé d'indice.

### Assumptions

- La « fraîcheur » utile au jury est la date de la donnée la plus récente lue, pas l'heure d'une collecte en direct (que l'interface ne revendique pas).

---

## Implementation Plan

### Key Technical Decisions

- KTD1. La dernière observation se calcule dans l'API à partir des résumés déjà mis en cache (`_toutes_les_alertes_resumees`, clé `d.empreinte`), pas dans le navigateur : un seul calcul par jeu de données, et la barre d'état n'a pas à charger la file. Governs R2.
- KTD2. Le chemin des revues est raccourci côté API (`config.RACINE`), pas masqué côté front : l'information ne quitte plus le serveur. Governs R3.
- KTD3. Le halo des étiquettes SVG utilise `paint-order: stroke` avec un trait de la couleur du fond : pas de dépendance, pas de calcul de placement. Governs R4.

### Implementation Units

#### U1. Compteur de l'en-tête de la file

- **Goal :** R1.
- **Files :** `app/web/src/File.jsx`.
- **Approach :** sans filtre actif, le libellé devient « domaine(s) analysé(s) » ; avec filtre, inchangé.
- **Test scenarios :** vérification à l'écran (capture de `#/file`) ; pas de test front dans le dépôt.

#### U2. Fraîcheur et chemin des revues dans `/api/sante`

- **Goal :** R2, R3.
- **Files :** `app/api/main.py`, `app/web/src/Coque.jsx`, `app/web/src/VueEnsemble.jsx`, `tests/test_app_api.py`.
- **Approach :** `sante()` ajoute `derniere_observation` (max des `observe_le` non nuls des résumés en cache, ou `None`) et renvoie `revues` relatif à `config.RACINE` quand c'est possible, sinon le nom du fichier. La barre d'état affiche « Données jusqu'au <date UTC> » (ou le libellé actuel si `None`) ; la vue d'ensemble remplace « Dernière collecte : non exposée » par « Dernière observation » et cette date.
- **Test scenarios :**
  - fixtures : `derniere_observation` égale au maximum des `observe_le` de `/api/alertes` ;
  - `revues` n'est pas un chemin absolu ;
  - sans alerte (dossier vide), `derniere_observation` vaut `None` et la réponse reste 200.

#### U3. Étiquettes lisibles dans le graphe de coordination

- **Goal :** R4.
- **Files :** `app/web/src/Coordination.jsx` (et `Propagation.jsx` s'il dessine ses étiquettes de la même façon).
- **Approach :** halo de la couleur du fond sous le texte des nœuds.
- **Test scenarios :** vérification à l'écran (capture de `#/coordination`).

### Verification

- `make test` limité à `tests/test_app_api.py` (la suite complète prend 45 min sur ce service ; elle a passé sur la branche de base).
- Front reconstruit, démo relancée, captures de `#/`, `#/file`, `#/coordination` relues.

### Risks

- La PR dépend de #103 : si #103 change avant fusion, rebaser.
