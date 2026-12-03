# F05 — Scénario de démo (5 minutes)

**Statut : rédigé et relu par Kays le 3/12/2026.** Kays porte le **déroulé à l'écran** (quelles fiches,
dans quel ordre, que faire si ça casse) : c'est elle qui a construit la file (E03) et la fiche (E04).
Paco tient T04 (le site qui tourne le jour J), mais la relecture du déroulé et la présence des 2 fiches
repères dans l'instantané sont vérifiées **par nous** (fixtures qu'on contrôle + repérage dans les
données) — rien à demander à Paco. Le pitch est volontairement **minimal** ici ; les quelques points
de récit et de sourcing qui relèvent de l'Analyse sont marqués `[à confirmer avec l'Analyse]` — à
verrouiller avec Arthur/Chiara, hors de ce fichier.

Ce document est le déroulé **minute par minute** de ce qu'on dit et montre devant le jury. Il ne
remplace pas :
- [docs/demo.md](../demo.md) — **comment faire tourner** la machine de démo (`make demo`, instantané,
  plan de secours). À lire et à exécuter avant d'arriver dans la salle.
- [parcours-analyste.md](parcours-analyste.md) — **ce que voit** l'analyste (E01, maquette V0.6).
- [docs/jury.md](../jury.md) — **à qui on parle** (14 membres) et les questions à anticiper.

Règle de langage, partout (README du dossier) : « indice », « piste », **jamais** « faux média » ni
« verdict » sur un domaine réel. Le score **priorise**, il ne conclut pas.

---

## Avant d'entrer dans la salle (préparation)

Suivre [docs/demo.md](../demo.md). En résumé, et dans l'ordre :

1. `make demo` lancé **deux minutes avant** de passer (il lit tout l'instantané avant d'ouvrir le
   port ; attendre la ligne « Démo sur http://… »). Ne pas le lancer devant le jury.
2. Onglet navigateur déjà ouvert sur la **file d'alertes** (E03), triée par score décroissant.
3. Le **manifeste** sous les yeux (`data/demo/manifeste.json`) : il donne les vrais chiffres du jour
   (nombre d'alertes, alertes levées, alertes fictives) et le commit. On **lit ces chiffres à l'écran**,
   on n'en annonce aucun de mémoire (règle : pas de chiffre inventé).
4. **Une** fiche repérée à l'avance (onglet ou URL notée) : le **candidat fictif** de contenu
   (`lemonde-actu-info.fr` ou `brest-quotidien-info.fr`). Le moment de rigueur (3:30, panne ≠ absence)
   se montre sur **n'importe quelle** fiche — les états « Calculé, négatif » et « Non calculé » y sont
   côte à côte —, pas besoin d'en repérer une seconde.
5. Captures + vidéo de secours accessibles **hors** du service Onyxia (portable, clé USB). Si l'écran
   lâche, on bascule dessus sans réparer devant le jury ([plan de secours, demo.md](../demo.md#plan-de-secours)).

Répartition à l'oral `[à confirmer Arthur]` : Arthur porte l'accroche et la clôture (le récit, le
« pourquoi »), Kays conduit l'écran (le « comment »). Un seul clavier, pour ne pas se marcher dessus.

---

## Le déroulé (5 minutes)

Minutage indicatif. Si on prend du retard, c'est le bloc **3:30 (robustesse)** qu'on raccourcit, jamais
la **conformité** (4:15) : la CNIL est dans le jury.

> **Relu écran par écran le 3/12 sur la vraie journée du 30/11** (`make app`, 4597 domaines). Les blocs
> 1:10, 3:30, 4:15 passent tels quels. Trois points relevés, intégrés ci-dessous : les **cartes KPI**
> existent déjà ; sur le 30/11 **« Alertes levées » = 0** (seuil 90, meilleurs scores à 88) → il faut
> l'instantané avec les **fictifs** qui franchissent le seuil, sinon l'accroche chiffrée se fait sur
> « à examiner » ; le bloc **3:30 se montre sur la fiche déjà ouverte** (pas de 2ᵉ fiche à chercher).

### 0:00 → 0:40 — Le problème (récit)

- Des campagnes de désinformation **usurpent de vrais médias** et de vraies institutions : un domaine
  qui ressemble, un site qui reprend la charte, du contenu reformulé. Modes opératoires connus :
  **Matriochka / Operation Overload** et **Doppelgänger**. `[à confirmer avec l'Analyse : exemples
  exacts et sourcés — Guillaume Kuster, du jury, a enquêté sur Matriochka ; ne citer que du vérifié.]`
- La France et les médias français en sont des cibles. `[à confirmer avec l'Analyse : mention de
  `diplomatie.gouv[.]fm` comme cas réel — jury.md le recommande ; vérifier d'abord qu'un cas équivalent
  est bien présent dans l'instantané figé, sinon on s'appuie sur le candidat fictif du bloc 2:20.]`
- Une phrase de cadrage : « Un analyste type VIGINUM voit arriver des milliers de nouveaux domaines par
  jour. Il ne peut pas tous les ouvrir. »

### 0:40 → 1:10 — Ce que fait eidolon, en une phrase (récit → écran)

- **eidolon est une sentinelle** : il surveille les nouveaux domaines (Afnic, Certificate Transparency),
  calcule des **indices** expliqués (nom, commune + presse, infrastructure, contenu), en tire un **score
  de priorité**, et les classe dans une **file d'alertes**. L'analyste décide ; **rien n'est
  automatique**, aucun verdict sur un média réel.
- Transition vers l'écran : « Voilà ce qu'il voit un matin. »

### 1:10 → 2:20 — La file et une fiche (Kays conduit l'écran)

- **La file (E03).** Lire à l'écran le volume du jour via les **4 cartes KPI** en haut (Domaines
  analysés / Alertes levées / À examiner / À approfondir). Accroche sur **« Domaines analysés »** et
  **« À examiner »** (gros volume, le vrai argument de tri) ; n'insister sur **« Alertes levées »** que
  si l'instantané en a au moins une (sur le 30/11 brut, c'est 0 — seuil 90, scores à 88). Montrer aussi :
  - le **tri par score décroissant** — les pistes les plus prioritaires en haut ;
  - un **filtre** (par indice, par source, par statut de revue) — comment un analyste se concentre ;
  - la **légende** (visible en haut de la fiche) : « Le score priorise les alertes, il ne constitue pas
    un verdict. » La lire à voix haute : c'est notre garde-fou, et deux membres du jury (CNIL, Inria)
    jugent la rigueur.
- **Ouvrir une fiche (E04).** Prendre une alerte à score élevé. Montrer, dans l'ordre de la maquette :
  - le domaine (neutralisé à l'écran), sa **provenance** et sa **date** ;
  - les **indices un par un** avec leur **état** (calculé / absent / non calculé / erreur), leur
    **force**, leur **référence** et une **phrase d'explication** — « on ne demande pas de nous croire,
    on montre *pourquoi* » ;
  - les boutons de **revue** (À examiner, Confirmé, À approfondir, Écarté, Indéterminé) : la décision
    est **humaine** et séparée du score.

### 2:20 → 3:30 — Le différenciateur : le contenu reformulé (écran Kays, récit)

- Ouvrir le **candidat fictif** préparé (`lemonde-actu-info.fr` ou `brest-quotidien-info.fr`).
- **À dire à l'oral, obligatoirement** (demo.md) : « Ce domaine est **fictif**, monté par nous pour
  montrer l'indice de contenu ; il porte le **badge fictif** dans toute l'interface. Les autres alertes
  viennent de **vraies données** Afnic / certstream. »
- Montrer l'**indice de contenu (D3lta)** : il repère un article **reformulé** à partir d'un vrai média.
  `[à confirmer avec l'Analyse : formulation du différenciateur.]` C'est ce qui distingue un **faux
  média** d'un
  simple site d'hameçonnage ou d'un typosquattage de marque — la réponse directe au « ça existe déjà
  (dnstwist, Certificate Transparency) » que poseront les industriels du jury (jury.md, point 5).

### 3:30 → 4:15 — Rigueur : une panne n'est pas une absence (Kays)

- **Rester sur la fiche déjà ouverte** : le tableau des indices montre les deux états côte à côte —
  « **Calculé, négatif** » (l'indice a tourné, rien trouvé) et « **Non calculé** » (l'indice n'a pas
  pu tourner). Pas besoin d'ouvrir une autre fiche. Pointer la colonne **Statut**.
- Message : « eidolon ne confond jamais *l'indice n'a rien trouvé* avec *l'indice n'a pas pu tourner*.
  Chaque état est distinct et affiché. » C'est vérifié par nos tests d'intégration (T03). Ce point
  parle à Fabien Tarissan (CNRS, réseaux) et à Sandrine Mazetier (Inria) : on **ne surinterprète pas**.
- Enchaîner sur la sortie analyste : « Et quand l'analyste veut pousser une piste dans son outil… »

### 4:15 → 4:40 — Le format de l'analyste FIMI : export STIX / OpenCTI (Kays)

- eidolon exporte un **bundle STIX 2.1** importable dans **OpenCTI** (l'outil de VIGINUM) : un
  `domain-name` observé, un `indicator` **priorisé** (le score, jamais un type « malveillant »), les
  **groupes d'infrastructure**, et les techniques **DISARM** potentiellement associées — jamais pour un
  indice absent ou en erreur. Le marquage **fictif ne se perd pas** à l'export.
- Montrer le fichier / un import si une instance est dispo ; sinon, le bundle à l'écran suffit. `[à
  confirmer : import OpenCTI réel jamais testé — ne pas le promettre si l'instance n'est pas prête.]`

### 4:40 → 5:00 — Souveraineté, conformité, clôture (récit)

- **Souveraineté concrète** : développé et déployable sur **Onyxia / SSPCloud** (plateforme de l'Insee),
  code libre sous **EUPL**, **modèles ouverts** exécutés sur place.
- **Conformité** : pseudonymisation, durée de conservation, journal des collectes — la diapositive F02
  (conformite-cnil.md) reste visible.
- Phrase de fin `[à confirmer avec l'Analyse]` : « eidolon **détecte et explique** ; l'analyste **décide**. »

---

## Ce qu'on montre en cas d'erreur ou de données manquantes (exigé par F05)

La démo a été pensée pour **tenir même quand ça casse** — c'est un argument, pas un risque caché :

- **Un indice en « non calculé » / « erreur »** : montré volontairement au bloc 3:30. Démontre qu'une
  panne isolée n'est pas confondue avec une absence (T03).
- **Un domaine sans contenu** : un domaine réel reçoit une liste de titres vide → contenu « non
  calculé », aucun site réel n'est lu (demo.md). À signaler si la question vient.
- **Si `make demo` échoue ou l'écran ne s'affiche pas** : basculer sur captures puis vidéo, sans réparer
  devant le jury ([plan de secours](../demo.md#plan-de-secours)). Prévenir l'orateur d'un mot convenu.
- **Si le service Onyxia tombe** : vidéo et captures hors service (portable / clé USB).

## Questions du jury à anticiper

Préparées dans [docs/jury.md](../jury.md) — s'y référer et répartir les réponses `[à confirmer avec l'Analyse]` :
coordination étage 2 vs coïncidence (Tarissan), exemples Matriochka exacts (Kuster), conformité CNIL,
accès plateformes via l'Arcom (DSA art. 40), « le typosquatting existe déjà » (industriels),
souveraineté (DINUM), deepfake audio écarté (pyannoteAI).

## À faire avant le gel (checklist)

- [x] Kays relit le **déroulé à l'écran** contre l'appli réelle (fait le 3/12 sur la journée du 30/11).
- [ ] Vérifier que l'instantané figé contient **au moins une alerte levée** (seuil 90) et la fiche
      **fictive** de contenu — sinon l'accroche chiffrée se fait sur « à examiner » (voir note du déroulé).
- [ ] L'Analyse (Arthur / Chiara) tranche les `[à confirmer avec l'Analyse]` et verrouille les exemples sourcés.
- [ ] Vérifier que les deux fiches repères (fictif + indice en erreur) sont bien dans l'instantané figé.
- [ ] Répétition chronométrée sur le poste et le réseau de la salle (demo.md recommande de tester le
      proxy VSCode et l'accès jury pendant la répétition).
- [ ] Captures + vidéo faites **après le gel**, sur l'instantané, copiées hors Onyxia.
