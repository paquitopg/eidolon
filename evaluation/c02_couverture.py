"""C02 : part des domaines RRN visibles dans les journaux de certificats, et part en .fr.

Plafond honnête de l'étage 1 : un domaine sans certificat TLS échappe à certstream ; un .fr
sans certificat reste visible par la liste quotidienne de l'Afnic.

Usage :
    python evaluation/c02_couverture.py [data/rrn_certificats.csv] [evaluation/c02_couverture.md]

Lit le résumé produit par `scripts/premiers_certificats.py resumer` (historique crt.sh complet
de chaque domaine RRN). Ne dépend pas du flux certstream : relancer ne change les chiffres que
si la collecte crt.sh change. Bibliothèque standard uniquement.
"""
from __future__ import annotations

import csv
import statistics
import sys
from datetime import date, datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
ENTREE = RACINE / "data" / "rrn_certificats.csv"  # config.RRN_CERTIFICATS
SORTIE = RACINE / "evaluation" / "c02_couverture.md"
NON_MESURES = {"échec", "non collecté"}


def lire(chemin: Path) -> list[dict]:
    with Path(chemin).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def mesurer(lignes: list[dict]) -> dict:
    mesures = [l for l in lignes if l["statut"] not in NON_MESURES]
    dates = [l for l in mesures if l["cree_le"]]
    apres = [l for l in dates if l["premier_apres_creation"]]
    delais = sorted((datetime.fromisoformat(l["premier_apres_creation"]).date() - date.fromisoformat(l["cree_le"])).days
                    for l in apres)
    fr = [l for l in lignes if l["domaine"].endswith(".fr")]
    return {
        "total": len(lignes),
        "echecs": len(lignes) - len(mesures),
        "mesures": len(mesures),
        "avec_certificat": sum(l["statut"] == "certificats" for l in mesures),
        "sans_certificat": sorted(l["domaine"] for l in mesures if l["statut"] == "aucun certificat"),
        "dates": len(dates),
        "certificat_apres_creation": len(apres),
        "seulement_avant_creation": sorted(l["domaine"] for l in dates
                                           if l["statut"] == "certificats" and not l["premier_apres_creation"]),
        "delais": delais,
        "delai_median": statistics.median(delais) if delais else None,
        "sous_1_jour": sum(d <= 1 for d in delais),
        "sous_7_jours": sum(d <= 7 for d in delais),
        "fr": len(fr),
        "fr_avec_certificat": sum(l["statut"] == "certificats" for l in fr),
        "fr_domaines": sorted(l["domaine"] for l in fr),
    }


def _part(n: int, d: int) -> str:
    return f"**{n} / {d}** ({100 * n / d:.1f} %)".replace(".", ",") if d else f"{n} / 0"


def rapport(m: dict, source: Path) -> str:
    q90 = m["delais"][int(0.9 * (len(m["delais"]) - 1))] if m["delais"] else None
    return f"""# C02 : couverture TLS et .fr des domaines RRN

Généré par `evaluation/c02_couverture.py` le {date.today().isoformat()}, à partir de `{Path(source).name}` (historique crt.sh de chaque domaine RRN publié par VIGINUM : `NDD_RRN.csv` et bundle STIX).

## Les deux chiffres

- **Visibles dans les journaux de certificats :** {_part(m["avec_certificat"], m["mesures"])} des domaines RRN ont émis au moins un certificat TLS. Parmi ceux dont la date de création est connue, {_part(m["certificat_apres_creation"], m["dates"])} ont un certificat émis après leur création, donc par la campagne elle-même.
- **En .fr :** {_part(m["fr"], m["total"])} ({", ".join(m["fr_domaines"]) or "aucun"}), dont {m["fr_avec_certificat"]} avec certificat. Pour RRN, la liste Afnic n'ajoute presque rien aux journaux de certificats ; elle compte pour les campagnes en .fr comme celle de CopyCop aux municipales 2026.

## Délai entre la création et le premier certificat

Sur les {m["certificat_apres_creation"]} domaines datés avec un certificat après création : délai médian de **{m["delai_median"]} jour(s)** ; {_part(m["sous_1_jour"], m["certificat_apres_creation"])} en un jour au plus, {_part(m["sous_7_jours"], m["certificat_apres_creation"])} en une semaine au plus ; 90 % en {q90} jour(s) au plus. Un domaine RRN devient donc visible dans les journaux le jour de son enregistrement, ou presque.

## Limites

- **Historique, pas flux :** ces chiffres viennent de crt.sh, pas de certstream ; ils disent ce que les journaux auraient montré, pas ce que notre enregistrement de 36 h a vu.
- **Ancien propriétaire :** un certificat émis avant la création peut appartenir à un ancien propriétaire du nom. Seul le second chiffre (certificat après création) l'exclut. Domaines dans ce cas : {", ".join(m["seulement_avant_creation"]) or "aucun"}.
- **Dates :** création connue au jour près (tolérance d'un jour avant la création, Let's Encrypt antidatant d'une heure) ; {m["mesures"] - m["dates"]} domaines du seul bundle STIX n'ont pas de date de création.
- **Sans certificat ({len(m["sans_certificat"])}) :** {", ".join(m["sans_certificat"]) or "aucun"}. Invisibles pour l'étage 1 par ce canal.
- **Collecte :** {m["total"]} domaines, {m["echecs"]} non mesurés (échec crt.sh), exclus des dénominateurs.
- **Vérité terrain :** ce fichier lit RRN ; il reste dans `evaluation/`, seul endroit autorisé.
"""


def main(entree: Path = ENTREE, sortie: Path = SORTIE) -> None:
    texte = rapport(mesurer(lire(entree)), entree)
    Path(sortie).write_text(texte, encoding="utf-8")
    print(texte)


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:3]))
