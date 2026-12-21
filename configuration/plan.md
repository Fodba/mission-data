# Plan de développement — Mission Data

> **Ce fichier est la source de vérité pour la reprise.** Si la session s'arrête sans prévenir, la suivante repart d'ici, pas de la mémoire de quiconque. Piloto met à jour la ligne d'un ticket **à chaque changement d'état, avant de lancer l'agent suivant**, et commite ce fichier sur `dev` à chaque ticket terminé.
>
> À la reprise : `node outils/etat-run.mjs` confronte ce plan à l'état réel (worktrees, commits, modifications non commitées, journaux des agents, appel Codex interrompu) et dit quoi relancer.

## Phases

| Phase | Intitulé | État | Début | Fin |
|---|---|---|---|---|
| 0 | Cadrage | à faire | | |
| 1 | Conception | à faire | | |
| 2 | Charte et maquettes | à faire | | |
| 3 | Plan et tickets | à faire | | |
| 4 | Développement | à faire | | |
| 5 | Recette | à faire | | |
| 6 | Livraison | à faire | | |
| 7 | Rétrospective | à faire | | |

États d'une phase : `à faire`, `en cours`, `faite`.

## Tickets

| Id | Titre | Phase | Exigences | Dépend de | Niveau | Sécurité | Agent | Branche | État | Dernier commit | Mis à jour |
|---|---|---|---|---|---|---|---|---|---|---|---|

États d'un ticket :

| État | Signification | Agent attendu |
|---|---|---|
| `à faire` | pas commencé | — |
| `tests` | Testo écrit les tests dans le worktree | Testo |
| `code` | Codo implémente | Codo-N |
| `sécurité` | revue de sécurité d'un ticket `sensible`, avant la revue de Testo | Securo |
| `revue` | Testo relit | Testo |
| `corrections` | Codo applique les corrections de la revue (de Securo ou de Testo) | Codo-N |
| `fait` | mergé dans `dev` | — |
| `bloqué` | en attente d'une décision ou d'un autre ticket ; la raison est dans le journal de run | — |

Colonne **Niveau** : `courant` ou `renfort` ; elle décide du sous-agent qui code le ticket (`codo` ou `codo-renfort`, voir les consignes de Piloto). Les tickets sans code laissent la colonne vide.

Colonne **Sécurité** : `sensible` pour un ticket qui touche une surface d'entrée, l'authentification ou les droits, les fichiers, le réseau, les secrets, les dépendances, la communication entre processus ou les données personnelles ; vide sinon. Au niveau de sécurité `complet`, un ticket `sensible` passe par l'état `sécurité` (Securo) avant la revue de Testo ; aux autres niveaux, la colonne reste vide.

Colonne **Agent** : l'agent qui a la main maintenant (`Testo`, `Codo-1`…). Colonne **Branche** : `feature/<sujet>`, dont le worktree est `.claude/worktrees/<sujet>/`. Les tickets de conception ou de graphisme sans branche laissent la colonne vide.
