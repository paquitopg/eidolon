"""Génère le scénario FICTIF D04 (Bluesky) dans tests/fixtures/bluesky/. Déterministe (graine fixe).

    python -I scripts/generer_fixtures_bluesky.py [--sortie tests/fixtures/bluesky]

Tout est inventé : DID `did:plc:fictif…`, domaines `fictif-….fr`, textes. Aucune donnée réelle, aucun accès réseau.
Fichiers :
- jetstream_fictif.jsonl : messages Jetstream V2 (scénario principal, avec bruit hors périmètre) ;
- jetstream_insuffisant.jsonl : cas « données insuffisantes » ;
- alertes_fictives.jsonl (S7), second_axe_fictif.jsonl (S8), liste_analyste_fictive.txt : entrées de la watchlist ;
- VERITE_TERRAIN.md : ce que le scénario contient (pour lire la démo ; jamais une entrée du moteur).
"""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
GRAINE = 20261203
DEBUT = datetime(2026, 11, 20, 7, 0, tzinfo=timezone.utc)
D1, D2, D3, D4, D5 = ("fictif-veille-souveraine.fr", "fictif-journal-libre.fr", "fictif-quotidien-patriote.fr",
                      "fictif-actu-continentale.fr", "fictif-gazette-sans-partage.fr")
NOTE = "Scénario fictif D04 (Bluesky) : comptes, domaines et publications inventés."
_B32 = "abcdefghijklmnopqrstuvwxyz234567"


def did(rng):
    return "did:plc:fictif" + "".join(rng.choice(_B32) for _ in range(18))


def tid(rng):
    return "3l" + "".join(rng.choice(_B32) for _ in range(11))


def iso(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Flux:
    def __init__(self, rng):
        self.rng, self.seq, self.msgs = rng, 24_000_000_000, []

    def _env(self, t, payload):
        self.seq += self.rng.randint(1, 50)
        payload = {"did": payload.pop("did"), "seq": self.seq,
                   "time": iso(t + timedelta(milliseconds=self.rng.randint(200, 1800))), **payload}
        self.msgs.append((t, {"$type": "message", "payload": payload}))

    def post(self, t, compte, texte="", url=None, mode="embed", rkey=None, cid=None):
        rkey = rkey or tid(self.rng)
        record = {"$type": "app.bsky.feed.post", "text": texte, "createdAt": iso(t), "langs": ["fr"]}
        if url and mode in ("embed", "les_deux"):
            record["embed"] = {"$type": "app.bsky.embed.external",
                               "external": {"uri": url, "title": "Titre fictif", "description": ""}}
        if url and mode in ("facette", "les_deux"):
            affiche = url.split("://", 1)[1][:24] + "..."
            record["text"] = (texte + " " + affiche).strip()
            debut = len((texte + " ").encode()) if texte else 0
            record["facets"] = [{"index": {"byteStart": debut, "byteEnd": debut + len(affiche.encode())},
                                 "features": [{"$type": "app.bsky.richtext.facet#link", "uri": url}]}]
        if url and mode == "texte":
            record["text"] = (texte + " " + url).strip()
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte,
                      "operation": "create", "collection": "app.bsky.feed.post", "rkey": rkey,
                      "rev": tid(self.rng), "cid": cid or "bafyfictif" + tid(self.rng), "record": record})
        return rkey

    def republier(self, t, compte, auteur, rkey_orig):
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte,
                      "operation": "create", "collection": "app.bsky.feed.repost", "rkey": tid(self.rng),
                      "rev": tid(self.rng), "cid": "bafyfictif" + tid(self.rng),
                      "record": {"$type": "app.bsky.feed.repost", "createdAt": iso(t),
                                 "subject": {"uri": f"at://{auteur}/app.bsky.feed.post/{rkey_orig}",
                                             "cid": "bafyfictif" + tid(self.rng)}}})

    def citer(self, t, compte, auteur, rkey_orig, texte, url=None):
        record = {"$type": "app.bsky.feed.post", "text": texte, "createdAt": iso(t), "langs": ["fr"]}
        cite = {"$type": "app.bsky.embed.record",
                "record": {"uri": f"at://{auteur}/app.bsky.feed.post/{rkey_orig}", "cid": "bafyfictif" + tid(self.rng)}}
        if url:
            record["text"] = f"{texte} {url}"
            record["embed"] = {"$type": "app.bsky.embed.recordWithMedia", "record": cite,
                               "media": {"$type": "app.bsky.embed.external",
                                         "external": {"uri": url, "title": "", "description": ""}}}
        else:
            record["embed"] = cite
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte,
                      "operation": "create", "collection": "app.bsky.feed.post", "rkey": tid(self.rng),
                      "rev": tid(self.rng), "cid": "bafyfictif" + tid(self.rng), "record": record})

    def supprimer(self, t, compte, rkey):
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte,
                      "operation": "delete", "collection": "app.bsky.feed.post", "rkey": rkey, "rev": tid(self.rng)})

    def mettre_a_jour(self, t, compte, rkey, url):
        record = {"$type": "app.bsky.feed.post", "text": "Lien corrigé", "createdAt": iso(t), "langs": ["fr"],
                  "embed": {"$type": "app.bsky.embed.external", "external": {"uri": url, "title": "", "description": ""}}}
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte,
                      "operation": "update", "collection": "app.bsky.feed.post", "rkey": rkey,
                      "rev": tid(self.rng), "cid": "bafyfictif" + tid(self.rng), "record": record})

    def like(self, t, compte):
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": compte, "operation": "create",
                      "collection": "app.bsky.feed.like", "rkey": tid(self.rng), "rev": tid(self.rng),
                      "cid": "bafyfictif" + tid(self.rng),
                      "record": {"$type": "app.bsky.feed.like", "createdAt": iso(t)}})

    def compte_supprime(self, t, compte):
        self._env(t, {"$type": "network.bsky.jetstream.subscribeEvents#account", "did": compte,
                      "account": {"active": False, "status": "deleted"}})

    def lignes(self, doublons=()):
        ordre = sorted(self.msgs, key=lambda x: x[1]["payload"]["seq"])
        out = [json.dumps(m, ensure_ascii=False, separators=(",", ":")) for _, m in ordre]
        for i in doublons:  # rejeu après reconnexion : curseur inclusif, livraison au moins une fois
            out.insert(i + 1, out[i])
        return out


def scenario(rng):
    f = Flux(rng)
    verite = []
    # G1 : amplification rapide, 5 comptes, 8 URL (D1, D2), 1 à 8 s après le premier.
    g1 = [did(rng) for _ in range(5)]
    g4 = [did(rng) for _ in range(4)]   # republient en rafale : ne doivent PAS former un réseau de co-partage
    t = DEBUT
    for k in range(8):
        dom = D1 if k % 2 == 0 else D2
        url = f"https://{dom}/2026/11/20/dossier-{k + 1}"
        t += timedelta(minutes=rng.randint(18, 40))
        ordre = rng.sample(g1, len(g1))
        for i, c in enumerate(ordre):
            dt = 0 if i == 0 else rng.uniform(1, 8)
            variante = url + ("?utm_source=bsky&utm_medium=social" if i == 2 else "")
            variante = variante.replace("https://", "https://www.") if i == 3 else variante
            texte = "Ce qu'ils ne veulent pas que vous sachiez, partagez" if i < 3 else "À lire"
            rk = f.post(t + timedelta(seconds=dt), c, texte, variante, mode=rng.choice(["embed", "facette", "les_deux"]))
            if i == 0:
                for j, r in enumerate(g4):
                    f.republier(t + timedelta(seconds=2 + j * rng.uniform(.5, 2)), r, c, rk)
    verite.append(f"G1 amplification rapide : 5 comptes, 8 URL de {D1} et {D2}, délais 1-8 s ; 3 comptes "
                  "publient le même texte (copier-coller).")
    verite.append("G4 republications natives : 4 comptes republient le premier message G1 en 2-8 s ; exclus des tests "
                  "de coordination (pas des partages indépendants), visibles dans le biparti et la chronologie.")
    # G2 : relais plus lents, 4 comptes, 6 URL de D3, 35 à 50 s après le premier.
    g2 = [did(rng) for _ in range(4)]
    t = DEBUT + timedelta(minutes=15)
    for k in range(6):
        url = f"https://{D3}/articles/{1000 + k}"
        t += timedelta(minutes=rng.randint(25, 50))
        for i, c in enumerate(g2):
            f.post(t + timedelta(seconds=0 if i == 0 else rng.uniform(35, 50) * i / 1.5), c, "", url)
    verite.append(f"G2 relais lents : 4 comptes, 6 URL de {D3}, délais 23-100 s (visibles à 60/300 s, pas à 10 s).")
    # G3 : comptes ordinaires qui partagent une actualité commune (3 URL de D4), à des heures dispersées.
    g3 = [did(rng) for _ in range(12)]
    supprimable = None
    for k in range(3):
        url = f"https://{D4}/actualite/grand-titre-{k + 1}"
        t0 = DEBUT + timedelta(hours=1 + 2 * k)
        for c in g3:
            if rng.random() < .85:
                rk = f.post(t0 + timedelta(seconds=rng.expovariate(1 / 2400)), c, "Intéressant", url, mode="texte")
                supprimable = supprimable or (c, rk, t0)
    verite.append(f"G3 actualité commune : 12 comptes, 3 URL de {D4}, délais dispersés (moyenne 40 min).")
    # Isolés : 6 comptes, 1 ou 2 URL propres.
    isoles = [did(rng) for _ in range(6)]
    for j, c in enumerate(isoles):
        for k in range(rng.randint(1, 2)):
            f.post(DEBUT + timedelta(minutes=rng.randint(0, 600)), c, "", f"https://{rng.choice([D1, D2, D3])}/billet/{j}-{k}")
    verite.append("Isolés : 6 comptes, URL non partagées par d'autres.")
    # Bruit hors périmètre, cas limites.
    autres = [did(rng) for _ in range(30)]
    for i in range(400):
        tt = DEBUT + timedelta(seconds=rng.randint(0, 11 * 3600))
        c = rng.choice(autres + g3)
        r = rng.random()
        if r < .45:
            f.like(tt, c)
        elif r < .8:
            f.post(tt, c, "Bonne journée à tous")
        elif r < .95:
            f.post(tt, c, "", f"https://media-sans-rapport-{i % 7}.example.org/page/{i}")
        else:
            f.post(tt, c, f"Quelqu'un a lu {D1} ? je ne mets pas de lien")  # mention sans lien
    f.post(DEBUT + timedelta(hours=3), autres[0], f"Lien tronqué https://{D2}/2026/11/20/dossi...")
    f.post(DEBUT + timedelta(hours=3, minutes=5), autres[1], "", f"https://raccourci-fictif.example/xyz")
    # Suppression d'une publication G3, mise à jour d'une publication, suppression d'un compte isolé.
    c, rk, t0 = supprimable
    f.citer(t0 + timedelta(minutes=30), autres[3], c, rk, "Je cite sans ajouter de lien")
    f.citer(t0 + timedelta(minutes=31), autres[4], c, rk, "Je cite et j'ajoute le lien",
            url=f"https://{D4}/actualite/grand-titre-1")
    f.republier(t0 + timedelta(minutes=32), autres[5], autres[6], "3lzzzzzzzzzzz")  # original inconnu localement
    f.post(DEBUT + timedelta(hours=5), autres[7], "", f"https://{D3}/articles/antidate")
    f.msgs[-1][1]["payload"]["record"]["createdAt"] = iso(DEBUT - timedelta(days=3))  # date déclarée antidatée
    f.supprimer(t0 + timedelta(hours=1), c, rk)
    rk2 = f.post(DEBUT + timedelta(hours=4), autres[2], "", "https://media-sans-rapport-1.example.org/x")
    f.mettre_a_jour(DEBUT + timedelta(hours=4, minutes=2), autres[2], rk2, f"https://{D2}/billet/mise-a-jour")
    f.compte_supprime(DEBUT + timedelta(hours=10), isoles[0])
    verite.append("Citations : une citation sans lien d'une publication G3 (puis supprimée avec elle), une "
                  "citation avec son propre lien ; une republication d'un original inconnu (non rattachée) ; "
                  "une publication antidatée de 3 jours (date exclue des tests).")
    verite.append("Bruit : likes, posts sans lien, liens hors watchlist, mention sans lien, URL tronquée, "
                  "raccourcisseur ; 1 suppression de publication, 1 mise à jour, 1 compte supprimé, doublons de rejeu.")
    n = len(f.msgs)
    return f.lignes(doublons=sorted(rng.sample(range(n - 20), 5), reverse=True)), verite


def insuffisant(rng):
    f = Flux(rng)
    comptes = [did(rng) for _ in range(3)]
    for i, c in enumerate(comptes):
        f.post(DEBUT + timedelta(seconds=3 * i), c, "", f"https://{D1}/2026/11/20/unique")
    f.post(DEBUT + timedelta(hours=2), comptes[0], "", f"https://{D2}/autre")
    return f.lignes()


def entrees_watchlist(sortie: Path):
    import sys
    sys.path.insert(0, str(RACINE / "src"))
    from eidolon.contract import Alert, Provenance, ecrire_jsonl
    prov = Provenance(nature="fictif", note=NOTE)
    alertes = [Alert(id_alerte=f"alert:{d}:score-c1.0.0", id_candidat=f"cand:{d}", jour_alerte="2026-11-19",
                     alerte=lev, ids_evidence=[], provenance=prov)
               for d, lev in ((D1, True), (D4, True), (D5, True), ("fictif-non-leve.fr", False))]
    ecrire_jsonl(sortie / "alertes_fictives.jsonl", alertes)
    s8 = [{"id_candidat": f"cand:{D2}", "id_alerte": f"alert:{D2}:score-c1.0.0", "jour_alerte": "2026-11-19",
           "version": "s8-0.1.0", "note": 61.0, "dossier": True, "seuil": 56.25, "familles": 2,
           "contributions": {"B02": 31.0, "B03": 30.0}, "valeurs": {}, "evaluees": [], "inconnues": [],
           "hors_chaine": [], "borne_haute": 61.0},
          {"id_candidat": "cand:fictif-sans-dossier.fr", "id_alerte": "alert:fictif-sans-dossier.fr:score-c1.0.0",
           "jour_alerte": "2026-11-19", "version": "s8-0.1.0", "note": 20.0, "dossier": False, "seuil": 56.25,
           "familles": 1, "contributions": {"B02": 20.0}, "valeurs": {}, "evaluees": [], "inconnues": [],
           "hors_chaine": [], "borne_haute": 20.0}]
    (sortie / "second_axe_fictif.jsonl").write_text("".join(json.dumps(x) + "\n" for x in s8), encoding="utf-8")
    (sortie / "liste_analyste_fictive.txt").write_text(
        f"# Liste historique FICTIVE fournie par l'analyste (un domaine par ligne)\nWWW.{D3.upper()}.\n{D1}\n",
        encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie", type=Path, default=RACINE / "tests" / "fixtures" / "bluesky")
    a = p.parse_args()
    a.sortie.mkdir(parents=True, exist_ok=True)
    rng = random.Random(GRAINE)
    lignes, verite = scenario(rng)
    (a.sortie / "jetstream_fictif.jsonl").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    (a.sortie / "jetstream_insuffisant.jsonl").write_text("\n".join(insuffisant(rng)) + "\n", encoding="utf-8")
    entrees_watchlist(a.sortie)
    (a.sortie / "VERITE_TERRAIN.md").write_text(
        "# Scénario FICTIF D04 — ce qu'il contient\n\n" + NOTE + " Sert à lire la démonstration et à tester le "
        "moteur ; jamais une entrée du moteur.\n\n" + "\n".join(f"- {v}" for v in verite) +
        f"\n- Watchlist attendue : {D1} (S7 + analyste), {D2} (S8), {D3} (analyste), {D4} (S7), {D5} (S7, aucun partage).\n"
        "- Cas « données insuffisantes » : jetstream_insuffisant.jsonl (3 comptes, 1 URL commune).\n",
        encoding="utf-8")
    print(f"{len(lignes)} messages Jetstream fictifs écrits dans {a.sortie}")


if __name__ == "__main__":
    main()
