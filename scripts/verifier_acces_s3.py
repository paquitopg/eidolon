"""Vérifie les permissions EFFECTIVES d'un préfixe S3 censé être privé, avant d'y déposer des données restreintes.

Un échec du listing anonyme ne prouve rien : une politique peut autoriser la lecture d'objets (GetObject) sans
autoriser le listing. Le contrôle combine :
  1. l'analyse de la politique du bucket (sortie de `eidolon_s3 s3api get-bucket-policy --bucket <bucket>`) :
     toute déclaration Allow à un principal anonyme (`*`) dont la ressource couvre une clé du préfixe est une fuite.
     Piège : `arn:aws:s3:::paquitop/eidolon*` (sans « / ») couvre AUSSI `eidolon-prive/…` ;
  2. des sondes anonymes réelles (sans identifiants) sur l'objet témoin déjà déposé dans le préfixe :
     GET et HEAD de l'objet, listing du préfixe. Attendu : 403 (ou 404 pour le listing), jamais 200.

Usage :
    eidolon_s3 s3api get-bucket-policy --bucket paquitop --output json > /tmp/politique.json   # (ou absente)
    python scripts/verifier_acces_s3.py --politique /tmp/politique.json \
        --cle eidolon-prive/reference/logos/<livraison>/TEMOIN_ACCES.txt --sonder
Code retour 0 seulement si aucune autorisation anonyme n'est trouvée ET si toutes les sondes sont refusées.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

POINT_ACCES = "https://minio.lab.sspcloud.fr"
LECTURE = {"s3:getobject", "s3:*", "*", "s3:getobjectversion", "s3:getobjectacl"}
LISTE = {"s3:listbucket", "s3:*", "*", "s3:listbucketversions"}


def _liste(x) -> list:
    return x if isinstance(x, list) else [x]


def _anonyme(principal) -> bool:
    if principal == "*":
        return True
    if isinstance(principal, dict):
        return any(v == "*" or (isinstance(v, list) and "*" in v) for v in principal.values())
    return False


def charger_politique(texte: str) -> dict | None:
    """Accepte la politique brute, l'enveloppe {"Policy": "<json>"} de s3api, ou un texte vide (pas de politique)."""
    texte = texte.strip()
    if not texte:
        return None
    d = json.loads(texte)
    if isinstance(d, dict) and isinstance(d.get("Policy"), str):
        d = json.loads(d["Policy"])
    return d


def autorisations_anonymes(politique: dict | None, bucket: str, cle: str) -> list[str]:
    """Déclarations qui laissent un anonyme lire `cle` ou lister son préfixe."""
    if not politique:
        return []
    prefixe = cle.rsplit("/", 1)[0] + "/"
    arn_objet = f"arn:aws:s3:::{bucket}/{cle}"
    arn_bucket = f"arn:aws:s3:::{bucket}"
    trouvees = []
    for i, st in enumerate(_liste(politique.get("Statement", []))):
        if st.get("Effect") != "Allow" or not _anonyme(st.get("Principal")):
            continue
        actions = {a.lower() for a in _liste(st.get("Action", []))}
        ressources = _liste(st.get("Resource", []))
        if actions & LECTURE and any(fnmatch.fnmatchcase(arn_objet, r) for r in ressources):
            trouvees.append(f"déclaration {i} : lecture anonyme de {cle} (ressource {ressources})")
        if actions & LISTE and arn_bucket in ressources:
            cond = json.dumps(st.get("Condition", {}))
            prefixes = [p for c in st.get("Condition", {}).values() if isinstance(c, dict)
                        for p in _liste(c.get("s3:prefix", []))]
            if not prefixes or any(fnmatch.fnmatchcase(prefixe, p if p.endswith("*") else p + "*")
                                   or prefixe.startswith(p) for p in prefixes):
                trouvees.append(f"déclaration {i} : listing anonyme du préfixe {prefixe} (condition {cond})")
    return trouvees


def sonder(bucket: str, cle: str, timeout: int = 30) -> list[tuple[str, int]]:
    """Requêtes HTTP SANS identifiants. Renvoie (requête, code HTTP)."""
    prefixe = cle.rsplit("/", 1)[0] + "/"
    essais = [("GET objet", "GET", f"{POINT_ACCES}/{bucket}/{urllib.parse.quote(cle)}"),
              ("HEAD objet", "HEAD", f"{POINT_ACCES}/{bucket}/{urllib.parse.quote(cle)}"),
              ("LIST préfixe", "GET", f"{POINT_ACCES}/{bucket}/?prefix={urllib.parse.quote(prefixe)}")]
    out = []
    for nom, methode, url in essais:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=methode), timeout=timeout) as r:
                code = r.status
                if nom.startswith("LIST") and b"<Key>" not in r.read():
                    code = 204  # listing autorisé mais vide : à signaler quand même (pas un refus)
        except urllib.error.HTTPError as e:
            code = e.code
        out.append((nom, code))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--politique", required=True, help="fichier JSON de get-bucket-policy ('-' = entrée standard ; "
                                                       "fichier vide = aucune politique)")
    ap.add_argument("--bucket", default="paquitop")
    ap.add_argument("--cle", required=True, help="clé d'un objet témoin DÉJÀ déposé dans le préfixe privé")
    ap.add_argument("--sonder", action="store_true", help="faire aussi les requêtes anonymes réelles")
    a = ap.parse_args(argv)
    texte = sys.stdin.read() if a.politique == "-" else open(a.politique, encoding="utf-8").read()
    fuites = autorisations_anonymes(charger_politique(texte), a.bucket, a.cle)
    for f in fuites:
        print("FUITE (politique) :", f)
    ok = not fuites
    if a.sonder:
        for nom, code in sonder(a.bucket, a.cle):
            refuse = code == 403 or (nom.startswith("LIST") and code == 404)
            print(f"sonde anonyme {nom:13} → HTTP {code} {'refusé' if refuse else 'NON REFUSÉ'}")
            ok &= refuse
    print("RÉSULTAT :", "préfixe privé (aucun accès anonyme détecté)" if ok else "STOP : accès anonyme possible")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
