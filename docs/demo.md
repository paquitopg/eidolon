# Démo hors ligne (T04)

Deux commandes. `make demo-preparer` se lance la veille, avec le réseau : elle calcule un instantané de démo à heure fixe dans `data/demo/`. `make demo` se lance le jour J, sans réseau : elle sert cet instantané dans l'interface analyste. La démo ne lit ni n'écrit rien dans `data/out/` (les vraies journées) ni dans `data/out/revues.jsonl` (les vraies décisions).

## Ce que montre l'instantané

| | Défaut | Réglage |
|---|---|---|
| Journée Afnic | 2026-12-01 | `.venv/bin/python -I scripts/demo.py preparer --jour 2026-11-30` |
| Extrait certstream | 10 premières minutes de 2026-12-02, 12 h UTC (préparation : 5 min ; une heure entière en prendrait environ 30) | `--heure 2026-12-02/09 --minutes 15` |
| Heure de calcul figée | 2026-12-02T13:00:00Z | `--calcule-le` |
| Corpus RSS (indice de contenu) | 7 jours avant l'heure de calcul, copiés une fois dans `data/demo/rss/` | après un changement de `--calcule-le`, supprimer `data/demo/rss/` pour le recopier |
| Candidats fictifs | `tests/fixtures/demo/candidats_fictifs.jsonl` | ajouter une ligne (provenance « fictif » obligatoire) |
| Titres de leurs sites | `data/demo/sites.json` | à éditer, puis relancer `make demo-preparer` |

Les données Afnic et certstream sont réelles. Les candidats fictifs et leurs titres sont inventés : ils portent le badge « fictif » jusqu'à l'alerte. La chaîne ne sert leurs titres qu'aux candidats fictifs ; un domaine réel reçoit une liste vide, donc « non calculé » pour le contenu, et aucun site n'est lu. **À dire à l'oral :** « ce domaine est fictif, monté pour montrer l'indice de contenu ; les autres alertes viennent de vraies données du 1er et du 2 décembre ».

`data/demo/sites.json` est créé au premier passage : pour chaque candidat fictif, des titres du corpus recopiés à l'identique (copier-coller) et les titres inventés de `tests/fixtures/demo/sites_fictifs.json`. Pour montrer des reformulations, réécrire quelques titres avec d'autres mots puis relancer. Ce fichier contient des titres de presse : il reste dans `data/`, jamais dans Git.

## La veille (avec le réseau)

1. Installer : `uv pip install --python .venv/bin/python -e ".[app,contenu]"` (ou `pip install -e ".[app,contenu]"`), puis `make donnees`.
2. Le corpus RSS est dans `data/rss/` sur la machine qui l'archive ; ailleurs, le copier depuis le préfixe privé `s3://paquitop/eidolon-prive/rss/` (identifiants Vault).
3. Le modèle de l'indice de contenu doit être dans `data/models/` (téléchargé au premier calcul avec le réseau, voir [indices/README.md](../src/eidolon/indices/README.md)). `make demo-preparer` vérifie qu'il se charge hors ligne et s'arrête sinon.
4. `make demo-preparer`. Il construit le front si besoin, retélécharge l'heure certstream si elle manque (`scripts/sync_s3.sh` déplace vers le S3 les heures fermées de `data/certstream/`), puis écrit `data/demo/manifeste.json` : commit, journée, heure, minutes extraites, nombre d'alertes, d'alertes levées et d'alertes fictives, durée.
5. Répéter avec `make demo`. Deux préparations avec les mêmes réglages donnent les mêmes alertes, dans le même ordre (fichiers identiques une fois décompressés).
6. Faire les captures et la vidéo du scénario (F05) après le gel, sur cet instantané. Les copier, avec `data/demo/`, sur le préfixe privé `s3://paquitop/eidolon-prive/demo/` et sur un ordinateur portable.

## Le jour J (sans réseau)

```bash
make demo            # http://127.0.0.1:8000 ; autre port : make demo PORT=8001
```

`make demo` vérifie en quelques secondes l'instantané, le front construit, fastapi et le port, et s'arrête avec un message qui dit quoi faire. Il lit ensuite tout l'instantané avant d'ouvrir le port (environ 70 s pour la journée Afnic et 10 minutes de certstream, mesuré le 3/12) : **le lancer deux minutes avant de passer devant le jury**, puis attendre la ligne « Démo sur http://… ». Ensuite, chaque écran répond en quelques secondes. Il vide les revues de démo (`data/demo/revues.jsonl`) : chaque démo part de zéro décision. Il ne lance jamais npm, ne contacte ni Hugging Face ni le S3, et ne lit aucun site.

Ouvrir l'interface par le proxy du service VSCode : `echo "$VSCODE_PROXY_URI" | sed 's/{{port}}/8000/'` donne `https://<service>.user.lab.sspcloud.fr/proxy/8000/` (garder le `/` final ; aussi dans le panneau « Ports » de VSCode). L'adresse demande d'être connecté au service : dans le navigateur où VSCode est ouvert, rien à faire ; ailleurs, le mot de passe du service (Onyxia, « Mes services »). Page blanche : rechargement forcé (`Ctrl+Shift+R`). À vérifier pendant la répétition, sur le poste et le réseau de la salle.

### Ouvrir la démo au jury

**Ne jamais donner le mot de passe du service VSCode** : il ouvre le terminal, le dépôt avec ses identifiants, Vault et le S3. Le jury reçoit un identifiant propre à la démo.

1. Une fois : un mot de passe dans `.env` (ignoré par Git), par exemple `echo "EIDOLON_DEMO_MOT_DE_PASSE=$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(12))')" >> .env && chmod 600 .env`. Le lire avec `grep EIDOLON_DEMO .env`.
2. `make demo-jury` : la même démo, sur le port 5000 du service (avec les 6 faux sites de `evaluation/README.md` mêlés à de vrais `.fr` : `make demo-jury SORTIES=data/evaluation/demo_dec1/front`), protégée par l'identifiant `jury` et ce mot de passe (toute l'interface, page et API). Sans mot de passe, la commande refuse de s'ouvrir hors du service.
3. Adresse à donner au jury : celle du port utilisateur du service Onyxia, `https://user-<compte>-<numéro>-user.user.lab.sspcloud.fr` (Ingress créé par Onyxia, HTTPS avec le certificat de la plateforme ; `kubectl get ingress` la donne). Aucun objet Kubernetes à créer.
4. Vérifier depuis un autre appareil (téléphone en 4G) : la page demande l'identifiant, puis s'affiche.

Limites : un seul processus (quelques membres du jury en même temps, pas cinquante) ; l'adresse tombe si le service VSCode s'arrête (alors : vidéo et captures) ; le jury voit les revues des autres, effacées au prochain lancement. Après le jury : Ctrl-C (ou arrêter la tâche), et changer le mot de passe avant une autre ouverture. Accord de F02 (Chiara) et de T05 (Omar) le 3/12.

## Gel des fonctionnalités

- À partir de la préparation finale : plus de fusion dans `main` qui touche `src/`, `app/` ou `scripts/`, sauf correctif de démo accepté par Paco.
- Marquer le commit de la préparation finale d'un tag par démo, `demo-<jalon>` (par exemple `demo-j3`, déjà posé) : `git tag demo-<jalon> && git push origin demo-<jalon>`. Le manifeste donne aussi le commit ; il doit être celui du tag.
- Sur le service de démo : plus de `make maj` ni de `git pull` ; ne pas supprimer `data/demo/`.

## Plan de secours

- Si `make demo` échoue, ou si l'interface ne s'affiche pas dans les 30 secondes qui suivent la ligne « Démo sur http://… » : passer aux captures, puis à la vidéo, sans chercher à réparer devant le jury.
- Captures et vidéo hors du service Onyxia (ordinateur portable et clé USB), en plus du préfixe privé du S3.
- Si le service Onyxia est perdu et qu'il reste du réseau : un nouveau service, `make installer`, copier `data/demo/` depuis le préfixe privé, construire le front (`make app/web/dist/index.html`), puis `make demo`. Compter 15 minutes ; sinon, captures et vidéo.
