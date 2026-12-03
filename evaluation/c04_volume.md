# C04 : volumes de la chaîne T02 sur données réelles (chiffres générés)

Généré par `evaluation/c04_volume.py chiffres` depuis `run/tableaux/`. Commit évalué : `9332deb` ; score `score-v0.9.0` ; indices {'nom': 'b01-0.3.0', 'commune_presse': 'b02-0.2.0', 'infra': '0.2.0', 'contenu': '0.1.0', 'visuel': 'pas-construit'}. Mode strict, réseau bloqué, B04 sans visite (non calculé), B05 pas construit.

**Fenêtre d'observation.** Afnic : 61 jours, définitif. Certstream : 02/12, 23 heures ; absentes : 20 — **définitif**.

Nature des chiffres : MESURÉ (sortie de la chaîne de production) sauf mention RECALCULÉ (autre règle appliquée aux mêmes Evidence réelles, hors production) ou HISTORIQUE EXPLORATOIRE (rejeu A07b, non validé). Rien ici ne dépend de B04/B05.

| chiffre | valeur | définition | source |
|---|---|---|---|
| `afnic_jours` | 61 | fichiers quotidiens Afnic traités | `passages.csv, source=afnic` |
| `afnic_candidats_par_jour_moyenne` | 3992.7 | domaines enregistrables distincts après A07, par fichier | `passages.csv:candidats` |
| `afnic_retenus_par_jour_moyenne` | 84.2 | signalés par ≥ 1 indice peu coûteux (OU) = envoyés aux indices coûteux | `passages.csv:retenus_ou` |
| `afnic_alertes_levees_total` | 38 | Alert.alerte = vrai (indice ≥ 90), 61 jours | `passages.csv:alertes_levees` |
| `afnic_alertes_levees_par_jour_moyenne` | 0.62 | idem, moyenne par jour | `passages.csv:alertes_levees` |
| `afnic_jours_sans_alerte` | 37 | jours sans aucune alerte levée | `passages.csv:alertes_levees` |
| `certstream_heures` | 23 | heures du 02/12 traitées | `passages.csv, source=certstream` |
| `certstream_noms_lus_par_heure_moyenne` | 2027300 | noms bruts lus par A07 | `passages.csv:noms_lus` |
| `certstream_candidats_par_heure_moyenne` | 626935 | domaines enregistrables distincts par heure | `passages.csv:candidats` |
| `certstream_nom_calcule_par_heure_moyenne` | 1757 | candidats où nom est « calculé » | `passages.csv:nom_calcule` |
| `certstream_b02_calcule_par_heure_moyenne` | 5151 | candidats où b02 est « calculé » | `passages.csv:b02_calcule` |
| `certstream_infra_calcule_par_heure_moyenne` | 37803 | candidats où infra est « calculé » | `passages.csv:infra_calcule` |
| `certstream_retenus_par_heure_moyenne` | 44017 | OU nom|b02|infra = envoyés aux indices coûteux (B03 réel) | `passages.csv:retenus_ou` |
| `certstream_retenus_par_heure_min` | 30945 | idem, heure la plus basse | `passages.csv:retenus_ou` |
| `certstream_retenus_par_heure_max` | 76706 | idem, heure la plus haute | `passages.csv:retenus_ou` |
| `certstream_retenus_sans_infra_par_heure_moyenne` |  | voir politiques.csv « OU sans infra » | `politiques.csv:certstream_moyenne_par_passage` |
| `certstream_alertes_levees_par_heure_moyenne` | 37.1 | alertes levées par heure | `passages.csv:alertes_levees` |
| `certstream_jour_candidats_distincts` | 10592217 | domaines distincts sur les heures traitées (dédoublonnés) | `alertes_jour.csv` |
| `certstream_jour_retenus_distincts` | 816126 | retenus distincts sur la journée | `alertes_jour.csv` |
| `certstream_jour_alertes_distinctes` | 664 | domaines avec ≥ 1 alerte levée dans la journée | `alertes_jour.csv` |
| `certstream_secondes_par_heure_moyenne` | 910 | temps mur d'une heure de flux (mode par lots, machine de 16 Go) | `passages.csv:secondes_total` |
| `certstream_secondes_par_heure_max` | 1563 | idem, heure la plus lente | `passages.csv:secondes_total` |
| `certstream_rss_pic_mo_max` | 3561 | pic de mémoire résidente d'un passage | `passages.csv:rss_pic_processus_mo` |
| `certstream_cumul_horaire[candidats]` | 14419512 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[candidats]` | 10592217 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[retenus_OU]` | 1012382 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[retenus_OU]` | 816126 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[nom_calculé]` | 40407 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[nom_calculé]` | 29787 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[b02_calculé]` | 118481 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[b02_calculé]` | 88329 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[infra_calculé]` | 869462 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[infra_calculé]` | 711054 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[retenus_par_nom_seul]` | 31376 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[retenus_par_nom_seul]` | 23746 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[retenus_par_b02_seul]` | 107857 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[retenus_par_b02_seul]` | 80733 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[retenus_par_infra_seul]` | 857669 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[retenus_par_infra_seul]` | 701360 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[retenus_par_ge_2_indices]` | 15480 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[retenus_par_ge_2_indices]` | 12453 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[non_retenus]` | 13407130 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[non_retenus]` | 9893242 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[alertes_levées]` | 854 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[alertes_levées]` | 664 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[notes_>_0]` | 904525 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[notes_>_0]` | 736373 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `certstream_cumul_horaire[candidats_en_erreur]` | 0 | somme des 23 heures (un domaine vu dans n heures compte n fois) | `heures_recouvrement.csv:somme_des_heures` |
| `certstream_uniques_fenetre[candidats_en_erreur]` | 0 | domaines uniques sur la fenêtre (≥ 1 heure dans l'ensemble) | `heures_recouvrement.csv:distincts_jour` |
| `afnic_candidats_en_erreur` | 0 | candidats avec ≥ 1 Evidence statut « erreur » | `passages.csv:candidats_en_erreur` |
| `afnic_nom_non_calcule` | 0 | Evidence nom « non_calculé » (entrée manquante) | `passages.csv:nom_non_calcule` |
| `afnic_b02_non_calcule` | 0 | Evidence b02 « non_calculé » (entrée manquante) | `passages.csv:b02_non_calcule` |
| `afnic_infra_non_calcule` | 0 | Evidence infra « non_calculé » (entrée manquante) | `passages.csv:infra_non_calcule` |
| `afnic_B04_contenu_calcule` | 0 | B04 réellement calculé : 0 attendu (aucune visite, corpus absent) | `passages.csv:contenu_calcule` |
| `afnic_B04_non_calcule_entree_manquante` | 5134 | B04 non calculé, entrée manquante (retenus envoyés) | `passages.csv:contenu_non_calcule_entree` |
| `afnic_B05_pas_construit` | 243554 | B05 indisponible (pas construit sur main) : non évalué | `passages.csv:visuel_pas_construit` |
| `afnic_avertissements` | 0 | avertissements journalisés par les passages | `passages.csv:avertissements` |
| `certstream_candidats_en_erreur` | 0 | candidats avec ≥ 1 Evidence statut « erreur » | `passages.csv:candidats_en_erreur` |
| `certstream_nom_non_calcule` | 0 | Evidence nom « non_calculé » (entrée manquante) | `passages.csv:nom_non_calcule` |
| `certstream_b02_non_calcule` | 0 | Evidence b02 « non_calculé » (entrée manquante) | `passages.csv:b02_non_calcule` |
| `certstream_infra_non_calcule` | 0 | Evidence infra « non_calculé » (entrée manquante) | `passages.csv:infra_non_calcule` |
| `certstream_B04_contenu_calcule` | 0 | B04 réellement calculé : 0 attendu (aucune visite, corpus absent) | `passages.csv:contenu_calcule` |
| `certstream_B04_non_calcule_entree_manquante` | 1012382 | B04 non calculé, entrée manquante (retenus envoyés) | `passages.csv:contenu_non_calcule_entree` |
| `certstream_B05_pas_construit` | 14419512 | B05 indisponible (pas construit sur main) : non évalué | `passages.csv:visuel_pas_construit` |
| `certstream_avertissements` | 0 | avertissements journalisés par les passages | `passages.csv:avertissements` |
| `certstream_fenetre_observation` | 02/12, 23 heures ; absentes : 20 | fenêtre réellement traitée ; l'heure 20 (réservée B01-R3) n'est jamais ouverte ; aucune extrapolation à 24 h | `passages.csv:heure` |
| `politique[infra ≥ faible seul]_certstream_par_heure` | 37802.7 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[infra ≥ faible seul]_rrn2022_retenus` | 0.8148 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[b02 ≥ faible seul (ML)]_certstream_par_heure` | 5151.3 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[b02 ≥ faible seul (ML)]_rrn2022_retenus` | 0.0228 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[b02 ≥ faible seul (règles)]_certstream_par_heure` | 4143.0 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[b02 ≥ faible seul (règles)]_rrn2022_retenus` | 0.0228 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[nom ≥ faible seul]_certstream_par_heure` | 1756.8 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[nom ≥ faible seul]_rrn2022_retenus` | 0.0057 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[OU sans infra]_certstream_par_heure` | 6726.7 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[OU sans infra]_rrn2022_retenus` | 0.0256 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[OU actuel (nom|b02|infra ≥ faible, ML B02)]_certstream_par_heure` | 44016.6 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[OU actuel (nom|b02|infra ≥ faible, ML B02)]_rrn2022_retenus` | 0.8348 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[OU sans ML B02]_certstream_par_heure` | 43172.1 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[OU sans ML B02]_rrn2022_retenus` | 0.8348 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[nom ≥ moyenne seul]_certstream_par_heure` | 781.3 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[nom ≥ moyenne seul]_rrn2022_retenus` | 0.0057 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[nom|b02 ≥ moyenne, infra off]_certstream_par_heure` | 1915.3 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[nom|b02 ≥ moyenne, infra off]_rrn2022_retenus` | 0.0228 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[tous ≥ moyenne]_certstream_par_heure` | 27983.7 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[tous ≥ moyenne]_rrn2022_retenus` | 0.5983 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `politique[nom forte seul]_certstream_par_heure` | 156.9 | RECALCULÉ : volume par heure qu'enverrait cette politique aux indices coûteux (même Evidence, autre règle) | `politiques.csv` |
| `politique[nom forte seul]_rrn2022_retenus` | 0.0057 | HISTORIQUE EXPLORATOIRE, NON VALIDÉ : part de RRN 2022 retenue au rejeu A07b, domaines passés seuls (sans botte de foin, B03 optimiste) ; plafond, pas un rappel (rappel : C03) | `politiques.csv:hist_rrn_couverture` |
| `score[appoint_monotone]_afnic_alertes_v0` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_afnic_alertes_methode` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_afnic_conservees` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_afnic_perdues` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_afnic_gagnees` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_afnic_alertes_v0` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_afnic_alertes_methode` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_afnic_conservees` | 38 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_afnic_perdues` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_afnic_gagnees` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_certstream_alertes_v0` | 854 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_certstream_alertes_methode` | 1041 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_certstream_conservees` | 854 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_certstream_perdues` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[appoint_monotone]_certstream_gagnees` | 187 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_certstream_alertes_v0` | 854 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_certstream_alertes_methode` | 1041 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_certstream_conservees` | 854 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_certstream_perdues` | 0 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `score[sans_appoint]_certstream_gagnees` | 187 | RECALCULÉ : variante de score recalculée sur les mêmes Evidence réelles, comparée à V0.9.0 (production) | `scores_methodes.csv` |
| `afnic_nom_ge_0_90_sans_alerte_a_cause_infra` | 0 | nom ≥ 0,90 (alerte seule) mais infra calculé fait passer la moyenne sous 90 | `effet_appoint.csv` |
| `certstream_nom_ge_0_90_sans_alerte_a_cause_infra` | 187 | nom ≥ 0,90 (alerte seule) mais infra calculé fait passer la moyenne sous 90 | `effet_appoint.csv` |

Compte rendu, limites et méthode : `COMPTE_RENDU_C04` (hors dépôt) et `notebooks/C04_pipeline_evaluation.ipynb`.
