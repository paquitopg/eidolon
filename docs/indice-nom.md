# Indice `nom` (B01) — ressemblance du nom, v0.3.0

**Rôle.** Générer des candidats en privilégiant le **rappel**. Pour chaque nom d'hôte observé, l'indice dit s'il reprend le nom d'un média ou d'une institution de référence, lequel, comment, et avec quelle force. **Ce n'est jamais une preuve ni une probabilité de malveillance** : un rapprochement faible est conservé, avec une priorité plus basse.

- Code : `src/eidolon/indices/nom.py` (moteur + adaptateur `Evidence`, contrat 0.5.0).
- Tests : `tests/test_indice_nom.py`.
- Fixtures : `tests/fixtures/b01/`.
- Dépendance ajoutée : `rapidfuzz==3.10.1`. Les autres (`pandas`, `pyarrow`, `idna`, `numpy` par pandas) sont déjà dans `requirements-referentiel.txt`.

## Utilisation

```python
from pathlib import Path
from eidolon.indices import nom
ctx = nom.construire_contexte(Path("."), csv_complementaires={
          "institutions": Path("src/eidolon/reference/institutions.csv"),          # A05
          "medias_etrangers": Path("src/eidolon/reference/medias_etrangers.csv")})  # A06
evidences = nom.evaluer_lot(candidats, {"b01": ctx, "calcule_le": "2026-12-03T10:00:00Z"})  # une Evidence par nom d'hôte
```

- **Référentiels lus sous `data/`** (S3 `reference/`) : CPPAP, COG 2026, PSL, lexique de presse.
- **Dictionnaires** : `data/reference/wordlists/web2/words.txt` et `data/reference/wordlists/lexique383/mots_courants_fr.txt`, partagés avec B02.
  - `make donnees` installe la liste française depuis le S3. Le script `scripts/recuperer_ressources_b01.py` reconstruit web2, qui n'est pas republié pour des raisons de droits.
  - Sans eux, l'indice tourne en **mode dégradé** : avertissement `RuntimeWarning`, et `absent` dans `details.versions_referentiels`. Les résultats diffèrent alors de l'évaluation : +64 % de candidats sur Afnic sans aucun dictionnaire.
- **Mode strict, obligatoire pour les benchmarks** : `EIDOLON_RESSOURCES_STRICTES=1`. Un dictionnaire absent ou d'empreinte différente lève `RessourcesNonConformes` (`src/eidolon/reference/dictionnaires.py`).
- **Vérifier toute la configuration évaluée** : `python -I scripts/recuperer_ressources_b01.py --verifier`. Le script contrôle PSL, CPPAP, COG, A05, les dictionnaires et les dépendances, et renvoie le code 1 en cas d'écart.
  - B01 lit le dernier instantané PSL et CPPAP par ordre alphabétique.
  - L'évaluation v0.3.0 chargeait A05 seulement ; la chaîne T02 charge aussi A06, vide à ce jour.
- **Performances** : contexte construit en ~2 à 5 s ; ~150 µs par nom d'hôte et par processus ; ~0,5 Go de mémoire.
- **Domaines officiels** : A07 les écarte déjà (`reference/charger.domaines_officiels()`, mêmes sources CPPAP + A05). Si l'un d'eux arrive quand même, l'indice rend `absent`, sans mentionner le référentiel (contrat §4).

## Ce que le score lit (`Evidence`)

| Champ | Contenu |
|---|---|
| `statut` | `calculé` · `absent` · `non_calculé` (`entrée_invalide` ou `entrée_manquante`) · `erreur` |
| `valeur` | **force du rapprochement, de 0 à 1** (convention ci-dessous) ; 0 si absent ; vide si non calculé ou erreur |
| `force` | dérivée de `valeur` : `forte` ≥ 0,85 · `moyenne` ≥ 0,60 · `faible` · `aucune` si absent |
| `cible` | référence imitée : `dom:lemonde.fr` (CPPAP), `inst:diplomatie.gouv.fr` (A05), `media:…` (A06), `titre:…` |
| `explication` | phrase pour l'analyste, avec « à nuancer : … » si la marque est ambiguë |
| `details` (non lu par le score) | `type`, `ambigue`, distances (Damerau, Levenshtein, normalisée), référence (nom, domaine, source, alias), drapeaux, ≤ 5 correspondances, versions des référentiels |

`score/regles_v0.py` (B06) prend `valeur` tel quel : poids `nom` = 0,25, et, si un candidat a plusieurs noms d'hôte, l'Evidence calculée de plus forte valeur. **Aucune conversion n'est nécessaire.**

## Convention de `valeur` (fixée a priori, non calibrée)

| Correspondance | Valeur |
|---|---|
| Même nom sur une autre extension (`lemonde.ltd`, `diplomatie.gouv.fm`), nom + extension (`lemonde-fr.com`), domaine officiel en sous-domaine, homoglyphe (`lеmonde.fr`, `lernonde.fr`) | 1,0 |
| Même nom, autre graphie (`le-monde.fr`) | 0,8 |
| Distance d'édition (`20minuts.com` : 1 − 1/9 = 0,889) | 1 − distance / longueur de la référence |
| Marque entière + affixes reconnus (`bref-france24.fr` : 0,767) | 0,5 + 0,4 × part du nom couverte par la marque ; × 0,7 si les autres segments ne sont pas des affixes reconnus |
| Titre identique / à 1 modification | 0,55 / 0,5 |
| Nom entier en sous-domaine | 0,55 |

Modulateurs :
- **× 0,5** si la marque est ambiguë (moins de 5 lettres, nom de lieu, terme de presse, mot courant anglais ou français), **sauf** quand le domaine officiel entier est reproduit ;
- **× 0,5** si seuls des chiffres diffèrent ;
- **× 0,9** si la correspondance passe par un alias.

## Types de correspondance

`meme_nom_autre_extension` · `nom_plus_extension` · `domaine_officiel_en_sous_domaine` · `homoglyphe` · `meme_nom_autre_graphie` · `distance_edition` · `marque_avec_affixe` · `nom_en_sous_domaine` · `titre_identique` · `titre_distance_edition`.

Ce que l'indice ne fait **pas** :
- **pas de recherche de sous-chaîne quelconque** : `bellemondeboutique.com` n'est pas retenu ;
- **pas de lecture du contenu** ;
- **aucune vérité terrain**.

## Ressources lexicales et licences

| Ressource | Licence | Statut |
|---|---|---|
| Lexique 3.83 (New & Pallier ; openlexicon) | CC BY-SA 4.0 | **pas dans le dépôt**. La liste dérivée `mots_courants_fr.txt` ne se redistribue qu'avec attribution, mention de la licence et des modifications, et sous CC BY-SA 4.0 (partage à l'identique). Citer New, Pallier, Brysbaert & Ferrand (2004), *Behavior Research Methods* 36(3), 516–524 |
| web2 (Webster 1934, BSD) | domaine public selon le fournisseur | pas dans le dépôt |
| CPPAP, COG | Licence Ouverte 2.0 | via S3 `reference/` |
| Public Suffix List | MPL 2.0 | via `data/reference/psl/` |

## Résultats de référence (heures certstream du 02/12, Afnic octobre et novembre 2026)

- **Certstream** : ~1 700 à 1 900 domaines candidats par heure, dont ~170 `forte`. Une heure complète se traite en 75 à 100 s sur 8 processus.
- **Afnic** : 1 383 domaines candidats sur 61 jours, soit ~23 par jour.
- **RRN** : 48 domaines retenus sur 648 ; les 5 domaines dont la marque, nommée par la source, est dans le référentiel sont retrouvés avec la bonne marque.
- **CopyCop** : 12 sites retenus sur 102 (liste de 102 sites non versionnée, différente des 84 sites de PROPAGIA : origine à documenter, voir [evaluation-protocole.md](evaluation-protocole.md)). Ce n'est pas un benchmark indépendant.
