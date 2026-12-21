# Mission Data : état des lieux d'adoption (Concepto, 2026-12-21)

Le métier du projet fait foi. On renvoie aux documents d'origine, on ne les recopie pas.

## 1. Correspondance

| Le kit attend | Dans le projet |
|---|---|
| Cahier des charges `docs/cdc.md` | partiel : `CONCEPTION.md` (§But, §Principe de jeu, §Hors périmètre) + `README.md` (§Jouer, §Chapitres). Pas d'exigences numérotées ni de critères d'acceptation |
| Spécifications `docs/specs/` | absent. Les règles métier sont dans le code (`mission_data/missions/*.py`, `verif.py`, `donnees.py`) ; le banc `tests/banc.py` sert de spécification exécutable (solution officielle acceptée, réponse fausse refusée) |
| UML `docs/uml/` | absent |
| Glossaire | absent. Vocabulaire de fait dans `CONCEPTION.md` : dossier client, cible, tâche annexe, version abîmée, pièges, mission, indice, soutenance, maîtrise, compétence, chapitre |
| ADR | absent. Décisions dans `JOURNAL.md` §Décisions prises sans demander (5) et `CONCEPTION.md` §Choix techniques |
| Charte et maquettes | partiel, carnet seulement : `graphisme/charte-sorties.md`, `graphisme/maquettes/sorties.html`, `graphisme/verdict-avant.md`, `graphisme/verdict-apres.md`. Pas de charte globale, pas de `tokens.css`, pas de maquettes des autres écrans |
| Stack et lancement `docs/stack.md` | partiel : `CONCEPTION.md` §Choix techniques, `requirements.txt` (versions figées), `lancer.bat`, `README.md` §Lancer sans installation |
| Critères de compréhension | absent |
| Recette | partiel : `README.md` §Vérifier, `tests/`, `outils/captures.py`, `outils/captures_code.py` ; résultats seulement dans `JOURNAL.md`. Pas de `recette/rapport-*.md` |
| Décisions à valider | `JOURNAL.md` §Décisions (5) + décision de Grapho (pointeur de reprise de `JOURNAL.md`) |
| Sécurité `docs/securite/` | absent |
| Journal et pointeur de reprise | `JOURNAL.md` (historique jusqu'au 2026-12-18) ; le kit prend le relais dans `journaux/run-2026-12-21.md` |

## 2. État

Tout le développement date du 2026-12-18 et a été mergé sur `dev` (dernier merge `137489c`). `main` ne contient que le commit de conception `6502ff2`. Aucun tag.

**Livré sur `dev`** : socle (noyau Python par partie, lecture de CSV quelconques, profil, pièges, version abîmée) ; 95 missions en 9 chapitres, 93 compétences reliées aux notebooks 001 à 013 ; interface web locale (accueil, cadrage, carte, carnet de mission, soutenances, compétences) ; sorties du carnet mises en forme après le verdict de Grapho.

**Vérifié selon `JOURNAL.md`** (pas rejoué ici) : pytest 46/46 ; banc 357 parties sur 6 CSV puis 161 parties sur 7 CSV, 0 échec ; deux parcours navigateur verts.

**En cours** : Fef teste l'ensemble depuis le 2026-12-18 (fin de journée). Aucune branche de fonctionnalité ouverte, à part `feature/adoption-kit`.

| Phase du kit | État de fait | Date, référence |
|---|---|---|
| 0 Cadrage | fait, sans CDC formel | 2026-12-18, `6502ff2` |
| 1 Conception | partielle (voir §1) | 2026-12-18 |
| 2 Charte et maquettes | partielle (carnet seulement) | 2026-12-18, `9e13d03` |
| 3 Plan | fait, sous forme de jalons J1 à J6 (`JOURNAL.md` §Plan) | 2026-12-18 |
| 4 Développement | fait pour J1 à J6 | 2026-12-18, `137489c` |
| 5 Recette | partielle : tests et parcours verts, pas de rapport, pas d'audit Securo, test de Fef en cours | — |
| 6 Livraison | non faite : merge `dev` → `main` et tag `v0.1.0` en attente de l'accord de Fef | — |

## 3. Reste à faire

Le projet n'a pas d'identifiants de tâches. Les points sont repris de `JOURNAL.md` ou constatés ici.

1. Recueillir les retours de Fef sur son test de l'ensemble.
2. Défaut connu : une mission indisponible affiche une cellule de code vide (`JOURNAL.md`, « hors périmètre »).
3. Écart avec la conception : l'« entraînement libre » (`CONCEPTION.md` §Principe de jeu, point 5) n'est pas construit. Contrôle : aucune occurrence dans `mission_data/web/` ni dans `mission_data/missions/`.
4. Faire valider les 5 décisions de `JOURNAL.md` et la décision de Grapho (point décimal dans les données, virgule dans l'interface).
5. Rendu des écrans autres que le carnet : jamais jugé par Grapho, faute de charte globale et de maquettes.
6. Sécurité au niveau `complet` : analyse de Securo (§5), puis audit avant livraison.
7. Livraison : avec l'accord de Fef, merge `dev` → `main` et tag `v0.1.0`.

## 4. Environnement

**Lancer** : `lancer.bat` (crée `.venv` et installe les dépendances au premier lancement), ou `.venv\Scripts\python -m mission_data` → http://127.0.0.1:8765/. Options : `--port`, `--sans-navigateur`. Python 3.10 ou plus récent.

**Tester** (`README.md` §Vérifier) : `pytest -q tests` ; banc `python -X utf8 -m tests.banc <jeu|tous> [ids]` ; parcours `python -X utf8 outils/captures.py` et `outils/captures_code.py`. Ces trois commandes écrivent dans le dossier temporaire du système (`tmp_path`, `tempfile.mkdtemp`). Dans le kit, il faut donc passer par `node outils/lancer.mjs --agent <agent> -- …`, et pour pytest ajouter `--basetemp .tmp/<agent>/pytest`.

**Dossiers lourds ignorés** (pour `configuration/worktrees.json`) :

| Dossier | Témoin |
|---|---|
| `.venv` | `.venv/Scripts/python.exe` |

`outils/editeur/node_modules` n'existe pas : il ne sert qu'à reconstruire `mission_data/web/vendor/codemirror.js`, qui est versionné. Ce n'est pas une liaison à prévoir. `sauvegardes/` et `captures/` sont des sorties, pas des dépendances.

**Règles et pièges du projet** (ni `CLAUDE.md` ni `AGENTS.md` d'origine : les deux fichiers actuels viennent du kit) :
- Mémoire : le banc prend environ 0,55 Go et la machine a peu de mémoire libre. On le lance seul, sans autre commande en parallèle, ou fichier par fichier.
- `-X utf8` est obligatoire pour le banc et les captures. Les captures exigent Edge (`channel="msedge"`) et Playwright.
- K-Means est limité à un fil (OpenMP plus lent sur les petites données). Certaines missions sont marquées lourdes.
- Les tests isolent les parties avec `MISSION_DATA_SAUVEGARDES`. Ne jamais lancer de test sur `sauvegardes/`.
- Chemins hérités : `JOURNAL.md` cite l'ancien emplacement `Game-Anything/…` (hors projet, à ignorer). Le bouton « Cours » lit `Documents/DevIA/ML`, hors du projet, sauf si `MISSION_DATA_COURS` est défini.
- Le dossier `cours/` (non suivi par git, absent du `.gitignore` du projet) contient les sources de cours citées par `CONCEPTION.md` (notebooks, brief PDF). Il contient aussi des dépôts git imbriqués et des sessions Codex (voir §6).

## 5. Pour Securo (niveau `complet`)

- **Réseau** : serveur FastAPI sur `127.0.0.1:8765`, sans authentification ni contrôle d'`Origin` ou d'`Host`. `POST /api/parties/{pid}/executer` exécute du Python arbitraire. Une page web ouverte dans le navigateur pourrait donc l'appeler (requête intersites, rebinding DNS).
- **Exécution de code** : noyau `subprocess` par partie, sans bac à sable (`mission_data/noyau.py`). `pickle` est échangé entre le noyau et le serveur (`noyau_worker.py`).
- **Fichiers lus** : `POST /api/analyser` lit n'importe quel chemin du disque (`serveur.py:126`). `POST /api/cours/{cid}` ouvre un fichier avec l'application par défaut (`os.startfile`).
- **Fichiers écrits** : `POST /api/importer` copie le fichier envoyé dans `sauvegardes/_imports/` sous son nom d'origine, sans limite de taille, et écrase un fichier de même nom. Les parties sont écrites dans `sauvegardes/<id>/`.
- **Données personnelles** : les CSV des joueurs peuvent en contenir. Ils sont copiés localement dans `sauvegardes/` (ignoré par git). Rien ne sort de la machine.
- **Dépendances** : 17 paquets PyPI aux versions figées (`requirements.txt`) ; CodeMirror est embarqué (`outils/editeur/package-lock.json`).

## 6. Décisions et questions

**Tranché (Concepto)** :
- On ne réécrit pas `CONCEPTION.md`, `README.md` ni `JOURNAL.md`. `JOURNAL.md` est figé comme historique ; le journal du kit le remplace.
- Une seule liaison de worktree, `.venv`.
- La commande de lancement de référence est celle du `README.md`.

**Pour Fef** :
1. Faut-il rétro-documenter (`cdc.md`, `stack.md`, `criteres-comprehension.md`, glossaire) avant la livraison, ou seulement pour les évolutions futures ?
2. `lancer.bat` installe les dépendances au premier lancement. Cela vaut-il « lancement sans installation » au sens de la mission ?
3. L'entraînement libre (§3, point 3) : à construire, ou à retirer de la conception ?
4. Faut-il une charte globale et des maquettes pour tous les écrans (phase 2 complète, budget Codex), ou seulement un jugement des écrans existants sur captures ?
5. `cours/` : doit-il rester hors de git ? Faut-il régler `MISSION_DATA_COURS` sur `cours/notebooksLM` pour que le bouton « Cours » reste dans le projet ?
6. Le dossier vide verrouillé `Game-Anything/mission-data-cours`, hors projet, reste à supprimer par Fef (`JOURNAL.md`).

**Projet voisin signalé, non ouvert** : `cours/brief-machine-learning/` (dépôt git distinct, prédiction des charges d'assurance) et ses sessions Codex (`cours/sessions-codex/`, `cours/coordination/`).
