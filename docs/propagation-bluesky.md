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

## Limites

- Un lien statistique n'est ni une preuve de coordination ni de malveillance (actualité commune, robots de veille, reprises d'un compte source, ponts Bluesky ↔ Mastodon de type Bridgy Fed qui republient en vagues).
- Collecte non exhaustive : index de searchPosts, période d'écoute Jetstream ; absence de lien ≠ absence de coordination.
- `createdAt` déclaré et falsifiable ; l'heure d'observation de searchPosts est l'heure de collecte, pas de la publication.
- Plusieurs fenêtres testées sans correction entre elles (exploratoire) ; permutations intra-journée qui ne préservent pas les rythmes d'activité ; résolution des p-values limitée par le nombre de permutations.
- Copier-coller = égalité exacte d'empreintes, pas de similarité approchée (elle exigerait de garder les textes : à décider avec F02 ; D02/B04 le permettraient).
- Dates de création des comptes non collectées ; jamais déduites de la première publication observée.
- Rattachement des republications et citations limité aux données locales (aucune requête de résolution).
- Référence méthodologique : CheckFirst, *Roska Bridge* (juillet 2026). Le PDF (> 10 Mo) n'a pas pu être lu en entier ; seul l'article de présentation l'a été.
