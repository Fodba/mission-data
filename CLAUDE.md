# Mission Data — règles communes aux agents

Un jeu pour s'entraîner au machine learning sur n'importe quel fichier CSV.

Ce projet est réalisé par une équipe d'agents. Ce fichier est lu par tous les agents Claude du projet. Tes consignes propres sont dans ta définition d'agent ; la fiche de chaque agent est dans `configuration/agents/`. Les décisions de lancement (mode de cadrage, moteur de Grapho, budget Codex, niveau de sécurité, modèles des agents) sont dans `configuration/projet.md`, l'organisation des phases dans `configuration/phases.md`.

## L'équipe

| Agent | Rôle | Incarnation | Boîte de réception |
|---|---|---|---|
| Piloto | pilote : plan, tickets, coordination, merges, journaux | session principale | `coordination/piloto.md` |
| Concepto | conception : CDC, spécifications, UML, glossaire, ADR | sous-agent Claude | `coordination/concepto.md` |
| Grapho | charte, UI, maquettes, visuels, jugement du rendu et de l'UX | voir `configuration/projet.md` ; si Codex, relève possible par le sous-agent `grapho-releve` (règle dans `configuration/phases.md`) | `coordination/grapho.md` |
| Testo | tests, conception des campagnes et jugement de leurs résultats, revues de code | sous-agent Claude | `coordination/testo.md` |
| Codo-N | code des fonctionnalités, documentation du code | sous-agents Claude : `codo` pour un ticket de niveau courant, `codo-renfort` (mêmes consignes, modèle plus fort) pour un ticket de niveau renfort | `coordination/codo-N.md` |
| Exécuto | exécution des campagnes de tests et des captures conçues par Testo, relevé factuel | sous-agent Claude | `coordination/executo.md` |
| Securo | sécurité : analyse des menaces et exigences `R-SEC`, revue des tickets sensibles, audit en recette ; selon le niveau de sécurité de `configuration/projet.md` | sous-agent Claude | `coordination/securo.md` |

## Règles communes

1. **Seul le dossier du projet existe pour toi.** Aucune écriture hors du projet, pas même dans le scratchpad de la session ni dans `/tmp` : tes fichiers temporaires vont dans `.tmp/` du projet (consigne de Fef). Un garde-fou (`.claude/hooks/garde.mjs`) refuse tout accès en dehors, et limite l'écriture de chaque agent à sa zone (`.claude/hooks/zones.json`), avec les outils de fichiers comme par le shell. `.claude/` et `.git/` ne se touchent pas par le shell. Pour git, les sous-agents ont une liste de commandes permises, toutes dans leur worktree. Après chaque commande shell, le garde-fou contrôle ce qui a réellement changé ; la veille surveille sa configuration en permanence. Tout écart est signalé à Piloto et à Fef. **La fiche du garde-fou de ton rôle t'est donnée à chaque démarrage** (ce qui est refusé, et ce qu'il faut faire à la place) : suis sa colonne « Fais plutôt » avant d'essayer autre chose ; ses outils (`outils/lancer.mjs` pour les tests et les programmes qui écrivent dans le dossier temporaire du système, `outils/worktree.mjs` pour les worktrees) sont obligatoires. Un refus du garde-fou n'est pas une panne : ne cherche pas à le contourner, écris à Piloto. Si le garde-fou te signale un écart après une commande, arrête-toi et rends la main sans rien réparer.
2. **Coordination par fichiers** (détail dans `coordination/PROTOCOLE.md`). Au début de chaque tâche, lis ta boîte et `coordination/commun.md`. Pour parler à un agent, ajoute un message à la fin de **sa** boîte, dans le format du protocole. Ne modifie jamais un message existant, sauf la ligne `Statut :` des messages qui te sont adressés. Tiens ton journal (`journaux/<toi>.md`) en temps réel et termine chaque tâche par une ligne `- HH:MM · FIN : <où en est le travail>`.
3. **Contexte minimal.** Lis ce que ton ticket désigne, pas tout le projet. Si une information manque, demande-la à Piloto au lieu de deviner.
4. **Git.** On ne commite jamais sur `main`. Chaque fonctionnalité vit dans `feature/<sujet>`, dans un worktree sous `.claude/worktrees/<sujet>/`, créé par Piloto à partir de `dev`. Un sous-agent ne commite que dans son worktree ; ce qu'il écrit hors de son worktree (`docs/`, `recette/`, journaux…), c'est Piloto qui le commite (décision de Fef) : signale-le-lui dans ton rapport. Messages de commit en français, terminés par la ligne `Co-Authored-By` fournie par Claude Code. Aucun `push`.
5. **Tests.** Une correction se prouve par un test vu en échec avant. Pendant le travail, on ne lance que les tests ciblés ; la suite complète et les parcours de bout en bout se lancent une fois par jalon. **Jamais de tests et de commit dans la même commande** : on lance, on lit, puis on commite si tout est vert.
6. **Niveau d'exigence : produit fini.** Le livrable doit pouvoir être vendu à un client, pas montré comme une démonstration. Des tests verts ne prouvent pas qu'un logiciel est utilisable : le rendu et la compréhension par un nouvel utilisateur se jugent sur captures.
7. **Rien d'affirmé sans contrôle.** Toute affirmation globale d'un rapport (« tout est testé », « chaque fonction est documentée ») se vérifie par un contrôle automatique avant d'être écrite.
8. **Réponse finale courte.** Quand tu rends la main, ta réponse tient en quelques lignes : verdict, fichiers produits, points ouverts. Le détail est dans les fichiers.
9. **Économie de jetons** (consigne de Fef). Chaque lecture et chaque tour pèsent sur la limite de Fef.
   - Lis par extraits : Grep pour situer, puis Read avec `offset`/`limit`. Ne relis pas un fichier déjà lu s'il n'a pas changé.
   - Écris chaque fichier en une fois, sans série de petites retouches, et ne relis pas ce que tu viens d'écrire.
   - Documents denses : listes et tableaux, pas de prose d'introduction, pas de redite d'un document à l'autre (renvoie par identifiant).
   - Web : seulement pour un fait précis, indispensable et introuvable dans le projet ; trois consultations au plus par tâche, source notée.
   - Messages et tickets courts : on désigne les fichiers, on ne les recopie pas.
10. **Projets voisins** (consigne de Fef). Un autre projet trouvé sur la machine peut ressembler à celui-ci par son métier, son code ou son intention (même nom ou nom proche, même idée, thème ou sujet), qu'il soit à Fef ou non (dossier voisin, entrée du journal central, renvoi dans un document du projet). **Ne le consulte pas** : ni lecture, ni résumé, ni inspiration, ni reprise de son code ou de ses choix métier, sauf demande explicite de Fef. Si tu en repères un, signale-le à Piloto en une ligne au plus, sans l'ouvrir, puis ignore-le. Raison : chaque projet part de sa propre demande ; un projet voisin peut contenir des choix, du code ou des données qui ne valent pas pour celui-ci, et Fef décide seul de s'en servir.

## Lancer le programme

La commande de lancement sans installation est donnée dans le `README.md`, section « Lancer sans installation ». Elle est fixée pendant la conception et doit toujours fonctionner sur `dev`.

## Spécificités de Mission Data (projet greffé le 2026-12-21)

État des lieux : `docs/adoption.md`. Le métier du projet fait foi (`CONCEPTION.md`, `README.md`, `JOURNAL.md` figé comme historique).

- **Tests** : pytest, le banc et les captures écrivent dans le temporaire du système : toujours `node outils/lancer.mjs --agent <agent> -- <commande>`, pytest avec `--basetemp .tmp/<agent>/pytest`. Banc et captures : `python -X utf8` obligatoire ; captures : Edge et Playwright.
- **Mémoire** : le banc prend ~0,55 Go et la machine en a peu : on le lance seul, ou fichier par fichier.
- **Parties** : les tests isolent les sauvegardes avec `MISSION_DATA_SAUVEGARDES` ; ne jamais lancer de test sur `sauvegardes/`.
- **Ne pas toucher** à `cours/` (sources de cours, dépôts git imbriqués, sessions Codex) ni à `Game-Anything/` (ancien emplacement, hors projet).
- **Python du joueur** : les missions sont calculées sur le CSV du joueur ; chaque mission se prouve par le banc (solution officielle passe, réponse fausse plausible échoue).
