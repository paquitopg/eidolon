# Point d'entrée unique. `make` sans argument liste les commandes.
PY := .venv/bin/python

.PHONY: aide installer test refs
aide:
	@echo "make installer  crée .venv et installe les dépendances + le paquet eidolon"
	@echo "make test       lance tous les tests (pytest dans tests/, unittest dans scripts/)"
	@echo "make refs       reconstruit les référentiels hors ligne (scripts/run_cppap.sh)"

installer:
	python3 -m venv .venv
	$(PY) -m pip install -q -r requirements.txt -r requirements-referentiel.txt
	$(PY) -m pip install -q -e .

test:
	$(PY) -m pytest tests -q -p no:cacheprovider
	cd scripts && ../$(PY) -m unittest -q test_archiver_afnic test_enregistrer_certstream test_premiers_certificats

refs:
	./scripts/run_cppap.sh
