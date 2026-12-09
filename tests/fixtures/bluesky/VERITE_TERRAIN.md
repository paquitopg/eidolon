# Scénario FICTIF D04 — ce qu'il contient

Scénario fictif D04 (Bluesky) : comptes, domaines et publications inventés. Sert à lire la démonstration et à tester le moteur ; jamais une entrée du moteur.

- G1 amplification rapide : 5 comptes, 8 URL de fictif-veille-souveraine.fr et fictif-journal-libre.fr, délais 1-8 s ; 3 comptes publient le même texte (copier-coller).
- G4 republications natives : 4 comptes republient le premier message G1 en 2-8 s ; exclus des tests de coordination (pas des partages indépendants), visibles dans le biparti et la chronologie.
- G2 relais lents : 4 comptes, 6 URL de fictif-quotidien-patriote.fr, délais 23-100 s (visibles à 60/300 s, pas à 10 s).
- G3 actualité commune : 12 comptes, 3 URL de fictif-actu-continentale.fr, délais dispersés (moyenne 40 min).
- Isolés : 6 comptes, URL non partagées par d'autres.
- Citations : une citation sans lien d'une publication G3 (puis supprimée avec elle), une citation avec son propre lien ; une republication d'un original inconnu (non rattachée) ; une publication antidatée de 3 jours (date exclue des tests).
- Bruit : likes, posts sans lien, liens hors watchlist, mention sans lien, URL tronquée, raccourcisseur ; 1 suppression de publication, 1 mise à jour, 1 compte supprimé, doublons de rejeu.
- Watchlist attendue : fictif-veille-souveraine.fr (S7 + analyste), fictif-journal-libre.fr (analyste), fictif-quotidien-patriote.fr (analyste), fictif-actu-continentale.fr (S7), fictif-gazette-sans-partage.fr (S7, aucun partage).
- Cas « données insuffisantes » : jetstream_insuffisant.jsonl (3 comptes, 1 URL commune).
