# Architecture

Deux étages : la sentinelle (cœur du projet) et le module de coordination (deuxième étage, déclenché par la sentinelle). La sentinelle produit un **score expliqué indice par indice** et des **objets STIX 2.1** ; l'étage 2 produit des **liens statistiques expliqués** entre comptes pseudonymisés, sans score ni export STIX à ce stade.

**Périmètre du MVP** ([TODO.md](../TODO.md)) : la sentinelle, une file d'alertes expliquées et une revue humaine (confirmer / écarter / à approfondir / indéterminé). L'étage 2, l'export STIX et la ressemblance visuelle viennent ensuite (P1, P2). Aucun verdict automatique : une alerte est un **indice d'usurpation** soumis à un analyste.

Cette page décrit ce que fait le produit. Pour savoir où se trouve le code et qui écrit quoi : [architecture-repo.md](architecture-repo.md). Ce qui tourne vraiment, ce qui est mesuré et ce qui ne l'est pas : [etat-projet.md](etat-projet.md).

## Étage 1 : la sentinelle des imitations de médias

### Entrées

- **Nouveaux domaines** : journaux Certificate Transparency (temps réel + historique), et, pour le `.fr`, la liste quotidienne Afnic des domaines créés la veille (voir [donnees.md](donnees.md)).
- **Liste de référence** des médias et institutions français : médias nationaux, presse régionale et locale, domaines `gouv.fr`, sites de tous les partis et candidats, avec leur nom, leur domaine et leur logo.
- **Corpus de référence** : flux RSS de ces médias (archiveur `scripts/archiver_rss.py` prêt ; corpus réel non vérifié, CGU flux par flux à valider par F02).

### Indices

| # | Indice | Méthode | Technique DISARM associée |
|---|---|---|---|
| 1 | **Ressemblance du nom** | Distance d'édition, homoglyphes, changement d'extension (`.ltd`, `.pics`, `.co.com`…), ajout de lettres (`spiegelr`, `20minuts`), génération des variantes à la manière de dnstwist. Comparer des **noms entiers**, pas des sous-chaînes : une recherche naïve donne 28 fausses alertes en une heure de flux (voir [certificats.md](certificats.md)) | T0099.004 *Impersonate Existing Media Outlet*, T0099.002 *Spoof/Parody Account/Site* |
| 2 | **Ressemblance visuelle** | Capture de l'en-tête dans un Chromium sans tête (Playwright), zones de logo repérées dans le DOM, comparées aux logos du référentiel A09 par le modèle siamois de Phishpedia ; en cas de doute, un modèle de vision juge « identique », « imitation » ou « sans rapport » ([indice-visuel.md](indice-visuel.md)). **Raccordé au pipeline** (contexte visuel) ; sans capture autorisée par F02, il reste « non calculé ». Référentiel A09 : 3 993 images distinctes livrées, couverture effectivement exploitable par B05 plus faible (logos seulement en SVG, notamment) et à chiffrer | T0099.004 |
| 3 | **Contenu reformulé** | Titres du site suspect comparés au corpus RSS des 7 derniers jours avec la **méthode de D3lta** (copier-coller, reformulation ; traduction reportée), modèle `multilingual-e5-base`. Les médias se reprennent entre eux : seule une part de titres repris au-dessus de celle des médias légitimes est un indice ([réglage](../evaluation/b04_seuils.md)) | T0084.002 *Plagiarize Content*, T0085.003 *Develop Inauthentic News Articles* |
| 4 | **Infrastructure** | Certificat partagé avec un autre candidat, même nom sur plusieurs extensions, création en rafale (moins d'une heure d'écart). Hébergeur et bureau d'enregistrement : non collectés (pas de RDAP ni de DNS, P1) | T0098.001 *Create Inauthentic News Sites*, T0013 *Create Inauthentic Websites* |

S'y ajoute un **drapeau « commune + vocabulaire de presse »** (`lejournaldemontreuil.fr`), implémenté dans `src/eidolon/indices/commune_presse.py` (B02, [indice-commune-presse.md](indice-commune-presse.md)). Il explique une alerte, mais ne la déclenche jamais seul : de vrais journaux locaux portent ce type de nom.

**Le calcul est échelonné, le score est parallèle** (décidé en équipe le 2/12) :

1. **Indices peu coûteux, sur tout le flux :** ressemblance du nom (B01), commune + presse (B02), infrastructure (B03 : 31 s pour une heure de certstream).
2. **Passage aux indices coûteux si au moins un indice peu coûteux signale le candidat** (un OU, pas le nom seul) : contenu reformulé (B04) et ressemblance visuelle (B05). Pour les autres candidats, ces indices sont « non calculé (filtré) », jamais « absent ». Pour la liste Afnic (~4 600 domaines par jour), le passage peut être plus large.
3. **Le score combine en parallèle tous les indices calculés**, poids renormalisés sur ceux qui comptent ([score.md](score.md)).

**S7** (corroboration, `score-c1.0.0`, `EIDOLON_SCORE=corroboration`) est implémenté à côté de V0 (méthode par défaut). Deux options implémentées, désactivées par défaut : la **priorisation P** (V1 par budgets, V2 par décisions en jeu) donne à B04 et B05 un budget par heure, au lieu de tous les retenus ([priorisation.md](priorisation.md), `EIDOLON_PRIORISATION=1`) ; le **second axe S8** signale les médias potentiellement inventés, qui n'imitent aucun nom ([second_axe.md](second_axe.md), `EIDOLON_S8=1`), et ses dossiers sont consultables dans l'interface.

Pourquoi pas le nom seul comme filtre : une partie des campagnes n'imite aucun nom de média (médias inventés de RRN, slogans déformés, faux journaux locaux de CopyCop) ; elles passent par l'infrastructure, l'indice commune + presse ou le contenu. Garde-fou : un indice fréquent chez des sites légitimes ne doit pas déclencher une alerte seul. C'est le cas de l'infrastructure (~5 % d'une heure de certstream, valeur au plus 0,6, donc 60/100 sous le seuil de 90) et de commune + presse (de vrais journaux locaux portent ce type de nom).

### Score

1. Version 0 (score-v0.9.0, par défaut) : règles pondérées et lisibles. Nom, visuel, contenu reformulé et infrastructure pèsent 25 % chacun ; un indice non calculé ou en erreur sort du total, un indice absent compte pour 0, sauf un indice d'appoint (l'infrastructure, le contenu), qui sort alors du total et ne déclenche jamais d'alerte seul. L'`indice_usurpation` (0 à 100) déclenche une alerte au-dessus d'un seuil, et chaque indice affiche sa contribution. Détail : [score.md](score.md).
   Une seconde méthode, **par corroboration** (score-c1.0.0, `EIDOLON_SCORE=corroboration`), corrige un défaut de V0 : une preuve d'appoint y fait baisser l'indice. Le choix de la méthode par défaut est en attente.
2. Version 1 : régression logistique calibrée, entraînée avec les domaines RRN comme positifs et des domaines tirés au hasard du flux de certificats (présentés comme non étiquetés, pas comme des négatifs vérifiés). L'objectif reste l'**explicabilité** : on affiche la contribution de chaque indice.

Un indice peut être calculé, absent (rien trouvé), non calculé (filtré avant, hors budget) ou en erreur : ces quatre cas sont affichés tels quels, jamais confondus avec un zéro.

**Portal Kombat ne convient pas comme positifs de l'étage 1.** Ses domaines n'imitent aucun média existant (`pravda-pt.com`, `altay-news.net`) : la ressemblance du nom ne les verrait pas, et le score apprendrait un autre phénomène. Une bonne partie des domaines datés a été créée dès 2013 ou 2018, bien avant la campagne : il n'y a pas d'enregistrement récent à détecter. Enfin, 140 des 371 entrées sont des sous-domaines, que les certificats génériques (*wildcard*) masquent dans les journaux Certificate Transparency. Portal Kombat reste la vérité terrain de l'**étage 2** (chaînes Telegram) et du bonus « narratifs traduits ».

Format commun des candidats, des indices et des alertes : voir [data/contrat.md](data/contrat.md).

### Sorties

- Fiche par domaine : score, indices, captures, extraits de contenu reformulé mis en regard de l'original.
- Objets STIX 2.1 (E07, `export/stix.py`) : `domain-name`, `indicator` avec `x_opencti_score`, `infrastructure` (groupes B03), relations vers les `attack-pattern` DISARM (E08). Pas d'objet `url`. Import OpenCTI non essayé.

## Étage 2 : le module de coordination (Bluesky)

> **État au 3/12 au soir.** Implémenté et testé **hors ligne, sur un scénario fictif** : watchlist (D04), collecteur Bluesky (D04), pseudonymisation et journal (D03), graphe de co-partage (D02), vue (E06). **Collecte réelle suspendue** tant que F02 ne l'a pas validée ([conformite-cnil.md](conformite-cnil.md)). Telegram est **hors périmètre**. Détail et limites : [propagation-bluesky.md](propagation-bluesky.md). Le D02 « éditorial » entre domaines signalés ([graphe-coordination.md](graphe-coordination.md)) reste une population distincte, sur le même moteur.

### Déclenchement

Uniquement à partir des **domaines signalés** par l'étage 1 : alertes S7 levées, dossiers S8, et éventuellement une liste historique autorisée fournie par l'analyste (`coordination/watchlist.py`, normalisation A07). Jamais l'ensemble des candidats certstream. Les scores S7/S8 sont lus, jamais modifiés ; **aucun raccord D02 → S8**. C'est à la fois un choix d'efficacité et de conformité : pas de surveillance large des réseaux sociaux.

### Collecte (D04)

- **Bluesky, temps réel** : Jetstream V2 (`app.bsky.feed.post`, `app.bsky.feed.repost`), filtrage local immédiat sur les URL de la watchlist, curseur, reconnexion, dédoublonnage, suppressions respectées. Pas de compte.
- **Bluesky, historique** : `app.bsky.feed.searchPosts` par domaine, URL et période ; sans authentification sur `api.bsky.app` (vérifié le 3/12) ; résultats non exhaustifs.
- Liens extraits des facettes, des embeds externes et des URL explicites du texte ; une simple mention n'est pas un partage ; aucun lien résolu ni visité. Publications originales, citations, republications natives et mentions distinguées ; republications et citations sans lien rattachées à l'original uniquement depuis les données locales.
- DID pseudonymisé dès la lecture (D03, HMAC) ; aucun texte conservé ; heure déclarée et heure d'observation séparées ; conservation proposée 7 jours (à valider par F02).
- Telegram, X et Facebook : hors périmètre.

### Indices

| # | Indice | État au 3/12 | Méthode | Technique DISARM associée |
|---|---|---|---|---|
| 1 | **Co-partage synchronisé** | Fait (fixtures) | Deux comptes reliés s'ils partagent la même URL dans une fenêtre de 10, 30, 60 ou 300 s (exploratoires, fixées a priori) ; moteur D02 : minimum 3 URL communes, modèle nul par permutations, Benjamini-Hochberg, Louvain. Republications exclues des tests | T0049.003 *Bots Amplify via Automated Forwarding and Reposting*, T0119 *Cross-Posting* |
| 2 | **Copier-coller** | Partiel (fixtures) | Égalité exacte d'empreintes HMAC des textes, par URL commune ; similarité approchée (D3lta, D02/B04) non branchée car elle exige de conserver les textes (F02) | T0084.001 *Use Copypasta* |
| 3 | **Création en rafale** | Non implémenté | Dates de création des comptes non collectées ; jamais déduites de la première publication | T0090 *Create Inauthentic Accounts* |
| 4 | **Rôle dans le graphe** | Fait (fixtures) | Communautés Louvain, degré, force, intermédiarité : indicateurs descriptifs | — |

### Sorties

- **Implémenté** : vue E06 « Propagation Bluesky » (comptes ↔ domaines, comptes ↔ comptes avec communautés, chronologie de diffusion ; explication de chaque lien) ; instantané `data/out/propagation/graphe_bluesky.json` ; journal des collectes. **Identifiants pseudonymisés uniquement.**
- **Futur, non construit** : score de coordination par groupe (aucun score global calibré à ce stade) ; objets STIX `user-account` / relations vers les domaines amplifiés (l'export STIX actuel ne contient ni compte ni groupe).

## Bonus (si le temps le permet)

- **Assistant d'analyse** : à partir des sorties des deux étages, un modèle de langage ouvert rédige une fiche d'analyse avec les techniques DISARM-FR et cite ses preuves. Évaluation possible sur les techniques des 4 bundles STIX (petit échantillon).
- **Suivi des narratifs traduits** : mode traduction de D3lta appliqué aux sites Portal Kombat (russe → français).

## Choix techniques (proposition)

| Besoin | Proposition | Remarque |
|---|---|---|
| Langage | Python | Écosystème D3lta, STIX, NLP |
| Ressemblance de noms | `rapidfuzz`, génération de variantes à la dnstwist | — |
| Captures d'écran | Playwright (Chromium sans interface) | Sandboxer les visites de sites suspects |
| Modèle de vision / langage | Modèles ouverts exécutables sur place (ex. famille Mistral) | Argument de souveraineté. B05 utilise pour l'instant un modèle fermé (Claude Haiku) par la passerelle de la sandbox, en option et à valider par F02 |
| Plongements multilingues | `sentence-transformers` avec `intfloat/multilingual-e5-base` (MIT, CPU) | Extra `[contenu]` |
| Duplication | Méthode de `d3lta` (VIGINUM) reprise dans `indices/contenu.py` | D3lta 1.0.2 exige Python ≤ 3.12 (TensorFlow 2.18) |
| Graphe | `networkx` ou `igraph` | — |
| Export | `stix2` (OASIS) | Vérifier l'import dans une instance OpenCTI de test |
| Interface | FastAPI + React (Vite) | Tranché (E02) : `make app` |
| Déploiement | Docker Compose | Reporté (T05) ; la démo hors ligne (T04) tourne sans, sur le service Onyxia qui l'a préparée ([demo.md](demo.md)) |
