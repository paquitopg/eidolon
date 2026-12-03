# Indice B05 : ressemblance visuelle

Code : [`src/eidolon/indices/visuel.py`](../src/eidolon/indices/visuel.py). Tests : [`tests/test_indice_visuel.py`](../tests/test_indice_visuel.py). Responsables : Zoé, Dan ([TODO.md](../TODO.md)).

**Question posée :** le logo d'un média de référence apparaît-il dans l'en-tête du site candidat ? La sortie est un indice pour l'analyste, jamais un verdict.

## État au 3/12 (version `b05-0.9.0`)

| Élément | État |
|---|---|
| Modèle siamois (approche Phishpedia) | Écrit, poids chargés et vérifiés. Essayé sur 9 sites réels avec la banque de Phishpedia (voir plus bas) |
| pHash | Écrit, testé. **Confirmation seulement** depuis `b05-0.5.0` : sans effet sur la valeur |
| SIFT + RANSAC | **Retiré** (voir « Pourquoi l'approche Phishpedia ») |
| Capture Playwright | Écrite et essayée sur des sites réels : fenêtres de cookies masquées, shadow DOM parcouru, attente de la fin du chargement |
| Cache de la banque | Fait : 3 064 logos chargés en 0 s au lieu de 128 à 165 s |
| Banque de logos des médias | **Branchée sur le référentiel visuel A09** (`make logos`, lu par `eidolon.reference.logos`). Paquet public essayé : 190 logos raster, 155 domaines (les SVG sont ignorés tant qu'on ne les rend pas en bac à sable). Le format simple « un dossier par domaine » reste lu (tests, banque Phishpedia). Sans banque ni poids : « non calculé » |
| OCR Mistral | Lit le nom écrit dans les zones de logo retenues (vérification du nom). Client écrit, testé sans réseau. **Jamais appelé** : aucune clé fournie |
| Branchement dans la chaîne (T02) | À faire par le responsable de `pipeline.py` : ajouter `contexte["visuel"]` |
| Seuils | Dans [`src/eidolon/indices/visuel.toml`](../src/eidolon/indices/visuel.toml), vérifiés au chargement. Posés a priori, **pas calibrés**. Changer une valeur = changer la version |

## Pourquoi l'approche Phishpedia

[Phishpedia](https://www.usenix.org/system/files/sec21-lin.pdf) (Lin et al., USENIX Security 2021) traite le même problème pour le phishing : retrouver dans une page le logo d'une marque imitée. Sur 181 marques :

| Méthode | Bonne marque identifiée | Précision | Rappel | Temps par page |
|---|---|---|---|---|
| PhishZoo (SIFT) | 28,5 % | 68,9 % | 81,8 % | 18,2 s |
| pHash à la place du modèle siamois | 24,6 % | 59,0 % | 79,4 % | 0,10 s |
| Phishpedia (modèle siamois) | 99,2 % | 98,2 % | 87,1 % | 0,19 s |

**SIFT + RANSAC a été retiré en `b05-0.4.0`**, pour trois raisons :
- il est peu fiable selon Phishpedia ;
- dans nos essais, il trouvait des correspondances sans rapport (21 et 22 inliers vers Scotiabank et Government of Canada sur sg.fr et lemonde.fr, rejetées de justesse) ;
- il coûtait 1,2 à 1,3 s par page contre 0,02 à 0,09 s pour le modèle siamois.

OpenCV n'est plus une dépendance. pHash reste, mais seulement pour repérer les fichiers copiés.

**Ce qui n'est pas repris de Phishpedia :**
- **la vérification « le domaine n'est pas celui de la marque »**, que B01 et la chaîne font déjà. Le site légitime est seulement exclu de la comparaison ;
- **le détecteur de logo Faster-RCNN**, qui demande detectron2. Nous ouvrons la page dans un navigateur, et le DOM désigne les zones de logo sans rien entraîner.

## Méthode

1. **Capture** dans un Chromium sans tête, avec son bac à sable : un contexte neuf par site, aucun téléchargement, service workers et vidéos bloqués, robots.txt respecté, rien écrit sur le disque. Ensuite :
   - **attente de l'en-tête** (`b05-0.11.0`), au plus 6 s, puis 0,5 s d'affichage. Sur orange.fr, l'en-tête était encore noir et vide à 0,8 s. On capture dès que les zones de logo sont trouvées, que les images du haut de la page et les polices sont chargées, et que ces zones n'ont pas bougé en 250 ms ; ou dès que le réseau se calme. Avant, on attendait seulement que le réseau se calme, mais les sites de presse ne se calment presque jamais (publicités, mesures d'audience) et prenaient les 6 s entières. Essai sur 10 sites, les deux modes alternés : **36 s au lieu de 58 s** (lemonde.fr 8,0 → 2,7 s ; orange.fr 6,0 → 2,4 s), mêmes zones et mêmes résultats partout, Orange compris (0,979 avec la banque Phishpedia). Réglage : `capture.attente_logo` (`false` : ancienne attente) ;
   - **masquage des fenêtres de cookies et des voiles** posés par-dessus la page : éléments fixes qui couvrent au moins 30 % de l'écran, fenêtres modales, noms en « cookie », « consent », « didomi »… On ne clique ni sur « accepter » ni sur « refuser » : aucun consentement n'est donné. Sur `mobile.free.fr`, le voile faisait tomber la similarité du vrai logo de 0,98 à 0,89 ;
   - **en-tête** : `<header>`, `[role=banner]`… ; à défaut, le premier ancêtre large (≥ 60 % de l'écran, ≤ 400 px de haut) du logo qui contient aussi des liens ou du texte ; à défaut, les 250 premiers pixels ;
   - **zones de logo** : éléments dont la classe, l'id, l'`alt` ou le `src` contient « logo », puis les autres images de l'en-tête, 8 au plus. Un conteneur est remplacé par l'image qu'il contient. Une zone plus large que 40 % de l'écran est écartée ;
   - **icônes d'interface écartées** : zones dont le plus grand côté fait moins de 40 px CSS (les icônes font 16 à 24 px, les vrais logos essayés 50 px au moins ; bouyguestelecom.fr : 125×19), images placées dans un bouton, un champ ou une recherche, liens vers un réseau social, et images non marquées « logo » dont le nom évoque l'interface (search, menu, compte, panier, picto…). Sur lemonde.fr, la loupe de recherche (19×18 px) ressemblait au logo de Luno à 0,74. Les zones écartées sont comptées dans `details["zones_ecartees"]` ;
   - **shadow DOM** : les recherches traversent les shadow DOM ouverts des web components. L'en-tête d'orange.fr en est un, et son logo était invisible sans cela ;
   - **favicon**. Le texte HTML de la page (`alt`, liens, texte de l'en-tête) **n'est pas lu** : un autre indice s'en charge.
2. **Modèle siamois (seul signal qui fait la valeur).** Chaque zone de logo devient un vecteur de 2048 dimensions. Le modèle est un ResNetV2 BiT-M-R50x1, avec les poids de Phishpedia (entraînés sur Logo2K+, puis sur 277 marques). Le prétraitement est celui de Phishpedia : marges blanches pour rendre l'image carrée, 128×128, valeurs dans [-1, 1]. On compare ensuite chaque zone à chaque logo de référence par similarité cosinus. **Seuil : 0,87**, celui du code de Phishpedia. Plusieurs logos par domaine sont permis (variantes). D'après l'article, le modèle reconnaît aussi des logos jamais vus à l'entraînement : 87,5 % des pages sur 51 marques nouvelles.
   **Logos en négatif.** Les logos de référence sont sur fond clair. Une zone à **fond sombre** (bordure de luminance moyenne < 100 sur 255) est donc aussi comparée **en négatif**, et la meilleure des deux similarités compte. Sur lemonde.fr, le logo est blanc sur fond noir : 0,859 en positif, **0,971 en négatif**. Une zone à fond clair n'est comparée qu'en positif, ce qui limite le risque de faux positifs. Réglages : `negatif_fond_sombre` et `fond_sombre_max` dans `visuel.toml` ; `details["siamois"]["negatif"]` indique si le négatif a servi.

   **Juge en cas de doute (choix actuel, `b05-0.10.2`).** On cherche les sites problématiques. Seule **la paire en tête de la page** est vérifiée : si sa similarité est **entre le seuil (0,87) et 0,95** et que ce n'est pas une copie exacte du fichier, la zone est montrée à un modèle de vision avec **le seul logo de référence que le modèle siamois a trouvé proche** (pas les autres logos de la marque, pas les autres marques). Si elle est sans rapport, la marque est écartée et on vérifie la paire suivante, avec 3 vérifications au plus par page (`juge.verifications_max`) ; au-delà, la paire est gardée sans vérification. Les marques plus bas ne font pas la valeur et ne sont pas vérifiées (`details["autres_cibles"]`). Il répond par l'un de ces liens :
   - **identique** : c'est le logo du média, même recadré, en couleurs inversées ou avec une rubrique. **Problématique**, paire gardée et confirmée ;
   - **imitation** : le nom de marque est repris mais modifié (« LE FIGAR0 », autre police, autre couleur). **Problématique**, paire gardée et confirmée ;
   - **aucun_rapport** : une autre marque dans un style proche (« BLOCKCHAIN » face à LE FIGARO). Paire **écartée**, avec la raison (`details["ecartes_par_le_nom"][…]["avis_juge"]`) ;
   - incertain, pas de réponse ou panne : paire gardée.

   La valeur reste la similarité siamoise ; le lien et la raison sont dans `details["confirmations"]["juge"]` et cités dans l'explication (« logo identique selon le modèle de vision » ou « imitation du logo… »). Le juge voit les deux images : il couvre aussi les logos sans texte, que l'OCR ne peut pas vérifier. Modèle : `juge.modele` dans `visuel.toml` (`claude-haiku-5-5`, par la passerelle LLM de la sandbox : `LLM_SANDBOX_URL` et `LLM_SANDBOX_KEY` dans `.env`). Tous les avis sont dans `details["avis_juge"]`. S'il est configuré, le juge remplace l'OCR.

   **Essai (3/12).** 8 paires, 8 réponses justes :
   - identique : le vrai logo du Figaro face à lui-même ; lefigaro.fr (0,909, version « Radio ») ; humanite.fr (0,903, couleurs inversées) ;
   - imitation : « LE FIGARO » dans une autre police, « LE FIGAR0 », « LE FIGARRO » ;
   - aucun_rapport : BLOCKCHAIN, et « LE PARISIEN » dans le style du Figaro.

   **Coût et durée.** Environ 600 jetons en entrée et 150 à 250 en sortie : **0,00015 $ par appel**, soit environ 0,15 $ pour 1 000 appels. Chaque appel prend **1 à 2 s** (1,4 s en moyenne). Le juge n'est appelé que dans la zone de doute : 2 appels sur 5 sites. Une page entière prend 2,5 à 5,5 s, surtout pour le chargement (voir l'attente de l'en-tête) ; le modèle siamois compte pour 0,05 s. Il faut au moins 1 000 jetons de sortie : le modèle réfléchit parfois avant de répondre, et 60 ou 400 jetons ne suffisaient pas toujours.

   **Vérification du nom par l'OCR (sans juge).** Le modèle compare des formes et des couleurs, il ne lit pas. Sur lefigaro.fr, le logo « LE FIGARO » est rapproché de « BLOCKCHAIN » à 0,83, parce que ce sont deux mots en capitales grasses bleu marine. Avec une clé Mistral, une correspondance **entre le seuil (0,87) et 0,95** est **lue par l'OCR**, et vérifiée :
   - **au-dessus de 0,95, pas d'OCR** : la correspondance est prise telle quelle (vrais logos essayés : 0,95 à 0,98) ;
   - si le texte lu nomme autre chose que la marque, la paire est **écartée** ;
   - s'il nomme la marque, elle est gardée et confirmée ;
   - si l'image ne contient rien de lisible (logo sans lettres), elle est gardée ;
   - une copie exacte du fichier (pHash ≤ 8/64) est gardée sans OCR. L'OCR peut mal lire un logo très stylisé, mais une copie exacte ne se discute pas.

   La valeur reste la similarité maximale **parmi les paires non écartées**. Les paires écartées sont listées dans `details["ecartes_par_le_nom"]`, avec le texte lu ; tout ce que l'OCR a lu est dans `details["lu_par_ocr"]`. L'OCR n'est appelé que pour les zones entre 0,87 et 0,95 (un appel par zone au plus) : la plupart des sites n'en déclenchent aucun. **Sans clé, aucune vérification** : le résultat repose sur la seule forme. Si l'OCR ne répond pas (délai, refus, HTTP 429), la paire est gardée comme sans OCR, et l'erreur est notée dans `details["erreurs_ocr"]`.

3. **pHash** (empreinte perceptuelle de 64 bits) des zones de logo (distance ≤ 8/64) et du favicon. **Le seuil du favicon est plus strict (≤ 4/64)**, parce que les favicons sont petits et simples : sur sg.fr, un faux positif était apparu à distance 8. Ce signal ne sert qu'à repérer les copies exactes de fichiers, comme confirmation.
4. **Nom lu dans le logo** (OCR Mistral, si une clé est fournie) : voir la vérification ci-dessus. Il confirme aussi la marque retenue.

**Valeur (depuis `b05-0.5.0`) :** la **similarité siamoise maximale**, prise sur toutes les zones de logo de la page et tous les logos de référence. Il n'y a ni moyenne ni combinaison. La cible est la marque qui atteint ce maximum.

| Similarité maximale | Statut | Force |
|---|---|---|
| ≥ 0,95 | calculé, valeur = la similarité | forte |
| 0,90 à 0,95 | calculé, valeur = la similarité | moyenne |
| 0,87 à 0,90 | calculé, valeur = la similarité | faible |
| < 0,87 | absent, valeur 0 (l'explication donne la marque la plus proche et sa similarité) | aucune |

Les **confirmations** (image de logo ou favicon identique par pHash, nom de la marque lu dans le logo par l'OCR) sont rangées dans `details["confirmations"]` et citées dans l'explication. **Elles ne changent ni la valeur ni la force.** Si aucun logo n'est reconnu, elles sont gardées dans `details["confirmations_sans_logo"]` (par exemple un favicon identique). Les autres marques au-dessus du seuil sont dans `details["autres_cibles"]`, et l'écart avec la deuxième marque dans `details["meilleur_siamois"]`.

Jusqu'à `b05-0.4.0`, la valeur combinait les signaux par un « OU bruité » (`1 − Π(1 − vᵢ)`). Cette combinaison a été abandonnée : la valeur doit rester lisible comme une similarité.

**Cache de la banque :** les empreintes (pHash, vecteur siamois) sont enregistrées dans `<banque>/.empreintes-<modèle>.npz`, dans `data/`, jamais dans Git. Un logo n'est recalculé que si son fichier change (taille, date) ou si le modèle change.

## Essais sur des sites réels (3/12)

Conditions :
- **banque provisoire** : les logos de référence de Phishpedia, 277 marques et 3 064 logos, sans les captures de pages ;
- **entrée** : un lien seulement, comparé à toute la banque ;
- **une visite par site**, rien de conservé dans le dépôt.

| Site | Marque dans la banque ? | Résultat (`b05-0.5.0`) : valeur = similarité maximale | 2ᵉ marque la plus proche |
|---|---|---|---|
| mobile.free.fr | oui (Free ISP) | **forte**, 0,984 ✓ | 0,67 |
| orange.fr | oui | **forte**, 0,979 ✓ (confirmé : image du logo, texte) | 0,66 |
| credit-agricole.fr | oui | **forte**, 0,950 ✓ | 0,65 |
| lcl.fr | oui | **moyenne**, 0,916 ✓ | 0,78 |
| bouyguestelecom.fr | oui | **faible**, 0,888 ✓ | 0,71 |
| sg.fr | oui, mais **ancien logo** | absent ✗ (maximum 0,68) | — : le site affiche le nouveau logo « SG » (2023), absent de la banque |
| laposte.fr, fnac.com, paypal.com | oui | non calculé : **HTTP 403** (le site bloque le navigateur automatique) | — |
| lemonde.fr (témoin) | non | absent ✓ (maximum 0,67 ; 0,74 avant d'écarter la loupe de recherche, rapprochée de Luno) | — |
| lefigaro.fr (témoin) | non | absent ✓ (maximum **0,83** : logo « LE FIGARO » rapproché de « BLOCKCHAIN », même style, capitales grasses bleu marine ; sous le seuil, donc sans appel à l'OCR) | — |

**Bilan.** Les 6 sites dont le logo actuel est dans la banque sont tous reconnus. Il y a zéro faux positif sur les 3 sites dont le logo n’y est pas, Le Figaro passait à 0,04 du seuil avant la vérification du nom : les logos-mots de même style (capitales grasses, même couleur) sont le principal risque, et les titres de presse français se ressemblent beaucoup. Avec une clé Mistral, la vérification du nom par l'OCR les écarte ; sans elle, seul un seuil calibré sur la vraie banque des médias les protège. La Société Générale montre qu'une banque périmée ne reconnaît pas un logo refait : il faut le logo actuel de chaque média, pris sur son site. Ce n'est pas une mesure : ce sont des sites légitimes, en petit nombre, et le modèle a été entraîné sur ces 277 marques.

**Les blocages (HTTP 403)** donnent « non calculé », jamais « absent ». Notre navigateur s'annonce honnêtement comme « eidolon ». Se faire passer pour un navigateur ordinaire serait une décision d'équipe, à prendre avec F02.

**Temps et coût, mesurés sur un Mac, sans GPU :**

| Étape | Temps |
|---|---|
| Chargement du modèle | 0,6 à 0,9 s |
| Chargement de la banque | 0 s avec le cache ; 128 à 165 s la première fois |
| Capture d'un site | 2,6 à 10 s (0,3 à 2 s pour un 403) |
| Indice sur une capture | 0,06 à 0,1 s, dont 0,02 à 0,09 s pour comparer à 3 064 logos |
| **Par site, au total** | **environ 3 à 10 s**, presque tout pour la capture |

- **Mémoire** : environ 0,5 à 0,6 Go (1,6 Go pendant la construction du cache ; 3,9 Go avec SIFT).
- **Coût** : 0 €. Tout tourne en local, et l'OCR Mistral n'est pas activé.

## Essai avec la banque A09 (3/12)

Banque : paquet public A09 `logo-ref-0.2.0_20261203T101500Z` (190 logos raster, 155 domaines, chargés en 11 s sans cache). Un site n'étant jamais comparé à son propre logo, chaque page a été évaluée **comme si elle venait d'un domaine fictif** (copie-fictive.xyz), comme le ferait un site copieur. Sans clé Mistral.

| Page | Résultat | Marque la plus proche (similarité) | 2ᵉ marque |
|---|---|---|---|
| la-croix.com | **forte**, 0,981 ✓ | La Croix | 0,62 |
| lefigaro.fr | **moyenne**, 0,909 ✓ | Le Figaro | 0,66 |
| humanite.fr | **moyenne**, 0,903 ✓ | L'Humanité | 0,64 |
| lemonde.fr | **forte**, 0,971 ✓ **en négatif** (0,859 en positif, avant `b05-0.9.0`) | Le Monde | 0,77 |
| mediapart.fr | **forte**, 1,0 ✓ | Mediapart | 0,76 |
| senat.fr | absent ✗ | Sénat, **0,862** (sous le seuil) | 0,70 |
| leparisien.fr | absent ✗ | Le Parisien, 0,797 | 0,64 |
| 20minutes.fr | absent ✗ | 0,65, logo non retrouvé | — |
| liberation.fr | non calculé (HTTP 403) | — | — |
| orange.fr, mobile.free.fr (témoins hors presse) | absent ✓ | 0,58 et 0,62 | — |
| netflix.com, arte.tv, spotify.com, nike.com, franceinfo.fr, boursorama.com (témoins, plusieurs à fond sombre) | absent ✓ | 0,50 à 0,69 | — |

**Bilan :** 5 médias sur 8 reconnus (Le Monde grâce au négatif), aucun faux positif sur 8 témoins, dont plusieurs à fond sombre. La banque Phishpedia donne les mêmes résultats qu'avant le négatif. La marque juste est toujours la plus proche quand elle est trouvée, avec un écart net sur la deuxième.

**Ratés restants :** le Sénat (0,862, juste sous le seuil) et Le Parisien (0,80) ne sont pas en négatif : leur logo de site diffère de la référence Wikidata (version, recadrage). 20 Minutes n'est pas retrouvé. Il faudrait les logos tels qu'affichés sur les sites (paquet restreint A09, après F02).

## Limites connues

- **Logos de même style.** Deux logos fictifs différents, construits avec les mêmes formes et la même police, dépassent parfois le seuil de 0,87. Phishpedia signale le même type de faux positif. Les titres de presse en lettres gothiques ou à empattements y sont exposés. Il faut donc calibrer le seuil sur de vrais logos de médias, et regarder `ecart_deuxieme`.
- **Logos-mots de même style, sans clé Mistral.** Sans OCR, deux logos-mots de même style ne sont comparés que sur leur forme (Le Figaro et Blockchain : 0,83, à 0,04 du seuil). Les titres de presse français se ressemblent beaucoup : la vérification par l'OCR, ou à défaut un seuil calibré sur la vraie banque, est indispensable avant usage réel. **L'OCR Mistral sur des logos n'a pas encore été essayé** : il faudra vérifier qu'il lit bien les titres stylisés (gothique du Monde) au lieu de les rendre comme des images.
- **Logos refaits.** Une banque périmée ne reconnaît pas le nouveau logo (sg.fr). Il faut le logo actuel, et garder les anciens comme variantes.
- **Sites qui bloquent les navigateurs automatiques** (HTTP 403) : non calculé.
- **Logos en image de fond CSS** : ce ne sont ni des `img` ni des `svg`, donc on ne les repère pas. Seul le détecteur de Phishpedia les trouverait. Les shadow DOM **fermés** ne sont pas parcourus non plus.
- **Fenêtres de cookies** : le masquage repose sur des règles simples. Un petit bandeau sans nom reconnaissable peut passer.
- **Transparence** : posée sur du blanc, comme les marges de Phishpedia.
- **Attaques adversariales** : Phishpedia ajoute une défense (masquage du gradient), que nous n'avons pas reprise.
- **Isolation** : le bac à sable de Chromium n'équivaut pas à une machine jetable. Le conteneur est reporté (voir architecture-repo.md).

## Poids du modèle siamois

- Fichier : `data/modeles/phishpedia/resnetv2_rgb_new.pth.tar` (190 Mo, jamais versionné).
- Commande : `python -m eidolon.indices.visuel --telecharger-poids`.
- Source : la copie Hugging Face de [code-philia/Phishpedia](https://huggingface.co/code-philia/Phishpedia), probablement le laboratoire du premier auteur (non confirmé). Le Google Drive officiel refuse les téléchargements dès que son quota est dépassé.
- Vérification : empreinte SHA-256 `358040750456…010ec`, chargement sans exécution de code (`torch.load(weights_only=True)`), chargement strict de toutes les couches. Notre architecture donne exactement la même sortie que celle de Phishpedia.
- Licences : le code de Phishpedia est sous **CC0**, l'architecture ResNetV2 sous **Apache 2.0** (Google, en-tête gardé dans `_bit_resnetv2.py`). **Les poids n'ont pas de licence déclarée** : à vérifier avant toute diffusion du modèle ou démonstration publique.

## À faire

1. **Banque de logos des médias** (A09, Rose) : branchée. Restent le paquet restreint (après validation F02), le rendu des SVG en bac à sable et les variantes anciennes des logos refaits.
2. **Calibrage** sur des paires construites avec la banque, selon le protocole de Phishpedia : taux de bonne marque identifiée, précision, rappel. Positifs : logo contre ses variantes et ses copies retouchées. Négatifs : logos d'autres médias, surtout ceux de même style. Les domaines RRN ne servent qu'à la mesure, dans `evaluation/`.
3. **Juge en cas de doute** : branché sur la passerelle LLM de la sandbox (Claude Haiku) et essayé (voir la méthode). Mistral OCR n'est pas proposé par la passerelle (à demander à l'équipe Skaff) et Vertex est bloqué par une règle de l'organisation GCP. **À valider avec F02 avant tout usage réel** : l'image des zones de logo et le logo de référence partent chez un tiers (passerelle de la sandbox, puis Google Vertex AI pour Claude ; sous-traitant, à inscrire au registre).
4. **Branchement T02** : `contexte["visuel"] = visuel.construire_contexte()` et, si possible, `contexte["cibles"]` construit à partir des `cible` des Evidence de B01.
5. **Score B06** : `visuel` « absent » compte pour 0 et ferait baisser le score des sites sans logo imité. Décider s'il passe en indice d'appoint (comme `infra`) tant que la banque est incomplète.

## Utilisation

```bash
.venv/bin/python -m pip install -e ".[visuel]"
.venv/bin/python -m playwright install chromium-headless-shell
.venv/bin/python -m eidolon.indices.visuel --telecharger-poids
```

```python
from eidolon.indices import visuel
ctx = visuel.construire_contexte()   # banque data/reference/logos/ (cache), modèle siamois, juge ou OCR selon le .env
evidences = visuel.evaluer_lot(candidats, {"visuel": ctx, "calcule_le": "2026-12-03T10:00:00Z"})
```

### OCR Mistral

Sans configuration, pas d'OCR : les paires entre 0,87 et 0,95 sont gardées sans vérification du nom. Ordre de choix : OpenRouter, puis Vertex AI, puis l'API de Mistral.

**Par OpenRouter (choix actuel).** `OPENROUTER_API_KEY=sk-or-…` dans `.env` (ignoré par Git). Ce n'est pas Mistral OCR (OpenRouter ne le sert que pour les PDF) : un modèle de vision recopie le texte du logo, `ocr.modele_openrouter` dans `visuel.toml` (`mistralai/mistral-small-2603`, environ 0,0002 $ par logo). Limite : un modèle de langue peut reconnaître la marque au lieu de lire les lettres (« LE FIGAR0 » rendu « LE FIGARO ») ; la consigne demande une copie lettre à lettre, à vérifier sur des logos imités. Les fournisseurs qui conservent les données sont exclus (`data_collection: deny`). Pour limiter les coûts : un plafond de crédit sur la clé, dans les réglages d'OpenRouter.

**Par Vertex AI (Google Cloud), sans clé API.** Le jeton vient du compte connecté à `gcloud`.

1. Dans le projet GCP : activer l'API Vertex AI (`gcloud services enable aiplatform.googleapis.com --project=<projet>`), puis activer **Mistral OCR (25.05)** dans le Model Garden de la console (bouton « Activer », conditions de la Marketplace, facturé à la page).
2. Se connecter : `gcloud auth login` avec un compte qui a le rôle `roles/aiplatform.user` sur le projet.
3. Dans `.env` (ignoré par Git ; ce ne sont pas des secrets) :

```bash
VERTEX_PROJET=<projet>
VERTEX_REGION=europe-west4        # défaut ; région UE, les images restent dans l'UE
VERTEX_COMPTE=<compte gcloud>     # facultatif, si ce n'est pas le compte actif de gcloud
```

**Par l'API de Mistral.** `MISTRAL_API_KEY=…` dans `.env`. Si `VERTEX_PROJET` est présent, il l'emporte.

## Conformité (F02)

[docs/conformite-cnil.md](conformite-cnil.md) pose pour B05 : « Sandbox et fixtures autorisées, pas de captures réelles diffusées ». En pratique :
- aucune capture n'est écrite sur disque par l'indice ;
- aucune adresse non publique n'est ouverte (127.0.0.1, 10.x, 169.254.x…) : un domaine candidat peut pointer vers le réseau interne du service. La page, ses images et ses redirections sont vérifiées une à une (même garde que B04) ; la capture est alors « non calculé ». Limite : la résolution DNS est refaite à la requête, et les redirections des scripts ne sont pas revérifiées ;
- l'Evidence ne garde que des nombres et l'URL ;
- les tests n'utilisent que des logos synthétiques dessinés à la volée et des pages locales fictives.

Les essais sur des sites réels ont été faits hors du dépôt. Les captures de sites réels en production restent soumises à la validation de F02.
