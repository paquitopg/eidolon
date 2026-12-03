"""C04 : tableaux agrégés, politiques de sélection, budgets, couverture historique, échantillons C05.

Lit les passages écrits par evaluation/c04_volume.py (`<sortie>/passages/*.parquet|json`) et, pour la
couverture historique, les sorties du rejeu A07b (evaluation/rejeu.py, Omar) dans data/evaluation/rejeu/.
Écrit dans `<sortie>/tableaux/` (CSV et Parquet) et `<sortie>/c05/`.

Aucune de ces analyses ne modifie un seuil de production : les politiques sont des simulations hors ligne,
calculées sur les colonnes déjà produites par la chaîne (force et valeur de chaque indice).

Vérité terrain (évaluation seulement) : la liste PROPAGIA (CopyCop) et les domaines RRN de data/rrn_certificats.csv.
Couverture historique des politiques : RRN 2022 seulement (le jeu de réglage) ; RRN 2023-2025 est réservé à la
mesure du rappel (C03, Dan) et n'est pas lu ici. CopyCop n'est pas un jeu indépendant (il a inspiré les affixes
de B01) : ses chiffres sont donnés à titre indicatif.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

RANG = {None: 0, "aucune": 0, "faible": 1, "moyenne": 2, "forte": 3}
NIVEAUX = {0: "off", 1: "faible", 2: "moyenne", 3: "forte"}
INDICES = ("nom", "b02", "infra")
BUDGETS = (50, 100, 250, 500, 1000, 2500, 5000, 10000)


# ------------------------------------------------------------------ chargement
COLONNES = ["passage", "source", "heure", "cle", "suffixe", "n_hotes", "a_certificat", "retenu", "note", "alerte_levee",
            "n_erreurs", "indices_en_erreur", "nom_statut", "nom_force", "nom_valeur", "nom_raison", "nom_type",
            "b02_statut", "b02_force", "b02_valeur", "b02_raison", "b02_valeur_det", "b02_ml_seul", "b02_motif",
            "infra_statut", "infra_force", "infra_valeur", "infra_raison", "infra_faits",
            "contenu_statut", "contenu_raison", "contenu_force", "visuel_statut", "visuel_raison", "visuel_force"]
CATEGORIES = {"suffixe", "indices_en_erreur", "nom_type", "b02_motif", "infra_faits"} | {
    c for c in COLONNES if c.endswith(("_statut", "_force", "_raison"))}


def infos_passages(sortie: Path) -> list[dict]:
    dossier = Path(sortie) / "passages"
    return [{**json.loads(p.read_text()), "_dossier": str(dossier)} for p in sorted(dossier.glob("*.json"))
            if not p.name.endswith(".echec.json")]


def charger(sortie: Path, colonnes=None, filtre=None) -> tuple[pd.DataFrame, list[dict]]:
    """Toutes les lignes candidat des passages, en mémoire compacte (catégories, clé de hachage en uint64).
    `filtre(info) -> bool` restreint les passages lus."""
    dossier = Path(sortie) / "passages"
    infos = [i for i in infos_passages(sortie) if filtre is None or filtre(i)]
    cols = colonnes or COLONNES
    parts = []
    for i in infos:
        d = pd.read_parquet(dossier / f"{i['passage']}.parquet", columns=cols)
        if "cle" in d:
            d["cle"] = np.fromiter((int(x, 16) for x in d["cle"]), dtype=np.uint64, count=len(d))
        for c in CATEGORIES & set(d.columns):
            d[c] = d[c].astype("category")
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    for c in CATEGORIES & set(df.columns):  # concat de catégories différentes → object : on recatégorise
        df[c] = df[c].astype("category")
    return preparer(df), infos


def force_b02_regles(v) -> int:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return 0
    return 3 if v >= 0.75 else 2 if v >= 0.50 else 1 if v >= 0.25 else 0


def preparer(df: pd.DataFrame) -> pd.DataFrame:
    """Rangs de force (0 = rien) : calculé seulement ; B02 « règles seules » déduit de la valeur déterministe."""
    for k in INDICES:
        calc = df[f"{k}_statut"].astype(str).eq("calculé").to_numpy()
        rang = df[f"{k}_force"].astype(object).map(RANG).fillna(0).to_numpy()
        df[f"r_{k}"] = np.where(calc, rang, 0).astype(np.int8)
    v = df["b02_valeur_det"].astype(float).to_numpy()
    regles = np.select([v >= 0.75, v >= 0.50, v >= 0.25], [3, 2, 1], 0)  # mêmes seuils que SEUILS_FORCE de B02
    df["r_b02_regles"] = np.where(df["b02_statut"].astype(str).eq("calculé").to_numpy(), regles, 0).astype(np.int8)
    df["note_calculee"] = df["note"].notna()
    df["b02_ml_seul"] = df["b02_ml_seul"].fillna(False).astype(bool)
    return df


# ------------------------------------------------------------------ politiques de sélection (recalculées hors production)
def politique(df: pd.DataFrame, nom: int, b02: int, infra: int, ml: bool = True) -> pd.Series:
    """Retenu si un indice atteint son niveau minimal (0 = indice ignoré). (1, 1, 1, ML) = OU actuel."""
    r = pd.Series(False, index=df.index)
    if nom:
        r |= df["r_nom"] >= nom
    if b02:
        r |= (df["r_b02"] if ml else df["r_b02_regles"]) >= b02
    if infra:
        r |= df["r_infra"] >= infra
    return r


def grille_politiques() -> list[dict]:
    out = []
    for n in range(4):
        for b in range(4):
            for i in range(4):
                for ml in (True, False):
                    if (n, b, i) == (0, 0, 0) or (b == 0 and not ml):
                        continue
                    out.append({"nom": n, "b02": b, "infra": i, "ml": ml,
                                "politique": f"nom≥{NIVEAUX[n]} | b02{'' if ml else '(règles)'}≥{NIVEAUX[b]} | infra≥{NIVEAUX[i]}"})
    return out


NOMMEES = [  # politiques lisibles pour le rapport
    ("OU actuel (nom|b02|infra ≥ faible, ML B02)", 1, 1, 1, True),
    ("OU sans ML B02", 1, 1, 1, False),
    ("OU sans infra", 1, 1, 0, True),
    ("nom|b02 ≥ moyenne, infra off", 2, 2, 0, True),
    ("tous ≥ moyenne", 2, 2, 2, True),
    ("nom ≥ faible seul", 1, 0, 0, True),
    ("nom ≥ moyenne seul", 2, 0, 0, True),
    ("nom forte seul", 3, 0, 0, True),
    ("b02 ≥ faible seul (ML)", 0, 1, 0, True),
    ("b02 ≥ faible seul (règles)", 0, 1, 0, False),
    ("infra ≥ faible seul", 0, 0, 1, True),
]


# ------------------------------------------------------------------ priorités pour un budget de candidats
def priorite(df: pd.DataFrame, regle: str) -> pd.Series:
    """Clé de tri décroissante des candidats retenus : quels candidats envoyer d'abord aux indices coûteux."""
    v = {k: df[f"{k}_valeur"].where(df[f"{k}_statut"].eq("calculé"), 0).fillna(0) for k in INDICES}
    if regle == "nom_d_abord":
        return v["nom"] * 100 + v["b02"] * 10 + v["infra"]
    if regle == "max_valeurs":
        return np.maximum.reduce([v["nom"], v["b02"], v["infra"]]) + 1e-3 * (v["nom"] + v["b02"] + v["infra"])
    if regle == "somme_valeurs":
        return v["nom"] + v["b02"] + v["infra"]
    if regle == "note_b06":
        return df["note"].fillna(0) + 1e-3 * (v["b02"] + v["infra"])
    raise ValueError(regle)


PRIORITES = ("nom_d_abord", "max_valeurs", "somme_valeurs", "note_b06")


def selection_budget(df: pd.DataFrame, groupe: str, k: int, regle: str) -> pd.Series:
    """Parmi les retenus (OU actuel), les k premiers de chaque passage selon la priorité ; ex aequo : clé stable."""
    pr = priorite(df, regle)
    rang = (pd.DataFrame({"g": df[groupe], "p": -pr, "c": df["cle"]})[df["retenu"]]
            .sort_values(["g", "p", "c"]).groupby("g").cumcount())
    sel = pd.Series(False, index=df.index)
    sel.loc[rang.index] = rang < k
    return sel


# ------------------------------------------------------------------ tableaux
def t_passages(df: pd.DataFrame, infos: list[dict]) -> pd.DataFrame:
    lignes = []
    g = df.groupby("passage")
    for i in infos:
        p = i["passage"]
        d = g.get_group(p) if p in g.groups else df.iloc[:0]
        b = i["bilan_a07"]
        e = i["etapes"]
        l = {"passage": p, "source": i["source"], "heure": d["heure"].iloc[0] if len(d) else None,
             "agregats_seulement": i["agregats_seulement"], "fichier_octets": i["fichier_octets"],
             "noms_lus": b.get("vues", 0), "rejets": sum(v for k, v in b.items() if k.startswith("rejet")),
             "officiels_ecartes": b.get("écarté : domaine officiel", 0), "doublons": b.get("doublon", 0),
             "candidats": i["candidats"], "noms_hote": int(d["n_hotes"].sum()),
             "avec_certificat": int(d["a_certificat"].sum())}
        for k in INDICES:
            l[f"{k}_calcule"] = int(d[f"{k}_statut"].eq("calculé").sum())
            for f in ("faible", "moyenne", "forte"):
                l[f"{k}_{f}"] = int((d[f"{k}_statut"].eq("calculé") & d[f"{k}_force"].eq(f)).sum())
            l[f"{k}_erreur"] = int(d[f"{k}_statut"].eq("erreur").sum())
            l[f"{k}_non_calcule"] = int(d[f"{k}_statut"].eq("non_calculé").sum())
        l["b02_ml_seul"] = int((d["b02_statut"].eq("calculé") & d["b02_ml_seul"]).sum())
        l["retenus_ou"] = int(d["retenu"].sum())
        l["envoyes_couteux"] = l["retenus_ou"]
        l["contenu_calcule"] = int(d["contenu_statut"].eq("calculé").sum())
        l["contenu_non_calcule_filtre"] = int((d["contenu_statut"].eq("non_calculé") & d["contenu_raison"].eq("filtré")).sum())
        l["contenu_non_calcule_entree"] = int((d["contenu_statut"].eq("non_calculé") & d["contenu_raison"].eq("entrée_manquante")).sum())
        l["visuel_pas_construit"] = int(d["visuel_raison"].eq("pas_construit").sum())
        l["objets_alert"] = len(d)
        l["scores_calcules"] = int(d["note_calculee"].sum())
        l["notes_positives"] = int((d["note"] > 0).sum())
        l["alertes_levees"] = int(d["alerte_levee"].sum())
        l["candidats_en_erreur"] = int((d["n_erreurs"] > 0).sum())
        l["secondes_total"] = round(i["secondes_total"], 1)
        for etape, m in e.items():
            l[f"s_{etape}"] = round(m["secondes"], 2)
            l[f"mo_{etape}"] = round(m["rss_pic_mo"])
        l["rss_pic_processus_mo"] = round(i["rss_pic_processus_mo"])
        if i["source"] == "certstream":  # complétude du fichier horaire : réception couverte dans l'heure
            po = pd.to_datetime(pd.read_parquet(Path(i["_dossier"]) / f"{p}.parquet", columns=["premiere_obs"])["premiere_obs"])
            l["premiere_reception"], l["derniere_reception"] = str(po.min()), str(po.max())
            minutes = po.dt.floor("min").nunique()
            l["minutes_avec_donnees"] = int(minutes)
            l["minutes_couvertes_sur_60"] = round((po.max() - po.min()).total_seconds() / 60, 1)
        l["avertissements"] = len(i["avertissements"])
        l["empreinte"] = i["empreinte"]
        lignes.append(l)
    return pd.DataFrame(lignes)


def t_forces(df: pd.DataFrame) -> pd.DataFrame:
    out = []
    for k in ("nom", "b02", "infra", "contenu", "visuel"):
        cles = [df["source"]] + [df[f"{k}_{c}"].astype(object).fillna("—").rename(c) for c in ("statut", "force", "raison")]
        x = df.groupby(cles).size()
        for (s, st, f, r), n in x.items():
            out.append({"source": s, "indice": k, "statut": st, "force": f, "raison": r, "candidats": int(n)})
    return pd.DataFrame(out)


def t_valeurs(df: pd.DataFrame) -> pd.DataFrame:
    bornes = np.round(np.arange(0, 1.0001, 0.05), 2)
    out = []
    for k in INDICES:
        d = df[df[f"{k}_statut"].eq("calculé")]
        for s, g in d.groupby("source"):
            h, _ = np.histogram(g[f"{k}_valeur"].astype(float), bins=np.append(bornes, 1.0001))
            out += [{"source": s, "indice": k, "de": b, "candidats": int(n)} for b, n in zip(bornes, h)]
    return pd.DataFrame(out)


def t_notes(df: pd.DataFrame) -> pd.DataFrame:
    """Distribution de l'indice d'usurpation (B06) : 0 à part, puis [a, a+10[ ; la dernière tranche [90, 100]
    commence au seuil d'alerte (90), pour que « ≥ seuil » se lise directement."""
    out = []
    for s, g in df.groupby("source"):
        n = g["note"]
        out.append({"source": s, "tranche": "non calculée", "candidats": int(n.isna().sum())})
        out.append({"source": s, "tranche": "0", "candidats": int((n == 0).sum())})
        out.append({"source": s, "tranche": "]0,10[", "candidats": int(((n > 0) & (n < 10)).sum())})
        for a in range(10, 90, 10):
            out.append({"source": s, "tranche": f"[{a},{a + 10}[", "candidats": int(((n >= a) & (n < a + 10)).sum())})
        out.append({"source": s, "tranche": "[90,100] (≥ seuil)", "candidats": int((n >= 90).sum())})
        out.append({"source": s, "tranche": "alerte levée", "candidats": int(g["alerte_levee"].sum())})
    return pd.DataFrame(out)


def t_recouvrements(df: pd.DataFrame, par: str = "source") -> pd.DataFrame:
    """Les 7 régions du diagramme nom / b02 / infra (calculé), plus l'union et les intersections deux à deux."""
    out = []
    for s, g in df.groupby(par):
        a, b, c = (g[f"{k}_statut"].eq("calculé") for k in INDICES)
        regions = {"nom seul": a & ~b & ~c, "b02 seul": ~a & b & ~c, "infra seul": ~a & ~b & c,
                   "nom∩b02 seulement": a & b & ~c, "nom∩infra seulement": a & ~b & c,
                   "b02∩infra seulement": ~a & b & c, "nom∩b02∩infra": a & b & c,
                   "nom∩b02": a & b, "nom∩infra": a & c, "b02∩infra": b & c, "union (OU)": a | b | c,
                   "aucun": ~(a | b | c)}
        for r, m in regions.items():
            out.append({par: s, "region": r, "candidats": int(m.sum()),
                        "alertes_levees": int((m & g["alerte_levee"]).sum())})
    return pd.DataFrame(out)


def t_heures(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Recouvrements entre heures (certstream) : un domaine vu dans plusieurs heures compte une fois par jour."""
    cs = df[df["source"].eq("certstream")]
    if cs.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    resume = []
    a, b, c = (cs[f"{k}_statut"].eq("calculé") for k in INDICES)
    for nom, m in (("candidats", slice(None)), ("retenus (OU)", cs["retenu"]), ("nom calculé", a),
                   ("b02 calculé", b), ("infra calculé", c),
                   ("retenus par nom seul", a & ~b & ~c), ("retenus par b02 seul", ~a & b & ~c),
                   ("retenus par infra seul", ~a & ~b & c), ("retenus par ≥ 2 indices", (a.astype(int) + b + c) >= 2),
                   ("non retenus", ~cs["retenu"]),
                   ("alertes levées", cs["alerte_levee"]), ("notes > 0", cs["note"] > 0),
                   ("candidats en erreur", cs["n_erreurs"] > 0)):
        x = cs.loc[m] if not isinstance(m, slice) else cs
        par_heure = x.groupby("heure").size()
        nb_h = x.groupby("cle")["heure"].nunique()
        if x.empty:
            resume.append({"ensemble": nom, "somme_des_heures": 0, "distincts_jour": 0})
            continue
        resume.append({"ensemble": nom, "somme_des_heures": int(len(x)), "distincts_jour": int(nb_h.size),
                       "facteur_doublons": round(len(x) / max(1, nb_h.size), 3),
                       "vus_dans_1_heure": int((nb_h == 1).sum()), "vus_dans_2_a_5": int(nb_h.between(2, 5).sum()),
                       "vus_dans_6_et_plus": int((nb_h >= 6).sum()),
                       "heures": int(par_heure.size), "moyenne_par_heure": round(par_heure.mean(), 1),
                       "min_par_heure": int(par_heure.min()), "max_par_heure": int(par_heure.max())})
    # nouveauté heure par heure : candidats (et retenus) jamais vus dans les heures précédentes du jour
    vus, vus_r, nouveaute = set(), set(), []
    for h, g in cs.groupby("heure", sort=True):
        k, kr = set(g["cle"]), set(g.loc[g["retenu"], "cle"])
        nouveaute.append({"heure": h, "candidats": len(k), "nouveaux": len(k - vus), "retenus": len(kr),
                          "retenus_nouveaux": len(kr - vus_r), "alertes": int(g["alerte_levee"].sum()),
                          "alertes_nouvelles": len(set(g.loc[g["alerte_levee"], "cle"]) - vus_r)})
        vus |= k
        vus_r |= kr
    # matrice de Jaccard des retenus entre heures
    heures = sorted(cs["heure"].unique())
    ens = {h: set(cs.loc[cs["heure"].eq(h) & cs["retenu"], "cle"]) for h in heures}
    jac = pd.DataFrame([[len(ens[a] & ens[b]) / max(1, len(ens[a] | ens[b])) for b in heures] for a in heures],
                       index=heures, columns=heures)
    return pd.DataFrame(resume), pd.DataFrame(nouveaute), jac


def t_politiques(df: pd.DataFrame, hist: pd.DataFrame | None) -> pd.DataFrame:
    """Volume retenu par politique (par jour Afnic, par heure et par jour certstream) et couverture historique."""
    out = []
    for p in grille_politiques():
        l = dict(p)
        for s, g in df.groupby("source"):
            r = politique(g, p["nom"], p["b02"], p["infra"], p["ml"])
            par = g.assign(r=r).groupby("passage")["r"].sum()
            l[f"{s}_moyenne_par_passage"] = round(par.mean(), 1)
            l[f"{s}_max_par_passage"] = int(par.max())
            l[f"{s}_part_candidats"] = round(r.mean(), 5)
            if s == "certstream":
                l["certstream_distincts_jour"] = int(g.loc[r, "cle"].nunique())
            l[f"{s}_alertes_couvertes"] = round((r & g["alerte_levee"]).sum() / max(1, g["alerte_levee"].sum()), 4)
            l[f"{s}_nom_forte_couverts"] = round((r & g["r_nom"].eq(3)).sum() / max(1, g["r_nom"].eq(3).sum()), 4)
        if hist is not None and not hist.empty:
            for camp, h in hist.groupby("campagne"):
                pos = h[h["positif"]]
                r = politique(pos, p["nom"], p["b02"], p["infra"], p["ml"])
                l[f"hist_{camp}_retenus"] = int(r.sum())
                l[f"hist_{camp}_positifs"] = int(len(pos))
                l[f"hist_{camp}_couverture"] = round(r.mean(), 4) if len(pos) else None
        out.append(l)
    t = pd.DataFrame(out)
    noms = {(n, b, i, ml): lib for lib, n, b, i, ml in NOMMEES}
    t.insert(0, "nommee", [noms.get((r.nom, r.b02, r.infra, r.ml)) for r in t.itertuples()])
    return t


def t_budgets(df: pd.DataFrame, hist: pd.DataFrame | None) -> pd.DataFrame:
    """Budget de k candidats par passage envoyés aux indices coûteux, selon la priorité : ce qui est couvert."""
    out = []
    for s, g in df.groupby("source"):
        ret_tot = g["retenu"].sum()
        for regle in PRIORITES:
            for k in BUDGETS:
                sel = selection_budget(g, "passage", k, regle)
                l = {"source": s, "priorite": regle, "budget_par_passage": k,
                     "envoyes": int(sel.sum()), "part_des_retenus": round(sel.sum() / max(1, ret_tot), 4),
                     "nom_forte_couverts": round((sel & g["r_nom"].eq(3)).sum() / max(1, g["r_nom"].eq(3).sum()), 4),
                     "nom_moyenne_plus_couverts": round((sel & g["r_nom"].ge(2)).sum() / max(1, g["r_nom"].ge(2).sum()), 4),
                     "b02_moyenne_plus_couverts": round((sel & g["r_b02"].ge(2)).sum() / max(1, g["r_b02"].ge(2).sum()), 4),
                     "alertes_couvertes": round((sel & g["alerte_levee"]).sum() / max(1, g["alerte_levee"].sum()), 4),
                     "passages_satures": int((g.assign(r=g["retenu"]).groupby("passage")["r"].sum() > k).sum())}
                out.append(l)
    if hist is not None and not hist.empty and "passage" in hist:
        for camp, h in hist.groupby("campagne"):
            for regle in PRIORITES:
                for k in BUDGETS:
                    sel = selection_budget(h, "passage", k, regle)
                    pos = h["positif"]
                    out.append({"source": f"rejeu_{camp}", "priorite": regle, "budget_par_passage": k,
                                "envoyes": int(sel.sum()), "part_des_retenus": round(sel.sum() / max(1, h["retenu"].sum()), 4),
                                "positifs_couverts": round((sel & pos).sum() / max(1, pos.sum()), 4),
                                "positifs_retenus_ou": round((h["retenu"] & pos).sum() / max(1, pos.sum()), 4)})
    return pd.DataFrame(out)


def t_effet_appoint(df: pd.DataFrame) -> pd.DataFrame:
    """Candidats dont le nom atteint le seuil seul (valeur ≥ 0,90) mais sans alerte : l'indice d'appoint (infra)
    calculé entre dans la moyenne pondérée et la fait passer sous 90 (B06 score-v0.9.0, constaté, pas modifié)."""
    out = []
    for s, g in df.groupby("source"):
        nom90 = g["nom_statut"].eq("calculé") & (g["nom_valeur"] >= 0.9)
        infra = g["infra_statut"].eq("calculé")
        out.append({"source": s, "nom_ge_0_90": int(nom90.sum()), "dont_alerte_levee": int((nom90 & g["alerte_levee"]).sum()),
                    "dont_infra_calcule": int((nom90 & infra).sum()),
                    "nom_ge_0_90_sans_alerte_a_cause_infra": int((nom90 & infra & ~g["alerte_levee"]).sum())})
    return pd.DataFrame(out)


def t_cout(infos: list[dict]) -> pd.DataFrame:
    out = []
    for i in infos:
        for etape, m in i["etapes"].items():
            out.append({"passage": i["passage"], "source": i["source"], "etape": etape, "candidats": i["candidats"],
                        "secondes": round(m["secondes"], 3), "cpu_secondes": round(m["cpu_secondes"], 3),
                        "rss_pic_mo": round(m["rss_pic_mo"], 1), "appels": m["appels"],
                        "us_par_candidat": round(1e6 * m["secondes"] / max(1, i["candidats"]), 1)})
    return pd.DataFrame(out)


def t_alertes_jour(df: pd.DataFrame) -> pd.DataFrame:
    """Le chiffre 2 : alertes levées par jour (Afnic : par fichier quotidien ; certstream : jour dédoublonné)."""
    out = []
    af = df[df["source"].eq("afnic")]
    for p, g in af.groupby("passage"):
        out.append({"source": "afnic", "jour": p.split("_")[1], "candidats": len(g), "retenus": int(g["retenu"].sum()),
                    "notes_positives": int((g["note"] > 0).sum()), "alertes_levees": int(g["alerte_levee"].sum())})
    cs = df[df["source"].eq("certstream")]
    if not cs.empty:
        j = cs.groupby("cle").agg(retenu=("retenu", "any"), alerte=("alerte_levee", "any"), note=("note", "max"))
        out.append({"source": "certstream", "jour": "2026-12-02 (" + str(cs["heure"].nunique()) + " h)",
                    "candidats": len(j), "retenus": int(j["retenu"].sum()), "notes_positives": int((j["note"] > 0).sum()),
                    "alertes_levees": int(j["alerte"].sum())})
    return pd.DataFrame(out)


# ------------------------------------------------------------------ couverture historique (rejeu A07b)
def historique(a) -> None:
    """Relit les sorties du rejeu A07b (pipeline.ecrire) et en fait la même table par candidat que C04.
    Positifs : PROPAGIA (CopyCop) et RRN dont la première observation est en 2022 (réglage) ; RRN 2023-2025 écarté."""
    import sys
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
    import c04_volume as cv
    from eidolon.contract import Alert, Candidate, Evidence, lire_jsonl
    from eidolon.score.regles_v0 import _par_indice  # noqa: F401  (utilisé par resumer)
    from eidolon import pipeline
    from eidolon.contract import Statut
    racine = Path(__file__).resolve().parents[1]
    tables = []
    for camp in ("copycop", "rrn"):
        d = Path(a.rejeu) / camp
        if not (d / "alerts").exists():
            print(f"rejeu {camp} absent de {d} : lancer `python evaluation/rejeu.py {camp}` (A07b, Omar)")
            continue
        for f in sorted((d / "alerts").glob("*.jsonl.gz")):
            jour = f.name[:10]
            if camp == "rrn" and not jour.startswith("2022"):
                continue  # RRN 2023-2025 : réservé à C03
            cands = lire_jsonl(d / "candidates" / f.name, Candidate)
            evs = lire_jsonl(d / "evidence" / f.name, Evidence)
            als = lire_jsonl(f, Alert)
            ret = {e.id_candidat for e in evs if e.indice in pipeline.RAPIDES and e.statut == Statut.CALCULE}
            t = pd.DataFrame(cv.resumer(cands, evs, als, ret, agregats=False))
            t["passage"] = f"{camp}_{jour}"
            t["campagne"] = camp
            tables.append(t)
    if not tables:
        return
    h = pd.concat(tables, ignore_index=True)
    prop = json.load(open(racine / "data" / "evaluation" / "propagia" / "propagia.json", encoding="utf-8"))
    copycop = {a_["url"].split("/")[2].removeprefix("www.") for a_ in prop}
    import csv
    rrn = {l["domaine"].strip().lower()
           for l in csv.DictReader(open(racine / "data" / "rrn_certificats.csv", encoding="utf-8"))}
    h["positif"] = np.where(h["campagne"].eq("copycop"), h["domaine"].isin(copycop), h["domaine"].isin(rrn))
    h = preparer(h)
    sortie = Path(a.sortie) / "tableaux"
    sortie.mkdir(parents=True, exist_ok=True)
    h.drop(columns=["domaine", "nom_cible"]).to_parquet(sortie / "historique_candidats.parquet", index=False)
    print(h.groupby("campagne").agg(candidats=("cle", "size"), positifs=("positif", "sum"),
                                    positifs_retenus=("retenu", lambda s: int((s & h.loc[s.index, "positif"]).sum()))))


def charger_historique(sortie: Path) -> pd.DataFrame | None:
    p = Path(sortie) / "tableaux" / "historique_candidats.parquet"
    return pd.read_parquet(p) if p.exists() else None


# ------------------------------------------------------------------ manifeste
def manifeste(sortie: Path, infos: list[dict], hist) -> dict:
    """Versions, configuration, entrées (SHA-256) et contrôles : de quoi refaire chaque chiffre."""
    import c04_volume as cv
    v = infos[0]["versions"]
    emp = sorted({i["empreinte"] for i in infos})
    acces = (sortie / "ACCES_HEURES_C04.jsonl")
    m = {**{k: v[k] for k in ("c04", "commit", "src_modifie", "contrat", "indices", "score", "b02_ml", "strict",
                              "fichiers", "ressources", "python")},
         "empreintes_passages": emp, "homogene": len(emp) == 1,
         "versions_c04_par_passage": sorted({i["versions"]["c04"] for i in infos}),
         "reseau": "bloqué dans chaque processus (sockets) ; B04 corpus=None → non calculé, aucun site visité",
         "taille_lot": sorted({i["taille_lot"] for i in infos}),
         "entrees": [{"passage": i["passage"], "fichier": i["fichier"], "octets": i["fichier_octets"],
                      "sha256": i["fichier_sha256"], "agregats_seulement": i["agregats_seulement"],
                      "calcule_le": i["calcule_le"]} for i in infos],
         "heures_agregats_seulement": cv.AGREGATS_SEULEMENT, "heures_interdites": cv.INTERDITES,
         "heures_developpement": sorted(cv.DEVELOPPEMENT), "heures_consommees_b01": sorted(cv.CONSOMMEES_B01),
         "acces_journalises": [json.loads(l) for l in acces.read_text().splitlines()] if acces.exists() else [],
         "parite_lots": json.loads((sortie / "parite_lots.json").read_text()) if (sortie / "parite_lots.json").exists() else [],
         "historique": None if hist is None else {
             "source": "rejeu A07b (evaluation/rejeu.py, main) : sorties pipeline.ecrire dans data/evaluation/rejeu/",
             "rrn": "jours 2022 seulement (réglage) ; 2023-2025 non lus (C03)",
             "lignes": {k: int(n) for k, n in hist.groupby("campagne").size().items()},
             "positifs": {k: int(n) for k, n in hist[hist["positif"]].groupby("campagne").size().items()}}}
    (Path(sortie) / "MANIFESTE_C04.json").write_text(json.dumps(m, ensure_ascii=False, indent=1, default=str))
    return m


# ------------------------------------------------------------------ synthèse
def synthese(a) -> None:
    sortie = Path(a.sortie)
    df, infos = charger(sortie)
    hist = charger_historique(sortie)
    t = sortie / "tableaux"
    t.mkdir(parents=True, exist_ok=True)
    tp = t_passages(df, infos)
    # contrôle : la politique (1,1,1,ML) doit redonner exactement « retenu » de la chaîne
    assert politique(df, 1, 1, 1, True).equals(df["retenu"]), "la politique OU simulée diffère de retenir()"
    sorties = {"passages": tp, "forces": t_forces(df), "valeurs": t_valeurs(df), "notes": t_notes(df),
               "recouvrements_source": t_recouvrements(df, "source"),
               "recouvrements_passage": t_recouvrements(df, "passage"),
               "politiques": t_politiques(df, hist), "budgets": t_budgets(df, hist), "cout": t_cout(infos),
               "alertes_jour": t_alertes_jour(df), "effet_appoint": t_effet_appoint(df)}
    manifeste(sortie, infos, hist)
    res, nouv, jac = t_heures(df)
    if not res.empty:
        sorties |= {"heures_recouvrement": res, "heures_nouveaute": nouv}
        jac.to_csv(t / "heures_jaccard_retenus.csv")
    for nom, x in sorties.items():
        x.to_csv(t / f"{nom}.csv", index=False)
        x.to_parquet(t / f"{nom}.parquet", index=False)
    print(f"{len(sorties)} tableaux dans {t}")
    print(sorties["alertes_jour"].groupby("source")[["candidats", "retenus", "alertes_levees"]].describe().T)


# ------------------------------------------------------------------ échantillons C05
def echantillons_c05(a) -> None:
    """Deux échantillons reproductibles (graine fixe) pour la revue humaine : retenus et non retenus.
    Les annotateurs ne voient que le domaine et un identifiant opaque ; scores, indices et méthode restent dans
    un fichier de correspondance privé. Heures « agrégats seulement » exclues ; strates pour couvrir les sources."""
    sortie = Path(a.sortie)
    import c04_volume as cv
    exclues = set(cv.DEVELOPPEMENT) | set(cv.AGREGATS_SEULEMENT)

    choisies = {f"certstream_2026-12-02_{h}" for h in a.heures_certstream} if a.heures_certstream else None

    def admis(i):  # ni heure « agrégats seulement », ni heure examinée pendant le développement de B01/B02
        if i["source"] == "certstream" and choisies is not None and i["passage"] not in choisies:
            return False
        return not i["agregats_seulement"] and not any(i["passage"] == "certstream_" + h.replace("/", "_") for h in exclues)
    df, infos = charger(sortie, colonnes=COLONNES + ["domaine", "nom_cible"], filtre=admis)
    df = df[df["domaine"].notna()].copy()
    rng = np.random.default_rng(a.graine)
    n = a.n
    lots = []
    groupes = (("alerte_levee", df["alerte_levee"]), ("retenu_sans_alerte", df["retenu"] & ~df["alerte_levee"]),
               ("non_retenu", ~df["retenu"]))
    for groupe, m in groupes:
        g = df[m].sort_values(["source", "passage", "cle"])  # ordre fixe avant tirage : reproductible
        parts = []
        sources = sorted(g["source"].unique())
        for s_ in sources:
            gs = g[g["source"].eq(s_)]
            k = min(len(gs), n // len(sources))
            parts.append(gs.iloc[np.sort(rng.choice(len(gs), size=k, replace=False))])
        x = pd.concat(parts)
        x["echantillon"] = groupe
        lots.append(x)
    e = pd.concat(lots).drop_duplicates("cle")
    e = e.iloc[rng.permutation(len(e))].reset_index(drop=True)
    e["id_c05"] = [f"C04-{i:04d}" for i in range(1, len(e) + 1)]
    c = sortie / "c05"
    c.mkdir(parents=True, exist_ok=True)
    aveugle = e[["id_c05", "domaine"]].assign(label="", note="")  # même gabarit que l'annotation B02 (C05)
    aveugle.to_csv(c / "c05_echantillon_aveugle.csv", index=False)
    prive = e[["id_c05", "domaine", "echantillon", "source", "passage", "retenu", "note", "alerte_levee",
               "nom_statut", "nom_force", "nom_valeur", "nom_type", "nom_cible", "b02_statut", "b02_force",
               "b02_valeur", "b02_ml_seul", "infra_statut", "infra_force", "infra_valeur", "infra_faits"]]
    prive.to_csv(c / "c05_correspondance_PRIVE.csv", index=False)
    meta = {"graine": a.graine, "n_par_groupe": n, "lignes": len(e),
            "par_groupe_source": {f"{k[0]}|{k[1]}": int(v) for k, v in e.groupby(["echantillon", "source"]).size().items()},
            "passages_utilises": [i["passage"] for i in infos],
            "exclus": "heures certstream « agrégats seulement » (domaines non écrits) et heures de développement B01/B02 (09, 10, 11, 13)",
            "regle": "annotateurs : fichier aveugle seulement ; ne jamais leur montrer le fichier PRIVE ; "
                     "aucun label négatif automatique ; garder « indéterminé »",
            "poids": "tirage stratifié (alerte levée, retenu sans alerte, non retenu) × source : les proportions ne sont pas celles du flux "
                     "(retenus sur-représentés) ; repondérer par la taille des strates pour toute estimation"}
    meta["tailles_strates"] = {f"{g}|{s_}": int((m & df["source"].eq(s_)).sum())
                               for g, m in groupes for s_ in sorted(df["source"].unique())}
    (c / "c05_echantillon_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print({k: meta[k] for k in ("lignes", "par_groupe_source", "tailles_strates")})


# ------------------------------------------------------------------ rejeu des méthodes de score (audit du scoring)
RANG_STATUT = {"calculé": 0, "absent": 1, "erreur": 2, "non_calculé": 3}


def valeurs_depuis_evidence(ev: pd.DataFrame) -> pd.DataFrame:
    """Evidence compactes → une ligne par candidat, une colonne par indice : la valeur que `regles_v0._par_indice`
    puis `_valeur` donnent au score (calculé : valeur max ; absent : 0 ; erreur, non calculé : None)."""
    e = ev[["cle", "indice", "statut", "valeur"]].copy()
    e["indice"] = e["indice"].astype(str)
    e["statut"] = e["statut"].astype(str)
    e["rang"] = e["statut"].map(RANG_STATUT)
    e["v"] = e["valeur"].fillna(0)
    e = e.sort_values(["cle", "indice", "rang", "v"], ascending=[True, True, True, False])
    e = e.drop_duplicates(["cle", "indice"])
    e["val"] = np.where(e["statut"].eq("calculé"), e["valeur"], np.where(e["statut"].eq("absent"), 0.0, np.nan))
    return e.pivot(index="cle", columns="indice", values="val")


def methodes_score():
    """Les trois méthodes comparées. V0 : `calculer` de production, inchangé. Les deux autres n'existent qu'ici
    (simulation) : aucune n'est branchée dans la chaîne.
    - sans appoint : les indices d'appoint (infra, contenu) sont retirés avant le calcul ;
    - appoint monotone : définition de l'audit du scoring (scripts/scoring_audit/methodes.py, v0_appoint_monotone) :
      un appoint n'entre dans la moyenne que s'il la fait monter, ajouts gloutons par valeur décroissante."""
    from eidolon.score.regles_v0 import calculer, charger_config
    cfg = charger_config()
    appoint = set(cfg["appoint"])

    def v0(val):
        return calculer(val, cfg)

    def sans_appoint(val):
        return calculer({k: v for k, v in val.items() if k not in appoint}, cfg)

    def monotone(val):
        poids = cfg["poids"]
        retenu = {k: v for k, v in val.items() if k not in appoint}
        num = sum(poids[k] * v for k, v in retenu.items() if k in poids and v is not None)
        den = sum(poids[k] for k, v in retenu.items() if k in poids and v is not None)
        for k in sorted((k for k in appoint if (val.get(k) or 0) > 0), key=lambda k: -val[k]):
            if den == 0 or val[k] > num / den:
                retenu[k] = val[k]
                num, den = num + poids[k] * val[k], den + poids[k]
        return calculer(retenu, cfg)
    return cfg, {"v0.9.0": v0, "sans_appoint": sans_appoint, "appoint_monotone": monotone}


def rejouer_scores(val: pd.DataFrame) -> pd.DataFrame:
    """Applique les trois méthodes ; calcul sur les combinaisons distinctes de valeurs (peu nombreuses)."""
    cfg, meth = methodes_score()
    cols = [k for k in cfg["poids"] if k in val.columns]
    v = val.reindex(columns=list(cfg["poids"]))
    combos = v.drop_duplicates()
    res = {}
    for t in combos.itertuples(index=False):
        d = {k: (None if pd.isna(x) else float(x)) for k, x in zip(v.columns, t)}
        res[tuple(None if pd.isna(x) else float(x) for x in t)] = {
            m: f(d) for m, f in meth.items()}
    cles = [tuple(None if pd.isna(x) else float(x) for x in t) for t in v.itertuples(index=False)]
    out = pd.DataFrame(index=v.index)
    for m in meth:
        out[f"note_{m}"] = [res[c][m]["indice_usurpation"] for c in cles]
        out[f"alerte_{m}"] = [bool(res[c][m]["alerte"]) for c in cles]
    out.attrs["combinaisons"] = len(combos)
    out.attrs["indices"] = cols
    return out


def _ordre(df: pd.DataFrame, m: str) -> pd.Index:
    """Classement de la file : alerte d'abord, puis indice d'usurpation, clé en départage (stable)."""
    x = df[[f"alerte_{m}", f"note_{m}"]].assign(c=df.index)
    x = x[x[f"note_{m}"].fillna(0) > 0]
    return x.sort_values([f"alerte_{m}", f"note_{m}", "c"], ascending=[False, False, True]).index


def scores(a) -> None:
    """Compare V0.9.0, sans appoint et appoint monotone sur les Evidence réelles de chaque passage."""
    sortie = Path(a.sortie)
    infos = infos_passages(sortie)
    lignes, rangs, controle = [], [], []
    for i in infos:
        p = i["passage"]
        fe = sortie / "evidence" / f"{p}.parquet"
        if not fe.exists():
            print(f"{p} : pas d'Evidence compactes, ignoré")
            continue
        val = valeurs_depuis_evidence(pd.read_parquet(fe))
        r = rejouer_scores(val)
        # contrôle d'exactitude : le rejeu V0 redonne la note et l'alerte écrites par la chaîne
        t = pd.read_parquet(sortie / "passages" / f"{p}.parquet", columns=["cle", "note", "alerte_levee"]).set_index("cle")
        j = t.join(r, how="outer")
        ok_note = bool(((j["note"] == j["note_v0.9.0"]) | (j["note"].isna() & j["note_v0.9.0"].isna())).all())
        ok_alerte = bool((j["alerte_levee"] == j["alerte_v0.9.0"]).all())
        controle.append({"passage": p, "candidats": len(t), "avec_evidence": len(r), "notes_identiques": ok_note,
                         "alertes_identiques": ok_alerte, "combinaisons": r.attrs["combinaisons"]})
        a0 = r["alerte_v0.9.0"]
        for m in ("sans_appoint", "appoint_monotone"):
            am = r[f"alerte_{m}"]
            changes = (r[f"note_{m}"].fillna(-1) != r["note_v0.9.0"].fillna(-1))
            lignes.append({"passage": p, "source": i["source"], "methode": m, "alertes_v0": int(a0.sum()),
                           f"alertes_methode": int(am.sum()), "conservees": int((a0 & am).sum()),
                           "perdues": int((a0 & ~am).sum()), "gagnees": int((~a0 & am).sum()),
                           "notes_changees": int(changes.sum()),
                           "notes_baissees": int((r[f"note_{m}"].fillna(0) < r["note_v0.9.0"].fillna(0)).sum()),
                           "notes_montees": int((r[f"note_{m}"].fillna(0) > r["note_v0.9.0"].fillna(0)).sum())})
            o0, om = _ordre(r, "v0.9.0"), _ordre(r, m)
            for k in (10, 25, 50, 100, 200):
                s0, sm = set(o0[:k]), set(om[:k])
                rangs.append({"passage": p, "source": i["source"], "methode": m, "k": k,
                              "jaccard_topk": round(len(s0 & sm) / max(1, len(s0 | sm)), 4),
                              "entrants": len(sm - s0), "sortants": len(s0 - sm)})
        r.reset_index().assign(passage=p).to_parquet(sortie / "evidence" / f"{p}.scores.parquet", index=False)
    t = sortie / "tableaux"
    t.mkdir(parents=True, exist_ok=True)
    for nom, x in (("scores_methodes", pd.DataFrame(lignes)), ("scores_classement", pd.DataFrame(rangs)),
                   ("scores_controle_rejeu", pd.DataFrame(controle))):
        x.to_csv(t / f"{nom}.csv", index=False)
    x = pd.DataFrame(lignes)
    if not x.empty:
        print(x.groupby(["source", "methode"])[["alertes_v0", "alertes_methode", "conservees", "perdues", "gagnees"]].sum())
    c = pd.DataFrame(controle)
    print(f"contrôle du rejeu V0 : {int(c['notes_identiques'].sum())}/{len(c)} passages notes identiques, "
          f"{int(c['alertes_identiques'].sum())}/{len(c)} alertes identiques")


# ------------------------------------------------------------------ chiffres clés, chacun avec sa source
def chiffres(a) -> None:
    """Écrit `chiffres_cles.csv` et `evaluation/c04_volume.md` : chaque chiffre avec sa définition et sa source
    (tableau, colonne, filtre). Rien n'est saisi à la main."""
    sortie = Path(a.sortie)
    t = sortie / "tableaux"
    lire = lambda n: pd.read_csv(t / f"{n}.csv")  # noqa: E731
    tp, aj = lire("passages"), lire("alertes_jour")
    af, cs = tp[tp.source.eq("afnic")], tp[tp.source.eq("certstream")]
    man = json.loads((sortie / "MANIFESTE_C04.json").read_text())
    L = []

    def ajout(cle, valeur, definition, source):
        L.append({"chiffre": cle, "valeur": valeur, "definition": definition, "source": source})

    ajout("afnic_jours", len(af), "fichiers quotidiens Afnic traités", "passages.csv, source=afnic")
    ajout("afnic_candidats_par_jour_moyenne", round(af.candidats.mean(), 1), "domaines enregistrables distincts après A07, par fichier", "passages.csv:candidats")
    ajout("afnic_retenus_par_jour_moyenne", round(af.retenus_ou.mean(), 1), "signalés par ≥ 1 indice peu coûteux (OU) = envoyés aux indices coûteux", "passages.csv:retenus_ou")
    ajout("afnic_alertes_levees_total", int(af.alertes_levees.sum()), "Alert.alerte = vrai (indice ≥ 90), 61 jours", "passages.csv:alertes_levees")
    ajout("afnic_alertes_levees_par_jour_moyenne", round(af.alertes_levees.mean(), 2), "idem, moyenne par jour", "passages.csv:alertes_levees")
    ajout("afnic_jours_sans_alerte", int((af.alertes_levees == 0).sum()), "jours sans aucune alerte levée", "passages.csv:alertes_levees")
    if len(cs):
        ajout("certstream_heures", len(cs), "heures du 02/12 traitées", "passages.csv, source=certstream")
        ajout("certstream_noms_lus_par_heure_moyenne", round(cs.noms_lus.mean()), "noms bruts lus par A07", "passages.csv:noms_lus")
        ajout("certstream_candidats_par_heure_moyenne", round(cs.candidats.mean()), "domaines enregistrables distincts par heure", "passages.csv:candidats")
        for nom in ("nom", "b02", "infra"):
            ajout(f"certstream_{nom}_calcule_par_heure_moyenne", round(cs[f"{nom}_calcule"].mean()), f"candidats où {nom} est « calculé »", f"passages.csv:{nom}_calcule")
        ajout("certstream_retenus_par_heure_moyenne", round(cs.retenus_ou.mean()), "OU nom|b02|infra = envoyés aux indices coûteux (B03 réel)", "passages.csv:retenus_ou")
        ajout("certstream_retenus_par_heure_min", int(cs.retenus_ou.min()), "idem, heure la plus basse", "passages.csv:retenus_ou")
        ajout("certstream_retenus_par_heure_max", int(cs.retenus_ou.max()), "idem, heure la plus haute", "passages.csv:retenus_ou")
        ajout("certstream_retenus_sans_infra_par_heure_moyenne", None, "voir politiques.csv « OU sans infra »", "politiques.csv:certstream_moyenne_par_passage")
        ajout("certstream_alertes_levees_par_heure_moyenne", round(cs.alertes_levees.mean(), 1), "alertes levées par heure", "passages.csv:alertes_levees")
        j = aj[aj.source.eq("certstream")]
        if len(j):
            ajout("certstream_jour_candidats_distincts", int(j.candidats.iloc[0]), "domaines distincts sur les heures traitées (dédoublonnés)", "alertes_jour.csv")
            ajout("certstream_jour_retenus_distincts", int(j.retenus.iloc[0]), "retenus distincts sur la journée", "alertes_jour.csv")
            ajout("certstream_jour_alertes_distinctes", int(j.alertes_levees.iloc[0]), "domaines avec ≥ 1 alerte levée dans la journée", "alertes_jour.csv")
        ajout("certstream_secondes_par_heure_moyenne", round(cs.secondes_total.mean()), "temps mur d'une heure de flux (mode par lots, machine de 16 Go)", "passages.csv:secondes_total")
        ajout("certstream_secondes_par_heure_max", round(cs.secondes_total.max()), "idem, heure la plus lente", "passages.csv:secondes_total")
        ajout("certstream_rss_pic_mo_max", int(cs.rss_pic_processus_mo.max()), "pic de mémoire résidente d'un passage", "passages.csv:rss_pic_processus_mo")
        hr = t / "heures_recouvrement.csv"
        if hr.exists():  # volumes horaires cumulés (somme des heures) ≠ domaines uniques sur la fenêtre
            for r in pd.read_csv(hr).itertuples():
                cle = r.ensemble.replace(" ", "_").replace("(", "").replace(")", "").replace("≥", "ge")
                ajout(f"certstream_cumul_horaire[{cle}]", int(r.somme_des_heures), "somme des 23 heures (un domaine vu dans n heures compte n fois)", "heures_recouvrement.csv:somme_des_heures")
                ajout(f"certstream_uniques_fenetre[{cle}]", int(r.distincts_jour), "domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble)", "heures_recouvrement.csv:distincts_jour")
    # erreurs, données manquantes, indices non exécutés (B04, B05) : sur toutes les sources
    for s_, g in (("afnic", af), ("certstream", cs)):
        if not len(g):
            continue
        ajout(f"{s_}_candidats_en_erreur", int(g.candidats_en_erreur.sum()), "candidats avec ≥ 1 Evidence statut « erreur »", "passages.csv:candidats_en_erreur")
        for k in ("nom", "b02", "infra"):
            ajout(f"{s_}_{k}_non_calcule", int(g[f"{k}_non_calcule"].sum()), f"Evidence {k} « non_calculé » (entrée manquante)", f"passages.csv:{k}_non_calcule")
        ajout(f"{s_}_B04_contenu_calcule", int(g.contenu_calcule.sum()), "B04 réellement calculé : 0 attendu (aucune visite, corpus absent)", "passages.csv:contenu_calcule")
        ajout(f"{s_}_B04_non_calcule_entree_manquante", int(g.contenu_non_calcule_entree.sum()), "B04 non calculé, entrée manquante (retenus envoyés)", "passages.csv:contenu_non_calcule_entree")
        ajout(f"{s_}_B05_pas_construit", int(g.visuel_pas_construit.sum()), "B05 indisponible (pas construit sur main) : non évalué", "passages.csv:visuel_pas_construit")
        ajout(f"{s_}_avertissements", int(g.avertissements.sum()), "avertissements journalisés par les passages", "passages.csv:avertissements")
    if len(cs):
        hs = sorted(int(str(h)[-2:]) for h in cs.heure.dropna())
        manq = [f"{h:02d}" for h in range(24) if h not in hs]
        ajout("certstream_fenetre_observation", f"02/12, {len(hs)} heures ; absentes : {', '.join(manq) or 'aucune'}",
              "fenêtre réellement traitée ; l'heure 20 (réservée B01-R3) n'est jamais ouverte ; aucune extrapolation à 24 h", "passages.csv:heure")
    pol = lire("politiques")
    for _, r in pol[pol.nommee.notna()].iterrows():
        ajout(f"politique[{r.nommee}]_certstream_par_heure", r.get("certstream_moyenne_par_passage"), "RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle)", "politiques.csv")
        if "hist_rrn_couverture" in r:
            ajout(f"politique[{r.nommee}]_rrn2022_retenus", r.get("hist_rrn_couverture"), "HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03)", "politiques.csv:hist_rrn_couverture")
    sm = lire("scores_methodes").groupby(["source", "methode"])[["alertes_v0", "alertes_methode", "conservees", "perdues", "gagnees"]].sum()
    for (s_, m), r in sm.iterrows():
        for c in r.index:
            ajout(f"score[{m}]_{s_}_{c}", int(r[c]), "RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production)", "scores_methodes.csv")
    ea = lire("effet_appoint")
    for _, r in ea.iterrows():
        ajout(f"{r.source}_nom_ge_0_90_sans_alerte_a_cause_infra", int(r.nom_ge_0_90_sans_alerte_a_cause_infra),
              "nom ≥ 0,90 (alerte seule) mais infra calculé fait passer la moyenne sous 90", "effet_appoint.csv")
    df = pd.DataFrame(L)
    df.to_csv(t / "chiffres_cles.csv", index=False)
    f_ = df.loc[df.chiffre.eq("certstream_fenetre_observation"), "valeur"]
    fen = "aucune heure" if f_.empty else str(f_.iloc[0]) + (
        " — **définitif**." if str(f_.iloc[0]).endswith("absentes : 20") else
        " — **PARTIEL : calcul en cours, heures manquantes livrées ensuite.** L'heure 20 n'est jamais ouverte.")
    lignes = [f"# C04 : volumes de la chaîne T02 sur données réelles (chiffres générés)",
              "", f"Généré par `evaluation/c04_volume.py chiffres` depuis `{sortie.name}/tableaux/`. Commit évalué : "
              f"`{man['commit'][:7]}` ; score `{man['score']['version']}` ; indices {man['indices']}. Mode strict, réseau bloqué, "
              "B04 sans visite (non calculé), B05 pas construit.", "",
              f"**Fenêtre d'observation.** Afnic : 61 jours, définitif. Certstream : {fen}", "",
              "Nature des chiffres : MESURÉ (sortie de la chaîne de production) sauf mention RECALCULÉ (autre règle appliquée aux mêmes "
              "Evidence réelles, hors production) ou HISTORIQUE EXPLORATOIRE (rejeu A07b, non validé). Rien ici ne dépend de B04/B05.", "",
              "| chiffre | valeur | définition | source |", "|---|---|---|---|"]
    lignes += [f"| `{r.chiffre}` | {'' if pd.isna(r.valeur) else r.valeur} | {r.definition} | `{r.source}` |" for r in df.itertuples()]
    lignes += ["", "Compte rendu, limites et méthode : `COMPTE_RENDU_C04` (hors dépôt) et `notebooks/C04_pipeline_evaluation.ipynb`."]
    (Path(__file__).resolve().parent / "c04_volume.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(df.to_string())


# ------------------------------------------------------------------ C05, lot 2 : alertes gagnées par l'appoint monotone
def c05_lot2(a) -> None:
    """Extension de l'échantillon C05 : TOUTES les alertes que l'appoint monotone ajoute à V0.9.0 (heures avec noms),
    dédoublonnées (entre heures et avec le lot 1), mêlées à autant de domaines « retenu sans alerte » et « non retenu »
    tirés au hasard (graine fixe), pour que le lot ne révèle pas leur origine. Identifiants à la suite du lot 1."""
    import c04_volume as cv
    sortie = Path(a.sortie)
    c = sortie / "c05"
    lot = getattr(a, "lot", None) or "lot2"
    # lots déjà constitués (lot 1, et lot 2a pour un lot 2b) : jamais un domaine deux fois, identifiants à la suite
    anciens = [pd.read_csv(f) for f in sorted(c.glob("c05_*correspondance_PRIVE.csv"))
               if f.name != f"c05_{lot}_correspondance_PRIVE.csv"]
    lot1 = pd.concat(anciens, ignore_index=True)
    deja = set(lot1["domaine"])
    infos = [i for i in infos_passages(sortie) if not i["agregats_seulement"]
             and (i["source"] == "afnic" or i["passage"][-5:].replace("_", "/") not in
                  {h[-5:] for h in cv.INTERDITES})]
    lignes = []
    for i in infos:
        p = i["passage"]
        fs = sortie / "evidence" / f"{p}.scores.parquet"
        if not fs.exists():
            continue
        s = pd.read_parquet(fs, columns=["cle", "alerte_v0.9.0", "alerte_appoint_monotone", "note_v0.9.0", "note_appoint_monotone"])
        t = pd.read_parquet(sortie / "passages" / f"{p}.parquet",
                            columns=["cle", "domaine", "retenu", "alerte_levee", "nom_valeur", "infra_statut", "infra_force"])
        d = t.merge(s, on="cle")
        d["passage"], d["source"] = p, i["source"]
        d["heure_dev"] = i["source"] == "certstream" and any(p.endswith(h[-2:]) for h in cv.DEVELOPPEMENT)
        d["heure_consommee_b01"] = i["source"] == "certstream" and any(p.endswith(h[-2:]) for h in cv.CONSOMMEES_B01)
        lignes.append(d)
    d = pd.concat(lignes, ignore_index=True)
    gagnees = d[d["alerte_appoint_monotone"] & ~d["alerte_v0.9.0"]].sort_values(["domaine", "passage"])
    gagnees = gagnees.drop_duplicates("domaine")
    gagnees = gagnees[~gagnees["domaine"].isin(deja)].assign(strate_lot2="alerte_gagnee_monotone")
    graine = a.graine + {"lot2": 2, "lot2a": 2, "lot2b": 3}.get(lot, 4)
    rng = np.random.default_rng(graine)
    exclus = deja | set(gagnees["domaine"])
    base = d[~d["heure_dev"] & ~d["domaine"].isin(exclus)].drop_duplicates("domaine").sort_values("domaine")
    k = len(gagnees)
    gagnees = gagnees.assign(taille_strate=k, probabilite_inclusion=1.0)  # recensement : toutes les alertes gagnées
    leurres, tailles = [], {"alerte_gagnee_monotone": k}
    for nom, m in (("retenu_sans_alerte", base["retenu"] & ~base["alerte_levee"] & ~base["alerte_appoint_monotone"]),
                   ("non_retenu", ~base["retenu"])):
        g = base[m]
        n_ = min(k, len(g))
        tailles[nom] = int(len(g))
        leurres.append(g.iloc[np.sort(rng.choice(len(g), size=n_, replace=False))].assign(
            strate_lot2=nom, taille_strate=len(g), probabilite_inclusion=n_ / max(1, len(g))))
    e = pd.concat([gagnees] + leurres, ignore_index=True)
    e = e.iloc[rng.permutation(len(e))].reset_index(drop=True)
    debut = int(lot1["id_c05"].str[4:].astype(int).max()) + 1
    e["id_c05"] = [f"C04-{debut + j:04d}" for j in range(len(e))]
    e[["id_c05", "domaine"]].assign(label="", note="").to_csv(c / f"c05_{lot}_aveugle.csv", index=False)
    e[["id_c05", "domaine", "strate_lot2", "source", "passage", "heure_dev", "heure_consommee_b01", "retenu", "alerte_levee",
       "note_v0.9.0", "note_appoint_monotone", "nom_valeur", "infra_statut", "infra_force",
       "taille_strate", "probabilite_inclusion"]].to_csv(c / f"c05_{lot}_correspondance_PRIVE.csv", index=False)
    _probabilites_lot1(c)
    meta = {"lot": lot, "graine": graine, "lignes": len(e), "id_premier_dernier": [e["id_c05"].iloc[0], e["id_c05"].iloc[-1]] if len(e) else [],
            "exclus_deja_annotes": f"{len(deja)} domaines des lots précédents", "alertes_gagnees_distinctes": int(len(gagnees)),
            "tailles_strates": tailles,
            "unite": "domaine distinct (toutes heures avec noms et jours Afnic, hors heures de développement pour les leurres)",
            "alertes_gagnees_avant_dedoublonnage": int((d["alerte_appoint_monotone"] & ~d["alerte_v0.9.0"]).sum()),
            "deja_dans_lots_precedents": int(d.loc[d["alerte_appoint_monotone"] & ~d["alerte_v0.9.0"], "domaine"].isin(deja).sum()),
            "dont_heures_developpement": int(gagnees["heure_dev"].sum()),
            "par_strate": e["strate_lot2"].value_counts().to_dict(),
            "passages": sorted(d["passage"].unique().tolist()),
            "regle": "annotateurs : fichier aveugle seulement, même consigne que le lot 1 ; origine (monotone) dans le fichier PRIVE",
            "lecture": "précision des alertes gagnées = proportion de U parmi elles ; heures de développement à lire à part"}
    (c / f"c05_{lot}_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(meta)


def _probabilites_lot1(c: Path) -> None:
    """Probabilité d'inclusion de chaque ligne du lot 1 (fichier séparé : les fichiers du lot 1 restent inchangés).
    Unité = ligne candidat d'un passage ; p = tirés / taille de la strate (groupe × source) de `c05_echantillon_meta.json`."""
    meta = json.loads((c / "c05_echantillon_meta.json").read_text())
    p = pd.read_csv(c / "c05_correspondance_PRIVE.csv", usecols=["id_c05", "echantillon", "source"])
    tires = p.groupby(["echantillon", "source"]).size()
    p["taille_strate"] = [meta["tailles_strates"][f"{g}|{s}"] for g, s in zip(p["echantillon"], p["source"])]
    p["tires"] = [int(tires[(g, s)]) for g, s in zip(p["echantillon"], p["source"])]
    p["probabilite_inclusion"] = p["tires"] / p["taille_strate"]
    p["poids"] = 1 / p["probabilite_inclusion"]
    p.to_csv(c / "c05_probabilites_lot1_PRIVE.csv", index=False)


# ------------------------------------------------------------------ B03 aux frontières (lots, heures)
def b03_frontieres(a) -> None:
    """Vérifie les relations d'infrastructure de B03 aux frontières.

    1. Lots : sur une heure entière, B03 seul est relancé SANS découpage (fenêtre = toute l'heure) et comparé, Evidence par
       Evidence, aux Evidence compactes de la chaîne par lots ; on compte aussi les liens qui franchissent une frontière de lot.
    2. Heures (même nom) : la fenêtre de la chaîne est l'heure. Le vrai code de B03 est relancé sur des candidats allégés
       (domaine, première observation, sans certificat) avec une fenêtre élargie à toutes les heures disponibles, pour
       les étiquettes vues dans plusieurs heures : combien de candidats gagneraient le fait « même nom », ou une rafale.
    3. Heures (certificats) : part des certificats (émetteur, série) vus dans deux heures consécutives.
    Rien n'est modifié : B03 et la chaîne restent tels quels ; ce sont des mesures de sensibilité à la fenêtre."""
    import gzip
    import c04_volume as cv
    from eidolon.contract import Candidate, Observation, Provenance
    from eidolon.indices import infra
    from eidolon.sources import construire_candidats
    from eidolon import config
    cv.bloquer_reseau()
    sortie = Path(a.sortie)
    t = sortie / "tableaux"
    t.mkdir(parents=True, exist_ok=True)
    res = {}

    # 1. lots
    lots = []
    for h in a.heures_lots or []:
        p = f"certstream_2026-12-02_{h}"
        info = json.loads((sortie / "passages" / f"{p}.json").read_text())
        cands, _ = construire_candidats(certstream=[config.CERTSTREAM / "2026-12-02" / f"{h}.jsonl.gz"])
        evs = infra.evaluer_lot(cands, {"calcule_le": "2026-12-02T00:00:00Z", "fenetre": cands})
        ref = pd.read_parquet(sortie / "evidence" / f"{p}.parquet")
        ref = ref[ref["indice"].astype(str).eq("infra")][["cle", "statut", "force", "valeur"]].astype(
            {"statut": str, "force": str}).sort_values("cle").reset_index(drop=True)
        new = pd.DataFrame({"cle": [cv.cle_domaine(e.id_candidat.removeprefix("cand:")) for e in evs],
                            "statut": [cv._sv(e.statut) for e in evs], "force": [cv._sv(e.force) for e in evs],
                            "valeur": [e.valeur for e in evs]}).sort_values("cle").reset_index(drop=True)
        identiques = bool(len(ref) == len(new) and (ref["cle"].values == new["cle"].values).all()
                          and (ref["statut"].values == new["statut"].values).all()
                          and (ref["force"].values == new["force"].values).all()
                          and np.allclose(ref["valeur"].fillna(-1), new["valeur"].fillna(-1)))
        rang = {c.id_candidat: i // info["taille_lot"] for i, c in enumerate(cands)}
        liens = trav = cand_trav = 0
        for e in evs:
            if e.candidats_lies:
                l = [x for x in e.candidats_lies if x in rang]
                n = sum(rang[x] != rang[e.id_candidat] for x in l)
                liens += len(l)
                trav += n
                cand_trav += n > 0
        lots.append({"heure": h, "candidats": len(cands), "taille_lot": info["taille_lot"],
                     "lots": -(-len(cands) // info["taille_lot"]), "evidence_infra": len(evs),
                     "identiques_sans_decoupage": identiques, "liens": liens, "liens_traversant_un_lot": trav,
                     "candidats_avec_lien_hors_de_leur_lot": cand_trav,
                     "infra_calcule": int(sum(cv._sv(e.statut) == "calculé" for e in evs))})
        print(lots[-1])
        del cands, evs
    if lots:
        pd.DataFrame(lots).to_csv(t / "b03_frontieres_lots.csv", index=False)

    # 2. heures, fait « même nom » (vrai code B03 sur candidats allégés)
    infos = [i for i in infos_passages(sortie) if i["source"] == "certstream" and not i["agregats_seulement"]]
    parts = []
    for i in infos:
        d = pd.read_parquet(sortie / "passages" / f"{i['passage']}.parquet",
                            columns=["domaine", "premiere_obs", "infra_statut", "infra_force", "infra_faits"])
        d["heure"] = i["passage"][-2:]
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["etiquette"] = d["domaine"].str.split(".", n=1).str[0]
    d = d[d["etiquette"].str.len() >= infra.ETIQUETTE_MIN]
    multi = d.groupby("etiquette")["heure"].transform("nunique") > 1
    x = d[multi].copy()

    def allege(dom, quand):
        o = Observation(source="certstream", observe_le=quand, precision_date="seconde", nom_hote=dom, ref_brute="c04:allege")
        return Candidate(id_candidat=f"cand:{dom}", domaine_enregistrable=dom, noms_hote=[dom], observations=[o],
                         provenance=Provenance("réel", "C04 : candidat allégé (sans certificat) pour la sensibilité de B03"))
    x["quand"] = pd.to_datetime(x["premiere_obs"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    lignes = []
    # fenêtre « journée » : toutes les heures disponibles, pour ces étiquettes (première observation = la plus ancienne)
    premiere = x.sort_values("quand").drop_duplicates("domaine")
    fen_jour = [allege(r.domaine, r.quand) for r in premiere.itertuples()]
    for h, g in x.groupby("heure"):
        cand_h = [allege(r.domaine, r.quand) for r in g.itertuples()]
        fen_h = cand_h
        ev_h = {e.id_candidat: e for e in infra.evaluer_lot(cand_h, {"calcule_le": "2026-12-03T00:00:00Z", "fenetre": fen_h})}
        ev_j = {e.id_candidat: e for e in infra.evaluer_lot(cand_h, {"calcule_le": "2026-12-03T00:00:00Z", "fenetre": fen_jour})}
        for r in g.itertuples():
            eh, ej = ev_h[f"cand:{r.domaine}"], ev_j[f"cand:{r.domaine}"]
            fh = any(p["fait"] == "meme_etiquette" for p in (eh.details or {}).get("preuves", []))
            fj = any(p["fait"] == "meme_etiquette" for p in (ej.details or {}).get("preuves", []))
            ecart = [p.get("ecart_minimal_minutes") for p in (ej.details or {}).get("preuves", []) if p["fait"] == "meme_etiquette"]
            lignes.append({"heure": h, "meme_nom_dans_l_heure": fh, "meme_nom_sur_la_journee": fj,
                           "rafale_journee": bool(ecart and ecart[0] is not None and ecart[0] <= infra.RAFALE_SECONDES / 60),
                           "force_journee_label_seul": cv._sv(ej.force), "force_heure_label_seul": cv._sv(eh.force),
                           "infra_reel": r.infra_statut, "infra_force_reelle": r.infra_force})
    y = pd.DataFrame(lignes)
    if len(y):
        gagne = y["meme_nom_sur_la_journee"] & ~y["meme_nom_dans_l_heure"]
        h_res = {"heures": sorted(d["heure"].unique().tolist()), "candidats_heures": int(len(d)),
                 "candidats_etiquette_multi_heures": int(len(x)),
                 "gagnent_meme_nom_avec_fenetre_journee": int(gagne.sum()),
                 "dont_infra_absent_dans_la_chaine": int((gagne & y["infra_reel"].eq("absent")).sum()),
                 "dont_rafale_a_cheval_sur_deux_heures": int((gagne & y["rafale_journee"]).sum()),
                 "force_label_seul_relevee_par_la_journee": int((y["force_journee_label_seul"].map(RANG) >
                                                                 y["force_heure_label_seul"].map(RANG)).sum())}
        res["heures_meme_nom"] = h_res
        y.assign(gagne=gagne, gagne_rafale=gagne & y["rafale_journee"]).groupby("heure").agg(
            candidats_etiquette_multi_heures=("heure", "size"), meme_nom_dans_l_heure=("meme_nom_dans_l_heure", "sum"),
            meme_nom_sur_la_journee=("meme_nom_sur_la_journee", "sum"), gagnent=("gagne", "sum"),
            gagnent_avec_rafale=("gagne_rafale", "sum")).to_csv(t / "b03_frontieres_heures_par_heure.csv")
        print(h_res)

    # 3. heures, certificats partagés entre heures consécutives
    heures = sorted({i["passage"][-2:] for i in infos_passages(sortie) if i["source"] == "certstream"})
    def certs(h):
        out = set()
        with gzip.open(config.CERTSTREAM / "2026-12-02" / f"{h}.jsonl.gz", "rt", encoding="utf-8") as f:
            for ligne in f:
                try:
                    j = json.loads(ligne)
                    if j.get("emetteur") and j.get("serie"):
                        out.add((j["emetteur"], j["serie"]))
                except (json.JSONDecodeError, AttributeError):
                    continue
        return out
    paires = []
    for h1, h2 in zip(heures, heures[1:]):
        if int(h2) != int(h1) + 1 or f"2026-12-02/{h1}" in cv.INTERDITES or f"2026-12-02/{h2}" in cv.INTERDITES:
            continue
        c1, c2 = certs(h1), certs(h2)
        paires.append({"heures": f"{h1}-{h2}", "certificats_h1": len(c1), "certificats_h2": len(c2),
                       "communs": len(c1 & c2), "part_de_h2": round(len(c1 & c2) / max(1, len(c2)), 6)})
        print(paires[-1])
    if paires:
        pd.DataFrame(paires).to_csv(t / "b03_frontieres_certificats.csv", index=False)
        res["certificats_heures_consecutives"] = paires
    ancien = json.loads((t / "b03_frontieres.json").read_text()) if (t / "b03_frontieres.json").exists() else {}
    if not lots and (t / "b03_frontieres_lots.csv").exists():  # volet 1 non relancé : on garde le résultat écrit
        lots = pd.read_csv(t / "b03_frontieres_lots.csv", dtype={"heure": str}).to_dict("records")
    res = {**ancien, **res, "lots": lots}
    (t / "b03_frontieres.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
