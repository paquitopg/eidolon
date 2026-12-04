# D04 → D02 → E06 — Propagation sur Bluesky (étage 2)

**Question posée :** quels comptes Bluesky diffusent les URL des domaines signalés par l'étage 1, et certains les partagent-ils de façon synchronisée ? **Réponse produite :** des liens statistiques entre comptes pseudonymisés, à examiner. Jamais une conclusion de coordination malveillante.

État au 3/12/2026 : **implémenté et testé hors ligne sur un scénario fictif**. Collecte réelle **désactivée** tant que F02 ne l'a pas validée.

## Chaîne

| Étape | Brique | Code | Ce qu'elle fait |
|---|---|---|---|
| Watchlist | D04 | `coordination/watchlist.py` | Alertes S7 levées + dossiers S8 + liste analyste autorisée, normalisées par A07 (`normaliser_nom`, PSL figée). Jamais tous les candidats certstream. S7/S8 lus, jamais modifiés. |
| Collecte | D04 | `coordination/collecte_bluesky.py` | Jetstream V2 (temps réel) et `app.bsky.feed.searchPosts` (historique). Lecture seule, sans compte. |
| Filtrage, pseudonymisation | D04 + D03 | `coordination/bluesky.py` | Événement hors périmètre jeté immédiatement ; DID → `pseudonymiser` (HMAC, `EIDOLON_CLE_PSEUDO`) ; aucun texte gardé. |
| Graphe | D02 | `coordination/propagation.py` → `coordination/graphe.py` (inchangé) | Partages → `entity_id`, `content_id`, `timestamp` ; fenêtres 10, 30, 60, 300 s. |
| Journal, purge | D03 | `collecte_bluesky.ligne_journal`, `purger` ; écrit par `conformite.journal.ecrire` | Volumes, versions, empreinte de la watchlist ; aucun domaine ni identifiant. |
| Vue | E06 | `app/api/propagation.py`, `app/web/src/Propagation.jsx` | Onglet « Propagation Bluesky » (`#/propagation`). |

## Commandes

```bash
# Démonstration hors ligne (fixtures FICTIVES, aucun réseau, < 2 s)
.venv/bin/python -I scripts/propagation_bluesky.py demo            # → data/out/propagation/graphe_bluesky.json + journal.jsonl
make app                                                            # puis ouvrir « Propagation Bluesky »
# Sans calcul, l'API sert l'instantané fictif versionné tests/fixtures/demo/propagation_bluesky_fictif.json

# Régénérer le scénario fictif (déterministe)
.venv/bin/python -I scripts/generer_fixtures_bluesky.py

# Tests
.venv/bin/python -m pytest tests/test_propagation_bluesky.py -q

# Collecte réelle : APRÈS validation F02 seulement (refusée sinon)
EIDOLON_D04_COLLECTE_REELLE=1 EIDOLON_CLE_PSEUDO=… .venv/bin/python -I scripts/propagation_bluesky.py jetstream \
    --alertes data/out/alerts/AAAA-MM-JJ.jsonl.gz --s8 data/out/second_axe/AAAA-MM-JJ.jsonl.gz --duree 600 --f02 <réf>
EIDOLON_D04_COLLECTE_REELLE=1 EIDOLON_CLE_PSEUDO=… .venv/bin/python -I scripts/propagation_bluesky.py recherche \
    --alertes … --depuis 2026-11-01T00:00:00Z --jusqu-a 2026-12-03T00:00:00Z --f02 <réf>
.venv/bin/python -I scripts/propagation_bluesky.py analyser data/out/propagation/partages_*.jsonl.gz --provenance réel
# Affichage d'un instantané réel dans l'interface : EIDOLON_D04_AFFICHER_REEL=1 (sinon 422)
```

## Collecte

- **Jetstream V2** : `wss://jetstream.us-east.bsky.network/xrpc/network.bsky.jetstream.subscribeEvents`, `collections=app.bsky.feed.post` et `app.bsky.feed.repost`, `kinds=commit` et `account`. Pas de compte pour le flux live. Enveloppe V2 (`payload`, `seq`, `time`) et forme V1 (`time_us`, `commit`) acceptées. Reprise par curseur `seq` (inclusif, livraison au moins une fois → dédoublonnage), reconnexion avec attente exponentielle, curseur hors fenêtre (HTTP 400) → reprise au direct, trou compté. Durée et volume bornés.
- **searchPosts** : `domain`, `url`, `since`, `until`, `sort=latest`, `limit=100`, pagination par curseur, 429 (`Retry-After`) et 5xx réessayés, 401/403 → `authentification_requise`, 0 résultat → `aucun_resultat`, plafond de pages → `tronque`. **Vérifié le 3/12** par une requête vide sur un domaine inexistant : `api.bsky.app` répond **sans authentification** (200), `public.api.bsky.app` répond 403. Pas besoin de créer un compte aujourd'hui ; hôte paramétrable (`--hote`).
- **Ce qui compte comme partage** : URL d'une facette de lien, d'un embed externe (y compris `recordWithMedia`) ou URL explicite `http(s)://` du texte. Une mention « exemple.fr » sans lien n'en est pas une (`mention_sans_lien`). URL affichée tronquée (« … ») ignorée : la facette porte l'URL complète. Aucun lien n'est résolu ni visité (un raccourcisseur masque donc le domaine).
- **Types** : publication originale ; citation avec son propre lien ; republication native (`app.bsky.feed.repost`) ; citation sans lien. Les deux derniers sont rattachés à la publication d'origine **uniquement si elle est déjà dans le registre local** (sinon `republication_non_rattachee`), affichés, mais **exclus des tests de coordination** : ce ne sont pas des partages indépendants.
- **Suppressions** : suppression d'une publication (et de ses dérivés), mise à jour (liens recalculés), compte supprimé ou désactivé → partages retirés ; une création rejouée après suppression est ignorée.

## Données conservées (minimisation F02)

Par partage : compte pseudonymisé (DID stable, jamais le handle), publication pseudonymisée, URL normalisée + `content_id` (empreinte de l'URL), domaine, heure de publication **déclarée** (`createdAt`, falsifiable) et heure d'**observation** (relais Jetstream ou heure de collecte) séparées, source, type d'opération, type de partage, empreinte HMAC du texte (copier-coller exact ; le texte n'est pas gardé), provenance (`réel` / `fictif`, jamais mélangées). URL normalisée : https, sans `www.`, port, fragment, barre finale ni paramètres de suivi (`utm_*`, `fbclid`…), autres paramètres triés (deux articles `?p=12` et `?p=13` restent distincts). Fichiers `partages_…_expAAAAMMJJ.jsonl.gz`, conservation proposée **7 jours** (durée du « flux brut autorisé » de F02, **à valider**), purge à chaque collecte. Clé HMAC hors Git ; la démo fictive utilise une clé publique dédiée, refusée pour du réel.

## Méthode (D02 réutilisé tel quel)

`construire_graphe` : une première publication par compte et URL ; poids = Σ exp(−délai/τ) sur les URL partagées à moins de la fenêtre ; famille de tests fixée par le **minimum de 3 URL communes** (avant tout filtrage temporel) ; modèle nul = 999 permutations des horodatages **par compte et jour UTC** ; Benjamini-Hochberg à 5 % ; Louvain (résolution 1, graine 42). Fenêtres **10, 30, 60, 300 s fixées a priori**, τ = fenêtre / 6 (même rapport que D02 : 600/3600) ; aucun paramètre ajusté sur les résultats. Dates déclarées postérieures à l'observation (> 60 s) ou antérieures de plus d'1 h (Jetstream) exclues du calcul temporel.

Trois lectures par fenêtre : `donnees_insuffisantes` (aucune paire testable), `aucun_lien_significatif`, `liens_significatifs`. Pour chaque lien : URL communes et synchronisées, délai observé par URL, délais moyen et médian, poids observé contre poids nul, p ajustée, textes identiques. Par compte relié : degré, force (somme des poids), intermédiarité ; par communauté : taille, densité, liens internes, URL distinctes. **Indicateurs descriptifs ; pas de score global de coordination, aucun raccord vers S8.**

## Démonstration (scénario fictif, `tests/fixtures/bluesky/VERITE_TERRAIN.md`)

548 messages Jetstream V2 inventés : G1 (5 comptes, 8 URL, 1-8 s, textes copiés), G2 (4 comptes, 6 URL, 23-100 s), G3 (12 comptes, actualité commune dispersée), G4 (4 comptes qui republient G1 en rafale), isolés, bruit (likes, posts sans lien, autres domaines, mentions, URL tronquée, raccourcisseur), suppression, mise à jour, compte supprimé, citations, date antidatée, doublons de rejeu ; un second fichier pour le cas « données insuffisantes ».

| Fenêtre | Lecture | Paires testées | Liens | Communautés |
|---|---|---|---|---|
| 10 s | liens significatifs | 26 | 10 (G1) | 1 (5 comptes) |
| 30 s | liens significatifs | 26 | 12 | 2 (5 + 3) |
| 60 s | liens significatifs | 26 | 15 | 2 (5 + 4) |
| 300 s | liens significatifs | 26 | 16 (G1 + G2) | 2 (5 + 4) |

G3 est testé (paires à ≥ 3 URL communes) et ne produit aucun lien ; G4 (republications) n'en produit aucun ; le fichier « insuffisant » donne `donnees_insuffisantes` aux quatre fenêtres. Résultat **sur données inventées** : il montre que la chaîne fonctionne, pas sa performance sur des données réelles. Instantané identique octet pour octet d'un passage à l'autre.

## Collecte réelle du 3/12/2026 (validation F02)

**Autorisation :** « F02-D04 — Accord écrit de Chiara du 03/12/2026, transmis par Rose », tracée dans chaque ligne du journal. Conservation : jusqu'à la fin du hackathon, **purge au plus tard le 2026-12-05 00:00 UTC** des partages ET des graphes dérivés (`purger` les supprime ; l'API refuse un graphe expiré, HTTP 410). Clé HMAC propre au projet, hors Git (fichier local en mode 600), jamais affichée. Données et graphes réels dans un dossier local restreint (700/600) hors dépôt, jamais sur S3.

**Jeux (règles fixées avant la collecte, `evaluation/d04_jeux.py`) — jamais mélangés :**

| Jeu | Domaines | Règle |
|---|---|---|
| A-PK | 233 | tous les domaines enregistrables de la liste Portal Kombat de VIGINUM |
| A-RRN | 120 / 637 | ordre SHA-256(« d04-2026-12-03 \| domaine ») |
| B-EIDOLON | 155 | 150 / 789 alertes S7 de C04 (même ordre) + 5 dossiers S8 réels |
| JETSTREAM | 508 | réunion des trois jeux ; écoute bornée |

**Collecte et couverture :**
- `q` + `domain` : `q=<domaine>` ne renvoie que les publications dont le texte contient le domaine ; un mot de l'étiquette (`q=news`) ramène des publications où le lien n'est que dans une facette ou un embed (+16 sur 80 pour un domaine testé). On interroge donc le domaine et chaque mot de son étiquette (`termes_recherche`), puis on réunit. `q=*` est refusé (400).
- **Sans authentification, la page suivante (curseur) est refusée (403)** : une seule page de 100 publications par terme, non contourné ; domaines saturés comptés « tronqués ». Une pagination complète exige un compte : faite le 4/12, voir ci-dessous.
- Extension A-PK, méthode CooRnet : recherche par URL exacte (`url=`) des 553 URL trouvées ; aucune publication supplémentaire.

**Résultats (agrégats ; aucun compte ni publication) :**

| Jeu | Domaines interrogés / avec partage | Publications | Partages | Comptes | URL | Lecture D02 (60 s et les 3 autres fenêtres) |
|---|---|---|---|---|---|---|
| A-PK | 233 / 23 | 940 | 563 | 93 | 553 | données insuffisantes (0 paire à ≥ 3 URL communes) |
| A-RRN | 120 / 1 | 2 | 1 | 1 | 1 | données insuffisantes |
| B-EIDOLON | 155 / 1 | 1 | 1 | 1 | 1 | données insuffisantes |
| JETSTREAM | 508 / 0 | 206 844 (15 min) + 30 142 (5 min) reçus | 0 | 0 | 0 | données insuffisantes |

A-PK, diffusion observée : 7 URL sur 553 partagées par au moins deux comptes, écart médian de 1 h 58 entre le premier et le deuxième partage ; 81 % des partages viennent des 10 comptes les plus actifs ; 560 publications originales, 3 citations. **Lecture :** une diffusion concentrée d'articles distincts par quelques comptes, pas un co-partage synchronisé d'URL identiques. Le test D02 n'a donc rien à tester ; les seuils n'ont pas été modifiés.

**Jetstream réel :** filtrage local de 237 000 messages sans rien conserver hors watchlist ; reprise par curseur vérifiée (une coupure volontaire + 16 coupures réseau → exactement un doublon par reconnexion, curseur inclusif) ; après relèvement du délai de keepalive (`ping_timeout`), une seule reconnexion (volontaire) en 5 min. Aucune publication de la watchlist pendant l'écoute : mises à jour et suppressions vérifiées sur fixtures seulement.

**Ce que ces résultats démontrent, et non :**

| Niveau | État |
|---|---|
| Démonstration synthétique | Faite (scénario fictif, réseaux retrouvés, actualité commune et republications sans faux lien) |
| Fonctionnement sur données réelles | Fait : collecte, filtrage, pseudonymisation, journal, purge, graphes de diffusion et vue E06 |
| Validation sur une campagne documentée | **Non obtenue** : données insuffisantes pour le test de coordination (troncature sans authentification, comportement de diffusion de Portal Kombat) |
| Performance de détection | **Non démontrée** ; un lien statistique, même observé, ne prouverait pas une malveillance |

### Collecte authentifiée du 4/12/2026 (même F02, mêmes domaines, même période)

Compte Bluesky de l'équipe, mot de passe d'application saisi en local (`scripts/connexion_bluesky.py`, saisie masquée) ; seule la session est stockée (mode 600, hors Git), jamais le mot de passe. Client `coordination/bluesky_auth.py` en **lecture seule** : seule `app.bsky.feed.searchPosts` est autorisée, écriture et `chat.bsky.*` refusées dans le code ; renouvellement de session (`refreshSession`) ; plafonds de requêtes et de durée. Même clé HMAC que la première collecte, même date de fin (`--meme-periode`) : les jeux `*-AUTH` se comparent aux premiers jeux réels, conservés comme référence. **La pagination est acceptée une fois authentifié** : 0 refus, 0 domaine tronqué.

| Indicateur | A-PK | A-PK-AUTH | A-RRN → A-RRN-AUTH | B-EIDOLON → B-EIDOLON-AUTH |
|---|---|---|---|---|
| Pages interrogées | 606 | 2 345 (dont 1 685 recherches par URL) | 241 | 322 |
| Publications retrouvées | 940 | 5 080 | 2 → 2 | 1 → 1 |
| Partages retenus | 563 | 1 765 | 1 → 1 | 1 → 1 |
| Comptes pseudonymisés | 93 | 276 | 1 → 1 | 1 → 1 |
| URL distinctes | 553 | 1 685 | 1 → 1 | 1 → 1 |
| Domaines tronqués | 5 | 0 | 0 → 0 | 0 → 0 |
| Paires de comptes avec ≥ 1 URL commune | 4 | 35 | 0 | 0 |
| … avec 2 URL communes / ≥ 3 (testables) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Liens significatifs, communautés (60 s et les 3 autres fenêtres) | 0, 0 | 0, 0 | 0, 0 | 0, 0 |

**Réponse :** non, l'augmentation du corpus (×3) ne permet pas de tester la coordination. Aucune paire de comptes ne partage plus d'une URL (seuil : 3, inchangé). A-PK-AUTH : 33 URL partagées par au moins deux comptes sur 1 685, écart médian de 18 min entre le premier et le deuxième partage ; 76 % des partages viennent des 10 comptes les plus actifs. La diffusion Portal Kombat observée sur Bluesky est faite d'articles distincts publiés par des comptes différents, pas de la même URL relayée par plusieurs comptes. Ce n'est pas un résultat de « non-coordination » : c'est le signal de co-partage d'URL identiques qui est absent ; d'autres signaux (textes reformulés, comptes passerelles, rythmes de publication) seraient nécessaires et ne sont pas implémentés.

Minimisation appliquée après coup : un identifiant de clic (`ysclid`) restait dans une URL ; la liste des paramètres retirés a été étendue (`ysclid`, `ttclid`, `srsltid`…), les partages stockés renormalisés et les graphes recalculés avec les mêmes paramètres (résultats inchangés) ; les fichiers de partages remplacés ont été supprimés.

**Roska Bridge :** aucune liste de domaines publiée ; ses comptes passerelles Mastodon → Bluesky reprennent les contenus Pravda souvent **sans partager l'URL**. Une méthode fondée sur les URL partagées ne les voit pas : il faudrait comparer les textes (similarité approchée, qui exige de conserver les textes, à décider avec F02) ou les comptes passerelles (`*.ap.brid.gy`), hors périmètre aujourd'hui.

**Lancer l'interface sur les jeux réels :** `EIDOLON_D04_DOSSIER=<dossier restreint> EIDOLON_D04_AFFICHER_REEL=1 PYTHONPATH=src:. python -m uvicorn app.api.main:app`, puis Investigations → Propagation Bluesky → « Jeu de données ». Sans ces variables, seule la démonstration fictive est proposée ; un jeu réel demandé et absent, expiré ou non autorisé renvoie une erreur (403, 404, 410), jamais la démonstration.

## Jetstream — En direct (4/12/2026)

Même collecteur (`collecte_bluesky.ecouter`), même registre (dédoublonnage, suppressions, curseur, reconnexions), même clé, même périmètre F02, même échéance de purge. Ajouts minimes :
- `ecouter(..., rappel=, intervalle_s=5)` appelle un rappel pendant l'écoute et les reconnexions, puis une dernière fois (`terminee`) ;
- `coordination/direct.py` écrit à chaque rappel `etat.json` (statut, durée, événements reçus, débit moyen, partages, comptes, domaines, reconnexions, dernière actualisation), **même sans partage de la watchlist**, et `graphe.json` quand les partages changent ; écriture atomique (temporaire puis renommage) ;
- diffusion (comptes ↔ domaines, chronologie) mise à jour à chaque nouveau partage ; coordination D02 recalculée **au plus toutes les 60 s et seulement si de nouveaux partages testables sont arrivés** (ou en fin d'écoute, ou si une suppression retire un compte) ; mêmes fenêtres, seuils et permutations ;
- arrêt automatique avant l'échéance F02 (2 min de marge), quelle que soit la durée demandée.

Commandes (le front ne lance **jamais** de collecte) :
```bash
python -I scripts/propagation_bluesky.py jetstream-reel <options F02 habituelles> --live --duree 300   # jeu RÉEL « JETSTREAM-LIVE »
python -I scripts/propagation_bluesky.py live-fictif --dossier <dossier> --duree 120                  # rejeu PROGRESSIF FICTIF « demo-live »
```
Vue Propagation Bluesky : jeux marqués « EN DIRECT » ; relecture toutes les 5 s **uniquement** quand un tel jeu est sélectionné ; filtres, onglet, communauté et lien sélectionnés conservés ; statuts « connexion active », « reconnexion », « interrompue » (aucune actualisation depuis 30 s), « écoute terminée », et « données insuffisantes » pour la coordination. API en lecture seule : `GET /api/propagation/live?jeu=…`.

Validation : rejeu fictif (548 messages en 70 s, compteurs croissants, 3 calculs D02, statut final « terminée ») ; écoutes réelles bornées de 4 min (19 786 événements, ≈ 83/s, 0 reconnexion) et 90 s (6 974 événements) : 0 partage de la watchlist, compteurs actualisés toutes les 5 s, D02 calculé une seule fois (rien de neuf à tester).

## Limites

- Un lien statistique n'est ni une preuve de coordination ni de malveillance (actualité commune, robots de veille, reprises d'un compte source, ponts Bluesky ↔ Mastodon de type Bridgy Fed qui republient en vagues).
- Collecte non exhaustive : index de searchPosts, période d'écoute Jetstream ; absence de lien ≠ absence de coordination.
- `createdAt` déclaré et falsifiable ; l'heure d'observation de searchPosts est l'heure de collecte, pas de la publication.
- Plusieurs fenêtres testées sans correction entre elles (exploratoire) ; permutations intra-journée qui ne préservent pas les rythmes d'activité ; résolution des p-values limitée par le nombre de permutations.
- Copier-coller = égalité exacte d'empreintes, pas de similarité approchée (elle exigerait de garder les textes : à décider avec F02 ; D02/B04 le permettraient).
- Dates de création des comptes non collectées ; jamais déduites de la première publication observée.
- Rattachement des republications et citations limité aux données locales (aucune requête de résolution).
- Référence méthodologique : CheckFirst, *Roska Bridge* (juillet 2026). Le PDF (> 10 Mo) n'a pas pu être lu en entier ; seul l'article de présentation l'a été.
