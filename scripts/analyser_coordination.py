"""python scripts/analyser_coordination.py corpus.json graphe.json [--nli]"""
import argparse
import json
from pathlib import Path
from eidolon.coordination.pipeline import analyser, ControleNLI
from eidolon.coordination.similarite import ConfigSimilarite
from eidolon.coordination.graphe import Config

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("sortie", type=Path)
    p.add_argument("--nli", action="store_true")
    p.add_argument("--lexical-only", action="store_true")
    p.add_argument("--lexical", type=float, default=.99)
    p.add_argument("--semantique", type=float, default=.96)
    p.add_argument("--fenetre", type=float, default=3600)
    p.add_argument("--tau", type=float, default=600)
    p.add_argument("--minimum", type=int, default=3)
    p.add_argument("--permutations", type=int, default=999)
    a = p.parse_args()
    d = json.loads(a.corpus.read_text(encoding="utf-8"))
    g = analyser(d["publications"], domaines_signales=d["domaines_signales"],
                 provenance=d["provenance"],
                 similarite=ConfigSimilarite(a.lexical,a.semantique),
                 graphe=Config(fenetre_secondes=a.fenetre,tau_secondes=a.tau,
                               minimum_contenus=a.minimum,permutations=a.permutations),
                 encodeur=False if a.lexical_only else None,
                 contradiction=ControleNLI() if a.nli else None)
    a.sortie.parent.mkdir(parents=True, exist_ok=True)
    a.sortie.write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"{len(g['nodes'])} sites, {len(g['edges'])} liens, {len(g['communities'])} communautés")

if __name__ == "__main__":
    main()
