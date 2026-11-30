# Jury

Composition annoncée par Adopt AI Hackathons le 30/11/2026, et ce que nous en déduisons pour le pitch. Les conséquences concrètes sont reprises dans [plan.md](plan.md#pitch--conséquences-de-la-composition-du-jury).

## Composition

14 membres : 10 issus de la sphère publique (dont la plupart des organismes qui ont fourni les ressources du hackathon), 4 de l'industrie.

| Groupe | Membre | Fonction | Ce qu'il regardera |
|---|---|---|---|
| **Client opérationnel** | Anne-Sophie Dhiver | VIGINUM, cheffe de département adjointe | L'utilité pour un analyste. Connaît mieux que personne les données RRN, D3lta et la doctrine OpenCTI |
| **Régulateurs** | Fabien Tarissan | CNIL, vice-président ; chercheur CNRS (ENS Paris-Saclay) en analyse et modélisation des réseaux (Internet, web, réseaux sociaux) | Protection des données, proportionnalité, **et la rigueur de l'analyse de graphe** |
| | Alban de Nervaux | Arcom, directeur | Plateformes, DSA (l'Arcom est coordinatrice des services numériques en France) |
| | Olivier Corolleur | Arcep, directeur | Infrastructures et ouverture d'Internet |
| **Numérique et données de l'État** | Walter Arnaud | DINUM, directeur interministériel du numérique | Souveraineté, logiciel libre, déployabilité dans l'État |
| | Lucas Guichard | Présidence de la République, responsable du DataLab | Usage des données, faisabilité |
| | Guillaume Rozier | Conseiller numérique et données publiques | Données ouvertes, réutilisation, visualisation |
| **Diplomatie** | Guillaume Kuster | Ministère de l'Europe et des Affaires étrangères, directeur adjoint de la communication et des relations presse ; **cofondateur de CheckFirst** (cabinet OSINT qui a documenté l'opération Matriochka / *Operation Overload*) | Usurpation de médias : c'est son terrain d'enquête. Réputation de la France et des médias français à l'étranger |
| **Recherche** | Sandrine Mazetier | Inria, directrice générale déléguée à l'appui aux politiques publiques | Rigueur scientifique, méthode d'évaluation |
| **Industrie** | Olivier Flous | Thales, SVP et CTO | Passage à l'échelle, volet cyber, industrialisation |
| | Sylvain Barthélémy | Atos, CTO et COO France | Intégration, industrialisation |
| | Antoine Franz | Sahar, cofondateur et PDG (OSINT, projets de données pour les secteurs public et privé, accent sur la conformité et la proportionnalité) | Faisabilité OSINT, proportionnalité, nouveauté par rapport au marché |
| | Vincent Molina | pyannoteAI, CEO (IA audio, segmentation et identification des locuteurs) | Rigueur des modèles ; sensible au sujet deepfake audio, que nous avons écarté |

## Ce que nous en déduisons

1. **VIGINUM jugera l'utilité réelle et verra un chiffre flatteur.** L'évaluation doit être découpée par catégorie de domaines (marques réelles sur extension exotique, mutations de slogans, médias inventés) et accompagnée du volume d'alertes par jour. Le positionnement « eidolon détecte, Vigiscore évalue l'impact » parle directement à VIGINUM (voir [rapport-municipales-2026.md](rapport-municipales-2026.md)).
2. **Deux spécialistes jugeront les méthodes.** Fabien Tarissan (réseaux) et Guillaume Kuster (enquêtes OSINT sur l'usurpation de médias) poseront des questions de fond :
   - étage 2 : « comment distinguer une coordination d'une coïncidence ou d'un événement d'actualité partagé ? » Il faut une fenêtre de co-partage estimée sur les données et une **comparaison à un modèle nul** (par exemple, mêmes comptes avec des horodatages permutés). Mieux vaut un étage 2 restreint mais solide qu'un étage 2 large ;
   - étage 1 : Guillaume Kuster connaît les modes opératoires Matriochka et Doppelgänger de l'intérieur. Les exemples du pitch doivent être exacts et sourcés.
3. **La conformité CNIL compte, et sera examinée par la CNIL.** Garder la diapositive conformité et préparer les réponses : pourquoi pseudonymiser, durée de conservation, qui peut réidentifier, journal des collectes (voir [conformite-cnil.md](conformite-cnil.md)).
4. **L'Arcom ouvre une porte sur X et Facebook.** L'accès des chercheurs aux données des plateformes (DSA, art. 40) passe par l'Arcom. « X et Facebook hors périmètre » devient : « accessibles par la procédure d'accès chercheurs que l'Arcom instruit ».
5. **Les industriels diront : « la détection de typosquatting existe déjà. »** C'est vrai (dnstwist, surveillance des journaux Certificate Transparency, offres de protection de marque). Ce qui est nouveau dans eidolon :
   - le ciblage des **médias** (presse locale, sites de candidats et de partis), pas des marques commerciales ;
   - le **contenu reformulé** (D3lta), qui distingue un faux média d'un site d'hameçonnage ;
   - la sortie dans le **format de VIGINUM** (DISARM-FR, OpenCTI), prête pour un analyste FIMI.
6. **La DINUM et les profils données de l'État regarderont la souveraineté concrète.** Argument : développé et déployable sur **Onyxia / SSPCloud** (plateforme de l'Insee), code libre sous **EUPL** (licence européenne promue par la DINUM), modèles ouverts exécutés sur place.
7. **Le ministère des Affaires étrangères a été une cible de RRN.** `diplomatie.gouv.fm` figure dans les données RRN : c'est l'exemple à mettre dans la démo.
8. **Le deepfake audio est représenté au jury** (pyannoteAI). Le choix de l'écarter tient toujours ; préparer la réponse : les détecteurs généralisent mal, et les empreintes vocales sont des données biométriques (argument que la CNIL appréciera).

## Sources

- Publication LinkedIn d'Adopt AI Hackathons annonçant le jury (30/11/2026)
- [CNIL : Fabien Tarissan](https://cnil.fr/fr/commissaire/fabien-tarissan) et son [CV court](https://www-complexnetworks.lip6.fr/%7Etarissan/cv_tarissan_court.pdf)
- [CB Insights : Sahar](https://www.cbinsights.com/company/sahar)
- [Organigramme du ministère de l'Europe et des Affaires étrangères (09/02/2026)](https://www.diplomatie.gouv.fr/files/files/le-ministere/administration/organigramme_meae_09-02-2026.pdf)
