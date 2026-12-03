# Plan de travail

> **Document historique (état au 1/12).** Plan d'avant le hackathon : la plupart des cases non cochées sont faites depuis (A05, A06, A08, B01, B04, D02, E02, E07). Pour l'état actuel : [etat-projet.md](etat-projet.md) et [TODO.md](../TODO.md).

Principe : **tout ce qui est lent, risqué ou dépendant d'un accès externe se fait avant le hackathon.** Sur place, on assemble, on fiabilise la démo et on soigne le pitch.

## Avant le hackathon

### Données
- [x] Lire le rapport VIGINUM sur les municipales 2026, en particulier la partie **Vigiscore** (grille d'impact en aval de la détection, pas de recouvrement : voir [rapport-municipales-2026.md](rapport-municipales-2026.md))
- [ ] Constituer la **liste de référence** des médias (nationaux, presse régionale et locale) et des institutions (`gouv.fr`), ainsi que les sites de **tous** les partis et candidats (cas `macronavecbournazel.fr`) : nom, domaine, logo
- [ ] Archiver les **flux RSS** de ces médias (corpus D3lta)
- [ ] Construire le **jeu de test historique** de l'étage 1 : domaines RRN (pas Portal Kombat, qui n'imite pas de médias : voir [architecture.md](architecture.md#score)) + date d'émission de leur premier certificat (crt.sh, requêtes lentes) + dates de création et de première détection
- [ ] Constituer un échantillon de **domaines non étiquetés** tirés du flux de certificats (jamais présentés comme des négatifs vérifiés)
- [x] Vérifier l'existence et le contenu des **données ouvertes Afnic** sur le `.fr` : voir [donnees.md](donnees.md)
- [x] **Archiver chaque jour** la liste Afnic des `.fr` créés (`AAAAMMJJ_CREA_fr.txt`), qui disparaît au bout de ~2 mois : `scripts/archiver_afnic.py`, depuis le 01/10/2026, sur S3
- [ ] Créer les **identifiants d'API Telegram** et tester la collecte sur les 27 chaînes Portal Kombat
- [x] Tester le **flux certstream** (serveur public) et préparer un plan B auto-hébergé : le serveur public ne renvoie plus rien, enregistrement en cours depuis un serveur auto-hébergé (voir [donnees.md](donnees.md#3-données-collectées-hors-git))

### Code
- [ ] Indice 1 (ressemblance du nom) + **premier chiffre de détection sur RRN**
- [ ] Encapsuler D3lta pour l'indice 3
- [ ] Export STIX 2.1 et test d'import dans une instance OpenCTI locale
- [ ] Premier graphe de co-partage hors ligne (étage 2)
- [ ] Squelette d'interface et Docker Compose

## Sur place (3 jours)

| Jour | Objectif |
|---|---|
| **J1** | Brancher les indices 1 à 4 de la sentinelle, score V0, fiches par domaine |
| **J2** | Brancher l'étage 2 sur la sortie de la sentinelle, graphe interactif, export STIX bout en bout ; démo en direct sur le flux du jour |
| **J3** | Fiabiliser la démo (rediffusion historique garantie + direct en bonus), chiffres d'évaluation, diapositives (dont conformité CNIL), répétition du pitch |

## Répartition indicative

À adapter quand l'équipe sera connue :

- **Sentinelle** : flux de domaines, ressemblance des noms, infrastructure, évaluation RRN
- **Contenu et vision** : D3lta, corpus RSS, captures et modèle de vision
- **Coordination** : collecte Telegram et Bluesky, graphe, score (au moins une personne dédiée dès la préparation ; sinon, garder ce module en bonus avec seulement la version historique)
- **Produit et pitch** : interface, export STIX / OpenCTI, conformité, diapositives

## Démo cible (5 minutes)

1. Un domaine apparaît dans le flux de certificats → la sentinelle le signale, fiche avec capture et contenu reformulé mis en regard de l'original.
2. Le module de coordination montre les comptes qui partagent ses liens et leur synchronisation.
3. Export STIX → import dans OpenCTI.
4. Chiffres clés : « sur les domaines RRN qui imitent un vrai média, X % auraient été repérés » et « N alertes par jour pour un analyste, dont M confirmées par le contenu reformulé ». (Pas de « jours d'avance » : le fichier RRN ne donne pas de date de signalement.)

## Pitch : conséquences de la composition du jury

Analyse détaillée : [jury.md](jury.md). Ce qu'il faut préparer :

- [ ] **Évaluation honnête** : résultats RRN découpés par catégorie de domaines, plus le volume d'alertes par jour sur une journée réelle du flux de certificats (VIGINUM, Inria)
- [ ] **Diapositive « eidolon détecte, Vigiscore évalue l'impact »** (VIGINUM ; voir [rapport-municipales-2026.md](rapport-municipales-2026.md))
- [ ] **Étage 2 défendable devant un spécialiste des réseaux** : fenêtre de co-partage estimée sur les données, comparaison à un modèle nul (horodatages permutés) (CNIL / CNRS)
- [ ] **Exemples exacts et sourcés** sur Doppelgänger et Matriochka : un cofondateur de CheckFirst est dans le jury
- [ ] **Diapositive conformité** et réponses prêtes : pseudonymisation, conservation, réidentification, journal des collectes (CNIL)
- [ ] **X et Facebook** : présenter l'accès chercheurs du DSA (art. 40), instruit par l'Arcom, comme la voie d'extension (Arcom)
- [ ] **Diapositive « ce qui est nouveau »** face aux outils de typosquatting existants : ciblage des médias et des candidats, contenu reformulé (D3lta), export DISARM-FR / OpenCTI (Thales, Atos, Sahar)
- [ ] **Souveraineté concrète** : déploiement sur Onyxia / SSPCloud, licence EUPL, modèles ouverts sur place (DINUM, Élysée)
- [ ] **Exemple de démo** : `diplomatie.gouv.fm`, typosquat du site du ministère des Affaires étrangères tiré des données RRN (MEAE)
- [ ] **Réponse prête sur le deepfake audio** : pourquoi la piste a été écartée (pyannoteAI, CNIL)
