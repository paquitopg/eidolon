# Point d'entrée unique. `make` sans argument liste les commandes.
PY := .venv/bin/python
# Python 3.12 ou 3.13 (pyproject.toml) ; les services Onyxia ont aussi python3 en 3.14, inutilisable ici.
PYTHON ?= $(shell command -v python3.13 || command -v python3.12 || echo python3)
# Heures certstream à télécharger en plus, ex. : make donnees CERTSTREAM=2026-12-02/12  (ou CERTSTREAM=tout)
CERTSTREAM ?=

.PHONY: aide installer donnees test refs
aide:
	@echo "make installer  crée .venv et installe le paquet eidolon avec ses dépendances"
	@echo "make donnees    télécharge les données de l'équipe (S3, sans identifiants) dans data/"
	@echo "                options : CERTSTREAM=2026-12-02/12 (une heure) ou CERTSTREAM=tout (plus de 1 Go)"
	@echo "make test       lance tous les tests (pytest dans tests/, unittest dans scripts/)"
	@echo "make refs       reconstruit les référentiels hors ligne (scripts/run_cppap.sh)"

installer:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -q -e .

donnees:
	$(PY) -I scripts/telecharger_donnees.py $(if $(CERTSTREAM),--certstream $(CERTSTREAM))

test:
	$(PY) -m pytest tests -q -p no:cacheprovider
	cd scripts && ../$(PY) -m unittest -q test_archiver_afnic test_enregistrer_certstream test_premiers_certificats

refs:
	./scripts/run_cppap.sh
