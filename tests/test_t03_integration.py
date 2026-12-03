"""T03 : tests d'intégration transverses (TODO.md) — provenance, erreurs, aucune vérité terrain
utilisée comme indice.

Chaque brique a déjà largement testé sa propre tranche (tests/test_sources.py, test_chaine_t02.py,
test_app_api.py : isolement des pannes, domaines officiels écartés, lignes invalides signalées...).
Ce fichier couvre ce qui reste : une garantie transverse du CLAUDE.md (jamais de vérité terrain comme
feature), et une tranche verticale complète (un vrai fichier Afnic -> le pipeline -> l'API) qu'aucune
des tâches précédentes ne teste à elle seule.
"""
import ast
import shutil
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from eidolon import config, pipeline

LAB = Path(__file__).resolve().parents[1]
SRC_EIDOLON = LAB / "src" / "eidolon"
# Tout le code produit : les indices, le score, la chaîne ET l'interface. evaluation/ et tests/ en
# sont exclus (ils ont le droit, eux, de lire la vérité terrain). app/ était hors de la garde d'import.
PRODUIT = (SRC_EIDOLON, LAB / "app")
# Fichiers de vérité terrain, jamais lus par le produit (nom de fichier en dur = contournement de l'import).
VERITE_TERRAIN_FICHIERS = ("rrn_certificats", "rrn_categories", "etiquettes.jsonl")


def _modules_python(dossier: Path):
    return list(dossier.rglob("*.py")) if dossier.is_dir() else []


def _modules_produit():
    return [f for d in PRODUIT for f in _modules_python(d)]


def test_aucun_module_produit_n_importe_evaluation():
    """docs/architecture-repo.md : « evaluation/ importe eidolon, jamais l'inverse » — la vérité
    terrain (RRN, CopyCop, Portal Kombat) n'est lue que dans evaluation/. Garde statique (AST, pas une
    recherche de texte qui se tromperait sur un commentaire expliquant la règle). Couvre aussi app/."""
    fautifs = []
    for f in _modules_produit():
        arbre = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        for noeud in ast.walk(arbre):
            modules = (
                [noeud.module] if isinstance(noeud, ast.ImportFrom) and noeud.module
                else [a.name for a in noeud.names] if isinstance(noeud, ast.Import)
                else []
            )
            if any(m == "evaluation" or m.startswith("evaluation.") for m in modules):
                fautifs.append(str(f.relative_to(LAB)))
    assert not fautifs, f"module(s) produit import(ent) evaluation/ : {fautifs}"


def _noeuds_docstring(arbre: ast.AST) -> set[int]:
    """id() des constantes qui sont des docstrings (module, fonction, classe) : une ligne qui EXPLIQUE
    la règle ne doit pas se faire piéger par la garde qui vérifie qu'on ne la VIOLE pas."""
    docs = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            corps = getattr(noeud, "body", [])
            if corps and isinstance(corps[0], ast.Expr) and isinstance(corps[0].value, ast.Constant) \
                    and isinstance(corps[0].value.value, str):
                docs.add(id(corps[0].value))
    return docs


def test_aucune_lecture_de_verite_terrain_par_chemin_en_dur():
    """Au-delà de l'import de `evaluation` : aucun code produit ne lit la vérité terrain par un chemin
    en dur (rrn_certificats.csv, rrn_categories.csv, etiquettes.jsonl) ni via une constante config.RRN_*.
    Les commentaires (hors AST) et docstrings qui EXPLIQUENT la règle sont ignorés. config.py est le seul
    endroit qui définit ces chemins : il est exclu."""
    fautifs = []
    for f in _modules_produit():
        if f.name == "config.py":
            continue  # définit légitimement les chemins de vérité terrain (pour evaluation/)
        arbre = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        docs = _noeuds_docstring(arbre)
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str) and id(noeud) not in docs:
                bas = noeud.value.casefold()
                if any(stem in bas for stem in VERITE_TERRAIN_FICHIERS):
                    fautifs.append(f"{f.relative_to(LAB)} : chaîne « {noeud.value} »")
            if isinstance(noeud, ast.Attribute) and noeud.attr.startswith("RRN_") \
                    and isinstance(noeud.value, ast.Name) and noeud.value.id == "config":
                fautifs.append(f"{f.relative_to(LAB)} : accès config.{noeud.attr}")
    assert not fautifs, f"vérité terrain lue hors tests/evaluation : {fautifs}"


def _sans_docstrings(source: str, arbre: ast.AST) -> str:
    """Retire le texte des docstrings (module, fonctions, classes) : une ligne qui EXPLIQUE la règle
    ("ne jamais lire etiquettes.jsonl ici") ne doit pas se faire piéger par la recherche qui vérifie
    qu'on ne la VIOLE pas."""
    for noeud in ast.walk(arbre):
        if isinstance(noeud, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(noeud, clean=False)
            if doc:
                source = source.replace(doc, "")
    return source


def test_etiquettes_jsonl_lu_seulement_par_les_tests_et_evaluation():
    """docs/data/contrat.md : les étiquettes RRN vivent dans etiquettes.jsonl, « lu seulement par les
    tests et evaluation/ ». Aucune référence au nom de ce fichier dans du vrai code (hors docstrings
    qui expliquent la règle) ailleurs dans le produit."""
    fautifs = []
    for dossier in (SRC_EIDOLON, LAB / "app"):
        for f in _modules_python(dossier):
            source = f.read_text(encoding="utf-8")
            arbre = ast.parse(source, filename=str(f))
            if "etiquettes.jsonl" in _sans_docstrings(source, arbre):
                fautifs.append(str(f.relative_to(LAB)))
    assert not fautifs, f"« etiquettes.jsonl » référencé hors tests/evaluation : {fautifs}"


def _derniere_journee_afnic() -> Path:
    dossier = LAB / "data" / "afnic" / "quotidien"
    fichiers = sorted(dossier.glob("20??????_CREA_fr.txt")) if dossier.is_dir() else []
    if not fichiers:
        pytest.skip("pas de données Afnic réelles dans data/ (lancer `make donnees` d'abord)")
    return fichiers[-1]


@pytest.fixture
def api_sur_vraie_journee(tmp_path, monkeypatch):
    """Fait tourner le vrai pipeline (A07 -> indices -> score) sur la dernière journée Afnic réelle,
    écrit dans un dossier à part (jamais data/out/), et sert ça à une vraie instance de l'API."""
    brut = _derniere_journee_afnic()
    resultat = pipeline.executer(afnic=[brut])
    pipeline.ecrire(resultat, sortie=tmp_path)
    monkeypatch.setattr(config, "SORTIES_ALERTES", tmp_path / "alerts")
    monkeypatch.setattr(config, "SORTIES_CANDIDATS", tmp_path / "candidates")
    monkeypatch.setattr(config, "SORTIES_EVIDENCE", tmp_path / "evidence")
    monkeypatch.delenv("EIDOLON_DONNEES", raising=False)
    monkeypatch.setenv("EIDOLON_REVUES", str(tmp_path / "revues.jsonl"))
    from app.api.main import app
    return TestClient(app), brut


def test_provenance_bout_en_bout_fichier_afnic_jusqu_a_l_api(api_sur_vraie_journee):
    """Un vrai fichier Afnic -> le pipeline -> l'API : la provenance (quel fichier, quelle ligne) doit
    rester exacte et vérifiable, pas juste un format qui ressemble à la bonne forme."""
    client, brut = api_sur_vraie_journee
    sante = client.get("/api/sante").json()
    assert sante["origine"] == "sorties" and sante["alertes"] > 0 and sante["problemes"] == []

    lignes_brutes = brut.read_text(encoding="utf-8").splitlines()
    premiere = client.get("/api/alertes?par_page=1").json()["alertes"][0]
    fiche = client.get(f"/api/alertes/{premiere['id_alerte']}").json()
    assert fiche["candidat"] is not None, "le candidat de la première alerte devrait être présent"
    for o in fiche["candidat"]["observations"]:
        assert o["ref_brute"].startswith(f"afnic/quotidien/{brut.name}:"), o["ref_brute"]
        n = int(o["ref_brute"].rsplit(":", 1)[1])
        ligne_source = lignes_brutes[n - 1].strip()
        # le nom d'hôte normalisé vient bien de cette ligne précise du fichier brut (pas d'une autre)
        assert ligne_source.strip().lower().rstrip(".") in (o["nom_hote"], o["nom_hote"].removeprefix("*.")), \
            f"ref_brute {o['ref_brute']} pointe sur « {ligne_source} », incohérent avec nom_hote {o['nom_hote']}"


def test_evidence_erreur_sans_crash_et_sans_couverture_silencieuse(api_sur_vraie_journee, monkeypatch):
    """Une indice qui plante sur toute une journée réelle (690 000+ lignes en heure pleine de
    certstream, ici une journée Afnic entière) doit rester visible comme « erreur » explicite — jamais
    absorbée en silence, jamais confondue avec « absent » (qui veut dire : calculé, rien trouvé)."""
    from eidolon.indices import nom as module_nom

    def explose(candidats, contexte):
        raise RuntimeError("panne simulée de l'indice nom")

    monkeypatch.setattr(module_nom, "evaluer_lot", explose)
    client, _ = api_sur_vraie_journee  # recalcule avec l'indice qui explose (fixture déjà exécutée)
    # La fixture a déjà tourné avant le monkeypatch ; on revérifie la promesse au niveau pipeline.py
    # directement, qui est l'endroit réel où cette isolation se produit (pipeline.lancer_indice).
    from eidolon.contract import Statut
    brut = _derniere_journee_afnic()
    resultat = pipeline.executer(afnic=[brut])
    evidences_nom = [e for e in resultat.evidences if e.indice == "nom"]
    assert evidences_nom, "l'indice nom devrait avoir produit des Evidence même en cas de panne"
    assert all(e.statut == Statut.ERREUR.value for e in evidences_nom)
    assert all(e.explication for e in evidences_nom), "chaque Evidence en erreur doit expliquer pourquoi"
