"""Tests de C03 (evaluation/c03_rappel.py) sur des domaines fictifs : notes S7/S8 venues de la chaîne, ex aequo
départagés en espérance, union des deux files, découpage par date."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "evaluation"))
import c03_rappel as c3  # noqa: E402


def test_etat():
    assert c3.etat(None) == ("non_calculé", None)
    assert c3.etat(float("nan")) == ("non_calculé", None)
    assert c3.etat(0.0) == ("absent", 0.0)
    assert c3.etat(0.4) == ("calculé", 0.4)


def test_axes_a_la_naissance():
    # S7 : nom seul plafonné à 70 ; nom ≥ 0,90 → preuve unique forte. S8 : 0,5 × B02, jamais de dossier seul.
    assert c3.axes(0.0, 0.0) == (0.0, False, 0.0, False)
    n7, a7, n8, d8 = c3.axes(0.95, 0.8)
    assert n7 == pytest.approx(66.5) and a7 and n8 == pytest.approx(40.0) and not d8
    assert c3.axes(0.5, 0.0)[1] is False
    # B02 n'entre pas dans S7, nom n'entre pas dans S8
    assert c3.axes(0.5, 0.0)[0] == c3.axes(0.5, 1.0)[0]
    assert c3.axes(0.0, 0.6)[2] == c3.axes(1.0, 0.6)[2]
    # contenu à l'étage 2 : deux familles S8 → dossier possible
    assert c3.axes(0.0, 1.0, None, 0.5)[3]


def test_noter_classe_comme_les_indices():
    d = pd.DataFrame({"nom": [0.0, 0.4, 0.9, np.nan], "commune_presse": [0.7, 0.0, 0.3, np.nan]})
    n = c3.noter(d)
    assert list(n.s7.rank()) == list(pd.Series([0.0, 0.4, 0.9, 0.0]).rank())  # non calculé : rien, comme absent
    assert list(n.s8) == [35.0, 0.0, 15.0, 0.0]


def test_proba_top_k_ex_aequo():
    # 2 devant, 5 à égalité : 6 places possibles (rangs 3 à 8)
    assert c3.proba_top_k(np.array([2]), np.array([5]), 2)[0] == 0
    assert c3.proba_top_k(np.array([2]), np.array([5]), 5)[0] == pytest.approx(3 / 6)
    assert c3.proba_top_k(np.array([2]), np.array([5]), 8)[0] == 1


def test_budget():
    assert c3.budget(25, 0.1) == (2, 23)
    assert c3.budget(25, 1.0) == (25, 0)
    assert c3.budget(10, 0.0) == (0, 10)


def test_rappel_contre_fond_union():
    fond7 = np.array([90.0, 0, 0, 0])
    fond8 = np.array([0.0, 50, 0, 0])
    jours = np.array(["a"] * 4)
    # faux site : S7 = 0 (1 devant, 3 égaux), S8 = 40 (1 devant, 0 égal) ; k = 2, moitié-moitié → k7 = k8 = 1
    r = c3.rappel_contre_fond(np.array([0.0]), np.array([40.0]), fond7, fond8, jours, 2, 0.5)
    assert r[0] == pytest.approx(0.0)  # 1 devant dans chaque file, une seule place : jamais
    # k = 4 → k7 = k8 = 2 : S7 → (2−1)/4, S8 → 1 ; union = 1
    r = c3.rappel_contre_fond(np.array([0.0]), np.array([40.0]), fond7, fond8, jours, 4, 0.5)
    assert r[0] == pytest.approx(1.0)
    # S7 seule, k = 3 : (3−1)/4
    r = c3.rappel_contre_fond(np.array([0.0]), np.array([40.0]), fond7, fond8, jours, 3, 1.0)
    assert r[0] == pytest.approx(0.5)


def test_rappel_meme_jour_exclut_le_domaine():
    n7 = np.array([80.0, 80, 0, 0])
    n8 = np.zeros(4)
    faux = np.array([True, True, False, False])
    jours = np.array(["j"] * 4)
    # S7 seule, k=1 : 0 devant, 1 égal (l'autre faux) → 1/2
    assert list(c3.rappel_meme_jour(n7, n8, faux, jours, 1, 1.0)) == [0.5, 0.5]


def test_wilson():
    bas, haut = c3.wilson(57, 72)
    assert round(bas, 2) == 0.68 and round(haut, 2) == 0.87


def test_repartir():
    d = pd.DataFrame({"origine": ["rrn_2022", "rrn_2023", "rrn_2024-2025", "rrn_2024-2025", "afnic_2026_11",
                                  "certstream_2026-12-02_12", "copycop", "copycop_botte", "vrai_cppap"],
                      "jour": ["2022-05-01", "2023-01-01", "2024-08-31", "2024-09-01", "2026-11-02",
                               "2026-12-02", "2025-03-01", "2025-03-01", None]})
    assert list(c3.repartir(d)) == ["entrainement", "entrainement", "entrainement", "test_rrn", "entrainement",
                                    "hors", "test_copycop", "test_copycop", "hors"]


# ---------------------------------------------------------------- étage 2 (c03_etage2.py), domaines fictifs
import c03_etage2 as e2  # noqa: E402


def test_lire_valeur():
    assert e2.lire_valeur("0,5") == 0.5 and e2.lire_valeur("1") == 1.0 and e2.lire_valeur("") is None
    with pytest.raises(ValueError):
        e2.lire_valeur("0,7")


def test_etage2_decisions(tmp_path):
    # Fictif : un faux site qui copie un média (visuel 1), un faux site générique dont le contenu est repris
    # (B02 0,8 + contenu 1 → deux familles S8), un vrai média.
    pd.DataFrame({"numero": [1, 2, 3], "domaine": ["exemple-a.test", "exemple-b.test", "exemple-c.test"],
                  "etiquette": [1, 1, 0], "origine": ["rrn_2023", "copycop", "vrai_cppap"],
                  "partie_c03": ["entrainement", "test_copycop", "entrainement"]}).to_csv(tmp_path / "cle.csv", index=False)
    pd.DataFrame({"numero": ["1", "2", "3"], "visuel": ["1", "", "0"], "contenu": ["0", "1", "0"]}).to_csv(
        tmp_path / "annotations.csv", index=False)
    pd.DataFrame({"domaine": ["exemple-a.test", "exemple-b.test", "exemple-c.test"], "nom": [0.0, 0.0, None],
                  "commune_presse": [0.0, 0.8, None]}).to_csv(tmp_path / "jeu.csv", index=False)
    d = e2.decider(e2.charger(tmp_path, tmp_path / "jeu.csv")).set_index("numero")
    assert d.loc[1, "alerte_s7"] and not d.loc[1, "alerte_s7_e1"]     # preuve unique forte (visuel)
    assert d.loc[2, "dossier_s8"] and not d.loc[2, "alerte_s7"]       # média inventé : S8, jamais S7
    assert not d.loc[3, "alerte_s7"] and not d.loc[3, "dossier_s8"]
    assert "faux sites RRN" in "\n".join(e2.tableau(d.reset_index()))
