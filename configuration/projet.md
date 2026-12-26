# Mission Data — configuration de lancement

| Paramètre | Valeur |
|---|---|
| Produit | Mission Data |
| Dossier | `mission-data` |
| Kit greffé le | 2026-12-21, avec le kit agentique v0.5.0 ; mis à jour le 2026-12-26 en v0.6.0-beta.13 (harnais) |
| Origine | projet existant, greffé le 2026-12-21 (branche principale `main`) |
| Mode de cadrage | autonome |
| Moteur de Grapho | Codex |
| Nombre de Codo | 2 (Codo-1, Codo-2) |
| Agents en parallèle | 1 au lancement ; valeur en vigueur : `agents_paralleles` de `configuration/harnais.json` |
| Budget Codex | 6 appels |
| Sévérité de sécurité | essentielle (affichage ; en vigueur : `configuration/harnais.json`) |
| Validation des maquettes par Fef | non |
| État du run | en attente de validation |

Sévérité de sécurité : ce que Securo exige sur ce projet (`configuration/phases.md`). Elle se change par `node outils/revue.mjs securite`, avec l'accord de Fef ; modifier la ligne ci-dessus est sans effet.

États du run : `adoption` (projet existant greffé : Piloto mène d'abord la phase d'adoption, voir ses consignes), `en préparation` (Fef et Piloto font le point avant de lancer), `lancé` (Piloto avance seul et reprend sans attendre après une coupure), `en pause`, `en attente de validation`, `livré`.

## Modèles des agents au lancement

Répartition par défaut du kit (`configuration/modeles-par-defaut.json`), sauf choix de Fef. Les modèles en vigueur sont dans les fiches de `configuration/agents/` (historique compris).

| Rôle | Modèle | Effort | Origine |
|---|---|---|---|
| Piloto | `claude-sonnet-5-5` | `medium` | répartition par défaut |
| Concepto | `claude-opus-5-5` | `high` | répartition par défaut |
| Testo | `claude-opus-5-5` | `high` | répartition par défaut |
| Codo | `claude-sonnet-5-5` | `medium` | répartition par défaut |
| Codo (renfort) | `claude-opus-5-5` | `high` | répartition par défaut |
| Exécuto | `claude-haiku-5-5` | `low` | répartition par défaut |
| Securo | `claude-opus-5-5` | `high` | répartition par défaut |
| Grapho (relève) | `claude-opus-5-5` | `high` | répartition par défaut |

## Besoin

Un jeu pour s'entraîner au machine learning sur n'importe quel fichier CSV.

Voir `docs/adoption.md`, `CONCEPTION.md` (conception d'origine) et `README.md`. Projet existant : 95 missions en 9 chapitres, développé et mergé sur `dev` le 2026-12-18.

## Notes de lancement

Décisions de Fef (chat, 2026-12-21) :
1. Rétro-documenter (cdc, stack, critères de compréhension, glossaire).
2. `lancer.bat` vaut « lancement sans installation ».
3. Entraînement libre : à construire.
4. Charte globale et maquettes pour tous les écrans.
5. `cours/` hors dépôt ; bouton « Cours » conservé dans le jeu, avec des cours tirés et adaptés des notebooks et autres ressources.
6. Aucun autre dossier ni projet que le workspace ne compte (dossier `Game-Anything`, `cours/brief-machine-learning`, `cours/sessions-codex` : ignorés).
7. Bac à sable du noyau (chat, 2026-12-21) : « Isolé » = écriture ET lecture confinées, donc niveau B obligatoire ; les autres fichiers dont le joueur a besoin sont copiés dans le dossier du noyau. Règle de pare-feu en administrateur : acceptée (Q-01). Plafonds de mémoire et de processus : acceptés (Q-03).
8. Cours (chat, 2026-12-21) : D-06 et D-07 refusées. Le jeu contient un « notebook » propre (version du jeu), repris et adapté par notion/thème, et non un notebook source reproduit dans l'ordre d'origine. Le public n'est pas forcément développeur : vocabulaire expliqué, progression pédagogique. Les autres décisions D-01 à D-05, D-08 à D-14 : validées.
9. Exigences de Fef (chat, 2026-12-21) : les messages d'erreur sont expliqués au joueur (T16) ; le scénario du jeu est clairement et bien introduit : le joueur ne débarque pas de nulle part, il arrive par un contexte métier bien explicité (T17).
10. Plafond d'import de 100 Mo (R-SEC-06) : validé par Fef (chat, 2026-12-21, « ok pour les imports »).
11. Ressources de cours (chat, 2026-12-21) : tout le dossier `cours/` peut servir de ressource (y compris `cours/brief-machine-learning`, accord explicite de Fef pour cette règle 10 de CLAUDE.md, limité à `cours/` ; rien en dehors du workspace). `Capture.JPG` à la racine : ignoré.
12. Décisions D-15 à D-34 : toutes validées par Fef (chat, 2026-12-21 21:45). Règle : une décision est soit prise à sa place, soit en attente et bloquante ; pas d'entre-deux.
13. D-47 (chat, 2026-12-22) : option `--noyau-non-isole` retirée, confirmée par Fef (« On verra pour la version Linux plus tard »). Le jeu est Windows seulement pour l'instant ; une version Linux (confinement propre à la plateforme) sera étudiée plus tard, hors périmètre de ce run.
