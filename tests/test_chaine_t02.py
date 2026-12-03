"""T02 : la chaîne de bout en bout (src/eidolon/pipeline.py).

Les indices sont remplacés par de faux indices (un qui marche, un qui plante, un vide) pour tester
les règles de la chaîne sans dépendre des indices réels. Entrée : les candidats d'exemple du contrat.
Le dernier test passe une vraie journée Afnic, s'il y en a une dans data/.
"""
import sys
import types
from pathlib import Path

import pytest

from eidolon import pipeline
from eidolon.contract import Alert, Candidate, Evidence, Force, Statut, lire_jsonl

LAB = Path(__file__).resolve().parents[1]
CANDIDATS = lire_jsonl(LAB / "tests" / "fixtures" / "contract" / "candidats.jsonl", Candidate)
CONTEXTE = {"calcule_le": "2026-12-02T12:00:00Z"}


def _faux_indice(nom, evaluer=None):
    """Enregistre un faux module eidolon.indices.<nom> ; sans `evaluer`, il est « pas construit »."""
    m = types.ModuleType(f"eidolon.indices.{nom}")
    if evaluer is not None:
        m.NOM, m.VERSION = nom, "test-1"
        m.evaluer_lot = evaluer
    sys.modules[m.__name__] = m
    return m


def _ok(nom):
    """Un indice qui trouve quelque chose sur chaque nom d'hôte (valeur 0,5)."""
    def evaluer(candidats, contexte):
        return [Evidence(id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom,
                         version_indice="test-1", statut=Statut.CALCULE.value, calcule_le=contexte["calcule_le"],
                         provenance=c.provenance, force=Force.MOYENNE.value, valeur=0.5, explication="Trouvé.")
                for c in candidats for h in c.noms_hote]
    return evaluer


@pytest.fixture
def indices(monkeypatch):
    """Remplace la liste des indices de la chaîne par des faux indices, nettoyés après le test."""
    crees = []

    def installer(rapides, couteux=()):
        for nom, evaluer in [*rapides, *couteux]:
            crees.append(_faux_indice(nom, evaluer).__name__)
        monkeypatch.setattr(pipeline, "RAPIDES", tuple(n for n, _ in rapides))
        monkeypatch.setattr(pipeline, "COUTEUX", tuple(n for n, _ in couteux))
    yield installer
    for nom in crees:
        sys.modules.pop(nom, None)


def _par(evidences, indice):
    return [e for e in evidences if e.indice == indice]


def test_tout_est_valide_et_complet(indices):
    indices([("t_ok", _ok("t_ok")), ("t_vide", None)])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    assert all(x.erreurs() == [] for x in [*r.evidences, *r.alertes])
    nb_hotes = sum(len(c.noms_hote) for c in CANDIDATS)
    assert len(_par(r.evidences, "t_ok")) == len(_par(r.evidences, "t_vide")) == nb_hotes  # un par nom d'hôte
    assert len(r.alertes) == len(CANDIDATS)  # une alerte par candidat


def test_indice_pas_construit_donne_non_calcule_jamais_absent(indices):
    indices([("t_vide", None)])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    assert {(e.statut, e.raison) for e in r.evidences} == {("non_calculé", "pas_construit")}


def test_une_panne_isolee_ne_touche_que_son_domaine(indices):
    vrai = _ok("t_panne")

    def en_panne(candidats, contexte):
        if any(c.domaine_enregistrable == "gouv.fm" for c in candidats):
            raise RuntimeError("panne de test")
        return vrai(candidats, contexte)
    indices([("t_panne", en_panne)])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    erreurs = [e for e in r.evidences if e.statut == "erreur"]
    assert {e.id_candidat for e in erreurs} == {"cand:gouv.fm"}
    assert "panne de test" in erreurs[0].explication and erreurs[0].valeur is None
    assert sum(e.statut == "calculé" for e in r.evidences) == len(r.evidences) - len(erreurs)
    assert len(r.alertes) == len(CANDIDATS)  # la chaîne continue


def test_une_panne_totale_n_arrete_pas_la_chaine(indices):
    def toujours_en_panne(candidats, contexte):
        raise ValueError("indice cassé")
    indices([("t_casse", toujours_en_panne), ("t_ok", _ok("t_ok"))])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    assert {e.statut for e in _par(r.evidences, "t_casse")} == {"erreur"}
    assert {e.statut for e in _par(r.evidences, "t_ok")} == {"calculé"}  # l'indice suivant a tourné


def test_filtrage_sequentiel(indices, monkeypatch):
    indices([("t_ok", _ok("t_ok"))], couteux=[("t_cher", _ok("t_cher")), ("t_cher_vide", None)])
    monkeypatch.setattr(pipeline, "retenir", lambda candidats, evidences: candidats[:3])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    retenus = {c.id_candidat for c in CANDIDATS[:3]}
    cher = _par(r.evidences, "t_cher")
    assert {e.statut for e in cher if e.id_candidat in retenus} == {"calculé"}
    assert {(e.statut, e.raison) for e in cher if e.id_candidat not in retenus} == {("non_calculé", "filtré")}
    # un indice coûteux pas construit reste « pas_construit » pour tous, même les écartés
    assert {e.raison for e in _par(r.evidences, "t_cher_vide")} == {"pas_construit"}


def test_aucun_score_invente(indices):
    """Sans indice pondéré par le score (nom, infra…), l'alerte reste sans indice d'usurpation."""
    indices([("t_ok", _ok("t_ok"))])  # t_ok n'a pas de poids dans le score
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    assert all(a.indice_usurpation is None and a.alerte is False for a in r.alertes)


def test_ecrire_par_jour_sans_toucher_au_reste(indices, tmp_path):
    indices([("t_ok", _ok("t_ok"))])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    (tmp_path / "revues.jsonl").write_text("décisions de l'analyste\n", encoding="utf-8")
    (tmp_path / "alerts").mkdir()
    autre_jour = tmp_path / "alerts" / "1999-01-01.jsonl.gz"
    autre_jour.write_bytes(b"autre jour")

    ecrits = pipeline.ecrire(r, tmp_path)
    jours = {pipeline.jour_alerte(c) for c in CANDIDATS}
    assert {f.name for f in ecrits} == {f"{j}.jsonl.gz" for j in jours}
    assert [f.parent.name for f in ecrits][-len(jours):] == ["alerts"] * len(jours)  # alertes en dernier
    assert not list(tmp_path.glob(".en-cours*"))  # écriture atomique : aucun dossier temporaire ne traîne
    assert (tmp_path / "revues.jsonl").read_text(encoding="utf-8") == "décisions de l'analyste\n"
    assert autre_jour.read_bytes() == b"autre jour"
    relus = sum(len(lire_jsonl(f, Alert)) for f in (tmp_path / "alerts").glob("2*.jsonl.gz") if f != autre_jour)
    assert relus == len(CANDIDATS)

    pipeline.ecrire(r, tmp_path)  # relancer remplace les mêmes fichiers, sans doublon
    assert sum(len(lire_jsonl(f, Candidate)) for f in (tmp_path / "candidates").glob("*.jsonl.gz")) == len(CANDIDATS)


def test_ecrire_n_efface_pas_le_temporaire_d_un_autre_passage(indices, tmp_path):
    """Dossier temporaire unique par passage : deux passages concurrents (heure certstream qui déborde,
    rejeu pendant un passage automatique) ne doivent pas partager le même « .en-cours » et effacer
    mutuellement leurs fichiers provisoires."""
    indices([("t_ok", _ok("t_ok"))])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    autre = tmp_path / ".en-cours-autre-passage"
    autre.mkdir(parents=True)
    (autre / "temoin").write_bytes(b"provisoire d'un autre passage")
    pipeline.ecrire(r, tmp_path)
    assert (autre / "temoin").read_bytes() == b"provisoire d'un autre passage"  # intact


def test_une_journee_afnic_reelle(tmp_path):
    jours = sorted((LAB / "data" / "afnic" / "quotidien").glob("*_CREA_fr.txt"))
    if not jours or not any((LAB / "data" / "processed" / "cog").glob("*/geo_variants.parquet")):
        pytest.skip("données absentes : lancer `make donnees`")
    # sans corpus RSS : le contenu (B04) reste « non calculé » au lieu de lire les sites réels pendant les tests
    r = pipeline.executer(afnic=[jours[-1]], contexte={**pipeline.contexte_par_defaut(), "corpus": []})
    pipeline.ecrire(r, tmp_path)
    assert r.candidats and len(r.alertes) == len(r.candidats)
    assert all(x.erreurs() == [] for x in [*r.evidences, *r.alertes])
    assert not any(e.statut == "erreur" for e in r.evidences)
    assert {e.indice for e in r.evidences} >= {"nom", "commune_presse", "infra"}


def _signale_seulement(nom, domaines):
    """Un indice peu coûteux qui ne signale (« calculé ») que certains domaines, « absent » ailleurs."""
    def evaluer(candidats, contexte):
        out = []
        for c in candidats:
            for h in c.noms_hote:
                trouve = c.domaine_enregistrable in domaines
                out.append(Evidence(id_evidence=f"ev:{nom}:test-1:{h}", id_candidat=c.id_candidat, nom_hote=h,
                                    indice=nom, version_indice="test-1", calcule_le=contexte["calcule_le"],
                                    provenance=c.provenance, explication="Test.",
                                    statut=Statut.CALCULE.value if trouve else Statut.ABSENT.value,
                                    force=Force.MOYENNE.value if trouve else Force.AUCUNE.value,
                                    valeur=0.5 if trouve else 0.0))
        return out
    return evaluer


def test_regle_du_ou_pour_passer_aux_indices_couteux(indices):
    """Décision du 2/12 : un candidat passe aux indices coûteux si AU MOINS UN indice peu coûteux le signale."""
    indices([("t_a", _signale_seulement("t_a", {"gouv.fm"})),
             ("t_b", _signale_seulement("t_b", {"liberation.xyz"}))],
            couteux=[("t_cher", _ok("t_cher"))])
    r = pipeline.analyser(CANDIDATS, CONTEXTE)
    cher = {e.id_candidat: (e.statut, e.raison) for e in _par(r.evidences, "t_cher")}
    assert cher["cand:gouv.fm"] == ("calculé", None)           # signalé par t_a seulement
    assert cher["cand:liberation.xyz"] == ("calculé", None)    # signalé par t_b seulement
    autres = {v for k, v in cher.items() if k not in ("cand:gouv.fm", "cand:liberation.xyz")}
    assert autres == {("non_calculé", "filtré")}               # jamais « absent »
    assert r.bilan["retenus"] == 2


def test_contexte_recoit_la_fenetre(indices):
    """B03 calcule ses groupes sur tout le passage : la chaîne lui donne tous les candidats."""
    vus = {}

    def espion(candidats, contexte):
        vus["fenetre"] = len(contexte["fenetre"])
        return _ok("t_espion")(candidats, contexte)
    indices([("t_espion", espion)])
    pipeline.analyser(CANDIDATS, CONTEXTE)
    assert vus["fenetre"] == len(CANDIDATS)


def test_ressources_manquantes_signalees(tmp_path, indices):
    """Une ressource facultative absente (dictionnaires de B01) est signalée dans le bilan, pas ignorée."""
    assert len(pipeline.ressources_manquantes(tmp_path)) == len(pipeline.RESSOURCES_FACULTATIVES)
    indices([("t_ok", _ok("t_ok"))])
    r = pipeline.analyser(CANDIDATS, {**CONTEXTE, "avertissements": ["exemple"]})
    assert r.bilan["avertissements"] == ["exemple"]
