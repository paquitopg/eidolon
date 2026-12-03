# F02 — Conformité et éthique : règles opérationnelles

Version 1 — 2 décembre 2026. Cadrage du prototype de hackathon, à valider avec les organisateurs et le responsable du traitement avant toute collecte personnelle réelle. Ce document n'est ni un avis juridique ni une certification CNIL.

## 1. Finalité et cadre applicable

EIDOLON aide un analyste à repérer des domaines ressemblant à des références officielles. Un score indique une priorité d'examen, pas une preuve d'usurpation, d'ingérence ou de fausseté. Le MVP repose sur les métadonnées de domaines et une revue humaine ; la coordination sociale et le contenu sont des extensions conditionnelles.

La [délibération CNIL 2025-108 du 6 novembre 2025](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000053459708) est un avis sur le projet de texte relatif à VIGINUM. Le [décret 2026-70 du 11 février 2026](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000053458618) constitue le texte adopté. Ces textes concernent VIGINUM, pas une habilitation de l'équipe EIDOLON ; leurs durées et obligations institutionnelles ne sont pas transposées automatiquement au prototype.

Pour tout traitement personnel, appliquer le [RGPD](https://eur-lex.europa.eu/eli/reg/2016/679/oj/fra) : finalité, minimisation et conservation (art. 5), base légale (6), catégories sensibles (9), information et droits (12–22), protection dès la conception (25), registre lorsque applicable (30), sécurité (32), analyse d'impact si risque élevé (35). Un domaine peut lui-même identifier une personne. La disponibilité publique ne dispense pas de ces exigences. Voir les [recommandations CNIL sur les données publiées sur Internet](https://www.cnil.fr/fr/recommandations-reutilisateurs-donnees-internet).

Avant tout traitement personnel réel : identifier le responsable, documenter la base légale et, si intérêt légitime envisagé, la nécessité et la mise en balance ; définir l'information (art. 13/14 et exceptions motivées), un contact pour les droits, les destinataires, sous-traitants, hébergement et transferts ; examiner la nécessité d'une AIPD. Aucune base légale n'est présumée acquise. Ne pas collecter ni inférer des opinions politiques, données sensibles ou profils individuels. Si ces données apparaissent incidemment, exclure l'enregistrement plutôt que le conserver. En l'absence de validation, utiliser des fixtures fictives.

## 2. Matrice des sources et décisions de collecte

Les décisions ci-dessous sont des règles de projet prudentes, non des autorisations juridiques générales. Distinguer licence des données, conditions du service, droit d'auteur et RGPD.

| Source / tâche | Décision pour le MVP | Données et conditions |
|---|---|---|
| Afnic Open Data (A01/A07) | Conditionnel, voie privilégiée | Liste quotidienne de domaines et date ; licence ouverte annoncée par l'Afnic, crédit et date de mise à jour ; pas de noms de titulaires WHOIS. Données personnelles éventuelles : validation préalable ou exclusion. |
| CT / crt.sh / certstream (A01/A07) | Conditionnel | Hôtes, date, provenance et métadonnées techniques strictement nécessaires ; exclure les champs de sujet identifiants ; vérifier conditions de chaque fournisseur, limites de débit et droits de redistribution. Journaux publics ≠ licence universelle. |
| CPPAP (A02) | Utilisable sous conditions de licence | Licence Ouverte 2.0 indiquée sur la fiche ; extraire titres/domaines utiles, citer producteur et date ; ne pas assimiler inscription à un label de fiabilité. |
| COG Insee (A02) | Conditionnel | Noms et codes géographiques ; vérifier la licence de l'édition exacte avant redistribution, citer millésime et Insee. |
| PSL et référentiels A04–A06 | Conditionnel | Respecter licences/amonts et attributions ; conserver noms organisationnels, hôtes, sources, dates ; pas de candidats individuels avant arbitrage. Vérifier la provenance des corpus dérivés. |
| RRN / Portal Kombat / bundles VIGINUM (C01/D02) | Conditionnel | Vérifier les droits du jeu exact et les champs personnels ; domaines et agrégats minimisés ; pas de réutilisation des identifiants de comptes réels dans la démo ; données historiques signalées comme telles. |
| RSS (A08) / D3lta (B04) | Corpus de 80 flux publics (`reference/flux_rss.csv`), CGU à vérifier flux par flux avant usage hors prototype | URL, titre, date et chapô (500 caractères au plus) seulement ; jamais l'article entier ; pas de contournement de paywall ni de blocage : un éditeur qui refuse notre robot (403) n'est pas dans la liste. Conservation 7 jours (voir section 4), copie sur un préfixe S3 privé, jamais dans le préfixe public. Vérifier séparément la licence du logiciel et des modèles utilisés par B04. |
| Telegram (D01/D02/D03) | Collecte réelle suspendue | CGU et conditions de licence limitent le scraping et les usages IA. Aucune collecte des 27 chaînes sans autorisation et validation du traitement ; graphe et journaux sur événements synthétiques. Pas de messages privés, abonnés, photos ni interactions. |
| Bluesky / Jetstream (D04) | Collecte réelle suspendue jusqu'à validation | API publique ne signifie pas réutilisation illimitée. Si autorisée ultérieurement, filtre de domaines signalés, fenêtre bornée, suppression des événements hors cible et respect des suppressions ; pas de stockage du flux entier. |
| Lecture du site suspect (B04) | Seulement les candidats signalés par un indice peu coûteux | `/feed`, `/rss` puis `/` : titres seulement (50 au plus), 1 Mo et 10 s au plus, sans JavaScript ni cookies ; adresses privées ou locales refusées, y compris après redirection ; pas de contournement d'un refus (403, mur de cookies) : « non calculé ». Les titres lus ne sont gardés que dans l'Evidence (10 paires au plus). À valider par F02. |
| Captures / visuel (B05) | Fixtures ou sites de test autorisés. **Écart au 3/12** : le code fusionné (PR #60) visite de vrais sites candidats ; il n'est pas encore branché dans la chaîne | Chromium sans tête avec bac à sable, contexte neuf par site, robots.txt respecté, adresses non publiques refusées, aucune capture écrite sur disque ; l'Evidence ne garde que des nombres et l'URL. Vérifier droits sur contenus/logos, restrictions d'accès, minimisation et diffusion ; pas de publication de captures réelles par défaut. **À valider par F02.** |
| Juge LLM des logos (B05) | Désactivé sans `LLM_SANDBOX_URL` et `LLM_SANDBOX_KEY` dans `.env` | En cas de doute (similarité 0,87 à 0,95), la zone de logo et le logo de référence sont envoyés à la passerelle LLM de la sandbox, puis au fournisseur du modèle (Google Vertex AI pour Claude) : **sous-traitant et transfert**, à inscrire au registre. Images de sites publics, pas de donnée personnelle attendue ; prompts et réponses hors des journaux. **À valider par F02.** |
| Référentiel visuel A09 (logos, favicons) | Paquet public : logos sous licence libre ; paquet restreint : images des sites officiels, sur le préfixe privé | Logos et favicons de 976 domaines CPPAP, A05 et A06 ; images des sites conservées 30 jours (`expires_at`) puis purgées ([logos.md](data/logos.md)). Dépôt du paquet restreint **à valider par F02**. |
| Pages archivées Wayback (évaluation, C03-C05) | Évaluation seulement (`evaluation/`), jamais une entrée du produit | Pages HTML brutes de faux sites connus et de vrais médias (`data/evaluation/wayback/pages/`), texte extrait jusqu'à 20 000 caractères par page. Ce sont des textes de presse : préfixe privé seulement. **Écart au 3/12 :** `pages.jsonl` et `jeu_complet.csv` sont sur le préfixe **public** (`s3://paquitop/eidolon/evaluation/dataset/`), décision de retrait reportée (Paco). Conservation à fixer par F02. |
| RDAP / DNS (B03, P1) | Conditionnel | Métadonnées techniques nécessaires seulement ; ne pas collecter contacts, emails, adresses ou titulaires ; respecter conditions et quotas du fournisseur. |

Sources (consultées le 02/12/2026) :
- [Afnic — données partagées](https://www.afnic.fr/produits-services/services-associes/donnees-partagees/), [CT — journaux](https://certificate.transparency.dev/logs/).
- [CPPAP — données ouvertes](https://www.data.gouv.fr/datasets/liste-des-publications-de-presse-et-des-services-de-presse-en-ligne), [COG 2026 — Insee](https://www.insee.fr/fr/information/8740222).
- [CPI L122-5-3 — fouille de textes et de données](https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000044363192/2023-04-10). L'exception de fouille générale suppose notamment l'accès licite et l'absence de réserve appropriée des titulaires ; ne pas présumer que l'équipe relève de l'exception de recherche scientifique. L'analyse n'autorise pas automatiquement la republication des œuvres.
- [Telegram — CGU](https://telegram.org/tos), [licence et IA](https://telegram.org/tos/content-licensing), [API](https://core.telegram.org/api/terms).
- [Bluesky — CGU](https://bsky.social/about/support/tos), [documentation API](https://docs.bsky.app/docs/api/app-bsky-feed-get-feed).
- [CNIL — moissonnage et intérêt légitime](https://www.cnil.fr/fr/focus-interet-legitime-collecte-par-moissonnage), [minimisation](https://www.cnil.fr/fr/minimiser-les-donnees-collectees), [pseudonymisation et anonymisation](https://www.cnil.fr/fr/recherche-scientifique-hors-sante-enjeux-et-avantages-de-lanonymisation-et-de-la-pseudonymisation).

## 3. Minimisation et sécurité

- Étage 1 : domaine normalisé, horodatage, source, référence comparée et valeurs des indices. Pas de WHOIS nominatif, IP de visiteurs, identifiants personnels ou profilage.
- Étage 2 : uniquement après validation, déclencheur documenté (domaine signalé ou liste analyste autorisée), fenêtre et volume bornés. Ne conserver que les événements strictement nécessaires au calcul ; retirer paramètres d'URL identifiants, texte intégral, biographies et identifiants directs. Dans le prototype, uniquement événements fictifs.
- Pour une future collecte autorisée : pseudonyme HMAC-SHA-256 avec clé secrète distincte par projet, hors Git ; accès restreint, pas de table de réidentification par défaut. La pseudonymisation n'est pas une anonymisation ; les données demeurent soumises au RGPD.
- Accès selon rôle, chiffrement en transit et au repos, secrets dans environnement sécurisé, journaux sans contenu personnel, aucune donnée brute dans Git ni bucket public. Auditer immédiatement les artefacts déjà publiés sur S3 et Drive ; retirer ou restreindre ce qui n'est pas publiable.
- Captures : navigateur jetable non privilégié, réseau limité, blocage des IP privées/localhost et redirections dangereuses, aucun téléchargement ou formulaire, aucune navigation directe depuis l'interface analyste. Ne pas contourner les protections des sites.
- Incident : suspendre la collecte, isoler les données, prévenir le responsable désigné ; évaluer les obligations de notification RGPD (art. 33–34).

## 4. Conservation proposée (plafonds internes, pas des durées légales)

| Donnée | Plafond prototype proposé | Sortie |
|---|---|---|
| Flux domaine brut autorisé | 7 jours maximum, purge à fin du hackathon si plus tôt | Suppression, agrégats non identifiants seulement |
| Candidats et preuves techniques autorisés | 30 jours maximum, purge à fin du hackathon sauf validation explicite de prolongation | Suppression ou agrégation réellement anonyme |
| Texte RSS (titres, chapôs) | 7 jours glissants. **Nécessité documentée :** une reformulation paraît de quelques heures à quelques jours après l'original ; 24 h ne permettrait de voir que les reprises du jour même. Purge automatique (`scripts/archiver_rss.py`) ; le miroir S3 ne supprime (`--delete`) que sur le collecteur désigné (`EIDOLON_RSS_COLLECTEUR=1`), ailleurs il n'envoie que le jour courant. La démo fige une copie dans `data/demo/rss/` (`scripts/demo.py`), que rien ne purge : à effacer après le jury (D05). **À valider par F02.** | Suppression des copies, résultats minimisés |
| Capture autorisée | Durée du test, au plus 24 h sauf licence/nécessité documentée. B05 n'écrit aucune capture sur disque | Suppression des copies, résultats minimisés |
| Images des sites officiels (A09) | 30 jours (`expires_at`), purge `--stages purge` | Suppression |
| Pages Wayback de l'évaluation | Non fixé : jusqu'à la fin des mesures C03-C05, à valider par F02 | Suppression des pages brutes, résultats agrégés seulement |
| Événements sociaux réels | Aucune collecte dans le prototype actuel | Pas de stockage |
| Fixtures synthétiques et référentiels non personnels licenciés | Durée du projet, révision à chaque version | Archivage versionné si droits confirmés |
| Journaux techniques minimisés | 30 jours maximum sauf obligation documentée | Purge des logs et sauvegardes |

Ces plafonds sont proposés à l'équipe ; ils n'établissent aucune autorisation de collecte. En cas de demande d'effacement applicable ou d'incident, traiter sans attendre le délai maximal. Implémenter une date d'expiration par lot, une purge testable (y compris copies et sauvegardes), et une preuve de purge sans réintroduire les données supprimées. Aucun mécanisme de purge n'est déclaré opérationnel sans test.

## 5. Journal de collecte et critères d'acceptation

Schéma minimal de journal : run_id, source, version/licence, déclencheur, fenêtre UTC, volume reçu/retenu/rejeté, version du filtre, statut, expiration_utc, résultat de purge. Pas de texte de publication ni identifiant de personne dans ce journal. Contrôle avant export : droits, absence d'identifiants, provenance, distinction synthétique/réel. La journalisation s'inspire de la traçabilité VIGINUM sans revendiquer l'existence d'un CES pour EIDOLON.

| Tâche | Critère de passage |
|---|---|
| A08 | Corpus fictif ou éditeurs autorisés ; registre des flux et conditions |
| B04 | Corpus et modèles autorisés, pas de republication d'articles |
| B05 | Sandbox et fixtures autorisées, pas de captures réelles diffusées |
| D01 | Développement sur fixtures ; collecte réelle uniquement après autorisation écrite/documentée et validation du traitement |
| D02 | Graphe synthétique étiqueté ; aucune inférence politique/personnelle |
| D03 | Journal minimal, test de purge et pseudonymisation sur fixtures |
| D04 | Désactivé par défaut ; mêmes exigences de validation avant collecte réelle |

Les développeurs peuvent avancer sur fixtures dès maintenant. F02 ne valide pas les licences non contrôlées ni n'autorise les collectes réelles suspendues.

## 6. Neutralité et revue humaine

Même règle de sélection pour tous les partis ; couverture non exhaustive documentée, pas de ciblage d'opinion. Pas de qualification automatique « faux média », « ingérence » ou « compte malveillant ». Montrer les indices, leurs sources, dates, limites et états manquant/non calculé/erreur ; permettre une revue indéterminée. Pas de retrait, signalement, prise de contact ni publication automatique. Vérifier les faux positifs et les biais de couverture avant toute revendication de performance.

## 7. Diapositive jury — texte prêt à intégrer

**Protection des données dès la conception**
- MVP centré sur les domaines et les preuves techniques minimisées.
- Collectes sociales et contenus réels conditionnés aux droits et à la validation RGPD ; démo synthétique si nécessaire.
- Accès restreints, pseudonymisation, journaux et purge : exigences à tester.
- Alerte explicable, décision humaine, aucun profilage politique.

*Cadre : RGPD, avis CNIL 2025-108 et décret VIGINUM 2026-70 (références, pas habilitation du prototype).*

## 8. État de validation

Document de cadrage livré. Restent à confirmer : responsable du traitement, licences précises des fournisseurs/archives existants, AIPD si nécessaire, accès/hébergement, procédures de droits et purge, contrôle des données déjà exportées et tests des garanties. Ne pas présenter ces mesures comme implémentées ni le produit comme certifié conforme. Validation collective avec les mentors avant activation des collectes personnelles réelles.

## 9. Complément d'audit et maîtrise de la chaîne (2 décembre 2026)

Lecture statique uniquement : [synchronisation S3](../scripts/sync_s3.sh) transfère les archives et ne purge pas à distance ; [préparation export](../scripts/20_prepare_s3_export.py) décrit le préfixe comme lisible en anonyme. Vérifier les permissions effectives, sans présumer une fuite ; séparer brut privé et référentiels publiables, contrôler les valeurs Parquet, licences et attributions. Paco/Rose : confirmer accès, chiffrement, région, administrateurs et lifecycle. Ne pas supprimer de données sans arbitrage. Les droits de redistribution CT/crt.sh et du jeu exact RRN restent à confirmer. Code D3lta sous MIT selon l'audit documentaire ; poids et corpus à vérifier séparément.

| Flux | Contrôle proposé |
|---|---|
| Acquisition Afnic/CT/crt.sh vers archives locales/S3 | Minimisation, accès privé, droits fournisseur, expiration et purge selon section 4 |
| Référentiels CPPAP/COG/PSL et A04–A06 | Versions, provenance, licences, contrôle avant publication |
| Candidate → Evidence → Alert (JSONL) | Versions, états manquants, accès restreint, pas d'export brut |
| Évaluation RRN | Labels isolés de l'inférence, couverture documentée, agrégats autorisés |
| API/interface et revues | Séparation sorties/fixtures ; auteurs et notes minimisés, accès et durée de conservation à valider |
| Journaux, copies, sauvegardes et exports | Pas de secrets ou contenu personnel superflu ; purge testable, contrôle avant diffusion |

Le [contrat v0.5](data/contrat.md) prévoit des revues séparées ; [l'API](../app/api/donnees.py) ajoute les revues à la suite et distingue celles des fixtures par défaut. La purge effective n'est pas démontrée. Kays/Omar : vérifier accès, rétention et suppression, y compris copies. Omar/Paco : tester le rejeu autorisé et la traçabilité. Dan/Zoé : isoler labels et documenter résultats.

Souveraineté : documenter données, modèles, infrastructure, plateforme et exploitation ; privilégier règles explicables, formats ouverts et composants remplaçables. Un rejeu hors réseau et un export/réimport sont des tests proposés, non des garanties acquises. Aucun LLM requis pour le MVP. Si extension LLM, traiter les contenus externes comme données non fiables, séparer données privées et outils d'action, borner temps/coût/itérations, vérifier sources et sorties, tester les injections de prompt, exclure prompts bruts et secrets des logs. Maintenir les restrictions de collecte des sections précédentes.

[Documentation F02 enrichie](https://docs.google.com/document/d/1GlsBzRXB-xpoWhWrv2pqDo_tx79c-mXxt6bA0vuL57Q/edit) ; [fiche développeurs](https://docs.google.com/document/d/17V1xUMklNV_a4cFJjnDvjZfHoa-wApI3E2zb942ey5g/edit). Les recommandations inspirées des masterclasses ne constituent ni certification ni validation juridique. Contrôles techniques, droits et réception par les responsables restent à confirmer.

## 10. Écarts constatés le 3 décembre 2026 au soir

Relevés en relisant `main` après les fusions du 3/12 (PR #60 à #88). Rien n'est validé tant que F02 ne l'a pas tranché.

| Écart | Où | Décision attendue |
|---|---|---|
| Texte de presse (pages Wayback, jusqu'à 20 000 caractères) lisible en anonyme | `s3://paquitop/eidolon/evaluation/dataset/pages.jsonl` | Retrait vers `eidolon-prive/` : reporté par Paco le 3/12 |
| `LISEZMOI.md` du même dossier : étiquette 0 = « vrai média (CPPAP) », corrigé dans `main` mais pas republié | `s3://paquitop/eidolon/evaluation/dataset/` | Republier avec le dossier |
| B05 visite de vrais sites et peut envoyer des images à un tiers (juge LLM) | `src/eidolon/indices/visuel.py` | Validation F02 avant de brancher B05 dans la chaîne |
| Conservation des pages Wayback non fixée | `data/evaluation/wayback/` | Durée et lieu de stockage |
| Copie RSS de la démo jamais purgée | `data/demo/rss/` | Effacer après le jury (D05) |
| Aucune validation F02 tracée pour : conservation RSS 7 jours, lecture du site suspect (B04), délai de 30 jours des logos, paquet restreint A09 | sections 2 et 4 | Validation écrite, à tracer dans ce document |
