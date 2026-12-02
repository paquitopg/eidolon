# Point d'entrée unique. `make` sans argument liste les commandes.
PY := .venv/bin/python
# Python 3.12 ou 3.13 (pyproject.toml) ; les services Onyxia ont aussi python3 en 3.14, inutilisable ici.
PYTHON ?= $(shell command -v python3.13 || command -v python3.12 || echo python3)
# Heures certstream à télécharger en plus, ex. : make donnees CERTSTREAM=2026-12-02/12  (ou CERTSTREAM=tout)
CERTSTREAM ?=

.PHONY: aide installer donnees test refs app
aide:
	@echo "make installer  crée .venv et installe le paquet eidolon avec ses dépendances"
	@echo "make donnees    télécharge les données de l'équipe (S3, sans identifiants) dans data/"
	@echo "                options : CERTSTREAM=2026-12-02/12 (une heure) ou CERTSTREAM=tout (plus de 1 Go)"
	@echo "make test       lance tous les tests (pytest dans tests/, unittest dans scripts/)"
	@echo "make refs       reconstruit les référentiels hors ligne (scripts/run_cppap.sh)"
	@echo "make app        construit le front et lance l'interface analyste sur http://127.0.0.1:8000"
	@echo "                options : DONNEES=fixtures ou DONNEES=sorties (défaut : sorties si data/out/alerts/ contient un fichier)"

installer:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -q -e ".[app]"

donnees:
	$(PY) -I scripts/telecharger_donnees.py $(if $(CERTSTREAM),--certstream $(CERTSTREAM))

test:
	$(PY) -m pytest tests -q -p no:cacheprovider
	cd scripts && ../$(PY) -m unittest -q test_archiver_afnic test_enregistrer_certstream test_premiers_certificats

refs:
	./scripts/run_cppap.sh

# Interface analyste (E02) : API FastAPI (app/api/) qui sert aussi le front React construit (app/web/dist/).
# Le front est (re)construit seulement si ses sources ont changé. Il faut Node.js 18 ou plus.
DONNEES ?=
app/web/dist/index.html: app/web/package.json app/web/index.html app/web/vite.config.js $(wildcard app/web/src/*)
	cd app/web && npm ci --no-audit --no-fund && npm run build

app: app/web/dist/index.html
	$(if $(DONNEES),EIDOLON_DONNEES=$(DONNEES)) $(PY) -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
