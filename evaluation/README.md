# evaluation/ : évaluation

| | |
|---|---|
| **Tâches** | C01 à C06 |
| **Rôle** | Mesurer le produit : catégories RRN (C01), couverture TLS (C02), rappel par catégorie (C03), alertes par jour (C04), revue manuelle (C05), comparaison des indices (C06). |
| **Lit** | `rrn_categories.csv` (C01 : 637 domaines RRN, catégorie, règle, notes), `data/rrn_certificats.csv`, `data/crtsh/`, `data/out/` |
| **Écrit** | des chiffres et rapports reproductibles |
| **Règle** | `evaluation/` importe `eidolon`, jamais l'inverse. C'est le seul endroit où la vérité terrain (RRN, CopyCop, Portal Kombat) est lue. Les seuils de B03 se règlent sur RRN 2022 seulement. Pour le score : réglage sur RRN 2022, choix du seuil sur RRN 2023 (validation), mesure une seule fois sur RRN 2024-2025 et CopyCop (C03). Protocole complet : [docs/evaluation-protocole.md](../docs/evaluation-protocole.md). |

| Script | Rôle |
|---|---|
| `rejeu.py` | A07b : rejoue CopyCop (avec la botte de foin des mêmes jours) et RRN (2022 réglage / 2023-2025 test) dans la chaîne T02 |
| `jeu_score.py` | jeu de domaines pour régler le score : valeurs des indices, étiquette, partie (entrainement, validation, test_rrn, test_copycop) |
| `collecte_wayback.py` | pages archivées (Wayback Machine) des faux sites et d'un échantillon de vrais médias : contenu, identifiants de suivi, mise en sommeil |
| `jeu_contenu.py` | mesures de contenu par domaine et texte par page, à partir de la collecte Wayback |
| `preparer_jeu.py` | livraison du jeu complet pour Data science (`data/evaluation/livraison.zip`, hors Git) |
| `annotation_c05.py` | outil proposé pour C05 (fichier à annoter à l'aveugle), utilisé seulement si ses responsables le retiennent |

### Démo (galop d'essai de l'interface analyste)

Jeu d'exemples pour répéter la présentation : 6 faux sites **inventés** (provenance « fictif ») qui imitent de vrais médias, scorés par toute la chaîne (B01-B05, S7, S8, juge Haiku), puis mêlés à une vraie journée de créations. Les sites restent des pages locales, jamais en ligne ; ils ne sont pas des mesures de détection (écrits en connaissant les indices).

**Pour ajouter un faux site : éditer `data/evaluation/demo_sites.json`** (domaine en `.fr`, média imité, contenu, certificat, logo), puis relancer la chaîne ci-dessous. C'est le seul fichier à modifier. Il contient des titres de presse : hors Git, sur le préfixe S3 privé (`make demo-faux-donnees` le copie, avec le jeu déjà scoré ; `make demo-faux-envoyer` renvoie les deux).

| Fichier | Rôle |
|---|---|
| `data/evaluation/demo_sites.json` | **définition éditable des faux sites** (hors Git) : domaine, `imite`, `nom_affiche`, `logo`, `certificat`, `titres`. Un bloc par site. |
| `demo_jury.py` | lit `demo_sites.json` et génère pages, logos, candidats et clé → `data/evaluation/demo_dec1/` |
| `demo_certificats.py` | émet de vrais certificats X.509 (autorité fictive) et en tire les observations certstream. Nécessite `cryptography`. |
| `demo_score.py <jeu>` | scoring complet (B01-B05, S7, S8, juge Haiku) → `<jeu>/sortie/` et `resultats.csv` (`.env` requis pour le juge) |
| `demo_montage.py` | mêle les 6 faux à 400 vrais domaines `.fr` sans alerte de l'instantané de démo (`data/demo/out`, Afnic et certstream, écrit par `make demo-preparer`) → `demo_dec1/front/` |

Enchaînement : `demo_jury.py` → `demo_certificats.py data/evaluation/demo_dec1` → `demo_score.py data/evaluation/demo_dec1` (une dizaine de minutes, réseau pour le juge) → `demo_montage.py`, puis `make demo-jury SORTIES=data/evaluation/demo_dec1/front`.

Sorties : `data/evaluation/` (hors Git). Rien de la démo n'est versionné : la définition et le jeu scoré sont sur le préfixe S3 privé ; les pages, logos et certificats se régénèrent.


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
