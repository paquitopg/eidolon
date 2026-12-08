"""S8 : second axe d'investigation (score/second_axe.py, s8-0.1.0, expérimental). Domaines fictifs."""
import itertools
import sys
import types
from dataclasses import replace

import pytest

from eidolon import pipeline
from eidolon.contract import Candidate, Evidence, Force, lire_jsonl
from eidolon.score import second_axe as S
from eidolon.score.regles_corroboration import scorer
from pathlib import Path

FIX = Path(__file__).parent / "fixtures" / "contract"


@pytest.fixture(scope="module")
def cfg():
    return S.charger_config()


def C(**kw):
    noms = {"b02": "commune_presse", "d02": "propagation"}
    return {noms.get(k, k): ("calculé", v) for k, v in kw.items()}


def test_config(cfg):
    assert cfg["version"] == "s8-0.1.0" and cfg["actif"] is False
    assert cfg["decision"] == {"familles_min": 2, "seuil": 56.25}
    assert "nom" not in cfg["familles"].values() and "visuel" not in cfg["familles"].values()


@pytest.mark.parametrize("avant, apres, motif", [
    ('b02 = "commune_presse"', 'b02 = "nom"', "usurpation"),
    ("familles_min = 2", "familles_min = 1", "familles_min"),
    ("contenu = 0.8\n", "contenu = 1.8\n", "beta"),
])
def test_config_refuse_les_incoherences(tmp_path, avant, apres, motif):
    t = S.CONFIG.read_text()
    assert avant in t
    (tmp_path / "s8.toml").write_text(t.replace(avant, apres, 1))
    with pytest.raises(ValueError, match=motif):
        S.charger_config(tmp_path / "s8.toml")


def test_formule_exacte_et_ancre(cfg):
    r = S.calculer(C(b02=0.75, infra=0.6), cfg)
    assert r["note"] == pytest.approx(100 * (1 - (1 - 0.5 * 0.75) * (1 - 0.5 * 0.6)), abs=0.06) and r["dossier"]
    assert S.calculer(C(b02=0.8, infra=0.6, contenu=0.8), cfg)["note"] == pytest.approx(84.9, abs=0.05)


@pytest.mark.parametrize("etats, dossier", [
    (C(b02=1.0), False), (C(infra=0.6), False), (C(contenu=1.0), False),          # une famille seule : jamais
    (C(b02=0.5, infra=0.6), False), (C(b02=1.0, infra=0.3), True),
    (C(infra=0.6, contenu=0.5), True),                                            # média inventé SANS B02
    (C(infra=0.3, contenu=0.3), False), (C(infra=0.3, contenu=0.6), False), (C(b02=0.4, contenu=0.6), True),
])
def test_quand_un_dossier_remonte(cfg, etats, dossier):
    assert S.calculer(etats, cfg)["dossier"] is dossier


VALS = (0, 0.3, 0.6, 1.0)


def test_bornes_monotonie_contributions(cfg):
    for b02, infra, contenu, d02 in itertools.product(VALS, (0, 0.3, 0.6), VALS, VALS):
        r = S.calculer(C(b02=b02, infra=infra, contenu=contenu, d02=d02), cfg)
        assert 0 <= r["note"] <= 100
        assert sum(r["contributions"].values()) == pytest.approx(r["note"], abs=1e-9)
        assert set(r["contributions"]) == {f for f, v in r["valeurs"].items() if v > 0}
        for k, v in (("b02", b02), ("infra", infra), ("contenu", contenu), ("d02", d02)):
            plus = {"b02": b02, "infra": infra, "contenu": contenu, "d02": d02, k: min(v + 0.3, 0.6 if k == "infra" else 1.0)}
            r2 = S.calculer(C(**plus), cfg)
            assert r2["note"] >= r["note"] and r2["dossier"] >= r["dossier"]


def test_donnees_manquantes(cfg):
    et = {"commune_presse": ("calculé", 0.8), "infra": ("absent", 0.0), "contenu": ("non_calculé", None)}
    r = S.calculer(et, cfg)
    assert r["note"] == 40.0 and not r["dossier"]
    assert r["inconnues"] == ["contenu"] and r["hors_chaine"] == ["d02"] and r["evaluees"] == ["b02", "infra"]
    assert r["borne_haute"] == pytest.approx(100 * (1 - 0.6 * 0.2), abs=0.05)      # contenu au max ; D02 hors chaîne
    assert S.calculer({**et, "contenu": ("erreur", None)}, cfg)["inconnues"] == ["contenu"]


def test_ne_lit_ni_nom_ni_visuel(cfg):
    a = S.calculer(C(b02=0.8, infra=0.6), cfg)
    b = S.calculer({**C(b02=0.8, infra=0.6), "nom": ("calculé", 1.0), "visuel": ("calculé", 1.0)}, cfg)
    assert a == b


def test_annoter_ne_touche_ni_indice_ni_alerte_ni_contributions(cfg):
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    evs = lire_jsonl(FIX / "evidence.jsonl", Evidence)
    avant = scorer(evs, cands)
    apres = S.annoter(avant, evs, cfg)
    for a, b in zip(avant, apres):
        assert (a.indice_usurpation, a.alerte, a.contributions, a.id_alerte) == (b.indice_usurpation, b.alerte, b.contributions, b.id_alerte)
        assert b.erreurs() == []
        if b.explication != a.explication:
            assert b.explication.startswith(a.explication.rstrip()) and "second axe S8" in b.explication
            assert b.versions["second_axe"] == "s8-0.1.0" and "verdict" not in b.explication.lower()


def test_chaine_desactive_par_defaut_active_par_configuration(monkeypatch):
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    vals = {"commune_presse": 0.8, "infra": 0.6}

    def faux(nom):
        m = types.ModuleType(f"eidolon.indices.{nom}")
        m.NOM, m.VERSION = nom, "test-1"
        m.evaluer_lot = lambda cs, ctx: [Evidence(
            id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom, version_indice="test-1",
            statut="calculé", calcule_le=ctx["calcule_le"], provenance=c.provenance, force=Force.MOYENNE.value,
            valeur=vals[nom], explication="test.") for c in cs for h in c.noms_hote]
        return m
    for nom in vals:
        monkeypatch.setitem(sys.modules, f"eidolon.indices.{nom}", faux(nom))
    monkeypatch.setattr(pipeline, "RAPIDES", tuple(vals))
    monkeypatch.setattr(pipeline, "COUTEUX", ())
    ctx = {"calcule_le": "2026-12-02T12:00:00Z"}
    monkeypatch.delenv("EIDOLON_S8", raising=False)
    base = pipeline.analyser(cands, ctx)
    assert not any("second axe" in (a.explication or "") for a in base.alertes)
    monkeypatch.setenv("EIDOLON_S8", "1")
    s8 = pipeline.analyser(cands, ctx)
    assert [(a.indice_usurpation, a.alerte, a.contributions) for a in base.alertes] == \
           [(a.indice_usurpation, a.alerte, a.contributions) for a in s8.alertes]
    assert all("dossier à approfondir" in a.explication for a in s8.alertes)            # 0,8 + 0,6 ≥ ancre
    assert [e.vers_dict() for e in base.evidences] == [e.vers_dict() for e in s8.evidences]


# ---------- sortie structurée (data/out/second_axe/), hors contrat T01
import gzip  # noqa: E402
import json  # noqa: E402


def test_enregistrements_structures(cfg):
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    evs = lire_jsonl(FIX / "evidence.jsonl", Evidence)
    al = scorer(evs, cands)
    recs = S.enregistrements(al, evs, cfg)
    assert recs and all(S.erreurs(r) == [] for r in recs)
    assert all(set(r) == set(S.CHAMPS) for r in recs)
    assert {r["id_candidat"] for r in recs} <= {a.id_candidat for a in al}
    assert S.erreurs({**recs[0], "note": 120.0}) and S.erreurs({k: v for k, v in recs[0].items() if k != "note"})


def _chaine_s8(monkeypatch):
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    vals = {"commune_presse": 0.8, "infra": 0.6}

    def faux(nom):
        m = types.ModuleType(f"eidolon.indices.{nom}")
        m.NOM, m.VERSION = nom, "test-1"
        m.evaluer_lot = lambda cs, ctx: [Evidence(
            id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom, version_indice="test-1",
            statut="calculé", calcule_le=ctx["calcule_le"], provenance=c.provenance, force=Force.MOYENNE.value,
            valeur=vals[nom], explication="test.") for c in cs for h in c.noms_hote]
        return m
    for nom in vals:
        monkeypatch.setitem(sys.modules, f"eidolon.indices.{nom}", faux(nom))
    monkeypatch.setattr(pipeline, "RAPIDES", tuple(vals))
    monkeypatch.setattr(pipeline, "COUTEUX", ())
    return cands


def test_ecrire_fichier_s8_et_rien_par_defaut(monkeypatch, tmp_path):
    cands = _chaine_s8(monkeypatch)
    ctx = {"calcule_le": "2026-12-02T12:00:00Z"}
    monkeypatch.delenv("EIDOLON_S8", raising=False)
    base = pipeline.analyser(cands, ctx)
    assert base.second_axe == [] and "second_axe" not in base.bilan
    pipeline.ecrire(base, tmp_path)
    assert not (tmp_path / "second_axe").exists()                                   # baseline : aucun fichier en plus
    monkeypatch.setenv("EIDOLON_S8", "1")
    r = pipeline.analyser(cands, ctx)
    assert r.bilan["second_axe"]["dossiers"] == len(r.second_axe) == len(cands)
    ecrits = pipeline.ecrire(r, tmp_path)
    fichiers = sorted((tmp_path / "second_axe").glob("*.jsonl.gz"))
    assert fichiers and set(fichiers) <= set(ecrits)
    lus = [json.loads(l) for f in fichiers for l in gzip.open(f, "rt", encoding="utf-8")]
    assert len(lus) == len(cands) and all(S.erreurs(x) == [] for x in lus)
    alertes = {a.id_candidat: a for a in r.alertes}
    assert all(x["id_alerte"] == alertes[x["id_candidat"]].id_alerte for x in lus)      # S7/B06 et S8 côte à côte
    # repasser les mêmes jours sans S8 : le fichier S8 périmé est retiré
    pipeline.ecrire(base, tmp_path)
    assert not any((tmp_path / "second_axe").glob("*.jsonl.gz"))
