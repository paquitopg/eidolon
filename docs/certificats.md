# Les certificats TLS et leur usage dans eidolon

Ce qu'est un certificat, pourquoi les journaux Certificate Transparency sont la source principale de l'étage 1, ce qu'on en garde, ce qu'on en fera, et leurs limites. La collecte elle-même (serveur, enregistreur, fenêtre de 36 heures) est décrite dans [donnees.md](donnees.md).

## Ce qu'est un certificat

Quand un navigateur ouvre `https://www.lemonde.fr`, il doit s'assurer que le serveur appartient bien à `lemonde.fr`. La preuve, c'est le **certificat TLS** : un petit fichier dans lequel une **autorité de certification** (Let's Encrypt, Google Trust Services, Sectigo…) atteste que « cette clé appartient à ces noms de domaine ». C'est ce qui affiche le cadenas.

**Certificate Transparency (CT)** ajoute une règle : depuis 2018, les navigateurs n'acceptent un certificat que s'il a été publié dans des **journaux publics**, où l'on ne peut qu'ajouter des entrées. Le but initial est de repérer les certificats émis par erreur ou frauduleusement. L'effet secondaire nous intéresse : **les journaux CT forment une liste publique, quasi en temps réel, de presque tous les nouveaux sites HTTPS du monde.** Notre enregistrement en voit environ **1,1 million par heure**.

Un faux média a besoin du HTTPS : sans lui, le navigateur affiche un avertissement et le lien inspire peu confiance quand il est partagé. Il apparaît donc dans les journaux CT **dès sa mise en ligne**, en général **avant** que des comptes ne commencent à le diffuser.

## Ce que nous gardons

Une ligne JSON par certificat, dans `data/certstream/AAAA-MM-JJ/HH.jsonl.gz` (heure UTC de réception). Exemple réel :

```json
{"recu": 1796202000.017, "domaines": ["swagger.thebindingsite.com"], "not_before": 1796169600,
 "emetteur": "/C=AT/CN=ZeroSSL ECC DV SSL CA 2/O=ZeroSSL GmbH",
 "journal": "https://tiger2027h1.ct.sectigo.com", "serie": "96FADA3AD9288FE3D31B8CC42F7F3E12"}
```

| Champ | Contenu |
|---|---|
| `domaines` | Les noms de domaine couverts par le certificat. **Le champ essentiel** |
| `recu` | Quand nous l'avons vu |
| `not_before` | Début de validité du certificat |
| `emetteur` | L'autorité de certification |
| `journal` | Le journal CT où il est apparu en premier |
| `serie` | Numéro de série. Avec l'émetteur, il identifie le certificat et permet d'éliminer les doublons (un même certificat apparaît dans plusieurs journaux) |

## Usage dans eidolon

1. **Entrée principale de l'étage 1.** Chaque nouveau nom de domaine passe par l'indice « ressemblance du nom » avec la liste de référence. C'est le premier filtre : seuls les noms retenus passent aux indices visuel, contenu reformulé et infrastructure.
2. **Indice d'infrastructure.** Plusieurs domaines ressemblants certifiés dans la même heure par la même autorité forment une « rafale », le schéma observé pour RRN.
3. **Évaluation, avec l'enregistrement de 36 heures.** C'est un échantillon réel du flux, qui permet :
   - de mesurer **combien d'alertes par jour** produit l'indice de nom, le chiffre dont le pitch a besoin ;
   - de tirer au hasard des domaines négatifs pour le score V1 ;
   - de le rejouer pendant la démo, avec un résultat garanti même si le flux en direct tombe.
4. **Historique (crt.sh).** La date du premier certificat de chaque domaine RRN indique à quel moment les journaux CT l'auraient vu (`data/rrn_certificats.csv`).

## Premier coup d'œil sur nos données

Le 02/12/2026, sur **une heure** d'enregistrement (09h-10h UTC), une recherche naïve de quelques noms de médias français (`lemonde`, `lefigaro`, `leparisien`, `liberation`, `20minute`, `ouest-france`, `francetv`, `bfmtv`, `diplomatie`) **à l'intérieur** des noms de domaine renvoie **28 noms, presque tous des fausses alertes** :

- commerces et entreprises : `bellemondeboutique.com`, `liberationcoffee.org` ;
- applications hébergées dont le nom contient une marque : `lemondesert-….azurecontainerapps.io` ;
- sous-domaines légitimes des médias eux-mêmes : `extranetportage.lefigaro.fr`.

Seul `liberation.xyz` correspond au schéma RRN (le nom exact d'un vrai média sur une extension inhabituelle), et il peut très bien être anodin.

**Ce que cela confirme dans l'architecture :**

- l'indice de nom doit comparer des **noms entiers** et des **changements d'extension**, pas chercher un mot à l'intérieur d'un nom, et écarter les sous-domaines des domaines officiels ;
- l'indice **contenu reformulé** est ce qui séparera un vrai faux média du bruit.

## Limites

- **Ni titulaire ni hébergeur.** Un certificat ne dit pas qui a enregistré le domaine ni où le site est hébergé. Il faut d'autres requêtes : données d'enregistrement (RDAP) et DNS.
- **Les certificats génériques (*wildcard*) masquent les sous-domaines.** Un certificat pour `*.exemple.com` couvre tous les sous-domaines sans les nommer. C'est une des raisons pour lesquelles les 140 sous-domaines de Portal Kombat ne conviennent pas à l'étage 1 (voir [architecture.md](architecture.md#score)).
- **Un site sans HTTPS est invisible.**
- **La date du certificat n'est pas la date d'enregistrement.** Un domaine peut être enregistré des mois avant son premier certificat. Pour le `.fr`, la liste quotidienne de l'Afnic donne la date de création.
- **Quelques données personnelles.** Un nom de domaine peut contenir le nom d'une personne (cas observé dans nos données). C'est marginal, mais couvert dans [conformite-cnil.md](conformite-cnil.md) : on ne garde que les noms de domaine et des métadonnées techniques, avec une durée de conservation limitée.
