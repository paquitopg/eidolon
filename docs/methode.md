# Méthode

Ce que mesure eidolon, comment les indices se combinent, comment on l'évalue et sous quelles règles de conformité. Le format des enregistrements (`Candidate`, `Evidence`, `Alert`, `Revue`) est décrit dans [contrat.md](contrat.md).

Règle de lecture : une alerte est une **piste** pour un analyste. Aucun indice n'est une preuve d'usurpation, aucune valeur n'est une probabilité calibrée.

## Vue d'ensemble

```
sources (Afnic, certstream) → Candidate → indices → Evidence → score S7 → Alert → data/out/
```

Le code de la chaîne est dans [`src/eidolon/pipeline.py`](../src/eidolon/pipeline.py). Le calcul est échelonné, le score est parallèle :

1. **Indices peu coûteux, sur tout le flux** (`RAPIDES`) : B01 `nom`, B02 `commune_presse`, B03 `infra`.
2. **Indice coûteux, sur les candidats retenus** (`COUTEUX`) : B04 `contenu`. Un candidat est retenu si **au moins un** indice peu coûteux rend une Evidence « calculé » (un OU, pas le nom seul). Raison : médias inventés, slogans déformés et faux journaux locaux n'imitent aucun nom.
3. Pour un candidat non retenu, B04 écrit « non calculé » avec la raison « filtré », jamais « absent ».
4. Le score combine ensuite toutes les Evidence calculées ([`score/regles_corroboration.py`](../src/eidolon/score/regles_corroboration.py)).

Garanties de la chaîne :
- un indice qui plante donne « erreur » et la chaîne continue ; si tout un lot plante, l'indice est relancé domaine par domaine ;
- une Evidence est écrite **par nom d'hôte** : l'imitation est souvent dans le nom d'hôte (`diplomatie.gouv.fm`), pas dans le domaine enregistrable ;
- chaque Evidence porte un statut parmi `calculé`, `absent`, `non_calculé`, `erreur`. Ces quatre états ne sont jamais confondus avec un zéro ;
- aucun indice ne lit la vérité terrain (RRN, CopyCop, Portal Kombat, appartenance à la CPPAP comme étiquette).

Lancer la chaîne : `make pipeline` (dernière journée Afnic de `data/`) ou `python -m eidolon.pipeline --help`.

## B01 : ressemblance du nom

Code : [`src/eidolon/indices/nom.py`](../src/eidolon/indices/nom.py), version `b01-0.3.0`.

**Ce qu'il mesure.** Si un nom d'hôte reprend le nom d'un média ou d'une institution de référence : lequel, comment, avec quelle force. `valeur` (0 à 1) est la force du rapprochement. L'indice vise le **rappel** : un rapprochement faible est gardé, avec une valeur basse.

**Références comparées.**
- Médias CPPAP (domaines et titres), cible `dom:<domaine>` ou `titre:…`.
- Institutions (`src/eidolon/reference/institutions.csv`), cible `inst:<domaine>`.
- Médias étrangers (`src/eidolon/reference/medias_etrangers.csv`), cible `media:<domaine>`. Ce fichier n'a que son en-tête.
- Lieux du COG 2026, lexique de presse a priori (`seed-v0` de `cppap_lib`), dictionnaires web2 et Lexique 3.83 pour repérer les marques ambiguës.

**Types de correspondance et valeur** (posée a priori, non calibrée) :

| Correspondance | Valeur de base |
|---|---|
| même nom sur une autre extension, nom + extension, domaine officiel en sous-domaine, homoglyphe | 1,0 |
| même nom, autre graphie (tirets, accents) | 0,8 |
| distance d'édition | 1 − distance / longueur de la référence |
| marque entière + affixes reconnus | 0,5 + 0,4 × couverture ; × 0,7 si les autres segments ne sont pas des affixes reconnus |
| titre identique / titre à une modification | 0,55 / 0,5 |
| nom entier en sous-domaine | 0,55 |

Modulateurs : × 0,5 si la référence est ambiguë (courte, lieu, terme de presse, mot du dictionnaire), sauf si le domaine officiel entier est reproduit ; × 0,5 si seuls des chiffres diffèrent ; × 0,9 si la correspondance passe par un alias. La distance d'édition ne s'applique qu'aux marques de 5 lettres et plus (1 modification jusqu'à 8 lettres, 2 au-delà).

Force dérivée de la valeur : `forte` ≥ 0,85, `moyenne` ≥ 0,60, `faible` sinon.

**Forces.**
- Compare des noms entiers, jamais une sous-chaîne quelconque (`bellemondeboutique.com` n'est pas retenu).
- Homoglyphes Unicode ramenés au latin avant le repli ; squelette ASCII (`rn`→`m`, `0`→`o`).
- `cible` désigne l'identité imitée : c'est elle que le score utilise pour la cohérence des identités.
- Explication lisible, avec « à nuancer » si la marque est ambiguë.

**Limites.**
- Les valeurs sont des conventions, pas des mesures.
- Les affixes génériques ont été écrits après avoir vu un extrait de CopyCop (commentaire dans le code) : CopyCop ne teste pas cette règle de façon indépendante.
- Sans dictionnaires, l'indice tourne en mode dégradé et le signale (`RuntimeWarning`, `absent` dans les versions). Mode strict pour toute mesure : `EIDOLON_RESSOURCES_STRICTES=1`.
- Ne voit pas un média inventé : c'est le rôle de B02, B03 et B04.

## B02 : caractère médiatique du nom (commune + presse)

Code : [`src/eidolon/indices/commune_presse.py`](../src/eidolon/indices/commune_presse.py), version `b02-0.2.0`. Ressources versionnées : [`src/eidolon/indices/b02_ressources/`](../src/eidolon/indices/b02_ressources/) (lexique, stoplist géographique, modèle n-grammes, `MANIFEST.json` avec les empreintes).

**Ce qu'il mesure.** À quel point un nom de domaine ressemble à un nom de média (`lejournaldemontreuil`, `actubretagne`), même s'il n'imite aucune marque. Un vrai journal local a, par construction, un nom de média : B02 n'est **jamais** une preuve.

**Méthode déterministe.**
1. Domaine enregistrable (PSL), repli, découpage aux tirets et aux chiffres.
2. Segmentation des mots collés par programmation dynamique : lexique médiatique (884 termes selon le manifeste), lieux du COG 2026, mots-outils, dictionnaires. Un mot courant plus long l'emporte (« informatique » n'est pas « info »).
3. Signaux pondérés (`POIDS` dans le code) : mot de presse non ambigu 0,55 ; ambigu 0,30 (0,40 si tout le nom est médiatique) ; diffusion 0,45 (tv, fm, tele : 0,35) ; lieu fort, pays, gentilé 0,25 ; portée 0,20 ; éditorial 0,15 ; structures et couverture en bonus ; commerce −0,40.
4. Plafonds : 0,55 sans mot de presse ; 0,70 avec des mots de presse ambigus seulement. Un lieu seul ne donne jamais de signal.
5. Force : `forte` ≥ 0,75, `moyenne` ≥ 0,50, `faible` ≥ 0,25 ; en dessous, « absent ».

**Branche ML, en union.** TF-IDF de n-grammes de caractères + régression logistique, recalculés en Python pur. Seuil 0,8799. Un nom retenu par le ML seul reste en force `faible` (valeur de 0,25 à 0,49) et n'est jamais retenu en contexte commercial. Désactivation explicite : `EIDOLON_B02_ML=0`. Un modèle demandé mais absent est une erreur. Carte du modèle : [`MODELE_ML.md`](../src/eidolon/indices/b02_ressources/MODELE_ML.md). Sur son test (labels faibles) : AP 0,5088, AUC 0,8506.

**Place dans la chaîne.**
- B02 fait passer un candidat à B04 sans dépendre de B01 : il voit les médias inventés.
- B02 **n'entre pas** dans l'indice d'usurpation et ne déclenche jamais d'alerte. Il peut seulement ouvrir une « piste média inventé » (voir le score).
- `cible` est toujours vide : B02 ne désigne aucune référence imitée.

**Limites.**
- Précision faible : de vrais médias ont exactement ce type de nom.
- Ne voit pas un média inventé sans mot de presse (`derleitstern`).
- Biais thématique du ML (sujets fréquents dans la CPPAP) ; négatifs d'entraînement présumés, non vérifiés (Afnic et certstream ne sont pas une population bénigne).
- Dictionnaire absent ou d'empreinte différente : toujours signalé (avertissement, drapeau `ressources_incompletes`).

## B03 : infrastructure

Code : [`src/eidolon/indices/infra.py`](../src/eidolon/indices/infra.py), version `0.2.0`. Bibliothèque standard seulement.

**Ce qu'il mesure.** Deux faits de groupe, calculés sur toute la fenêtre du passage (`contexte["fenetre"]`) :
- **certificat partagé** : un même certificat (émetteur + numéro de série) couvre plusieurs domaines enregistrables. Au-delà de 5 domaines (`CERTIFICAT_MUTUALISE`), c'est un certificat d'hébergeur : compté dans les détails, pas comme indice ;
- **même nom sur plusieurs extensions** (`spiegel.ltd`, `spiegel.pics`), le schéma de RRN. Ignoré pour les étiquettes de moins de 4 lettres (`ETIQUETTE_MIN`).

**Valeurs.** Un fait : `faible`, 0,3. Les deux faits, ou le même nom vu sur une autre extension à moins d'une heure d'écart (rafale, `RAFALE_SECONDES = 3600`) : `moyenne`, 0,6. B03 ne dépasse jamais 0,6. `candidats_lies` liste les domaines reliés (50 au plus).

**Réglage.** Seuils choisis sur RRN 2022 seulement ([`evaluation/b03_reglage.md`](../evaluation/b03_reglage.md)) :
- bruit de fond : 4,81 % des candidats d'une heure de certstream déclenchent B03 (heure non étiquetée : un majorant, pas un taux de fausses alertes) ;
- rappel de B03 seul sur RRN 2023-2025, jamais vu au réglage : 1 / 285 ;
- sur 2022 : 291 / 352, chiffre optimiste par construction, à ne pas présenter comme une performance.

**Limites.**
- Ces faits sont fréquents chez des sites légitimes (marques qui se protègent, hébergeurs). Le code cite, pour une heure de certstream, ~33 000 domaines dans un certificat partagé et ~23 000 sur plusieurs extensions.
- Pas de RDAP ni de DNS : ni titulaire, ni hébergeur, ni bureau d'enregistrement.
- Un certificat générique (*wildcard*) masque les sous-domaines.
- B03 n'a pas de `cible` : dans le score, il corrobore n'importe quelle identité.

## B04 : contenu reformulé

Code : [`src/eidolon/indices/contenu.py`](../src/eidolon/indices/contenu.py), version `0.1.0`. Indice coûteux.

**Ce qu'il mesure.** La part des titres du site qui reprennent un article paru dans les 7 jours précédents (`FENETRE_JOURS`) chez un média de référence. Méthode de D3lta (VIGINUM), réécrite avec un modèle récent :
- **copier-coller** : ratio `rapidfuzz` ≥ 0,90 ;
- **reformulation** : sinon, cosinus `intfloat/multilingual-e5-base` ≥ 0,92.

La traduction (reprise d'un article étranger) n'est pas faite.

**Entrées.**
- Corpus : titres du corpus RSS (`data/rss/`, lu par `reference.charger.corpus_rss`) ; les articles du domaine du candidat sont écartés. Sans corpus : « non calculé ».
- Site : lecture de `/feed`, `/rss` puis `/`, titres seulement (50 au plus), 1 Mo et 10 s au plus. Adresses non publiques refusées, y compris après redirection ; la vérification et la connexion partagent la même résolution DNS.
- Moins de 5 titres lisibles (`TITRES_SITE_MIN`) : « non calculé (entrée manquante) ».

**Valeur.** `valeur` = part des titres repris. Sous 0,55 : « absent ». Force `faible` dès 0,55, `moyenne` dès 0,75, `forte` dès 0,85. `cible` = le média le plus repris ; `details` garde 10 paires au plus.

**Pourquoi ces seuils.** Réglés sur les médias de référence eux-mêmes, jamais sur RRN ou CopyCop. Les vrais médias se reprennent entre eux (dépêches) : selon le commentaire du code, médiane 0,20, 90e centile 0,55, maximum 0,70. L'indice ne signale qu'au-dessus de 9 médias sur 10.

**Limites.**
- Jamais calculé sur le flux réel à grande échelle. Dans le rejeu historique, il est désactivé (il visiterait aujourd'hui des sites d'hier).
- Seul le domaine enregistrable est lu, pas les autres noms d'hôte (`shortcut` noté dans le code).
- Un site vide ou une page d'hameçonnage ne reprend aucun article : l'absence de B04 ne prouve rien.

## Score S7 : règles par corroboration

Code : [`src/eidolon/score/regles_corroboration.py`](../src/eidolon/score/regles_corroboration.py). Paramètres : [`regles_corroboration.toml`](../src/eidolon/score/regles_corroboration.toml), version `score-c1.0.0`. C'est la seule méthode de score de la chaîne. Changer un paramètre impose de changer la version : elle part dans `Alert.versions["score"]` et dans `Alert.id_alerte`.

Tous les paramètres sont **posés a priori** et ancrés sur des cas lisibles. Aucun n'a été réglé sur une vérité terrain.

### Indice d'usurpation (0-100)

```
M = valeur de nom (B01)                         indice principal
C = 1 − (1 − 0,5 · infra) · (1 − 0,8 · contenu)  corroboration
indice_usurpation = 100 × [ 0,7 · M + 0,3 · C ]
```

- Une preuve principale seule plafonne à 70 (`plafond_principal = 0.70`).
- Une preuve positive en plus fait toujours monter l'indice.
- Les valeurs sont prises telles quelles, sans renormalisation. B03 plafonne à 0,6, donc le **maximum atteignable est 95,8** : 100 × [0,7 + 0,3 × (1 − 0,7 × 0,2)].
- « absent », « non calculé » et « erreur » n'apportent aucun point.
- B02 n'entre pas dans l'indice.
- Plusieurs noms d'hôte : pour chaque indice, l'Evidence calculée de plus forte valeur.

### Contributions

Valeurs de Shapley exactes sur l'identité retenue, arrondies au dixième au plus fort reste. Leur somme est exactement l'indice affiché et ne dépend pas de l'ordre des indices. Un indice à 0 n'en a pas. Exemple : nom 0,85 + contenu 0,85 donne 79,9, soit nom 59,5 et contenu 20,4.

### Cohérence des identités

Section `[identite]` : seul `nom` est « lié ». Deux Evidence de nom ne se corroborent que si elles visent la même identité (`Evidence.cible` ramenée au domaine : `dom:`, `inst:` et `media:` d'un même domaine se valent).
- L'indice est le maximum de la formule sur les identités possibles : ajouter une preuve ne le fait jamais baisser.
- Une divergence n'est pas comptée, mais elle est écrite dans l'explication (« identités divergentes, non comptées comme corroboration »).
- Cible inconnue : `cible_inconnue = "distincte"`, elle ne corrobore rien.
- B03 (sans cible) et B04 comptent pour toutes les identités.

### Couverture et borne haute

Le contrat n'a pas de champ pour la couverture : elle est écrite dans l'explication.
- « analyses réalisées : n/3 » (nom, infra, contenu), avec les indices non calculés (et leur raison), en erreur ou sans Evidence.
- **Borne haute** : ce que vaudrait l'indice si les indices inconnus trouvaient leur valeur maximale atteignable (`[valeur_max]` : nom 1,0, infra 0,6, contenu 1,0). Exemple : nom 0,90 seul donne 63, au plus 88,8.

### Décision d'investigation (`Alert.alerte`)

Distincte de l'indice. Il faut toujours un indice principal > 0, puis l'une des deux voies :

| Voie | Condition | Exemple |
|---|---|---|
| dossier corroboré | indice ≥ 75 (`seuil_investigation`) | nom 0,85 + contenu 0,85 → 79,9 |
| preuve unique forte | nom ≥ 0,90 (`seuil_preuve_unique.nom`) | nom 0,90 seul → 63, alerte |

Pas d'alerte, par exemple, pour nom 0,85 + infra 0,6 (68,5). B02, B03 et B04 ne déclenchent jamais seuls une alerte.

Conséquence pour le tri : une alerte « preuve unique forte » (63) peut avoir un indice plus bas qu'un candidat sous le seuil (68,5). Trier par `alerte`, puis par indice, et afficher la voie.

**Piste « média inventé ».** B02 ≥ 0,75, aucun indice principal, et B03 ou B04 a trouvé quelque chose. L'explication la signale pour examen. Ce n'est **jamais** une alerte d'usurpation.

**Provenance.** L'alerte n'est « réel » que si le candidat et toutes ses Evidence le sont ; sinon « fictif ».

### Limites du score

- Une amélioration de cohérence n'est pas une amélioration démontrée de la précision.
- La voie « dossier corroboré » dépend de B04, qui n'a pas tourné à grande échelle.
- La cohérence des identités ne change rien aujourd'hui : B01 est le seul indice lié.

## Étage 2 : coordination et propagation

Code : [`src/eidolon/coordination/`](../src/eidolon/coordination/). Deux populations sur un même moteur de graphe, jamais mélangées. Sorties : liens statistiques entre entités, communautés, indicateurs descriptifs. Jamais un verdict, jamais un score individuel, aucun retour vers le score S7.

### Moteur D02 (`graphe.py`)

Entrée : événements `(entity_id, content_id, timestamp)`. Pour chaque paire d'entités ayant au moins 3 contenus communs (`minimum_contenus`), poids observé = Σ exp(−délai/τ) sur les contenus publiés dans la fenêtre. Modèle nul : 999 permutations des horodatages par entité et par jour UTC. Correction de Benjamini-Hochberg à 5 %. Communautés de Louvain (résolution 1, graine 42). Paramètres par défaut : fenêtre 3 600 s, τ 600 s. Ils sont exploratoires, non calibrés.

### D02 éditorial : entre domaines signalés

`coordination/pipeline.py`, `similarite.py`, `collecte_rss.py` ; scripts `scripts/collecter_coordination.py` et `scripts/analyser_coordination.py`.
- Les publications des domaines signalés sont rapprochées par contenu : copier-coller (`rapidfuzz`) ou reformulation (`encoder_e5` de B04). Seuils du pipeline : 0,99 et 0,96.
- Contrôle NLI facultatif (`--nli`, `mDeBERTa-v3-base-mnli-xnli`) : veto si contradiction ≥ 0,80.
- Le collecteur RSS est hors ligne : il ne lit que des fichiers `<domaine>.xml` fournis, fictifs à ce jour.
- **Réel ou fictif.** Seuls des corpus fictifs ont été analysés. L'API [`app/api/coordination.py`](../app/api/coordination.py) n'accepte qu'un instantané de provenance « fictif » et sert par défaut l'exemple versionné `tests/fixtures/demo/graphe_coordination_fictif.json`.

### Propagation Bluesky (D04)

Script : [`scripts/propagation_bluesky.py`](../scripts/propagation_bluesky.py). API : [`app/api/propagation.py`](../app/api/propagation.py).

1. **Watchlist** (`watchlist.py`) : alertes S7 levées, plus éventuellement une liste historique autorisée ou une liste de l'analyste. Jamais l'ensemble des candidats.
2. **Collecte** (`collecte_bluesky.py`, `bluesky_auth.py`) : Jetstream (temps réel) ou `app.bsky.feed.searchPosts` (historique), en lecture seule. Un partage est une URL de facette, d'embed ou explicite ; une simple mention n'en est pas un ; aucun lien n'est visité.
3. **Minimisation** (`bluesky.py`) : événement hors watchlist jeté aussitôt ; DID pseudonymisé par HMAC ; aucun texte gardé (empreinte HMAC seulement) ; heure déclarée et heure d'observation séparées.
4. **Graphe** (`propagation.py`) : moteur D02 sur les partages, fenêtres 10, 30, 60 et 300 s fixées a priori, τ = fenêtre / 6. Republications et citations sans lien exclues des tests. Lecture par fenêtre : `donnees_insuffisantes`, `aucun_lien_significatif` ou `liens_significatifs`.

**Réel ou fictif.**
- Démonstration : `scripts/propagation_bluesky.py demo` sur un scénario **inventé** ([`tests/fixtures/bluesky/VERITE_TERRAIN.md`](../tests/fixtures/bluesky/VERITE_TERRAIN.md)), avec une clé publique réservée au fictif. L'API sert par défaut `tests/fixtures/demo/propagation_bluesky_fictif.json`. Ces résultats montrent que la chaîne fonctionne, rien sur sa performance réelle.
- Collecte réelle : refusée sans `EIDOLON_D04_COLLECTE_REELLE=1`, une clé `EIDOLON_CLE_PSEUDO` hors Git et une référence de validation `--f02`. Les jeux réels ne s'affichent qu'avec `EIDOLON_D04_AFFICHER_REEL=1` ; un jeu absent, expiré ou non autorisé renvoie une erreur, jamais la démonstration.
- Des collectes réelles ont eu lieu pendant le hackathon (Portal Kombat, RRN, alertes eidolon), dans un dossier local restreint, hors dépôt et hors S3. Aucune paire de comptes n'y partageait 3 URL : le test de coordination n'avait rien à tester. Ce n'est ni une validation, ni un résultat de « non-coordination ».

**Limites.** Collecte non exhaustive ; `createdAt` falsifiable ; actualité commune et robots de veille créent des liens sans coordination ; plusieurs fenêtres testées sans correction entre elles ; comptes passerelles qui republient sans l'URL invisibles.

## Protocole d'évaluation

Code : [`evaluation/`](../evaluation/). Règle absolue : **la vérité terrain (RRN, CopyCop, Portal Kombat) n'est lue que dans `evaluation/`**. `evaluation/` importe `eidolon`, jamais l'inverse. Les sorties vont dans `data/evaluation/`, jamais dans `data/out/`.

### Unité et étages

L'unité est un domaine, le jour où eidolon le voit. Le rejeu ne mesure que l'étage 1 au moment de la naissance du domaine (nom, certificat) : B04 y est désactivé.

### Étiquettes

| Type | Données | Statut |
|---|---|---|
| faux sites | RRN (VIGINUM), CopyCop (84 sites PROPAGIA en `.fr`) | vérifiés par la source |
| médias de référence | CPPAP | légitimes, mais **pas des négatifs vérifiés** |
| non étiquetés | autres domaines Afnic et certstream des mêmes jours | présumés ordinaires, jamais appelés « négatifs » |

### Découpage

| Partie | Faux sites | Usage |
|---|---|---|
| entrainement | RRN 2022 | régler (B03 y a été réglé) |
| validation | RRN 2023 | choisir un seuil, comparer des versions |
| test_rrn | RRN 2024-2025 | la campagne qui évolue |
| test_copycop | CopyCop, avec la botte de foin des mêmes jours | une campagne inconnue |

Règles :
1. Séparer par campagne et par date, jamais au hasard.
2. Régler sur le passé, mesurer sur la suite. Un test se regarde une seule fois.
3. Faux sites et non étiquetés viennent des mêmes sources et des mêmes jours.
4. Ce qui a servi à construire un indice est exclu de son test. Registre connu : RRN 2022 a réglé B03 ; un extrait de CopyCop a servi à écrire les affixes de B01 ; Afnic d'octobre 2026 et certstream du 2/12 13 h ont entraîné le ML de B02.

### Outils

- [`evaluation/rejeu.py`](../evaluation/rejeu.py) : `copycop` (84 sites, botte de foin : tous les `.fr` créés le même jour) ou `rrn` (domaines datés par crt.sh, sans botte de foin). Chaque journée passe seule dans la chaîne normale, sans réglage d'après les réponses. Un domaine CopyCop réenregistré est compté à part.
- [`evaluation/jeu_score.py`](../evaluation/jeu_score.py) : une ligne par domaine (valeurs des indices, étiquette 1 ou 0 = non étiqueté, partie).
- [`evaluation/b03_reglage.py`](../evaluation/b03_reglage.py) : réglage de B03 sur 2022, mesure sur 2023-2025 ([résultats](../evaluation/b03_reglage.md)).
- [`evaluation/c02_couverture.py`](../evaluation/c02_couverture.py) : visibilité des domaines RRN dans les journaux de certificats ([résultats](../evaluation/c02_couverture.md)). 641 / 648 domaines RRN ont émis un certificat ; 629 / 637 datés en ont un émis après leur création, en médiane le jour même. Seuls 2 / 648 sont en `.fr`. Ces chiffres viennent de crt.sh, pas du flux.

### Mesures et annonce

- **Rappel à budget** : faux sites parmi les *k* premiers domaines de leur journée (k = 10, 25, 50).
- **Précision** : seulement par relecture humaine.
- Toujours une fourchette (intervalle de Wilson à 95 %).
- Toujours préciser : étage 1 seulement, et les réserves du registre.

Aucun chiffre de rappel du produit n'est établi à ce jour.

## Conformité CNIL

Code : [`src/eidolon/conformite/`](../src/eidolon/conformite/). Cadre : RGPD. Les textes VIGINUM (délibération CNIL 2025-108, décret 2026-70) ne valent pas habilitation du projet. Ce document n'est pas un avis juridique.

**Minimisation.**
- Étage 1 : domaine normalisé, horodatage, source, référence comparée, valeurs des indices. Pas de WHOIS nominatif.
- CPPAP : colonnes `editeur` et `siret` retirées avant toute écriture (personnes physiques).
- B04 : titres seulement, jamais d'article entier, pas de contournement d'un refus.
- Étage 2 : collecte ciblée sur la watchlist, pseudonymisation dès la lecture, aucun texte conservé.

**Pseudonymisation** (`pseudonymisation.py`). HMAC-SHA-256, clé `EIDOLON_CLE_PSEUDO` (16 caractères au moins) dans `.env`, jamais dans Git. Code différent par plateforme, aucune table de correspondance. La pseudonymisation n'est pas une anonymisation : les données restent soumises au RGPD.

**Journal** (`journal.py`). Une ligne par passage de la chaîne dans `data/out/journal.jsonl`, y compris en cas d'échec : identifiant, dates, déclencheur, sources (nom, taille, empreinte), fenêtre, volumes, versions, expiration à 30 jours. Aucun nom de domaine : ils sont masqués jusque dans les messages d'erreur.

**Conservation.**

| Donnée | Plafond |
|---|---|
| candidats, Evidence, journal | 30 jours |
| corpus RSS (titres, chapôs) | 7 jours glissants, purge par `scripts/archiver_rss.py` |
| partages Bluesky réels | durée fixée par la validation F02 de la collecte |

**Purges à faire.** La purge automatique n'existe que pour le corpus RSS local. Deux copies y échappent. **Leur purge est une obligation du mainteneur, qui reste à faire tant qu'elle n'est pas faite :**
- `data/demo/` sur chaque machine qui l'a produite (copie figée du corpus RSS de la démonstration, que rien ne purge) ;
- le préfixe S3 privé `s3://paquitop/eidolon-prive/` (corpus RSS). Le miroir ne supprimait les jours anciens que sur le collecteur désigné ; la collecte est arrêtée, plus rien ne les supprime.

À vérifier aussi : la purge des jeux Bluesky réels et de leurs graphes (échéance du 2026-12-05 dans leur validation), et le retrait du texte de presse (pages Wayback) du préfixe public `s3://paquitop/eidolon/evaluation/`.

**Règles permanentes.** Aucune donnée, aucun secret, aucun `.env` dans Git. Données synthétiques toujours marquées « fictif ». Pas de qualification automatique « faux média » ; décision humaine ; pas de signalement ni de publication automatiques.

## Référentiels

Tous sont sur le S3 public `s3://paquitop/eidolon/` (lisible sans identifiants sur `https://minio.lab.sspcloud.fr`) et installés dans `data/` par `make donnees` ([`scripts/telecharger_donnees.py`](../scripts/telecharger_donnees.py)), vérifiés par SHA-256 contre `reference/MANIFEST.json`.

**Ils sont figés.** Les scripts qui les construisaient (`02_build_cppap`, scripts COG et lexique, `14`, `20`, `run_cppap.sh`) ont été supprimés. Pour changer de version, il faudrait réécrire la construction.

| Référentiel | Origine et licence | Version | Emplacement local | Utilisé par |
|---|---|---|---|---|
| CPPAP | data.gouv.fr, ministère de la Culture, Licence Ouverte 2.0 (« Ministère de la Culture – CPPAP ») | `20261130T160807Z` ; 26 796 enregistrements, 2 223 domaines enregistrables | `data/processed/cppap/<version>/` | B01, ML de B02 (entraînement) |
| COG | Insee, licence ouverte, millésime 2026 | 2026 | `data/processed/cog/2026/` (`geo_variants.parquet`) | B01, B02 |
| PSL | Public Suffix List, MPL-2.0 ; **pas sur le S3** : reprise au commit figé par `scripts/01_acquire_cppap.py` | commit `38e0f384d199` | `data/reference/psl/` | B01, B02, sources |
| Lexique de presse | B01 : liste a priori `seed-v0` de `scripts/cppap_lib/lexicon.py`. B02 : `lexique_media.csv` (dans Git) et stoplist géographique | `b02-0.2.0` (empreintes dans `MANIFEST.json`) | code et `b02_ressources/` | B01, B02 |
| Dictionnaire français | dérivé de Lexique 3.83, CC BY-SA 4.0 (attribution et partage à l'identique) | SHA-256 `481dd8eb…` | `data/reference/wordlists/lexique383/` | B01, B02 |
| Dictionnaire anglais web2 | non republié (droits non établis) ; reconstruit par `scripts/recuperer_ressources_b01.py` (lancé par `make donnees`) | SHA-256 `be41ad97…` | `data/reference/wordlists/web2/` | B01, B02 |
| Institutions | `src/eidolon/reference/institutions.csv`, dans Git, source vérifiée par ligne | 87 domaines | dépôt | B01, domaines officiels |
| Médias étrangers | `src/eidolon/reference/medias_etrangers.csv` | en-tête seul | dépôt | B01 |
| Flux RSS | `src/eidolon/reference/flux_rss.csv` : 80 flux publics, conditions à vérifier flux par flux | — | dépôt | `scripts/archiver_rss.py` |
| Corpus RSS | titres et chapôs de presse, **préfixe privé** `eidolon-prive/rss/`, non téléchargé par `make donnees` | 7 jours glissants | `data/rss/` | B04 |

Points d'attention :
- B01 et B02 lisent le dernier instantané PSL et CPPAP par ordre alphabétique.
- La CPPAP n'est ni une liste de négatifs vérifiés, ni un label de fiabilité. Un domaine ancien peut avoir été racheté.
- La version CPPAP de 2026 ne doit pas servir à juger une détection passée comme si elle avait été connue à l'époque.
- Vérifier la configuration évaluée : `python -I scripts/recuperer_ressources_b01.py --verifier`.
