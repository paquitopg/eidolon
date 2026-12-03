"""python scripts/collecter_coordination.py alertes.jsonl.gz dossier_flux corpus.json --collecte-le ISO_UTC
Flux fictifs uniquement : dossier_flux/<domaine>.xml.
"""
import argparse
import json
from pathlib import Path
from eidolon.contract import Alert, lire_jsonl
from eidolon.coordination.collecte_rss import construire_corpus, MAX_OCTETS

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("alertes",type=Path)
    p.add_argument("flux",type=Path)
    p.add_argument("sortie",type=Path)
    p.add_argument("--collecte-le",required=True)
    a = p.parse_args()
    def lire(d):
        chemin = a.flux / (d+".xml")
        if not chemin.is_file():
            return None
        with chemin.open("rb") as f:
            return f.read(MAX_OCTETS+1)
    corpus = construire_corpus(lire_jsonl(a.alertes,Alert),lire,collecte_le=a.collecte_le)
    a.sortie.parent.mkdir(parents=True,exist_ok=True)
    a.sortie.write_text(json.dumps(corpus,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"{len(corpus['domaines_signales'])} domaines signalés, {len(corpus['publications'])} publications fictives")
if __name__ == "__main__":
    main()
