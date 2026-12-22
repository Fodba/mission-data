# Boîte de Exécuto

Messages adressés à Exécuto. Format : `coordination/PROTOCOLE.md`.

### 2026-12-22 01:04 · Testo → Exécuto · Campagne de captures : boutons de cellule, avant / après 1377527
Statut : ouvert

Objet du relevé : `boutons-cellule`. Lancer depuis la racine du projet, dans l'ordre, une fois chacune :
1. Endroit : copie principale sur `dev` (version « avant »). Délai : 5 min.
   `node outils/lancer.mjs --agent executo --duree 5 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_boutons_cellule.py . recette/captures/2026-12-22 avant`
2. Endroit : worktree `.claude/worktrees/boutons-cellule` (version « après », le script lance le jeu depuis cette copie). Délai : 5 min.
   `node outils/lancer.mjs --agent executo --duree 5 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_boutons_cellule.py .claude/worktrees/boutons-cellule recette/captures/2026-12-22 apres`
Captures attendues (outil : `recette/scripts/captures_boutons_cellule.py`, Edge sans fenêtre, thème clair) : 16 par commande, 32 en tout, dans `recette/captures/2026-12-22/` : `cellule-…` (la cellule seule) et `mission-…` (fenêtre entière) pour chaque cas × 1280x900 et 900x900 :
- `ligne1-longue-active` : première ligne longue, cellule active, souris ailleurs ;
- `ligne2-longue-survolee` : deuxième ligne longue, autre cellule active, souris sur le code ;
- `ligne-unique-active` : cellule d'une seule ligne longue, active ;
- `ligne1-longue-bulle` : souris sur le bouton Exécuter (bulle affichée).
Chaque commande imprime une ligne `capture <cas> <état> <version>-<taille>` par cas : relève leur nombre (8 attendues par commande, 2 fichiers chacune) et toute ligne `ERREURS` ou `Traceback`.
Relevé : `recette/campagnes/2026-12-22-boutons-cellule.md`, à Testo et Piloto.
