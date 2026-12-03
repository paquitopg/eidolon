"""T02 : raccord du contexte visuel (B05) dans la chaîne (pipeline.contexte_visuel, captures_locales).

B05 est simulé selon l'interface de feat/b05-indice-visuel (construire_contexte, Capture, CaptureImpossible,
vers_rgb) : ces tests ne dépendent ni de torch, ni d'un navigateur, ni du réseau. Aucune visite de site.
"""
import io
import sys
import types
from dataclasses import dataclass, field

import numpy as np
import pytest

from eidolon import pipeline


class CaptureImpossible(Exception):
    pass


@dataclass
class Capture:
    url: str
    en_tete: np.ndarray
    logos: list = field(default_factory=list)
    favicon: bytes | None = None
    source_en_tete: str = "header"


def _png(couleur=(200, 0, 0), taille=(40, 120)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", taille[::-1], couleur).save(b, format="PNG")
    return b.getvalue()


def faux_b05(banque=("logo",), encodeur=object(), erreur=None, appels=None):
    m = types.ModuleType("eidolon.indices.visuel")
    m.Capture, m.CaptureImpossible = Capture, CaptureImpossible

    def vers_rgb(octets):
        from PIL import Image
        return np.asarray(Image.open(io.BytesIO(octets)).convert("RGB"))

    def construire_contexte(ocr=True, juge=True):
        if appels is not None:
            appels.append({"ocr": ocr, "juge": juge})
        if erreur:
            raise erreur
        return types.SimpleNamespace(banque=list(banque), encodeur=encodeur, capturer=None)
    m.vers_rgb, m.construire_contexte = vers_rgb, construire_contexte
    m.evaluer_lot = lambda candidats, contexte: []
    return m


@pytest.fixture
def b05(monkeypatch):
    for v in ("EIDOLON_VISUEL_CAPTURES", "EIDOLON_VISUEL_EN_DIRECT", "EIDOLON_VISUEL_JUGE"):
        monkeypatch.delenv(v, raising=False)

    def installer(**kw):
        monkeypatch.setitem(sys.modules, "eidolon.indices.visuel", faux_b05(**kw))
    return installer


def test_b05_pas_construit_rien_ne_change(monkeypatch):
    m = types.ModuleType("eidolon.indices.visuel")          # le fichier de main : docstring seulement
    monkeypatch.setitem(sys.modules, "eidolon.indices.visuel", m)
    assert pipeline.contexte_visuel({}) == (None, [])


def test_par_defaut_aucune_capture_en_direct(b05):
    b05()
    ctx, avert = pipeline.contexte_visuel({})
    assert avert == []
    with pytest.raises(CaptureImpossible, match="F02"):
        ctx.capturer("lemonde-actu-info.fr")


def test_juge_et_ocr_desactives_par_defaut(b05, monkeypatch):
    appels = []
    monkeypatch.setitem(sys.modules, "eidolon.indices.visuel", faux_b05(appels=appels))
    pipeline.contexte_visuel({})
    pipeline.contexte_visuel({"EIDOLON_VISUEL_JUGE": "1"})
    assert appels == [{"ocr": False, "juge": False}, {"ocr": True, "juge": True}]


def test_captures_locales(b05, tmp_path):
    b05()
    d = tmp_path / "captures" / "gazette-fictif.fr"
    d.mkdir(parents=True)
    (d / "en_tete.png").write_bytes(_png(taille=(60, 400)))
    (d / "zone_1.png").write_bytes(_png(taille=(40, 120)))
    ctx, _ = pipeline.contexte_visuel({"EIDOLON_VISUEL_CAPTURES": str(tmp_path / "captures")})
    c = ctx.capturer("gazette-fictif.fr")
    assert c.en_tete.shape == (60, 400, 3) and len(c.logos) == 1 and c.logos[0].shape == (40, 120, 3)
    assert c.url.startswith("file://") and c.source_en_tete == "capture_locale"
    (d / "zone_1.png").unlink()
    assert pipeline.contexte_visuel({"EIDOLON_VISUEL_CAPTURES": str(tmp_path / "captures")})[0] \
        .capturer("gazette-fictif.fr").logos[0].shape == (60, 400, 3)              # sans zone : l'en-tête entier
    with pytest.raises(CaptureImpossible, match="Aucune capture locale"):
        ctx.capturer("www.gazette-fictif.fr")                                        # pas de capture : non calculé


def test_en_direct_seulement_sur_autorisation(b05):
    b05()
    ctx, _ = pipeline.contexte_visuel({"EIDOLON_VISUEL_EN_DIRECT": "1"})
    assert ctx.capturer is None                                                      # B05 ouvrira son navigateur


@pytest.mark.parametrize("kw, message", [({"banque": ()}, "sans référentiel"), ({"encodeur": None}, "sans modèle")])
def test_absence_du_referentiel_ou_du_modele_annoncee(b05, kw, message):
    b05(**kw)
    ctx, avert = pipeline.contexte_visuel({})
    assert ctx is not None and any(message in a for a in avert)


def test_contexte_en_panne_ne_casse_pas_la_chaine(b05):
    b05(erreur=OSError("référentiel illisible"))
    ctx, avert = pipeline.contexte_visuel({})
    assert ctx is None and "OSError" in avert[0]
