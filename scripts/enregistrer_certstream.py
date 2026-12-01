"""Enregistre le flux certstream local en fichiers horaires rejouables.

Usage :
    python scripts/enregistrer_certstream.py [ws://127.0.0.1:8090/] [data/certstream]

Une ligne JSON par certificat dans <dossier>/AAAA-MM-JJ/HH.jsonl.gz (heure UTC de
réception), fermée au changement d'heure : une coupure ne perd que l'heure ouverte.
Champs : recu, domaines, not_before, emetteur, journal, serie. Chaque certificat n'est
gardé qu'à sa première apparition (même émetteur et même numéro de série, donc aussi le
précertificat et le certificat final, vus dans plusieurs journaux) : le flux brut fait
~21 Go/jour compressés. `journal` est celui de la première apparition. Dépendance : websockets.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path


def ligne(message: dict) -> dict | None:
    """Champs gardés d'un message certstream, ou None si ce n'est pas un certificat."""
    if message.get("message_type") != "certificate_update":
        return None
    d = message["data"]
    c = d["leaf_cert"]
    return {
        "recu": d["seen"],
        "domaines": c["all_domains"],
        "not_before": c["not_before"],
        "emetteur": c["issuer"]["aggregated"],
        "journal": d["source"]["url"],
        "serie": c["serial_number"],
    }


class Dedoublonneur:
    """Clés vues pendant l'heure courante et la précédente.

    shortcut: un doublon vu plus de 2 h après la première apparition passe ; en pratique les
    journaux intègrent en quelques minutes. Agrandir la fenêtre si l'analyse en trouve beaucoup.
    """

    def __init__(self):
        self.heure, self.courant, self.precedent = None, set(), set()

    def nouveau(self, l: dict, heure: str) -> bool:
        if heure != self.heure:
            self.heure, self.precedent, self.courant = heure, self.courant, set()
        cle = (l["emetteur"], l["serie"])
        if cle in self.courant or cle in self.precedent:
            return False
        self.courant.add(cle)
        return True


class Rotation:
    """Fichier gzip ouvert pour l'heure UTC courante."""

    def __init__(self, dossier: Path):
        self.dossier, self.heure, self.f, self.n = dossier, None, None, 0

    def ecrire(self, l: dict, maintenant: datetime) -> None:
        heure = maintenant.strftime("%Y-%m-%d/%H")
        if heure != self.heure:
            self.fermer()
            chemin, k = self.dossier / f"{heure}.jsonl.gz", 0
            chemin.parent.mkdir(parents=True, exist_ok=True)
            # Relance dans la même heure : nouveau fichier, l'ancien peut être tronqué par l'arrêt.
            while chemin.exists():
                k += 1
                chemin = self.dossier / f"{heure}.{k}.jsonl.gz"
            self.f, self.heure, self.n = gzip.open(chemin, "wt", encoding="utf-8"), heure, 0
        self.f.write(json.dumps(l, ensure_ascii=False) + "\n")
        self.n += 1

    def fermer(self) -> None:
        if self.f:
            self.f.close()
            print(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {self.heure} : {self.n} certificats", flush=True)
            self.f = None


async def enregistrer(url: str, dossier: Path) -> None:
    import websockets

    rot, dedup, attente = Rotation(dossier), Dedoublonneur(), 1
    # SIGTERM annule la tâche : le bloc finally ferme proprement le fichier de l'heure.
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    try:
        while True:
            try:
                async with websockets.connect(url, max_size=None, ping_interval=30) as ws:
                    attente = 1
                    async for brut in ws:
                        l = ligne(json.loads(brut))
                        maintenant = datetime.now(timezone.utc)
                        if l and dedup.nouveau(l, maintenant.strftime("%Y-%m-%d/%H")):
                            rot.ecrire(l, maintenant)
            except (OSError, websockets.ConnectionClosed) as e:
                print(f"déconnecté ({e}), reconnexion dans {attente} s", file=sys.stderr, flush=True)
                await asyncio.sleep(attente)
                attente = min(attente * 2, 60)
    finally:
        rot.fermer()


if __name__ == "__main__":
    asyncio.run(enregistrer(sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8090/",
                            Path(sys.argv[2] if len(sys.argv) > 2 else "data/certstream")))
