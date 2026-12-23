# Relevé partiel de la campagne du jalon — 2026-12-23 (Exécuto)

Campagne : `recette/campagnes/2026-12-23-jalon.md`. Interrompue sur ordre de Fef (via Piloto) à la fin de la commande A25.

## Endroit

- Copie principale, racine du projet, branche `dev`.
- `git log -1 --format=%h` = **9adb844** (la campagne désigne 8b2707e). `git diff --stat 8b2707e 9adb844` : seulement coordination, journaux, `recette/campagnes/2026-12-23-jalon.md` et `recette/scripts/captures_jalon.py` ajoutés ; aucun fichier de code ou de test modifié.
- `git status --short` avant la 1re commande : `M journaux/executo.md` (seul fichier modifié).

## Commandes passées (A, pytest fichier par fichier)

Forme : `node outils/lancer.mjs --agent executo --duree <délai> --lignes 30 -- .venv/Scripts/python.exe -X utf8 -B -m pytest tests/<fichier> -q --tb=short --basetemp .tmp/executo/pytest -p no:cacheprovider`. Sortie complète : `recette/campagnes/2026-12-23-jalon/<n>.log`.

| n° | fichier | code | durée | bilan pytest |
|---|---|---|---|---|
| A01 | test_accueil_rapide.py | 0 | 46 s | 5 réussis |
| A02 | test_aide_bac.py | 0 | 3 s | 27 réussis |
| A03 | test_aucun_mode_non_confine.py | 0 | 4 s | 2 réussis |
| A04 | test_bac_confinement.py | 0 | 13 s | 40 réussis |
| A05 | test_bac_droits.py | 0 | 30 s | 22 réussis |
| A06 | test_bac_lancement.py | 0 | 71 s | 27 réussis |
| A07 | test_bac_prealables.py | 0 | 18 s | 15 réussis |
| A08 | test_bac_preambule.py | 0 | 11 s | 16 réussis |
| A09 | test_bac_session.py | 0 | 15 s | 6 réussis, 3 ignorés |
| A10 | test_barre_haut.py | 0 | 53 s | 22 réussis |
| A11 | test_barre_pages_longues.py | 0 | 230 s | 144 réussis |
| A12 | test_canal_noyau.py | 0 | 148 s | 82 réussis |
| A13 | test_cours_api.py | 0 | 9 s | 50 réussis |
| A14 | test_cours_contenu.py | 0 | 4 s | 27 réussis |
| A15 | test_cours_copie_attention.py | **1** | 46 s | 3 réussis, **1 échec** |
| A16 | test_cours_copie_carnet.py | 0 | 39 s | 7 réussis |
| A17 | test_cours_generer.py | 0 | 11 s | 2 réussis |
| A18 | test_cours_lints.py | 0 | 3 s | 41 réussis |
| A19 | test_cours_page.py | 0 | 34 s | 12 réussis |
| A20 | test_demarrage_noyau.py | 0 | 63 s | 12 réussis |
| A21 | test_echange.py | 0 | 5 s | 97 réussis |
| A22 | test_erreurs_cellules.py | 0 | 17 s | 36 réussis |
| A23 | test_erreurs_client.py | 0 | 21 s | 5 réussis |
| A24 | test_erreurs_jeu.py | 0 | 47 s | 23 réussis |
| A25 | test_erreurs_lexique.py | 0 | 17 s | 4 réussis |

Totaux A01 à A25 : 25 commandes, 0 délai dépassé, 24 codes 0, 1 code 1 (A15). Tests : 727 réussis, 1 échoué (A15), 3 ignorés (A09), soit 731 tests exécutés sur les 25 fichiers.

### Échec

- **A15**, `tests/test_cours_copie_attention.py::test_rco15_ligne_attention_exacte_sur_toutes_les_cellules_qui_lisent_un_fichier` : `E   playwright._impl._errors.TimeoutError: Page.goto: Timeout 15000ms exceeded.` (voir `recette/campagnes/2026-12-23-jalon/A15.log`, ligne 18). Pas de nouvel essai, conformément à la campagne.

## Commandes non lancées

- A26 à A49 (24 fichiers pytest).
- B1 à B7 (banc, sept jeux).
- C1, C2 (parcours historiques).
- D1, D2, D3 (captures de contrôle).

## Première commande à reprendre

**A26** (`tests/test_erreurs_verdict.py`), délai 3 min. La suite reprend à A26 dans l'ordre de la campagne.

## Captures

Aucune capture prise (D1 à D3 et C1, C2 non lancés).

## Suite de la campagne (reprise à A26, 2026-12-23 20:59 à 23:19)

Commit `dev` au lancement de la reprise : **78617d4** (le relevé ci-dessus désigne 9adb844 pour A01 à A25 ; la campagne désigne 8b2707e). `git status` : seuls des journaux et `coordination/` modifiés, aucun fichier de code.

Lecture des délais : chaque commande a été lancée une fois, sans nouvel essai, sauf B1 (relancé une fois avec un délai de 15 min, sur consigne de Piloto relayant Fef). Pas de délai dépassé autre que ceux listés ici. Code 124 : A27, A32, A33, B1 (1er essai), B2.

### A. Pytest, suite de A26 à A49

| n° | fichier | code | durée | bilan | Journal |
|---|---|---|---|---|---|
| A26 | test_erreurs_verdict.py | 0 | 161 s | 1 réussi | A26.log |
| A27 | test_expression_mission.py | 124 | 6 min (délai dépassé) | sortie partielle, pas de bilan | A27.log |
| A28 | test_figures.py | 1 | 306 s | 44 réussis, 1 erreur | A28.log |
| A29 | test_import_durci.py | 0 | 129 s | 58 réussis | A29.log |
| A30 | test_mise_en_page_cellule.py | 0 | 293 s | 18 réussis | A30.log |
| A31 | test_mission_indisponible.py | 1 | 165 s | 1 réussi, 3 erreurs | A31.log |
| A32 | test_noyau.py | 124 | 2 min (délai dépassé) | sortie partielle, pas de bilan | A32.log |
| A33 | test_noyau_echange.py | 124 | 6 min (délai dépassé) | sortie partielle, pas de bilan | A33.log |
| A34 | test_noyaux_des_parties.py | 0 | 468 s | 7 réussis | A34.log |
| A35 | test_page_jeton.py | 1 | 108 s | 4 erreurs, pas de test réussi | A35.log |
| A36 | test_page_reseau.py | 0 | 224 s | 6 réussis | A36.log |
| A37 | test_panneaux_lateraux.py | 0 | 256 s | 33 réussis | A37.log |
| A38 | test_parcours_recit.py | 0 | 160 s | 4 réussis | A38.log |
| A39 | test_pare_feu_script.py | 0 | 63 s | 8 réussis | A39.log |
| A40 | test_partie.py | 0 | 98 s | 4 réussis | A40.log |
| A41 | test_preparation_noyau.py | arrêtée | durée non relevée | aucun bilan : tâche arrêtée par le système (mémoire critique, pas une erreur de la commande), non relancée | A41.log (partiel) |
| A42 | test_recit.py | 0 | 321 s | 43 réussis | A42.log |
| A43 | test_rendu.py | 0 | 21 s | 30 réussis | A43.log |
| A44 | test_rendu_cours.py | 0 | 257 s | 17 réussis | A44.log |
| A45 | test_rendu_missions.py | 0 | 179 s | 8 réussis | A45.log |
| A46 | test_securite_api.py | 0 | 260 s | 72 réussis | A46.log |
| A47 | test_serveur.py | 0 | 122 s | 3 réussis | A47.log |
| A48 | test_sonde_reseau.py | 0 | 149 s | 34 réussis | A48.log |
| A49 | test_travail_non_fiable.py | 0 | 79 s | 3 réussis, 1 ignoré | A49.log |

Échecs et erreurs (lignes de `lancer` et de pytest, sans analyse) :

- **A28** `test_figures.py::test_mno09_page_affiche_le_message_a_la_place_de_la_figure_ecartee` : ERROR ; aucune ligne `E` dans la sortie (`A28.log`).
- **A31** `test_mission_indisponible.py::test_t03_c03_mission_indisponible_raison_visible_sans_zone_de_travail[ts.serie]`, `…[ts.choix]`, `test_t03_c03_raison_ecrite_comme_une_phrase` : ERROR ; aucune ligne `E` dans la sortie (`A31.log`).
- **A35** `test_page_jeton.py::test_rsec02_bon_jeton_range_apres_controle_et_retire_de_l_adresse`, `::test_rsec02_jeton_forge_dans_le_fragment_ne_remplace_pas_le_bon`, `::test_rsec02_jeton_forge_sans_jeton_range_n_est_pas_range`, `::test_rsec02_secret_faux_mene_a_l_accueil_explicite_et_a_l_ecran_relancer` : ERROR ; aucune ligne `E` dans la sortie (`A35.log`).
- Délais dépassés : A27 (6 min), A32 (2 min), A33 (6 min). Dernières lignes lues : A27 et A33 se sont arrêtées en milieu de tests (points seuls), A32 idem.
- Ligne A15 (campagne initiale) : inchangée.

### B. Banc des missions

| jeu | essai | code | durée | résultat | Journal |
|---|---|---|---|---|---|
| assurance (B1) | 1er essai, délai 6 min | 124 | 6 min (délai dépassé) | dernière ligne lue : `assurance/s3.ensembles 163 s` | B1.log |
| assurance (B1b) | relance, délai 15 min | 0 | 293 s | 0 échec en 282 s ; 85 missions jouées, 10 indisponibles | B1b.log |
| titanic (B2) | délai 6 min | 124 | 6 min (délai dépassé) | dernière ligne lue : `titanic/s3.significatif 0 s` | B2.log |
| diabete (B3) | délai 6 min | 1 | 272 s | `diabete/s1.groupby : exception` ; sortie : `mission_data.noyau.ObjetNonTransmis: « tableau » est un objet IntervalIndex (dtype interval[float64, right]) que le jeu ne relit pas` | B3.log |
| vins (B4) | délai 6 min | 1 | 240 s | `vins/s1.groupby : exception` ; même `ObjetNonTransmis` (IntervalIndex) | B4.log |
| tumeurs (B5) | délai 6 min | 1 | 313 s | `ÉCHEC tumeurs/s3.ensembles : trop lent (109 s)` ; `tumeurs/s1.groupby : exception` | B5.log |
| logements_fr (B6) | délai 6 min | 0 | 192 s | 0 échec en 183 s ; 93 missions jouées, 2 indisponibles | B6.log |
| ventes (B7) | délai 6 min | 0 | 184 s | 0 échec en 175 s ; 92 missions jouées, 3 indisponibles | B7.log |

### C. Parcours historiques

- **C1** `outils/captures.py` : code 0, 128 s ; 49 PNG dans `recette/captures/2026-12-23-jalon/parcours/` ; aucune ligne `Traceback`, `Erreur`, `ERREURS SERVEUR` ; `erreur.png` absent (`C1.log`).
- **C2** `outils/captures_code.py` : code 0, 46 s ; 9 PNG dans `recette/captures/2026-12-23-jalon/code/` ; aucune ligne `Traceback`, `Erreur`, `ERREURS SERVEUR` ; `erreur.png` absent (`C2.log`).

### D. Captures de contrôle

- **D1** `captures_panneaux_lateraux.py` : code 0, 65 s ; 26 lignes `capture` ; 3 lignes `suite sans objet` ; 10 lignes `mesure` ; `fin : 0 erreur(s)` (`D1.log`). Attendu : 30 captures et 15 `mesure` ; écart relevé, sans correction.
- **D2** `captures_cours.py` : code 0, 56 s ; 26 captures ; 0 ligne `mesure` (attendu : aucune) ; aucun `ERREUR`, `Traceback` (`D2.log`).
- **D3** `captures_jalon.py` (script neuf) : code 0, 76 s ; `partie créée : assurance-20261223-231829` ; 34 captures ; 34 lignes `mesure` ; `fin : 0 erreur(s)` (`D3.log`).

Lignes `mesure` de D1 et D3, recopiées telles quelles depuis les journaux :

mesure lettre 1280x720 : dernier bloc « Vous pourrez relire ce courrier et l'ord » lu en entier à 0 px de défilement (max 388 px) ; position sticky, panneau 228 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure cadrage 1280x720 : dernier bloc « Établir l'ordre de mission » lu en entier à 0 px de défilement (max 41 px) ; position sticky, panneau 379 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure missions 1280x720 : dernier bloc « Compétences NumPy 0 % Pandas 0 % Explora » lu en entier à 1190 px de défilement (max 5306 px) ; position sticky, panneau 1328 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure guide-erreurs 1280x720 : dernier bloc « ERREURS 27 Colonne introuvable Clé intro » JAMAIS lu en entier à 1085 px de défilement (max 1085 px) ; position sticky, panneau 1490 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
mesure cours-hors-partie 1280x720 : dernier bloc « Ouverture Combler les cases vides Transf » lu en entier à 0 px de défilement (max 5613 px) ; position sticky, panneau 243 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure lettre 1920x1080 : dernier bloc « Vous pourrez relire ce courrier et l'ord » lu en entier à 0 px de défilement (max 28 px) ; position sticky, panneau 228 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure cadrage 1920x1080 : dernier bloc « Établir l'ordre de mission » lu en entier à 0 px de défilement (max 0 px) ; position sticky, panneau 379 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
mesure missions 1920x1080 : dernier bloc « Compétences NumPy 0 % Pandas 0 % Explora » lu en entier à 830 px de défilement (max 4946 px) ; position sticky, panneau 1328 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure guide-erreurs 1920x1080 : dernier bloc « ERREURS 27 Colonne introuvable Clé intro » JAMAIS lu en entier à 725 px de défilement (max 725 px) ; position sticky, panneau 1490 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
mesure cours-hors-partie 1920x1080 : dernier bloc « Ouverture Combler les cases vides Transf » lu en entier à 0 px de défilement (max 5253 px) ; position sticky, panneau 243 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
mesure barre-lettre-bas 900x600 : mi-page (317 px) : barre de 0 à 52 px, rien de recouvert ; bas (634 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cadrage-bas 900x600 : mi-page (253 px) : barre de 0 à 52 px, rien de recouvert ; bas (506 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-missions-bas 900x600 : mi-page (3062 px) : barre de 0 à 52 px, rien de recouvert ; bas (6123 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-mission-bas 900x600 : mi-page (277 px) : barre de 0 à 52 px, rien de recouvert ; bas (543 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-guide-erreurs-bas 900x600 : mi-page (597 px) : barre de 0 à 52 px, rien de recouvert ; bas (1193 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cours-bas 900x600 : mi-page (2885 px) : barre de 0 à 52 px, rien de recouvert ; bas (5770 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-lettre-bas 1280x720 : mi-page (194 px) : barre de 0 à 52 px, rien de recouvert ; bas (388 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cadrage-bas 1280x720 : mi-page (21 px) : barre de 0 à 52 px, rien de recouvert ; bas (41 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-missions-bas 1280x720 : mi-page (2653 px) : barre de 0 à 52 px, rien de recouvert ; bas (5306 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-mission-bas 1280x720 : mi-page (0 px) : barre de 0 à 52 px, rien de recouvert ; bas (0 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-guide-erreurs-bas 1280x720 : mi-page (543 px) : barre de 0 à 52 px, rien de recouvert ; bas (1085 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cours-bas 1280x720 : mi-page (2807 px) : barre de 0 à 52 px, rien de recouvert ; bas (5613 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-lettre-bas 1920x1080 : mi-page (14 px) : barre de 0 à 52 px, rien de recouvert ; bas (28 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cadrage-bas 1920x1080 : mi-page (0 px) : barre de 0 à 52 px, rien de recouvert ; bas (0 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-missions-bas 1920x1080 : mi-page (2473 px) : barre de 0 à 52 px, rien de recouvert ; bas (4946 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-mission-bas 1920x1080 : mi-page (0 px) : barre de 0 à 52 px, rien de recouvert ; bas (0 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-guide-erreurs-bas 1920x1080 : mi-page (363 px) : barre de 0 à 52 px, rien de recouvert ; bas (725 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure barre-cours-bas 1920x1080 : mi-page (2627 px) : barre de 0 à 52 px, rien de recouvert ; bas (5253 px) : barre de 0 à 52 px, rien de recouvert ; débordement horizontal de la page : 0 px ; élément au-delà du bord droit : aucun
mesure missions-comment-jouer 900x600 : « Comment jouer » lu en entier à 330 px de défilement (fenêtre 600 px, max 6123 px) ; dans les deux premiers écrans : oui ; texte : « Comment jouer Chaque mission est une demande d'Inès ou de Marc Roussel, calculée sur votre fichier. Écrivez votre code dans les cellules (Maj+Entrée pour exécut »
mesure missions-indisponible 900x600 : titre « La matrice de confusion » ; raison « Indisponible : réservée à la classification (voir la mission annexe) » ; aria-disabled true
mesure missions-comment-jouer 1280x600 : « Comment jouer » lu en entier à 470 px de défilement (fenêtre 600 px, max 5426 px) ; dans les deux premiers écrans : oui ; texte : « Comment jouer Chaque mission est une demande d'Inès ou de Marc Roussel, calculée sur votre fichier. Écrivez votre code dans les cellules (Maj+Entrée pour exécut »
mesure missions-indisponible 1280x600 : titre « La matrice de confusion » ; raison « Indisponible : réservée à la classification (voir la mission annexe) » ; aria-disabled true
mesure missions-comment-jouer 1280x720 : « Comment jouer » lu en entier à 350 px de défilement (fenêtre 720 px, max 5306 px) ; dans les deux premiers écrans : oui ; texte : « Comment jouer Chaque mission est une demande d'Inès ou de Marc Roussel, calculée sur votre fichier. Écrivez votre code dans les cellules (Maj+Entrée pour exécut »
mesure missions-indisponible 1280x720 : titre « La matrice de confusion » ; raison « Indisponible : réservée à la classification (voir la mission annexe) » ; aria-disabled true
mesure missions-comment-jouer 1920x1080 : « Comment jouer » lu en entier à 0 px de défilement (fenêtre 1080 px, max 4946 px) ; dans les deux premiers écrans : oui ; texte : « Comment jouer Chaque mission est une demande d'Inès ou de Marc Roussel, calculée sur votre fichier. Écrivez votre code dans les cellules (Maj+Entrée pour exécut »
mesure missions-indisponible 1920x1080 : titre « La matrice de confusion » ; raison « Indisponible : réservée à la classification (voir la mission annexe) » ; aria-disabled true
mesure cours-section-defilee 900x600 : défilement 1506 px ; « ← Tous les cours » visible (haut 62 px) ; « Sections » visible (haut 59 px) ; section affichée sur le bouton : « Repérer et traiter les cases vides »
mesure cours-sections-ouvert 900x600 : aria-expanded true ; liens de section visibles : 6 sur 6
mesure cours-section-defilee 900x900 : défilement 2856 px ; « ← Tous les cours » visible (haut 62 px) ; « Sections » visible (haut 59 px) ; section affichée sur le bouton : « Trouver et supprimer les doublons »
mesure cours-sections-ouvert 900x900 : aria-expanded true ; liens de section visibles : 6 sur 6
mesure cours-copie-confirmation 900x900 : message « Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de votre mission : adaptez les noms de colonnes avant de l'exécuter. »
mesure cours-copie-cellule 900x900 : retour par « ← Retour à la mission » ; panneau fermé ; cellules 1 puis 2 ; énoncé (.brief h1) présent : oui ; premières lignes : « # Exemple du cours « Ouvrir et parcourir un tableau » : adaptez les noms de colonnes à votre fichier » | « # « assurance.csv » (fichier du cours) est remplacé par CHEMIN, le fichier de votre mission » | « # Attention : exécutée, cette cellule remplace « df » par le fichier de votre mission tel qu'il est, avant nettoyage. »
mesure cours-copie-confirmation 1280x900 : message « Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de votre mission : adaptez les noms de colonnes avant de l'exécuter. »
mesure cours-copie-cellule 1280x900 : retour par Échap ; panneau fermé ; cellules 2 puis 3 ; énoncé (.brief h1) présent : oui ; premières lignes : « # Exemple du cours « Ouvrir et parcourir un tableau » : adaptez les noms de colonnes à votre fichier » | « # « assurance.csv » (fichier du cours) est remplacé par CHEMIN, le fichier de votre mission » | « # Attention : exécutée, cette cellule remplace « df » par le fichier de votre mission tel qu'il est, avant nettoyage. »
