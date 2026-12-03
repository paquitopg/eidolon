"""P V2 (src/eidolon/priorisation_v2.py) : populations justifiée / intermédiaire / faible, preuves décisives, budgets.
Candidats fictifs ; faux indices pour la chaîne. V1 reste la méthode par défaut et ne change pas."""
import random
import sys
import types

import pytest

from eidolon import pipeline, priorisation as P, priorisation_v2 as V
from eidolon.contract import Candidate, Evidence, Force


def cand(nom, heure="2026-12-02T09"):
    return Candidate.depuis_dict({
        "id_candidat": f"cand:{nom}", "domaine_enregistrable": nom, "noms_hote": [nom],
        "observations": [{"source": "certstream", "observe_le": f"{heure}:15:00Z", "precision_date": "seconde",
                          "nom_hote": nom, "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test priorisation V2"}})


PROFILS = {"fort": (0.95, 0, 0), "moyen": (0.69, 0.85, 0), "nom_b03": (0.6, 0, 0.6), "b02_b03": (0, 0.8, 0.6),
           "b02": (0, 0.85, 0), "b03_06": (0, 0, 0.6), "b03_03": (0, 0, 0.3)}


def flux(n=120, heure="2026-12-02T09", seed=0):
    r = random.Random(seed)
    cands, vals = [], {}
    for i in range(n):
        p = r.choice(list(PROFILS))
        c = cand(f"{p}-{i}-fictif.fr", heure)
        cands.append(c)
        vals[c.id_candidat] = dict(zip(("nom", "commune_presse", "infra"), PROFILS[p]))
    return cands, vals


@pytest.fixture
def cfg():
    return P.charger_config()


def cfg_v2(cfg, **v2):
    return {**cfg, "methode": "v2", "v2": {**cfg["v2"], **v2}}


@pytest.mark.parametrize("profil, visuel, contenu", [
    ("fort", "justifiée", "justifiée"),          # nom ≥ 0,90 : alerte S7 déjà acquise
    ("b02_b03", "justifiée", "justifiée"),       # dossier S8 déjà acquis (ancre)
    ("moyen", "intermédiaire", "intermédiaire"),
    ("nom_b03", "intermédiaire", "intermédiaire"),
    ("b02", "faible", "intermédiaire"),          # B05 ne compte que seul ; B04 complète un dossier S8
    ("b03_06", "faible", "intermédiaire"),
])
def test_populations_par_indice_independantes(profil, visuel, contenu):
    x = dict(zip(("nom", "commune_presse", "infra"), PROFILS[profil]))
    assert V.classer(x, "visuel")[0] == visuel and V.classer(x, "contenu")[0] == contenu


@pytest.mark.parametrize("profil", ["moyen", "nom_b03", "b02", "b03_06", "b03_03"])
@pytest.mark.parametrize("indice", ["visuel", "contenu"])
def test_besoin_est_la_vraie_condition_de_decision(profil, indice):
    """Le besoin vient de S7 et S8 eux-mêmes : à ce niveau la décision bascule, juste en dessous non."""
    nom, b02, infra = PROFILS[profil]
    b = V.besoin(nom, b02, infra, indice)
    if b is None:
        return
    assert V._decide((nom, b02, infra), indice, b)
    assert not V._decide((nom, b02, infra), indice, b - 0.002)


def test_v1_par_defaut_inchange(cfg, monkeypatch):
    monkeypatch.delenv("EIDOLON_PRIORISATION_METHODE", raising=False)
    cands, vals = flux()
    assert P.methode(cfg) == "v1"
    assert P.selectionner("visuel", cands, vals, cfg) == P.selectionner_v1("visuel", cands, vals, cfg)
    d = next(iter(P.selectionner("visuel", cands, vals, cfg).values()))
    assert "methode" not in P.details(d, cfg, "visuel")["priorisation"]
    monkeypatch.setenv("EIDOLON_PRIORISATION_METHODE", "v2")
    assert P.methode(cfg) == "v2"
    monkeypatch.setenv("EIDOLON_PRIORISATION_METHODE", "v3")
    with pytest.raises(ValueError):
        P.methode(cfg)


@pytest.mark.parametrize("indice, budget", [("visuel", 10), ("contenu", 30), ("visuel", 0), ("contenu", 500)])
def test_avec_plafond(cfg, indice, budget):
    cands, vals = flux()
    c = {**cfg_v2(cfg), "budget_par_heure": {**cfg["budget_par_heure"], indice: budget}}
    d = V.selectionner(indice, cands, vals, c)
    servis = [i for i, x in d.items() if x.choisi]
    assert len(servis) == min(budget, len(cands))
    assert sorted(x.rang for x in d.values()) == list(range(1, len(cands) + 1))
    inter = sorted((x for x in d.values() if x.population == "intermédiaire"), key=lambda x: x.rang)
    servis_inter = [x for x in inter if x.choisi]
    assert [x.besoin for x in servis_inter] == sorted(x.besoin for x in servis_inter)      # le moins exigeant d'abord
    if servis_inter and len(servis_inter) < len(inter):
        assert max(x.besoin for x in servis_inter) <= min(x.besoin for x in inter if not x.choisi)


def test_sans_plafond_toutes_les_preuves_decisives(cfg):
    cands, vals = flux()
    d = V.selectionner("contenu", cands, vals, cfg_v2(cfg, plafonds=False))
    assert all(x.choisi for x in d.values() if x.population in ("intermédiaire", "justifiée"))
    faibles = [x for x in d.values() if x.population == "faible"]
    assert sum(x.choisi for x in faibles) == -(-len(faibles) * 2 // 100) if faibles else True
    c = cfg_v2(cfg, plafonds=False)
    c["v2"]["plafond_technique_par_heure"] = {"contenu": 7, "visuel": 0}
    assert sum(x.choisi for x in V.selectionner("contenu", cands, vals, c).values()) == 7


def test_reproductible_et_independant_de_l_ordre(cfg):
    cands, vals = flux()
    a = V.selectionner("visuel", cands, vals, {**cfg_v2(cfg), "budget_par_heure": {"visuel": 15, "contenu": 40}})
    m = cands[:]
    random.Random(4).shuffle(m)
    assert V.selectionner("visuel", m, vals, {**cfg_v2(cfg), "budget_par_heure": {"visuel": 15, "contenu": 40}}) == a


# ---------------------------------------------------------------- chaîne : P n'est jamais un filtre du score
def _faux(nom, vals):
    m = types.ModuleType(f"eidolon.indices.{nom}")
    m.NOM, m.VERSION = nom, "test-1"

    def evaluer_lot(cs, ctx):
        return [Evidence(id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom,
                         version_indice="test-1", statut="calculé" if vals.get(c.id_candidat, {}).get(nom, 0) else "absent",
                         calcule_le=ctx["calcule_le"], provenance=c.provenance,
                         force=Force.MOYENNE.value if vals.get(c.id_candidat, {}).get(nom, 0) else Force.AUCUNE.value,
                         valeur=vals.get(c.id_candidat, {}).get(nom, 0.0), explication="test.")
                for c in cs for h in c.noms_hote]
    m.evaluer_lot = evaluer_lot
    return m


def test_chaine_v2_score_final_pour_tous(monkeypatch, tmp_path):
    cands, vals = flux(60)
    for nom in ("nom", "commune_presse", "infra", "contenu", "visuel"):
        monkeypatch.setitem(sys.modules, f"eidolon.indices.{nom}", _faux(nom, vals))
    monkeypatch.setattr(pipeline, "RAPIDES", ("nom", "commune_presse", "infra"))
    monkeypatch.setattr(pipeline, "COUTEUX", ("contenu", "visuel"))
    t = P.CONFIG.read_text().replace("contenu = 1000", "contenu = 10").replace("visuel = 100", "visuel = 5")
    (tmp_path / "p.toml").write_text(t)
    monkeypatch.setattr(P.charger_config, "__defaults__", (tmp_path / "p.toml",))
    for k, v in {"EIDOLON_PRIORISATION": "1", "EIDOLON_PRIORISATION_METHODE": "v2", "EIDOLON_SCORE": "corroboration",
                 "EIDOLON_S8": "1"}.items():
        monkeypatch.setenv(k, v)
    r = pipeline.analyser(cands, {"calcule_le": "2026-12-02T12:00:00Z"})
    assert len(r.alertes) == len(cands) and all(a.indice_usurpation is not None for a in r.alertes)   # tous scorés
    differes = [e for e in r.evidences if (e.details or {}).get("priorisation", {}).get("differe")]
    assert differes and all(e.statut == "non_calculé" and e.raison == "filtré" for e in differes)
    assert {e.details["priorisation"]["population"] for e in differes} <= set(V.POPULATIONS)
    assert all(e.details["priorisation"]["methode"] == "v2" and "V2" in e.explication for e in differes)
    assert r.bilan["priorisation"]["visuel"]["servis"] == 5 and r.bilan["priorisation"]["contenu"]["servis"] == 10
    assert all(x.erreurs() == [] for x in [*r.evidences, *r.alertes])
