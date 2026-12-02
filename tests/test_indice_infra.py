"""Tests : indice B03 (infrastructure). Domaines fictifs."""
from eidolon.contract import Candidate, Observation, Provenance
from eidolon.indices import infra

MAINTENANT = "2026-12-02T12:00:00Z"
FICTIF = Provenance(nature="fictif", note="test")


def cand(rd, quand="2026-12-02T09:00:00Z", cert=None, source="certstream"):
    precision = "jour" if source == "afnic_quotidien" else "seconde"
    if precision == "jour":
        quand = quand[:10] + "T00:00:00Z"
    return Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=[rd],
                     observations=[Observation(source=source, observe_le=quand, precision_date=precision,
                                               nom_hote=rd, ref_brute="test", certificat=cert)],
                     provenance=FICTIF)


def certif(serie, emetteur="/CN=R11/O=Let's Encrypt"):
    return {"emetteur": emetteur, "serie": serie, "valide_des": "2026-12-02T08:00:00Z"}


def evaluer(candidats, fenetre=None):
    ev = infra.evaluer_lot(candidats, {"calcule_le": MAINTENANT, "fenetre": fenetre or candidats})
    assert all(e.erreurs() == [] for e in ev), [e.erreurs() for e in ev]
    return {e.id_candidat: e for e in ev}


def test_sans_groupe_absent():
    e = evaluer([cand("seul-fictif.fr", cert=certif("01"))])["cand:seul-fictif.fr"]
    assert (e.statut, e.force, e.valeur, e.candidats_lies) == ("absent", "aucune", 0.0, [])


def test_certificat_partage_faible_et_reciproque():
    a, b = cand("alpha-fictif.com", cert=certif("AA")), cand("beta-fictif.net", cert=certif("AA"))
    ev = evaluer([a, b])
    assert ev["cand:alpha-fictif.com"].force == "faible"
    assert ev["cand:alpha-fictif.com"].candidats_lies == ["cand:beta-fictif.net"]
    assert ev["cand:beta-fictif.net"].candidats_lies == ["cand:alpha-fictif.com"]
    assert "AA" in ev["cand:alpha-fictif.com"].explication


def test_meme_serie_autre_emetteur_pas_partage():
    ev = evaluer([cand("alpha-fictif.com", cert=certif("AA")), cand("beta-fictif.net", cert=certif("AA", "/CN=Autre"))])
    assert ev["cand:alpha-fictif.com"].statut == "absent"


def test_certificat_mutualise_ignore():
    membres = [cand(f"client{i}-fictif.com", cert=certif("CDN")) for i in range(infra.CERTIFICAT_MUTUALISE + 1)]
    e = evaluer(membres)["cand:client0-fictif.com"]
    assert e.statut == "absent" and e.details["certificats_mutualises"] == 1


def test_meme_etiquette_plusieurs_extensions():
    ev = evaluer([cand("quotidien-fictif.ltd", "2026-12-02T09:00:00Z"),
                  cand("quotidien-fictif.pics", "2026-12-02T15:00:00Z")])
    e = ev["cand:quotidien-fictif.ltd"]
    assert (e.statut, e.force) == ("calculé", "faible")
    assert e.candidats_lies == ["cand:quotidien-fictif.pics"] and "quotidien-fictif" in e.explication


def test_rafale_d_extensions_en_moins_d_une_heure_moyenne():
    ev = evaluer([cand("quotidien-fictif.ltd", "2026-12-02T09:00:00Z"),
                  cand("quotidien-fictif.pics", "2026-12-02T09:40:00Z")])
    assert ev["cand:quotidien-fictif.pics"].force == "moyenne"


def test_deux_faits_ensemble_moyenne():
    ev = evaluer([cand("quotidien-fictif.ltd", "2026-12-02T09:00:00Z", certif("BB")),
                  cand("quotidien-fictif.pics", "2026-12-02T15:00:00Z", certif("BB"))])
    assert ev["cand:quotidien-fictif.ltd"].force == "moyenne"


def test_etiquette_courte_ignoree():
    ev = evaluer([cand("abc.fr"), cand("abc.de")])
    assert ev["cand:abc.fr"].statut == "absent"


def test_groupes_calcules_sur_la_fenetre_mais_evidence_seulement_pour_les_candidats_passes():
    a, b = cand("quotidien-fictif.ltd"), cand("quotidien-fictif.pics")
    ev = evaluer([a], fenetre=[a, b])
    assert list(ev) == ["cand:quotidien-fictif.ltd"] and ev["cand:quotidien-fictif.ltd"].statut == "calculé"


def test_preuves_horodatees():
    ev = evaluer([cand("alpha-fictif.com", "2026-12-02T09:00:00Z", certif("AA")),
                  cand("beta-fictif.net", "2026-12-02T09:05:00Z", certif("AA"))])
    preuve = ev["cand:alpha-fictif.com"].details["preuves"][0]
    assert preuve["fait"] == "certificat_partage" and preuve["serie"] == "AA"
    assert preuve["vus"] == {"alpha-fictif.com": "2026-12-02T09:00:00Z", "beta-fictif.net": "2026-12-02T09:05:00Z"}


def test_afnic_seul_sans_groupe_absent_explique():
    e = evaluer([cand("presse-fictif.fr", source="afnic_quotidien")])["cand:presse-fictif.fr"]
    assert e.statut == "absent" and "certificat" in e.explication
