# E01 — Parcours analyste, référence V0.6

Conception livrée le 2 décembre 2026 ; validation technique Kays/Omar et accès au document à confirmer. [Spécifications détaillées](https://docs.google.com/document/d/1pI5z-bqmMknBOrmkt9ot3l5rEpGnsF3RK37FSX19m1g/edit). [E03 Figma](https://www.figma.com/design/PIPnNOAGjiV7upXP5oz7i6?node-id=4-29) ; [E04 Figma](https://www.figma.com/design/PIPnNOAGjiV7upXP5oz7i6?node-id=22-72).

## Arbitrages validés

Thème clair, identité EIDOLON conservée (Inter, turquoise, ambre, navigation latérale et composants). E03 : Domaine → Score de priorité → Principaux motifs → Référence → Source → Observé le → Statut de revue ; action Ouvrir. Tri par score décroissant. Légende : « Le score priorise les alertes, il ne constitue pas un verdict. »

E04 : domaine neutralisé, provenance/date, score automatique 0–100 ou non scoré, statut humain séparé, indices avec état, force, référence, contribution, date/version et explication ; observations sourcées ; revue avec auteur obligatoire, note et éléments manquants facultatifs ; historique, retour et navigation précédente/suivante selon contexte. Champs selon [contrat V0.5](../data/contrat.md). Valeurs fictives dans la maquette ; extensions conditionnelles, pas de chiffres inventés.

## Statuts

- À examiner : aucune revue enregistrée, pas une décision.
- Confirmé : éléments étayant la suspicion, pas une preuve d'ingérence.
- À approfondir : vérification complémentaire identifiée.
- Écarté : éléments ne justifiant pas de retenir la piste à ce stade.
- Indéterminé : revue réalisée, éléments insuffisants pour conclure.

La dernière revue du candidat fait foi ; elle ne change pas le score. Distinguer une revue portant sur une ancienne version. Les états des indices (calculé, absent, non calculé, erreur) ne sont pas interchangeables.

## Recette à réaliser

Aligner l'ordre des colonnes et la légende ; vérifier états manquants, navigation, persistance, séparation fixtures/réel, accessibilité et domaines inertes. Respecter [F02](../conformite-cnil.md) pour les notes et auteurs. Aucun test applicatif exécuté dans la conception ; Kays et Omar doivent valider.
