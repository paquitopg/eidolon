"""Tests : indice B05 (ressemblance visuelle). Logos et en-têtes synthétiques dessinés ici, domaines fictifs.

Aucun logo réel, aucune page ouverte, aucun appel à Mistral : la capture et l'OCR sont remplacés.
"""
import io
import json
import random

import numpy as np
import pytest

pytest.importorskip("PIL", reason="Pillow absent : pip install -e \".[visuel]\"")
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from eidolon.contract import Candidate, Observation, Provenance  # noqa: E402
from eidolon.indices import visuel  # noqa: E402

MAINTENANT = "2026-12-03T10:00:00Z"
FICTIF = Provenance(nature="fictif", note="test")


def cand(rd, hotes=None):
    hotes = hotes or [rd]
    return Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=hotes,
                     observations=[Observation(source="certstream", observe_le="2026-12-03T09:00:00Z",
                                               precision_date="seconde", nom_hote=h, ref_brute="test")
                                   for h in hotes],
                     provenance=FICTIF)


def logo(texte: str, graine: int, taille=(360, 120)) -> Image.Image:
    """Logo fictif : formes géométriques tirées au hasard et un nom."""
    rnd = random.Random(graine)
    im = Image.new("RGB", taille, "white")
    d = ImageDraw.Draw(im)
    for _ in range(14):
        x, y = rnd.randrange(0, 110), rnd.randrange(0, taille[1] - 20)
        r = rnd.randrange(6, 22)
        couleur = tuple(rnd.randrange(0, 200) for _ in range(3))
        if rnd.random() < 0.5:
            d.ellipse([x, y, x + r, y + r], fill=couleur)
        else:
            d.polygon([(x, y), (x + r, y + rnd.randrange(3, r)), (x + rnd.randrange(0, r), y + r)], fill=couleur)
    d.text((120, 35), texte, fill=(20, 20, 60), font=ImageFont.load_default(size=34))
    return im


def octets(im: Image.Image, fmt="PNG", **kw) -> bytes:
    b = io.BytesIO()
    im.save(b, format=fmt, **kw)
    return b.getvalue()


def en_tete(avec: Image.Image | None, echelle=0.7, x=60, flou=False) -> np.ndarray:
    """Bandeau d'en-tête 1366×200 avec menu, et le logo collé réduit (ou rien)."""
    im = Image.new("RGB", (1366, 200), (245, 245, 245))
    d = ImageDraw.Draw(im)
    for i, mot in enumerate(["Accueil", "Politique", "Monde", "Économie", "Culture"]):
        d.text((700 + i * 120, 90), mot, fill="black", font=ImageFont.load_default(size=18))
    if avec is not None:
        petit = avec.resize((int(avec.width * echelle), int(avec.height * echelle)), Image.Resampling.LANCZOS)
        if flou:
            petit = petit.filter(ImageFilter.GaussianBlur(0.6))
        im.paste(petit, (x, 40))
    return np.asarray(im)


GAZETTE = logo("Gazette Fictive", 1)
COURRIER = logo("Courrier Imaginaire", 2)


class FauxEncodeur:
    """Encodeur de test, sans les poids : une image proche (pHash) d'un logo connu reçoit un vecteur dont le
    cosinus avec celui de ce logo vaut `similarite` ; une autre image reçoit un vecteur orthogonal à tous."""
    nom = "faux"

    def __init__(self, connus: dict[str, Image.Image], similarite: float = 1.0):
        self.connus = [(visuel.phash(visuel.vers_gris(im)), i) for i, im in enumerate(connus.values())]
        self.n, self.s = len(self.connus), similarite

    def encoder(self, images):
        sortie = np.zeros((len(images), self.n + 2), dtype=np.float32)
        for k, im in enumerate(images):
            h = visuel.phash(visuel.vers_gris(im))
            d, i = min((visuel.hamming(h, hc), i) for hc, i in self.connus)
            if d <= 12:
                sortie[k, i], sortie[k, self.n] = self.s, np.sqrt(1 - self.s ** 2)
            else:
                sortie[k, self.n + 1] = 1.0
        return sortie


FAUX = FauxEncodeur({"g": GAZETTE, "c": COURRIER})


def faux_a(similarite):
    """Même base que FAUX : une zone du logo connu a cette similarité avec la banque encodée par FAUX."""
    return FauxEncodeur({"g": GAZETTE, "c": COURRIER}, similarite)


def banque_avec(encodeur):
    return [visuel.logo_ref("gazette-fictive.fr", "Gazette Fictive", GAZETTE, "gazette-fictive.fr/logo.png",
                            encodeur=encodeur),
            visuel.logo_ref("courrier-imaginaire.fr", "Courrier Imaginaire", COURRIER,
                            "courrier-imaginaire.fr/logo.png", encodeur=encodeur)]


class StyleEncodeur:
    """Modèle qui ne lit pas : toute zone ressemble à la Gazette (similarité s), comme LE FIGARO et BLOCKCHAIN."""
    nom = "style"

    def __init__(self, s):
        self.s = s

    def encoder(self, images):
        v = np.zeros((len(images), 4), dtype=np.float32)
        v[:, 0], v[:, 2] = self.s, np.sqrt(1 - self.s ** 2)
        return v


MEME_STYLE = logo("Memorial Fictif", 7)      # autre logo-mot : pHash différent de la Gazette


@pytest.fixture(scope="module")
def banque():
    return banque_avec(FAUX)


def zone(im=GAZETTE):
    return np.asarray(im.resize((252, 84)))


def evaluer(banque, capture, rd="copie-fictive.xyz", ocr=None, cibles=None, encodeur=FAUX):
    ctx = visuel.Contexte(banque=banque, encodeur=encodeur, ocr=ocr, capturer=lambda h: capture)
    contexte = {"calcule_le": MAINTENANT, "visuel": ctx}
    if cibles:
        contexte["cibles"] = {f"cand:{rd}": cibles}
    (e,) = visuel.evaluer_lot([cand(rd)], contexte)
    assert e.erreurs() == [], e.erreurs()
    return e


# ------------------------------------------------------------ briques

def test_phash_resiste_a_la_recompression_et_distingue_deux_logos():
    g = visuel.phash(visuel.vers_gris(GAZETTE))
    jpeg = visuel.phash(visuel.vers_gris(octets(GAZETTE.resize((180, 60)), "JPEG", quality=60)))
    autre = visuel.phash(visuel.vers_gris(COURRIER))
    assert visuel.hamming(g, jpeg) <= visuel.PHASH_MAX
    assert visuel.hamming(g, autre) > visuel.PHASH_MAX


def test_vers_gris_lit_un_ico_et_la_transparence():
    ico = octets(GAZETTE.resize((64, 64)), "ICO", sizes=[(16, 16), (64, 64)])
    assert visuel.vers_gris(ico).shape == (64, 64)
    transparent = np.zeros((10, 10, 4), dtype=np.uint8)
    assert visuel.vers_gris(transparent).min() == 255          # posé sur du blanc


def test_force_selon_la_similarite():
    assert visuel._force(visuel.SEUIL_SIAMOIS) == "faible"
    assert visuel._force(visuel.FORCE_MOYENNE) == "moyenne"
    assert visuel._force(visuel.FORCE_FORTE) == "forte"


# ------------------------------------------------------------ l'indice

@pytest.mark.parametrize("similarite, force", [(1.0, "forte"), (0.92, "moyenne"), (0.88, "faible")])
def test_valeur_egale_la_similarite_siamoise(banque, similarite, force):
    capture = visuel.Capture(url="https://copie-fictive.xyz/", en_tete=en_tete(GAZETTE), logos=[zone()])
    e = evaluer(banque, capture, encodeur=faux_a(similarite))
    assert (e.statut, e.cible, e.force) == ("calculé", "dom:gazette-fictive.fr", force)
    assert e.valeur == pytest.approx(similarite, abs=1e-3) == e.details["siamois"]["similarite"]
    assert "Gazette Fictive" in e.explication and "modèle siamois" in e.explication


def test_les_confirmations_ne_changent_pas_la_valeur(banque):
    """Copie exacte du fichier (pHash) ou nom lu dans le logo : donnés à l'analyste, valeur inchangée.
    Une copie exacte n'est pas envoyée à l'OCR : rien à vérifier."""
    copie = visuel.Capture(url="https://copie-fictive.xyz/", en_tete=en_tete(GAZETTE), logos=[zone()])
    e = evaluer(banque, copie, encodeur=faux_a(0.92))
    assert (e.valeur, e.force) == (pytest.approx(0.92, abs=1e-3), "moyenne")
    assert set(e.details["confirmations"]) == {"logo"} and "image de logo identique" in e.explication
    style = visuel.Capture(url="https://copie-fictive.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    e = evaluer(banque, style, encodeur=StyleEncodeur(0.92), ocr=FauxOcr("GAZETTE FICTIVE"))
    assert (e.valeur, e.force) == (pytest.approx(0.92, abs=1e-3), "moyenne")
    assert set(e.details["confirmations"]) == {"nom"} and "lu dans le logo" in e.explication


def test_favicon_plus_strict_que_les_logos():
    """Distance 6/64 : confirmation pour une zone de logo, pas pour un favicon (essai sg.fr : faux positif à 8)."""
    image = np.asarray(GAZETTE.resize((64, 64)))
    h = visuel.phash(visuel.vers_gris(image))
    ref = visuel.LogoRef("gazette-fictive.fr", "Gazette Fictive", "g.png", False, h ^ 0b111111)
    assert visuel.PHASH_MAX_FAVICON < 6 <= visuel.PHASH_MAX
    ctx = visuel.Contexte(banque=[ref], encodeur=FAUX)
    par_favicon = visuel.comparer(visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None),
                                                 favicon=octets(GAZETTE.resize((64, 64)))), ctx, cand("x.xyz"))
    par_zone = visuel.comparer(visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[image]),
                               ctx, cand("x.xyz"))
    assert par_favicon["confirmations"] == {}
    assert par_zone["confirmations"]["gazette-fictive.fr"]["logo"]["distance"] == 6


def test_favicon_et_logo_illisibles_ignores(banque, tmp_path):
    """Essai humanite.fr : favicon illisible (SVG ou page HTML) ; il est ignoré au lieu de faire planter l'indice."""
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone()], favicon=b"<html>404</html>")
    assert evaluer(banque, capture).statut == "calculé"
    (tmp_path / "gazette-fictive.fr").mkdir()
    (tmp_path / "gazette-fictive.fr" / "logo.png").write_bytes(octets(GAZETTE))
    (tmp_path / "gazette-fictive.fr" / "casse.png").write_bytes(b"pas une image")
    assert [r.fichier for r in visuel.charger_banque(tmp_path, noms={}, cache=False)] == ["gazette-fictive.fr/logo.png"]


def test_livraison_a09(tmp_path):
    """Format du référentiel visuel A09 : nom de l'entité, SVG ignorés, logo de groupe légitime pour tout le groupe."""
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    paquet = tmp_path / "logo-ref-0.2.0_test" / "public"
    (paquet / "images").mkdir(parents=True)
    (paquet / "images" / "g.png").write_bytes(octets(GAZETTE))
    (paquet / "images" / "g.svg").write_bytes(b"<svg/>")
    (paquet / "images" / "c.png").write_bytes(octets(COURRIER))
    lignes = [
        dict(entity_id="e1", entity_name="Gazette Fictive", official_domain="gazette-fictive.fr", file="images/g.png",
             mime="image/png", image_type="wordmark", sha256="a", attribution_level="entity", shared_group_domains=None),
        dict(entity_id="e1", entity_name="Gazette Fictive", official_domain="gazette-fictive.fr", file="images/g.svg",
             mime="image/svg+xml", image_type="logo", sha256="b", attribution_level="entity", shared_group_domains=None),
        dict(entity_id="e2", entity_name="Courrier Imaginaire", official_domain="courrier-imaginaire.fr",
             file="images/c.png", mime="image/png", image_type="logo", sha256="c", attribution_level="group",
             shared_group_domains=json.dumps(["courrier-imaginaire.fr", "courrier-du-soir.fr"])),
    ]
    pd.DataFrame(lignes).to_parquet(paquet / "logos.parquet")
    (paquet / "domain_map.json").write_text(json.dumps({"e1": ["gazette-fictive.fr"], "e2": ["courrier-imaginaire.fr"]}))
    (paquet / "shared_groups.json").write_text("{}")
    b = visuel.charger_banque(tmp_path, noms={}, encodeur=FAUX)
    assert [(r.domaine, r.nom, r.legitimes) for r in b] == [
        ("gazette-fictive.fr", "Gazette Fictive", ()),
        ("courrier-imaginaire.fr", "Courrier Imaginaire", ("courrier-du-soir.fr",))]
    capture = visuel.Capture(url="https://courrier-du-soir.fr/", en_tete=en_tete(None), logos=[zone(COURRIER)])
    assert evaluer(b, capture, rd="courrier-du-soir.fr").details["refs_comparees"] == 1   # son logo de groupe exclu
    assert evaluer(b, capture, rd="copie-fictive.xyz").cible == "dom:courrier-imaginaire.fr"


def test_en_tete_sans_logo_absent(banque):
    e = evaluer(banque, visuel.Capture(url="https://sans-logo.xyz/", en_tete=en_tete(None)), rd="sans-logo.xyz")
    assert (e.statut, e.force, e.valeur) == ("absent", "aucune", 0.0)
    assert e.details["refs_comparees"] == 2


def test_le_site_legitime_ne_s_imite_pas_lui_meme(banque):
    e = evaluer(banque, visuel.Capture(url="https://gazette-fictive.fr/", en_tete=en_tete(GAZETTE), logos=[zone()]),
                rd="gazette-fictive.fr")
    assert e.statut == "absent" and e.details["refs_comparees"] == 1


def test_cibles_de_b01_restreignent_la_comparaison(banque):
    e = evaluer(banque, visuel.Capture(url="https://x.xyz/", en_tete=en_tete(GAZETTE), logos=[zone()]),
                cibles={"courrier-imaginaire.fr"})
    assert e.statut == "absent" and e.details["refs_comparees"] == 1


class FauxOcr:
    def __init__(self, texte):
        self.texte, self.appels = texte, 0

    def lire(self, png):
        self.appels += 1
        assert png.startswith(b"\x89PNG")
        return self.texte


def test_ocr_appele_seulement_quand_il_change_le_resultat(banque):
    """Pas de zone au-dessus du seuil : aucune image envoyée à l'OCR."""
    ocr = FauxOcr("COURRIER IMAGINAIRE")
    autre = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None),   # un autre logo (un aplat n'est plus comparé)
                           logos=[zone(logo("Autre Titre", 9))])
    assert evaluer(banque, autre, ocr=ocr).statut == "absent" and ocr.appels == 0


def test_banque_vide_non_calcule():
    ctx = visuel.Contexte(banque=[], capturer=lambda h: pytest.fail("ne doit rien capturer"))
    (e,) = visuel.evaluer_lot([cand("x.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert (e.statut, e.raison) == ("non_calculé", "entrée_manquante") and "logos" in e.explication
    (e,) = visuel.evaluer_lot([cand("x.xyz")], {"calcule_le": MAINTENANT})
    assert e.statut == "non_calculé" and e.erreurs() == []


def test_sans_modele_siamois_non_calcule(banque):
    ctx = visuel.Contexte(banque=banque, encodeur=None, capturer=lambda h: pytest.fail("ne doit rien capturer"))
    (e,) = visuel.evaluer_lot([cand("x.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert e.statut == "non_calculé" and "--telecharger-poids" in e.explication and e.erreurs() == []


def test_capture_impossible_et_joker_non_calcule(banque):
    def capturer(h):
        raise visuel.CaptureImpossible("https://x.xyz/ : HTTP 503")
    ctx = visuel.Contexte(banque=banque, encodeur=FAUX, capturer=capturer)
    ev = visuel.evaluer_lot([cand("x.xyz", ["x.xyz", "*.x.xyz"])], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert [e.statut for e in ev] == ["non_calculé", "non_calculé"]
    assert "503" in ev[0].explication and "joker" in ev[1].explication
    assert all(e.erreurs() == [] for e in ev)


def test_charger_banque_depuis_un_dossier(tmp_path):
    (tmp_path / "gazette-fictive.fr").mkdir()
    (tmp_path / "gazette-fictive.fr" / "logo.png").write_bytes(octets(GAZETTE))
    (tmp_path / "gazette-fictive.fr" / "favicon.ico").write_bytes(octets(GAZETTE.resize((32, 32)), "ICO"))
    (tmp_path / "noms.csv").write_text("domaine,nom\ngazette-fictive.fr,Gazette Fictive\n", encoding="utf-8")
    b = visuel.charger_banque(tmp_path, noms={})
    assert [(r.fichier, r.favicon, r.nom) for r in b] == [
        ("gazette-fictive.fr/favicon.ico", True, "Gazette Fictive"),
        ("gazette-fictive.fr/logo.png", False, "Gazette Fictive")]
    assert b[0].vecteur is None and b[1].vecteur is None     # sans modèle siamois : pHash seulement
    assert visuel.charger_banque(tmp_path / "absent") == []


class EncodeurCompte:
    """Compte les images encodées, pour vérifier le cache de la banque."""
    nom = "compteur-test"

    def __init__(self):
        self.encodees = 0

    def encoder(self, images):
        self.encodees += len(images)
        return np.ones((len(images), 2048), dtype=np.float32) / np.sqrt(2048)


def test_cache_de_la_banque(tmp_path):
    for nom, im in (("gazette-fictive.fr", GAZETTE), ("courrier-imaginaire.fr", COURRIER)):
        (tmp_path / nom).mkdir()
        (tmp_path / nom / "logo.png").write_bytes(octets(im))
    enc = EncodeurCompte()
    premiere = visuel.charger_banque(tmp_path, noms={}, encodeur=enc)
    assert enc.encodees == 2 and visuel.fichier_cache(tmp_path, enc).exists()
    seconde = visuel.charger_banque(tmp_path, noms={}, encodeur=enc)
    assert enc.encodees == 2                                    # tout vient du cache
    assert [(r.fichier, r.phash) for r in seconde] == [(r.fichier, r.phash) for r in premiere]
    assert all(np.allclose(a.vecteur, b.vecteur) for a, b in zip(premiere, seconde))
    (tmp_path / "gazette-fictive.fr" / "logo.png").write_bytes(octets(COURRIER))   # un logo change
    visuel.charger_banque(tmp_path, noms={}, encodeur=enc)
    assert enc.encodees == 3                                    # seul lui est recalculé
    (tmp_path / "courrier-imaginaire.fr" / "variante.png").write_bytes(octets(GAZETTE))   # un logo s'ajoute
    assert len(visuel.charger_banque(tmp_path, noms={}, encodeur=enc)) == 3 and enc.encodees == 4


# ------------------------------------------------------------ modèle siamois (approche Phishpedia)

def test_preparer_siamois_comme_phishpedia():
    x = visuel.preparer_siamois(np.asarray(GAZETTE))          # 360×120 : marges blanches haut et bas
    assert x.shape == (3, 128, 128) and x.dtype == np.float32
    assert x.min() >= -1 and x.max() <= 1
    assert np.allclose(x[:, :20, :], 1.0)                      # marge blanche (255 → 1)


def test_siamois_reconnait_la_zone_de_logo(banque):
    z = np.asarray(GAZETTE.resize((200, 67)))
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[np.asarray(Image.new("RGB", (80, 40), "red")), z])
    ctx = visuel.Contexte(banque=banque, encodeur=FAUX, capturer=lambda h: capture)
    (e,) = visuel.evaluer_lot([cand("x.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert e.erreurs() == []
    assert (e.statut, e.cible) == ("calculé", "dom:gazette-fictive.fr")
    s = e.details["siamois"]
    assert s["zone"] == 1 and s["similarite"] >= visuel.SEUIL_SIAMOIS
    assert "modèle siamois" in e.explication
    assert e.details["meilleur_siamois"]["ecart_deuxieme"] > 0.5


def test_nom_correspond_au_texte_lu_dans_le_logo():
    """Ce que l'OCR lirait dans les logos des sites essayés le 3/12."""
    assert visuel.nom_correspond("Orange", "orange", "orange") is True
    assert visuel.nom_correspond("Free ISP", "free isp", "free") is True
    assert visuel.nom_correspond("Crédit Agricole S.A.", "credit agricole s.a", "CRÉDIT AGRICOLE") is True
    assert visuel.nom_correspond("Bouygues Telecom", "bouyguestelecom.fr", "BOUYGUES TELECOM") is True
    assert visuel.nom_correspond("Le Monde", "lemonde.fr", "Le Monde") is True
    assert visuel.nom_correspond("Blockchain", "blockchain", "LE FIGARO 200 ans") is False
    assert visuel.nom_correspond("Blockchain", "blockchain", "![img-0.jpeg](img-0.jpeg)") is None   # rien de lisible
    assert visuel.nom_correspond("Blockchain", "blockchain", "") is None


@pytest.mark.parametrize("lu, attendu", [
    ("MEMORIAL FICTIF", "écarté"),                    # l'OCR lit un autre nom dans le logo
    ("![img-0.jpeg](img-0.jpeg)", "gardé"),           # rien de lisible : on ne peut rien dire
    ("GAZETTE FICTIVE", "gardé"),
    (None, "gardé"),                                  # sans clé Mistral : pas de vérification
])
def test_un_logo_de_meme_style_qui_nomme_un_autre_media_est_ecarte(banque, lu, attendu):
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    ocr = None if lu is None else FauxOcr(lu)
    e = evaluer(banque, capture, encodeur=StyleEncodeur(0.93), ocr=ocr)
    if ocr is not None:
        assert ocr.appels == 1                          # une seule image envoyée : la zone contestée
    if attendu == "écarté":
        assert (e.statut, e.valeur) == ("absent", 0.0)
        ecart = e.details["ecartes_par_le_nom"]["gazette-fictive.fr"]
        assert ecart["similarite"] == pytest.approx(0.93, abs=1e-3) and ecart["lu_par_ocr"] == lu
    else:
        assert (e.statut, e.cible, e.valeur) == ("calculé", "dom:gazette-fictive.fr", pytest.approx(0.93, abs=1e-3))


def test_similarite_tres_elevee_sans_ocr(banque):
    """Au-dessus de ocr.sans_ocr_au_dessus (visuel.toml) : prise telle quelle, aucune image envoyée à l'OCR."""
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    ocr = FauxOcr("MEMORIAL FICTIF")
    e = evaluer(banque, capture, encodeur=StyleEncodeur(visuel.SANS_OCR_AU_DESSUS + 0.01), ocr=ocr)
    assert (e.statut, e.force) == ("calculé", "forte") and ocr.appels == 0


def test_config_lue_et_verifiee(tmp_path):
    cfg = visuel.charger_config()
    assert cfg["version"] == visuel.VERSION and visuel.SEUIL_SIAMOIS == cfg["siamois"]["seuil"]
    assert visuel.SEUIL_SIAMOIS <= visuel.FORCE_MOYENNE <= visuel.FORCE_FORTE
    texte = visuel.CONFIG.read_text(encoding="utf-8")
    for avant, apres, message in (("seuil = 0.87", "seuil = 0.97", "siamois"),
                                  ("sans_ocr_au_dessus = 0.95", "sans_ocr_au_dessus = 0.5", "sans_ocr_au_dessus"),
                                  ("logo_max = 8", "logo_max = 80", "phash")):
        assert avant in texte
        mauvais = tmp_path / "visuel.toml"
        mauvais.write_text(texte.replace(avant, apres), encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            visuel.charger_config(mauvais)


def test_une_copie_exacte_n_est_pas_ecartee_par_l_ocr(banque):
    """L'OCR peut mal lire un logo très stylisé : la copie exacte du fichier (pHash) garde la paire."""
    copie = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(GAZETTE)])
    ocr = FauxOcr("GAZFTTE F1CT1VE ???")
    assert evaluer(banque, copie, encodeur=StyleEncodeur(0.93), ocr=ocr).statut == "calculé"
    assert ocr.appels == 0


def test_fond_sombre():
    assert visuel.fond_sombre(255 - np.asarray(GAZETTE))            # blanc sur noir, comme lemonde.fr
    assert not visuel.fond_sombre(np.asarray(GAZETTE))              # fond blanc


def test_logo_en_negatif_reconnu(banque, monkeypatch):
    """Essai lemonde.fr : logo blanc sur fond noir, référence noire sur fond blanc (0,859 en positif, 0,971 en
    négatif). Une zone à fond sombre est aussi comparée en négatif ; une zone à fond clair, non."""
    negatif = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[255 - zone()])
    e = evaluer(banque, negatif)
    assert (e.statut, e.cible) == ("calculé", "dom:gazette-fictive.fr")
    assert e.details["siamois"]["negatif"] is True and "en négatif" in e.explication
    encodees = []

    class Compteur:
        nom = "compteur"

        def encoder(self, images):
            encodees.extend(images)
            return FAUX.encoder(images)
    ctx = visuel.Contexte(banque=banque, encodeur=Compteur())
    visuel.comparer(visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone()]), ctx, cand("x.xyz"))
    assert len(encodees) == 1                                        # fond clair : pas de négatif
    monkeypatch.setattr(visuel, "NEGATIF_FOND_SOMBRE", False)        # réglage visuel.toml
    assert evaluer(banque, negatif).statut == "absent"


def test_siamois_sous_le_seuil_ne_compte_pas(banque):
    autre = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None),   # un autre logo (un aplat n'est plus comparé)
                           logos=[zone(logo("Autre Titre", 9))])
    e = evaluer(banque, autre)
    assert (e.statut, e.valeur) == ("absent", 0.0)
    assert e.details["meilleur_siamois"]["similarite"] < visuel.SEUIL_SIAMOIS
    proche = evaluer(banque, visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone()]),
                     encodeur=faux_a(0.86))
    assert proche.statut == "absent" and "0,86" in proche.explication


def test_telecharger_poids_refuse_une_mauvaise_empreinte(tmp_path, monkeypatch):
    monkeypatch.setattr(visuel.urllib.request, "urlopen", lambda req, timeout: io.BytesIO(b"pas des poids"))
    dest = tmp_path / "poids.pth.tar"
    with pytest.raises(ValueError, match="empreinte"):
        visuel.telecharger_poids(dest, url="https://exemple.invalid/poids", sha256="0" * 64)
    assert not dest.exists() and not list(tmp_path.iterdir())


poids = pytest.mark.skipif(not visuel.POIDS_SIAMOIS.exists(),
                           reason="poids absents : python -m eidolon.indices.visuel --telecharger-poids")


@pytest.fixture(scope="module")
def encodeur():
    pytest.importorskip("torch")
    if not visuel.POIDS_SIAMOIS.exists():
        pytest.skip("poids du modèle siamois absents")
    return visuel.EncodeurSiamois()


@poids
def test_vrai_modele_robuste_aux_retouches(encodeur):
    jpeg = Image.open(io.BytesIO(octets(GAZETTE.resize((180, 60)), "JPEG", quality=50)))
    v = encodeur.encoder([GAZETTE, jpeg, GAZETTE.filter(ImageFilter.GaussianBlur(1.2)),
                          Image.fromarray(en_tete(None)[80:120, 690:1300])])
    assert v.shape == (4, 2048) and np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5)
    assert v[1] @ v[0] >= 0.95 and v[2] @ v[0] >= 0.95       # réduit + JPEG, flou
    assert v[3] @ v[0] < 0.6                                   # une zone de menu n'est pas un logo


@poids
def test_vrai_modele_logo_en_negatif(encodeur):
    b = banque_avec(encodeur)
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[255 - zone()])
    e = evaluer(b, capture, encodeur=encodeur)
    assert (e.statut, e.cible) == ("calculé", "dom:gazette-fictive.fr") and e.details["siamois"]["negatif"] is True
    assert e.valeur >= 0.95


@poids
def test_vrai_modele_dans_l_indice(encodeur):
    b = banque_avec(encodeur)
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(GAZETTE),
                             logos=[np.asarray(GAZETTE.resize((252, 84)))])
    e = evaluer(b, capture, encodeur=encodeur)
    assert (e.statut, e.cible, e.force) == ("calculé", "dom:gazette-fictive.fr", "forte")
    assert e.valeur == e.details["siamois"]["similarite"] >= 0.95
    assert e.details["modele"].startswith("phishpedia-resnetv2-rgb:358040750456")


# ------------------------------------------------------------ capture réelle dans Chromium (page locale fictive)

PAGE_PIEGEE = """<!doctype html><html><body style="margin:0;font-family:sans-serif">
<div class="top-bar" style="height:140px;display:flex;align-items:center">
  <div class="site-logo" style="width:900px;padding-left:40px"><img src="logo.png" alt="Gazette Fictive" style="height:84px"></div>
  <nav>Accueil Politique Monde</nav>
</div>
<main><p>Article fictif.</p></main>
<div class="consent-backdrop" style="position:fixed;inset:0;background:rgba(255,255,255,.75);z-index:10"></div>
<div id="didomi-popup" style="position:fixed;bottom:20px;left:30%;width:500px;height:200px;background:#fff;z-index:11">
  <img src="logo.png" style="height:40px" alt="logo"> Nous utilisons des cookies.
</div>
</body></html>"""


@pytest.fixture(scope="module")
def navigateur():
    pytest.importorskip("playwright")
    try:
        with visuel.Navigateur(robots=False) as nav:
            yield nav
    except visuel.CaptureImpossible as exc:
        pytest.skip(str(exc))


def test_capture_masque_les_cookies_trouve_l_en_tete_et_serre_les_zones(navigateur, tmp_path):
    GAZETTE.save(tmp_path / "logo.png")
    (tmp_path / "index.html").write_text(PAGE_PIEGEE, encoding="utf-8")
    cap = navigateur.capturer_url((tmp_path / "index.html").as_uri())
    assert cap.voiles_masques >= 2                      # le voile et la fenêtre de cookies
    assert cap.source_en_tete == "ancetre_logo"         # pas de <header> : l'ancêtre large du logo
    assert cap.en_tete.shape[0] <= 2 * 140 + 2          # la barre du haut, pas 250 px de page
    assert len(cap.logos) == 1                          # le logo de la fenêtre de cookies a disparu
    h, w = cap.logos[0].shape[:2]
    assert abs(w / h - 3) < 0.2                         # l'image serrée (360×120), pas le conteneur de 900 px
    # plus de voile : même luminosité que le logo d'origine (242,5), loin de celle sous le voile (251,9)
    origine = np.asarray(GAZETTE.resize((w, h))).mean()
    assert abs(cap.logos[0].mean() - origine) < 3


PAGE_SHADOW = """<!doctype html><html><body style="margin:0">
<header id="o-header"><site-entete></site-entete></header>
<script>
customElements.define('site-entete', class extends HTMLElement {
  connectedCallback() {
    const r = this.attachShadow({mode: 'open'});
    r.innerHTML = '<div style="height:120px;display:flex;align-items:center;background:#000">'
      + '<a class="o-logo" href="/"><img src="logo.png" style="height:84px"></a>'
      + '<nav style="color:#fff">Offres Internet Mobile</nav></div>';
  }
});
</script></body></html>"""


def test_capture_traverse_le_shadow_dom(navigateur, tmp_path):
    """En-tête construit par un web component (comme orange.fr) : logo et texte sont dans un shadow DOM."""
    GAZETTE.save(tmp_path / "logo.png")
    (tmp_path / "index.html").write_text(PAGE_SHADOW, encoding="utf-8")
    cap = navigateur.capturer_url((tmp_path / "index.html").as_uri())
    assert cap.source_en_tete == "header" and len(cap.logos) == 1
    assert abs(cap.logos[0].shape[1] / cap.logos[0].shape[0] - 3) < 0.2


PAGE_ICONES = """<!doctype html><html><body style="margin:0">
<header style="height:120px;display:flex;align-items:center;gap:20px">
  <a href="/"><img src="logo.png" alt="Gazette Fictive" style="height:84px"></a>
  <nav class="main-menu"><img src="rond.png" class="nav-picto" style="width:48px;height:48px"></nav>
  <form role="search"><button><img src="rond.png" style="width:48px;height:48px"></button></form>
  <a href="https://www.facebook.com/gazette"><img src="rond.png" style="width:48px;height:48px"></a>
  <img src="rond.png" style="width:22px;height:22px">
</header></body></html>"""


def test_capture_ecarte_les_icones_d_interface(navigateur, tmp_path):
    """Essai lemonde.fr : la loupe de recherche ressemblait au logo de Luno (0,74). Petites icônes, boutons,
    réseaux sociaux et pictos de menu ne sont pas des zones de logo ; le vrai logo, lui, est gardé."""
    GAZETTE.save(tmp_path / "logo.png")
    rond = Image.new("RGB", (96, 96), (20, 40, 110))
    ImageDraw.Draw(rond).ellipse([20, 20, 76, 76], outline="white", width=10)
    rond.save(tmp_path / "rond.png")
    (tmp_path / "index.html").write_text(PAGE_ICONES, encoding="utf-8")
    cap = navigateur.capturer_url((tmp_path / "index.html").as_uri())
    assert len(cap.logos) == 1 and abs(cap.logos[0].shape[1] / cap.logos[0].shape[0] - 3) < 0.2
    assert cap.zones_ecartees == {"large": 0, "petite": 1, "icone": 3}


# ------------------------------------------------------------ OCR Mistral (sans réseau)

def test_requete_mistral_bien_formee():
    req = visuel.OcrMistral("cle-factice").requete(b"\x89PNGfaux")
    corps = json.loads(req.data)
    assert req.full_url == "https://api.mistral.ai/v1/ocr" and req.get_method() == "POST"
    assert req.get_header("Authorization") == "Bearer cle-factice"
    assert corps["model"] == "mistral-ocr-latest"
    assert corps["document"]["type"] == "image_url"
    assert corps["document"]["image_url"].startswith("data:image/png;base64,")


def test_reponse_mistral_lue(monkeypatch):
    class Reponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    corps = {"pages": [{"index": 0, "markdown": "# Gazette Fictive ![img-0.jpeg](img-0.jpeg)"}]}
    monkeypatch.setattr(visuel.urllib.request, "urlopen",
                        lambda req, timeout, context=None: Reponse(json.dumps(corps).encode()))
    assert visuel.OcrMistral("k").lire(b"png").strip() == "# Gazette Fictive"


def test_cle_mistral_env_puis_fichier(tmp_path, monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    env = tmp_path / ".env"
    assert visuel.cle_mistral(env) is None
    env.write_text("AUTRE=1\nMISTRAL_API_KEY='abc'\n", encoding="utf-8")
    assert visuel.cle_mistral(env) == "abc"
    monkeypatch.setenv("MISTRAL_API_KEY", "xyz")
    assert visuel.cle_mistral(env) == "xyz"


# ------------------------------------------------------------ adresses non publiques et pannes de l'OCR

class FausseRoute:
    def __init__(self, url, type_="document"):
        self.request = type("R", (), {"url": url, "resource_type": type_})()
        self.fait = None

    def abort(self, code=None):
        self.fait = ("abort", code)

    def continue_(self):
        self.fait = ("continue", None)

    def fetch(self, **kw):
        assert kw["max_redirects"] == 0          # chaque redirection doit repasser par la route
        return "réponse"

    def fulfill(self, response):
        self.fait = ("fulfill", response)


@pytest.mark.parametrize("url, type_, attendu", [
    ("http://127.0.0.1/", "document", "abort"),
    ("http://10.0.0.5/logo.png", "image", "abort"),
    ("http://169.254.169.254/latest/meta-data/", "fetch", "abort"),
    ("http://[::1]/", "document", "abort"),
    ("file:///etc/passwd", "image", "abort"),
    ("http://93.184.216.34/", "document", "fulfill"),    # adresse publique : téléchargée sans suivre la redirection
    ("http://93.184.216.34/app.js", "script", "continue"),
])
def test_requetes_vers_une_adresse_non_publique_refusees(url, type_, attendu):
    route = FausseRoute(url, type_)
    visuel.filtrer_requete(route)
    assert route.fait[0] == attendu


def test_capture_d_un_domaine_qui_pointe_vers_le_reseau_interne():
    nav = visuel.Navigateur()
    with pytest.raises(visuel.CaptureImpossible, match="non publique"):
        nav.capturer_url("http://127.0.0.1/")              # refusé avant robots.txt et avant le navigateur


class OcrEnPanne:
    def lire(self, png):
        raise TimeoutError("Mistral ne répond pas")


def test_une_panne_de_l_ocr_garde_la_paire_sans_arreter_le_lot(banque):
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    e = evaluer(banque, capture, encodeur=StyleEncodeur(0.93), ocr=OcrEnPanne())
    assert (e.statut, e.cible) == ("calculé", "dom:gazette-fictive.fr")   # comme sans OCR
    assert e.details["erreurs_ocr"] == {0: "TimeoutError"}


def test_requete_vertex_bien_formee():
    appels = []
    ocr = visuel.OcrMistralVertex("projet-fictif", jeton=lambda: appels.append(1) or "jeton-factice")
    req = ocr.requete(b"\x89PNGfaux")
    ocr.requete(b"\x89PNGfaux")
    assert req.full_url == ("https://europe-west4-aiplatform.googleapis.com/v1/projects/projet-fictif/locations/"
                            "europe-west4/publishers/mistralai/models/mistral-ocr-2505:rawPredict")
    assert req.get_header("Authorization") == "Bearer jeton-factice"
    assert json.loads(req.data)["model"] == "mistral-ocr-2505"
    assert len(appels) == 1                                   # jeton gardé, pas redemandé à chaque image


def test_requete_openrouter_bien_formee():
    req = visuel.OcrOpenRouter("cle-factice").requete(b"\x89PNGfaux")
    corps = json.loads(req.data)
    assert req.full_url == "https://openrouter.ai/api/v1/chat/completions"
    assert req.get_header("Authorization") == "Bearer cle-factice"
    assert corps["model"] == visuel.MODELE_OPENROUTER and corps["temperature"] == 0
    assert corps["provider"] == {"data_collection": "deny"}
    image = corps["messages"][0]["content"][1]
    assert image["type"] == "image_url" and image["image_url"]["url"].startswith("data:image/png;base64,")


def test_reponse_openrouter_lue(monkeypatch):
    class Reponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    corps = {"choices": [{"message": {"role": "assistant", "content": " GAZETTE FICTIVE \n"}}]}
    monkeypatch.setattr(visuel.urllib.request, "urlopen",
                        lambda req, timeout, context=None: Reponse(json.dumps(corps).encode()))
    assert visuel.OcrOpenRouter("k").lire(b"png") == "GAZETTE FICTIVE"


def test_ocr_depuis_env(tmp_path, monkeypatch):
    for v in ("MISTRAL_API_KEY", "VERTEX_PROJET", "VERTEX_REGION", "VERTEX_COMPTE", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    env = tmp_path / ".env"
    assert visuel.ocr_depuis_env(env) is None
    env.write_text("MISTRAL_API_KEY=abc\n", encoding="utf-8")
    assert type(visuel.ocr_depuis_env(env)) is visuel.OcrMistral
    env.write_text("MISTRAL_API_KEY=abc\nVERTEX_PROJET=projet-fictif\nVERTEX_REGION=us-central1\n", encoding="utf-8")
    ocr = visuel.ocr_depuis_env(env)
    assert isinstance(ocr, visuel.OcrMistralVertex) and "us-central1" in ocr.url
    env.write_text("VERTEX_PROJET=projet-fictif\nOPENROUTER_API_KEY=sk-or-factice\n", encoding="utf-8")
    assert isinstance(visuel.ocr_depuis_env(env), visuel.OcrOpenRouter)


# ------------------------------------------------------------ juge en cas de doute (zone et logo de référence)

class FauxJuge:
    modele = "faux-juge"

    def __init__(self, lien, raison="raison factice", erreur=None):
        self.lien, self.raison, self.erreur, self.appels = lien, raison, erreur, []

    def juger(self, zone_png, ref_png, nom):
        self.appels.append(nom)
        assert zone_png.startswith(b"\x89PNG") and ref_png.startswith(b"\x89PNG")
        if self.erreur:
            raise self.erreur
        return {"lien": self.lien, "raison": self.raison}


@pytest.fixture
def dossier_banque(tmp_path):
    for domaine, image in [("gazette-fictive.fr", GAZETTE), ("courrier-imaginaire.fr", COURRIER)]:
        (tmp_path / domaine).mkdir()
        image.save(tmp_path / domaine / "logo.png")
    return tmp_path


def evaluer_avec_juge(banque, dossier, juge, s, ocr=None):
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    ctx = visuel.Contexte(banque=banque, encodeur=StyleEncodeur(s), ocr=ocr, capturer=lambda h: capture,
                          juge=juge, dossier=dossier)
    (e,) = visuel.evaluer_lot([cand("copie-fictive.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert e.erreurs() == [], e.erreurs()
    return e


@pytest.mark.parametrize("lien, statut", [("aucun_rapport", "absent"), ("identique", "calculé"),
                                           ("imitation", "calculé"), (None, "calculé")])
def test_juge_ecarte_seulement_sans_rapport(banque, dossier_banque, lien, statut, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", False)          # mode non strict (b05 ≤ 0.12.0)
    juge = FauxJuge(lien)
    e = evaluer_avec_juge(banque, dossier_banque, juge, 0.91)
    assert e.statut == statut and juge.appels == ["Gazette Fictive"]
    if statut == "calculé":
        assert e.valeur == 0.91                                  # la valeur reste la similarité siamoise
    if lien == "aucun_rapport":
        assert e.details["ecartes_par_le_nom"]["gazette-fictive.fr"]["avis_juge"] == "raison factice"
    if lien in ("identique", "imitation"):
        assert e.details["confirmations"]["juge"]["lien"] == lien
        assert ("logo identique" if lien == "identique" else "imitation du logo") in e.explication


@pytest.mark.parametrize("s", [0.80, 0.96])
def test_juge_pas_appele_hors_du_doute(banque, dossier_banque, s, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", False)          # mode non strict : pas d'appel au-dessus de 0,95
    juge = FauxJuge("aucun_rapport")
    evaluer_avec_juge(banque, dossier_banque, juge, s)
    assert juge.appels == []


def test_juge_prioritaire_sur_l_ocr(banque, dossier_banque):
    ocr = FauxOcr("MEMORIAL FICTIF")                          # l'OCR écarterait la paire
    e = evaluer_avec_juge(banque, dossier_banque, FauxJuge("identique"), 0.91, ocr=ocr)
    assert e.statut == "calculé" and ocr.appels == 0


def test_une_panne_du_juge_garde_la_paire(banque, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", False)          # mode non strict
    e = evaluer_avec_juge(banque, dossier_banque, FauxJuge(None, erreur=TimeoutError("lent")), 0.91)
    assert e.statut == "calculé"
    assert e.details["avis_juge"][0]["erreur"] == "TimeoutError"


@pytest.mark.parametrize("texte, lien", [
    ('{"lien": "identique", "raison": "même logo"}', "identique"),
    ('{"lien": "imitation", "raison": "un zéro à la place du O"}', "imitation"),
    ('```json\n{"lien": "aucun_rapport", "raison": "autre marque"}\n```', "aucun_rapport"),
    ('{"lien": "incertain", "raison": "flou"}', None),
    (None, None),                                             # limite de jetons atteinte pendant la réflexion
    ("pas du JSON", None),
])
def test_reponse_du_juge_lue(texte, lien):
    assert visuel.JugeLogo.lire_reponse(texte)["lien"] == lien


def test_requete_du_juge_bien_formee():
    req = visuel.JugeLogo("https://passerelle.example/", "cle-factice").requete(b"\x89PNGa", b"\x89PNGb", "Le Figaro")
    corps = json.loads(req.data)
    assert req.full_url == "https://passerelle.example/v1/chat/completions"
    assert req.get_header("User-agent") == visuel.AGENT_API             # la passerelle refuse « Python-urllib »
    assert corps["model"] == visuel.MODELE_JUGE and corps["temperature"] == 0
    contenu = corps["messages"][0]["content"]
    assert "Le Figaro" in contenu[0]["text"] and [c["type"] for c in contenu] == ["text", "image_url", "image_url"]


def test_juge_depuis_env(tmp_path, monkeypatch):
    for v in ("LLM_SANDBOX_URL", "LLM_SANDBOX_KEY"):
        monkeypatch.delenv(v, raising=False)
    env = tmp_path / ".env"
    env.write_text("LLM_SANDBOX_KEY=sk-factice\n", encoding="utf-8")
    assert visuel.juge_depuis_env(env) is None                          # pas d'adresse
    env.write_text("LLM_SANDBOX_KEY=sk-factice\nLLM_SANDBOX_URL=https://passerelle.example\n", encoding="utf-8")
    assert visuel.juge_depuis_env(env).url == "https://passerelle.example/v1/chat/completions"


class DeuxStyles:
    """Toute zone ressemble à la Gazette (a) et au Courrier (b) : deux marques dans la zone de doute."""
    nom = "deux-styles"

    def __init__(self, a, b):
        self.a, self.b = a, b

    def encoder(self, images):
        v = np.zeros((len(images), 4), dtype=np.float32)
        v[:, 0], v[:, 1], v[:, 2] = self.a, self.b, np.sqrt(1 - self.a ** 2 - self.b ** 2)
        return v


class JugeParMarque(FauxJuge):
    def __init__(self, liens):
        super().__init__(None)
        self.liens = liens

    def juger(self, zone_png, ref_png, nom):
        self.appels.append(nom)
        return {"lien": self.liens[nom], "raison": f"avis sur {nom}"}


def evaluer_deux(banque, dossier, juge, a=0.62, b=0.61):
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[zone(MEME_STYLE)])
    ctx = visuel.Contexte(banque=banque, encodeur=DeuxStyles(a, b), capturer=lambda h: capture,
                          juge=juge, dossier=dossier)
    (e,) = visuel.evaluer_lot([cand("copie-fictive.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert e.erreurs() == [], e.erreurs()
    return e


@pytest.fixture
def banque_doute(dossier_banque):
    # vecteurs unitaires : Gazette sur l'axe 0, Courrier sur l'axe 1 (similarités = a et b)
    refs = banque_avec(None)
    refs[0].vecteur, refs[1].vecteur = np.eye(4, dtype=np.float32)[0], np.eye(4, dtype=np.float32)[1]
    return refs


def test_seule_la_paire_en_tete_est_verifiee(banque_doute, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "SEUIL_SIAMOIS", 0.5)          # 0,62 et 0,61 : toutes deux dans la zone de doute
    juge = JugeParMarque({"Gazette Fictive": "imitation", "Courrier Imaginaire": "aucun_rapport"})
    e = evaluer_deux(banque_doute, dossier_banque, juge)
    assert juge.appels == ["Gazette Fictive"]                  # le Courrier, plus bas, n'est pas envoyé au juge
    assert e.cible == "dom:gazette-fictive.fr" and e.details["confirmations"]["juge"]["lien"] == "imitation"


def test_paire_en_tete_sans_rapport_on_passe_a_la_suivante(banque_doute, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "SEUIL_SIAMOIS", 0.5)
    juge = JugeParMarque({"Gazette Fictive": "aucun_rapport", "Courrier Imaginaire": "identique"})
    e = evaluer_deux(banque_doute, dossier_banque, juge)
    assert juge.appels == ["Gazette Fictive", "Courrier Imaginaire"]
    assert e.cible == "dom:courrier-imaginaire.fr" and e.valeur == 0.61
    assert "gazette-fictive.fr" in e.details["ecartes_par_le_nom"]


def test_verifications_plafonnees(banque_doute, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", False)          # mode non strict
    monkeypatch.setattr(visuel, "SEUIL_SIAMOIS", 0.5)
    monkeypatch.setattr(visuel, "VERIFICATIONS_MAX", 1)
    juge = JugeParMarque({"Gazette Fictive": "aucun_rapport", "Courrier Imaginaire": "aucun_rapport"})
    e = evaluer_deux(banque_doute, dossier_banque, juge)
    assert juge.appels == ["Gazette Fictive"]                  # au-delà du plafond : gardée sans vérification
    assert e.cible == "dom:courrier-imaginaire.fr"


def test_logo_blanc_sur_fond_transparent_pose_sur_du_noir():
    """lyonmag.com (A09) : logo blanc sur fond transparent. Posé sur du blanc, c'était une page blanche (b05-0.11.0)."""
    im = Image.new("RGBA", (200, 40), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 5), "LYON FICTIF", fill=(255, 255, 255, 255), font=ImageFont.load_default(size=26))
    rgb = visuel.vers_rgb(octets(im))
    assert not visuel.uniforme(rgb) and rgb.min() == 0 and rgb.max() == 255


def test_aplat_jamais_compare():
    """Essai réel du 1/12 : une zone vide ressemblait à 1,00 à toutes les références vides (41 marques), et une alerte
    était levée. Une référence uniforme est refusée ; une zone ou un favicon uniformes ne sont jamais comparés."""
    with pytest.raises(ValueError, match="uniforme"):
        visuel.logo_ref("vide-fictif.fr", "Vide", Image.new("RGB", (120, 40), "white"), encodeur=FAUX)
    blanc = np.asarray(Image.new("RGB", (120, 40), "white"))
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[blanc, zone()],
                             favicon=octets(Image.new("RGB", (32, 32), "white")))
    e = evaluer(banque_avec(StyleEncodeur(1.0)), capture, encodeur=StyleEncodeur(1.0))
    assert e.details["zones_vides"] == 1 and e.details["siamois"]["zone"] == 1   # numéro de zone de la capture
    assert all("favicon" not in c for c in e.details.get("confirmations", {}).values())


def test_captures_paralleles_dans_l_ordre_et_plus_vite(monkeypatch):
    """Les captures attendent le réseau : n navigateurs en même temps, résultats servis dans l'ordre demandé, une page
    en échec n'arrête pas les autres, un navigateur qui ne démarre pas laisse les siens aux autres."""
    import threading
    import time
    lances = []

    class FauxNavigateur:
        def __enter__(self):
            with verrou:
                lances.append(1)
                if len(lances) == 1:
                    raise visuel.CaptureImpossible("Chromium absent")   # le premier ne démarre pas
            return self

        def __exit__(self, *exc):
            pass

        def capturer(self, h):
            time.sleep(0.2)
            if h.startswith("mort"):
                raise visuel.CaptureImpossible(f"{h} : HTTP 404")
            return visuel.Capture(url=f"https://{h}/", en_tete=en_tete(None), logos=[zone()])

    verrou = threading.Lock()
    monkeypatch.setattr(visuel, "Navigateur", FauxNavigateur)
    hotes = [f"site{i}.fr" for i in range(8)] + ["mort.fr"]
    debut = time.monotonic()
    capturer = visuel._captures_paralleles(hotes, n=4)
    urls = []
    for h in hotes:
        try:
            urls.append(capturer(h).url)
        except visuel.CaptureImpossible as exc:
            urls.append(str(exc))
    assert urls == [f"https://site{i}.fr/" for i in range(8)] + ["mort.fr : HTTP 404"]
    assert time.monotonic() - debut < 9 * 0.2 / 2     # 3 navigateurs sur 4 : bien moins que 1,8 s en série



# ------------------------------------------------------------ juge strict (b05-0.13.0, défaut)

@pytest.mark.parametrize("lien, statut", [("aucun_rapport", "absent"), ("identique", "calculé"),
                                           ("imitation", "calculé"), (None, "absent")])
def test_juge_strict_exige_une_confirmation(banque, dossier_banque, lien, statut, monkeypatch):
    """Strict : une paire au-dessus du seuil ne compte que si le juge la confirme (identique ou imitation) ;
    « incertain » ou pas de réponse l'écartent (essai du 3/12 : BASTA ↔ L'ALSACE, PressFut ↔ L'ESSOR, même style)."""
    monkeypatch.setattr(visuel, "JUGE_STRICT", True)
    e = evaluer_avec_juge(banque, dossier_banque, FauxJuge(lien), 0.91)
    assert e.statut == statut
    if statut == "absent":
        assert "gazette-fictive.fr" in e.details["ecartes_par_le_nom"]


@pytest.mark.parametrize("s, appele", [(0.80, False), (0.91, True), (0.96, True)])
def test_juge_strict_verifie_aussi_au_dessus_de_0_95(banque, dossier_banque, s, appele, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", True)
    juge = FauxJuge("aucun_rapport")
    e = evaluer_avec_juge(banque, dossier_banque, juge, s)
    assert (juge.appels == ["Gazette Fictive"]) is appele
    assert e.statut == "absent"                                  # 0,80 sous le seuil ; 0,91 et 0,96 rejetées


def test_juge_strict_une_panne_ecarte_la_paire(banque, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", True)
    e = evaluer_avec_juge(banque, dossier_banque, FauxJuge(None, erreur=TimeoutError("lent")), 0.91)
    assert e.statut == "absent" and e.details["avis_juge"][0]["erreur"] == "TimeoutError"


def test_juge_strict_au_dela_du_plafond_rien_ne_compte(banque_doute, dossier_banque, monkeypatch):
    monkeypatch.setattr(visuel, "JUGE_STRICT", True)
    monkeypatch.setattr(visuel, "SEUIL_SIAMOIS", 0.5)
    monkeypatch.setattr(visuel, "VERIFICATIONS_MAX", 1)
    juge = JugeParMarque({"Gazette Fictive": "aucun_rapport", "Courrier Imaginaire": "aucun_rapport"})
    e = evaluer_deux(banque_doute, dossier_banque, juge)
    assert juge.appels == ["Gazette Fictive"] and e.statut == "absent"
    assert "plafond" in e.details["ecartes_par_le_nom"]["courrier-imaginaire.fr"]["avis_juge"]


def test_juge_strict_copie_exacte_sans_appel(banque, dossier_banque, monkeypatch):
    """Une copie exacte du fichier (pHash) reste acceptée sans juge."""
    monkeypatch.setattr(visuel, "JUGE_STRICT", True)
    juge = FauxJuge("aucun_rapport")
    capture = visuel.Capture(url="https://x.xyz/", en_tete=en_tete(None), logos=[np.asarray(GAZETTE)])
    ctx = visuel.Contexte(banque=banque, encodeur=FAUX, juge=juge, dossier=dossier_banque, capturer=lambda h: capture)
    (e,) = visuel.evaluer_lot([cand("x.xyz")], {"calcule_le": MAINTENANT, "visuel": ctx})
    assert e.statut == "calculé" and juge.appels == []


def test_consigne_le_style_seul_ne_suffit_pas():
    assert "ne suffisent PAS" in visuel.JugeLogo.CONSIGNE
