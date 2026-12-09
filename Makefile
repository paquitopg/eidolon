# Point d'entrée unique. `make` sans argument liste les commandes.
PY := .venv/bin/python
# Python 3.12 ou 3.13 (pyproject.toml) ; les services Onyxia ont aussi python3 en 3.14, inutilisable ici.
PYTHON ?= $(shell command -v python3.13 || command -v python3.12 || echo python3)
# Heures certstream à télécharger en plus, ex. : make donnees CERTSTREAM=2026-12-02/12  (ou CERTSTREAM=tout)
CERTSTREAM ?=
# Journée Afnic à analyser : par défaut, la dernière présente dans data/
JOUR ?= $(shell ls data/afnic/quotidien 2>/dev/null | grep -E '^[0-9]{8}_CREA_fr.txt$$' | tail -1 | sed -E 's/^([0-9]{4})([0-9]{2})([0-9]{2}).*/\1-\2-\3/')

.PHONY: aide installer donnees pipeline test app
aide:
	@echo "make installer  crée .venv et installe eidolon avec l'interface et la coordination"
	@echo "make donnees    télécharge et met à jour les données (S3, sans identifiants) dans data/"
	@echo "                option : CERTSTREAM=2026-12-02/12 (une heure) ou CERTSTREAM=tout (plus de 1 Go)"
	@echo "make pipeline   produit les alertes d'une journée Afnic dans data/out/ (option : JOUR=2026-12-02)"
	@echo "make test       lance tous les tests"
	@echo "make app        construit le front et lance l'interface sur http://127.0.0.1:8000"
	@echo "                elle lit data/out/ : lancer make pipeline d'abord"

installer:
	@# Sans le paquet python3.X-venv (images Onyxia), ensurepip manque : venv sans pip, puis pip installé par get-pip.py.
	$(PYTHON) -m venv .venv || { rm -rf .venv && $(PYTHON) -m venv --without-pip .venv \
		&& $(PY) -c "import urllib.request; exec(urllib.request.urlopen('https://bootstrap.pypa.io/get-pip.py').read())" -q; }
	$(PY) -m pip install -q -e ".[app,coordination]"

donnees:
	$(PY) -I scripts/telecharger_donnees.py $(if $(CERTSTREAM),--certstream $(CERTSTREAM))
	-$(PY) -I scripts/recuperer_ressources_b01.py  # dictionnaires B01/B02 + vérification, sans arrêter make

# Fichiers bruts → Candidate → indices → score → data/out/ (lu par l'interface). Certstream : python -m eidolon.pipeline --help
pipeline:
	@test -n "$(JOUR)" || { echo "Aucune journée Afnic dans data/ : lancer d'abord make donnees"; exit 1; }
	$(PY) -m eidolon.pipeline --jour $(JOUR)

test:
	$(PY) -m pytest tests -q -p no:cacheprovider

# Interface : API FastAPI (app/api/) qui sert aussi le front React construit (app/web/dist/).
# Le front est reconstruit seulement si ses sources ont changé. Il faut Node.js 18 ou plus ; sans Node (services
# Onyxia), une version figée est téléchargée depuis nodejs.org dans .node/, sans sudo.
NODE_VERSION := v22.12.0
NODE_DIR := $(CURDIR)/.node/node-$(NODE_VERSION)-linux-x64
app/web/dist/index.html: app/web/package.json app/web/index.html app/web/vite.config.js $(wildcard app/web/src/*)
	@command -v npm >/dev/null || test -x $(NODE_DIR)/bin/npm || { echo "Node.js absent : téléchargement de Node $(NODE_VERSION) dans .node/"; \
		mkdir -p .node && curl -fsSL https://nodejs.org/dist/$(NODE_VERSION)/node-$(NODE_VERSION)-linux-x64.tar.gz | tar -xz -C .node; }
	cd app/web && PATH="$(NODE_DIR)/bin:$$PATH" npm ci --no-audit --no-fund && PATH="$(NODE_DIR)/bin:$$PATH" npm run build

app: app/web/dist/index.html
	$(PY) -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
