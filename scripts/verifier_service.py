"""T05 : vérifie qu'un service (Onyxia ou poste local) est prêt à faire tourner eidolon, et le prouve.

    python -I scripts/verifier_service.py          # dernière étape de `make onyxia`
    python -I scripts/verifier_service.py --json   # même contrôle, sortie JSON (à garder comme preuve)

Contrôles, chacun « ok » ou « à corriger » avec la commande qui corrige :
  python      3.12 ou 3.13 (pyproject.toml)
  donnees     listes Afnic quotidiennes et Public Suffix List présentes (make donnees)
  ressources  dictionnaires de B01 et B02 (scripts/recuperer_ressources_b01.py) : facultatifs, avertissement seulement
  sorties     data/out/ contient au moins une journée d'alertes (make pipeline)
  front       interface construite (app/web/dist/index.html)
  api         l'API répond, lit les sorties et ne signale aucun problème (sans ouvrir de port)
  modele_b04  modèle de l'indice de contenu en cache local (facultatif : sinon B04 le télécharge depuis Hugging Face)

N'accède à aucun service extérieur. Code de sortie 0 si tous les contrôles obligatoires passent.
"""
from __future__ import annotations

import json
import platform
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"


def controles() -> list[dict]:
    out = []

    def ajouter(nom, ok, detail, correction="", obligatoire=True):
        out.append({"controle": nom, "ok": bool(ok), "obligatoire": obligatoire, "detail": detail,
                    "correction": "" if ok else correction})

    v = sys.version_info
    ajouter("python", (3, 12) <= (v.major, v.minor) <= (3, 13), platform.python_version(),
            "recréer .venv avec Python 3.12 ou 3.13 : make installer")
    afnic = sorted((DATA / "afnic" / "quotidien").glob("*_CREA_fr.txt"))
    psl = list((DATA / "reference" / "psl").glob("*/public_suffix_list.dat"))
    ajouter("donnees", afnic and psl, f"{len(afnic)} journées Afnic, PSL {'présente' if psl else 'absente'}", "make donnees")
    dicos = [DATA / "reference" / "wordlists" / "web2" / "words.txt",
             DATA / "reference" / "wordlists" / "lexique383" / "mots_courants_fr.txt"]
    presents = [d.parent.name for d in dicos if d.exists()]
    ajouter("ressources", len(presents) == len(dicos), f"dictionnaires présents : {presents or 'aucun'}",
            ".venv/bin/python -I scripts/recuperer_ressources_b01.py", obligatoire=False)
    alertes = sorted((DATA / "out" / "alerts").glob("*.jsonl.gz"))
    ajouter("sorties", alertes, f"{len(alertes)} journée(s) d'alertes dans data/out/", "make pipeline")
    front = RACINE / "app" / "web" / "dist" / "index.html"
    ajouter("front", front.exists(), "app/web/dist/index.html " + ("présent" if front.exists() else "absent"),
            "make app/web/dist/index.html (Node.js 18 ou plus)")
    try:
        from fastapi.testclient import TestClient
        sys.path.insert(0, str(RACINE))
        from app.api.main import app
        r = TestClient(app).get("/api/sante").json()
        ok = r.get("origine") == "sorties" and r.get("alertes", 0) > 0 and not r.get("problemes")
        ajouter("api", ok, f"origine {r.get('origine')}, {r.get('alertes')} alertes, problèmes : {r.get('problemes') or 'aucun'}",
                "make pipeline, puis relancer ce contrôle")
    except Exception as e:  # noqa: BLE001 — le contrôle doit dire pourquoi, pas planter
        ajouter("api", False, f"{type(e).__name__} : {e}"[:200], 'pip install -e ".[app]"')
    modele = any((DATA / "models").glob("*multilingual-e5-base*")) if (DATA / "models").exists() else False
    ajouter("modele_b04", modele, "modèle en cache local" if modele else "absent (B04 le téléchargerait depuis Hugging Face)",
            'pip install -e ".[contenu]", puis un premier calcul de B04 avec le réseau', obligatoire=False)
    return out


def main() -> int:
    c = controles()
    rapport = {"date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "machine": socket.gethostname(),
               "systeme": platform.platform(), "controles": c,
               "pret": all(x["ok"] for x in c if x["obligatoire"])}
    if "--json" in sys.argv:
        print(json.dumps(rapport, ensure_ascii=False, indent=1))
    else:
        print(f"Vérification du service {rapport['machine']} ({rapport['date_utc']})")
        for x in c:
            marque = "ok " if x["ok"] else ("!! " if x["obligatoire"] else "-- ")
            print(f"  {marque} {x['controle']:<11} {x['detail']}" + (f"\n        → {x['correction']}" if x["correction"] else ""))
        print("PRÊT" if rapport["pret"] else "PAS PRÊT : corriger les lignes « !! »")
    return 0 if rapport["pret"] else 1


if __name__ == "__main__":
    sys.exit(main())
