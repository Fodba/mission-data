# Relevé — campagne de captures « boutons-cellule »

Demandée par Testo (coordination/executo.md, message du 2026-12-22 01:04). Destinataires : Testo, Piloto.
Journaux bruts : `recette/campagnes/2026-12-22-boutons-cellule/1.log` et `2.log`.

## Commandes

| # | Endroit | Commande (abrégée) | Durée | Code de sortie | Relevé |
|---|---|---|---|---|---|
| 1 | copie principale `dev` (avant) | `node outils/lancer.mjs --agent executo --duree 5 -- …python.exe -X utf8 recette/scripts/captures_boutons_cellule.py . recette/captures/2026-12-22 avant` | 39 s (01:04:27 → 01:05:06) | 0 | 8 lignes `capture`, 0 `ERREURS`, 0 `Traceback` |
| 2 | worktree `.claude/worktrees/boutons-cellule` (après) | `node outils/lancer.mjs --agent executo --duree 5 -- …python.exe -X utf8 recette/scripts/captures_boutons_cellule.py .claude/worktrees/boutons-cellule recette/captures/2026-12-22 apres` | 38 s (01:05:11 → 01:05:49) | 0 | 8 lignes `capture`, 0 `ERREURS`, 0 `Traceback` |

Totaux : commandes réussies 2, échouées 0, ignorées 0. Délai maximal (5 min) respecté pour chaque commande.

Totaux de captures : 32 fichiers attendus, 32 présents dans `recette/captures/2026-12-22/` (16 par version). Pas de capture échouée signalée.

## Échecs

Aucun.

## Captures prises

Dossier : `recette/captures/2026-12-22/`. Nommage produit par le script : `<cellule|mission>-<cas>-<avant|apres>-<largeur>x<hauteur>.png`.
Cas × tailles × version : `ligne1-longue-active`, `ligne2-longue-survolee`, `ligne-unique-active`, `ligne1-longue-bulle` ; 1280x900 et 900x900 ; `cellule-…` et `mission-…`.

Captures en échec : aucune.
