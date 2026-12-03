"""A07 : sources Afnic et certstream → Candidate (contrat T01, section 3).

Les fichiers bruts de ces tests sont fictifs (domaines « -fictif »), écrits dans un dossier temporaire.
Les tests sur données réelles sont sautés si `make donnees` n'a pas été lancé.
"""
import gzip
import json
import random
import warnings
from pathlib import Path

import pytest

from eidolon.contract import jour_alerte
from eidolon.sources import afnic, certstream, construire_candidats
from eidolon.sources.normalisation import Vue, _rapide, normaliser_nom, regrouper

LAB = Path(__file__).resolve().parents[1]


def vue(nom, source="certstream", le="2026-12-02T10:00:00Z", ref="fictif:1", cert=None):
    precision = "jour" if source == "afnic_quotidien" else "seconde"
    return Vue(nom_brut=nom, source=source, observe_le=le, precision_date=precision, ref_brute=ref, certificat=cert)


# --- normalisation d'un nom -------------------------------------------------------------------

@pytest.mark.parametrize("brut, attendu", [
    ("Exemple-Fictif.FR.", ("exemple-fictif.fr", "exemple-fictif.fr")),
    ("www.exemple-fictif.fr", ("www.exemple-fictif.fr", "exemple-fictif.fr")),
    ("*.exemple-fictif.fr", ("*.exemple-fictif.fr", "exemple-fictif.fr")),       # joker gardé tel qu'observé
    ("diplomatie.gouv.fm", ("diplomatie.gouv.fm", "gouv.fm")),                    # l'imitation reste dans le nom
    ("éclair-fictif.fr", ("xn--clair-fictif-9db.fr", "xn--clair-fictif-9db.fr")),  # accents → punycode
])
def test_normaliser_nom(psl, brut, attendu):
    assert normaliser_nom(brut, psl) == attendu


@pytest.mark.parametrize("brut", ["1.2.3.4", "gouv.fr", "fr", "a..b.fr", "ab--cd-fictif.fr", "a_b.exemple-fictif.fr"])
def test_normaliser_nom_rejette(psl, brut):
    assert isinstance(normaliser_nom(brut, psl), str)  # une raison de rejet, jamais un domaine


# --- lecture des fichiers bruts -------------------------------------------------------------------

def test_afnic_lire(tmp_path):
    f = tmp_path / "20261130_CREA_fr.txt"
    f.write_text("# Création : 29/11/2026\n# TLD : .fr\n\nun-fictif.fr\ndeux-fictif.fr\n#EOF\n", encoding="utf-8")
    vues = list(afnic.lire(f))
    assert [v.nom_brut for v in vues] == ["un-fictif.fr", "deux-fictif.fr"]
    assert vues[0].observe_le == "2026-11-30T00:00:00Z" and vues[0].precision_date == "jour"
    assert vues[0].ref_brute == "afnic/quotidien/20261130_CREA_fr.txt:4"
    with pytest.raises(ValueError):
        list(afnic.lire(tmp_path / "liste.txt"))


def test_afnic_encodage_douteux_signale(tmp_path):
    """Un fichier Afnic partiellement non-UTF8 ne perd rien silencieusement : un avertissement le dit
    (trouvé en explorant la chaîne : jusqu'à 80% d'un fichier peut sinon disparaître sans trace)."""
    f = tmp_path / "20261210_CREA_fr.txt"
    contenu = "#BOF\n".encode() + "café-brûlé.fr\n".encode("latin-1") + "exemple-fictif.fr\n".encode() + "#EOF\n".encode()
    f.write_bytes(contenu)
    with pytest.warns(afnic.EncodageDouteux, match="1 ligne"):
        vues = list(afnic.lire(f))
    assert [v.nom_brut for v in vues] == ["café-brûlé.fr".encode("latin-1").decode("utf-8", "replace"),
                                           "exemple-fictif.fr"]


def test_afnic_sans_probleme_d_encodage_ne_declenche_rien(tmp_path):
    f = tmp_path / "20261210_CREA_fr.txt"
    f.write_text("#BOF\nexemple-fictif.fr\n#EOF\n", encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error", afnic.EncodageDouteux)
        list(afnic.lire(f))  # ne lève rien


def test_certstream_lire(tmp_path):
    d = tmp_path / "2026-12-02"
    d.mkdir()
    f = d / "09.jsonl.gz"
    ligne = {"recu": 1796203172.4, "domaines": ["a-fictif.fr", "www.a-fictif.fr", "a-fictif.fr"],
             "not_before": 1796199659, "emetteur": "/CN=Autorite-fictive", "journal": "j", "serie": "AB01"}
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write(json.dumps(ligne) + "\n" + '{"recu": 17962')  # 2e ligne tronquée : ignorée
    vues = list(certstream.lire(f))
    assert [v.nom_brut for v in vues] == ["a-fictif.fr", "www.a-fictif.fr"]  # doublon dans le certificat : une fois
    assert vues[0].observe_le == "2026-12-02T09:19:32Z" and vues[0].precision_date == "seconde"
    assert vues[0].ref_brute == "certstream/2026-12-02/09.jsonl.gz:1"
    assert vues[0].certificat == {"emetteur": "/CN=Autorite-fictive", "serie": "AB01", "valide_des": "2026-12-02T08:20:59Z"}


def test_certstream_ligne_date_non_numerique_ignoree_sans_tout_perdre(tmp_path):
    """Une ligne JSON valide mais au « recu »/« not_before » non numérique est ignorée, pas fatale :
    une seule ligne abîmée ne doit jamais faire perdre toute l'heure."""
    d = tmp_path / "2026-12-02"
    d.mkdir()
    f = d / "09.jsonl.gz"
    bonne = {"recu": 1796203172.4, "domaines": ["a-fictif.fr"], "not_before": 1796199659, "serie": "AB01"}
    mauvaises = [
        {"recu": "pas-un-nombre", "domaines": ["x-fictif.fr"]},            # recu non numérique
        {"recu": 1796203172, "domaines": ["y-fictif.fr"], "not_before": "abc"},  # not_before non numérique
        {"recu": 1796203172, "domaines": 42},                              # « domaines » non itérable
    ]
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write(json.dumps(bonne) + "\n")
        for m in mauvaises:
            g.write(json.dumps(m) + "\n")
    vues = list(certstream.lire(f))
    assert [v.nom_brut for v in vues] == ["a-fictif.fr"]  # seule la bonne ligne ressort, aucune exception


# --- regroupement en Candidate --------------------------------------------------------------------

def test_un_domaine_plusieurs_sources_un_seul_candidat(psl):
    vues = [
        vue("presse-fictif.fr", "afnic_quotidien", "2026-12-03T00:00:00Z", "afnic/quotidien/20261203_CREA_fr.txt:9"),
        vue("www.presse-fictif.fr", "certstream", "2026-12-02T09:00:00Z", "certstream/2026-12-02/09.jsonl.gz:5",
            {"emetteur": "/CN=Autorite-fictive", "serie": "AB01", "valide_des": "2026-12-02T08:00:00Z"}),
        vue("*.presse-fictif.fr", "certstream", "2026-12-02T09:00:00Z", "certstream/2026-12-02/09.jsonl.gz:5",
            {"emetteur": "/CN=Autorite-fictive", "serie": "AB01", "valide_des": "2026-12-02T08:00:00Z"}),
    ]
    candidats, bilan = regrouper(vues, psl)
    assert len(candidats) == 1 and bilan["candidats"] == 1
    c = candidats[0]
    assert c.id_candidat == "cand:presse-fictif.fr" and c.erreurs() == []
    assert jour_alerte(c) == "2026-12-02"  # la plus ancienne observation, quelle que soit la source
    assert set(c.noms_hote) == {"presse-fictif.fr", "www.presse-fictif.fr", "*.presse-fictif.fr"}
    assert [o.source for o in c.observations] == ["certstream", "certstream", "afnic_quotidien"]  # par date
    assert c.provenance.nature == "réel"


def test_domaines_officiels_ecartes_et_comptes(psl):
    vues = [vue("courses.journal-fictif.fr"), vue("journal-fictif.xyz"), vue("1.2.3.4")]
    candidats, bilan = regrouper(vues, psl, officiels=frozenset({"journal-fictif.fr"}))
    assert [c.domaine_enregistrable for c in candidats] == ["journal-fictif.xyz"]
    assert bilan["écarté : domaine officiel"] == 1 and bilan["rejet : ip_host"] == 1
    texte = json.dumps([c.vers_dict() for c in candidats], ensure_ascii=False)
    assert "officiel" not in texte and "cppap" not in texte.lower()  # aucun champ ne porte la liste officielle


def test_doublons_et_accents(psl):
    v = vue("éclair-fictif.fr", ref="certstream/2026-12-02/09.jsonl.gz:1")
    candidats, bilan = regrouper([v, v], psl)
    assert bilan["doublon"] == 1 and len(candidats[0].observations) == 1
    assert candidats[0].domaine_unicode == "éclair-fictif.fr"


def test_fonction_pure_l_ordre_ne_change_rien(psl):
    vues = [vue(f"site{i % 7}-fictif.fr", le=f"2026-12-02T1{i % 10}:00:00Z", ref=f"fictif:{i}") for i in range(50)]
    a, _ = regrouper(vues, psl)
    random.Random(0).shuffle(vues)
    b, _ = regrouper(vues, psl)
    assert [c.vers_dict() for c in a] == [c.vers_dict() for c in b]


# --- données réelles (si `make donnees` a été lancé) ------------------------------------------------

def _premier(motif: str) -> Path:
    fichiers = sorted(LAB.glob(motif))
    if not fichiers:
        pytest.skip(f"données absentes ({motif}) : lancer `make donnees`")
    return fichiers[0]


def test_raccourci_identique_a_parse_url_sur_donnees_reelles(psl):
    """Le raccourci de normalisation ne doit jamais diverger de cppap_lib.urls.parse_url."""
    from cppap_lib.urls import parse_url
    noms = [v.nom_brut for v in afnic.lire(_premier("data/afnic/quotidien/*_CREA_fr.txt"))]
    noms += ["ab--cd.fr", "XN--CLAIR-CEB.FR", "éclair.fr", "1.2.3.4", "::1", "a_b.example.com", "-x.fr", "x-.fr",
             "gouv.fr", "foo.bar.unknowntld", "WWW.Liberation.XYZ."]
    for n in noms:
        rapide = _rapide(n, psl)
        if rapide is not None:
            r = parse_url(n, psl)
            assert r["url_parse_status"] in ("ok", "ok_with_fixes") and rapide == (r["hostname"], r["registrable_domain"]), n


def test_une_journee_afnic_reelle():
    f = _premier("data/afnic/quotidien/*_CREA_fr.txt")
    if not any((LAB / "data" / "processed" / "cppap").glob("*/media_domains.parquet")):
        pytest.skip("référentiel CPPAP absent : lancer `make donnees`")
    candidats, bilan = construire_candidats(afnic=[f])
    assert candidats and all(c.erreurs() == [] for c in candidats)
    assert bilan["vues"] == bilan["candidats"] + sum(n for k, n in bilan.items() if k.startswith(("rejet", "écarté", "doublon")))


def test_certstream_archive_tronquee_garde_ce_qui_est_lu(tmp_path):
    """Arrêt brutal de l'enregistreur (cas réel : certstream/2026-12-01/17.jsonl.gz) : pas de plantage."""
    d = tmp_path / "2026-12-01"
    d.mkdir()
    f = d / "17.jsonl.gz"
    lignes = "".join(json.dumps({"recu": 1796203172 + i, "domaines": [f"site{i}-fictif.fr"], "serie": str(i)}) + "\n"
                     for i in range(2000))
    complet = gzip.compress(lignes.encode())
    f.write_bytes(complet[: len(complet) // 2])  # archive coupée en plein milieu
    with pytest.warns(certstream.FichierTronque, match="tronqué"):
        vues = list(certstream.lire(f))
    assert 0 < len(vues) < 2000
    assert all(v.nom_brut.endswith("-fictif.fr") for v in vues)


def test_afnic_mensuel_rejoue_une_journee(tmp_path):
    """Le fichier mensuel redonne ce que la liste quotidienne aurait publié (création + 1 jour), sans titulaire."""
    import zipfile
    from datetime import date
    from eidolon.sources import afnic_mensuel
    entete = '"Nom de domaine";"Pays BE";"Departement BE";"Ville BE";"Nom BE";"Sous domaine";"Type du titulaire";' \
             '"Pays titulaire";"Departement titulaire";"Domaine IDN";"Date de création";"Date de retrait du WHOIS"\n'
    lignes = ["un-fictif.fr;FR;59;X;REG;fr;;;;0;05-03-2025;\n", "deux-fictif.fr;FR;59;X;REG;fr;;;;0;06-03-2025;\n",
              "éclair-fictif.fr;FR;59;X;REG;fr;;;;1;05-03-2025;01-12-2025\n", "ligne-cassée-fictif.fr;FR\n"]
    z = tmp_path / "202610_OPENDATA_A-NomsDeDomaineEnPointFr.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("202610_OPENDATA_A-NomsDeDomaineEnPointFr.csv", entete + "".join(lignes))
    assert afnic_mensuel.dates_de_creation(z, ["UN-fictif.fr", "absent-fictif.fr"]) == {"un-fictif.fr": date(2025, 3, 5)}
    vues = list(afnic_mensuel.lire(z, [date(2025, 3, 5)]))
    assert [v.nom_brut for v in vues] == ["un-fictif.fr", "éclair-fictif.fr"]
    assert vues[0].observe_le == "2025-03-06T00:00:00Z" and vues[0].precision_date == "jour"
    assert vues[0].source == "afnic_mensuel" and vues[0].ref_brute.endswith(".zip:2")
