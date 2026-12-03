# Vocabulaire journalistique tiré des titres CPPAP

> **Document historique (état au 2/12).** Étude de faisabilité. Ses perspectives sont réalisées : lexique v1 annoté (A04) et branché dans B02 ([indice-commune-presse.md](../indice-commune-presse.md)). Pour l'état actuel : [etat-projet.md](../etat-projet.md) et [TODO.md](../../TODO.md).

Étude de faisabilité pour l'indice « nom qui ressemble à un titre de presse locale » (nom de commune + mot de presse), proposé après la campagne CopyCop de plus de 100 faux sites `.fr` de presse locale (voir [rapport-municipales-2026.md](../rapport-municipales-2026.md) et [questions-ouvertes.md](../questions-ouvertes.md)).

Question : peut-on **extraire des données** le lexique des mots de presse, plutôt que de l'écrire à la main ?

## Méthode

1. Seuls les titres de type `name` sont retenus (les titres-domaines des SPEL ne se découpent pas en mots), dédoublonnés après normalisation : **24 269 titres**.
2. Découpage en mots ; retrait d'une liste fermée de mots-outils, des nombres et des lettres isolées.
3. Pour chaque mot : nombre de titres qui le contiennent, dont titres en ligne et titres d'information politique et générale (IPG).
4. Présence dans les **domaines** CPPAP (2 222) : comme mot séparé par un tiret, ou comme sous-chaîne (mots de 4 lettres et plus).
5. Comparaison avec un **lexique a priori** de 53 mots de presse (journal, gazette, écho, courrier, hebdo, infos…), écrit sans regarder les domaines positifs du benchmark.

## Résultats

| Mesure | Valeur |
|---|---|
| Mots présents dans au moins 5 titres | 2 304 |
| Bigrammes présents dans au moins 10 titres | 822 |
| Mots du lexique a priori parmi les 100 plus fréquents | 21 |
| Titres contenant un mot du lexique | 33 % (titres en ligne : 19 %) |
| Domaines contenant un mot du lexique, séparé par un tiret | 7,9 % |
| Domaines contenant un mot du lexique, en sous-chaîne | 29 % |

Les 10 mots les plus fréquents : magazine (1 435 titres), journal (1 166), bulletin (1 018), revue (763), lettre (729), édition (722), information (436), france (369), saint (319), mag (266).

## Ce qu'on en retient

1. **L'extraction est faisable** : les mots de presse dominent le classement, et les données en font émerger que le lexique a priori ignorait (`edition`, `information`, `mensuel`, `newsletter`).
2. **Elle n'est pas utilisable telle quelle.** Le classement mélange quatre familles, à séparer :
   - les mots de presse (la cible) ;
   - les **lieux** (`france`, `saint`, `loire`, `sud`, `pays`) ;
   - les **organisations** (`cfdt`, `cgt`, `paroisse`, `union`) ;
   - les **thèmes** (`sante`, `droit`, `histoire`, `ecole`).
3. **Le corpus est biaisé** vers la presse imprimée associative, syndicale et paroissiale (« bulletin » est 3ᵉ). Les faux sites de presse locale imitent plutôt les quotidiens régionaux.
4. **Les domaines sont collés** (`lejournaldemontreuil.fr`). Seuls 7,9 % contiennent un mot de presse séparé par un tiret, contre 29 % en sous-chaîne. L'indice devra **découper les noms de domaine**. Une recherche de sous-chaîne courte (`info`, `mag`) serait trop bruitée.

## Perspectives

- **Lexique annoté** : les 300 premiers mots et les principaux bigrammes, classés dans les quatre familles par deux personnes, avec mesure de l'accord. Environ une heure.
- **Référentiel des communes** (Code officiel géographique de l'Insee, licence ouverte) : il fournit la partie « nom de commune » de l'indice et repère d'office les noms de lieux du lexique.
- **Évaluation** : les domaines CPPAP de vrais médias locaux qui combinent une commune et un mot de presse (`lejournaldemontreuil.fr`) sont exactement les cas où l'indice se déclenchera à tort. Ce sont les négatifs difficiles à présenter honnêtement au jury.
- **Statut de l'indice** : c'est une **piste** pour orienter l'analyste, jamais une preuve de malveillance. Un vrai journal local a, par construction, ce type de nom.
