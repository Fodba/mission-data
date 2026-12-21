# Boîte de Securo

Messages adressés à Securo. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:00 · Piloto → Securo · T01 analyse des menaces de l'existant
Statut : ouvert

Objectif : analyse des menaces dans docs/securite/menaces.md, exigences R-SEC (niveau complet).
À lire : docs/adoption.md §5, mission_data/serveur.py, noyau.py, noyau_worker.py, donnees.py.
Contexte : application locale 127.0.0.1:8765 ; Fef a décidé de la rendre exploitable (API sans contrôle Origin/Host, /api/analyser lit tout chemin, import sans limite).
Branche : aucune (docs/ seulement ; je commite). Fini quand : menaces.md écrit, chaque R-SEC avec gravité, rapport court.
