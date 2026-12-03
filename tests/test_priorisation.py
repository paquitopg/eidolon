"""P : priorisation avant les indices coûteux (src/eidolon/priorisation.py) et son branchement dans la chaîne T02.
Candidats fictifs ; les indices sont remplacés par de faux indices (valeurs fixées par candidat)."""
import random
import sys
import types

import pytest

from eidolon import pipeline, priorisation as P
from eidolon.contract import Candidate, Evidence, Force, Statut


def cand(nom, observe_le="2026-12-02T09:15:00Z", precision="seconde"):
    return Candidate.depuis_dict({
        "id_candidat": f"cand:{nom}", "domaine_enregistrable": nom, "noms_hote": [nom],
        "observations": [{"source": "certstream" if precision == "seconde" else "afnic_quotidien", "observe_le": observe_le,
                          "precision_date": precision, "nom_hote": nom, "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test priorisation"}})


@pytest.fixture(autouse=True)
def methode_v1(monkeypatch):
    """Ces tests portent sur P V1 (p-0.1.0) : la méthode V2 a ses propres tests (test_priorisation_v2.py)."""
    monkeypatch.delenv("EIDOLON_PRIORISATION_METHODE", raising=False)


@pytest.fixture
def cfg():
    return P.charger_config()


def petit_cfg(cfg, contenu=3, visuel=2):
    return {**cfg, "budget_par_heure": {"contenu": contenu, "visuel": visuel}}


def flux(n=60, heure="2026-12-02T09", seed=0):
    r = random.Random(seed)
    cands, vals = [], {}
    for i in range(n):
        c = cand(f"f{i}-{heure[-2:]}-fictif.fr", f"{heure}:{r.randint(10, 59)}:00Z")
        cands.append(c)
        vals[c.id_candidat] = {"nom": r.choice([0, 0, 0, 0.5, 0.9]), "commune_presse": r.choice([0, 0, 0.4, 0.8]),
                               "infra": r.choice([0, 0.3, 0.6])}
        if not any(vals[c.id_candidat].values()):
            vals[c.id_candidat]["infra"] = 0.3
    return cands, vals


# ---------------------------------------------------------------- configuration
def test_config_par_defaut_inactive(cfg, monkeypatch):
    monkeypatch.delenv("EIDOLON_PRIORISATION", raising=False)
    assert cfg["version"] == "p-0.1.0" and P.active(cfg) is False
    assert cfg["budget_par_heure"] == {"contenu": 1000, "visuel": 100}
    monkeypatch.setenv("EIDOLON_PRIORISATION", "1")
    assert P.active(cfg) is True
    monkeypatch.setenv("EIDOLON_PRIORISATION", "oui")
    with pytest.raises(ValueError):
        P.active(cfg)


def test_config_refuse_les_parts_au_dela_de_1(tmp_path):
    t = P.CONFIG.read_text().replace("part = 0.70", "part = 0.95")
    (tmp_path / "p.toml").write_text(t)
    with pytest.raises(ValueError, match="somme des parts"):
        P.charger_config(tmp_path / "p.toml")


# ---------------------------------------------------------------- sélection pure
@pytest.mark.parametrize("indice", ["contenu", "visuel"])
@pytest.mark.parametrize("budget", [0, 1, 7, 30, 500])
def test_budget_respecte_rangs_complets(cfg, indice, budget):
    cands, vals = flux()
    d = P.selectionner(indice, cands, vals, {**cfg, "budget_par_heure": {indice: budget, "contenu": budget, "visuel": budget}})
    assert sum(x.choisi for x in d.values()) == min(budget, len(cands))
    assert sorted(x.rang for x in d.values()) == list(range(1, len(cands) + 1))       # dédoublonné, tous classés
    assert all((x.voie is None) != x.choisi for x in d.values())


def test_reproductible_et_independant_de_l_ordre(cfg):
    cands, vals = flux()
    a = P.selectionner("visuel", cands, vals, petit_cfg(cfg))
    melange = cands[:]
    random.Random(3).shuffle(melange)
    assert P.selectionner("visuel", melange, vals, petit_cfg(cfg)) == a


def test_reallocation_du_quota_inutilise(cfg):
    cands, vals = flux()
    for v in vals.values():
        v["commune_presse"] = 0.0                 # voie B02 vide : son quota passe aux suivantes
    d = P.selectionner("contenu", cands, vals, petit_cfg(cfg, contenu=20))
    assert sum(x.choisi for x in d.values()) == 20
    assert not any(x.voie == "B02 (+B03)" for x in d.values())


def test_voie_b01_en_tete_pour_le_visuel(cfg):
    cands, vals = flux()
    d = P.selectionner("visuel", cands, vals, petit_cfg(cfg, visuel=10))
    forts = [c.id_candidat for c in cands if vals[c.id_candidat]["nom"] == 0.9]
    assert sum(d[i].choisi for i in forts) >= min(7, len(forts))                    # 70 % du budget pour B01
    assert all(d[i].voie == "B01 (+B03)" for i in forts if d[i].choisi and d[i].rang <= 7)


def test_groupes_par_heure_et_journee_afnic(cfg):
    c1, v1 = flux(30, "2026-12-02T09")
    c2, v2 = flux(30, "2026-12-02T10")
    afnic = [cand(f"a{i}-fictif.fr", "2026-12-01T00:00:00Z", "jour") for i in range(40)]
    va = {c.id_candidat: {"nom": 0.0, "commune_presse": 0.8, "infra": 0.0} for c in afnic}
    d = P.selectionner("visuel", c1 + c2 + afnic, {**v1, **v2, **va}, petit_cfg(cfg, visuel=2))
    par = {}
    for x in d.values():
        par.setdefault(x.groupe, []).append(x)
    assert set(par) == {"2026-12-02T09", "2026-12-02T10", "2026-12-01"}
    assert sum(x.choisi for x in par["2026-12-02T09"]) == 2 == sum(x.choisi for x in par["2026-12-02T10"])
    assert sum(x.choisi for x in par["2026-12-01"]) == 40 and par["2026-12-01"][0].budget == 48   # 24 × 2


# ---------------------------------------------------------------- branchement dans la chaîne
def _faux(nom, valeurs):
    m = types.ModuleType(f"eidolon.indices.{nom}")
    m.NOM, m.VERSION = nom, "test-1"

    def evaluer_lot(candidats, contexte):
        out = []
        for c in candidats:
            v = valeurs.get(c.id_candidat, {}).get(nom, 0.0) if valeurs is not None else 0.5
            st = Statut.CALCULE.value if v > 0 else Statut.ABSENT.value
            out += [Evidence(id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom,
                             version_indice="test-1", statut=st, calcule_le=contexte["calcule_le"], provenance=c.provenance,
                             force=Force.MOYENNE.value if v > 0 else Force.AUCUNE.value, valeur=v if v > 0 else 0.0,
                             explication="test.") for h in c.noms_hote]
        return out
    m.evaluer_lot = evaluer_lot
    return m


@pytest.fixture
def chaine(monkeypatch):
    def installer(vals):
        for nom in ("nom", "commune_presse", "infra"):
            monkeypatch.setitem(sys.modules, f"eidolon.indices.{nom}", _faux(nom, vals))
        monkeypatch.setitem(sys.modules, "eidolon.indices.contenu", _faux("contenu", None))
        monkeypatch.setitem(sys.modules, "eidolon.indices.visuel", types.ModuleType("eidolon.indices.visuel"))
        monkeypatch.setattr(pipeline, "RAPIDES", ("nom", "commune_presse", "infra"))
        monkeypatch.setattr(pipeline, "COUTEUX", ("contenu", "visuel"))
    return installer


CONTEXTE = {"calcule_le": "2026-12-02T12:00:00Z"}


def test_desactivee_reproduit_exactement_la_baseline(chaine, monkeypatch):
    cands, vals = flux()
    cands.append(cand("rien-fictif.fr"))
    vals["cand:rien-fictif.fr"] = {"nom": 0, "commune_presse": 0, "infra": 0}
    chaine(vals)
    monkeypatch.delenv("EIDOLON_PRIORISATION", raising=False)
    a = pipeline.analyser(cands, CONTEXTE)
    monkeypatch.setenv("EIDOLON_PRIORISATION", "0")
    b = pipeline.analyser(cands, CONTEXTE)
    assert [e.vers_dict() for e in a.evidences] == [e.vers_dict() for e in b.evidences]
    assert "priorisation" not in a.bilan
    contenu = [e for e in a.evidences if e.indice == "contenu"]
    assert sum(e.statut == "calculé" for e in contenu) == len(cands) - 1                # tous les retenus, sans budget


def test_active_differe_sans_jamais_dire_absent(chaine, monkeypatch, tmp_path):
    cands, vals = flux()
    chaine(vals)
    t = P.CONFIG.read_text().replace("contenu = 1000", "contenu = 5").replace("visuel = 100", "visuel = 2")
    (tmp_path / "p.toml").write_text(t)
    monkeypatch.setattr(P, "CONFIG", tmp_path / "p.toml")
    monkeypatch.setattr(P.charger_config, "__defaults__", (tmp_path / "p.toml",))
    monkeypatch.setenv("EIDOLON_PRIORISATION", "1")
    r = pipeline.analyser(cands, CONTEXTE)
    contenu = [e for e in r.evidences if e.indice == "contenu"]
    servis = [e for e in contenu if e.statut == "calculé"]
    differes = [e for e in contenu if e.statut == "non_calculé"]
    assert len(servis) == 5 and len(differes) == len(cands) - 5
    assert all(e.raison == "filtré" and e.details["priorisation"]["differe"] for e in differes)
    assert not any(e.statut == "absent" for e in contenu)
    assert sorted(e.details["priorisation"]["rang"] for e in differes) == list(range(6, len(cands) + 1))
    assert r.bilan["priorisation"]["contenu"] == {"servis": 5, "differes": len(cands) - 5, "budget_par_heure": 5}
    assert r.bilan["priorisation"]["visuel"]["servis"] == 2                       # B05 pas construit : sélection comptée
    assert {(e.statut, e.raison) for e in r.evidences if e.indice == "visuel"} == {("non_calculé", "pas_construit")}
    assert all(x.erreurs() == [] for x in [*r.evidences, *r.alertes])


def test_differes_accessibles_apres_ecriture(chaine, monkeypatch, tmp_path):
    """Les différés restent accessibles : relus dans data/out/evidence/, ils redonnent la file d'attente."""
    from eidolon.contract import lire_jsonl
    cands, vals = flux()
    chaine(vals)
    t = P.CONFIG.read_text().replace("contenu = 1000", "contenu = 5").replace("visuel = 100", "visuel = 2")
    (tmp_path / "p.toml").write_text(t)
    monkeypatch.setattr(P.charger_config, "__defaults__", (tmp_path / "p.toml",))
    monkeypatch.setenv("EIDOLON_PRIORISATION", "1")
    r = pipeline.analyser(cands, CONTEXTE)
    pipeline.ecrire(r, tmp_path / "out")
    relues = [e for f in sorted((tmp_path / "out" / "evidence").glob("*.jsonl.gz")) for e in lire_jsonl(f, Evidence)]
    file = P.file_attente(relues)
    assert file == P.file_attente(r.evidences)
    assert len([x for x in file if x["indice"] == "contenu"]) == len(cands) - 5
    assert [x["rang"] for x in file if x["indice"] == "contenu"] == list(range(6, len(cands) + 1))
