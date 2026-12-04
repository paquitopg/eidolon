"""B04 : indice de contenu, avec un encodeur et un lecteur de site factices (ni torch ni réseau). Domaines fictifs."""
import socket

import numpy as np
import pytest

from eidolon.contract import Candidate
from eidolon.indices import contenu

CALCULE_LE = "2026-12-03T12:00:00Z"


def _art(titre, domaine="journal-fictif.fr", publie_le="2026-12-02T08:00:00Z"):
    return {"url": f"https://{domaine}/{abs(hash(titre))}", "titre": titre, "chapo": "", "publie_le": publie_le,
            "domaine": domaine, "langue": "fr"}


CORPUS = [
    _art("Le pont central de Brest rouvre après six mois de travaux"),
    _art("La mairie de Quimper vote un budget record pour les écoles", "gazette-fictive.fr"),
    _art("Un incendie détruit un entrepôt dans la zone industrielle de Morlaix", "gazette-fictive.fr"),
    _art("Ancien article hors de la fenêtre de sept jours", publie_le="2026-11-20T08:00:00Z"),
    _art("Article du candidat lui-même sur son propre site", "copie-fictive.fr"),
]
# Sens commun : deux titres qui partagent ce mot-clé sont des reformulations pour l'encodeur factice.
SENS = ["budget", "pont", "incendie", "fenêtre", "propre"]


def faux_encodeur(textes):
    m = np.array([[1.0 if s in t.lower() else 0.0 for s in SENS] + [0.01] for t in textes])
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _cand(domaine="copie-fictive.fr"):
    return Candidate.depuis_dict({
        "id_candidat": f"cand:{domaine}", "domaine_enregistrable": domaine, "noms_hote": [domaine],
        "observations": [{"source": "afnic_quotidien", "observe_le": "2026-12-03T00:00:00Z", "precision_date": "jour",
                          "nom_hote": domaine, "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test"}})


def _evaluer(titres_site, corpus=CORPUS, domaine="copie-fictive.fr"):
    ctx = {"calcule_le": CALCULE_LE, "corpus": corpus, "encodeur": faux_encodeur, "lire_site": lambda d: titres_site}
    [e] = contenu.evaluer_lot([_cand(domaine)], ctx)
    assert e.erreurs() == []
    return e


REPRIS = ["Le pont central de Brest rouvre après 6 mois de travaux",           # copier-coller
          "Quimper : les élus adoptent un budget jamais vu pour l'école",      # reformulation
          "Morlaix : un incendie ravage un entrepôt de la zone industrielle",  # reformulation
          "La mairie de Quimper vote un budget record pour ses écoles",       # copier-coller
          "Brest : son pont central enfin rendu aux habitants",               # reformulation
          "Incendie à Morlaix, les pompiers mobilisés toute la nuit",         # reformulation
          "Budget : Quimper mise sur l'éducation"]                             # reformulation
SANS_LIEN = [f"Recette de saison numéro {i}, simple et rapide" for i in range(10)]


def test_copier_coller_et_reformulation():
    e = _evaluer(REPRIS[:5])
    assert e.statut == "calculé" and e.valeur == 1.0 and e.force == "forte"
    types = [p["type"] for p in e.details["paires"]]
    assert types == ["copier-coller", "reformulation", "reformulation", "copier-coller", "reformulation"]
    assert e.cible == "dom:gazette-fictive.fr"  # 3 reprises sur 5
    assert e.details["paires"][0]["titre_origine"] == CORPUS[0]["titre"]


@pytest.mark.parametrize("n, sur, force", [(6, 10, "faible"), (6, 8, "moyenne")])
def test_force_selon_la_part(n, sur, force):
    e = _evaluer(REPRIS[:n] + SANS_LIEN[:sur - n])
    assert e.statut == "calculé" and e.valeur == n / sur and e.force == force


def test_part_courante_chez_les_medias_absent():
    e = _evaluer(REPRIS[:2] + SANS_LIEN[:3])
    assert e.statut == "absent" and e.valeur == 0.0 and e.force == "aucune"
    assert e.details["nb_repris"] == 2 and "courante" in e.explication


def test_hors_fenetre_et_meme_domaine_ignores():
    e = _evaluer([f"Ancien article hors de la fenêtre, version {i}" for i in range(3)] +
                 [f"Article sur son propre site, version {i}" for i in range(3)])
    assert e.statut == "absent" and e.details["nb_repris"] == 0


def test_site_injoignable_trop_court_ou_sans_corpus():
    for titres_site in ([], REPRIS[:4]):
        e = _evaluer(titres_site)
        assert e.statut == "non_calculé" and e.raison == "entrée_manquante"
    [e] = contenu.evaluer_lot([_cand()], {"calcule_le": CALCULE_LE})
    assert e.statut == "non_calculé" and e.erreurs() == []


def test_titres_rss_et_html():
    rss = b"""<rss><channel><item><title>Le pont central de Brest rouvre enfin</title></item>
              <item><title>Court</title></item></channel></rss>"""
    assert contenu.titres(rss) == ["Le pont central de Brest rouvre enfin"]
    page = b"<html><title>Accueil</title><h2>Un incendie   d&eacute;truit un entrep\xc3\xb4t</h2><h2>Un incendie d\xc3\xa9truit un entrep\xc3\xb4t</h2></html>"
    assert contenu.titres(page) == ["Un incendie détruit un entrepôt"]


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "169.254.169.254", "::1"])
def test_adresse_privee_refusee(monkeypatch, ip):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, "", (ip, 443))])
    with pytest.raises(ValueError, match="non publique"):
        contenu.telecharger("https://site-fictif.fr/")
    assert contenu.lire_site("site-fictif.fr") == []


def test_redirection_vers_adresse_privee_refusee(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda h, *a, **k: [(None, None, None, "", (
        "10.0.0.1" if h == "interne-fictif.fr" else "93.184.216.34", 443))])
    with pytest.raises(ValueError, match="non publique"):
        contenu._Redirection().redirect_request(None, None, 302, "", {}, "http://interne-fictif.fr/")
    with pytest.raises(ValueError, match="refusée"):
        contenu.telecharger("file:///etc/passwd")


def test_connexion_se_connecte_a_l_ip_verifiee(monkeypatch):
    """Garde anti-rebinding : connect() se connecte à l'IP résolue et vérifiée dans le même appel,
    jamais en re-résolvant le nom (la fenêtre entre vérification et connexion est fermée)."""
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, "", ("93.184.216.34", 443))])
    cibles = []

    def faux_connect(addr, *a, **k):
        cibles.append(addr)
        return object()

    monkeypatch.setattr(socket, "create_connection", faux_connect)
    c = contenu._ConnexionVerifiee("exemple-fictif.fr", 443)
    monkeypatch.setattr(c._context, "wrap_socket", lambda s, **k: s)  # pas de vrai TLS en test
    c.connect()
    assert cibles == [("93.184.216.34", 443)]  # connecté à l'IP vérifiée


def test_connexion_refuse_une_ip_privee_dans_connect(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, "", ("169.254.169.254", 443))])
    c = contenu._ConnexionVerifiee("exemple-fictif.fr", 443)
    with pytest.raises(ValueError, match="non publique"):
        c.connect()


def test_ouvreur_https_compatible_python_3_12(monkeypatch):
    """Depuis Python 3.12, HTTPSHandler n'a plus _check_hostname : l'ouvreur ne doit pas en dépendre (sinon AttributeError
    sur chaque site, avalée par lire_site, et B04 ne lit plus rien sans que les tests le voient)."""
    import urllib.request
    vus = {}

    def faux_do_open(self, classe, req, **kw):
        vus.update(classe=classe, **kw)
        return "réponse"

    monkeypatch.setattr(contenu._HTTPSVerifie, "do_open", faux_do_open)
    assert contenu._HTTPSVerifie().https_open(urllib.request.Request("https://exemple-fictif.fr/")) == "réponse"
    assert vus["classe"] is contenu._ConnexionVerifiee
