"""LogoTrust (KOR-Labs) : marques ↔ domaines ↔ logos SVG extraits d'enregistrements BIMI avec certificat de marque.

Dépôts : github.com/KOR-Labs/logo-trust (LICENSE : CC BY-SA 4.0) et github.com/josef0x/LogoTrust (contenu
identique, sans fichier LICENSE). Instantané figé dans data/raw/logotrust/<commit>/ (domain_names.json, logos/).
Structure : `domain_names.json` = {marque: [domaines]} ; `logos/<marque>/*.svg`.
Droits : la compilation est sous CC BY-SA 4.0 (attribution + partage à l'identique) ; les logos restent la
propriété de leurs titulaires (marques) — la licence du jeu ne peut pas lever ces droits → redistribution
considérée comme NON acquise pour les images (`rights_class = dataset_cc_by_sa_logo_rights_owner`).
"""
from __future__ import annotations

import json
from pathlib import Path

LICENSE = "CC BY-SA 4.0 (jeu LogoTrust, KOR-Labs)"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"


def load(snapshot: Path) -> dict[str, list[dict]]:
    """{domaine en minuscules: [{'brand', 'files': [Path...]}]}"""
    m = json.loads((snapshot / "domain_names.json").read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = {}
    for brand, doms in m.items():
        d = snapshot / "logos" / brand
        files = sorted(d.glob("*.svg")) if d.is_dir() else []
        for dom in doms:
            out.setdefault(dom.lower().strip(".").removeprefix("www."), []).append({"brand": brand, "files": files})
    return out
