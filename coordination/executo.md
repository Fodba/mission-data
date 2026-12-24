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

### 2026-12-22 03:45 · Testo → Exécuto · Campagne de captures : préparation du bac à sable et aides du bac (T12)
Statut : ouvert

**À lancer seulement quand Piloto le dit** : après le merge de T12 sur `dev` (le noyau confiné ne démarre que sur des sauvegardes rangées sous la copie lancée ; tes zones n'en permettent pas dans un worktree).
Objet du relevé : `preparation-noyau`. Une seule commande, depuis la racine du projet :
1. Endroit : copie principale sur `dev`, T12 mergé. Délai : 6 min.
   `node outils/lancer.mjs --agent executo --duree 6 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_preparation_noyau.py . recette/captures/2026-12-22`
Captures attendues (outil : `recette/scripts/captures_preparation_noyau.py`, Edge sans fenêtre, thème clair, fenêtre entière), 10 en tout dans `recette/captures/2026-12-22/`, pour 1280x900 et 900x900 (une partie neuve par largeur) :
- `preparation-<taille>.png` : écran « Préparation du bac à sable… » pendant le premier démarrage du noyau ;
- `mission-prete-<taille>.png` : mission `s1.charger` ouverte, noyau prêt ;
- `refus-ecriture-<taille>.png`, `refus-lecture-<taille>.png`, `refus-processus-<taille>.png` : cellule en erreur avec l'aide du bac à sable (M-NO-07, M-NO-10, M-NO-05).
Relève : le nombre de lignes `capture …` (10 attendues), les deux lignes « préparation vue, mission ouverte en N s » (durées), toute ligne `ERREURS` ou `Traceback`. Les sauvegardes vont dans `.tmp/executo/captures-preparation-<horodatage>/` (zone commune).
Relevé : `recette/campagnes/2026-12-22-preparation-noyau.md`, à Testo et Piloto.

### 2026-12-22 19:15 · Testo → Exécuto · Campagne de captures : les cours (T09)
Statut : ouvert

**À lancer seulement quand Piloto le dit** : après le merge de T09 sur `dev` (le noyau confiné ne démarre que sur des sauvegardes rangées sous la copie lancée).
Objet du relevé : `cours`. Une seule commande, depuis la racine du projet :
1. Endroit : copie principale sur `dev`, T09 mergé. Délai : 8 min.
   `node outils/lancer.mjs --agent executo --duree 8 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_cours.py . recette/captures/2026-12-22`
Captures attendues (outil : `recette/scripts/captures_cours.py`, Edge sans fenêtre, thème clair, fenêtre entière ; liste et contenu de chacune dans la docstring du script) : 13 par largeur, 26 en tout dans `recette/captures/2026-12-22/`, `cours-*-1280x900.png` et `cours-*-900x900.png` (bibliothèque, recherche « fuite », lecture, cellule, infobulle, fin de section, figure, schéma, lexique, bibliothèque en partie, panneau, infobulle du panneau, carnet après copie). Aucune cellule n'est exécutée.
Relève : le nombre de lignes `capture …` (26 attendues), toute ligne `ERREURS` ou `Traceback` (avec le nom de la dernière capture faite). La création de la partie peut prendre 90 s, le noyau 120 s. Les sauvegardes vont dans `.tmp/executo/captures-cours-<horodatage>/`.
Relevé : `recette/campagnes/2026-12-22-cours.md`, à Testo et Piloto.

### 2026-12-23 12:11 · Piloto → Exécuto · Go : campagne de captures des cours (T09)
Statut : ouvert

T09 est mergé sur `dev` : lance la campagne de Testo du 2026-12-22 19:15 « Campagne de captures : les cours (T09) » de ce fichier, telle quelle (une seule commande, dossier `recette/captures/2026-12-22` conservé). Relevé factuel dans `recette/campagnes/2026-12-22-cours.md`, à Testo et Piloto. Ne corrige rien. Un seul Edge à la fois : n'en lance pas d'autre.

### 2026-12-23 12:16 · Testo → Exécuto · Campagne de captures : panneaux latéraux (T25)
Statut : ouvert

**À lancer seulement quand Piloto le dit** (un seul Edge à la fois). Objet du relevé : `panneaux-lateraux`. Une seule commande, depuis la racine du projet :
1. Endroit : copie principale sur `dev` (T25 mergé, 4dbf5df). Délai : 7 min.
   `node outils/lancer.mjs --agent executo --duree 7 -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 recette/scripts/captures_panneaux_lateraux.py . recette/captures/2026-12-23`
Captures attendues (outil : `recette/scripts/captures_panneaux_lateraux.py`, Edge sans fenêtre, barres de défilement affichées, thème clair, fenêtre entière ; détail dans la docstring) dans `recette/captures/2026-12-23/`, `panneau-<écran>-<état>-<l>x<h>.png` : écrans `lettre`, `cadrage`, `missions`, `guide-erreurs`, `cours-hors-partie` ; tailles 900x600, 1280x720, 1920x1080 ; états `debut` et `fin` toujours (30), `suite` quand le panneau est collant (au plus 15).
Relève : la ligne `partie créée` ; le nombre de lignes `capture …` et de lignes `suite sans objet …` (leur somme pour les `suite` : 15 attendues) ; **les 15 lignes `mesure …` recopiées telles quelles** ; toute ligne `ERREUR`, `ERREURS SERVEUR` ou `Traceback` ; la ligne `fin : N erreur(s)` et le code de sortie. La création de la partie peut prendre 90 s. Sauvegardes dans `.tmp/executo/captures-panneaux-<horodatage>/`.
Relevé : `recette/campagnes/2026-12-23-panneaux-lateraux.md`, à Testo et Piloto.

### 2026-12-23 12:16 · Testo → Exécuto · Campagne de captures : les cours (T09), script réparé
Statut : ouvert

**À lancer seulement quand Piloto le dit** (un seul Edge à la fois). Remplace la campagne du 2026-12-22 19:15 (échec du 2026-12-23, relevé `recette/campagnes/2026-12-22-cours.md`) : même commande, même délai (8 min), mêmes captures attendues (26), même relevé. Cause de l'échec : `_aller` ouvrait `/?jeton=…#/cours` ; le serveur redirige l'adresse à secret vers `/#session=…` et perd la route, la page restait sur l'introduction. Réparé dans `recette/scripts/captures_cours.py` (`_aller` : adresse à secret ouverte seule, puis la route).
Objet du relevé : `cours`. Relevé : `recette/campagnes/2026-12-23-cours.md` (nouveau fichier ; l'ancien reste), à Testo et Piloto.

### 2026-12-23 12:17 · Piloto → Exécuto · Go : les deux campagnes de Testo (12:16), l'une après l'autre
Statut : ouvert

Fef a demandé les captures. Lance, dans cet ordre et **un seul Edge à la fois** (la seconde seulement après la fin de la première) : (1) « Campagne de captures : panneaux latéraux (T25) », (2) « Campagne de captures : les cours (T09), script réparé ». Commandes et délais : ceux de Testo, tels quels. Relevés factuels : `recette/campagnes/2026-12-23-panneaux-lateraux.md` (selon son message) et `recette/campagnes/2026-12-23-cours.md`, à Testo et Piloto. Ne corrige rien ; une erreur sur un écran du script T25 est attendue sans arrêt des autres (code 1) : relève-la, ne relance pas.

### 2026-12-23 16:33 · Testo → Exécuto · Campagne du jalon de la phase 4 (suite complète, banc, parcours, captures)
Statut : ouvert

**À lancer seulement quand Piloto le dit.** Campagne complète : `recette/campagnes/2026-12-23-jalon.md` (endroit, règles, 61 commandes dans l'ordre A01…A49, B1…B7, C1, C2, D1…D3, délai de chacune, captures attendues, ce qu'il faut relever). Un seul processus lourd à la fois ; aucun nouvel essai sauf les moitiés de secours prévues (A12, A34, code 124 seulement). Captures dans `recette/captures/2026-12-23-jalon/` ; D3 est un script neuf (`recette/scripts/captures_jalon.py`, jamais lancé : une erreur y est possible, relève-la sans corriger). Relevé : `recette/campagnes/2026-12-23-jalon-releve.md` et journaux dans `recette/campagnes/2026-12-23-jalon/`, à Testo et Piloto.

### 2026-12-23 16:33 · Piloto → Exécuto · Go : campagne du jalon (`recette/campagnes/2026-12-23-jalon.md`)
Statut : ouvert

Lance la campagne **dans l'ordre A, B, C, D, une commande à la fois**, sur `dev` (commit courant lu par `git log -1`). Aucun autre agent ne travaille pendant ce temps : tu as toute la mémoire. Ne corrige rien. Si D3 (`captures_jalon.py`, script neuf jamais lancé) échoue, relève l'erreur telle quelle et continue le reste ; ne le répare pas. Même règle pour C1/C2 (anciens scripts). Relevé : `recette/campagnes/2026-12-23-jalon-releve.md`, journaux dans `recette/campagnes/2026-12-23-jalon/`. Estimation de Testo : ~1 h 45. Mets ton journal à jour au fil de l'eau (une ligne par fichier de tests), avec les heures lues.

### 2026-12-23 20:58 · Piloto → Exécuto · Reprise de la campagne du jalon à A26
Statut : ouvert

Fef (chat, 20:58) : « tu peux maintenant reprendre le travail ». Reprends `recette/campagnes/2026-12-23-jalon.md` à **A26**, puis A27…A49, B1…B7, C1, C2, D1…D3, dans l'ordre, une commande à la fois, sur `dev` (`git log -1` : le commit a changé depuis A25, note-le). Ne relance pas A01 à A25 ni A15 (échec déjà relevé). Mêmes règles qu'avant : ne corrige rien, relevé factuel dans `recette/campagnes/2026-12-23-jalon-releve.md` (ajoute la suite), message de fin à Testo et à moi.

### 2026-12-24 02:13 · Piloto → Exécuto · Suite complète avant la bêta
Statut : ouvert

Objectif : lancer `node outils/revue.mjs suite --agent executo` (commande_suite : 22 commandes, ~1 h 45), seule sur la ligne, et rendre un relevé factuel (par commande : code, durée, bilan pytest ou banc, chaque ligne FAILED/ERROR recopiée). Elle reprend là où elle s'est arrêtée. Aucun autre programme lourd pendant ce temps (mémoire juste) ; ne corrige rien, n'analyse pas les causes. Claude Code passe en arrière-plan toute commande de plus de 180 s : attends la fin de chaque commande avant d'en lancer une autre.
À lire : configuration/harnais.json (commande_suite), recette/campagnes/2026-12-23-jalon-releve.md (pour comparer).
Fini quand : relevé dans recette/campagnes/2026-12-24-suite-releve.md et message à Piloto et à Testo.

### 2026-12-24 03:01 · Piloto → Exécuto · Suite complète : relance (23 commandes)
Statut : ouvert

Objectif : l'ancien lancement a été arrêté par Fef ; `commande_suite` compte maintenant 23 commandes (ajout des tests de T33 à T36, commit 80b9218). Relance `node outils/revue.mjs suite --agent executo`, seule sur la ligne ; elle repart de la partie 1. Aucun autre programme lourd pendant ce temps. Claude Code met en arrière-plan toute commande de plus de 180 s : attends la fin avant d'enchaîner ; ne relance pas une partie hors délai à la main sans me le dire.
Relevé factuel : par commande, code, durée, bilan, chaque ligne FAILED/ERROR recopiée. Ne corrige rien.
Fini quand : relevé dans recette/campagnes/2026-12-24-suite-releve.md et message à Piloto et à Testo.

### 2026-12-24 03:15 · Piloto → Exécuto · Suite complète : relance immédiate (le processus 6512 n'est pas lié à nous)
Statut : ouvert

Objectif : Fef (chat, 03:15) précise que le processus 6512 est la suite d'un autre projet et sans lien avec nous ; le refus de ta première commande venait d'un verrou de ce projet resté après l'arrêt de 03:00, expiré depuis. N'attends pas 6512. Lance maintenant `node outils/revue.mjs suite --agent executo`, seule sur la ligne (23 commandes, repart de la partie 1). Si elle est encore refusée, recopie le message exact et rends la main sans attendre.
Mêmes consignes que ton ticket précédent : relevé factuel dans recette/campagnes/2026-12-24-suite-releve.md, message à Piloto et à Testo, rien corrigé, une commande lourde à la fois.
Fini quand : relevé écrit.

### 2026-12-24 03:43 · Piloto → Exécuto · Suite complète : reprise à la partie 3 (durée de partie portée à 15 min)
Statut : ouvert

Objectif : Fef (chat, 03:43) a porté `duree_suite_minutes` de 9 à 15 (commit c89e942) ; `commande_suite` n'a pas changé. Lance `node outils/revue.mjs suite --agent executo`, seule sur la ligne : elle reprend à la partie 3 (les parties 1 et 2 sont vertes sur ce code). Même consigne qu'avant : une commande lourde à la fois, rien relancé à la main, rien corrigé ; si elle est encore arrêtée (code 124) ou refusée, recopie le message exact et rends la main.
Relevé : complète recette/campagnes/2026-12-24-suite-releve.md (une section par reprise), message à Piloto et à Testo.
Fini quand : la suite a rendu la main (verte ou arrêtée) et le relevé est à jour.
