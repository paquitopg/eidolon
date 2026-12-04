"""Vrais certificats X.509 pour les sites d'une base (fictifs, autorité fictive), puis observations certstream tirées
de ces certificats.

    .venv/bin/python -I certificats.py data/evaluation/base200

- Une autorité fictive « Autorite Fictive Eidolon R1 » (racine auto-signée, clé EC P-256) : <base>/certificats/ca.pem.
- Un certificat par groupe : les domaines qui partageaient déjà un certificat (même série dans candidats.jsonl :
  rafale d'un commerce, faux sites d'un même opérateur) reçoivent UN certificat qui les nomme tous (SAN), comme en
  vrai ; les autres un certificat chacun. SAN : domaine et www.domaine. Validité 90 jours.
- Début de validité : heure de l'observation certstream existante, sinon une heure du jour tirée au hasard (.fr
  vus par Afnic : ils passent aussi dans les journaux CT, comme en vrai).
- candidats.jsonl réécrit : chaque candidat a une observation certstream dont émetteur, série et date viennent du
  certificat (format de scripts/enregistrer_certstream : « /C=…/CN=…/O=… », série en hexadécimal majuscule).
Aucun certificat n'est publié dans un journal CT ni servi en ligne.
"""
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

from eidolon.contract import Candidate, Observation, ecrire_jsonl, lire_jsonl  # noqa: E402

BASE = Path(sys.argv[1])
r = random.Random(2026)
CA_NOM = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "XX"),
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Eidolon Fictif"),
                    x509.NameAttribute(NameOID.COMMON_NAME, "Autorite Fictive Eidolon R1")])
EMETTEUR = "/C=XX/CN=Autorite Fictive Eidolon R1/O=Eidolon Fictif"   # même ordre que certstream (C, CN, O)
dossier = BASE / "certificats"
dossier.mkdir(exist_ok=True)

ca_cle = ec.generate_private_key(ec.SECP256R1())
debut_ca = datetime(2026, 1, 1, tzinfo=timezone.utc)
ca = (x509.CertificateBuilder().subject_name(CA_NOM).issuer_name(CA_NOM).public_key(ca_cle.public_key())
      .serial_number(x509.random_serial_number()).not_valid_before(debut_ca).not_valid_after(debut_ca + timedelta(days=3650))
      .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True).sign(ca_cle, hashes.SHA256()))
(dossier / "ca.pem").write_bytes(ca.public_bytes(serialization.Encoding.PEM))

candidats = lire_jsonl(BASE / "candidats.jsonl", Candidate)
groupes, heure = defaultdict(list), {}
for c in candidats:
    cs = next((o for o in c.observations if o.source == "certstream" and o.certificat), None)
    cle = ("serie", cs.certificat["serie"]) if cs else ("seul", c.domaine_enregistrable)
    groupes[cle].append(c.domaine_enregistrable)
    if cs:
        heure[cle] = min(heure.get(cle, cs.observe_le), cs.observe_le)
jour = candidats[0].observations[0].observe_le[:10]

par_domaine = {}
for cle, domaines in groupes.items():
    t = heure.get(cle) or f"{jour}T{r.randint(0, 23):02d}:{r.randint(0, 59):02d}:{r.randint(0, 59):02d}Z"
    debut = datetime.fromisoformat(t.replace("Z", "+00:00"))
    k = ec.generate_private_key(ec.SECP256R1())
    noms = [x509.DNSName(n) for d in domaines for n in (d, f"www.{d}")]
    cert = (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, domaines[0])]))
            .issuer_name(CA_NOM).public_key(k.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(debut).not_valid_after(debut + timedelta(days=90))
            .add_extension(x509.SubjectAlternativeName(noms), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(ca_cle, hashes.SHA256()))
    (dossier / f"{domaines[0]}.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    infos = {"emetteur": EMETTEUR, "serie": f"{cert.serial_number:X}",
             "valide_des": cert.not_valid_before_utc.strftime("%Y-%m-%dT%H:%M:%SZ")}
    for d in domaines:
        par_domaine[d] = (infos, t, domaines[0])

nouveaux = []
for c in candidats:
    infos, t, fichier = par_domaine[c.domaine_enregistrable]
    obs = [o for o in c.observations if o.source != "certstream"]
    obs.append(Observation("certstream", t, "seconde", c.domaine_enregistrable,
                           f"certificats/{fichier}.pem", dict(infos)))
    nouveaux.append(Candidate(c.id_candidat, c.domaine_enregistrable, c.noms_hote, obs, c.provenance))
ecrire_jsonl(BASE / "candidats.jsonl", nouveaux)
partages = {k: v for k, v in groupes.items() if len(v) > 1}
print(f"{BASE.name} : {len(groupes)} certificats pour {len(candidats)} domaines ; partagés : "
      + "; ".join(", ".join(v) for v in partages.values()))
