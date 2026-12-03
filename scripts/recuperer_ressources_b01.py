"""Récupère et vérifie les ressources de l'indice B01 (nom) pour reproduire la configuration d'évaluation v0.3.0.

À lancer depuis la racine du dépôt eidolon, après `make installer` et `make donnees` :
    python -I scripts/recuperer_ressources_b01.py              # dictionnaires + vérification complète
    python -I scripts/recuperer_ressources_b01.py --verifier   # vérification seule, rien n'est écrit
    python -I scripts/recuperer_ressources_b01.py --depuis CHEMIN/wordlists   # paquet local au lieu du S3

Dictionnaires installés dans data/reference/wordlists/ :
- lexique383/mots_courants_fr.txt (CC BY-SA 4.0) : depuis le S3 de l'équipe (anonyme), ou reconstruit à
  partir de lexique.org avec --reconstruire-fr ;
- web2/words.txt (non republié, statut de droit non établi) : /usr/share/dict/web2 s'il est identique
  (macOS), sinon FreeBSD au commit figé + correctif publié avec le paquet.
Chaque fichier est vérifié par SHA-256 contre les empreintes écrites ci-dessous (pas contre le S3).

Code de sortie : 0 si la configuration est celle de l'évaluation, 1 sinon (à utiliser avant un benchmark :
`python -I scripts/recuperer_ressources_b01.py --verifier || exit 1`). Pendant le calcul, le mode strict des
indices s'active avec EIDOLON_RESSOURCES_STRICTES=1 (voir src/eidolon/reference/dictionnaires.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
WL = DATA / "reference" / "wordlists"
S3 = "https://minio.lab.sspcloud.fr/paquitop/eidolon/reference/wordlists"
LEXIQUE_URL = "http://www.lexique.org/databases/Lexique383/Lexique383.tsv"
LEXIQUE_SHA = "637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b"
FREEBSD_COMMIT = "4a65e12dfbaba7193e37fcd2e14fbc20776a78b9"
FREEBSD_URL = f"https://raw.githubusercontent.com/freebsd/freebsd-src/{FREEBSD_COMMIT}/share/dict/web2"
FREEBSD_SHA = "92165d95d72a67377e80052b1b9c3d63a4ac402ccd71690c89d949e809738238"
WEB2_SYSTEME = Path("/usr/share/dict/web2")  # macOS

# Configuration de l'évaluation B01 v0.3.0 (02/12/2026) : chemin relatif à la racine → SHA-256
CONFIG = {
    "data/reference/psl/38e0f384d199/public_suffix_list.dat":
        "fae00e78fd8220aff6b470d9f5504627712405712ae6122fa83cb6bd0c80406b",
    "data/processed/cppap/20261130T160807Z/media_domains.parquet":
        "7666525fd26f7dc55217f59e4d461db44964e3da483bd86b00b91b004f45975c",
    "data/processed/cppap/20261130T160807Z/media_reference.parquet":
        "620b7e098a3425065ad23921a71f5243be77fee20137893ae939e18bd6fba104",
    "data/processed/cog/2026/geo_variants.parquet":
        "2f845b9613afe0d42d33b76374eafc31593d7bc221c45c1eab9db312b5d93db1",
    "src/eidolon/reference/institutions.csv":  # A05
        "fffd8671372a1fd976d7e3b36d9622ddffc8a4ae5b5dc7302002a09ba0d51d1c",
}
try:  # empreintes des dictionnaires : une seule source, partagée avec B01 et B02
    from eidolon.reference.dictionnaires import DICTIONNAIRES
    CONFIG.update({rel: empreinte for rel, empreinte in DICTIONNAIRES.values()})
except ImportError:  # paquet eidolon non installé : mêmes valeurs
    CONFIG.update({
        "data/reference/wordlists/web2/words.txt": "be41ad97963bf8dabedd5871d5d691596175269d540956b0f9965a885c2bbab9",
        "data/reference/wordlists/lexique383/mots_courants_fr.txt":
            "481dd8eba9fb159fce182b2a410cd58d5ba1f0bdb7be7b570db87fd6af9a1313"})
CODES_V030 = {  # nom.py v0.3.0 : mêmes règles, mêmes paramètres
    "7fc518acbaa54184565ddb8e6a44e1a1ed8098f1ec3907d0eb2e0743f07a87d8": "v0.3.0 tel que fusionné (PR B01)",
    "86a270bd49a2c4b8ea192477b8eae96581ee65dc730ec73dfba23d880d266e22": "v0.3.0 + contrôle des dictionnaires (comportement identique)",
}
DEPENDANCES = {"rapidfuzz": "3.10.1", "pandas": "2.2.3", "pyarrow": "18.1.0", "idna": "3.10"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _lire(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def _ecrire(cible: Path, contenu: bytes, attendu: str, origine: str) -> None:
    obtenu = hashlib.sha256(contenu).hexdigest()
    if obtenu != attendu:
        raise RuntimeError(f"{cible.name} depuis {origine} : SHA-256 {obtenu[:16]}…, attendu {attendu[:16]}…")
    cible.parent.mkdir(parents=True, exist_ok=True)
    tmp = cible.with_name(cible.name + ".tmp")
    tmp.write_bytes(contenu)
    tmp.replace(cible)
    print(f"  {cible.relative_to(RACINE)} ← {origine}")


def dictionnaire_fr(depuis: Path | None, reconstruire: bool) -> None:
    cible = WL / "lexique383" / "mots_courants_fr.txt"
    attendu = CONFIG["data/reference/wordlists/lexique383/mots_courants_fr.txt"]
    if cible.exists() and sha(cible) == attendu:
        print(f"  {cible.relative_to(RACINE)} : déjà conforme")
        return
    if reconstruire:
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "Lexique383.tsv"
            contenu = _lire(LEXIQUE_URL)
            if hashlib.sha256(contenu).hexdigest() != LEXIQUE_SHA:
                raise RuntimeError("Lexique383.tsv de lexique.org a changé : reconstruction impossible à l'identique")
            src.write_bytes(contenu)
            script = Path(__file__).resolve().parent / "construire_mots_courants_fr.py"
            subprocess.run([sys.executable, "-I", str(script), str(src), str(Path(d) / "fr.txt")], check=True)
            _ecrire(cible, (Path(d) / "fr.txt").read_bytes(), attendu, "lexique.org (reconstruit)")
        for nom in ("LICENCE.txt", "ATTRIBUTION.md"):
            if depuis and (depuis / "lexique383" / nom).exists():
                shutil.copyfile(depuis / "lexique383" / nom, cible.parent / nom)
        return
    for nom in ("mots_courants_fr.txt", "LICENCE.txt", "ATTRIBUTION.md"):
        contenu = (depuis / "lexique383" / nom).read_bytes() if depuis else _lire(f"{S3}/lexique383/{nom}")
        origine = str(depuis) if depuis else "S3 équipe"
        if nom == "mots_courants_fr.txt":
            _ecrire(cible, contenu, attendu, origine)
        else:  # licence et attribution voyagent avec la liste (CC BY-SA 4.0)
            (cible.parent / nom).write_bytes(contenu)


def _correctif(depuis: Path | None) -> dict:
    brut = (depuis / "web2" / "correctif_freebsd_vers_eval.json").read_bytes() if depuis \
        else _lire(f"{S3}/web2/correctif_freebsd_vers_eval.json")
    return json.loads(brut.decode("utf-8"))


def dictionnaire_en(depuis: Path | None) -> None:
    cible = WL / "web2" / "words.txt"
    attendu = CONFIG["data/reference/wordlists/web2/words.txt"]
    if cible.exists() and sha(cible) == attendu:
        print(f"  {cible.relative_to(RACINE)} : déjà conforme")
        return
    systeme = WEB2_SYSTEME
    if systeme.exists() and sha(systeme) == attendu:
        _ecrire(cible, systeme.read_bytes(), attendu, str(systeme))
        return
    base = _lire(FREEBSD_URL)
    if hashlib.sha256(base).hexdigest() != FREEBSD_SHA:
        raise RuntimeError("web2 FreeBSD inattendu au commit figé")
    c = _correctif(depuis)
    lignes = base.decode("utf-8").split("\n")
    for _type, i1, i2, nouvelles in sorted(c["operations"], key=lambda o: o[1], reverse=True):
        lignes[i1:i2] = nouvelles
    _ecrire(cible, "\n".join(lignes).encode("utf-8"), attendu, f"FreeBSD {FREEBSD_COMMIT[:12]} + correctif")


def verifier() -> bool:
    print("Configuration B01 v0.3.0 :")
    ok = True
    for rel, attendu in CONFIG.items():
        p = RACINE / rel
        etat = "absent" if not p.exists() else ("ok" if sha(p) == attendu else "DIFFÉRENT")
        ok &= etat == "ok"
        print(f"  {'✓' if etat == 'ok' else '✗'} {rel} : {etat}")
    # B01 prend le DERNIER dossier PSL et CPPAP par ordre alphabétique : un instantané plus récent l'emporterait
    for parent, attendu in (("data/reference/psl", "38e0f384d199"), ("data/processed/cppap", "20261130T160807Z")):
        d = RACINE / parent
        dossiers = sorted(p.name for p in d.iterdir() if p.is_dir()) if d.exists() else []
        dernier = dossiers[-1] if dossiers else "aucun"
        ok &= dernier == attendu
        print(f"  {'✓' if dernier == attendu else '✗'} {parent}/ : instantané lu = {dernier} (attendu {attendu})")
    nom = RACINE / "src" / "eidolon" / "indices" / "nom.py"
    if nom.exists():
        s = sha(nom)
        print(f"  {'✓' if s in CODES_V030 else '·'} src/eidolon/indices/nom.py : "
              f"{CODES_V030.get(s, 'modifié depuis v0.3.0 (' + s[:12] + ')')}")
    from importlib.metadata import PackageNotFoundError, version
    for paquet, attendu in DEPENDANCES.items():
        try:
            v = version(paquet)
        except PackageNotFoundError:
            v = "absent"
        print(f"  {'✓' if v == attendu else '·'} {paquet} {v} (évaluation : {attendu})")
        ok &= paquet != "rapidfuzz" or v == attendu
    a06 = RACINE / "src" / "eidolon" / "reference" / "medias_etrangers.csv"
    if a06.exists():
        print("  · A06 (medias_etrangers.csv) : chargé par la chaîne T02, PAS par l'évaluation v0.3.0")
    print("Configuration identique à l'évaluation." if ok else "Configuration DIFFÉRENTE de l'évaluation.")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verifier", action="store_true", help="vérifier seulement, ne rien écrire")
    ap.add_argument("--depuis", type=Path, help="paquet wordlists local (copie de reference/wordlists/)")
    ap.add_argument("--reconstruire-fr", action="store_true", help="reconstruire la liste française depuis lexique.org")
    a = ap.parse_args()
    if not a.verifier:
        print("Dictionnaires B01 :")
        for etape in (lambda: dictionnaire_fr(a.depuis, a.reconstruire_fr), lambda: dictionnaire_en(a.depuis)):
            try:
                etape()
            except Exception as exc:  # réseau, S3 pas encore publié, empreinte fausse : on le dit et on vérifie
                print(f"  ✗ échec : {exc}")
    return 0 if verifier() else 1


if __name__ == "__main__":
    sys.exit(main())
