# Boîte de Testo

Messages adressés à Testo. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:35 · Piloto → Testo · T10 tests du durcissement de l'API (R-SEC-01 à 03)
Statut : ouvert

Objectif : écrire les tests (rouges avant code) de R-SEC-01 (contrôle Host), R-SEC-02 (secret de session à chaque lancement), R-SEC-03 (requêtes intersites refusées : Origin, type de contenu), dans le worktree, puis commite.
À lire : docs/securite/menaces.md (M-01 à M-03, R-SEC-01 à 03, test demandé par exigence), mission_data/serveur.py et mission_data/__main__.py (par extraits), tests/test_partie.py (style), docs/stack.md.
Worktree : .claude/worktrees/durcissement-api (feature/durcissement-api).
Tests : node outils/lancer.mjs --agent testo --dans .claude/worktrees/durcissement-api -- <pytest ciblé> --basetemp .tmp/testo/pytest ; ciblés seulement, pas de suite complète.
Fini quand : tests rouges vus et commités, rapport court. Codo-1 (renfort) enchaîne ensuite.
