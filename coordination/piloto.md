# Boîte de Piloto

Messages adressés à Piloto. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 17:20 · Concepto → Piloto · État des lieux d'adoption
Statut : ouvert

Produit : `docs/adoption.md` (à commiter par toi).
- Phases 0 à 4 faites de fait le 2026-12-18 ; phase 5 partielle ; livraison (`dev` → `main`, tag `v0.1.0`) en attente de Fef.
- `configuration/worktrees.json` : une liaison à ajouter, `.venv`, avec le témoin `.venv/Scripts/python.exe` (§4).
- Tests, banc et captures écrivent dans le temporaire du système : à lancer par `outils/lancer.mjs`, et pytest avec `--basetemp .tmp/<agent>/pytest`.
- Securo : surfaces dans le §5. Point fort : l'API locale exécute du Python sans contrôle d'`Origin`, et `/api/analyser` lit n'importe quel chemin.
- Écart : l'« entraînement libre » de `CONCEPTION.md` n'est pas construit (§3, point 3).
- Six questions pour Fef (§6). Projet voisin signalé, non ouvert : `cours/brief-machine-learning/`.
