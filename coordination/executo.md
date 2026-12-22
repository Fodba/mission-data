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

### 2026-12-22 02:34 · Testo → Exécuto · Campagne de captures : mission indisponible (T03), avant / après 876dd3d
Statut : ouvert

Objet du relevé : `mission-indisponible`. Lancer depuis la racine du projet, dans l'ordre, une fois chacune :
1. Endroit : copie principale sur `dev` (version « avant »). Délai : 5 min.
   `node outils/lancer.mjs --agent executo --duree 5 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_mission_indisponible.py . recette/captures/2026-12-22 avant`
2. Endroit : worktree `.claude/worktrees/mission-indisponible` (version « après », le script lance le jeu depuis cette copie). Délai : 5 min.
   `node outils/lancer.mjs --agent executo --duree 5 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_mission_indisponible.py .claude/worktrees/mission-indisponible recette/captures/2026-12-22 apres`
Captures attendues (outil : `recette/scripts/captures_mission_indisponible.py`, Edge sans fenêtre, thème clair, fenêtre entière) : 6 par commande, 12 en tout, dans `recette/captures/2026-12-22/`, pour 1280x900 et 900x900 :
- `indispo-ts.serie-<version>-<taille>.png` : mission de code indisponible ouverte par son adresse ;
- `indispo-ts.choix-<version>-<taille>.png` : mission de décision indisponible ;
- `indispo-carte-<version>-<taille>.png` : carte des missions, tuile `ts.serie` (grisée) amenée à l'écran.
Chaque commande imprime une ligne `capture …` par fichier : relève leur nombre (6 attendues par commande) et toute ligne `ERREURS` ou `Traceback`. La création de la partie peut prendre jusqu'à 90 s.
Note : la version « après » sera recapturée après la correction 4 de ma revue (raison en phrase) ; cette campagne sert déjà au jugement de la mise en page par Grapho.
Relevé : `recette/campagnes/2026-12-22-mission-indisponible.md`, à Testo et Piloto.
