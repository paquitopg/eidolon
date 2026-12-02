# F03 — Cas d'étude sourcés

Documentation livrée par Arthur et Chiara, 2 décembre 2026. Cas historiques, non résultats du prototype. [Fiche détaillée et références primaires](https://docs.google.com/document/d/1wadepSf-bqTjkej0gSShHTLxDCS6DEap2xFZT0i64HM/edit).

## RRN / Doppelgänger

VIGINUM, rapport technique de juin 2023 : 355 domaines imitant des médias recensés entre juin 2022 et mai 2023, dont des imitations de grands médias français. Le corpus interne C01 de 637 domaines est un périmètre distinct. La ressemblance nominale et les changements d'extension sont des pistes ; noms inventés et domaines non observables limitent la couverture. Aucun rappel revendiqué avant C03/C04.

Source : [publication SGDSN RRN](https://www.sgdsn.gouv.fr/publications/maj-19062023-rrn-une-campagne-numerique-de-manipulation-de-linformation-complexe-et), rapport technique p. 13–14 (voir fiche détaillée).

## CopyCop

Le rapport VIGINUM sur les municipales 2026 décrit plus de cent domaines en .fr imitant la presse locale, opération lancée en février 2025, avec articles réécrits. L'Afnic a suspendu la plupart des domaines selon le rapport. Le drapeau commune + presse (A04/B02) est auxiliaire, jamais une alerte à lui seul ; des médias légitimes ont ces noms. Contenu et infrastructure peuvent compléter si disponibles. Liste exacte CopyCop non obtenue, aucun rappel revendiqué.

Source : [rapport municipales 2026, notes et référence](../rapport-municipales-2026.md), section 2.2.1 du rapport VIGINUM, p. 8–9 selon fiche F03.

## France Diplomatie (cas au sein de RRN)

Le rapport RRN illustre l'imitation historique `diplomatie[.]gouv[.]fm` du domaine légitime `diplomatie.gouv.fr` (rapport technique p. 14). Le référentiel institutions contient le domaine officiel. Le contrat conserve le domaine enregistrable et le nom d'hôte complet : la ressemblance doit être calculée sur ce dernier. CT peut observer un certificat pertinent ; Afnic ne couvre pas .fm. La fixture `gouv.fm` contient une observation fictive : ce n'est pas une détection historique mesurée.

Source : rapport RRN précité ; [contrat](../data/contrat.md) ; [référentiel](../../src/eidolon/reference/institutions.csv).

## Matriochka

VIGINUM, publication du 10 juin 2024 : campagne active depuis au moins septembre 2023, diffusion coordonnée de faux contenus et sollicitations de médias et fact-checkers. La sentinelle seule ne couvre pas les contenus sans domaine observable. L'étage 2 pourrait documenter la diffusion de liens et les co-partages sur données autorisées, sans attribution automatique.

Source : [publication SGDSN Matriochka](https://www.sgdsn.gouv.fr/publications/matriochka-une-campagne-prorusse-ciblant-les-medias-et-la-communaute-des-fact-checkers).

## Usage proposé pour le pitch

CopyCop pour le besoin de veille locale, France Diplomatie pour l'exemple institutionnel, RRN pour l'évaluation historique lorsque les métriques sont disponibles. Matriochka pour les limites. Aucun site suspect visité, aucun test de détection effectué dans F03 ; vérifier les chiffres contre les rapports originaux avant projection. Respecter [F02](../conformite-cnil.md). F04 reste à faire.
