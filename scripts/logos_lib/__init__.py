"""EID-VISUAL-DATA-01 — référentiel de logos et identités visuelles (données pour B05, sans comparaison visuelle).

Modules :
  http      client HTTP poli (User-Agent, délai par hôte, reprises, plafond de taille) ; injectable pour les tests
  store     base SQLite (schéma, upserts, journal des requêtes) + stockage des images adressé par SHA-256
  seeds     chargement des référentiels d'entrée (CPPAP, CSV génériques A05/A06)
  wikidata  rapprochement domaine → entité Wikidata par URL officielle exacte (P856), logos P154/P8972
  commons   métadonnées Wikimedia Commons (licence, auteur, catégories, rendus PNG)
  images    empreintes : SHA-256, dimensions, pHash/dHash (dédoublonnage et contrôle qualité seulement)
  sitefav   extraction favicons depuis les sites officiels — VERROUILLÉE tant que la source n'est pas validée
  report    contrôle qualité, couverture, exports
"""
VERSION = "logo-ref-0.2.0"
