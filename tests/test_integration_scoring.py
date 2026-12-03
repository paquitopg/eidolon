"""Intégration scoring v2 : S7 (score-c1.0.0), P (p-0.1.0) et S8 (s8-0.1.0) dans la chaîne T02.

Vérifie, sur des candidats fictifs et de faux indices (B05 imité selon l'interface de feat/b05-indice-visuel :
valeur = similarité ≥ 0,87, cible = « dom:<domaine> ») :
  - la configuration par défaut reproduit la baseline (V0, union, aucune sortie en plus) ;
  - E3 (S7 + P + S8) : budgets horaires appliqués à B04 et B05 séparément, différés accessibles, S7 et S8 conservés
    côte à côte, S8 sans effet sur l'indice, l'alerte ni les contributions.
"""
import gzip
import json
import sys
import types

import pytest

from eidolon import pipeline, priorisation as P
from eidolon.contract import Candidate, Evidence, Force, lire_jsonl
from eidolon.score import regles_v0, second_axe

HEURES = ("2026-12-02T09", "2026-12-02T10")
CTX = {"calcule_le": "2026-12-02T12:00:00Z"}


def cand(nom, heure):
    return Candidate.depuis_dict({
        "id_candidat": f"cand:{nom}", "domaine_enregistrable": nom, "noms_hote": [nom],
        "observations": [{"source": "certstream", "observe_le": f"{heure}:20:00Z", "precision_date": "seconde",
                          "nom_hote": nom, "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test intégration scoring v2"}})


def jeu():
    """Par heure : 3 noms forts (B01 + même cible visuelle), 3 B02 + B03, 4 B03 seuls, 2 sans signal."""
    cands, vals = [], {}
    for h in HEURES:
        k = h[-2:]
        for i in range(3):
            c = cand(f"lemonde{i}-{k}-fictif.fr", h); cands.append(c)
            vals[c.id_candidat] = {"nom": (0.95, "dom:lemonde-fictif.fr"), "infra": (0.6, None),
                                   "visuel": (0.92, "dom:lemonde-fictif.fr"), "contenu": (0.0, None)}
        for i in range(3):
            c = cand(f"gazette{i}-{k}-fictif.fr", h); cands.append(c)
            vals[c.id_candidat] = {"commune_presse": (0.8, None), "infra": (0.6, None), "contenu": (0.5, "dom:media-fictif.fr")}
        for i in range(4):
            c = cand(f"infra{i}-{k}-fictif.fr", h); cands.append(c)
            vals[c.id_candidat] = {"infra": (0.3, None)}
        for i in range(2):
            c = cand(f"rien{i}-{k}-fictif.fr", h); cands.append(c)
            vals[c.id_candidat] = {}
    return cands, vals


def _faux(nom, vals, appels):
    m = types.ModuleType(f"eidolon.indices.{nom}")
    m.NOM, m.VERSION = nom, "test-1"

    def evaluer_lot(candidats, contexte):
        appels.setdefault(nom, []).extend(c.id_candidat for c in candidats)
        out = []
        for c in candidats:
            v, cible = vals.get(c.id_candidat, {}).get(nom, (0.0, None))
            out += [Evidence(id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom,
                             version_indice="test-1", statut="calculé" if v > 0 else "absent",
                             calcule_le=contexte["calcule_le"], provenance=c.provenance,
                             force=Force.FORTE.value if v > 0 else Force.AUCUNE.value, valeur=v,
                             cible=cible if v > 0 else None, explication="test.") for h in c.noms_hote]
        return out
    m.evaluer_lot = evaluer_lot
    return m


@pytest.fixture
def chaine(monkeypatch, tmp_path):
    cands, vals = jeu()
    appels = {}
    for nom in ("nom", "commune_presse", "infra", "contenu", "visuel"):
        monkeypatch.setitem(sys.modules, f"eidolon.indices.{nom}", _faux(nom, vals, appels))
    monkeypatch.setattr(pipeline, "RAPIDES", ("nom", "commune_presse", "infra"))
    monkeypatch.setattr(pipeline, "COUTEUX", ("contenu", "visuel"))
    t = P.CONFIG.read_text().replace("contenu = 1000", "contenu = 4").replace("visuel = 100", "visuel = 2")
    (tmp_path / "p.toml").write_text(t)
    monkeypatch.setattr(P.charger_config, "__defaults__", (tmp_path / "p.toml",))   # budgets de test : 4 et 2 par heure
    for v in ("EIDOLON_SCORE", "EIDOLON_PRIORISATION", "EIDOLON_S8"):
        monkeypatch.delenv(v, raising=False)

    def lancer(**env):
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        appels.clear()
        r = pipeline.analyser(cands, CTX)
        return r, {k: list(v) for k, v in appels.items()}
    return cands, lancer


E3 = {"EIDOLON_SCORE": "corroboration", "EIDOLON_PRIORISATION": "1", "EIDOLON_S8": "1"}


def test_defaut_reproduit_la_baseline(chaine, tmp_path):
    cands, lancer = chaine
    r, appels = lancer()
    assert [a.vers_dict() for a in r.alertes] == [a.vers_dict() for a in regles_v0.scorer(r.evidences, cands)]
    assert all(a.versions["score"] == "score-v0.9.0" for a in r.alertes)
    assert r.second_axe == [] and "priorisation" not in r.bilan and "second_axe" not in r.bilan
    assert not any("priorisation" in (e.details or {}) for e in r.evidences)
    retenus = [c.id_candidat for c in pipeline.retenir(cands, r.evidences)]
    assert sorted(appels["visuel"]) == sorted(retenus) == sorted(appels["contenu"])      # union : tous les retenus
    pipeline.ecrire(r, tmp_path / "out")
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["alerts", "candidates", "evidence"]


def test_e3_budgets_horaires_separes(chaine):
    cands, lancer = chaine
    r, appels = lancer(**E3)
    heure = {c.id_candidat: c.observations[0].observe_le[:13] for c in cands}
    for indice, budget in (("visuel", 2), ("contenu", 4)):
        par_heure = {h: sum(heure[i] == h for i in appels[indice]) for h in HEURES}
        assert par_heure == {h: budget for h in HEURES}, indice
    assert r.bilan["priorisation"]["visuel"]["servis"] == 4 and r.bilan["priorisation"]["contenu"]["servis"] == 8
    # B05 sert d'abord les noms forts ; B04 d'abord B02 (+B03)
    assert all(i.startswith("cand:lemonde") for i in appels["visuel"])
    # B04, 4 par heure : B02 (+B03) 50 % → 2, B01 (+B03) 25 % → 1, B03 seul 10 % → 0, exploration 15 % → 1
    assert sum(i.startswith("cand:gazette") for i in appels["contenu"]) >= 4
    assert sum(i.startswith("cand:lemonde") for i in appels["contenu"]) >= 2


def test_e3_differes_accessibles_jamais_absents(chaine, tmp_path):
    cands, lancer = chaine
    r, _ = lancer(**E3)
    differes = [e for e in r.evidences if (e.details or {}).get("priorisation", {}).get("differe")]
    assert differes and all(e.statut == "non_calculé" and e.raison == "filtré" for e in differes)
    pipeline.ecrire(r, tmp_path / "out")
    relues = [e for f in sorted((tmp_path / "out" / "evidence").glob("*.jsonl.gz")) for e in lire_jsonl(f, Evidence)]
    assert P.file_attente(relues) == P.file_attente(r.evidences)
    assert {x["indice"] for x in P.file_attente(relues)} == {"visuel", "contenu"}
    # l'indice S7 dit que B05 n'a pas été calculé pour un nom fort différé (couverture), sans le compter comme 0 prouvé
    differe_visuel = {e.id_candidat for e in differes if e.indice == "visuel"}
    a = next(a for a in r.alertes if a.id_candidat in differe_visuel and a.id_candidat.startswith("cand:lemonde"))
    assert "visuel non calculé" in a.explication and a.alerte                         # preuve unique forte (nom 0,95)


def test_e3_s7_et_s8_conserves_cote_a_cote(chaine, tmp_path):
    cands, lancer = chaine
    e2, _ = lancer(EIDOLON_SCORE="corroboration", EIDOLON_PRIORISATION="1")
    e3, _ = lancer(**E3)
    cle = lambda a: (a.id_alerte, a.alerte, a.indice_usurpation, a.contributions)  # noqa: E731
    assert [cle(a) for a in e2.alertes] == [cle(a) for a in e3.alertes]                 # S8 n'écrase rien
    assert all(a.versions["score"] == "score-c1.0.0" for a in e3.alertes)
    servis_b05 = [a for a in e3.alertes if a.contributions.get("visuel")]
    assert servis_b05 and all(a.indice_usurpation > 80 for a in servis_b05)             # nom + visuel même cible
    pipeline.ecrire(e3, tmp_path / "out")
    s8 = [json.loads(l) for f in (tmp_path / "out" / "second_axe").glob("*.jsonl.gz") for l in gzip.open(f, "rt")]
    assert s8 and all(second_axe.erreurs(x) == [] for x in s8)
    ids = {a.id_alerte for a in e3.alertes}
    assert all(x["id_alerte"] in ids for x in s8)
    gazettes = [x for x in s8 if x["id_candidat"].startswith("cand:gazette")]
    assert gazettes and all(x["dossier"] for x in gazettes)                              # B02 0,8 + B03 0,6 ≥ ancre


def test_chaque_methode_se_desactive_seule(chaine):
    cands, lancer = chaine
    r, appels = lancer(EIDOLON_PRIORISATION="1", EIDOLON_S8="1")                       # V0 + P + S8
    assert all(a.versions["score"] == "score-v0.9.0" for a in r.alertes)
    assert r.second_axe and len(appels["visuel"]) == 4
    r, appels = lancer(EIDOLON_SCORE="corroboration", EIDOLON_PRIORISATION="0", EIDOLON_S8="0")
    assert r.second_axe == [] and "priorisation" not in r.bilan
    assert all(a.versions["score"] == "score-c1.0.0" for a in r.alertes)
