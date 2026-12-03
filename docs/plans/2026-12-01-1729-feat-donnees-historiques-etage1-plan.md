---
title: Données historiques de l'étage 1 - Plan
type: feat
date: 2026-12-01
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

> **Plan réalisé, gardé pour mémoire.** La documentation de référence est dans [docs/](../index.md) ; l'état actuel dans [etat-projet.md](../etat-projet.md).

# Données historiques de l'étage 1 - Plan

## Goal Capsule

- **Objective :** avant le hackathon, l'équipe dispose (1) pour chaque domaine RRN connu, de la date à laquelle il est devenu visible dans les journaux de certificats, sans confusion avec un ancien propriétaire du nom, et (2) d'un ou deux jours réels et complets du flux de certificats, conservés hors du service Onyxia. Ces deux jeux permettent de chiffrer honnêtement l'étage 1 devant le jury (rappel sur RRN, alertes par jour) et de garantir la démo en rediffusion.
- **Means :** crt.sh interrogé domaine par domaine avec conservation de tous les certificats (KTD1), serveur certstream auto-hébergé enregistré en fichiers horaires (KTD3, KTD4), copie vers le S3 SSPCloud (KTD5).
- **Autorité :** cette conversation, puis ce plan, puis [docs/plan.md](../plan.md) et [docs/donnees.md](../donnees.md).
- **Arrêt :** s'arrêter et demander si le serveur auto-hébergé ne reçoit aucun certificat après 10 minutes, si le volume réel dépasse ~3 Go compressés par jour (disque du service : 9,8 Go), ou si l'écriture S3 échoue.
- **Profil d'exécution :** une seule PR ; l'enregistrement certstream démarre dès que U3 et U4 tournent, sans attendre la fusion.

---

## Product Contract

### Summary

Trois livrables : un script crt.sh qui garde tous les certificats de chaque domaine RRN (CSV et bundle STIX), un enregistreur du flux certstream auto-hébergé, et leur copie vers `s3://paquitop/eidolon/`. Les outils d'évaluation et de rediffusion sont spécifiés en fin de document mais ne sont pas construits ici.

### Problem Frame

L'évaluation de l'étage 1 repose sur deux mesures que le jury (VIGINUM, Inria) contrôlera : quelle part des domaines RRN la sentinelle aurait vue, et combien d'alertes elle produit par jour sur un flux réel. La première demande l'historique crt.sh, lent et instable (une requête sur trois en 502). Le script actuel ne garde que le plus ancien certificat ; or un nom racheté peut porter les certificats d'un ancien propriétaire, ce qui ferait paraître le domaine visible des années trop tôt. La seconde demande des jours réels du flux, que le serveur certstream public ne fournit plus (connexion acceptée, aucune donnée en 20 s, testé le 2026-12-01). Ces données doivent survivre au service Onyxia, dont seul `/home/onyxia/work` est persistant et qui peut être supprimé.

### Requirements

**Historique crt.sh**
- R1. Pour chaque domaine, toutes les dates d'émission de certificat renvoyées par crt.sh sont conservées, pas seulement la plus ancienne.
- R2. Le résumé par domaine donne le premier certificat émis à partir de la date de création (tolérance d'un jour), et le premier certificat tout court, pour qu'on voie les cas de rachat.
- R3. Les domaines du bundle STIX RRN absents du CSV sont ajoutés (11 domaines, dont `diplomatie.gouv.fm`), marqués par leur source et sans date de création.
- R4. La collecte peut être interrompue et relancée sans refaire les domaines déjà obtenus.

**Flux de certificats**
- R5. Le flux est enregistré en continu depuis un serveur certstream auto-hébergé, journaux classiques et journaux « statiques » compris.
- R6. Chaque entrée garde l'horodatage de réception, les noms de domaine, la date d'émission, l'émetteur et le journal source, en quantité suffisante pour rejouer une journée dans l'ordre.
- R7. Une interruption du service perd au plus l'heure en cours.

**Stockage**
- R8. Les sorties crt.sh et les fichiers horaires terminés sont copiés vers `s3://paquitop/eidolon/`. Rien n'est versionné dans Git (`data/` est déjà ignoré).

### Success Criteria

- Le résumé crt.sh couvre 648 domaines (637 du CSV + 11 du bundle), chacun avec un statut (certificats trouvés, aucun certificat, échec).
- Au moins 24 heures consécutives de flux sont présentes dans le S3, sans trou de plus d'une heure.

### Scope Boundaries

- Pas de calcul de score ni de ressemblance de noms : c'est l'indice 1 de [docs/plan.md](../plan.md).
- Pas de déploiement de l'enregistreur comme service Onyxia séparé : il tourne dans le service VSCode actuel (voir Risques).
- Pas de certificats complets (DER) : seuls les champs de R6 sont gardés.
- Considéré et non construit : déduplication à l'enregistrement d'un même certificat vu dans plusieurs journaux. Elle se fait à l'analyse et garder les doublons ne coûte que du volume ; à revoir si le volume dépasse la limite d'arrêt.
- Considéré et non construit : renouvellement automatique des identifiants S3 (expiration le 2026-12-07). Deux jours d'enregistrement tiennent avant ; l'échec de copie est visible dans le journal.

#### Deferred to Follow-Up Work

Voir l'annexe « Spécification de la suite ».

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Un fichier JSON brut par domaine, plus un résumé CSV recalculable.** Chaque réponse crt.sh est gardée telle quelle (champs utiles) dans `data/crtsh/<domaine>.json` ; le résumé est reconstruit à partir de ces fichiers. La reprise devient « le fichier existe », et toute règle future (autre tolérance, autre filtre) se recalcule sans réinterroger crt.sh. (session-settled: user-approved — préféré à « garder seulement le plus ancien certificat » : un nom racheté porte les certificats de l'ancien propriétaire.)
- KTD2. **Bundle STIX lu par les objets `domain-name`.** Le bundle n'a pas d'indicateurs, seulement 352 objets `domain-name`, dont 341 déjà dans le CSV. Les 11 restants incluent des sites légitimes (`change.org`) cités dans le rapport : ils sont collectés mais marqués `source=stix`, et l'exclusion des positifs se décide à l'évaluation. (session-settled: user-approved — ajout des domaines du bundle, dédoublonnés avec le CSV.)
- KTD3. **`certstream-server-go` v1.10.1, binaire Linux, sans Docker.** Il lit la liste de journaux de Google, gère les journaux statiques (vers lesquels Let's Encrypt migre) depuis la v1.9 et expose le même flux WebSocket que le serveur public. Pas de Docker dans le service ; le binaire est téléchargé dans `tools/` (ignoré par Git). (session-settled: user-directed — choisi plutôt que le serveur public calidog, qui ne renvoie plus de données.)
- KTD4. **Enregistreur Python, fichiers horaires `jsonl.gz`.** Un fichier par heure UTC (`data/certstream/AAAA-MM-JJ/HH.jsonl.gz`), fermé à chaque changement d'heure : une coupure ne perd que l'heure ouverte (R7). Seule dépendance hors bibliothèque standard : `websockets`, déclarée dans `requirements.txt`.
- KTD5. **Copie S3 par `aws s3 sync` périodique, pas dans l'enregistreur.** Le CLI `aws` et les identifiants du service sont déjà là (écriture testée sur `s3://paquitop/eidolon/`). Une boucle séparée synchronise `data/crtsh/`, le résumé et les fichiers horaires fermés toutes les heures ; une panne S3 n'arrête jamais l'enregistrement.
- KTD6. **Processus détachés (`setsid nohup`)**, avec journaux dans `data/`, pour survivre à la fin de la session Claude ; ils ne survivent pas à la suppression du service.

### High-Level Technical Design

```mermaid
flowchart LR
  CT[Journaux CT publics] --> CS[certstream-server-go<br/>localhost]
  CS -->|WebSocket| REC[enregistrer_certstream.py]
  REC --> H[data/certstream/jour/heure.jsonl.gz]
  CSV[NDD_RRN.csv] --> PC[premiers_certificats.py]
  STIX[bundle STIX RRN] --> PC
  CRT[crt.sh] --> PC
  PC --> J[data/crtsh/domaine.json]
  J --> R[data/rrn_certificats.csv]
  H --> SYNC[aws s3 sync horaire]
  J --> SYNC
  R --> SYNC
  SYNC --> S3[(s3://paquitop/eidolon/)]
```

### Assumptions

- ~~Le volume du flux se situe entre 0,5 et 3 Go compressés par jour.~~ Mesuré le 2026-12-01 : ~21 Go/jour bruts (44 journaux, ~4 800 certificats/s), ~4 Go/jour après dédoublonnage. Décision (session-settled: user-approved — choisi plutôt que garder seulement Let's Encrypt ou tout garder sur S3) : l'enregistreur garde la première apparition de chaque certificat (émetteur + numéro de série) et `scripts/sync_s3.sh` déplace vers S3 les heures fermées ; le disque du service ne garde que les deux dernières heures.
- Durée d'enregistrement ramenée à **36 heures** (session-settled: user-directed — choisi plutôt que deux jours : le hackathon est trop proche) : du 2026-12-01 17:39 UTC au 2026-12-03 06:00 UTC, arrêt programmé à l'heure ronde pour que la dernière heure soit complète.
- Le service VSCode reste allumé pendant ces 36 heures.

---

## Implementation Units

### U1. Collecte crt.sh complète et reprenable

- **Goal :** garder tous les certificats de chaque domaine et ajouter les domaines du bundle.
- **Requirements :** R1, R3, R4.
- **Dependencies :** aucune.
- **Files :** `scripts/premiers_certificats.py` (modifier), `scripts/test_premiers_certificats.py` (créer).
- **Approach :**
  1. Lire les domaines du CSV (`defang`, déjà dans `scripts/inventaire_donnees_viginum.py`) et les objets `domain-name` du bundle ; fusionner avec la source (`csv`, `stix`, `csv+stix`) et la date de création quand elle existe.
  2. Pour chaque domaine sans fichier `data/crtsh/<domaine>.json`, interroger crt.sh (nouvel essai sur 502, comme aujourd'hui) et écrire `id`, `not_before`, `issuer_name`, `name_value` de chaque certificat. Écrire d'abord dans un fichier temporaire puis renommer, pour qu'un arrêt brutal ne laisse pas un fichier tronqué pris pour un succès.
  3. Une réponse vide écrit un fichier avec une liste vide (statut « aucun certificat »), pour ne pas être réinterrogée à chaque relance.
  4. Un domaine qui échoue après tous les essais n'écrit pas de fichier (il sera retenté à la relance) mais une ligne dans `data/crtsh/echecs.log`, et la collecte continue au lieu de tout arrêter.
- **Patterns to follow :** `scripts/inventaire_donnees_viginum.py` (bibliothèque standard, docstring d'usage en tête).
- **Test scenarios :**
  - Fusion : un domaine présent dans les deux sources sort une seule fois, marqué `csv+stix`, avec la date du CSV.
  - Un domaine seulement dans le bundle sort sans date de création.
  - Reprise : un domaine dont le fichier JSON existe n'est pas réinterrogé.
- **Verification :** relancer après interruption ne refait aucune requête pour les domaines déjà présents.

### U2. Résumé par domaine

- **Goal :** produire `data/rrn_certificats.csv` à partir des fichiers JSON.
- **Requirements :** R2, R3.
- **Dependencies :** U1.
- **Files :** `scripts/premiers_certificats.py`, `scripts/test_premiers_certificats.py`.
- **Approach :** colonnes `domaine`, `source`, `cree_le`, `nb_certificats`, `premier_certificat`, `premier_apres_creation`, `emetteur_premier_apres_creation`, `statut`. « Après création » = `not_before` au plus un jour avant la date de création (Let's Encrypt antidate d'une heure et la date de création est au jour près). Sans date de création, `premier_apres_creation` reste vide. `statut` vaut `certificats`, `aucun certificat` (fichier vide), `échec` (pas de fichier, présent dans `echecs.log`) ou `non collecté` (ni l'un ni l'autre).
- **Test scenarios :**
  - Un domaine créé le 10/03/2022 avec des certificats de 2019 et du 10/03/2022 : `premier_certificat` = 2019, `premier_apres_creation` = 10/03/2022.
  - Un certificat daté du 09/03/2022 à 23 h pour une création le 10/03/2022 compte comme après création.
  - Un domaine sans certificat a `nb_certificats` = 0 et un statut qui le dit.
  - Un domaine présent dans `echecs.log` sans fichier JSON a le statut `échec` ; un domaine sans rien a le statut `non collecté`.
  - Les dates `JJ/MM/AAAA` du CSV sont lues comme jour/mois (pas mois/jour).
- **Verification :** le résumé a une ligne par domaine (648) et se régénère sans accès réseau.

### U3. Serveur certstream auto-hébergé

- **Goal :** un flux local de certificats en direct.
- **Requirements :** R5.
- **Dependencies :** aucune.
- **Files :** `tools/certstream/config.yaml` (créer), `scripts/certstream.sh` (créer : télécharge le binaire v1.10.1 si absent, vérifie sa somme de contrôle, le lance), `.gitignore` (ajouter le binaire).
- **Approach :** écoute sur `127.0.0.1` uniquement ; liste de journaux par défaut (Google) ; journaux classiques et statiques.
- **Execution note :** surtout de la configuration ; vérifier en faisant tourner, pas par des tests unitaires.
- **Test expectation :** aucun test unitaire — lancement à vérifier en direct.
- **Verification :** des certificats arrivent sur le WebSocket local dans la minute, y compris d'un journal statique Let's Encrypt.

### U4. Enregistreur horaire

- **Goal :** écrire le flux local en fichiers horaires rejouables.
- **Requirements :** R6, R7.
- **Dependencies :** U3.
- **Files :** `scripts/enregistrer_certstream.py` (créer), `scripts/test_enregistrer_certstream.py` (créer), `requirements.txt` (créer, `websockets`).
- **Approach :**
  1. Une ligne JSON par message : `recu` (horodatage local UTC), `domaines`, `not_before`, `emetteur`, `journal`.
  2. Changement d'heure UTC : fermer le fichier gzip et en ouvrir un nouveau.
  3. Déconnexion : reconnexion avec attente croissante, sans perdre le fichier ouvert.
  4. Une ligne de journal par heure avec le nombre de messages, pour voir les trous et le volume.
- **Test scenarios :**
  - Un message de certstream donne une ligne avec les cinq champs attendus.
  - Deux messages de part et d'autre d'une heure ronde vont dans deux fichiers, et le premier est un gzip valide une fois fermé.
- **Verification :** après une heure, un fichier fermé se relit en entier et le nombre de lignes correspond au journal.

### U5. Copie vers S3 et lancement

- **Goal :** mettre les données hors du service et démarrer les collectes détachées.
- **Requirements :** R8, R7.
- **Dependencies :** U1, U2, U4.
- **Files :** `scripts/sync_s3.sh` (créer), `docs/donnees.md` (ajouter l'emplacement S3 et la commande de relance).
- **Approach :** boucle horaire `aws s3 sync` de `data/crtsh/`, `data/rrn_certificats.csv` et des heures fermées vers `s3://paquitop/eidolon/` ; ne supprime jamais rien côté S3. Arrêter la collecte crt.sh en cours (ancien format) avant de lancer la nouvelle.
- **Test expectation :** aucun test unitaire — copie vérifiée en listant le bucket.
- **Verification :** après deux heures, le bucket contient au moins une heure de flux et les fichiers crt.sh déjà collectés.

---

## Verification Contract

| Contrôle | Quand |
|---|---|
| `python -m unittest discover scripts` | après U1, U2, U4 |
| Message reçu sur le WebSocket local dans la minute | après U3 |
| Fichier horaire fermé relu en entier | une heure après U4 |
| `aws s3 ls --recursive s3://paquitop/eidolon/` montre flux et crt.sh | deux heures après U5 |

## Definition of Done

- Les tests de U1, U2, U4 passent.
- Les trois processus (serveur, enregistreur, synchronisation) et la collecte crt.sh tournent détachés, avec leurs journaux dans `data/`.
- `docs/donnees.md` indique où sont les données et comment relancer.
- Aucun code d'essai abandonné dans le diff.

---

## Risks & Dependencies

- **Suppression ou redémarrage du service VSCode** : arrête l'enregistrement. Atténuation : fichiers horaires et copie S3 ; la relance est documentée. Si cela se produit, envisager un service Onyxia dédié (hors périmètre).
- **Identifiants S3 expirant le 2026-12-07 à 21 h** : la synchronisation échouera ensuite ; les fichiers restent sur le disque persistant jusqu'à un nouveau service.
- **crt.sh** : 502 fréquents et réponses énormes pour les domaines anciens très certifiés ; les nouvels essais existent déjà, les réponses volumineuses sont à surveiller.
- **Support des journaux statiques encore jeune** dans `certstream-server-go` : vérifier en U3 qu'ils produisent bien des entrées.

---

## Appendix

### Spécification de la suite (hors de ce plan)

À planifier une fois les données présentes :

- **Rediffusion** : lire une journée enregistrée dans l'ordre, à vitesse réelle ou accélérée, et y insérer les domaines RRN à leur heure de premier certificat. Sert la démo garantie de J3 (voir [docs/plan.md](../plan.md)).
- **Échantillon négatif** : tirer des domaines du flux enregistré, en excluant les domaines RRN et ceux de la liste de référence des médias.
- **Évaluation** : rappel de l'indice 1 sur les domaines RRN qui imitent un vrai média (catégorisation à faire), délai entre création et premier certificat, alertes par jour sur une journée réelle, déduplication des certificats vus dans plusieurs journaux.
- **Plafond de couverture** : part des domaines RRN sans aucun certificat, donc invisibles pour l'étage 1, à présenter au jury.

### Sources & Research

- crt.sh testé le 2026-12-01 : JSON fonctionnel avec nouveaux essais ; accès Postgres (`guest@crt.sh:5432`) fonctionnel en secours (19 s par requête).
- Serveur public `certstream.calidog.io` : page HTTP en 200, aucune donnée WebSocket en 20 s.
- `certstream-server-go` v1.10.1 (2026-09-13) : journaux statiques gérés depuis la v1.9.
- Bundle RRN : 352 `domain-name`, 341 en commun avec le CSV.
