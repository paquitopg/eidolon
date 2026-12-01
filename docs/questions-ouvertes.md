# Questions ouvertes

## À obtenir des organisateurs
- [x] Composition du jury (voir [jury.md](jury.md))
- [ ] Critères d'évaluation
- [ ] Format du rendu (dépôt public obligatoire ? licence imposée ? durée du pitch ?)
- [ ] Ressources de calcul sur place (GPU ?) et accès réseau (restrictions ?)
- [ ] Possibilité d'échanger avec VIGINUM pendant le hackathon
- [ ] Obtenir de VIGINUM la liste des faux sites de presse locale en `.fr` de la campagne CopyCop (non publiée), pour l'évaluation

## À trancher dans l'équipe
- [ ] Composition de l'équipe et répartition (voir [plan.md](plan.md))
- [ ] Périmètre de l'étage 2 : module complet ou bonus (dépend de la taille de l'équipe)
- [x] Ce que fait exactement **Vigiscore**, et comment s'en démarquer : évaluation d'impact après détection ; eidolon détecte en amont et alimente ses critères (voir [rapport-municipales-2026.md](rapport-municipales-2026.md))
- [ ] Nommer nos sorties *indice d'usurpation* / *indice de coordination* plutôt que *score*, pour éviter la confusion avec Vigiscore
- [ ] Ajouter un indice « nom qui ressemble à un titre de presse locale » (nom de commune + mot de presse)
- [ ] Interface : Streamlit ou FastAPI + front
- [ ] Modèle de vision et de langage retenu (taille compatible avec le matériel disponible)
- [ ] Licence du dépôt (open source : MIT comme D3lta ? EUPL ?). Penche vers l'EUPL, argument de souveraineté devant la DINUM (voir [jury.md](jury.md))
- [ ] Visibilité du dépôt : **public tant qu'il ne contient que la documentation** (pour GitHub Pages), à repasser en privé au début du développement. Sur un compte gratuit, le site GitHub Pages sera alors dépublié

## À vérifier techniquement
- [x] Les données ouvertes de l'Afnic permettent-elles de suivre les nouveaux `.fr` ? **Oui** : liste quotidienne des noms créés (à archiver, conservée ~2 mois) et fichier mensuel de tous les `.fr` avec dates de création et de retrait (voir [donnees.md](donnees.md))
- [x] Fiabilité du serveur certstream public : **hors service** (connexion acceptée, aucune donnée, 2026-12-01) ; on utilise `certstream-server-go` auto-hébergé
- [ ] Proportion des domaines RRN qui ont émis un certificat TLS (sinon, l'étage 1 ne les verrait pas par ce canal)
- [ ] Import effectif des objets STIX produits dans OpenCTI (le README RRN indique OpenCTI 5.9.6 pour l'import de ses bundles)
