# Plan de développement — Mission Data

> **Ce fichier est la source de vérité pour la reprise.** Si la session s'arrête sans prévenir, la suivante repart d'ici, pas de la mémoire de quiconque. Piloto met à jour la ligne d'un ticket **à chaque changement d'état, avant de lancer l'agent suivant**, et commite ce fichier sur `dev` à chaque ticket terminé.
>
> À la reprise : `node outils/etat-run.mjs` confronte ce plan à l'état réel (worktrees, commits, modifications non commitées, journaux des agents, appel Codex interrompu) et dit quoi relancer.

## Phases

| Phase | Intitulé | État | Début | Fin |
|---|---|---|---|---|
| 0 | Cadrage | faite | 2026-12-18 | 2026-12-18 |
| 1 | Conception (partielle : rétro-documentation à décider (adoption §6)) | en cours | 2026-12-18 |  |
| 2 | Charte et maquettes (partielle : carnet seulement) | en cours | 2026-12-18 |  |
| 3 | Plan et tickets | faite | 2026-12-18 | 2026-12-18 |
| 4 | Développement | faite | 2026-12-18 | 2026-12-18 |
| 5 | Recette (partielle : tests verts, pas de rapport, pas d'audit Securo) | en cours | 2026-12-18 | |
| 6 | Livraison | à faire | | |
| 7 | Rétrospective | à faire | | |

États d'une phase : `à faire`, `en cours`, `faite`.

## Tickets

| Id | Titre | Phase | Exigences | Dépend de | Niveau | Sécurité | Agent | Branche | État | Dernier commit | Mis à jour |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T01 | Analyse des menaces de l'existant (R-SEC) — docs/securite/menaces.md | 5 | R-SEC | — |  |  | Securo |  | fait |  |  |
| T02 | Retours de Fef sur son test de l'ensemble | 5 |  | — |  |  | Fef |  | à faire |  |  |
| T03 | Mission indisponible : cellule de code vide | 4 |  | — | courant |  |  | feature/mission-indisponible | à faire |  |  |
| T04 | Entraînement libre (CONCEPTION.md §Principe de jeu, point 5) : spécification puis construction | 4 | | T08, T12 | renfort | | | feature/entrainement-libre | à faire | | |
| T05 | Charte globale et maquettes de tous les écrans (Grapho), puis jugement sur captures | 2 | | T08 | | | Grapho | | à faire | | |
| T06 | Audit de sécurité avant livraison (API locale, Origin/Host, /api/analyser) | 5 | R-SEC | T01, T10 |  | sensible | Securo |  | à faire |  |  |
| T07 | Livraison : merge dev → main, tag v0.1.0, accord de Fef | 6 |  | T02, T06 |  |  | Piloto |  | bloqué |  |  |
| T08 | Rétro-documentation : docs/cdc.md, docs/stack.md, docs/criteres-comprehension.md, glossaire ; spécification de l'entraînement libre | 1 | | — | | | Concepto | | fait | | |
| T09 | Cours dans le jeu : cours tirés et adaptés des notebooks ; bouton « Cours » conservé, sans lire hors du projet | 4 | | T08 | courant | | | feature/cours | à faire | | |
| T10 | Durcissement de l'API locale : contrôle Host, secret de session, anti-intersites (R-SEC-01 à 03), avant tout autre ticket touchant serveur.py | 4 | R-SEC-01, R-SEC-02, R-SEC-03 | T01 | renfort | sensible | Testo | feature/durcissement-api | fait | | |
| T11 | Noyau : format d'échange sans pickle côté serveur, sorties HTML assainies, lecture bornée (R-SEC-12, 22, 23) | 4 | R-SEC-12, R-SEC-22, R-SEC-23 | T10 | renfort | sensible | | feature/noyau-echange | à faire | | |
| T12 | Noyau : bac à sable niveau A (jeton faible intégrité, Job Object, travail/ seul inscriptible, environnement fermé, vérification avant cellule ; R-SEC-17 à 21, 24) | 4 | R-SEC-17 à 21, R-SEC-24 | T11 | renfort | sensible | | feature/noyau-bac-a-sable | à faire | | |
| T13 | Noyau : niveau B OBLIGATOIRE (lecture limitée au projet et à travail/ ; fichiers extérieurs copiés dans le dossier du noyau) ; R-SEC-25, 26 | 4 | R-SEC-25, R-SEC-26 | T12 | renfort | sensible | | feature/noyau-lecture-restreinte | à faire | | |
| T14 | Pare-feu : règle posée une fois en administrateur pour couper le réseau du noyau, avec assistant et message au joueur (Q-01 acceptée) | 4 | R-SEC | T12 | renfort | sensible | | feature/noyau-pare-feu | à faire | | |
| T15 | Mineurs de la revue T10 : jeton aussi en en-tête (cookie lisible par un autre port local, R-SEC-02 à réviser), pages /docs /redoc /openapi.json désactivées (R-SEC-16) | 4 | R-SEC-02, R-SEC-16 | T10 | courant | sensible | Securo, Testo | feature/durcissement-api-2 | sécurité | | |
| T16 | Messages d'erreur expliqués au joueur (erreurs Python, erreurs du jeu) : spécification puis construction | 4 | à créer (T08 bis) | T08 bis | courant | | | feature/erreurs-expliquees | à faire | | |
| T17 | Scénario d'introduction : le joueur arrive par un contexte métier bien explicité (cabinet, client, mission) ; spécification, maquettes, construction | 4 | à créer (T08 bis) | T08 bis | renfort | | | feature/scenario-intro | à faire | | |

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
