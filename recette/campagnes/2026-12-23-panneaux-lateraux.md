# Relevé : campagne de captures des panneaux latéraux (T25)

Relevé factuel d'Exécuto, demandé par Testo (message du 2026-12-23 12:16) et lancé par Piloto (12:17). Aucune interprétation.

## Commandes

| n | Commande | Durée | Code | Sortie |
|---|---|---|---|---|
| 1 | `node outils/lancer.mjs --agent executo --duree 7 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_panneaux_lateraux.py . recette/captures/2026-12-23` | 64 s (12:18:09 → 12:19:13) | 0 | `recette/campagnes/2026-12-23-panneaux-lateraux/1.log` ; sortie complète `.tmp/executo/sorties/20261223-121809-399.log` |

Partie créée : `assurance-20261223-121826`. Ligne de fin : `fin : 0 erreur(s)`. Aucune ligne `ERREUR`, `ERREURS SERVEUR` ni `Traceback`.

## Totaux

- Captures : 41 réussies sur 41 lignes `capture` (30 attendues en début/fin, 11 en suite).
- Suite : 11 captures + 4 `suite sans objet` = 15 attendues. Les 4 « sans objet » sont listées ci-dessous (ce ne sont pas des échecs de capture).
- Échouées : 0.
- Ignorées : 4 (`suite sans objet`).
- Fichiers présents dans `recette/captures/2026-12-23/` : 41.

## Suite sans objet (position static ou panneau sans défilement)

- `panneau-cadrage-suite-900x600` (position static, défilement 410 / 506 px)
- `panneau-missions-suite-900x600` (position static, défilement 6520 / 6597 px)
- `panneau-cours-hors-partie-suite-900x600` (position static, défilement 0 / 5790 px)
- `panneau-cadrage-suite-1920x1080` (position sticky, défilement 0 / 0 px)

## Mesures (recopiées telles quelles, 15 lignes)

- mesure lettre 900x600 : dernier bloc « Vous pourrez relire ce courrier et l'ord » lu en entier à 0 px de défilement (max 634 px) ; position sticky, panneau 228 px, fenêtre 600 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cadrage 900x600 : dernier bloc « Établir l'ordre de mission » lu en entier à 410 px de défilement (max 506 px) ; position static, panneau 319 px, fenêtre 600 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
- mesure missions 900x600 : dernier bloc « Comment jouer Chaque mission est une dem » lu en entier à 6520 px de défilement (max 6597 px) ; position static, panneau 1160 px, fenêtre 600 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
- mesure guide-erreurs 900x600 : dernier bloc « Colonne introuvable Clé introuvable Bibl » lu en entier à 90 px de défilement (max 315 px) ; position sticky, panneau 479 px, fenêtre 600 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cours-hors-partie 900x600 : dernier bloc « Sources » lu en entier à 0 px de défilement (max 5790 px) ; position static, panneau 67 px, fenêtre 600 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
- mesure lettre 1280x720 : dernier bloc « Vous pourrez relire ce courrier et l'ord » lu en entier à 0 px de défilement (max 388 px) ; position sticky, panneau 228 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cadrage 1280x720 : dernier bloc « Établir l'ordre de mission » lu en entier à 0 px de défilement (max 41 px) ; position sticky, panneau 379 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure missions 1280x720 : dernier bloc « Comment jouer Chaque mission est une dem » lu en entier à 1160 px de défilement (max 5256 px) ; position sticky, panneau 1300 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure guide-erreurs 1280x720 : dernier bloc « Colonne introuvable Clé introuvable Bibl » lu en entier à 50 px de défilement (max 187 px) ; position sticky, panneau 551 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cours-hors-partie 1280x720 : dernier bloc « Sources » lu en entier à 0 px de défilement (max 5588 px) ; position sticky, panneau 243 px, fenêtre 720 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure lettre 1920x1080 : dernier bloc « Vous pourrez relire ce courrier et l'ord » lu en entier à 0 px de défilement (max 28 px) ; position sticky, panneau 228 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cadrage 1920x1080 : dernier bloc « Établir l'ordre de mission » lu en entier à 0 px de défilement (max 0 px) ; position sticky, panneau 379 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : sans objet
- mesure missions 1920x1080 : dernier bloc « Comment jouer Chaque mission est une dem » lu en entier à 800 px de défilement (max 4896 px) ; position sticky, panneau 1300 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure guide-erreurs 1920x1080 : dernier bloc « Colonne introuvable Clé introuvable Bibl » lu en entier à 0 px de défilement (max 2 px) ; position sticky, panneau 767 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui
- mesure cours-hors-partie 1920x1080 : dernier bloc « Sources » lu en entier à 0 px de défilement (max 5228 px) ; position sticky, panneau 243 px, fenêtre 1080 px ; barre propre au panneau : non ; dernier bloc lu dans « suite » : oui

## Captures

Prises (41) : `recette/captures/2026-12-23/panneau-<écran>-<état>-<l>x<h>.png`, écrans `lettre`, `cadrage`, `missions`, `guide-erreurs`, `cours-hors-partie` ; états `debut` et `fin` (30), `suite` (11) ; tailles 900x600, 1280x720, 1920x1080.

Échouées : aucune.

Destinataires : Testo et Piloto.
