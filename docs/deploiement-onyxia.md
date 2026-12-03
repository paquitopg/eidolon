# Déploiement sur Onyxia / SSPCloud (T05)

Faire tourner eidolon sur l'infrastructure publique française de l'Insee (SSPCloud, plateforme Onyxia), et savoir exactement ce qui vient encore de l'extérieur. Argument de souveraineté pour le jury (DINUM) : ne dire que ce qui est démontré (section 4).

## 1. Ce qui tourne déjà

- **La démo (T04) tourne sur un service Onyxia** (service VSCode de Paco) : `make demo-preparer` la veille, `make demo` le jour J, sans réseau. Voir [demo.md](demo.md). Pendant le gel, on ne touche pas à ce service.
- **Le stockage** est sur le S3 de SSPCloud (`minio.lab.sspcloud.fr`, seau `paquitop`).
- **La chaîne et l'API fonctionnent sans réseau** : testé le 3/12 dans un environnement sans aucun accès réseau, résultats identiques à un passage avec réseau (4 597 alertes, 22 985 Evidence).

## 2. Déployer sur un service neuf

Prérequis : un compte SSPCloud (gratuit pour l'enseignement supérieur et la recherche publics, avec l'adresse de l'établissement : https://datalab.sspcloud.fr).

1. **Catalogue de services → « vscode-python »**. Ressources : à aligner sur le service de démo (à confirmer avec Paco ; l'indice de contenu est réglé pour ~15 cœurs, voir `indices/contenu.py`).
2. Dans le terminal du service :

   ```bash
   git clone https://github.com/paquitopg/eidolon.git && cd eidolon
   make onyxia      # environnement Python, données et dictionnaires, front, une journée de pipeline, contrôle final
   make app         # interface sur le port 8000
   ```

   `make onyxia` enchaîne `make installer` (si les paquets ne se chargent pas, y compris après une installation
   interrompue), `make donnees`, la construction du front, `make pipeline` et `make verifier`. Il s'arrête à la
   première étape qui échoue ; relancé, il reprend où il en était (données déjà téléchargées gardées).
   Les services vscode-python n'ont ni `python3-venv` ni Node.js : `make onyxia` installe pip lui-même et télécharge
   Node dans `.node/`, sans sudo (section 3).
   `make verifier` se relance seul à tout moment : il contrôle Python, les données, les sorties, le front et l'API
   (sans ouvrir de port ni contacter l'extérieur) et dit quoi corriger. `--json` donne un rapport daté à garder
   comme preuve : `.venv/bin/python -I scripts/verifier_service.py --json > verification.json`.
   Indice de contenu (B04), facultatif : `.venv/bin/python -m pip install -e ".[contenu]"`.

3. **Ouvrir l'interface** : redirection du port 8000 de VSCode (comme pour la démo). Elle n'est alors visible que par la personne connectée au service.

Durée constatée par Paco pour recréer un service de démo : environ 15 minutes ([demo.md](demo.md), plan de secours).

**Essai du 3/12 (Omar, service vscode-python neuf, Python 3.12.3)** : `make verifier` → PRÊT à 16 h 11 UTC
(62 journées Afnic, dictionnaires, front, API ; journée du 01/12 : 4 805 domaines en 9 s). Deux blocages d'un service
neuf trouvés et corrigés en route : pas de `python3-venv`, pas de Node.js. La durée d'une installation d'un seul
tenant reste à mesurer (l'essai a été repris en plusieurs fois).

## 3. Ce qui vient encore de l'extérieur

À l'exécution (`make pipeline`, `make app`, `make demo`) : **rien**, une fois l'installation faite (démontré, section 1). Les dépendances extérieures sont toutes à l'installation ou à la collecte.

| Dépendance | Source | Quand | Hors SSPCloud | Remplacement possible |
|---|---|---|---|---|
| Paquets Python | PyPI | installation | oui | miroir ou paquets copiés sur le S3 |
| pip (get-pip.py) | bootstrap.pypa.io | installation, seulement si python3.X-venv manque (cas des services Onyxia) | oui | `sudo apt-get install python3.12-venv` |
| Node.js v22.12.0 | nodejs.org | construction du front, seulement si Node manque (cas des services Onyxia) | oui | front construit une fois, copié avec la démo |
| Paquets du front (npm) | registre npm | construction du front | oui | front construit une fois, copié avec la démo (déjà le cas en T04) |
| Données de l'équipe | S3 SSPCloud | `make donnees` | **non** | — |
| Public Suffix List | GitHub (commit figé) | `make donnees` | oui | copie sur le S3 |
| Dictionnaire anglais (web2) | GitHub (FreeBSD, commit figé) | ressources B01 | oui | non republié (droits non établis) : à garder tel quel |
| Dictionnaire français (Lexique 383) | S3 SSPCloud | ressources B01 | **non** | — |
| Modèle de l'indice de contenu (`intfloat/multilingual-e5-base`) | Hugging Face | premier calcul de B04 | oui | copie dans le préfixe privé du S3, chargée hors ligne (`data/models/`) |
| Listes Afnic | afnic.fr | collecte quotidienne | non (France) | — |
| Certificats (certstream) | journaux Certificate Transparency publics, via un serveur local | collecte | sources mondiales par nature | — |
| crt.sh | Sectigo | historique RRN (évaluation) | oui | hors produit |
| Corpus RSS | sites des médias | archivage A08 | non (médias français) | — |
| Wayback Machine | Internet Archive | évaluation seulement | oui | hors produit |

Aucun LLM, aucune API d'inférence : les indices B01 à B03 et le score sont des règles et une régression exécutée en Python pur ; le modèle de B04 tourne en local, sur le processeur.

## 4. Ce qu'on peut dire au jury

**Démontré :**
- la démo tourne sur Onyxia (SSPCloud, Insee) ; le stockage est sur le S3 de SSPCloud ;
- aucun LLM ni API d'inférence ; l'étage 1 et l'interface fonctionnent sans réseau, avec des résultats identiques ;
- redéploiement sur un service neuf documenté et réussi le 3/12 (section 2).

**Pas encore démontré (ne pas l'affirmer) :**
- installation sans aucun accès extérieur (PyPI, npm, GitHub, Hugging Face restent nécessaires à l'installation) ;
- adresse web publique de l'interface (non ouverte : accès à restreindre selon F02) ;
- accès au S3 maîtrisé (les archives brutes sont lisibles anonymement : à arbitrer, voir [conformite-cnil.md](conformite-cnil.md)).

## 5. Reste à faire

- [ ] Aligner les ressources du service (section 2) avec celles du service de démo.
- [ ] Copier le modèle de B04 dans le préfixe privé du S3 et le charger depuis là : plus de dépendance à Hugging Face.
- [x] `make onyxia` et `make verifier` (section 2).
- [x] Lancer `make onyxia` sur un service neuf : PRÊT le 3/12 (section 2).
- [ ] Mesurer la durée d'une installation d'un seul tenant et garder le rapport `--json`.
- [ ] Adresse web de l'interface : seulement avec l'accord de F02 (Chiara), et un accès restreint.
