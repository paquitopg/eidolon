# Point d'entrée unique. `make` sans argument liste les commandes.
PY := .venv/bin/python
# Python 3.12 ou 3.13 (pyproject.toml) ; les services Onyxia ont aussi python3 en 3.14, inutilisable ici.
PYTHON ?= $(shell command -v python3.13 || command -v python3.12 || echo python3)
# Heures certstream à télécharger en plus, ex. : make donnees CERTSTREAM=2026-12-02/12  (ou CERTSTREAM=tout)
CERTSTREAM ?=

.PHONY: aide installer donnees test refs app
aide:
	@echo "make installer  crée .venv et installe le paquet eidolon avec ses dépendances"
	@echo "make onyxia     service neuf (Onyxia ou poste) : installe, télécharge, construit, calcule une journée et vérifie (T05)"
	@echo "make verifier   contrôle qu'un service est prêt (Python, données, sorties, front, API) : docs/deploiement-onyxia.md"
	@echo "make maj        tout mettre à jour d'un coup : git pull, dépendances, données (make donnees)"
	@echo "make donnees    télécharge et met à jour les données de l'équipe (S3, sans identifiants) dans data/"
	@echo "                options : CERTSTREAM=2026-12-02/12 (une heure) ou CERTSTREAM=tout (plus de 1 Go)"
	@echo "make pipeline   produit les alertes d'une journée Afnic dans data/out/ (T02)"
	@echo "make infra JOUR=2026-12-02  score infra (B03) de tous les domaines certstream du jour → data/infra/"
	@echo "                option : JOUR=2026-11-30 (défaut : la dernière journée téléchargée)"
	@echo "make test       lance tous les tests (pytest dans tests/, unittest dans scripts/)"
	@echo "make refs       reconstruit les référentiels hors ligne (scripts/run_cppap.sh)"
	@echo "make logos      récupère le référentiel visuel A09 (paquet public, sans identifiants) dans data/reference/logos/"
	@echo "                options : LIVRAISON=<id> ; vérifier un paquet copié : make logos VERIFIER=<dossier>"
	@echo "make app        construit le front et lance l'interface analyste sur http://127.0.0.1:8000"
	@echo "                options : DONNEES=fixtures ou DONNEES=sorties (défaut : sorties si data/out/alerts/ contient un fichier)"
	@echo "make demo-preparer  la veille, avec le réseau : calcule l'instantané de démo dans data/demo/ (docs/demo.md)"
	@echo "make demo       le jour J, sans réseau : sert l'instantané de démo sur http://127.0.0.1:8000 (option PORT=8001)"
	@echo "make demo-jury  la démo ouverte au jury sur l'adresse publique du service (port 5000), avec le mot de passe de .env"

installer:
	@# Sans le paquet python3.X-venv (images Onyxia), ensurepip manque : venv sans pip, puis pip installé par get-pip.py.
	$(PYTHON) -m venv .venv || { rm -rf .venv && $(PYTHON) -m venv --without-pip .venv \
		&& $(PY) -c "import urllib.request; exec(urllib.request.urlopen('https://bootstrap.pypa.io/get-pip.py').read())" -q; }
	$(PY) -m pip install -q -e ".[app]"

donnees:
	$(PY) -I scripts/telecharger_donnees.py $(if $(CERTSTREAM),--certstream $(CERTSTREAM))
	-$(PY) -I scripts/recuperer_ressources_b01.py  # dictionnaires B01/B02 (web2 reconstruit) + vérification, sans arrêter make

# T05 : tout installer et vérifier sur un service neuf (Onyxia ou poste local), en une commande.
# Étapes : environnement, données (dictionnaires compris), front, une journée de pipeline, contrôle final (docs/deploiement-onyxia.md).
.PHONY: onyxia verifier
onyxia:
	@$(PY) -c "import eidolon, fastapi" 2>/dev/null || $(MAKE) --no-print-directory installer  # aussi si une installation a été interrompue
	$(MAKE) --no-print-directory donnees
	$(MAKE) --no-print-directory app/web/dist/index.html
	$(MAKE) --no-print-directory pipeline
	$(MAKE) --no-print-directory verifier

verifier:
	$(PY) -I scripts/verifier_service.py

# Tout mettre à jour d'un coup, à lancer après chaque fusion dans main (ou en début de journée).
.PHONY: maj
maj:
	@if git rev-parse --abbrev-ref @{u} >/dev/null 2>&1; then \
	   git pull --ff-only || { echo "git pull impossible (modifications locales ?) : le faire à la main, puis make maj"; exit 1; }; \
	 else echo "branche locale sans équivalent sur GitHub : pas de git pull"; fi
	@# pip si .venv vient de make installer ; uv si .venv a été créé avec uv (pas de pip dedans)
	@if $(PY) -m pip --version >/dev/null 2>&1; then $(PY) -m pip install -q -e ".[app]"; \
	 else uv pip install -q --python $(PY) -e ".[app]"; fi
	$(MAKE) --no-print-directory donnees

# T02 : fichiers bruts → Candidate → indices → score → data/out/ (lu par l'interface).
# Par défaut, la dernière journée Afnic présente dans data/ ; pour certstream : python -m eidolon.pipeline --help
.PHONY: pipeline
JOUR ?= $(shell ls data/afnic/quotidien 2>/dev/null | grep -E '^[0-9]{8}_CREA_fr.txt$$' | tail -1 | sed -E 's/^([0-9]{4})([0-9]{2})([0-9]{2}).*/\1-\2-\3/')
pipeline:
	@test -n "$(JOUR)" || { echo "Aucune journée Afnic dans data/ : lancer d'abord make donnees"; exit 1; }
	$(PY) -m eidolon.pipeline --jour $(JOUR)

# Score infra (B03) de tous les domaines d'une journée de certstream → data/infra/<jour>.csv.gz (scripts/infra_jour.py)
.PHONY: infra
infra:
	@test -n "$(JOUR)" || { echo "Préciser la journée : make infra JOUR=2026-12-02"; exit 1; }
	$(PY) -I scripts/telecharger_donnees.py --certstream $(JOUR)
	$(PY) -I scripts/infra_jour.py --jour $(JOUR)

test:
	$(PY) -m pytest tests -q -p no:cacheprovider
	cd scripts && ../$(PY) -m unittest -q test_archiver_afnic test_enregistrer_certstream test_premiers_certificats test_archiver_rss

refs:
	./scripts/run_cppap.sh

# A09 : référentiel visuel pour B05. Paquet public lu sans identifiants, SHA-256 vérifiés ; le paquet restreint se
# copie avec la fonction S3 de l'équipe puis se vérifie : make logos VERIFIER=data/reference/logos/<id>/restricted
LIVRAISON ?=
VERIFIER ?=
.PHONY: logos
logos:
	$(PY) -I scripts/recuperer_logos.py $(if $(VERIFIER),--verifier $(VERIFIER),$(if $(LIVRAISON),--livraison $(LIVRAISON)))

# Interface analyste (E02) : API FastAPI (app/api/) qui sert aussi le front React construit (app/web/dist/).
# Le front est (re)construit seulement si ses sources ont changé. Il faut Node.js 18 ou plus ; sans Node (services
# Onyxia), une version figée est téléchargée depuis nodejs.org dans .node/, sans sudo.
DONNEES ?=
NODE_VERSION := v22.12.0
NODE_DIR := $(CURDIR)/.node/node-$(NODE_VERSION)-linux-x64
app/web/dist/index.html: app/web/package.json app/web/index.html app/web/vite.config.js $(wildcard app/web/src/*)
	@command -v npm >/dev/null || test -x $(NODE_DIR)/bin/npm || { echo "Node.js absent : téléchargement de Node $(NODE_VERSION) dans .node/"; \
		mkdir -p .node && curl -fsSL https://nodejs.org/dist/$(NODE_VERSION)/node-$(NODE_VERSION)-linux-x64.tar.gz | tar -xz -C .node; }
	cd app/web && PATH="$(NODE_DIR)/bin:$$PATH" npm ci --no-audit --no-fund && PATH="$(NODE_DIR)/bin:$$PATH" npm run build

app: app/web/dist/index.html
	$(if $(DONNEES),EIDOLON_DONNEES=$(DONNEES)) $(PY) -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000

# T04 : démo hors ligne (docs/demo.md). La veille, avec le réseau : instantané calculé à heure fixe dans data/demo/
# et front construit. Le jour J : make demo ne touche ni au réseau, ni à npm, ni à data/out/.
.PHONY: demo-preparer demo demo-jury
demo-preparer: app/web/dist/index.html
	$(PY) -I scripts/demo.py preparer

demo:
	$(PY) -I scripts/demo.py lancer $(if $(PORT),--port $(PORT)) $(if $(SORTIES),--sorties $(SORTIES))

# Démo ouverte au jury sur l'adresse publique du service (port 5000 d'Onyxia), avec mot de passe (.env)
demo-jury:
	$(PY) -I scripts/demo.py lancer --host 0.0.0.0 --port 5000 $(if $(SORTIES),--sorties $(SORTIES))

# Faux sites de démo (evaluation/README.md) : définition (titres de presse, hors Git) et jeu déjà scoré, sur le
# préfixe S3 privé (identifiants du service). Ensuite : make demo-jury SORTIES=data/evaluation/demo_dec1/front
EIDOLON_S3_PRIVE ?= s3://paquitop/eidolon-prive
.PHONY: demo-faux-donnees demo-faux-envoyer
demo-faux-donnees:
	aws s3 cp $(EIDOLON_S3_PRIVE)/evaluation/demo_sites.json data/evaluation/ --endpoint-url https://$(AWS_S3_ENDPOINT) --only-show-errors
	aws s3 sync $(EIDOLON_S3_PRIVE)/evaluation/demo_dec1 data/evaluation/demo_dec1 --endpoint-url https://$(AWS_S3_ENDPOINT) --only-show-errors

demo-faux-envoyer:
	aws s3 cp data/evaluation/demo_sites.json $(EIDOLON_S3_PRIVE)/evaluation/ --endpoint-url https://$(AWS_S3_ENDPOINT) --only-show-errors
	aws s3 sync data/evaluation/demo_dec1 $(EIDOLON_S3_PRIVE)/evaluation/demo_dec1 --endpoint-url https://$(AWS_S3_ENDPOINT) --only-show-errors
