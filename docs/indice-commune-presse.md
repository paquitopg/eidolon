# Indice B02 `commune_presse` v0.2.0 : caractère médiatique du nom

**Ce que mesure l'indice.** À quel point un nom de domaine **ressemble à un nom de média** (`lejournaldemontreuil.fr`, `actu-bretagne.fr`, `lafrancesouveraine.fr`), même quand il n'imite aucune marque. Ce n'est **pas** une probabilité de malveillance : un vrai journal local a, par construction, un nom de média. B01 mesure la ressemblance avec une marque existante ; B02 voit les médias **inventés**.

Code : `src/eidolon/indices/commune_presse.py` (convention `indices/base.py`, contrat 0.5.0). Ressources : `src/eidolon/indices/b02_ressources/`, avec leur `MANIFEST.json` et la carte du modèle `MODELE_ML.md`.

## Place dans la chaîne : générateur de candidats indépendant, jamais déclencheur seul

| Règle | Pourquoi | Où c'est déjà le cas |
|---|---|---|
| **B02 génère des candidats indépendamment de B01** | Sur CopyCop, B02 retrouve **64 sites que B01 ne voit pas** (B01 : 12, union : 76 sur 102). Sur C01, il retrouve **18 médias inventés** que B01 manque. Conditionner B02 à B01 supprimerait ces cas. | `pipeline.retenir()` : règle du OU entre indices rapides (décision du 2/12), et B02 est dans `RAPIDES` |
| **B02 ne déclenche jamais seul une alerte** | Un vrai média a le même nom qu'un faux : précision « nom de média » ~0,3 à 0,46 selon le seuil, et ~5 000 domaines certstream par heure | `commune_presse` n'a pas de poids dans `score-v0.9.0` : ses Evidence sont listées dans l'alerte, sans contribution |

Recommandations pour B06 (Dan, Zoé) et T02 (Paco, Omar). **Rien n'a été modifié dans B06 ni dans la chaîne.**

- **Score.** Si B02 entre dans le score, le faire comme **indice d'appoint** (`appoint` de `score-v0.9.0`, déjà utilisé pour `infra` et `contenu`) : il renforce quand il trouve quelque chose, sort du total quand il est absent, et ne déclenche jamais seul. Sous-score = `valeur`.
- **Passage aux indices coûteux (dont B04, qui lit les sites).** Avec B02 « calculé » à partir de `valeur ≥ 0,25`, environ 5 000 candidats par heure supplémentaires passent aux indices coûteux sur certstream. Si leur budget est limité, filtrer sur `valeur ≥ 0,50` pour B02, soit ~1 100 par heure, sans le conditionner à B01. C'est une décision T02 ; le code de la chaîne est inchangé.

## Utilisation

```python
from eidolon.config import RACINE
from eidolon.indices import commune_presse as b02
res = b02.charger_ressources(RACINE)                    # ~1,5 s, ~230 Mo ; une fois par processus
evidences = b02.evaluer_lot(candidats, {"b02": res, "calcule_le": "2026-12-03T10:00:00Z"})
b02.analyser("lejournaldemontreuil.fr", res)           # résultat détaillé, hors contrat
```

**Ressources dans le contexte.**
- Sans `contexte["b02"]`, l'indice charge ses ressources une fois par processus depuis `RACINE`. C'est le cas de la chaîne T02 actuelle, qui passe encore les ressources v0 de `cppap_lib` sous `contexte["ressources"]` ; B02 v0.2 ne les utilise pas.
- **Proposition pour Paco et Omar :** ajouter `"b02": commune_presse.charger_ressources(config.RACINE)` dans `pipeline.contexte_par_defaut()`, puis retirer `load_resources()`.

**Option ML (configurable, activée par défaut pour le MVP : `ML_PAR_DEFAUT = True`).** Trois façons de la couper :
- `charger_ressources(RACINE, ml=False)` ;
- `contexte["b02_ml"] = False` ;
- la variable d'environnement `EIDOLON_B02_ML=0`.

La désactivation est notée dans `details.versions_ressources.ml`. Un modèle demandé mais introuvable est une **erreur**, pas un repli silencieux.

**Si le modèle n'est pas redistribuable** (décision F02), il existe une variante prête : `modele_ml.json` est retiré du dépôt et `ML_PAR_DEFAUT = False`. Un membre autorisé peut alors placer le modèle dans `data/reference/b02/modele_ml.json` et l'activer avec `EIDOLON_B02_ML=1`.

## Ressources : partagées, vérifiées, jamais silencieuses

| Ressource | Chemin | Installée par |
|---|---|---|
| COG 2026 (`geo_variants.parquet`), PSL | `data/processed/cog/2026/`, `data/reference/psl/` | `make donnees` |
| Dictionnaire français (Lexique 3.83 dérivé, CC BY-SA 4.0), **partagé avec B01** | `data/reference/wordlists/lexique383/mots_courants_fr.txt` | `make donnees` (S3 `reference/wordlists/`) |
| Dictionnaire anglais web2, **partagé avec B01**, non republié (droits non établis) | `data/reference/wordlists/web2/words.txt` | `scripts/recuperer_ressources_b01.py` (EID-FEATURES-01) |
| Lexique B02, stoplist A04, modèle n-grammes | `src/eidolon/indices/b02_ressources/` | Git (ce paquet) |

**Vérification des dictionnaires.** B02 ne copie pas les dictionnaires. Il vérifie leur SHA-256 contre la configuration évaluée (la même que B01 v0.3.0) :
- français : `481dd8eb…` ;
- web2 : `be41ad97…`.

**Dictionnaire absent ou différent.** C'est toujours signalé :
- un `RuntimeWarning` ;
- un message dans `contexte["avertissements"]`, donc dans le bilan de la chaîne ;
- le drapeau `ressources_incompletes` sur **chaque** résultat ;
- `absent` dans `details.versions_ressources`.

Sans dictionnaires, le volume Afnic augmente de 29 %.

## Ce que l'indice écrit dans l'Evidence

| Champ | Contenu |
|---|---|
| `indice`, `version_indice` | `commune_presse`, `b02-0.2.0` |
| `statut` | `calculé` (force au moins faible), `absent`, `non_calculé` (`entrée_invalide`, `entrée_manquante`), `erreur` (le lot continue) |
| `force` | `forte` ≥ 0,75 · `moyenne` ≥ 0,50 · `faible` ≥ 0,25 |
| `valeur` | de 0 à 1 : caractère médiatique du nom, non calibré, fixé a priori |
| `cible` | vide : B02 ne désigne pas de référence imitée |
| `explication` | signaux retenus, malus, avertissement « pas une preuve » |
| `details` | `segmentation`, `signaux` (signal, terme, poids), `drapeaux`, `couverture`, `termes_presse`, `lieux`, `valeur_deterministe`, `score_ml`, `retenu_ml`, `versions_ressources` |

**Aucune vérité terrain n'est lue** : ni la CPPAP (son appartenance n'est plus chargée), ni RRN, ni CopyCop, ni C01.

## Méthode (paramètres gelés)

1. **Normalisation.** Domaine enregistrable (PSL), repli, découpage aux tirets et aux chiffres.
2. **Segmentation** des mots collés, par programmation dynamique, avec :
   - le lexique médiatique tracé (A04 v1, seed-v0, liste a priori FR, EN, DE, IT, ES) ;
   - les lieux du COG, les régions historiques, les gentilés, les pays ;
   - les mots-outils, les mots neutres et les dictionnaires.
3. **Signaux pondérés :**

| Signal | Poids |
|---|---|
| mot de presse non ambigu | 0,55 |
| mot de presse ambigu | 0,30 (0,40 si tout le nom est médiatique) |
| diffusion | 0,45 (tv, fm, tele alignés : 0,35) |
| second mot de presse | +0,10 |
| lieu fort, pays, gentilé | 0,25 |
| lieu faible | 0,10 |
| stoplist A04, en contexte de presse seulement | 0,05 |
| portée | 0,20 |
| éditorial | 0,15, plafonné à 0,25 |
| nombre de média | 0,10 |
| article + mot médiatique | +0,10 |
| presse + connecteur + lieu | +0,05 |
| nom entièrement expliqué | +0,10 |
| nom expliqué à moins de 50 % | × 0,75 |
| commerce | −0,40 (−0,20 avec un mot de presse non ambigu) |

4. **Plafonds :**
   - contexte : 0,45 ;
   - sans mot de presse : 0,55 ;
   - avec des mots de presse ambigus seulement : 0,70 ;
   - un lieu seul ne donne jamais de signal.
5. **Branche ML, en union.** Le modèle n-grammes TF-IDF + régression logistique est décrit dans `MODELE_ML.md`. Seuil : 0,8799. Un nom retenu par le ML seul reste en force `faible` (valeur 0,25 à 0,49), avec le drapeau `ml_seul`. Il n'est jamais retenu en contexte commercial.

## Configurations (B02 gelé ; benchmarks historiques exploratoires)

| | Règles seules | ML seul | Union (livré) | Union, `valeur ≥ 0,50` |
|---|---|---|---|---|
| CopyCop sites /102 (hors B01) | 60 (55) | 47 (39) | **72 (64)** | 47 (42) |
| CopyCop miroirs /37 | 26 | 19 | 29 | 20 |
| C01 médias inventés /182 (hors B01) | 12 (12) | 11 (9) | **20 (18)** | 8 (8) |
| Afnic / jour (nov.) | 47,2 | 31,8 | 67,3 | 17,4 |
| certstream / heure (dév.) | 4 016 | 1 573 | 5 052 | 1 125 |

**CopyCop et RRN/C01 sont des benchmarks historiques exploratoires**, pas des jeux de test indépendants. La liste CopyCop de 102 sites (et 37 miroirs) n'est pas versionnée et diffère des 84 sites de PROPAGIA : son origine reste à documenter ([evaluation-protocole.md](evaluation-protocole.md)). De plus :
- CopyCop a été vu pendant le développement de B01 ;
- C01 est classé à 92 % par des règles lexicales ;
- leurs taux agrégés ont été affichés une fois avant le gel de B02.

Aucun seuil n'a été réglé sur eux.

## Limites

- **Précision.** Estimée sur 300 noms annotés **par IA**, à l'aveugle : ce sont des labels faibles, en cours de revue C05. Sur Afnic de novembre :
  - précision « nom de média » 0,28 pour les règles ;
  - 0,46 pour `valeur ≥ 0,50` ;
  - 3 noms « média » sur 60 pour le ML seul.
- **Médias inventés sans mot de presse** (`derleitstern`, `kaputteampel`) : invisibles pour B02, qui ne voit que le nom. Ils relèvent de B03 et B04.
- **Biais thématique du ML** (foot, agriculture, finance) ; négatifs d'entraînement présumés.
- **Coût en Python pur :**
  - ~60 µs par nom sans ML, 150 à 480 µs avec ML ;
  - une heure certstream en 11 à 16 s sur 8 processus.
