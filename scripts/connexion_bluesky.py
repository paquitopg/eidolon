"""D04 : connexion au compte Bluesky de l'équipe (lecture seule), à lancer dans un terminal interactif.

    python -I scripts/connexion_bluesky.py --session ~/…/eidolon-lab/secrets/bluesky_session.json
    python -I scripts/connexion_bluesky.py --session … --verifier     # teste la session (1 requête de lecture)

- Le handle est saisi au clavier, le mot de passe d'APPLICATION en saisie masquée (getpass) : jamais en
  argument de commande (historique du shell), jamais dans une variable d'environnement, jamais affiché.
- Seule la session (jetons accessJwt/refreshJwt, PDS) est enregistrée, en mode 600, hors Git. Le mot de passe
  n'est pas stocké : pour le révoquer, le supprimer dans Bluesky (Paramètres → Mots de passe d'application).
- Utiliser un mot de passe d'application SANS accès aux messages privés.
"""
import argparse
import getpass
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from eidolon.coordination.bluesky_auth import (ClientAuthentifie, SessionInvalide, creer_session,  # noqa: E402
                                               ecrire_session)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--session", type=Path, required=True, help="fichier de session hors Git (créé en mode 600)")
    p.add_argument("--verifier", action="store_true", help="tester la session existante sans se reconnecter")
    a = p.parse_args()
    if a.verifier:
        try:
            c = ClientAuthentifie(a.session, max_requetes=2)
            r = c.get(f"{c.hote}/xrpc/app.bsky.feed.searchPosts",
                      params={"q": "zzqxeidolonvide", "domain": "example.invalid", "limit": 1})
        except SessionInvalide as e:
            sys.exit(f"Session invalide : {e}")
        print(f"Session : HTTP {r.status_code} sur une recherche vide · renouvellements : {c.renouvellements}")
        sys.exit(0 if r.status_code == 200 else 1)
    if not sys.stdin.isatty():
        sys.exit("Terminal interactif requis (saisie masquée du mot de passe).")
    identifiant = input("Handle ou e-mail du compte Bluesky : ").strip()
    mot_de_passe = getpass.getpass("Mot de passe d'application (saisie masquée) : ")
    try:
        session = creer_session(identifiant, mot_de_passe)
    except SessionInvalide as e:
        sys.exit(f"Échec : {e}")
    finally:
        mot_de_passe = None  # noqa: F841 — ne pas garder le secret en mémoire plus longtemps que nécessaire
    ecrire_session(session, a.session)
    print(f"Connexion réussie. Session enregistrée (mode 600) dans {a.session}. PDS : {session['pds']}")


if __name__ == "__main__":
    main()
