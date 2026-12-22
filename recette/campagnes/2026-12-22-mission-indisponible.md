# Relevé de campagne : mission-indisponible (T03)

Demandé par Testo (message du 2026-12-22 02:34 dans `coordination/executo.md`). Destinataires : Testo, Piloto.

## Commandes

| # | Endroit | Commande (abrégée : `lancer.mjs --agent executo --duree 5 -- python -X utf8 recette/scripts/captures_mission_indisponible.py <racine> recette/captures/2026-12-22 <version>`) | Durée | Code | Captures |
|---|---|---|---|---|---|
| 1 | copie principale `dev` (avant) | racine `.` , version `avant` | 55 s | 0 | 6 / 6 |
| 2 | worktree `.claude/worktrees/mission-indisponible` (après) | racine `.claude/worktrees/mission-indisponible`, version `apres` | 80 s | 0 | 6 / 6 |

Sorties complètes : `recette/campagnes/2026-12-22-mission-indisponible/1.log` et `2.log`.
Aucune ligne `ERREURS` ni `Traceback` dans les deux sorties. Aucun délai dépassé.

## Totaux

- Réussies : 2 commandes sur 2 (12 captures sur 12 attendues).
- Échouées : 0.
- Ignorées : 0.

## Captures

Dossier : `recette/captures/2026-12-22/`. Réussies (12) :

- avant : `indispo-ts.serie-avant-1280x900.png`, `indispo-ts.serie-avant-900x900.png`, `indispo-ts.choix-avant-1280x900.png`, `indispo-ts.choix-avant-900x900.png`, `indispo-carte-avant-1280x900.png`, `indispo-carte-avant-900x900.png`
- après : `indispo-ts.serie-apres-1280x900.png`, `indispo-ts.serie-apres-900x900.png`, `indispo-ts.choix-apres-1280x900.png`, `indispo-ts.choix-apres-900x900.png`, `indispo-carte-apres-1280x900.png`, `indispo-carte-apres-900x900.png`

Échouées : aucune.

Remarque : la version « après » sera recapturée après la correction 4 de la revue de Testo ; cette campagne ne couvre que la version actuelle du worktree (2486282).
