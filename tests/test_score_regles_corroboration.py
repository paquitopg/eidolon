"""Tests du score par corroboration (B06, score-c1.0.0). Domaines fictifs sauf mention.

Propriétés exigées (audit EID-SCORING-AUDIT-01) : bornes ; accumulation monotone des preuves positives ; preuve
unique forte distincte d'un dossier corroboré ; absent ≠ non calculé ≠ erreur (couverture) ; jamais d'alerte par
B02 ou les seuls indices d'appoint ; contributions dont la somme fait l'indice ; pas de renormalisation ; invariance
à l'ordre des indices.
"""
import itertools
import random
from pathlib import Path

import pytest

from eidolon.contract import Alert, Candidate, Evidence, Provenance, lire_jsonl
from eidolon.score.regles_corroboration import CONFIG, _par_indice, calculer, charger_config, indices_notes, scorer

FIX = Path(__file__).parent / "fixtures" / "contract"
NOTES = ("nom", "visuel", "infra", "contenu")
VMAX = {"nom": 1.0, "visuel": 1.0, "infra": 0.6, "contenu": 1.0}
ETATS = [("calculé", v) for v in (0.3, 0.6, 0.9, 1.0)] + [("absent", 0.0), ("non_calculé", None), ("erreur", None), None]


@pytest.fixture(scope="module")
def cfg():
    return charger_config()


def c(**kw):
    """États « calculé » ; les autres indices notés sont « absent » (ont tourné, rien trouvé)."""
    return {**{k: ("absent", 0.0) for k in NOTES}, **{k: ("calculé", v) for k, v in kw.items()}}


def I(etats, cfg):   # noqa: E743
    return calculer(etats, cfg)["indice_usurpation"]


def toutes_configurations():
    """5 indices (4 notés + commune_presse) × 8 états = 32 768 configurations ; B03 plafonné à 0,6."""
    for combo in itertools.product(ETATS, repeat=5):
        et = {}
        for k, s in zip(NOTES + ("commune_presse",), combo):
            if s is None:
                continue
            if k == "infra" and s[0] == "calculé":
                s = ("calculé", min(s[1], 0.6))
            et[k] = s
        yield et


CONFIGS = list(toutes_configurations())


# ---------- configuration
def test_config(cfg):
    assert cfg["version"] == "score-c1.0.0"
    assert indices_notes(cfg) == ["nom", "visuel", "infra", "contenu"]
    assert "commune_presse" not in indices_notes(cfg)                # B02 hors de l'indice
    assert cfg["valeur_max"]["infra"] == 0.6


@pytest.mark.parametrize("avant, apres, motif", [
    ("plafond_principal = 0.70", "plafond_principal = 1.0", "plafond"),
    ("contenu = 0.80", "contenu = 1.5", "β"),
    ('indice = "commune_presse"', 'indice = "nom"', "piste"),
    ("seuil_investigation = 75", "seuil_investigation = 120", "decision"),
    ("visuel = 0.90\n", "", "seuil_preuve_unique"),
    ('cible_inconnue = "distincte"', 'cible_inconnue = "peut-être"', "identite"),
    ('lies = ["nom", "visuel"]', 'lies = ["nom", "commune_presse"]', "identite"),
])
def test_config_refuse_les_incoherences(tmp_path, avant, apres, motif):
    p = tmp_path / "c.toml"
    texte = CONFIG.read_text()
    assert avant in texte
    p.write_text(texte.replace(avant, apres, 1))
    with pytest.raises(ValueError, match=motif):
        charger_config(p)


# ---------- bornes, accumulation, unique vs corroboré
def test_bornes_sur_toutes_les_configurations(cfg):
    for et in CONFIGS:
        r = calculer(et, cfg)
        assert r["indice_usurpation"] is None or 0 <= r["indice_usurpation"] <= 100
        assert 0 <= r["borne_haute"] <= 100


def test_accumulation_monotone(cfg):
    """Une preuve positive en plus (ou plus forte) ne fait jamais baisser l'indice, et le fait monter s'il reste de la marge."""
    for et in CONFIGS[::3]:
        i = I(et, cfg)
        for k in NOTES:
            st = et.get(k)
            if st and st[0] == "calculé" and st[1] < VMAX[k]:
                assert I({**et, k: ("calculé", min(VMAX[k], st[1] + 0.1))}, cfg) >= i
            if not st or st[0] != "calculé":
                j = I({**et, k: ("calculé", 0.3)}, cfg)
                assert j >= (i or 0) and (i is None or i >= 99.9 or j > i)


def test_l_appoint_ne_fait_plus_baisser_le_nom(cfg):
    """Le défaut de V0 : nom 0,90 + infra 0,6 donnait 75 et faisait perdre l'alerte."""
    a, b = calculer(c(nom=0.9), cfg), calculer(c(nom=0.9, infra=0.6), cfg)
    assert b["indice_usurpation"] > a["indice_usurpation"] and a["alerte"] and b["alerte"]


def test_ajout_progressif_des_indices(cfg):
    etapes = [c(nom=0.9), c(nom=0.9, infra=0.6), c(nom=0.9, infra=0.6, contenu=0.8),
              c(nom=0.9, infra=0.6, contenu=0.8, visuel=0.8)]
    s = [I(x, cfg) for x in etapes]
    assert s == sorted(s) and len(set(s)) == 4


def test_preuve_unique_forte_distincte_du_dossier_corrobore(cfg):
    assert I(c(nom=1.0), cfg) == 70.0
    assert I(c(nom=1.0, infra=0.6, contenu=1.0, visuel=1.0), cfg) == pytest.approx(99.2)
    # ordre : appoint seul < indices moyens < preuve unique forte < dossier corroboré < tous parfaits
    s = [I(x, cfg) for x in (c(infra=0.6), c(nom=0.5, infra=0.3, contenu=0.5, visuel=0.5), c(nom=0.9),
                             c(nom=0.85, contenu=0.85), c(nom=1.0, infra=0.6, contenu=1.0, visuel=1.0))]
    assert s == sorted(s) and len(set(s)) == 5


def test_preuves_contradictoires(cfg):
    """Nom parfait, visuel absent (le site ne ressemble pas) : pas de preuve en plus, borne haute plus basse que si le
    visuel n'avait pas tourné."""
    ab = calculer({**c(nom=1.0), "visuel": ("absent", 0.0)}, cfg)
    nc = calculer({**c(nom=1.0), "visuel": ("non_calculé", None)}, cfg)
    assert ab["indice_usurpation"] == nc["indice_usurpation"]
    assert ab["borne_haute"] < nc["borne_haute"]


# ---------- statuts et couverture
@pytest.mark.parametrize("k", NOTES)
def test_absent_non_calcule_erreur(cfg, k):
    base = c(nom=0.9) if k != "nom" else c(visuel=0.9)
    ab, nc, er = ({**base, k: s} for s in (("absent", 0.0), ("non_calculé", None), ("erreur", None)))
    sans = {kk: v for kk, v in base.items() if kk != k}
    r = {n: calculer(x, cfg) for n, x in (("ab", ab), ("nc", nc), ("er", er), ("sans", sans))}
    assert len({x["indice_usurpation"] for x in r.values()}) == 1      # aucune n'est une preuve
    assert k in r["ab"]["evalues"] and k in r["nc"]["non_calcules"] and k in r["er"]["erreurs"]
    assert k in r["sans"]["sans_evidence"]
    assert r["ab"]["borne_haute"] < r["nc"]["borne_haute"] == r["er"]["borne_haute"] == r["sans"]["borne_haute"]


def test_rien_n_a_tourne(cfg):
    r = calculer({"nom": ("non_calculé", None), "infra": ("erreur", None)}, cfg)
    assert r["indice_usurpation"] is None and r["alerte"] is False
    assert calculer({"nom": ("absent", 0.0)}, cfg)["indice_usurpation"] == 0


def test_borne_haute_ne_gonfle_pas_b03(cfg):
    r = calculer({**c(nom=1.0), "infra": ("non_calculé", None)}, cfg)
    assert r["borne_haute"] == pytest.approx(70 + 30 * 0.5 * 0.6)


def test_b05_non_calcule_ne_change_ni_l_indice_ni_l_ordre(cfg):
    rnd = random.Random(1)
    xs = [{k: ("calculé", round(rnd.random() * VMAX[k], 2)) for k in ("nom", "infra", "contenu")} for _ in range(300)]
    for x in xs:
        assert I(x, cfg) == I({**x, "visuel": ("non_calculé", None)}, cfg)


# ---------- garde-fous de décision
def test_ni_b02_ni_les_appoints_ne_declenchent_seuls(cfg):
    for et in CONFIGS:
        principal = max((et.get(k) or (None, 0))[1] or 0 if (et.get(k) or ("",))[0] == "calculé" else 0
                        for k in ("nom", "visuel"))
        if principal == 0:
            assert calculer(et, cfg)["alerte"] is False


def test_b02_hors_de_l_indice(cfg):
    for et in CONFIGS[::11]:
        a = calculer({**et, "commune_presse": ("absent", 0.0)}, cfg)
        b = calculer({**et, "commune_presse": ("calculé", 1.0)}, cfg)
        assert a["indice_usurpation"] == b["indice_usurpation"] and a["alerte"] == b["alerte"]


def test_voies_de_decision(cfg):
    assert calculer(c(nom=0.9), cfg)["voie"] == "preuve unique forte"
    assert calculer(c(nom=0.89), cfg)["alerte"] is False
    r = calculer(c(nom=0.85, contenu=0.85), cfg)
    assert r["voie"] == "dossier corroboré" and r["indice_usurpation"] == pytest.approx(79.9)
    assert calculer(c(nom=0.85, infra=0.6), cfg)["alerte"] is False                 # 68,5 : B03 seul ne corrobore pas assez
    assert calculer(c(nom=0.7, visuel=0.9), cfg)["voie"] == "dossier corroboré"     # deux preuves principales


def test_piste_media_invente_jamais_une_alerte(cfg):
    et = {**c(contenu=0.9), "commune_presse": ("calculé", 0.9)}
    r = calculer(et, cfg)
    assert r["voie"] == "piste média inventé" and r["alerte"] is False
    seul = {**c(), "commune_presse": ("calculé", 1.0)}                               # B02 seul : ni alerte ni piste
    assert calculer(seul, cfg)["voie"] is None


# ---------- contributions, ordre, stabilité
def test_contributions_somment_exactement_a_l_indice(cfg):
    for et in CONFIGS[::2]:
        r = calculer(et, cfg)
        if r["indice_usurpation"] is None:
            continue
        assert round(sum(r["contributions"].values()), 1) == r["indice_usurpation"]
        assert all(v >= 0 for v in r["contributions"].values())
        assert set(r["contributions"]) <= {k for k in NOTES if (et.get(k) or ("",))[0] == "calculé"}


def test_contribution_d_une_preuve_principale_seule(cfg):
    assert calculer(c(nom=0.9), cfg)["contributions"] == {"nom": 63.0}


def test_invariance_a_l_ordre_des_indices(cfg):
    rnd = random.Random(2)
    for et in rnd.sample(CONFIGS, 500):
        items = list(et.items())
        rnd.shuffle(items)
        a, b = calculer(et, cfg), calculer(dict(items), cfg)
        assert (a["indice_usurpation"], a["contributions"], a["alerte"]) == (b["indice_usurpation"], b["contributions"],
                                                                           b["alerte"])


def test_stabilite(cfg):
    """Un écart de 0,01 sur une valeur ne déplace jamais l'indice de plus d'un point."""
    rnd = random.Random(3)
    for _ in range(2000):
        x = {k: rnd.random() * VMAX[k] for k in NOTES}
        k = rnd.choice(NOTES)
        y = {**x, k: min(VMAX[k], x[k] + 0.01)}
        a = calculer({kk: ("calculé", v) for kk, v in x.items()}, cfg)["indice_usurpation"]
        b = calculer({kk: ("calculé", v) for kk, v in y.items()}, cfg)["indice_usurpation"]
        assert abs(b - a) <= 1.0 + 1e-9


def test_valeur_hors_bornes(cfg):
    with pytest.raises(ValueError):
        calculer({"nom": ("calculé", 1.5)}, cfg)


# ---------- contrat et chaîne
def test_fixtures_du_contrat(cfg):
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    alertes = {a.id_candidat: a for a in scorer(lire_jsonl(FIX / "evidence.jsonl", Evidence), cands, cfg)}
    assert list(alertes) == [x.id_candidat for x in cands]
    for a in alertes.values():
        assert a.erreurs() == [], a.id_alerte
        assert Alert.depuis_dict(a.vers_dict()) == a
        texte = a.explication.lower()
        assert "suspect" not in texte and "faux média" not in texte and "verdict" not in texte
        assert texte.startswith(("alerte d'investigation (", "sous le seuil d'investigation", "pas d'indice d'usurpation"))
        assert a.indice_usurpation is None or ("preuve observée" in texte and "analyses réalisées" in texte)
    lib = alertes["cand:liberation.xyz"]
    assert lib.alerte and lib.indice_usurpation == 63 and lib.contributions == {"nom": 63.0}
    assert lib.id_alerte == "alert:liberation.xyz:score-c1.0.0" and lib.versions["score"] == "score-c1.0.0"
    assert "preuve principale très forte : nom 0.90 ≥ 0.90" in lib.explication and "dom:liberation.fr" in lib.explication
    assert alertes["cand:presse-a-fictif.fr"].alerte is False                     # infra seul
    assert alertes["cand:actu-ville-fictif.fr"].indice_usurpation is None
    assert alertes["cand:lanouvellerepublique.fr"].indice_usurpation is None


def test_plusieurs_noms_hote_garde_le_plus_fort(cfg):
    cand = Candidate.depuis_dict({
        "id_candidat": "cand:x-fictif.fr", "domaine_enregistrable": "x-fictif.fr", "noms_hote": ["x-fictif.fr", "www.x-fictif.fr"],
        "observations": [{"source": "afnic_quotidien", "observe_le": "2026-12-01T00:00:00Z", "precision_date": "jour",
                          "nom_hote": "x-fictif.fr", "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test"}})
    evs = [Evidence(id_evidence=f"ev:nom:t:{h}", id_candidat=cand.id_candidat, nom_hote=h, indice="nom", version_indice="t",
                    statut="calculé", calcule_le="2026-12-02T10:00:00Z", provenance=Provenance("fictif", "test"),
                    force="forte", valeur=v, explication="phrase de test.") for h, v in (("x-fictif.fr", 0.6),
                                                                                      ("www.x-fictif.fr", 0.95))]
    a = scorer(evs, [cand], cfg)[0]
    assert a.indice_usurpation == pytest.approx(66.5) and a.alerte


def test_la_chaine_note_avec_s7():
    from eidolon import pipeline
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    evs = lire_jsonl(FIX / "evidence.jsonl", Evidence)
    assert {a.versions["score"] for a in pipeline.scorer(evs, cands)} == {"score-c1.0.0"}


def test_par_indice_calcule_le_plus_fort_puis_absent_erreur_non_calcule():
    def ev(statut, valeur=None, n=0):
        return Evidence(id_evidence=f"ev:nom:t:{statut}{n}", id_candidat="cand:x-fictif.fr", nom_hote="x-fictif.fr",
                        indice="nom", version_indice="t", statut=statut, calcule_le="2026-12-02T10:00:00Z",
                        provenance=Provenance("fictif", "test"), force={"calculé": "forte", "absent": "aucune"}.get(statut),
                        valeur=valeur, explication=None if statut == "non_calculé" else "phrase de test.")
    evs = [ev("non_calculé"), ev("erreur"), ev("absent", 0.0), ev("calculé", 0.6, 1), ev("calculé", 0.9, 2)]
    for ordre in itertools.permutations(evs):
        assert _par_indice(list(ordre))["nom"].valeur == 0.9
    assert _par_indice(evs[:3])["nom"].statut == "absent"
    assert _par_indice(evs[:2])["nom"].statut == "erreur"


# ---------- phase A : maximum, seuils par indice, cohérence des identités, explication
from eidolon.score.regles_corroboration import Observation, cle_identite, maximum_atteignable  # noqa: E402


def test_maximum_atteignable_sans_renormalisation(cfg):
    assert maximum_atteignable(cfg) == pytest.approx(99.16)
    assert I(c(nom=1.0, visuel=1.0, infra=0.6, contenu=1.0), cfg) == 99.2           # jamais ramené à 100
    assert max(I(et, cfg) or 0 for et in CONFIGS) <= 99.2


def test_seuils_preuve_unique_separes_par_indice(cfg):
    cfg2 = {**cfg, "decision": {**cfg["decision"], "seuil_preuve_unique": {"nom": 0.90, "visuel": 0.95}}}
    assert calculer(c(nom=0.92), cfg2)["voie"] == "preuve unique forte"
    assert calculer(c(visuel=0.92), cfg2)["alerte"] is False                        # même valeur, autre seuil
    r = calculer(c(visuel=0.96), cfg2)
    assert r["voie"] == "preuve unique forte" and r["motif"] == "visuel 0.96 ≥ 0.95"


def O(indice, valeur, cible=None, hote="x-fictif.fr"):
    return Observation(indice, valeur, cible, hote)


def test_cle_identite():
    assert cle_identite("dom:www.LeMonde.fr") == cle_identite("media:lemonde.fr") == cle_identite("inst:lemonde.fr")
    assert cle_identite("titre:le monde") == "titre:le monde" and cle_identite(None) is None


def test_identites_differentes_ne_se_corroborent_pas(cfg):
    et = c(nom=0.9, visuel=0.8)
    meme = calculer(et, cfg, [O("nom", 0.9, "dom:lemonde-fictif.fr"), O("visuel", 0.8, "media:www.lemonde-fictif.fr")])
    autre = calculer(et, cfg, [O("nom", 0.9, "dom:lemonde-fictif.fr"), O("visuel", 0.8, "dom:france24-fictif.com")])
    assert meme["indice_usurpation"] == pytest.approx(100 * (0.7 * 0.9 + 0.3 * 0.8 * 0.8), abs=0.05)   # 82,2
    assert meme["voie"] == "dossier corroboré" and meme["divergences"] == []
    assert autre["indice_usurpation"] == 63.0 and autre["voie"] == "preuve unique forte"    # nom seul, pas corroboré
    assert autre["divergences"] == [("visuel", "dom:france24-fictif.com", 0.8)]             # gardée pour l'analyste
    assert autre["identite"] == "lemonde-fictif.fr" and set(autre["contributions"]) == {"nom"}


def test_divergence_l_hypothese_la_plus_forte_l_emporte(cfg):
    obs = [O("nom", 0.6, "dom:a-fictif.fr"), O("visuel", 0.9, "dom:b-fictif.fr")]
    r = calculer(c(nom=0.6, visuel=0.9), cfg, obs)
    assert r["identite"] == "b-fictif.fr" and r["indice_usurpation"] == 63.0
    assert r["valeurs_retenues"]["nom"] == 0 and r["valeurs_retenues"]["visuel"] == 0.9


def test_logo_partage_par_un_groupe(cfg):
    groupes = {"groupe:g_fictif": ["dom:titre1-fictif.fr", "dom:titre2-fictif.fr"]}
    obs = [O("nom", 0.85, "dom:titre2-fictif.fr"), O("visuel", 0.9, "groupe:g_fictif")]
    avec = calculer(c(nom=0.85, visuel=0.9), cfg, obs, groupes)
    sans = calculer(c(nom=0.85, visuel=0.9), cfg, obs)
    assert avec["divergences"] == [] and avec["indice_usurpation"] > sans["indice_usurpation"] == 63.0


@pytest.mark.parametrize("politique, corrobore", [("distincte", False), ("compatible", True)])
def test_cible_inconnue(cfg, politique, corrobore):
    cfg2 = {**cfg, "identite": {**cfg["identite"], "cible_inconnue": politique}}
    r = calculer(c(nom=0.9, visuel=0.8), cfg2, [O("nom", 0.9, "dom:a-fictif.fr"), O("visuel", 0.8, None)])
    assert (r["indice_usurpation"] > 63) is corrobore


def test_sans_information_de_cible_un_seul_dossier(cfg):
    """observations=None (lab, données sans cible) : comportement S7 de l'audit, identité non contrôlée."""
    assert I(c(nom=0.9, visuel=0.8), cfg) == pytest.approx(82.2)


def test_monotonie_avec_coherence_des_cibles(cfg):
    """Ajouter une observation positive (même cible, autre cible, sans cible) ne fait jamais baisser l'indice ;
    à cibles cohérentes, il monte dès qu'elle dépasse ce qui était retenu pour son indice."""
    rnd = random.Random(7)
    cibles = ["dom:a-fictif.fr", "dom:b-fictif.fr", None]
    for _ in range(3000):
        obs = [O(rnd.choice(("nom", "visuel")), rnd.choice((0.3, 0.6, 0.9, 1.0)), rnd.choice(cibles), f"h{i}")
               for i in range(rnd.randint(0, 3))]
        extra = {"infra": rnd.choice((0.0, 0.3, 0.6)), "contenu": rnd.choice((0.0, 0.5, 1.0))}

        def etats(os_):
            et = c(**{k: v for k, v in extra.items() if v > 0})
            for k in ("nom", "visuel"):
                vs = [o.valeur for o in os_ if o.indice == k]
                if vs:
                    et[k] = ("calculé", max(vs))
            return et

        avant = calculer(etats(obs), cfg, obs)
        nouvelle = O(rnd.choice(("nom", "visuel")), rnd.choice((0.3, 0.6, 0.9, 1.0)), rnd.choice(cibles), "hnew")
        apres = calculer(etats(obs + [nouvelle]), cfg, obs + [nouvelle])
        assert apres["indice_usurpation"] >= avant["indice_usurpation"]
        assert apres["alerte"] >= avant["alerte"]


def _ev(indice, valeur, cible, hote, cand="cand:x-fictif.fr"):
    return Evidence(id_evidence=f"ev:{indice}:t:{hote}", id_candidat=cand, nom_hote=hote, indice=indice,
                    version_indice="t", statut="calculé", calcule_le="2026-12-02T10:00:00Z",
                    provenance=Provenance("fictif", "test"), force="forte", valeur=valeur, cible=cible,
                    explication="phrase de test.")


def _cand(hotes):
    return Candidate.depuis_dict({
        "id_candidat": "cand:x-fictif.fr", "domaine_enregistrable": "x-fictif.fr", "noms_hote": hotes,
        "observations": [{"source": "afnic_quotidien", "observe_le": "2026-12-01T00:00:00Z", "precision_date": "jour",
                          "nom_hote": hotes[0], "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test"}})


def test_plusieurs_noms_hote_et_identites(cfg):
    """B01 voit deux identités sur deux noms d'hôte ; B05 confirme la plus faible : c'est elle qui fait le dossier."""
    evs = [_ev("nom", 0.95, "dom:a-fictif.fr", "x-fictif.fr"), _ev("nom", 0.80, "dom:b-fictif.fr", "www.x-fictif.fr"),
           _ev("visuel", 0.90, "dom:b-fictif.fr", "www.x-fictif.fr")]
    a = scorer(evs, [_cand(["x-fictif.fr", "www.x-fictif.fr"])], cfg)[0]
    assert a.indice_usurpation == pytest.approx(82.2) and a.alerte
    assert sum(a.contributions.values()) == pytest.approx(a.indice_usurpation)
    assert "dossier corroboré" in a.explication and "nom 0.95 → dom:a-fictif.fr" in a.explication


def test_meme_identite_sur_deux_noms_hote_comptee_une_fois(cfg):
    evs = [_ev("nom", 0.9, "dom:a-fictif.fr", "x-fictif.fr"), _ev("nom", 0.9, "dom:a-fictif.fr", "www.x-fictif.fr")]
    a = scorer(evs, [_cand(["x-fictif.fr", "www.x-fictif.fr"])], cfg)[0]
    assert a.indice_usurpation == 63.0 and "divergentes" not in a.explication


def test_explication_couverture_et_motif(cfg):
    r = calculer({"nom": ("calculé", 1.0), "infra": ("absent", 0.0), "visuel": ("non_calculé", None),
                  "contenu": ("non_calculé", None)}, cfg)
    assert r["indice_usurpation"] == 70.0 and r["evalues"] == ["nom", "infra"]
    cand = _cand(["x-fictif.fr"])
    evs = [_ev("nom", 1.0, "dom:a-fictif.fr", "x-fictif.fr")]
    texte = scorer(evs, [cand], cfg)[0].explication
    assert texte.startswith("alerte d'investigation (preuve principale très forte : nom 1.00 ≥ 0.90")
    assert "preuve observée 70/100" in texte
    assert "analyses réalisées : 1/4 (visuel, infra et contenu sans Evidence)" in texte


def test_libelle_de_provenance_nomme_la_methode(cfg):
    """Le bandeau « fictif » ne doit pas dire « score V0 » pour une alerte S7."""
    cands = lire_jsonl(FIX / "candidats.jsonl", Candidate)
    for a in scorer(lire_jsonl(FIX / "evidence.jsonl", Evidence), cands, cfg):
        if a.provenance.nature == "fictif":
            assert "V0" not in a.provenance.note and "score-c1.0.0" in a.provenance.note
