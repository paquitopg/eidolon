# C02 : couverture TLS et .fr des domaines RRN

Généré par `evaluation/c02_couverture.py` le 2026-12-02, à partir de `rrn_certificats.csv` (historique crt.sh de chaque domaine RRN publié par VIGINUM : `NDD_RRN.csv` et bundle STIX).

## Les deux chiffres

- **Visibles dans les journaux de certificats :** **641 / 648** (98,9 %) des domaines RRN ont émis au moins un certificat TLS. Parmi ceux dont la date de création est connue, **629 / 637** (98,7 %) ont un certificat émis après leur création, donc par la campagne elle-même.
- **En .fr :** **2 / 648** (0,3 %) (librelepresse.fr, notrepays.fr), dont 2 avec certificat. Pour RRN, la liste Afnic n'ajoute presque rien aux journaux de certificats ; elle compte pour les campagnes en .fr comme celle de CopyCop aux municipales 2026.

## Délai entre la création et le premier certificat

Sur les 629 domaines datés avec un certificat après création : délai médian de **0 jour(s)** ; **559 / 629** (88,9 %) en un jour au plus, **583 / 629** (92,7 %) en une semaine au plus ; 90 % en 2 jour(s) au plus. Un domaine RRN devient donc visible dans les journaux le jour de son enregistrement, ou presque.

## Limites

- **Historique, pas flux :** ces chiffres viennent de crt.sh, pas de certstream ; ils disent ce que les journaux auraient montré, pas ce que notre enregistrement de 36 h a vu.
- **Ancien propriétaire :** un certificat émis avant la création peut appartenir à un ancien propriétaire du nom. Seul le second chiffre (certificat après création) l'exclut. Domaines dans ce cas : 50statesoflie.so, avisindependent.eu.
- **Dates :** création connue au jour près (tolérance d'un jour avant la création, Let's Encrypt antidatant d'une heure) ; 11 domaines du seul bundle STIX n'ont pas de date de création.
- **Sans certificat (7) :** derbayerischelowe.online, holylandherald.online, lebelligerant.online, lesifflet.online, news.spiegeli.today, news.walla.top, polemix.online. Invisibles pour l'étage 1 par ce canal.
- **Collecte :** 648 domaines, 0 non mesurés (échec crt.sh), exclus des dénominateurs.
- **Vérité terrain :** ce fichier lit RRN ; il reste dans `evaluation/`, seul endroit autorisé.
