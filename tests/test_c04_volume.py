"""Tests de C04 (evaluation/c04_volume.py, c04_analyse.py) sur les fixtures du contrat (domaines fictifs).

Vérifient que les outils d'évaluation reproduisent la chaîne sans la modifier : rejeu du score à partir des
Evidence compactes, politique « OU actuel » simulée == retenir(), propriétés des variantes de score.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

from eidolon import pipeline
from eidolon.contract import Candidate, Evidence, lire_jsonl
from eidolon.score.regles_v0 import calculer, charger_config, scorer

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "evaluation"))
import c04_analyse as ca  # noqa: E402
import c04_volume as cv  # noqa: E402

FIX = RACINE / "tests" / "fixtures" / "contract"


@pytest.fixture(scope="module")
def fx():
    return lire_jsonl(FIX / "candidats.jsonl", Candidate), lire_jsonl(FIX / "evidence.jsonl", Evidence)


def _compactes(evidences) -> pd.DataFrame:
    return pd.DataFrame([{"cle": cv.cle_domaine(e.id_candidat.removeprefix("cand:")), "indice": e.indice,
                          "statut": cv._sv(e.statut), "valeur": e.valeur} for e in evidences])


def test_rejeu_v0_identique_a_scorer(fx):
    cands, evs = fx
    ids = {c.id_candidat for c in cands}
    evs = [e for e in evs if e.id_candidat in ids]
    alertes = {cv.cle_domaine(a.id_candidat.removeprefix("cand:")): a for a in scorer(evs, cands)}
    r = ca.rejouer_scores(ca.valeurs_depuis_evidence(_compactes(evs)))
    assert len(r) > 0
    for cle, ligne in r.iterrows():
        a = alertes[cle]
        assert ligne["note_v0.9.0"] == a.indice_usurpation or (pd.isna(ligne["note_v0.9.0"]) and a.indice_usurpation is None)
        assert bool(ligne["alerte_v0.9.0"]) == a.alerte


def test_resume_et_politique_ou(fx):
    cands, evs = fx
    ids = {c.id_candidat for c in cands}
    evs = [e for e in evs if e.id_candidat in ids]
    retenus = {c.id_candidat for c in pipeline.retenir(cands, evs)}
    lignes = cv.resumer(cands, evs, scorer(evs, cands), retenus, agregats=False)
    df = ca.preparer(pd.DataFrame(lignes))
    assert ca.politique(df, 1, 1, 1, True).tolist() == df["retenu"].tolist()
    assert len(df) == len(cands)


def test_agregats_sans_noms(fx):
    cands, evs = fx
    ids = {c.id_candidat for c in cands}
    evs = [e for e in evs if e.id_candidat in ids]
    lignes = cv.resumer(cands, evs, scorer(evs, cands), set(), agregats=True)
    assert all(l["domaine"] is None and l["nom_cible"] is None for l in lignes)


@pytest.mark.parametrize("val", [
    {"nom": 0.9, "infra": 0.6}, {"nom": 1.0, "infra": 0.3}, {"nom": 0.9}, {"nom": 0.5, "infra": 0.6},
    {"nom": 0.0, "infra": 0.6}, {"infra": 0.6}, {"nom": 0.9, "infra": 0.0}, {"nom": None, "infra": 0.6},
    {"nom": 0.95, "infra": 0.6, "contenu": 0.9}])
def test_variantes(val):
    cfg, m = ca.methodes_score()
    v0, sa, mo = (m[k](val)["indice_usurpation"] for k in ("v0.9.0", "sans_appoint", "appoint_monotone"))
    assert m["v0.9.0"](val) == calculer(val, cfg)                      # V0 = production, inchangé
    if v0 is not None and mo is not None:
        assert mo >= v0 and (sa is None or mo >= sa)                     # un appoint ne fait jamais baisser
    sans = {k: x for k, x in val.items() if k not in cfg["appoint"]}
    if sans == val:
        assert mo == v0                                                  # sans appoint : identique à V0
    assert not m["appoint_monotone"](val)["alerte"] or any((val.get(k) or 0) > 0 for k in ("nom", "visuel"))


def test_cas_audit_nom_090_infra_06():
    _, m = ca.methodes_score()
    val = {"nom": 0.9, "infra": 0.6}
    assert m["v0.9.0"](val)["indice_usurpation"] == 75.0 and not m["v0.9.0"](val)["alerte"]
    assert m["appoint_monotone"](val)["indice_usurpation"] == 90.0 and m["appoint_monotone"](val)["alerte"]
    assert m["sans_appoint"](val)["alerte"]
