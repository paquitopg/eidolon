# Données

## 1. Ressources fournies par les organisateurs

### VIGINUM : le cœur du projet

| Ressource | Contenu | Usage dans eidolon |
|---|---|---|
| [GitHub VIGINUM-FR / Rapports-Techniques](https://github.com/VIGINUM-FR/Rapports-Techniques) | Voir le détail ci-dessous | **Vérité terrain** pour l'évaluation |
| [GitHub VIGINUM-FR / D3lta](https://github.com/VIGINUM-FR/D3lta) | Détection de duplication textuelle : copier-coller, reformulation, traduction. Python, CPU, licence MIT | Indice « contenu reformulé » (étage 1) et copier-coller entre comptes (étage 2) |
| [GitHub VIGINUM-FR / DISARM-FR](https://github.com/VIGINUM-FR/DISARM-FR) | Traduction française du référentiel DISARM | Étiquetage des techniques dans l'export |
| [GitHub VIGINUM-FR / Doctrine-OpenCTI](https://github.com/VIGINUM-FR/Doctrine-OpenCTI) | Doctrine de capitalisation des menaces informationnelles dans OpenCTI (PDF FR/EN) | Format de sortie STIX 2.1 |
| [Rapport municipales 2026](https://www.sgdsn.gouv.fr/viginum/publications/protection-du-debat-public-contre-les-ingerences-numeriques-etrangeres-durant) | Bilan des 4 INE, faux sites de presse locale, Vigiscore | Cadrage du cas d'usage |
| [Ressources de sensibilisation](https://www.sgdsn.gouv.fr/viginum/academie-de-la-lmi/sensibilisation) | Guides, lexique de la menace | Vocabulaire, pitch |
| [Stratégie nationale LMI 2026-2030](https://www.sgdsn.gouv.fr/publications/strategie-nationale-de-lutte-contre-les-manipulations-de-linformation-2026-2030) | Orientations de l'État | Alignement du pitch |
| [Rapport DITP](https://www.modernisation.gouv.fr/publications/lutter-efficacement-contre-les-manipulations-de-linformation) | État de la recherche sur la désinformation | Pitch |

**Détail de `Rapports-Techniques`** (inventaire au 17/11/2026, reproductible avec `scripts/inventaire_donnees_viginum.py`) :

| Dossier | Fichiers exploitables | Contenu |
|---|---|---|
| `202306 - RRN` | `NDD_RRN.csv` + bundle STIX 2.1 | **637 domaines** avec date de création (2022 : 352 ; 2023 : 96 ; 2024 : 153 ; 2025 : 36). STIX : 352 domaines, 23 comptes (surtout Facebook), 36 techniques DISARM |
| `202402 - Portal Kombat` | CSV des domaines + bundle STIX | **371 entrées** (231 domaines, 140 sous-domaines) avec date de création et de première détection. STIX : 534 « channels », dont ~300 comptes X, 27 chaînes Telegram, 5 VK ; 21 techniques DISARM |
| `202406 - Matriochka` | Bundle STIX | 16 comptes X, 52 techniques DISARM (dont T0099.004 *Impersonate Existing Media Outlet*) |
| `202412 - BIG` | Bundle STIX | Groupe de 423 comptes X (non détaillés), 5 techniques DISARM |

Remarque : les intitulés DISARM diffèrent légèrement d'un bundle à l'autre (versions successives du référentiel, par exemple T0099). Il faudra normaliser sur la version de DISARM-FR.

### Arcep, DINUM, Arcom : secondaires pour ce challenge

Ce sont essentiellement des enquêtes (« Les Français et les fausses informations », « Les Français et l'information ») et des données sur les réseaux de télécommunication (couverture, fibre, IPv6…). **Pas utiles pour la détection.** Usage possible : une diapositive pour justifier le choix des plateformes surveillées (quels publics s'informent où).

Liste complète fournie : Ma connexion internet, Baromètre du numérique, Haut et très haut débit fixe, Mon Réseau Mobile, Ressources en numérotation, Observatoire des communications électroniques, Identifiants de communications électroniques, Qualité des réseaux fibre, Sites indisponibles, Base de population, Observatoire du courrier et du colis, Statistiques IPv6, Numérique soutenable, Expérimentations 5G, J'alerte l'Arcep (Arcep) ; mésinformation climatique dans l'audiovisuel 2025, Les Français et les fausses informations, Les Français et l'information (DINUM) ; études et bilans LMI 2026, bilans post-électoraux municipales 2026 et 2024, base des rapports DSA (Arcom).

### CNIL : le cadre de conformité

Cahier IP n°7 « Civic tech, données et Demos », dossiers LINC (IA et vote, renseignement en sources ouvertes), **délibération sur VIGINUM** (n° 2025-108), événement air 2026. Voir [conformite-cnil.md](conformite-cnil.md).

## 2. Sources externes envisagées

| Source | Usage | Accès | Points de vigilance |
|---|---|---|---|
| **Certificate Transparency** (journaux publics de certificats TLS) | Flux des nouveaux domaines (étage 1) ; principe, usage et limites : [certificats.md](certificats.md) | Historique : [crt.sh](https://crt.sh) ; temps réel : certstream | Fait : crt.sh des domaines RRN collecté avant le hackathon ; le serveur certstream public ne répondait plus, l'enregistrement a utilisé un serveur auto-hébergé (section 3) |
| **Données ouvertes Afnic** (.fr) | Nouveaux domaines `.fr` (étage 1), dates de création et de retrait | Liste quotidienne des `.fr` créés + fichier mensuel de tous les `.fr` : voir le détail ci-dessous | Liste quotidienne en ligne 7 jours affichés (~2 mois par URL directe) → **à archiver chaque jour** |
| **Flux RSS de la presse nationale et régionale** | Corpus de référence de l'indice de contenu reformulé (B04) | 80 flux publics vérifiés le 2026-12-02 : 33 nationaux, 30 régionaux et locaux, 17 médias étrangers imités par RRN ([`reference/flux_rss.csv`](../src/eidolon/reference/flux_rss.csv)) | Plusieurs éditeurs refusent les robots (403 : groupe Rossel du Nord, Sud Ouest, La Nouvelle République, Le Télégramme…) ou n'ont pas de flux trouvé (groupe Centre France, La Provence, Corse-Matin) : non contournés. Titres et chapôs seulement, 7 jours |
| **Liste de référence des médias et institutions** | Base de comparaison des noms de domaine | Médias de presse : **référentiel CPPAP** (24 538 noms, 2 222 domaines, voir [data/cppap.md](data/cppap.md)). Institutions et partis : `reference/institutions.csv` (A05, 87 domaines ; candidats reportés). Médias étrangers imités par RRN : `reference/medias_etrangers.csv` (A06, collecté sur le Drive, **en-tête seul dans le dépôt**) | Travail de préparation clé |
| **Telegram** (chaînes publiques) | Étage 2 | Bibliothèque Telethon, identifiants d'API via my.telegram.org | **Collecte réelle suspendue** tant que F02 ne l'a pas validée ([conformite-cnil.md](conformite-cnil.md)) |
| **Bluesky** (Jetstream / firehose) | Étage 2, démo en direct | Ouvert, gratuit, temps réel | Peu de campagnes y sont documentées ; collecte réelle suspendue (F02) |
| X, Facebook | — | API X très chère ; Meta réservé aux chercheurs agréés (DSA art. 40) | **Hors périmètre**, à assumer à l'oral |
| [EUvsDisinfo](https://euvsdisinfo.eu/disinformation-cases/) | Narratifs de référence (bonus) | Public | — |

### Données ouvertes Afnic (vérifié le 2026-12-01)

Source : [page « Données partagées » de l'Afnic](https://www.afnic.fr/produits-services/services-associes/donnees-partagees/) et jeu [« Open data du .fr »](https://www.data.gouv.fr/datasets/open-data-du-fr-1) sur data.gouv.fr.

**1. Liste quotidienne des noms enregistrés** (`https://www.afnic.fr/wp-media/ftp/domaineTLD_Afnic/AAAAMMJJ_CREA_fr.txt`, aussi `.re`, `.pm`, `.yt`, `.tf`, `.wf`)
- Contenu : **les noms seuls**, un par ligne (en-tête en `#`, fin `#EOF`). Environ **4 600 `.fr` par jour** (4 616 le 30/11/2026). Ni heure, ni titulaire, ni bureau d'enregistrement.
- Publiée chaque jour pour la veille, depuis 2012 (Code des postes et des communications électroniques).
- La page n'affiche que **7 jours**. Par URL directe, le fichier du 01/10/2026 répondait encore, celui du 01/09/2026 non : environ deux mois de profondeur. **Pas d'historique** au-delà : il faut l'archiver nous-mêmes chaque jour.

**2. Fichier mensuel « A - Noms de domaine en .fr »** (licence ouverte, mis à jour chaque mois ; ZIP de 122 Mo, CSV de 719 Mo séparé par `;`)
- **10,4 millions de lignes** : tous les `.fr`, y compris ceux **retirés depuis 2014** (5,6 M avec une date de retrait).
- Colonnes : nom de domaine ; bureau d'enregistrement (nom, pays, département, ville) ; sous-domaine (`fr`, `asso.fr`…) ; type, pays et département du titulaire (**presque toujours vides** : 1 034 lignes renseignées) ; IDN ; **date de création** (au jour, `JJ-MM-AAAA`) ; **date de retrait du WHOIS**.
- Archives : mensuelles pour 2026, annuelles pour 2024 et 2025 (1 Go chacune) ; 2022 de janvier à septembre seulement.
- Autres fichiers du même envoi (B à I) : indicateurs agrégés par pays, mois, code postal, type de titulaire, département et bureau d'enregistrement, et l'annuaire des bureaux d'enregistrement. Aucun n'est utile à la détection.

**Ce que cela apporte à eidolon**
- **Étage 1, `.fr`** : la liste quotidienne donne *tous* les nouveaux `.fr`, même ceux qui n'émettent jamais de certificat. Elle comble donc, pour le `.fr`, le plafond de couverture des journaux de certificats, avec un jour de retard.
- **Vérité terrain** : le fichier mensuel donne la date de création au jour et la date de retrait de chaque `.fr`. On peut y retrouver une campagne comme CopyCop (plus de 100 faux médias locaux en `.fr` créés en février 2025 puis suspendus par l'Afnic : voir [contexte.md](contexte.md)), ou mesurer combien de domaines signalés ont été retirés ensuite.
- **Indice possible** : le bureau d'enregistrement de chaque `.fr` (à rapprocher de l'indice d'infrastructure).
- **Limites** : pas d'heure de création, pas de titulaire (données personnelles ; l'accès aux données Whois passe par le service SQUAW, réservé), `.fr` seulement.

## 3. Données collectées (hors Git)

**État au 3/12 au soir : la collecte est terminée.** certstream s'est arrêté comme prévu le 3/12 à 06:00 UTC ; le dernier fichier Afnic quotidien sur le S3 est celui du 1/12. Pendant la collecte, tout était dans `data/` (ignoré par Git) et copié vers `s3://paquitop/eidolon/` par `scripts/sync_s3.sh`, toutes les 15 minutes. Pour récupérer les données : `make donnees` (une heure de certstream : `make donnees CERTSTREAM=2026-12-02/12`). Plan : [plans/2026-12-01-1729-feat-donnees-historiques-etage1-plan.md](plans/2026-12-01-1729-feat-donnees-historiques-etage1-plan.md).

| Jeu | Local | S3 | Volume |
|---|---|---|---|
| Certificats des 648 domaines RRN (les 637 de `NDD_RRN.csv` et 11 domaines présents seulement dans le bundle STIX), un JSON par domaine | `data/crtsh/` (échecs : `echecs.log`) | `crtsh/` | quelques Mo |
| Résumé par domaine (premier certificat, premier après création, statut) | `data/rrn_certificats.csv` | racine | — |
| Listes quotidiennes Afnic des `.fr` créés, depuis le 01/10/2026 (plus ancien : indisponible) | `data/afnic/quotidien/` | `afnic/quotidien/` | ~70 Ko/jour |
| Dernier fichier mensuel Afnic « A » (tous les `.fr`) | `data/afnic/mensuel/` | `afnic/mensuel/` | 127 Mo |
| Corpus RSS (A08) : URL, titre, chapô, date, domaine, langue ; un fichier par jour de publication, 7 jours glissants | `data/rss/AAAA-MM-JJ.jsonl.gz` | **`s3://paquitop/eidolon-prive/rss/`** (préfixe privé : textes de presse à ne pas republier) | ~2 Mo/jour |
| Flux de certificats dédoublonné, un fichier par heure UTC | `data/certstream/AAAA-MM-JJ/HH.jsonl.gz` (les 2 dernières heures seulement) | `certstream/` (déplacé, plus en local) | 2,2 Go pour les 36 heures (39 fichiers), soit ~1,5 Go/jour compressés |
| Référentiels publiables (CPPAP, COG, lexique, logos A09, listes de mots), avec manifeste SHA-256 | `data/reference/` | `reference/` (public) | — |
| Jeux d'évaluation (PROPAGIA, jeu complet et pages Wayback) | `data/evaluation/` | `evaluation/` (public) : **contient du texte de presse**, écart signalé dans [conformite-cnil.md](conformite-cnil.md) (§ 10) | ~30 Mo |

**Fenêtre enregistrée : 36 heures**, du 2026-12-01 17:39 UTC au 2026-12-03 06:00 UTC (le hackathon ne laisse pas le temps de deux jours). Le résumé crt.sh est construit automatiquement à la fin de la collecte, après un nouvel essai des domaines en échec.

Les fichiers Afnic sont récupérés une fois par jour par la boucle de synchronisation (`scripts/archiver_afnic.py` ; `.venv/bin/python -I scripts/archiver_afnic.py 90` pour rattraper après une interruption, dans la limite des ~2 mois conservés par l'Afnic). Le flux brut (44 journaux, ~4 800 certificats/s) ferait ~21 Go/jour : l'enregistreur ne garde que la première apparition de chaque certificat (émetteur + numéro de série). Le serveur public certstream ne renvoie plus de données (testé le 2026-12-01) : on utilise `certstream-server-go` auto-hébergé, qui lit aussi les journaux statiques de Let's Encrypt.

**Relancer la collecte après un nouveau service** (historique : la collecte est finie ; chaque processus tourne détaché, journal dans `data/`) :

```bash
make installer
(setsid nohup scripts/certstream.sh > data/certstream-server.log 2>&1 < /dev/null &)
(setsid nohup .venv/bin/python -I scripts/enregistrer_certstream.py > data/certstream-enregistreur.log 2>&1 < /dev/null &)
(setsid nohup .venv/bin/python -I -u scripts/premiers_certificats.py collecter "data/viginum/202306 - RRN" > data/crtsh_collecte.log 2>&1 < /dev/null &)
(setsid nohup scripts/sync_s3.sh > data/sync_s3.log 2>&1 < /dev/null &)
.venv/bin/python -I scripts/premiers_certificats.py resumer "data/viginum/202306 - RRN"   # quand la collecte est finie
```

Les identifiants S3 du service expirent (le 2026-12-07 pour le service actuel) : au-delà, `data/sync_s3.log` affiche `ÉCHEC` et les heures restent en local.
