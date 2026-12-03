# src/eidolon/export/ : exports

| | |
|---|---|
| **Tâches** | **Hors MVP** (P1) : E07 (STIX), E08 (table DISARM-FR) |
| **Rôle** | Produire un bundle STIX 2.1 importable dans OpenCTI. |
| **Lit** | des `Alert` |
| **Écrit** | un bundle STIX |
| **Règle** | Chaque technique DISARM citée a une source. |

| Fichier | Tâche | Profil |
|---|---|---|
| `stix.py` | E07 | technique |
| `disarm.csv` | E08 | non technique : une ligne par indice et par technique DISARM-FR, avec la source |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).

## E08 — Référentiel et portée du mapping

Les sept associations (six techniques distinctes) reprennent le tableau [Indices](../../../docs/architecture.md#indices). Les intitulés anglais et identifiants sont vérifiés dans le [bundle officiel DISARM Red Framework v1.4 du 14 mars 2024](https://github.com/DISARMFoundation/DISARMframeworks/blob/f606bb0e1a38d821c6e496297bf8865e997ca5b4/generated_files/DISARM_STIX/DISARM.json), figé au commit `f606bb0e1a38d821c6e496297bf8865e997ca5b4` (CC BY 4.0, DISARM Foundation). Cette version contient notamment T0099.004, absent du bundle 1.3 examiné. Le référentiel [DISARM-FR de VIGINUM](https://github.com/VIGINUM-FR/DISARM-FR/tree/5244207738b28a9e99fdcf2de2a5bad2ff263ced) est une traduction française ; les [bundles historiques VIGINUM](https://github.com/VIGINUM-FR/Rapports-Techniques/tree/933c7332db292fe7a1f73a13058b19e1210b0b1a) corroborent les six identifiants, avec des variations d'intitulés (notamment Plagiarise Content). La v1.4 est canonique pour ce CSV, sans prétendre être la dernière version.

Arbitrages validés par Kays le 3 décembre 2026 : v1.4 et absence volontaire de mapping pour `commune_presse` (B02), signal contextuel non spécifique. Les associations décrivent des techniques potentielles, jamais un comportement confirmé. Une ressemblance, une reprise de contenu ou une infrastructure partagée ne suffit pas à établir une manipulation. E07 doit éviter les associations pour les indices absents, non calculés ou en erreur et dédupliquer les techniques ; l'intégration et l'import OpenCTI restent à tester par Kays. Les identifiants STIX natifs des bundles historiques ne sont pas nécessairement identiques à ceux de la Fondation : le CSV normalise les codes DISARM, pas les UUID STIX.
