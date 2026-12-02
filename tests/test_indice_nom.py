"""Tests de B01 v0.3.0 (moteur + adaptateur T01). Unitaires sur référentiel synthétique, puis intégration."""
import json
import sys
from pathlib import Path

import pytest

from eidolon.indices import nom as N

REPO = Path(__file__).resolve().parents[1]
LAB = REPO


@pytest.fixture(scope="module")
def ctx(psl):
    mk = lambda rid, n, d, src="cppap": N._ref_from_domain(psl, rid, n, d, src)  # noqa: E731
    refs = [mk("dom:lemonde.fr", "Le Monde", "lemonde.fr"), mk("dom:20minutes.fr", "20 Minutes", "20minutes.fr"),
            mk("dom:france24.com", "France 24", "france24.com"), mk("dom:liberation.fr", "Libération", "liberation.fr"),
            mk("dom:capital.fr", "Capital", "capital.fr"), mk("dom:agri71.fr", "Agri 71", "agri71.fr"),
            mk("dom:agri79.fr", "Agri 79", "agri79.fr"), mk("dom:lepoint.fr", "Le Point", "lepoint.fr"),
            mk("dom:rtl.fr", "RTL", "rtl.fr"), mk("inst:diplomatie.gouv.fr", "MEAE", "diplomatie.gouv.fr", "institutions"),
            N.Reference("dom:lejdd.fr", "Le Journal du Dimanche", "lejdd.fr", "lejournaldudimanche", "fr", "cppap", alias=True)]
    refs.append(mk("dom:lejdd.fr", "JDD", "lejdd.fr"))
    return N.indexer(refs, psl, N.Options(), lieux={"lyon", "bretagne"}, termes_presse={"actu", "info", "journal"},
                     dictionnaire={"capital", "liberation"})


def ev(c, ctx):
    return N.evaluer(c, ctx)


@pytest.mark.parametrize("cand,typ,force", [
    ("lemonde.ltd", "meme_nom_autre_extension", "forte"),
    ("diplomatie.gouv.fm", "meme_nom_autre_extension", "forte"),
    ("lemonde-fr.com", "nom_plus_extension", "forte"),
    ("lemonde.fr.info24.com", "domaine_officiel_en_sous_domaine", "forte"),
    ("lеmonde.fr", "homoglyphe", "forte"),          # е cyrillique
    ("lernonde.fr", "homoglyphe", "forte"),         # rn → m
    ("le-monde.fr", "meme_nom_autre_graphie", "moyenne"),
    ("20minuts.com", "distance_edition", "forte"),
    ("libreation.fr", "distance_edition", "faible"),     # marque-mot : réintroduite, faible
    ("capitol.fr", "distance_edition", "faible"),
    ("liberation.xyz", "meme_nom_autre_extension", "faible"),
    ("bref-france24.fr", "marque_avec_affixe", "moyenne"),
    ("lepointnumerique.fr", "marque_avec_affixe", "moyenne"),
    ("lemonde-actu-lyon.fr", "marque_avec_affixe", "moyenne"),
    ("lejournaldudimanche.com", "meme_nom_autre_extension", "forte"),   # alias
    ("agri72.fr", "distance_edition", "faible"),
])
def test_types_et_forces(ctx, cand, typ, force):
    e = ev(cand, ctx)
    assert e["statut"] == "calculé" and e["type"] == typ and e["force"] == force, e["explication"]
    assert 0 < e["valeur"] <= 1 and e["cible"] and e["explication"]


@pytest.mark.parametrize("cand", [
    "bellemondeboutique.com",     # pas de sous-chaîne naïve : « belle » + « boutique » ne sont pas des affixes
    "capitaltemps.fr",            # marque ambiguë : affixes reconnus exigés
    "rtl-voyages.fr",             # marque courte : jamais avec affixe
    "photo-studio-lyon.fr", "tera.io", "plombier-paris.fr",
])
def test_pas_de_correspondance(ctx, cand):
    assert ev(cand, ctx)["statut"] == "absent", ev(cand, ctx)["explication"]


def test_marque_ambigue_avec_affixe_alignee_faible(ctx):
    e = ev("capital-actu.fr", ctx)
    assert e["type"] == "marque_avec_affixe" and e["force"] == "faible" and e["ambigue"]


def test_valeur_convention():
    assert N.calculer_valeur("meme_nom_autre_extension", 0, 7, set()) == 1.0
    assert N.calculer_valeur("distance_edition", 1, 9, set()) == round(1 - 1 / 9, 3)
    assert N.calculer_valeur("distance_edition", 1, 10, {"mot_du_dictionnaire"}) == 0.45
    assert N.force_de(0.85) == "forte" and N.force_de(0.6) == "moyenne" and N.force_de(0.59) == "faible"


def test_officiel_et_invalides(ctx):
    assert ev("www.lemonde.fr", ctx)["raison"] == "domaine_officiel"
    assert ev("foo.zz", ctx)["raison"] == "entree_manquante"
    assert ev("1.2.3.4", ctx)["raison"] == "entree_invalide"


def test_options_desactivent(psl, ctx):
    c0 = N.indexer(ctx.references, psl, N.Options.v020(), dictionnaire={"capital", "liberation"})
    assert N.evaluer("libreation.fr", c0)["statut"] == "absent"
    assert N.evaluer("bref-france24.fr", c0)["statut"] == "absent"
    assert N.evaluer("lеmonde.fr", c0)["type"] != "homoglyphe"


def test_homoglyphes_conserve_forme_originale(ctx):
    e = ev("lеmonde.fr", ctx)
    assert e["hote"].startswith("xn--") and "е" in e["hote_unicode"] and "homoglyphes" in e["drapeaux_candidat"]


def test_replier_ne_perd_plus_le_cyrillique():
    assert N.replier("lеmonde")[0] == "lemonde" and N.replier("lemοnde")[0] == "lemonde"


def test_lot_egal_unitaire(ctx):
    cs = ["lemonde.ltd", "bref-france24.fr", "foo.zz", "libreation.fr", "lеmonde.fr"]
    assert N.evaluer_noms(cs, ctx) == [ev(c, ctx) for c in cs]


# ------------------------------------------------------------ adaptateur T01

@pytest.fixture(scope="module")
def contrat():
    from eidolon import contract
    return contract


def _cand(contrat, rd, hotes):
    prov = contrat.Provenance(nature="fictif", note="test B01")
    obs = [contrat.Observation(source="certstream", observe_le="2026-12-02T09:00:00Z", precision_date="seconde",
                               nom_hote=h, ref_brute=f"test:{i}") for i, h in enumerate(hotes)]
    return contrat.Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=hotes, observations=obs, provenance=prov)


def test_adaptateur_evidence_valides(contrat, ctx):
    cands = [_cand(contrat, "lemonde.ltd", ["lemonde.ltd", "www.lemonde.ltd"]), _cand(contrat, "gouv.fm", ["diplomatie.gouv.fm"]),
             _cand(contrat, "lemonde.fr", ["www.lemonde.fr"]), _cand(contrat, "rien-fictif.fr", ["rien-fictif.fr"]),
             _cand(contrat, "x.zz", ["x.zz"]), _cand(contrat, "libreation.fr", ["libreation.fr"])]
    evs = N.evaluer_lot(cands, {"b01": ctx, "calcule_le": "2026-12-02T10:00:00Z"})
    assert len(evs) == 7
    for e in evs:
        assert e.erreurs() == [], (e.nom_hote, e.erreurs())
        assert e.id_evidence == f"ev:nom:{N.VERSION}:{e.nom_hote}" and e.indice == "nom"
        assert e.version_contrat == contrat.VERSION_CONTRAT
    d = {e.nom_hote: e for e in evs}
    assert d["lemonde.ltd"].cible == "dom:lemonde.fr" and d["lemonde.ltd"].valeur == 1.0
    assert d["diplomatie.gouv.fm"].cible == "inst:diplomatie.gouv.fr"
    off = d["www.lemonde.fr"]
    assert off.statut == "absent" and off.force == "aucune" and off.details == {} and "référence" not in off.explication.lower()
    assert d["x.zz"].statut == "non_calculé" and d["x.zz"].raison == "entrée_manquante"
    lib = d["libreation.fr"]
    assert lib.force == "faible" and lib.details["ambigue"] is True and lib.details["distance_damerau"] == 1


def test_fixtures_exportees_valides(contrat):
    p = REPO / "tests/fixtures/b01/evidence_nom.jsonl"
    if not p.exists():
        pytest.skip("fixtures B01 absentes")
    evs = contrat.lire_jsonl(p, contrat.Evidence)
    assert {e.version_contrat for e in evs} == {contrat.VERSION_CONTRAT}
    assert {e.statut for e in evs} == {"calculé", "absent", "non_calculé", "erreur"}
    assert {e.details.get("type") for e in evs if e.statut == "calculé"} >= {
        "meme_nom_autre_extension", "distance_edition", "marque_avec_affixe", "homoglyphe"}
    # aucune mention de vérité terrain dans les notes de provenance
    for e in evs:
        assert not any(s in e.provenance.note.lower() for s in ("rrn", "copycop", "cppap", "viginum"))
