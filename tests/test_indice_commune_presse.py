"""Tests de B02 v0.2.0 — indice commune_presse (caractère médiatique du nom) : moteur, ML Python pur, parité
scikit-learn, adaptateur T01, ressources jamais silencieuses, fixtures B06. Remplace test_contract_local_press.py
(adaptateur v0) en gardant ses garanties : Evidence valides, entrées invalides, aucune fuite CPPAP, provenance,
une Evidence par nom d'hôte, nom d'hôte hors candidat refusé."""
import json
import math
import re
from pathlib import Path

import pytest

import eidolon.contract as contrat_module
from eidolon.config import RACINE
from eidolon.indices import commune_presse as B

LAB = RACINE
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "b02"


# ---------------------------------------------------------------- ressources synthétiques
@pytest.fixture(scope="module")
def res(tmp_path_factory):
    from cppap_lib.psl import PublicSuffixList
    psl = tmp_path_factory.mktemp("psl") / "public_suffix_list.dat"
    psl.write_text("// ===BEGIN ICANN DOMAINS===\nfr\ncom\nde\n", encoding="utf-8")
    vocab = {"journal": ("presse", False, "t"), "gazette": ("presse", False, "t"), "actu": ("presse", False, "t"),
             "info": ("presse", True, "t"), "mag": ("presse", True, "t"), "express": ("presse", True, "t"),
             "nachrichten": ("presse", False, "t"), "tv": ("diffusion", True, "t"), "radio": ("diffusion", False, "t"),
             "france": ("pays", False, "t"), "souveraine": ("editorial", True, "t"), "hexagone": ("portee", False, "t"),
             "serrurerie": ("commerce", False, "t"), "informatique": ("neutre", False, "t"), "auto": ("commerce", False, "t")}
    geo = {"montreuil": (("commune:93048",), ("commune",), 1), "bretagne": (("region:53",), ("region",), 1),
           "arles": (("commune:13004",), ("commune",), 1), "rance": (("commune:x",), ("commune",), 1),
           "union": (("commune:y",), ("commune",), 1), "normandie": (("region:28",), ("region",), 1)}
    ancres = sorted((t for t, (c, _, _) in vocab.items() if c in B.CATS_MEDIA | B.CATS_CONTEXTE), key=len, reverse=True)
    return B.Ressources(vocab=vocab, geo=geo, stoplist=frozenset({"union"}), mots=frozenset({"assurance", "maison", "charles"}),
                        psl=PublicSuffixList(psl), ancre=re.compile("|".join(ancres)), versions={"test": "1"})


def a(d, res):
    return B.analyser(d, res, utiliser_ml=False)


@pytest.mark.parametrize("dom,force", [
    ("lejournaldemontreuil.fr", "forte"),
    ("actu-bretagne.fr", "forte"),
    ("lagazettedemontreuil.fr", "forte"),
    ("nachrichten-heute.de", "moyenne"),
    ("infohexagone.com", "moyenne"),          # mot ambigu seul : jamais « forte »
    ("lafrancesouveraine.fr", "moyenne"),     # sans mot de presse : plafond 0,55
])
def test_noms_mediatiques(res, dom, force):
    r = a(dom, res)
    assert r["statut"] == "calculé" and r["force"] == force, r


@pytest.mark.parametrize("dom", [
    "informatique-montreuil.fr",              # « info » dans un mot courant (catégorie neutre)
    "assurance-auto.fr",                      # « rance » dans « assurance »
    "serrurerie-express-normandie.fr",        # commerce + mot ambigu
    "montreuil.fr",                           # lieu seul : jamais
    "boutique.fr",
])
def test_noms_non_mediatiques(res, dom):
    assert a(dom, res)["statut"] == "absent"


def test_coupure_douteuse_rejete_lieu(res):
    r = a("revuecharles.fr", res)          # « arles » dans « charles » : mot courant préféré
    assert "arles" not in r["lieux"]


def test_elision_seulement_devant_voyelle(res):
    seg = [t for t, _ in B.segmenter("lactu", res)]
    assert seg == ["l", "actu"]
    assert [ty for _, ty in B.segmenter("bltv", res)][0] == "inconnu"   # « l » devant consonne : pas un article


def test_stoplist_contextuelle(res):
    avec = a("union-journal.fr", res)          # terme de stoplist en segment entier, contexte de presse : compté (faible)
    sans = a("union.fr", res)
    assert any(s["signal"].startswith("lieu ambigu") for s in avec["signaux"])
    assert sans["statut"] == "absent"


def test_valeur_bornee_et_force_coherente(res):
    for d in ["lejournaldemontreuil.fr", "actu-bretagne-france-hexagone.fr", "info.fr", "tv.fr"]:
        r = a(d, res)
        assert 0 <= (r["valeur"] or 0) <= 1
        if r["statut"] == "calculé":
            assert r["force"] == B._force(r["valeur"])


def test_non_calcule(res):
    assert a("exemple.zz", res)["raison"] == "entree_manquante"
    assert a("ab_c.fr", res)["raison"] == "entree_invalide"
    assert a("", res)["statut"] == "non_calculé"


def test_url_et_joker(res):
    assert a("https://www.lejournaldemontreuil.fr/a/b", res)["force"] == "forte"
    assert a("*.lejournaldemontreuil.fr", res)["domaine_enregistrable"] == "lejournaldemontreuil.fr"


# ---------------------------------------------------------------- ML Python pur
def test_ngrammes_identiques_a_sklearn():
    sk = pytest.importorskip("sklearn.feature_extraction.text")
    v = sk.TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=False)
    an = v.build_analyzer()
    for t in ["le journal de montreuil", "a", "actu 24", "xy z"]:
        assert B._ngrammes_char_wb(t, 2, 5) == an(t)


def test_score_ml_manuel():
    m = {"ngram_min": 2, "ngram_max": 2, "sublinear_tf": True, "idf": [1.0, 2.0], "coef": [1.0, -1.0], "intercept": 0.5,
         "_vocab": {" a": 0, "a ": 1}}
    x0, x1 = 1.0, 2.0
    n = math.hypot(x0, x1)
    attendu = 1 / (1 + math.exp(-(0.5 + x0 / n - x1 / n)))
    assert B.score_ml("a", m) == pytest.approx(attendu)


def test_union_ml_seul_faible(res):
    import copy
    r2 = copy.copy(res)
    r2.ml = {"ngram_min": 2, "ngram_max": 2, "sublinear_tf": True, "idf": [1.0], "coef": [10.0], "intercept": 0.0,
             "seuil": 0.5, "_vocab": {"zz": 0}}
    r = B.analyser("zzzz.fr", r2)
    assert r["retenu_ml"] and r["force"] == "faible" and "ml_seul" in r["drapeaux"] and 0.25 <= r["valeur"] < 0.5
    r = B.analyser("serrurerie-zzzz.fr", r2)        # commerce : le ML seul ne suffit pas
    assert r["statut"] == "absent"


# ---------------------------------------------------------------- adaptateur T01
@pytest.fixture(scope="module")
def contrat():
    return contrat_module


def cand(c, *hotes):
    rd = hotes[0].split(".", hotes[0].count(".") - 1)[-1] if hotes[0].count(".") > 1 else hotes[0]
    return c.Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=list(hotes),
                       observations=[c.Observation(source="certstream", observe_le="2026-12-02T09:00:00Z",
                                                   precision_date="seconde", nom_hote=h, ref_brute="test") for h in hotes],
                       provenance=c.Provenance(nature="fictif", note="test"))


QUAND = "2026-12-02T22:00:00Z"


@pytest.mark.parametrize("hote,statut", [("lejournaldemontreuil.fr", "calculé"), ("boutique.fr", "absent"),
                                         ("exemple.zz", "non_calculé"), ("ab_c.fr", "non_calculé")])
def test_evidence_valide(res, contrat, hote, statut):
    e = B.evaluer(cand(contrat, hote), hote, res, QUAND)
    assert e.statut == statut and e.erreurs() == [] and e.indice == B.NOM and e.version_indice == B.VERSION
    assert e.id_evidence == f"ev:{B.NOM}:{B.VERSION}:{hote}"
    json.dumps(e.vers_dict())
    assert contrat.Evidence.depuis_dict(e.vers_dict()) == e


def test_lot_une_evidence_par_hote_et_provenance(res, contrat):
    c = cand(contrat, "actu-bretagne.fr", "www.actu-bretagne.fr")
    lot = B.evaluer_lot([c], {"b02": res, "calcule_le": QUAND})
    assert [e.nom_hote for e in lot] == c.noms_hote and all(e.erreurs() == [] for e in lot)
    assert all(e.id_candidat == c.id_candidat and e.provenance == c.provenance for e in lot)


def test_erreur_de_chargement_isolee(res, contrat, monkeypatch):
    """Ressources impossibles à charger : une Evidence « erreur » valide par nom d'hôte, pas d'exception."""
    def boum():
        raise FileNotFoundError("COG absent")
    monkeypatch.setattr(B, "ressources_par_defaut", boum)
    c = cand(contrat, "actu-bretagne.fr", "www.actu-bretagne.fr")
    lot = B.evaluer_lot([c], {"calcule_le": QUAND})
    assert {e.statut for e in lot} == {"erreur"} and len(lot) == 2 and all(e.erreurs() == [] for e in lot)
    assert all("COG absent" in e.explication for e in lot)


def test_contexte_chaine_t02_ressources_v0_ignorees(res, contrat, monkeypatch):
    """La chaîne T02 passe encore les ressources v0 (cppap_lib) sous « ressources » : B02 ne les utilise pas."""
    monkeypatch.setattr(B, "ressources_par_defaut", lambda: res)
    c = cand(contrat, "lejournaldemontreuil.fr")
    v0 = object()   # tient lieu de cppap_lib.local_press_index.Resources
    lot = B.evaluer_lot([c], {"ressources": v0, "calcule_le": QUAND})
    assert lot[0].statut == "calculé" and lot[0].force == "forte"


def test_option_ml_explicite(res, contrat):
    import copy
    r2 = copy.copy(res)
    r2.ml = {"ngram_min": 2, "ngram_max": 2, "sublinear_tf": True, "idf": [1.0], "coef": [10.0], "intercept": 0.0,
             "seuil": 0.5, "_vocab": {"zz": 0}}
    c = cand(contrat, "zzzz.fr")
    avec = B.evaluer_lot([c], {"b02": r2, "calcule_le": QUAND})[0]
    sans = B.evaluer_lot([c], {"b02": r2, "b02_ml": False, "calcule_le": QUAND})[0]
    assert avec.statut == "calculé" and sans.statut == "absent"
    assert sans.details["versions_ressources"]["ml"].startswith("désactivé")


def test_aucune_verite_terrain_dans_evidence(res, contrat):
    e = B.evaluer(cand(contrat, "lejournaldemontreuil.fr"), "lejournaldemontreuil.fr", res, QUAND)
    txt = json.dumps(e.vers_dict(), ensure_ascii=False).lower()
    for mot in ("cppap", "rrn", "copycop", "c01", "known_media", "viginum"):
        assert mot not in txt


def test_hote_hors_candidat(res, contrat):
    with pytest.raises(ValueError):
        B.evaluer(cand(contrat, "actu-bretagne.fr"), "autre.fr", res, QUAND)


# ---------------------------------------------------------------- intégration (ressources réelles)
@pytest.fixture(scope="module")
def reel():
    if not (LAB / "data" / "processed" / "cog" / "2026" / "geo_variants.parquet").exists():
        pytest.skip("COG absent : make donnees")
    if not (RACINE / "data/reference/wordlists/web2/words.txt").exists():
        pytest.skip("dictionnaires absents : make donnees + scripts/recuperer_ressources_b01.py")
    return B.charger_ressources(RACINE)


@pytest.mark.parametrize("dom,attendu", [
    ("lejournaldemontreuil.fr", "forte"), ("lagazettedequimper.fr", "forte"), ("radio-alsace.fr", "forte"),
    ("informatique-questembert.fr", None), ("assurance-auto.fr", None), ("villedetourcoing.fr", None),
    ("leco-peintre.fr", None), ("tabacpressesorede.fr", None), ("mediatheque-monswiller.fr", None),
    ("6y6o3fm.cn", None),
])
def test_reel_exemples(reel, dom, attendu):
    assert B.analyser(dom, reel, utiliser_ml=False)["force"] == attendu


def test_reel_modele_ml_charge(reel):
    if reel.ml is None:
        pytest.skip("modele_ml.json absent")
    s = B.analyser("lejournaldemontreuil.fr", reel)["score_ml"]
    assert 0 <= s <= 1 and reel.ml["seuil"] > 0.5


# ---------------------------------------------------------------- ressources : jamais de dégradation silencieuse
@pytest.fixture()
def racine_minimale(tmp_path):
    """Racine avec COG et PSL, SANS dictionnaires (comme un dépôt sans make donnees complet)."""
    import shutil
    vrai = RACINE / "data"
    gv = vrai / "processed" / "cog" / "2026" / "geo_variants.parquet"
    psl = sorted((vrai / "reference" / "psl").iterdir())[-1] if (vrai / "reference" / "psl").exists() else None
    if not gv.exists() or psl is None:
        pytest.skip("COG ou PSL absents")
    (tmp_path / "data/processed/cog/2026").mkdir(parents=True)
    shutil.copy(gv, tmp_path / "data/processed/cog/2026/geo_variants.parquet")
    (tmp_path / "data/reference/psl" / psl.name).mkdir(parents=True)
    shutil.copy(psl / "public_suffix_list.dat", tmp_path / "data/reference/psl" / psl.name / "public_suffix_list.dat")
    return tmp_path


def test_dictionnaires_absents_signales(racine_minimale, contrat):
    with pytest.warns(RuntimeWarning, match="dictionnaire"):
        r = B.charger_ressources(racine_minimale, ml=False)
    assert r.versions["dict_fr"] == "absent" and r.versions["dict_en"] == "absent" and len(r.avertissements) == 2
    assert "ressources_incompletes" in B.analyser("lejournaldemontreuil.fr", r)["drapeaux"]
    assert "ressources_incompletes" in B.analyser("boutique.fr", r)["drapeaux"]
    ctx = {"b02": r, "calcule_le": QUAND, "avertissements": []}
    B.evaluer_lot([cand(contrat, "actu-bretagne.fr")], ctx)
    assert len(ctx["avertissements"]) == 2      # remonte dans le bilan de la chaîne T02


def test_dictionnaires_desactives_explicitement(racine_minimale):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = B.charger_ressources(racine_minimale, dictionnaires=False, ml=False)
    assert r.avertissements == [] and r.versions["dict_fr"].startswith("désactivé")


def test_dictionnaire_different_signale(racine_minimale):
    (racine_minimale / "data/reference/wordlists/lexique383").mkdir(parents=True)
    (racine_minimale / "data/reference/wordlists/lexique383/mots_courants_fr.txt").write_text("maison\njardin")
    with pytest.warns(RuntimeWarning):
        r = B.charger_ressources(racine_minimale, ml=False)
    assert any("différent de la version évaluée" in a for a in r.avertissements)


def test_modele_absent_est_une_erreur(racine_minimale, monkeypatch):
    with pytest.raises(FileNotFoundError, match="ml=False"):
        B.charger_ressources(racine_minimale, dictionnaires=False, ml=racine_minimale / "absent.json")
    monkeypatch.setenv("EIDOLON_B02_ML", "0")
    r = B.charger_ressources(racine_minimale, dictionnaires=False)
    assert r.ml is None and "EIDOLON_B02_ML" in r.versions["ml"]


def test_parite_python_pur_scikit_learn():
    """Inférence Python pur = scikit-learn (scores de référence enregistrés, sans dépendre de scikit-learn)."""
    p = B.RESSOURCES / "modele_ml_parite.json"
    if not (B.RESSOURCES / "modele_ml.json").exists():
        pytest.skip("variante sans modèle publié")
    m = json.loads((B.RESSOURCES / "modele_ml.json").read_text())
    ref = json.loads(p.read_text())
    import hashlib
    assert ref["modele_sha256"] == hashlib.sha256((B.RESSOURCES / "modele_ml.json").read_bytes()).hexdigest()
    m["_vocab"] = {g: i for i, g in enumerate(m["ngrammes"])}
    ecart = max(abs(B.score_ml(x["texte"], m) - x["score_sklearn"]) for x in ref["noms"])
    assert ecart < ref["tolerance"]


def test_manifeste_empreintes():
    import hashlib
    man = json.loads((B.RESSOURCES / "MANIFEST.json").read_text())
    for nom, info in man["fichiers"].items():
        assert hashlib.sha256((B.RESSOURCES / nom).read_bytes()).hexdigest() == info["sha256"], nom


def test_mode_strict_dictionnaires_absents(racine_minimale, monkeypatch):
    """EIDOLON_RESSOURCES_STRICTES=1 (mécanisme partagé avec B01) : absence = exception, jamais de repli."""
    monkeypatch.setenv("EIDOLON_RESSOURCES_STRICTES", "1")
    with pytest.raises(RuntimeError, match="(?i)dictionnaire"):
        B.charger_ressources(racine_minimale, ml=False)
    monkeypatch.setenv("EIDOLON_RESSOURCES_STRICTES", "0")
    with pytest.warns(RuntimeWarning):
        B.charger_ressources(racine_minimale, ml=False)



def test_controle_partage_avec_b01(racine_minimale, contrat, monkeypatch):
    """Les dictionnaires passent par le module partagé eidolon.reference.dictionnaires (B01), indice « B02 »."""
    D = pytest.importorskip("eidolon.reference.dictionnaires")
    appels = []
    monkeypatch.setattr(D, "controler", lambda racine, strict=None, indice="B01": appels.append((indice, strict)) or {})
    B.charger_ressources(racine_minimale, ml=False)
    assert appels == [("B02", None)]
    monkeypatch.undo()
    with pytest.warns(RuntimeWarning, match=r"B02 : dictionnaire\(s\) non conforme"):
        B.charger_ressources(racine_minimale, ml=False)   # message du module partagé, pas du repli local


def test_modele_local_non_publie(racine_minimale, monkeypatch):
    """Variante sans publication : modèle cherché dans data/reference/b02/ ; ML_PAR_DEFAUT=False → règles seules."""
    import shutil
    if not (B.RESSOURCES / "modele_ml.json").exists():
        pytest.skip("modèle absent")
    monkeypatch.setattr(B, "RESSOURCES", racine_minimale / "sans_modele")
    (racine_minimale / "sans_modele").mkdir()
    for f in ("lexique_media.csv", "geo_stoplist_a04_v1.csv"):
        shutil.copy(Path(B.__file__).parent / "b02_ressources" / f, racine_minimale / "sans_modele" / f)
    monkeypatch.setattr(B, "ML_PAR_DEFAUT", False)
    monkeypatch.delenv("EIDOLON_B02_ML", raising=False)
    r = B.charger_ressources(racine_minimale, dictionnaires=False)
    assert r.ml is None and "non publié" in r.versions["ml"]
    with pytest.raises(FileNotFoundError):
        B.charger_ressources(racine_minimale, dictionnaires=False, ml=True)
    (racine_minimale / "data/reference/b02").mkdir(parents=True)
    shutil.copy(Path(B.__file__).parent / "b02_ressources" / "modele_ml.json", racine_minimale / "data/reference/b02/modele_ml.json")
    assert B.charger_ressources(racine_minimale, dictionnaires=False, ml=True).ml is not None
    monkeypatch.setenv("EIDOLON_B02_ML", "1")          # modèle local activé par la variable (chaîne T02)
    assert B.charger_ressources(racine_minimale, dictionnaires=False).ml is not None


# ---------------------------------------------------------------- fixtures pour B06
def test_fixtures_valides_et_coherentes(contrat):
    cands = contrat.lire_jsonl(FIXTURES / "candidats_commune_presse.jsonl", contrat.Candidate)
    evs = contrat.lire_jsonl(FIXTURES / "evidence_commune_presse.jsonl", contrat.Evidence)
    assert {e.id_candidat for e in evs} <= {c.id_candidat for c in cands}
    assert {e.statut for e in evs} == {"calculé", "absent", "non_calculé"}
    assert {e.force for e in evs if e.statut == "calculé"} == {"forte", "moyenne", "faible"}
    assert all(e.indice == B.NOM and e.version_indice == B.VERSION for e in evs)


def test_fixtures_lisibles_par_le_score(contrat):
    from eidolon.score.regles_corroboration import scorer
    cands = contrat.lire_jsonl(FIXTURES / "candidats_commune_presse.jsonl", contrat.Candidate)
    evs = contrat.lire_jsonl(FIXTURES / "evidence_commune_presse.jsonl", contrat.Evidence)
    alertes = scorer(evs, cands)
    assert len(alertes) == len(cands) and all(x.erreurs() == [] for x in alertes)
    assert not any(x.alerte for x in alertes)          # B02 seul ne déclenche jamais d'alerte


def test_fixtures_reproduites(reel, contrat):
    if reel.ml is None:
        pytest.skip("fixtures calculées avec la branche ML (absente ou désactivée ici)")
    cands = contrat.lire_jsonl(FIXTURES / "candidats_commune_presse.jsonl", contrat.Candidate)
    evs = {e.id_evidence: e for e in contrat.lire_jsonl(FIXTURES / "evidence_commune_presse.jsonl", contrat.Evidence)}
    for e in B.evaluer_lot(cands, {"b02": reel, "calcule_le": next(iter(evs.values())).calcule_le}):
        f = evs[e.id_evidence]
        assert (e.statut, e.force, e.valeur) == (f.statut, f.force, f.valeur)
