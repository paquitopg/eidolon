# Questions ouvertes

## À obtenir des organisateurs
- [x] Composition du jury (voir [jury.md](jury.md))
- [x] Critères communiqués : pertinence du besoin, qualité d'exécution sur contenus réels, passage à l'échelle. Pondération et application de la mention forces armées au challenge à confirmer.
- [ ] Format partiellement résolu : PPTX 16:9, 6 slides max, PDF refusé, pitch 5 min + Q&A 4 min ; nom `Team ID - Team Name.pptx`. Vendredi 4/12 : portail 10h50, slide organisateurs 11h00 ; retenir 10h50 par prudence. Démo obligatoire, format GIF/vidéo et audio à confirmer ; dépôt de code, visibilité et licence à confirmer.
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

## Complément F01 — 2 décembre 2026

- [ ] VIGINUM : signaux de domaine/certificat utiles avant amplification ; budget d'alertes et preuves minimales ; pertinence du rappel RRN par catégorie, débit et revue stratifiée, sans assimiler les inconnus à des négatifs.
- [ ] Organisateurs : jeux Agorize autorisés, droits RRN/CopyCop, canal de dépôt, Team ID, deadline définitive, modalités de démo et remise du one-pager CEO Stage. La nouvelle slide réserve le CEO Stage aux gagnants ; remise préalable à confirmer.
- [ ] CNIL : responsable du traitement, droits, accès et conservation des archives, journaux, revues et exports.
- [ ] Mentors techniques, si créneau : modèle nul et stabilité des groupes de co-partage ; contrôle des dépendances et réversibilité ; protection contre les injections de prompt si LLM ajouté.

[Questions F01 V3](https://docs.google.com/document/d/19gEeO47bh-R_DH5F-jHAFKfgj43kfmYF3GnqON1Em5M/edit) ; [Pilotage V2](https://docs.google.com/document/d/1zct6WKQxQJEQ6wuAMRlfQxCCZhbgg-KOfkdMZ54pYMI/edit). Les consignes proviennent des supports organisateurs transmis à l'équipe ; les divergences restent ouvertes. Les notes des masterclasses inspirent les questions, pas des réponses acquises. Aucun échange mentor revendiqué.
