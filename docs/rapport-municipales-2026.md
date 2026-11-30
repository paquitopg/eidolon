# Rapport VIGINUM sur les municipales 2026 : Vigiscore et campagne CopyCop

Trace de notre lecture du rapport public de VIGINUM sur les municipales de mars 2026 (lu le 30/11/2026), et des conséquences pour eidolon.

Question de départ : **l'outil Vigiscore, cité dans le rapport, fait-il déjà ce que propose eidolon ?** Si c'était le cas, il fallait revoir le périmètre et le pitch.

Réponse courte : **non**. Vigiscore évalue l'impact d'une ingérence **déjà détectée**. eidolon se place **en amont**, au moment de la détection, et peut alimenter plusieurs critères de Vigiscore.

## 1. Vigiscore

### Ce que dit le rapport (p. 21-22)

> "the RCPE relied on a methodological tool developed by VIGINUM, known as VIGISCORE, whose purpose is to provide a rapid assessment of the potential impact of a detected FDI operation."

> "By combining technical characteristics with virality thresholds, VIGISCORE seeks to provide an early assessment of the potential impact of an FDI operation from the moment it is detected."

- **Inspiration** : la *Breakout Scale* de Ben Nimmo (2020) et l'*Impact Risk Index* d'EU DisinfoLab (2022, mis à jour en 2025).
- **Fondement** : la description objective des éléments techniques observés, la dynamique de propagation entre plateformes et entre communautés, le caractère innovant de l'opération et le contexte politique et social.
- **Critères listés** (schéma p. 22) : nombre de plateformes ; nombre de langues ; nombre de communautés touchées ; pénétration médiatique ; automatisation ; intelligence artificielle ; vidéo et audio (hors IA) ; communautés authentiques ; communautés inauthentiques ; contenus sponsorisés ; évolution du comportement de l'acteur ; opportunisme et sujet sensible.
- **Utilisateur** : le RCPE (réseau de coordination et de protection des élections), pour décider des mesures de réponse.
- Aucune formule, aucun seuil ni aucun exemple de score n'est publié.

### Comparaison avec eidolon

| | eidolon | Vigiscore |
|---|---|---|
| Question | Ce domaine est-il un faux média ? Qui diffuse ses liens ? | Cette opération détectée peut-elle avoir un impact ? |
| Moment | Enregistrement du domaine, avant l'amplification | Après la détection |
| Méthode | Indices calculés automatiquement | Grille d'analyse, en partie qualitative |
| Sortie | Alerte expliquée, fiche, graphe, export STIX | Niveau d'impact potentiel, aide à la décision de réponse |

### Ce que nous en concluons

- **Pas de recouvrement** avec l'étage 1 (sentinelle). Recouvrement **partiel et complémentaire** avec l'étage 2 : la coordination mesurée par eidolon renseigne les critères « communautés inauthentiques », « automatisation » et « nombre de plateformes ».
- **Positionnement du pitch** : « eidolon détecte, Vigiscore évalue l'impact ». Montrer qu'eidolon s'insère dans la chaîne de traitement existante de VIGINUM, plutôt que de la concurrencer.
- **Vocabulaire** : éviter de parler du « score d'eidolon » sans précision, pour ne pas inviter la comparaison avec Vigiscore. Proposition : *indice d'usurpation* (étage 1) et *indice de coordination* (étage 2). À trancher en équipe, voir [questions-ouvertes.md](questions-ouvertes.md).

## 2. La campagne de faux sites de presse locale (CopyCop)

### Ce que dit le rapport (p. 9-10)

> "The first information operation, associated with CopyCop and launched in February 2025, consisted of the registration of more than one hundred ".fr" domain names imitating local news websites and populated with news articles rewritten using generative artificial intelligence tools."

> "It nevertheless had no significant impact, as most of the domain names were suspended by AFNIC following a registrant identity verification procedure."

- **Acteurs** : opération d'ingérence attribuée avec un haut niveau de confiance aux modes opératoires **CopyCop** (attribué en sources ouvertes à John Mark Dougan) et **Storm-1516**.
- **Calendrier** : lancement en **février 2025**, soit environ un an avant le scrutin. VIGINUM parle de sites « établis en amont » dans l'écosystème francophone, qui auraient pu servir à viser les municipales.
- **Neutralisation** : suspension de la plupart des domaines par l'**Afnic**, après vérification de l'identité des titulaires.
- **Seconde opération liée** : `macronavecbournazel.fr`, qui imitait l'identité visuelle du **site officiel d'un candidat** à la mairie de Paris (2 mars 2026), avec une amplification sur X à partir du 4 mars par des comptes probablement rémunérés.
- **Autres opérations du scrutin** (Storm-1679 / Matriochka) : vidéos usurpant 20 Minutes, BFM TV, RTL, Le Monde, NewsGuard et Euronews, sur Telegram et X. Ce volet relève de l'usurpation de médias par la vidéo, et non par le domaine (piste « fausses vidéos aux couleurs de vrais médias », reportée dans [pistes-ecartees.md](pistes-ecartees.md)).

### Liste des domaines : non publiée

Nous avons cherché la liste des plus de 100 domaines `.fr` dans le rapport, dans le rapport sur les modes opératoires du 22/01/2026 et dans le bulletin RCPE n° 1. **Aucun de ces documents ne la donne.** Les bulletins RCPE n° 2 à 8 n'ont pas été vérifiés.

## 3. Conséquences pour eidolon

| # | Constat | Conséquence | Statut |
|---|---|---|---|
| 1 | La campagne a été lancée un an avant le scrutin | Argument fort pour la détection précoce : la fenêtre d'alerte était d'environ 12 mois, pas de quelques jours | À intégrer au pitch |
| 2 | L'Afnic a neutralisé la campagne par la vérification d'identité des titulaires | **Deuxième utilisateur** possible, au-delà de VIGINUM : eidolon peut indiquer à l'Afnic quels domaines vérifier en priorité | À intégrer au pitch |
| 3 | `macronavecbournazel.fr` imitait le site d'un candidat | La liste de référence doit inclure les **sites des candidats et des partis**, pas seulement les médias et `gouv.fr`. Pour rester neutre, la liste doit couvrir **tous** les partis et candidats, de façon documentée (voir [conformite-cnil.md](conformite-cnil.md)) | Appliqué dans [architecture.md](architecture.md), [donnees.md](donnees.md) et [plan.md](plan.md) |
| 4 | Domaines imitant la presse locale, de nom inconnu | La ressemblance avec un média précis ne suffira sans doute pas : prévoir un indice « nom qui ressemble à un titre de presse locale » (nom de commune + mot de presse) | À valider en équipe |
| 5 | Liste des domaines CopyCop non publiée | Pas d'évaluation possible sur cette campagne ; RRN reste la seule vérité terrain pour l'étage 1. **Demander la liste à VIGINUM** pendant le hackathon | Ajouté à [questions-ouvertes.md](questions-ouvertes.md) |
| 6 | Vigiscore est une grille d'impact, en aval | Pitch : « eidolon détecte, Vigiscore évalue l'impact » ; nommer nos sorties *indices* plutôt que *scores* | À trancher en équipe |

## Sources

- [Rapport public VIGINUM sur les municipales 2026 (PDF, en anglais)](https://www.sgdsn.gouv.fr/files/files/viginum/SGDSN_VIGINUM_Public-report_Municipal-elections.pdf). Le site du SGDSN bloque la lecture automatique : ouvrir le lien dans un navigateur.
- [Rapport VIGINUM sur les modes opératoires, 22/01/2026 (PDF)](https://www.sgdsn.gouv.fr/files/files/Publications/20260122_NP_TLP-CLEAR_SGDSN_VIGINUM_IMS_0.pdf)
- [Bulletin d'information RCPE n° 1 (PDF)](https://www.sgdsn.gouv.fr/files/files/Publications/20260130_SGDSN_RCPE_Bulletin%20d%27information%20n1-vd.pdf)
- [Ensemble des bulletins RCPE](https://www.sgdsn.gouv.fr/publications/bulletins-du-reseau-de-coordination-et-de-protection-des-elections)
- [Ben Nimmo, *The Breakout Scale* (Brookings, 2020)](https://www.brookings.edu/articles/the-breakout-scale-measuring-the-impact-of-influence-operations/)
- [EU DisinfoLab, *Impact Risk Index* (mise à jour 2025)](https://www.disinfo.eu/publications/updating-the-eu-disinfolab-impact-risk-index-addressing-ai-and-coordinated-inauthentic-behavior/)
- [Next, « Élections municipales 2026 : des ingérences numériques pro-russes, anti-LFI et putaclics »](https://next.ink/242089/elections-municipales-2026-des-ingerences-numeriques-pro-russes-anti-lfi-et-putaclics/)
