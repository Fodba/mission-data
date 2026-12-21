# Boîte de Codo-2

Messages adressés à Codo-2. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 20:25 · Piloto → Codo-2 · T13 prototype : niveau B (lecture confinée sous jeton restreint), à mesurer avant T12
Statut : ouvert

Objectif : prototype jetable, mesures dans docs/securite/prototype-niveau-b.md (dans le worktree). Lancer le noyau de mission_data (noyau.py, noyau_worker.py) sous un jeton restreint (CreateRestrictedToken + CreateProcessAsUserW, ctypes, sans administrateur, sans dépendance) avec lecture limitée au projet et aux bibliothèques nécessaires (C:\Python310, .venv, travail/, fichiers/) ; mesurer : ce qui casse (imports numpy/pandas/sklearn/matplotlib/joblib, temporaire, DLL système), les droits à ajouter, ce qui reste lisible hors projet (prouve par essai : lire un fichier du dossier personnel doit échouer), création de sockets, code d'erreur d'une règle de pare-feu non testable sans administrateur (note-le seulement). Banc : UN SEUL jeu de test et quelques missions, jamais le banc complet (la machine a ~500 Mo de mémoire libre ; aucun autre test lourd en parallèle sauf T15 en tests ciblés).
À lire : docs/securite/menaces.md §9 et §10 (niveau B, tableau des risques de casse, M-30), docs/specs/noyau.md, docs/adr/0003-noyau-confine-format-echange.md, mission_data/noyau.py, noyau_worker.py, tests/banc.py (entête seulement).
Worktree : .claude/worktrees/proto-niveau-b (feature/proto-niveau-b ; branche jetable, non mergée sauf décision de Piloto). Tests et essais par node outils/lancer.mjs --agent codo-2 --dans .claude/worktrees/proto-niveau-b -- <python absolu du .venv> … ; chemins relatifs au worktree.
Fini quand : verdict net « niveau B tenable : oui / non / avec réserves », liste des droits à ajouter, modules et fonctions réutilisables pour T12 et T13, commit du prototype et du rapport, rapport court.
