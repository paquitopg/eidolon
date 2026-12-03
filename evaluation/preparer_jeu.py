"""Livraison du jeu d'évaluation complet (Data science : C03, B06, B07), propre et documenté.

    python evaluation/preparer_jeu.py     # après jeu_score.py et jeu_contenu.py

Sortie : data/evaluation/livraison/ (hors Git) et une archive livraison.zip à transmettre (préfixe privé ou Drive,
jamais le S3 public : flux bruts et contenu de vrais médias, voir docs/conformite-cnil.md).
    jeu_complet.csv       une ligne par domaine : étiquette, partie, valeurs des indices, mesures de contenu
    pages.jsonl           une ligne par page archivée : titres et texte (pour travailler sur le contenu lui-même)
    LISEZMOI.md           colonnes, découpage, règles et limites
L'archive ajoute le protocole (docs/evaluation-protocole.md). Le choix de ce qui est annoté (C05) est laissé à Data science.
"""
from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
EVAL = RACINE / "data" / "evaluation"
SORTIE = EVAL / "livraison"

COLONNES = ["domaine", "etiquette", "origine", "partie", "jour", "signale_naissance",
            "nom", "commune_presse", "infra",
            "a_page", "page_active", "nom_dans_page", "nait_vide", "nb_car_max", "nb_ids_suivi", "id_partage_nb", "traces_ia"]

LISEZMOI = """# Jeu d'évaluation eidolon

Préparé le {date} à partir du rejeu A07b (`evaluation/rejeu.py`), de `evaluation/jeu_score.py` et de la collecte
Wayback (`evaluation/collecte_wayback.py`, `evaluation/jeu_contenu.py`). Protocole : `docs/evaluation-protocole.md`.

**Usage : évaluation seulement.** Ni Git, ni S3 public (flux bruts, contenu de vrais médias). À effacer à la fin du
hackathon (D05).

## Fichiers
- `jeu_complet.csv` : {n} domaines, une ligne par domaine.
- `pages.jsonl` : {p} pages archivées (Wayback Machine), une ligne par page, avec titres d'articles et texte.
- `protocole_evaluation.md` : le protocole (règles, registre des fuites, mesures, ce qu'on annonce).
- Annotation (C05) : à choisir par Data science. `etiquette` = 0 hors CPPAP veut dire « non vérifié » ;
  `signale_naissance` et les valeurs des indices permettent de choisir quoi faire annoter.

## Colonnes de jeu_complet.csv
| Colonne | Sens |
|---|---|
| `domaine` | domaine enregistrable |
| `etiquette` | 1 = faux site connu (RRN : VIGINUM ; CopyCop : PROPAGIA) ; 0 = média de référence (CPPAP, légitime mais **non vérifié** comme négatif) ou domaine ordinaire **non vérifié** |
| `origine` | d'où vient la ligne (tableau ci-dessous) |
| `partie` | entrainement, validation, test_rrn, test_copycop, test_vrais |
| `jour` | jour d'apparition (les domaines d'un même jour se comparent entre eux) |
| `signale_naissance` | 1 si au moins un indice de naissance a signalé le domaine |
| `nom`, `commune_presse`, `infra` | valeur de chaque indice, de 0 (rien) à 1 (très suspect) ; vide = non calculé |
| `a_page` | une page archivée a été trouvée (vide = domaine non collecté sur la Wayback Machine) |
| `page_active` | au moins une page avec un vrai contenu (≥ 300 caractères ; ni parking, ni installation par défaut, ni avertissement Cloudflare, ni revendeur de domaines) |
| `nom_dans_page` | une page active cite le nom du site ; 0 = page sans rapport (domaine repris par un autre, modèle recopié) : à vérifier, l'étiquette peut ne plus valoir pour le contenu |
| `nait_vide` | la première page après la création était vide (mise en sommeil) |
| `nb_car_max` | caractères de texte de la page la plus riche |
| `nb_ids_suivi`, `id_partage_nb` | identifiants Google Analytics / Tag Manager trouvés, et nombre d'autres domaines qui les partagent |
| `traces_ia` | formules d'IA publiées telles quelles (« Je suis désolé, mais je ne peux… ») |

## Origines et parties
| origine | partie | contenu |
|---|---|---|
{origines}

## Règles
1. **Régler sur `entrainement` (et `validation`), mesurer une seule fois sur les `test_*`.**
2. Séparer par **jour** ou par **domaine**, jamais au hasard (les faux sites d'une campagne se ressemblent).
3. **Seuil d'alerte** : le choisir au vrai ratio. Sur les jours CopyCop : 0,3 % de faux parmi tous les .fr, ~8 % parmi
   les domaines signalés. Un seuil choisi sur un jeu équilibré déclencherait beaucoup trop d'alertes.
4. **Mesure recommandée : rappel à budget**, faux sites parmi les k premiers domaines de chaque jour (k = 10, 25, 50),
   sur `test_copycop` (seule partie avec la botte de foin complète du jour, au vrai ratio).
5. `origine` et `partie` ne sont **jamais** des variables explicatives.

## Limites à connaître
- **Contenu, entraînement maigre** : RRN 2022 n'a presque pas été archivé (18 pages actives sur 352). Pour le
  contenu, régler plutôt sur RRN 2022 + 2023 et tester sur RRN 2024-2025 et CopyCop.
- **Vrais médias CPPAP** : ils ne passent jamais dans la chaîne (A07 les écarte), donc `nom`, `commune_presse`, `infra`
  sont vides. Ce sont des références légitimes, **non vérifiées comme négatives** (un domaine CPPAP peut avoir été
  repris : voir `nom_dans_page`). Utiles pour le contenu ; le dire avec tout chiffre qui les utilise.
- **Domaines ordinaires** (`etiquette` = 0, hors CPPAP) : non vérifiés. Une annotation manuelle (C05) est prévue.
- **Fuites connues** (registre du protocole) : RRN 2022 a réglé B03 ; les affixes de B01 ont été écrits en voyant
  CopyCop ; le lexique de B02 est à confirmer.
- Seuls ~25 % des domaines ordinaires signalés ont une page archivée avec du contenu.
- Une ligne par domaine : un domaine présent à la fois en entraînement et en test (domaine recréé en 2026 après une
  première vie en 2025) n'est gardé que dans le test.
"""


def main() -> None:
    from datetime import date
    score = list(csv.DictReader(open(EVAL / "jeu_score" / "jeu_score.csv", encoding="utf-8")))
    contenu = {l["domaine"]: l for l in csv.DictReader(open(EVAL / "jeu_contenu" / "jeu_contenu.csv", encoding="utf-8"))}
    lignes = []

    def ligne(s: dict, c: dict | None) -> dict:
        c = c or {}
        return {"domaine": s["domaine"], "etiquette": s["etiquette"], "origine": s["origine"], "partie": s["partie"],
                "jour": s.get("jour", ""), "signale_naissance": "" if s.get("nb_signaux", "") == "" else int(s["nb_signaux"] != "0"),
                "nom": s.get("nom_valeur", ""), "commune_presse": s.get("commune_presse_valeur", ""),
                "infra": s.get("infra_valeur", ""),
                **{k: c.get(k, "") for k in ("a_page", "page_active", "nom_dans_page", "nait_vide", "nb_car_max", "nb_ids_suivi",
                                             "id_partage_nb", "traces_ia")}}

    vus = set()
    for s in score:
        lignes.append(ligne(s, contenu.get(s["domaine"])))
        vus.add(s["domaine"])
    for d, c in contenu.items():  # vrais médias CPPAP : seulement dans le jeu de contenu
        if d not in vus:
            lignes.append(ligne(c, c))
    # Une ligne par domaine. Un domaine présent dans une partie test (ou validation) est retiré de l'entraînement :
    # même nom, mêmes valeurs d'indices, sinon fuite (domaines recréés en 2026 après une première vie en 2025).
    hors_entrainement = {l["domaine"] for l in lignes if l["partie"] != "entrainement"}
    avant, uniques, retires = len(lignes), {}, 0
    for l in lignes:
        if l["partie"] == "entrainement" and l["domaine"] in hors_entrainement:
            retires += 1
            continue
        uniques.setdefault(l["domaine"], l)
    lignes = list(uniques.values())
    print(f"{avant - len(lignes)} lignes retirées ({retires} domaines de l'entraînement aussi présents en validation "
          f"ou en test, le reste en double dans l'entraînement)")
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "jeu_complet.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(lignes)
    garder = ("domaine", "etiquette", "partie", "origine", "horodatage", "moment", "vide", "url_archive", "titre_site",
              "titres", "texte", "nb_caracteres", "ids_suivi", "nom_dans_page")
    n_pages = 0
    par_domaine = {l["domaine"]: l for l in lignes}  # partie, étiquette, origine : une seule source, jeu_complet.csv
    with open(EVAL / "jeu_contenu" / "jeu_contenu.jsonl", encoding="utf-8") as src, \
            open(SORTIE / "pages.jsonl", "w", encoding="utf-8") as out:
        for l in src:
            if l.strip():
                x = json.loads(l)
                if x["domaine"] in par_domaine:
                    b = par_domaine[x["domaine"]]
                    x.update(partie=b["partie"], origine=b["origine"], etiquette=int(b["etiquette"] or 0))
                out.write(json.dumps({k: x[k] for k in garder if k in x}, ensure_ascii=False) + "\n")
                n_pages += 1
    comptes = {}
    for l in lignes:
        k = (l["origine"], l["partie"])
        a = comptes.setdefault(k, [0, 0, 0])
        a[0] += 1
        a[1] += l["etiquette"] in ("1", 1)
        a[2] += l["page_active"] in ("1", 1)
    origines = "\n".join(f"| `{o}` | {p} | {n} domaines, dont {f} faux ; {a} avec une page active |"
                         for (o, p), (n, f, a) in sorted(comptes.items(), key=lambda kv: kv[0][1]))
    (SORTIE / "LISEZMOI.md").write_text(LISEZMOI.format(date=date.today().isoformat(), n=len(lignes), p=n_pages,
                                                        origines=origines), encoding="utf-8")
    with zipfile.ZipFile(EVAL / "livraison.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("jeu_complet.csv", "pages.jsonl", "LISEZMOI.md"):
            z.write(SORTIE / f, f"jeu_eidolon/{f}")
        z.write(RACINE / "docs" / "evaluation-protocole.md", "jeu_eidolon/protocole_evaluation.md")
    print(f"{len(lignes)} domaines, {n_pages} pages → {SORTIE}/ ; archive : {EVAL / 'livraison.zip'} "
          f"({(EVAL / 'livraison.zip').stat().st_size / 1e6:.1f} Mo)")
    print(origines)


if __name__ == "__main__":
    main()
