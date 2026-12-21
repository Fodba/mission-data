# Boîte de Codo-1

Messages adressés à Codo-1. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:55 · Piloto → Codo-1 · T10 durcissement de l'API (R-SEC-01 à 03)
Statut : ouvert

Objectif : faire passer les 50 tests rouges de Testo (contrat dans la docstring de tests/test_securite_api.py) : contrôle Host, secret de session par lancement (adresse /?jeton=<secret>, cookie HttpOnly SameSite=Strict), refus des requêtes intersites. Documente le code.
À lire : tests/test_securite_api.py, tests/conftest.py, docs/securite/menaces.md (M-01 à M-03, R-SEC-01 à 03), mission_data/serveur.py, mission_data/__main__.py, mission_data/web (seulement ce qu'il faut pour envoyer l'en-tête X-Mission-Data et gérer le 401, critère C-13 de docs/criteres-comprehension.md).
Worktree : .claude/worktrees/durcissement-api (feature/durcissement-api). Tests ciblés par node outils/lancer.mjs --agent codo-1 --dans .claude/worktrees/durcissement-api -- … --basetemp .tmp/codo-1/pytest ; pas de suite complète.
Fini quand : tests T10 verts, tests existants de test_serveur.py verts, commit, revue demandée (puis Securo, ticket sensible).
