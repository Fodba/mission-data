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
