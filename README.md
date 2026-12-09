# eidolon

> *εἴδωλον* (eidōlon) : en grec, le double, l'image trompeuse qui imite le réel.

eidolon repère tôt les nouveaux domaines qui imitent l'identité d'un média ou d'une institution française. Pour chaque domaine, il calcule des indices, un indice d'usurpation de 0 à 100 expliqué indice par indice, et une alerte quand le dossier mérite une investigation. Un analyste lit la file d'alertes et décide : rien n'est automatique, et aucune sortie ne qualifie un domaine réel, elle donne des indices et des pistes.

Le projet est né au hackathon Artefact Adopt AI « Désinformation et souveraineté démocratique » (décembre 2026). Il est maintenu par une seule personne.

## Le problème

Les campagnes d'ingérence documentées par VIGINUM (RRN/Doppelgänger, Portal Kombat, CopyCop) suivent souvent trois temps :

1. **préparer l'infrastructure** : enregistrer des domaines qui imitent de vrais médias (`spiegel[.]ltd`, `20minuts[.]com`) ou inventent des journaux locaux ;
2. **produire le contenu** : articles copiés, traduits ou reformulés ;
3. **amplifier** : comptes qui partagent les liens de façon coordonnée.

La détection arrive le plus souvent au troisième temps. eidolon vise le premier : il lit les nouveaux `.fr` (Afnic, J+1) et les nouveaux certificats TLS (certstream), puis remonte vers l'amplification à partir des domaines signalés.

## La chaîne

```
sources/          indices/                        score/                    data/out/          app/
Afnic, certstream → Candidate → B01 nom ──────┐
                                B02 commune ───┼─ un indice rapide signale ? ─→ B04 contenu ─→ S7 → Alert → interface analyste
                                B03 infra ─────┘          non : B04 « non calculé (filtré) »
```

- **Sources** (`src/eidolon/sources/`) : un `Candidate` par domaine enregistrable, avec ses observations.
- **Indices** (`src/eidolon/indices/`) : chacun produit une `Evidence` par nom d'hôte.
  - B01 `nom` : ressemblance avec un média (CPPAP), une institution ou un média étranger ;
  - B02 `commune_presse` : nom de commune et vocabulaire de presse (journal local inventé) ;
  - B03 `infra` : certificat partagé ou même nom sur plusieurs extensions, entre domaines du même passage ;
  - B04 `contenu` : contenu du site reformulé à partir des titres des médias de référence (corpus RSS). Coûteux : il ne tourne que sur les candidats qu'un indice rapide signale.
- **Score** (`src/eidolon/score/regles_corroboration.py`) : S7, preuve principale (nom) plafonnée à 70 points, plus une corroboration par l'infrastructure et le contenu ; contributions de chaque indice ; alerte au-dessus de 75, ou sur une preuve de nom unique très forte.
- **Sorties** : `data/out/{candidates,evidence,alerts}/AAAA-MM-JJ.jsonl.gz` et `data/out/revues.jsonl` (décisions de l'analyste). Format : [docs/contrat.md](docs/contrat.md).
- **Interface** (`app/`) : vue d'ensemble, file d'alertes, fiche par domaine avec revue, coordination et propagation.

Méthode détaillée, évaluation et conformité : [docs/methode.md](docs/methode.md).

Diagramme interactif des briques, tel qu'au 3/12 pendant le hackathon : https://paquitopg.github.io/eidolon/architecture-interactive.html ([source](docs/architecture-interactive.html)).

## Commandes

Il faut Python 3.12 ou 3.13. Node.js n'est pas nécessaire : `make app` en télécharge une version locale s'il manque.

| Commande | Effet |
|---|---|
| `make installer` | crée `.venv` et installe eidolon avec les extras `app` et `coordination` |
| `make donnees` | télécharge les données publiques du S3 dans `data/` (sans identifiants) et vérifie les dictionnaires |
| `make pipeline` | analyse la dernière journée Afnic de `data/` et écrit `data/out/` (option `JOUR=2026-12-02`) |
| `make test` | lance tous les tests (`pytest tests/`) |
| `make app` | construit le front et sert l'interface sur http://127.0.0.1:8000 ; lancer `make pipeline` avant |

Premier lancement :

```bash
make installer donnees pipeline app
```

Options utiles :

```bash
make donnees CERTSTREAM=2026-12-02/12                     # ajoute une heure de certstream
.venv/bin/python -m eidolon.pipeline --help                # certstream, heure de calcul figée, autre sortie
.venv/bin/python -m pip install -e ".[contenu]"            # B04 (torch CPU, plongements e5) ; sans lui, B04 est en erreur
```

Sans l'extra `contenu`, l'indice de contenu donne des `Evidence` « erreur » : elles sortent du score sans rien casser.

## Données

Tout vit sur `s3://paquitop/eidolon/`, lisible en anonyme sur `https://minio.lab.sspcloud.fr`, et se copie en local dans `data/` (jamais versionné) :

- listes quotidiennes Afnic et archives horaires certstream ;
- référentiels figés : CPPAP (médias inscrits), COG 2026 (communes), Public Suffix List, dictionnaires ;
- corpus RSS des médias de référence (7 jours glissants) pour B04.

Les collecteurs (`scripts/archiver_afnic.py`, `enregistrer_certstream.py`, `archiver_rss.py`, `sync_s3.sh`) sont la seule source de nouvelles journées : la liste Afnic n'est publiée que deux mois environ.

La vérité terrain (RRN, CopyCop, Portal Kombat) n'est lue que dans `evaluation/`. La CPPAP n'est pas une liste de négatifs vérifiés, et les créations Afnic ne sont pas une population bénigne.

## Arborescence

```
src/eidolon/
  contract.py        Candidate, Evidence, Alert, Revue : validation et lecture-écriture JSONL
  pipeline.py        la chaîne : python -m eidolon.pipeline
  sources/           Afnic et certstream → Candidate
  indices/           nom, commune_presse, infra, contenu ; convention dans indices/__init__.py
  score/             S7 : regles_corroboration.{py,toml}
  reference/         référentiels versionnés (institutions, médias étrangers, flux RSS) et dictionnaires
  coordination/      coordination et propagation sur Bluesky
  conformite/        journal de traitement et pseudonymisation
app/api/             API FastAPI, qui sert aussi le front construit
app/web/             front React (Vite)
scripts/             collecteurs, téléchargement des données, coordination ; cppap_lib/ (PSL, URL, lieux)
evaluation/          rejeu, réglages et couverture ; seul endroit où la vérité terrain est lue
tests/               pytest ; fixtures/ : petits jeux fictifs versionnés
docs/                contrat.md, methode.md ; index.md et architecture-interactive.html (site GitHub Pages)
```

## Limites

- L'indice d'usurpation est une heuristique posée a priori, pas une probabilité. Ses seuils n'ont pas été réglés sur une vérité terrain.
- Sans certificat TLS, un domaine hors `.fr` échappe à certstream : 7 des 648 domaines RRN n'en ont jamais eu (`evaluation/c02_couverture.md`).
- Un média inventé qui n'imite aucun nom ne donne jamais d'alerte d'usurpation : B02 le signale comme piste, pour examen.
- B04 dépend du corpus RSS du moment : rejouer une journée ancienne demande le corpus de cette date.
- La coordination Bluesky ne voit que les publications qui partagent une URL.
