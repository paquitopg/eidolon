"""Tests du score V0 de la sentinelle (somme pondérée). Domaines fictifs."""
import copy

import pytest

from score.score_v0 import DEFAULT_CONFIG, decide, explain, load_config


@pytest.fixture
def cfg():
    return load_config()


def _write(tmp_path, text):
    p = tmp_path / "c.toml"
    p.write_text(text)
    return p


# ---------- configuration
def test_default_config_valid(cfg):
    assert (cfg["name_min"], cfg["name_max"], cfg["suspect_at_or_above"]) == (1, 3, 0.9)
    assert cfg["weights"] == {"name": 0.4, "visual": 0.4, "content": 0.2}


def test_config_rejects_bad_weights(tmp_path):
    txt = DEFAULT_CONFIG.read_text().replace("name    = 0.40", "name    = 0.90")
    with pytest.raises(ValueError, match="sommer à 1"):
        load_config(_write(tmp_path, txt))


def test_config_rejects_bad_name_scale(tmp_path):
    txt = DEFAULT_CONFIG.read_text().replace("name_max = 3", "name_max = 1")
    with pytest.raises(ValueError, match="name_min < name_max"):
        load_config(_write(tmp_path, txt))


# ---------- entrées
@pytest.mark.parametrize("scores", [{"name": 0}, {"name": 4}, {"name": 2, "visual": 1.2}])
def test_score_out_of_bounds(cfg, scores):
    with pytest.raises(ValueError, match="hors de"):
        decide("x.info", scores, cfg=cfg)


@pytest.mark.parametrize("key", ["nom", "infrastructure"])
def test_unknown_indice_rejected(cfg, key):
    with pytest.raises(ValueError, match="inconnus"):
        decide("x.info", {key: 0.5}, cfg=cfg)


# ---------- décision
@pytest.mark.parametrize("note,norm", [(1, 0.0), (2, 0.5), (3, 1.0)])
def test_name_normalized(cfg, note, norm):
    r = decide("x.info", {"name": note, "visual": 1.0, "content": 0.0}, cfg=cfg)
    assert r["contributions"][0]["sub_score"] == norm
    assert r["score"] == pytest.approx(0.4 * norm + 0.4 * 1.0)


def test_suspect(cfg):
    r = decide("x.info", {"name": 3, "visual": 0.95, "content": 1.0}, cfg=cfg)
    assert r["score"] == pytest.approx(0.4 + 0.4 * 0.95 + 0.2)
    assert r["decision"] == "suspect"


def test_threshold_inclusive(cfg):
    r = decide("x.info", {"name": 3, "visual": 0.75, "content": 1.0}, cfg=cfg)
    assert r["score"] == pytest.approx(0.9)
    assert r["decision"] == "suspect"


def test_not_suspect(cfg):
    r = decide("x.info", {"name": 2, "visual": 0.95, "content": 1.0}, cfg=cfg)
    assert r["decision"] == "non suspect"


def test_name_1_still_scored(cfg):
    # plus de filtre sur le nom : une note de 1 compte pour 0 mais le score est calculé
    r = decide("x.info", {"name": 1, "visual": 1.0, "content": 1.0}, cfg=cfg)
    assert r["score"] == pytest.approx(0.6)


def test_missing_indice_is_incomplete(cfg):
    r = decide("x.info", {"name": 2, "visual": 0.9}, cfg=cfg)
    assert r["decision"] == "incomplet"
    assert r["missing"] == ["Contenu reformulé"]


def test_reference_domain(cfg):
    r = decide("journal-ville.fr", {"name": 3, "visual": 1.0, "content": 1.0}, is_reference_domain=True, cfg=cfg)
    assert r["decision"] == "référence"


def test_weights_from_config(cfg):
    c = copy.deepcopy(cfg)
    c["weights"] = {"name": 0.0, "visual": 0.5, "content": 0.5}
    r = decide("x.info", {"visual": 0.9, "content": 0.9}, cfg=c)
    assert r["score"] == pytest.approx(0.9)
    assert r["decision"] == "suspect"


def test_explain(cfg):
    r = decide("x.info", {"name": 2, "visual": 0.9, "content": 0.5},
               evidence={"visual": "logo imité"}, cfg=cfg)
    txt = explain(r)
    assert "note 2" in txt and "Ressemblance visuelle" in txt and "logo imité" in txt
